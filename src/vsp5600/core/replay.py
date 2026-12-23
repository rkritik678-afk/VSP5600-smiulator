"""Deterministic Replay Engine for VSP 5600 Simulator (Phase 7).

Provides recording, serialization, and deterministic re-execution of operational sequences
(CCI commands, REST requests, simulator-control operations, fault injection/recovery, clock advances).
Ensures Replay(S, O) produces canonical state equivalent to Execute(S, O).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from vsp5600.core.clock import SimulationClock
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.faults.models import FaultType


@dataclass
class ReplayRecord:
    """Represents a recorded operational event or command for replay."""

    record_id: str
    simulation_time: int
    interface_type: str  # "CCI", "REST", "SIM_CONTROL", "FAULT", "CLOCK"
    operation: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    expected_status: str = "SUCCESS"  # "SUCCESS", "ERROR"
    result_summary: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to sanitized dictionary (never containing secrets/passwords)."""
        sanitized_params = {}
        sensitive_keys = {"password", "secret", "token", "auth", "session_token", "credential"}
        for k, v in self.parameters.items():
            if any(s in k.lower() for s in sensitive_keys):
                sanitized_params[k] = "[REDACTED]"
            else:
                sanitized_params[k] = v

        return {
            "record_id": self.record_id,
            "simulation_time": self.simulation_time,
            "interface_type": self.interface_type,
            "operation": self.operation,
            "parameters": sanitized_params,
            "expected_status": self.expected_status,
            "result_summary": self.result_summary or {},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ReplayRecord:
        return cls(
            record_id=data["record_id"],
            simulation_time=data["simulation_time"],
            interface_type=data["interface_type"],
            operation=data["operation"],
            parameters=data.get("parameters", {}),
            expected_status=data.get("expected_status", "SUCCESS"),
            result_summary=data.get("result_summary"),
        )


class ReplayEngine:
    """Manages recording of operations and deterministic re-execution."""

    def __init__(self, clock: Optional[SimulationClock] = None):
        self.clock = clock or SimulationClock()
        self._records: List[ReplayRecord] = []
        self._record_seq: int = 0

    def record_operation(
        self,
        interface_type: str,
        operation: str,
        parameters: Dict[str, Any],
        expected_status: str = "SUCCESS",
        result_summary: Optional[Dict[str, Any]] = None,
    ) -> ReplayRecord:
        """Record an operation deterministically."""
        self._record_seq += 1
        rec_id = f"REC-{self._record_seq:06d}"
        sim_time = self.clock.now()

        rec = ReplayRecord(
            record_id=rec_id,
            simulation_time=sim_time,
            interface_type=interface_type,
            operation=operation,
            parameters=parameters,
            expected_status=expected_status,
            result_summary=result_summary,
        )
        self._records.append(rec)
        return rec

    def get_records(self) -> List[ReplayRecord]:
        """Return all recorded operations."""
        return list(self._records)

    def export_records_json(self) -> str:
        """Export replay log as deterministic JSON string."""
        return json.dumps([r.to_dict() for r in self._records], indent=2, sort_keys=True)

    def clear(self) -> None:
        """Clear recorded log."""
        self._records.clear()
        self._record_seq = 0

    def replay_sequence(
        self,
        state_tree: CanonicalStateTree,
        records: List[ReplayRecord],
        fault_engine: Optional[Any] = None,
        cci_service: Optional[Any] = None,
        rest_client: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Replay a sequence of records against state_tree deterministically."""
        results: List[Dict[str, Any]] = []
        success_count = 0
        error_count = 0

        for rec in records:
            # Sync clock to record time if clock is provided
            target_time = (self.clock.start_time + rec.simulation_time) if rec.simulation_time < self.clock.start_time else rec.simulation_time
            if target_time > self.clock.now():
                self.clock.advance(target_time - self.clock.now())

            op_res: Dict[str, Any] = {
                "record_id": rec.record_id,
                "interface_type": rec.interface_type,
                "operation": rec.operation,
                "status": "SUCCESS",
                "details": None,
            }

            try:
                if rec.interface_type == "CLOCK":
                    delta = rec.parameters.get("advance_seconds", 0)
                    self.clock.advance(delta)
                    if fault_engine:
                        fault_engine.check_scheduled_faults(self.clock.now())
                    op_res["details"] = {"clock_now": self.clock.now()}

                elif rec.interface_type == "FAULT":
                    if not fault_engine:
                        raise RuntimeError("FaultEngine required to replay FAULT record")
                    if rec.operation == "inject":
                        ft = rec.parameters["fault_type"]
                        if isinstance(ft, str):
                            ft = FaultType(ft)
                        injected = fault_engine.inject_fault(
                            fault_type=ft,
                            target_id=str(rec.parameters.get("target_id", "")),
                            parameters=rec.parameters.get("parameters"),
                            severity=rec.parameters.get("severity"),
                            duration=rec.parameters.get("duration"),
                            scenario_id=rec.parameters.get("scenario_id"),
                        )
                        op_res["details"] = {"fault_id": injected.fault_id if hasattr(injected, "fault_id") else injected}
                    elif rec.operation == "recover":
                        res = fault_engine.recover_fault(
                            fault_id=rec.parameters["fault_id"],
                            recovery_type=rec.parameters.get("recovery_type"),
                        )
                        op_res["details"] = {"recovered": getattr(res, "fault_id", str(res))}

                elif rec.interface_type == "SIM_CONTROL":
                    if rec.operation == "advance_clock":
                        delta = rec.parameters.get("delta", 0)
                        self.clock.advance(delta)
                        if fault_engine:
                            fault_engine.check_scheduled_faults(self.clock.now())
                        op_res["details"] = {"clock_now": self.clock.now()}

                elif rec.interface_type == "CCI":
                    if not cci_service:
                        raise RuntimeError("CCI service required to replay CCI record")
                    cmd_line = rec.parameters.get("command_line", "")
                    # Execute CCI command
                    cmd_res = cci_service.execute_command(cmd_line)
                    op_res["details"] = {"returncode": getattr(cmd_res, "returncode", 0)}

                elif rec.interface_type == "REST":
                    if not rest_client:
                        raise RuntimeError("REST client required to replay REST record")
                    method = rec.parameters.get("method", "GET").upper()
                    url = rec.parameters.get("url", "/")
                    body = rec.parameters.get("body")
                    resp = rest_client.request(method=method, url=url, json=body)
                    op_res["details"] = {"status_code": getattr(resp, "status_code", 200)}

                success_count += 1
            except Exception as ex:
                op_res["status"] = "ERROR"
                op_res["error"] = str(ex)
                error_count += 1

            results.append(op_res)

        return {
            "total_records": len(records),
            "success_count": success_count,
            "error_count": error_count,
            "results": results,
            "final_state_hash": SnapshotEngine.compute_state_hash(state_tree),
            "final_sim_time": self.clock.now(),
        }
