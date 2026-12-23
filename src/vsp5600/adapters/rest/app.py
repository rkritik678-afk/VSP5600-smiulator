"""FastAPI REST Adapter for VSP 5600 Detailed REST API and Simulation Control.

Implements all 44 documented Detailed REST API endpoints under /ConfigurationManager/v1/...
and /v1/objects/storages/{storageDeviceId}/... along with isolated /sim/v1/... routes.
"""

import os
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from vsp5600.adapters.rest.errors import create_http_error
from vsp5600.adapters.rest.models import (
    AdvanceClockRequest,
    AdvanceClockResponse,
    AssignSvolRequest,
    CreateJournalRequest,
    CreateLocalCopyGroupRequest,
    CreateLocalCopyPairRequest,
    CreateQuorumRequest,
    CreateRemoteMirrorCopyPairRequest,
    CreateRemoteStorageRequest,
    CreateSnapshotRequest,
    CreateSnapshotSimRequest,
    CreateTrainingSessionRequest,
    InjectFaultRequest,
    JobResponse,
    JournalResponse,
    LocalCopyGroupResponse,
    LocalCopyPairResponse,
    ModifyJournalRequest,
    QuorumResponse,
    RecoverFaultRequest,
    RecordSessionActionRequest,
    ReplayRequest,
    RemoteMirrorCopyPairResponse,
    RemoteStorageResponse,
    RestoreSnapshotSimRequest,
    ScheduleFaultRequest,
    SessionAuthRequest,
    SessionAuthResponse,
    SnapshotResponse,
    SplitRemoteCopyPairRequest,
    TakeoverRemoteCopyPairRequest,
)
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError, SimulatorError, SyntaxValidationError
from vsp5600.core.replay import ReplayEngine, ReplayRecord
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.replication.gad.models import GadIoMode
from vsp5600.domain.replication.shadowimage import ShadowImagePair, SiSplitMode
from vsp5600.domain.replication.truecopy.models import TcFenceLevel
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.scenarios.registry import ScenarioRegistry
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.job_service import JobRecord, JobService, JobStatus
from vsp5600.domain.services.replication_service import ReplicationService
from vsp5600.domain.training.engine import TrainingEngine


def create_app(
    txn_engine: TransactionEngine,
    auth_service: Optional[AuthService] = None,
    job_service: Optional[JobService] = None,
    fault_engine: Optional[FaultEngine] = None,
    monitoring_engine: Optional[MonitoringEngine] = None,
    replay_engine: Optional[ReplayEngine] = None,
    scenario_engine: Optional[ScenarioEngine] = None,
    training_engine: Optional[TrainingEngine] = None,
    event_bus: Optional[SimulatorEventBus] = None,
    require_auth: Optional[bool] = None,
) -> FastAPI:
    """Factory creating the FastAPI application bound to authoritative services."""
    app = FastAPI(
        title="Hitachi VSP 5600 Configuration Manager & Simulation Control API",
        version="1.55.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    auth = auth_service or AuthService()
    jobs = job_service or JobService()
    repl = ReplicationService(txn_engine)
    event_bus = event_bus or SimulatorEventBus()
    enforce_auth = (
        require_auth
        if require_auth is not None
        else os.environ.get("VSP_REQUIRE_AUTH", "false").strip().lower() in ("1", "true", "yes", "on")
    )

    faults = fault_engine or FaultEngine(txn_engine, event_bus=event_bus)
    monitoring = monitoring_engine or MonitoringEngine(txn_engine.state, fault_engine=faults, event_bus=event_bus)
    replay = replay_engine or ReplayEngine(txn_engine.clock)
    scenarios = scenario_engine or ScenarioEngine(event_bus=event_bus)
    training = training_engine or TrainingEngine(scenarios, faults, txn_engine.clock)

    PRIVILEGED_ROLES = ["Administrator", "Security Administrator (View & Modify)"]
    MUTATION_ROLES = ["Administrator", "Storage Administrator (Provisioning)", "Security Administrator (View & Modify)"]

    @app.middleware("http")
    async def auth_and_rbac_middleware(request: Request, call_next):
        path = request.url.path
        method = request.method.upper()

        if method == "OPTIONS":
            return await call_next(request)

        # Public endpoints (health checks, login, OpenAPI docs)
        is_public = (
            path in ("/docs", "/redoc", "/openapi.json", "/sim/v1/health", "/sim/v1/monitoring/health", "/api/v1/trainee/overview", "/api/v1/trainee/auth/login")
            or (method == "POST" and path.endswith("/sessions") and "/training/sessions" not in path)
        )

        auth_header = request.headers.get("authorization")
        token = None
        if auth_header:
            if auth_header.lower().startswith("bearer "):
                token = auth_header[7:].strip()
            else:
                return JSONResponse(
                    status_code=401,
                    content={"detail": {"errorSource": "ConfigurationManager", "message": "Malformed Authorization header; expected 'Bearer <token>'", "errorCode": "UNAUTHORIZED"}},
                )

        # Always reject explicitly supplied invalid or expired tokens (except session logout which is idempotent)
        session = None
        if token and not (method == "DELETE" and "/sessions/" in path):
            try:
                session = auth.validate_token(token, txn_engine.clock.current_time)
            except Exception as exc:
                return JSONResponse(
                    status_code=401,
                    content={"detail": {"errorSource": "ConfigurationManager", "message": str(exc), "errorCode": "UNAUTHORIZED"}},
                )
        elif token and method == "DELETE" and "/sessions/" in path:
            try:
                session = auth.validate_token(token, txn_engine.clock.current_time)
            except Exception:
                session = None

        is_mutation = method in ("POST", "PUT", "PATCH", "DELETE")
        is_privileged_path = (
            path.startswith("/sim/v1/faults")
            or path.startswith("/sim/v1/snapshots/restore")
            or path.startswith("/sim/v1/replay")
            or path.startswith("/api/v1/trainee/users")
        )

        if enforce_auth and not is_public and (is_mutation or is_privileged_path):
            if session is None:
                return JSONResponse(
                    status_code=401,
                    content={"detail": {"errorSource": "ConfigurationManager", "message": "Authentication required for this operation", "errorCode": "UNAUTHORIZED"}},
                )

        if session is not None and (is_mutation or is_privileged_path):
            required_roles = PRIVILEGED_ROLES if (is_privileged_path and is_mutation) else MUTATION_ROLES
            if is_mutation and not auth.has_any_group(session.username, required_roles):
                return JSONResponse(
                    status_code=403,
                    content={"detail": {"errorSource": "ConfigurationManager", "message": f"User '{session.username}' lacks required role for {method} {path}", "errorCode": "FORBIDDEN"}},
                )

        request.state.session = session
        return await call_next(request)



    def _find_si_pair(pairId: str) -> Optional[ShadowImagePair]:
        if pairId in txn_engine.state.replication.shadowimage_pairs:
            return txn_engine.state.replication.shadowimage_pairs[pairId]
        for p in txn_engine.state.replication.shadowimage_pairs.values():
            if (
                p.pair_id == pairId
                or f"{p.pvol_ldev_id}:{p.mu_number}" == pairId
                or f"{p.pvol_ldev_id}:{p.svol_ldev_id}" == pairId
                or f"{p.pvol_ldev_id}:{p.svol_ldev_id}:{p.mu_number}" == pairId
            ):
                return p
        return None

    def _find_remote_pair(pairId: str):
        # 1. Exact match in state
        if pairId in txn_engine.state.replication.truecopy_pairs:
            return ("TC", txn_engine.state.replication.truecopy_pairs[pairId])
        if pairId in txn_engine.state.replication.ur_pairs:
            return ("UR", txn_engine.state.replication.ur_pairs[pairId])
        if pairId in txn_engine.state.replication.gad_pairs:
            return ("GAD", txn_engine.state.replication.gad_pairs[pairId])

        parts = [p.strip() for p in pairId.replace(",", ":").split(":") if p.strip()]

        # Check TC
        for p in txn_engine.state.replication.truecopy_pairs.values():
            if p.pair_id == pairId:
                return ("TC", p)
            if len(parts) == 3:
                try:
                    pvol, r_serial, svol = int(parts[0], 0), int(parts[1], 0), int(parts[2], 0)
                    if p.local_ldev_id == pvol and p.remote_serial == r_serial and p.remote_ldev_id == svol:
                        return ("TC", p)
                except ValueError:
                    pass
            elif len(parts) == 2:
                try:
                    pvol, svol = int(parts[0], 0), int(parts[1], 0)
                    if p.local_ldev_id == pvol and p.remote_ldev_id == svol:
                        return ("TC", p)
                except ValueError:
                    pass
            elif len(parts) == 1:
                try:
                    pvol = int(parts[0], 0)
                    if p.local_ldev_id == pvol:
                        return ("TC", p)
                except ValueError:
                    pass

        # Check UR
        for p in txn_engine.state.replication.ur_pairs.values():
            if p.pair_id == pairId:
                return ("UR", p)
            if len(parts) == 3:
                try:
                    pvol, jid, svol = int(parts[0], 0), int(parts[1], 0), int(parts[2], 0)
                    if p.local_ldev_id == pvol and (p.journal_id == jid or p.remote_serial == jid) and p.remote_ldev_id == svol:
                        return ("UR", p)
                except ValueError:
                    pass
            elif len(parts) == 2:
                try:
                    pvol, svol = int(parts[0], 0), int(parts[1], 0)
                    if p.local_ldev_id == pvol and p.remote_ldev_id == svol:
                        return ("UR", p)
                except ValueError:
                    pass
            elif len(parts) == 1:
                try:
                    pvol = int(parts[0], 0)
                    if p.local_ldev_id == pvol:
                        return ("UR", p)
                except ValueError:
                    pass

        # Check GAD
        for p in txn_engine.state.replication.gad_pairs.values():
            if p.pair_id == pairId:
                return ("GAD", p)
            if len(parts) == 3:
                try:
                    pvol, r_serial, svol = int(parts[0], 0), int(parts[1], 0), int(parts[2], 0)
                    if p.local_ldev_id == pvol and (p.remote_serial == r_serial or p.quorum_id == r_serial) and p.remote_ldev_id == svol:
                        return ("GAD", p)
                except ValueError:
                    pass
            elif len(parts) == 2:
                try:
                    pvol, svol = int(parts[0], 0), int(parts[1], 0)
                    if p.local_ldev_id == pvol and p.remote_ldev_id == svol:
                        return ("GAD", p)
                except ValueError:
                    pass
            elif len(parts) == 1:
                try:
                    pvol = int(parts[0], 0)
                    if p.local_ldev_id == pvol:
                        return ("GAD", p)
                except ValueError:
                    pass

        return (None, None)

    # -------------------------------------------------------------------------
    # Authentication & Session Endpoints
    # -------------------------------------------------------------------------

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/sessions",
        response_model=SessionAuthResponse,
        summary="Create REST API Session"
    )
    @app.post(
        "/ConfigurationManager/v1/objects/storages/{storageDeviceId}/sessions",
        response_model=SessionAuthResponse,
        summary="Create REST API Session (Full Path)"
    )
    def create_session(storageDeviceId: str, req: SessionAuthRequest):
        try:
            username = (req.userId or "").strip()
            password = req.password or ""
            if not username or not password:
                raise HTTPException(
                    status_code=401,
                    detail={"errorSource": "ConfigurationManager", "message": "userId and password are required", "errorCode": "UNAUTHORIZED"},
                )
            session = auth.create_rest_session(username, password, txn_engine.clock.current_time)
            session_num = int(session.session_id.split("_")[1]) if "_" in session.session_id else 1
            return SessionAuthResponse(sessionId=session_num, token=session.token)
        except HTTPException:
            raise
        except Exception as e:
            raise create_http_error(e)

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/sessions/{sessionId}",
        summary="Discard REST API Session"
    )
    def delete_session(storageDeviceId: str, sessionId: str, authorization: Optional[str] = Header(None)):
        token = authorization.replace("Bearer ", "") if authorization else ""
        auth.invalidate_session(token)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    # -------------------------------------------------------------------------
    # Asynchronous Job Query Endpoint
    # -------------------------------------------------------------------------

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/jobs/{jobId}",
        response_model=JobResponse,
        summary="Get Asynchronous Job Status"
    )
    @app.get(
        "/ConfigurationManager/v1/objects/storages/{storageDeviceId}/jobs/{jobId}",
        response_model=JobResponse,
        summary="Get Asynchronous Job Status (Full Path)"
    )
    def get_job_status(storageDeviceId: str, jobId: int):
        job = jobs.get_job(jobId)
        if not job:
            raise HTTPException(status_code=404, detail={"message": f"Job '{jobId}' not found"})
        return JobResponse(
            jobId=job.job_id,
            status=job.status.value,
            affectedResources=job.affected_resources,
            error=job.error
        )

    # -------------------------------------------------------------------------
    # ShadowImage (Local Copy) Endpoints (EP-SI-001 .. EP-SI-012)
    # -------------------------------------------------------------------------

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs",
        response_model=List[LocalCopyPairResponse],
        summary="Get Local Copy Pairs List"
    )
    def get_local_copypairs(storageDeviceId: str):
        pairs = list(txn_engine.state.replication.shadowimage_pairs.values())
        return [
            LocalCopyPairResponse(
                localCopyPairId=p.pair_id,
                pvolLdevId=p.pvol_ldev_id,
                svolLdevId=p.svol_ldev_id,
                muNumber=p.mu_number,
                status=p.pair_status.value,
                copyOperation=p.copy_operation.value,
                syncRate=p.sync_percentage,
                consistencyGroupId=p.ctg_id
            )
            for p in pairs
        ]

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Create Local Copy Pair (ShadowImage)"
    )
    def create_local_copypair(storageDeviceId: str, req: CreateLocalCopyPairRequest):
        split_mode = SiSplitMode.QUICK if req.splitType == "quick" else SiSplitMode.STEADY
        pace_map = {"slow": 1, "medium": 3, "fast": 15, "faster": 15}
        raw_pace = req.copyPace
        if isinstance(raw_pace, str):
            norm_pace = raw_pace.strip().lower()
            if norm_pace in pace_map:
                copy_pace_val = pace_map[norm_pace]
            else:
                try:
                    copy_pace_val = int(norm_pace)
                except ValueError:
                    raise create_http_error(PreconditionError(f"Invalid copyPace '{raw_pace}'. Use 'slow', 'medium', 'fast', or 1..15."))
        else:
            copy_pace_val = int(raw_pace)
        try:
            pair = repl.create_si_pair(
                pvol_id=req.pvolLdevId,
                svol_id=req.svolLdevId,
                mu_number=req.muNumber,
                copy_pace=copy_pace_val,
                split_immediately=req.splitImmediately,
                split_mode=split_mode,
                ctg_id=req.consistencyGroupId,
                caller_interface="REST",
                session_id=f"rest_{storageDeviceId}"
            )
            resource_uri = f"/v1/objects/storages/{storageDeviceId}/local-copypairs/{pair.pair_id}"
            job = jobs.create_job("create_local_copypair", txn_engine.clock.current_time, [resource_uri])
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": [resource_uri],
                "pair": {
                    "localCopyPairId": pair.pair_id,
                    "pvolLdevId": pair.pvol_ldev_id,
                    "svolLdevId": pair.svol_ldev_id,
                    "muNumber": pair.mu_number,
                    "status": pair.pair_status.value,
                    "syncRate": pair.sync_percentage
                }
            }
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs/{pairId}",
        response_model=LocalCopyPairResponse,
        summary="Get Local Copy Pair Details"
    )
    def get_local_copypair_detail(storageDeviceId: str, pairId: str):
        pair = _find_si_pair(pairId)
        if not pair:
            raise create_http_error(ResourceNotFoundError("Local Copy Pair", pairId))
        return LocalCopyPairResponse(
            localCopyPairId=pair.pair_id,
            pvolLdevId=pair.pvol_ldev_id,
            svolLdevId=pair.svol_ldev_id,
            muNumber=pair.mu_number,
            status=pair.pair_status.value,
            copyOperation=pair.copy_operation.value,
            syncRate=pair.sync_percentage,
            consistencyGroupId=pair.ctg_id
        )

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs/{pairId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Local Copy Pair"
    )
    def delete_local_copypair(storageDeviceId: str, pairId: str):
        pair = _find_si_pair(pairId)
        if not pair:
            raise HTTPException(status_code=404, detail={"message": f"Pair '{pairId}' not found"})
        try:
            repl.delete_si_pair(pair.pvol_ldev_id, pair.svol_ldev_id, pair.mu_number, caller_interface="REST")
            job = jobs.create_job("delete_local_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs/{pairId}/actions/split/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Split Local Copy Pair"
    )
    def split_local_copypair(storageDeviceId: str, pairId: str):
        pair = _find_si_pair(pairId)
        if not pair:
            raise HTTPException(status_code=404, detail={"message": f"Pair '{pairId}' not found"})
        try:
            updated = repl.split_si_pair(pair.pvol_ldev_id, pair.svol_ldev_id, pair.mu_number, caller_interface="REST")
            job = jobs.create_job("split_local_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "pairStatus": updated.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs/{pairId}/actions/resync/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Resync Local Copy Pair"
    )
    def resync_local_copypair(storageDeviceId: str, pairId: str):
        pair = _find_si_pair(pairId)
        if not pair:
            raise HTTPException(status_code=404, detail={"message": f"Pair '{pairId}' not found"})
        try:
            updated = repl.resync_si_pair(pair.pvol_ldev_id, pair.svol_ldev_id, pair.mu_number, caller_interface="REST")
            job = jobs.create_job("resync_local_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "pairStatus": updated.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs/{pairId}/actions/restore/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Restore Local Copy Pair"
    )
    def restore_local_copypair(storageDeviceId: str, pairId: str):
        pair = _find_si_pair(pairId)
        if not pair:
            raise HTTPException(status_code=404, detail={"message": f"Pair '{pairId}' not found"})
        try:
            updated = repl.resync_si_pair(pair.pvol_ldev_id, pair.svol_ldev_id, pair.mu_number, caller_interface="REST")
            job = jobs.create_job("restore_local_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "pairStatus": updated.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copypairs/{pairId}/actions/swap/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Swap Local Copy Pair Roles"
    )
    def swap_local_copypair(storageDeviceId: str, pairId: str):
        pair = _find_si_pair(pairId)
        if not pair:
            raise HTTPException(status_code=404, detail={"message": f"Pair '{pairId}' not found"})
        try:
            swapped = repl.swap_si_pair(pair.pvol_ldev_id, pair.svol_ldev_id, pair.mu_number, caller_interface="REST")
            job = jobs.create_job("swap_local_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "pairStatus": swapped.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/local-copygroups",
        response_model=List[LocalCopyGroupResponse],
        summary="Get Local Copy Groups"
    )
    def get_local_copygroups(storageDeviceId: str):
        return [
            LocalCopyGroupResponse(
                copyGroupId=cg_id,
                copyGroupName=cg.group_name or cg_id,
                consistencyGroupId=cg.ctg_id,
                pairCount=sum(1 for pid in cg.pair_ids if pid in txn_engine.state.replication.shadowimage_pairs)
            )
            for cg_id, cg in txn_engine.state.replication.consistency_groups.items()
        ]

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copygroups",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Create Local Copy Group"
    )
    def create_local_copygroup(storageDeviceId: str, req: CreateLocalCopyGroupRequest):
        try:
            cg_key, cg = repl.create_local_copygroup(
                group_name=req.copyGroupName,
                ctg_id=req.consistencyGroupId,
                caller_interface="REST",
                session_id=f"rest_{storageDeviceId}",
            )
            uri = f"/v1/objects/storages/{storageDeviceId}/local-copygroups/{cg_key}"
            job = jobs.create_job("create_local_copygroup", txn_engine.clock.current_time, [uri])
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": [uri],
                "copyGroup": {
                    "copyGroupId": cg_key,
                    "copyGroupName": cg.group_name,
                    "consistencyGroupId": cg.ctg_id,
                    "pairCount": len(cg.pair_ids),
                },
            }
        except Exception as e:
            raise create_http_error(e)

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/local-copygroups/{groupId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Local Copy Group"
    )
    def delete_local_copygroup(storageDeviceId: str, groupId: str):
        try:
            repl.delete_local_copygroup(
                group_id=groupId,
                caller_interface="REST",
                session_id=f"rest_{storageDeviceId}",
            )
            job = jobs.create_job("delete_local_copygroup", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/local-copygroups/{groupId}/actions/split/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Split Local Copy Group"
    )
    def split_local_copygroup(storageDeviceId: str, groupId: str):
        try:
            updated_pairs = repl.split_local_copygroup(
                group_id=groupId,
                caller_interface="REST",
                session_id=f"rest_{storageDeviceId}",
            )
            uris = [
                f"/v1/objects/storages/{storageDeviceId}/local-copypairs/{p.pair_id}"
                for p in updated_pairs
            ]
            job = jobs.create_job("split_local_copygroup", txn_engine.clock.current_time, uris)
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": uris,
                "splitPairCount": len(updated_pairs),
            }
        except Exception as e:
            raise create_http_error(e)

    # -------------------------------------------------------------------------
    # Thin Image (Snapshots) Endpoints (EP-TI-001 .. EP-TI-009)
    # -------------------------------------------------------------------------

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/snapshots",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Create Snapshot (Thin Image)"
    )
    def create_snapshot(storageDeviceId: str, req: CreateSnapshotRequest):
        try:
            if req.poolId not in txn_engine.state.storage.pools:
                raise ResourceNotFoundError("Snapshot/DP Pool", str(req.poolId))
            svol = req.svolLdevId or (req.pvolLdevId + 1)
            snap = repl.create_ti_snapshot(
                pvol_ldev_id=req.pvolLdevId,
                svol_ldev_id=svol,
                pool_id=req.poolId,
                snapshot_id=req.snapshotId,
                snapshot_group_name=req.snapshotGroupName or "",
                auto_split=req.autoSplit,
                caller_interface="REST"
            )
            uri = f"/v1/objects/storages/{storageDeviceId}/snapshots/{snap.snapshot_id}"
            job = jobs.create_job("create_snapshot", txn_engine.clock.current_time, [uri])
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": [uri],
                "snapshot": {
                    "snapshotId": snap.snapshot_id,
                    "pvolLdevId": snap.pvol_ldev_id,
                    "svolLdevId": snap.svol_ldev_id,
                    "status": snap.pair_status.value
                }
            }
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/snapshots",
        response_model=List[SnapshotResponse],
        summary="Get Snapshots List"
    )
    def get_snapshots(storageDeviceId: str):
        snaps = list(txn_engine.state.replication.thinimage_pairs.values())
        return [
            SnapshotResponse(
                snapshotId=s.snapshot_id,
                pvolLdevId=s.pvol_ldev_id,
                svolLdevId=s.svol_ldev_id,
                poolId=s.pool_id,
                status=s.pair_status.value,
                snapshotGroupName=s.snapshot_group_name,
                muNumber=0,
                pairType=s.pair_type.value if hasattr(s.pair_type, "value") else str(s.pair_type),
                concordanceRate=getattr(s, "sync_percentage", 100) or 100
            )
            for s in snaps
        ]

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}",
        response_model=SnapshotResponse,
        summary="Get Snapshot Details"
    )
    def get_snapshot_detail(storageDeviceId: str, snapId: int):
        for s in txn_engine.state.replication.thinimage_pairs.values():
            if s.snapshot_id == int(snapId):
                return SnapshotResponse(
                    snapshotId=s.snapshot_id,
                    pvolLdevId=s.pvol_ldev_id,
                    svolLdevId=s.svol_ldev_id,
                    poolId=s.pool_id,
                    status=s.pair_status.value,
                    snapshotGroupName=s.snapshot_group_name,
                    muNumber=0,
                    pairType=s.pair_type.value if hasattr(s.pair_type, "value") else str(s.pair_type),
                    concordanceRate=getattr(s, "sync_percentage", 100) or 100
                )
        raise create_http_error(ResourceNotFoundError("Snapshot", str(snapId)))

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}/actions/split/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Split Snapshot"
    )
    def split_snapshot(storageDeviceId: str, snapId: int):
        target = None
        for s in txn_engine.state.replication.thinimage_pairs.values():
            if s.snapshot_id == int(snapId):
                target = s
                break
        if not target:
            raise HTTPException(status_code=404, detail={"message": f"Snapshot '{snapId}' not found"})
        try:
            updated = repl.split_ti_snapshot(target.pvol_ldev_id, target.snapshot_id, caller_interface="REST")
            job = jobs.create_job("split_snapshot", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "snapshotStatus": updated.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}/actions/restore/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Restore Snapshot"
    )
    def restore_snapshot(storageDeviceId: str, snapId: int):
        target = None
        for s in txn_engine.state.replication.thinimage_pairs.values():
            if s.snapshot_id == int(snapId):
                target = s
                break
        if not target:
            raise HTTPException(status_code=404, detail={"message": f"Snapshot '{snapId}' not found"})
        try:
            updated = repl.restore_ti_snapshot(target.pvol_ldev_id, target.snapshot_id, caller_interface="REST")
            job = jobs.create_job("restore_snapshot", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "snapshotStatus": updated.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}/actions/resync/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Resync Snapshot"
    )
    def resync_snapshot(storageDeviceId: str, snapId: int):
        target = None
        for s in txn_engine.state.replication.thinimage_pairs.values():
            if s.snapshot_id == int(snapId):
                target = s
                break
        if not target:
            raise HTTPException(status_code=404, detail={"message": f"Snapshot '{snapId}' not found"})
        try:
            updated = repl.resync_ti_snapshot(target.pvol_ldev_id, target.snapshot_id, caller_interface="REST")
            job = jobs.create_job("resync_snapshot", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed", "snapshotStatus": updated.pair_status.value}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}/actions/assign-svol/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Assign S-VOL to Snapshot"
    )
    def assign_svol_snapshot(storageDeviceId: str, snapId: int, req: AssignSvolRequest):
        try:
            updated = repl.assign_ti_svol(
                snapshot_id=int(snapId),
                svol_ldev_id=req.svolLdevId,
                caller_interface="REST",
            )
            uri = f"/v1/objects/storages/{storageDeviceId}/snapshots/{updated.snapshot_id}"
            job = jobs.create_job("assign_svol_snapshot", txn_engine.clock.current_time, [uri])
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": [uri],
                "snapshotId": updated.snapshot_id,
                "svolLdevId": updated.svol_ldev_id,
                "snapshotStatus": updated.pair_status.value,
            }
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}/actions/unassign-svol/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Unassign S-VOL from Snapshot"
    )
    def unassign_svol_snapshot(storageDeviceId: str, snapId: int):
        try:
            updated = repl.unassign_ti_svol(
                snapshot_id=int(snapId),
                caller_interface="REST",
            )
            uri = f"/v1/objects/storages/{storageDeviceId}/snapshots/{updated.snapshot_id}"
            job = jobs.create_job("unassign_svol_snapshot", txn_engine.clock.current_time, [uri])
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": [uri],
                "snapshotId": updated.snapshot_id,
                "svolLdevId": updated.svol_ldev_id,
                "snapshotStatus": updated.pair_status.value,
            }
        except Exception as e:
            raise create_http_error(e)

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/snapshots/{snapId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Snapshot"
    )
    def delete_snapshot(storageDeviceId: str, snapId: int):
        target = None
        for s in txn_engine.state.replication.thinimage_pairs.values():
            if s.snapshot_id == int(snapId):
                target = s
                break
        if not target:
            raise HTTPException(status_code=404, detail={"message": f"Snapshot '{snapId}' not found"})
        try:
            repl.delete_ti_snapshot(target.pvol_ldev_id, target.snapshot_id, caller_interface="REST")
            job = jobs.create_job("delete_snapshot", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    # -------------------------------------------------------------------------
    # Remote Mirror Copy Pairs (TrueCopy, UR, GAD) Endpoints
    # -------------------------------------------------------------------------

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Create Remote Mirror Copy Pair (TC / UR / GAD)"
    )
    def create_remote_mirror_copypair(storageDeviceId: str, req: CreateRemoteMirrorCopyPairRequest):
        try:
            remote_serial = int(req.remoteStorageDeviceId) if req.remoteStorageDeviceId.isdigit() else 900002
            copy_type = req.copyType.upper()

            if copy_type == "TC":
                fence = TcFenceLevel(req.fenceLevel.upper()) if req.fenceLevel else TcFenceLevel.DATA
                pair = repl.create_tc_pair(
                    local_ldev_id=req.pvolLdevId,
                    remote_serial=remote_serial,
                    remote_ldev_id=req.svolLdevId,
                    fence_level=fence,
                    copy_pace=req.copyPace or 3,
                    caller_interface="REST"
                )
                uri = f"/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pair.pair_id}"
                job = jobs.create_job("create_tc_pair", txn_engine.clock.current_time, [uri])
                return {"jobId": job.job_id, "status": "Completed", "affectedResources": [uri]}

            elif copy_type == "UR":
                jid = req.journalId if req.journalId is not None else 0
                pair = repl.create_ur_pair(
                    local_ldev_id=req.pvolLdevId,
                    journal_id=jid,
                    remote_serial=remote_serial,
                    remote_ldev_id=req.svolLdevId,
                    mirror_id=req.mirrorId or 0,
                    caller_interface="REST"
                )
                uri = f"/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pair.pair_id}"
                job = jobs.create_job("create_ur_pair", txn_engine.clock.current_time, [uri])
                return {"jobId": job.job_id, "status": "Completed", "affectedResources": [uri]}

            elif copy_type == "GAD":
                qid = req.quorumId if req.quorumId is not None else 0
                if qid not in txn_engine.state.replication.gad_quorums:
                    repl.create_gad_quorum(quorum_id=qid, remote_serial=remote_serial, timeout_seconds=40, caller_interface="REST")
                
                # Ensure remote system & path group exist
                if remote_serial not in txn_engine.state.replication.remote_systems:
                    txn_engine.execute_add_remote_system(serial_number=remote_serial, model="VSP 5600", caller_interface="REST")
                rs = txn_engine.state.replication.remote_systems[remote_serial]
                if 0 not in rs.path_groups:
                    txn_engine.execute_add_remote_path_group(remote_serial=remote_serial, path_group_id=0, min_paths=1, caller_interface="REST")
                    txn_engine.execute_add_remote_path(remote_serial=remote_serial, path_group_id=0, local_port_id="CL1-A", remote_port_id="CL1-A", rtt_ms=1, caller_interface="REST")

                pair = repl.create_gad_pair(
                    pvol_ldev_id=req.pvolLdevId,
                    svol_ldev_id=req.svolLdevId,
                    quorum_id=qid,
                    remote_serial=remote_serial,
                    ctg_id=req.consistencyGroupId,
                    caller_interface="REST"
                )
                uri = f"/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pair.pair_id}"
                job = jobs.create_job("create_gad_pair", txn_engine.clock.current_time, [uri])
                return {"jobId": job.job_id, "status": "Completed", "affectedResources": [uri]}

            else:
                raise SyntaxValidationError(f"Unsupported copyType: '{req.copyType}'")
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        response_model=List[RemoteMirrorCopyPairResponse],
        summary="Get Remote Mirror Copy Pairs List"
    )
    def get_remote_mirror_copypairs(storageDeviceId: str):
        res = []
        for p in txn_engine.state.replication.truecopy_pairs.values():
            res.append(RemoteMirrorCopyPairResponse(
                remoteMirrorCopyPairId=p.pair_id,
                copyType="TC",
                pvolLdevId=p.local_ldev_id,
                remoteStorageDeviceId=str(p.remote_serial),
                svolLdevId=p.remote_ldev_id,
                status=p.pair_status.value,
                syncRate=p.sync_percentage,
                fenceLevel=p.fence_level.value
            ))
        for p in txn_engine.state.replication.ur_pairs.values():
            res.append(RemoteMirrorCopyPairResponse(
                remoteMirrorCopyPairId=p.pair_id,
                copyType="UR",
                pvolLdevId=p.local_ldev_id,
                remoteStorageDeviceId=str(p.remote_serial),
                svolLdevId=p.remote_ldev_id,
                status=p.pair_status.value,
                syncRate=p.sync_percentage,
                journalId=p.journal_id
            ))
        for p in txn_engine.state.replication.gad_pairs.values():
            io_mode_val = "Mirror (RL)" if (p.io_mode == GadIoMode.MIRROR or p.io_mode.value == "Mirror") else p.io_mode.value
            res.append(RemoteMirrorCopyPairResponse(
                remoteMirrorCopyPairId=p.pair_id,
                copyType="GAD",
                pvolLdevId=p.local_ldev_id,
                remoteStorageDeviceId=str(p.remote_serial),
                svolLdevId=p.remote_ldev_id,
                status=p.pair_status.value,
                syncRate=p.sync_percentage,
                quorumId=p.quorum_id,
                ioMode=io_mode_val
            ))
        return res

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pairId}",
        response_model=RemoteMirrorCopyPairResponse,
        summary="Get Remote Mirror Copy Pair Details"
    )
    def get_remote_mirror_copypair_detail(storageDeviceId: str, pairId: str):
        ptype, p = _find_remote_pair(pairId)
        if ptype == "TC":
            return RemoteMirrorCopyPairResponse(
                remoteMirrorCopyPairId=p.pair_id,
                copyType="TC",
                pvolLdevId=p.local_ldev_id,
                remoteStorageDeviceId=str(p.remote_serial),
                svolLdevId=p.remote_ldev_id,
                status=p.pair_status.value,
                syncRate=p.sync_percentage,
                fenceLevel=p.fence_level.value
            )
        elif ptype == "UR":
            return RemoteMirrorCopyPairResponse(
                remoteMirrorCopyPairId=p.pair_id,
                copyType="UR",
                pvolLdevId=p.local_ldev_id,
                remoteStorageDeviceId=str(p.remote_serial),
                svolLdevId=p.remote_ldev_id,
                status=p.pair_status.value,
                syncRate=p.sync_percentage,
                journalId=p.journal_id
            )
        elif ptype == "GAD":
            io_mode_val = "Mirror (RL)" if (p.io_mode == GadIoMode.MIRROR or p.io_mode.value == "Mirror") else p.io_mode.value
            return RemoteMirrorCopyPairResponse(
                remoteMirrorCopyPairId=p.pair_id,
                copyType="GAD",
                pvolLdevId=p.local_ldev_id,
                remoteStorageDeviceId=str(p.remote_serial),
                svolLdevId=p.remote_ldev_id,
                status=p.pair_status.value,
                syncRate=p.sync_percentage,
                quorumId=p.quorum_id,
                ioMode=io_mode_val
            )
        raise create_http_error(ResourceNotFoundError("Remote Mirror Copy Pair", pairId))

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pairId}/actions/split/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Split Remote Mirror Copy Pair"
    )
    def split_remote_mirror_copypair(storageDeviceId: str, pairId: str, req: Optional[SplitRemoteCopyPairRequest] = None):
        try:
            ptype, p = _find_remote_pair(pairId)
            if ptype == "TC":
                sec_write = req.secondaryVolumeWrite if req else False
                repl.split_tc_pair(p.local_ldev_id, p.remote_serial, p.remote_ldev_id, secondary_write=sec_write, caller_interface="REST")
            elif ptype == "UR":
                repl.split_ur_pair(p.local_ldev_id, p.journal_id, p.remote_ldev_id, caller_interface="REST")
            elif ptype == "GAD":
                repl.split_gad_pair(p.local_ldev_id, caller_interface="REST")
            else:
                raise ResourceNotFoundError("Remote Mirror Copy Pair", pairId)
            job = jobs.create_job("split_remote_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pairId}/actions/resync/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Resync Remote Mirror Copy Pair"
    )
    def resync_remote_mirror_copypair(storageDeviceId: str, pairId: str):
        try:
            ptype, p = _find_remote_pair(pairId)
            if ptype == "TC":
                repl.resync_tc_pair(p.local_ldev_id, p.remote_serial, p.remote_ldev_id, caller_interface="REST")
            elif ptype == "UR":
                repl.resync_ur_pair(p.local_ldev_id, p.journal_id, p.remote_ldev_id, caller_interface="REST")
            elif ptype == "GAD":
                repl.resync_gad_pair(p.local_ldev_id, caller_interface="REST")
            else:
                raise ResourceNotFoundError("Remote Mirror Copy Pair", pairId)
            job = jobs.create_job("resync_remote_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pairId}/actions/takeover/invoke",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Takeover Remote Mirror Copy Pair"
    )
    def takeover_remote_mirror_copypair(storageDeviceId: str, pairId: str, req: Optional[TakeoverRemoteCopyPairRequest] = None):
        try:
            swap = req.swap if req else False
            ptype, p = _find_remote_pair(pairId)
            if ptype == "TC":
                repl.takeover_tc_pair(p.local_ldev_id, p.remote_serial, p.remote_ldev_id, swap=swap, caller_interface="REST")
            elif ptype == "UR":
                repl.takeover_ur_pair(p.local_ldev_id, p.journal_id, p.remote_ldev_id, swap=swap, caller_interface="REST")
            elif ptype == "GAD":
                repl.takeover_gad_pair(p.remote_ldev_id, caller_interface="REST")
            else:
                raise ResourceNotFoundError("Remote Mirror Copy Pair", pairId)
            job = jobs.create_job("takeover_remote_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pairId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Remote Mirror Copy Pair"
    )
    def delete_remote_mirror_copypair(storageDeviceId: str, pairId: str):
        try:
            ptype, p = _find_remote_pair(pairId)
            if ptype == "TC":
                repl.delete_tc_pair(p.local_ldev_id, p.remote_serial, p.remote_ldev_id, caller_interface="REST")
            elif ptype == "UR":
                repl.delete_ur_pair(p.local_ldev_id, p.journal_id, p.remote_ldev_id, caller_interface="REST")
            elif ptype == "GAD":
                repl.delete_gad_pair(p.local_ldev_id, caller_interface="REST")
            else:
                raise ResourceNotFoundError("Remote Mirror Copy Pair", pairId)
            job = jobs.create_job("delete_remote_copypair", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    # -------------------------------------------------------------------------
    # Universal Replicator Journals Endpoints (EP-UR-006 .. EP-UR-011)
    # -------------------------------------------------------------------------

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/journals",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Create UR Journal"
    )
    def create_journal(storageDeviceId: str, req: CreateJournalRequest):
        try:
            j = repl.create_ur_journal(
                journal_id=req.journalId,
                inflow_control=req.inflowControl,
                data_overflow_watch=req.dataOverflowWatch,
                caller_interface="REST"
            )
            for ldev_id in req.journalVolumeLdevIds or []:
                repl.add_journal_volume(j.journal_id, ldev_id, caller_interface="REST")
            uri = f"/v1/objects/storages/{storageDeviceId}/journals/{j.journal_id}"
            job = jobs.create_job("create_journal", txn_engine.clock.current_time, [uri])
            return {"jobId": job.job_id, "status": "Completed", "affectedResources": [uri]}
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/journals",
        response_model=List[JournalResponse],
        summary="Get Journals List"
    )
    def get_journals(storageDeviceId: str):
        return [
            JournalResponse(
                journalId=j.journal_id,
                status=j.status.value,
                inflowControl=j.inflow_control_threshold == 80,
                dataOverflowWatch=j.data_overflow_watch_seconds,
                journalVolumeCount=len(j.journal_volume_ldevs),
                utilizationRate=j.usage_percentage
            )
            for j in txn_engine.state.replication.ur_journals.values()
        ]

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/journals/{journalId}",
        response_model=JournalResponse,
        summary="Get Journal Details"
    )
    def get_journal_detail(storageDeviceId: str, journalId: int):
        j = txn_engine.state.replication.ur_journals.get(int(journalId))
        if not j:
            raise HTTPException(status_code=404, detail={"message": f"Journal '{journalId}' not found"})
        return JournalResponse(
            journalId=j.journal_id,
            status=j.status.value,
            inflowControl=j.inflow_control_threshold == 80,
            dataOverflowWatch=j.data_overflow_watch_seconds,
            journalVolumeCount=len(j.journal_volume_ldevs),
            utilizationRate=j.usage_percentage
        )

    @app.patch(
        "/v1/objects/storages/{storageDeviceId}/journals/{journalId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Modify Journal Settings"
    )
    def modify_journal(storageDeviceId: str, journalId: int, req: ModifyJournalRequest):
        try:
            repl.set_journal_thresholds(
                journal_id=int(journalId),
                inflow_control=req.inflowControl,
                data_overflow_watch=req.dataOverflowWatch,
                caller_interface="REST"
            )
            job = jobs.create_job("modify_journal", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/journals/{journalId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Journal"
    )
    def delete_journal(storageDeviceId: str, journalId: int):
        try:
            repl.delete_ur_journal(int(journalId), caller_interface="REST")
            job = jobs.create_job("delete_journal", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/remote-storages",
        response_model=List[RemoteStorageResponse],
        summary="Get Remote Storage Connections"
    )
    def get_remote_storages(storageDeviceId: str):
        out = []
        for rs in txn_engine.state.replication.remote_systems.values():
            pg_id = next(iter(rs.path_groups.keys()), 0)
            out.append(RemoteStorageResponse(
                remoteStorageDeviceId=str(rs.serial_number),
                model=rs.model,
                pathGroupId=pg_id,
                status="Normal" if rs.path_groups else "Configured",
            ))
        return out

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/remote-storages",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Add Remote Storage Connection"
    )
    def create_remote_storage(storageDeviceId: str, req: CreateRemoteStorageRequest):
        try:
            raw_serial = req.remoteStorageDeviceId.strip()
            if not raw_serial.isdigit():
                raise SyntaxValidationError(f"Invalid remoteStorageDeviceId '{req.remoteStorageDeviceId}'; must be numeric serial number")
            serial_num = int(raw_serial)
            if serial_num == txn_engine.state.system.serial_number:
                raise PreconditionError(f"Remote storage serial {serial_num} cannot equal local array serial")
            if req.pathGroupId < 0 or req.pathGroupId > 255:
                raise SyntaxValidationError(f"pathGroupId {req.pathGroupId} out of bounds (0..255)")
            rs = repl.add_remote_system(
                serial_number=serial_num,
                model=req.model or "VSP 5600",
                path_group_id=req.pathGroupId,
                caller_interface="REST",
                session_id=f"rest_{storageDeviceId}",
            )
            uri = f"/v1/objects/storages/{storageDeviceId}/remote-storages/{rs.serial_number}"
            job = jobs.create_job("create_remote_storage", txn_engine.clock.current_time, [uri])
            return {
                "jobId": job.job_id,
                "status": "Completed",
                "affectedResources": [uri],
                "remoteStorage": {
                    "remoteStorageDeviceId": str(rs.serial_number),
                    "model": rs.model,
                    "pathGroupId": req.pathGroupId,
                    "status": "Normal",
                },
            }
        except Exception as e:
            raise create_http_error(e)

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/remote-storages/{remoteSerial}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Remote Storage Connection"
    )
    def delete_remote_storage(storageDeviceId: str, remoteSerial: str):
        try:
            if not remoteSerial.isdigit():
                raise SyntaxValidationError(f"Invalid remoteSerial '{remoteSerial}'")
            repl.delete_remote_system(
                serial_number=int(remoteSerial),
                caller_interface="REST",
                session_id=f"rest_{storageDeviceId}",
            )
            job = jobs.create_job("delete_remote_storage", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    # -------------------------------------------------------------------------
    # Global-Active Device Quorums Endpoints (EP-GAD-002 .. EP-GAD-005)
    # -------------------------------------------------------------------------

    @app.post(
        "/v1/objects/storages/{storageDeviceId}/quorums",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Create Quorum Disk (GAD)"
    )
    def create_quorum(storageDeviceId: str, req: CreateQuorumRequest):
        try:
            q = repl.create_gad_quorum(
                quorum_id=req.quorumId,
                external_ldev_id=req.externalLdevId,
                timeout_seconds=req.timeoutSeconds,
                caller_interface="REST"
            )
            uri = f"/v1/objects/storages/{storageDeviceId}/quorums/{q.quorum_id}"
            job = jobs.create_job("create_quorum", txn_engine.clock.current_time, [uri])
            return {"jobId": job.job_id, "status": "Completed", "affectedResources": [uri]}
        except Exception as e:
            raise create_http_error(e)

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/quorums",
        response_model=List[QuorumResponse],
        summary="Get Quorums List"
    )
    def get_quorums(storageDeviceId: str):
        return [
            QuorumResponse(
                quorumId=q.quorum_id,
                status=q.status.value,
                timeoutSeconds=q.read_response_guaranteed_sec,
                externalLdevId=q.external_ldev_id
            )
            for q in txn_engine.state.replication.gad_quorums.values()
        ]

    @app.get(
        "/v1/objects/storages/{storageDeviceId}/quorums/{quorumId}",
        response_model=QuorumResponse,
        summary="Get Quorum Details"
    )
    def get_quorum_detail(storageDeviceId: str, quorumId: int):
        q = txn_engine.state.replication.gad_quorums.get(int(quorumId))
        if not q:
            raise HTTPException(status_code=404, detail={"message": f"Quorum '{quorumId}' not found"})
        return QuorumResponse(
            quorumId=q.quorum_id,
            status=q.status.value,
            timeoutSeconds=q.read_response_guaranteed_sec,
            externalLdevId=q.external_ldev_id
        )

    @app.delete(
        "/v1/objects/storages/{storageDeviceId}/quorums/{quorumId}",
        status_code=status.HTTP_202_ACCEPTED,
        summary="Delete Quorum Disk"
    )
    def delete_quorum(storageDeviceId: str, quorumId: int):
        try:
            repl.delete_gad_quorum(int(quorumId), caller_interface="REST")
            job = jobs.create_job("delete_quorum", txn_engine.clock.current_time)
            return {"jobId": job.job_id, "status": "Completed"}
        except Exception as e:
            raise create_http_error(e)

    # -------------------------------------------------------------------------
    # Simulation Control API Routes (/sim/v1/...)
    # -------------------------------------------------------------------------

    @app.post(
        "/sim/v1/clock/advance",
        response_model=AdvanceClockResponse,
        summary="Advance Simulation Clock"
    )
    def advance_clock(req: AdvanceClockRequest):
        executed = txn_engine.clock.advance(req.seconds)
        faults.check_scheduled_faults(txn_engine.clock.now())
        try:
            from vsp5600.domain.events.models import EventSeverity, SimulatorEvent
            event_bus.publish(SimulatorEvent(
                event_id=f"EVT-CLK-{txn_engine.clock.step_count:06d}",
                event_sequence=txn_engine.clock.step_count,
                simulation_time=txn_engine.clock.current_time,
                event_type="clock.ticked",
                source_component="clock",
                resource_type="SIM_CLOCK",
                resource_id="CLOCK",
                severity=EventSeverity.INFO,
                description=f"Clock advanced by {req.seconds}s ({len(executed)} tasks executed).",
            ))
        except Exception:
            pass
        return AdvanceClockResponse(
            current_time=txn_engine.clock.current_time,
            step_count=txn_engine.clock.step_count,
            executed_tasks_count=len(executed)
        )

    @app.get(
        "/sim/v1/clock",
        summary="Get Simulation Clock State"
    )
    def get_clock():
        return {
            "current_time": txn_engine.clock.current_time,
            "step_count": txn_engine.clock.step_count
        }

    # Fault Injection Endpoints
    @app.get("/sim/v1/faults", summary="List Injected Faults")
    def list_faults(active_only: bool = True):
        flts = faults.get_active_faults() if active_only else faults.get_all_faults()
        return [f.to_dict() for f in flts]

    @app.post("/sim/v1/faults", status_code=status.HTTP_201_CREATED, summary="Inject Fault Immediately")
    def inject_fault(req: InjectFaultRequest):
        try:
            ft = FaultType(req.faultType) if isinstance(req.faultType, str) else req.faultType
            flt = faults.inject_fault(
                fault_type=ft,
                target_id=str(req.targetId),
                severity=req.severity,
            )
            fid = flt.fault_id if hasattr(flt, "fault_id") else str(flt)
            return {"faultId": fid, "status": "ACTIVE"}
        except Exception as e:
            raise create_http_error(e)

    @app.post("/sim/v1/faults/schedule", status_code=status.HTTP_201_CREATED, summary="Schedule Fault")
    def schedule_fault(req: ScheduleFaultRequest):
        try:
            ft = FaultType(req.faultType) if isinstance(req.faultType, str) else req.faultType
            flt = faults.schedule_fault(
                fault_type=ft,
                target_id=str(req.targetId),
                trigger_time=req.triggerTime,
                severity=req.severity,
            )
            fid = flt.fault_id if hasattr(flt, "fault_id") else str(flt)
            return {"faultId": fid, "status": "SCHEDULED", "triggerTime": req.triggerTime}
        except Exception as e:
            raise create_http_error(e)

    @app.post("/sim/v1/faults/{faultId}/recover", summary="Recover Injected Fault")
    def recover_fault(faultId: str, req: Optional[RecoverFaultRequest] = None):
        try:
            rec_type = req.recoveryType if req else "OPERATOR"
            fault_obj = faults.recover_fault(faultId, recovery_type=rec_type)
            return {"faultId": faultId, "recovered": fault_obj.to_dict() if hasattr(fault_obj, "to_dict") else fault_obj, "status": "CLEARED"}
        except Exception as e:
            raise create_http_error(e)

    # Operational Monitoring Endpoints
    @app.get("/sim/v1/monitoring/health", summary="Get Operational Health Report")
    @app.get("/sim/v1/health", summary="Get Operational Health Report (Alias)")
    def get_monitoring_health():
        report = monitoring.generate_health_report(txn_engine.clock.current_time)
        return report.to_dict()

    @app.get("/sim/v1/monitoring/alerts", summary="Get Active Monitoring Alerts")
    @app.get("/sim/v1/alerts", summary="Get Active Monitoring Alerts (Alias)")
    def get_monitoring_alerts():
        alerts = monitoring.list_active_alerts()
        return [a.to_dict() for a in alerts]


    # Snapshots & Atomic Restore Endpoints
    @app.post("/sim/v1/snapshots", status_code=status.HTTP_201_CREATED, summary="Create Array State Snapshot")
    def create_sim_snapshot(req: Optional[CreateSnapshotSimRequest] = None):
        try:
            sid = req.snapshotId if req and req.snapshotId else None
            desc = req.description if req and req.description else ""
            snap = SnapshotEngine.create_snapshot(txn_engine.state, snapshot_id=sid, description=desc)
            return snap
        except Exception as e:
            raise create_http_error(e)

    @app.post("/sim/v1/snapshots/restore", summary="Atomically Restore Array State Snapshot")
    def restore_sim_snapshot(req: RestoreSnapshotSimRequest):
        try:
            SnapshotEngine.restore_snapshot(txn_engine.state, req.snapshotData)
            return {"status": "RESTORED", "schema_version": req.snapshotData.get("schema_version")}
        except Exception as e:
            raise create_http_error(e)

    # Replay Endpoint
    @app.post("/sim/v1/replay", summary="Execute Deterministic Replay Sequence")
    def execute_replay(req: ReplayRequest):
        try:
            records = [ReplayRecord.from_dict(r) for r in req.records]
            res = replay.replay_sequence(txn_engine.state, records, fault_engine=faults)
            return res
        except Exception as e:
            raise create_http_error(e)

    # Scenario Endpoints
    @app.get("/sim/v1/scenarios", summary="List Scenario Catalog")
    def list_scenarios():
        return scenarios.registry.list_scenarios()

    @app.get("/sim/v1/scenarios/{scenarioId}", summary="Get Scenario Details")
    def get_scenario(scenarioId: str):
        scn = scenarios.registry.get_scenario(scenarioId)
        if not scn:
            raise HTTPException(status_code=404, detail={"message": f"Scenario '{scenarioId}' not found"})
        return scn.to_dict()

    @app.post("/sim/v1/scenarios/{scenarioId}/start", summary="Start Scenario Execution")
    def start_scenario(scenarioId: str):
        try:
            scenarios.initialize(scenarioId, txn_engine.state, faults, txn_engine.clock)
            scenarios.start()
            return {"scenarioId": scenarioId, "status": scenarios.state.value}
        except Exception as e:
            raise create_http_error(e)

    # Training Session Endpoints
    @app.post("/sim/v1/training/sessions", status_code=status.HTTP_201_CREATED, summary="Create Training Session")
    def create_training_session(req: CreateTrainingSessionRequest):
        try:
            ses = training.create_session(req.scenarioId, req.traineeId, txn_engine.state)
            training.start_session(ses.session_id)
            return ses.to_dict()
        except Exception as e:
            raise create_http_error(e)

    @app.get("/sim/v1/training/sessions", summary="List Training Sessions")
    def list_training_sessions():
        return training.list_sessions()

    @app.post("/sim/v1/training/sessions/{sessionId}/action", summary="Record Training Action")
    def record_training_action(sessionId: str, req: RecordSessionActionRequest):
        try:
            res = training.record_session_action(sessionId, req.interface, req.operation, req.details)
            return res
        except Exception as e:
            raise create_http_error(e)

    @app.post("/sim/v1/training/sessions/{sessionId}/evaluate", summary="Evaluate Training Session Score")
    def evaluate_training_session(sessionId: str):
        try:
            score = training.evaluate_session(sessionId, txn_engine.state)
            return score.to_dict()
        except Exception as e:
            raise create_http_error(e)

    return app

