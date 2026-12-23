"""Trainee UI Read Models and Real-Time WebSocket Adapter for Hitachi VSP 5600.

Implements contracts/trainee-ui.openapi.json, contracts/events.md, and contracts/cci-terminal.md.
Provides authoritative read-only projections of the CanonicalStateTree and interactive CCI sessions.
"""

import asyncio
from dataclasses import asdict
import json
import logging
from typing import Any, Dict, List, Optional, Set
from fastapi import APIRouter, Header, HTTPException, WebSocket, WebSocketDisconnect

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.core.state import CanonicalStateTree, seed_demo_topology
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.connectivity.validation import normalize_wwn
from vsp5600.domain.events.models import EventSeverity, SimulatorEvent, SimulatorEventBus
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.monitoring.performance import PerformanceSimulationEngine, WorkloadProfile
from vsp5600.domain.services.auth_service import AuthService

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket subscriber connections."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        dead = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                dead.append(connection)
        for d in dead:
            self.active_connections.discard(d)


def create_trainee_router(
    txn_engine: TransactionEngine,
    event_bus: SimulatorEventBus,
    monitoring_engine: Optional[MonitoringEngine] = None,
    performance_engine: Optional[PerformanceSimulationEngine] = None,
    auth_service: Optional[AuthService] = None,
) -> APIRouter:
    router = APIRouter()
    auth = auth_service or AuthService()
    monitoring = monitoring_engine or MonitoringEngine(txn_engine.state, event_bus=event_bus)
    perf_engine = performance_engine or PerformanceSimulationEngine(txn_engine.state)
    cci_adapter = CciAdapter(txn_engine, auth_service=auth, event_bus=event_bus)
    event_mgr = ConnectionManager()
    main_loop: Dict[str, Optional[asyncio.AbstractEventLoop]] = {"loop": None}

    def _emit_topic_event(topic_component: str, event_type: str, resource_type: str, resource_id: str, description: str, severity: EventSeverity = EventSeverity.INFO):
        evt = SimulatorEvent(
            event_id=f"EVT-UI-{len(txn_engine.state.events) + 1:06d}",
            event_sequence=len(txn_engine.state.events) + 1,
            simulation_time=txn_engine.clock.current_time,
            event_type=event_type,
            source_component=topic_component,
            resource_type=resource_type,
            resource_id=str(resource_id),
            severity=severity,
            description=description,
        )
        txn_engine.state.events.append(evt.to_dict())
        event_bus.publish(evt)

    # Thread-safe hook: broadcasts events emitted from sync FastAPI threadpool routes onto /ws/events
    def on_sim_event(event: SimulatorEvent):
        if event.event_type == "clock.ticked":
            perf_engine.record_sample(event.simulation_time or txn_engine.clock.current_time)
        src = (event.source_component or "general").lower()
        if "fault" in src:
            topic = "faults"
        elif "hardware" in src or "fru" in src:
            topic = "hardware"
        elif "port" in src or "connect" in src or "host" in src:
            topic = "connectivity"
        elif "storage" in src or "ldev" in src or "pool" in src:
            topic = "storage"
        elif "repl" in src or "shadow" in src or "thin" in src or "truecopy" in src or "ur" in src or "gad" in src:
            topic = "replication"
        elif "monitor" in src or "alert" in src or "sim" in src:
            topic = "monitoring"
        elif "train" in src or "scenario" in src:
            topic = "training"
        elif "clock" in src or "simulation" in src:
            topic = "simulation"
        else:
            topic = src

        payload = {
            "version": 1,
            "topic": topic,
            "event_type": event.event_type,
            "timestamp": event.simulation_time or txn_engine.clock.current_time,
            "payload": event.to_dict(),
        }
        try:
            running_loop = None
            try:
                running_loop = asyncio.get_running_loop()
            except RuntimeError:
                running_loop = None

            if running_loop is not None and running_loop.is_running():
                running_loop.create_task(event_mgr.broadcast(payload))
            elif main_loop["loop"] is not None and main_loop["loop"].is_running():
                asyncio.run_coroutine_threadsafe(event_mgr.broadcast(payload), main_loop["loop"])
        except Exception:
            pass

    event_bus.subscribe(on_sim_event)

    # ─── WebSocket Endpoints ──────────────────────────────────────────────────

    @router.websocket("/ws/events")
    async def websocket_events(websocket: WebSocket):
        main_loop["loop"] = asyncio.get_running_loop()
        await event_mgr.connect(websocket)
        try:
            # Send initial greeting
            await websocket.send_json({
                "version": 1,
                "topic": "simulation",
                "event_type": "connection.ready",
                "timestamp": txn_engine.clock.current_time,
                "payload": {"status": "CONNECTED", "model": "VSP 5600"},
            })
            while True:
                # Keep alive / listen for client ping
                data = await websocket.receive_text()
                try:
                    msg = json.loads(data)
                    if msg.get("type") == "ping":
                        await websocket.send_json({"type": "pong", "timestamp": txn_engine.clock.current_time})
                except Exception:
                    pass
        except WebSocketDisconnect:
            event_mgr.disconnect(websocket)
        except Exception:
            event_mgr.disconnect(websocket)

    @router.websocket("/ws/cci")
    async def websocket_cci(websocket: WebSocket):
        await websocket.accept()
        try:
            # Send initial HORCM banner (uses reference SVOS version rather than fabricated firmware)
            svos = getattr(txn_engine.state.system, "svos_version", "9.8.6")
            banner = f"HORCMINST=0  PORT=CL1-A  LDEV=00:00  SERIAL={txn_engine.state.system.serial_number}  PROD={txn_engine.state.system.model}  SVOS_REF={svos}\r\n"
            await websocket.send_json({"type": "stdout", "data": banner})

            while True:
                data = await websocket.receive_text()
                try:
                    msg = json.loads(data)
                    msg_type = msg.get("type")

                    if msg_type == "exec":
                        cmd = msg.get("cmd", "")
                        exit_code, stdout, stderr = cci_adapter.execute_command(cmd)
                        if stdout:
                            await websocket.send_json({"type": "stdout", "data": stdout})
                        if stderr:
                            await websocket.send_json({"type": "stderr", "data": stderr})
                        await websocket.send_json({"type": "exit", "code": exit_code})
                    elif msg_type == "stdin":
                        cmd_line = msg.get("data", "")
                        exit_code, stdout, stderr = cci_adapter.execute_command(cmd_line)
                        if stdout:
                            await websocket.send_json({"type": "stdout", "data": stdout})
                        if stderr:
                            await websocket.send_json({"type": "stderr", "data": stderr})
                        await websocket.send_json({"type": "exit", "code": exit_code})
                    elif msg_type == "resize":
                        pass
                except Exception as e:
                    await websocket.send_json({"type": "stderr", "data": f"horcm error: {str(e)}\r\n"})
                    await websocket.send_json({"type": "exit", "code": 1})
        except WebSocketDisconnect:
            pass
        except Exception:
            pass

    # ─── Trainee Read Models ──────────────────────────────────────────────────

    @router.get("/api/v1/trainee/overview")
    def get_overview() -> Dict[str, Any]:
        state = txn_engine.state
        health = monitoring.generate_health_report(txn_engine.clock.current_time)
        return {
            "model": state.system.model,
            "serial": state.system.serial_number,
            "overall_status": health.system_status.value if hasattr(health.system_status, "value") else str(health.system_status),
            "clock_time": txn_engine.clock.current_time,
            "ldev_count": len(state.storage.ldevs),
            "pool_count": len(state.storage.pools),
            "port_count": len(state.connectivity.ports),
            "active_alerts": health.active_alerts_count,
            "recent_events_count": health.recent_events_count,
            "shared_lab_mode": True,
            "subsystems": {
                "hardware": health.hardware.status.value if hasattr(health.hardware.status, "value") else str(health.hardware.status),
                "storage": health.storage.status.value if hasattr(health.storage.status, "value") else str(health.storage.status),
                "connectivity": health.connectivity.status.value if hasattr(health.connectivity.status, "value") else str(health.connectivity.status),
                "replication": health.replication.status.value if hasattr(health.replication.status, "value") else str(health.replication.status),
            },
        }

    @router.get("/api/v1/trainee/hardware")
    def get_hardware() -> Dict[str, Any]:
        hw = txn_engine.state.hardware
        components = []

        # Chassis
        ch = hw.chassis
        components.append({
            "component_id": ch.chassis_id,
            "component_type": "CHASSIS",
            "parent_id": None,
            "chassis_id": 1,
            "slot_id": None,
            "status": ch.status.value if hasattr(ch.status, "value") else str(ch.status),
            "led_state": "GREEN" if (ch.status.value if hasattr(ch.status, "value") else ch.status) == "NORMAL" else "AMBER",
            "is_fru": False,
        })

        # Nodes
        nodes_out = []
        for nid, node in hw.nodes.items():
            st_val = node.status.value if hasattr(node.status, "value") else str(node.status)
            nodes_out.append({
                "node_id": str(node.node_id),
                "status": st_val,
                "psu_count": 2,
                "fan_count": 4,
            })
            components.append({
                "component_id": f"NODE-{node.node_id}",
                "component_type": "CONTROLLER_NODE",
                "parent_id": ch.chassis_id,
                "chassis_id": 1,
                "slot_id": str(node.node_id),
                "status": st_val,
                "led_state": "GREEN" if st_val == "NORMAL" else "AMBER",
                "is_fru": True,
            })

        # Drive boxes
        dboxes_out = []
        for bid, db in hw.drive_boxes.items():
            st_val = db.status.value if hasattr(db.status, "value") else str(db.status)
            dboxes_out.append({
                "box_id": db.box_id,
                "slot_count": db.max_slots or 24,
                "drive_count": len(db.installed_drives),
                "status": st_val,
            })
            components.append({
                "component_id": db.box_id,
                "component_type": "DRIVE_BOX",
                "parent_id": None,
                "chassis_id": 2,
                "slot_id": None,
                "status": st_val,
                "led_state": "GREEN" if st_val == "NORMAL" else "AMBER",
                "is_fru": False,
            })

        # Physical drives
        for did, drive in hw.drives.items():
            st_val = drive.status.value if hasattr(drive.status, "value") else str(drive.status)
            fam_val = drive.family.value if hasattr(drive.family, "value") else str(drive.family)
            components.append({
                "component_id": drive.drive_id,
                "component_type": "DRIVE",
                "parent_id": drive.box_id,
                "chassis_id": 2,
                "slot_id": f"SLOT-{drive.slot_number}",
                "status": st_val,
                "led_state": "GREEN" if st_val == "NORMAL" else "AMBER",
                "is_fru": True,
                "details": {
                    "family": fam_val,
                    "capacity_bytes": drive.capacity_bytes,
                    "parity_group_id": drive.parity_group_id,
                },
            })

        return {
            "chassis_count": 1,
            "nodes": nodes_out,
            "drive_boxes": dboxes_out,
            "components": components,
        }

    @router.get("/api/v1/trainee/storage")
    def get_storage() -> Dict[str, Any]:
        st = txn_engine.state.storage
        pools_out = []
        for pid, pool in st.pools.items():
            used = pool.used_capacity_bytes
            total = pool.total_capacity_bytes or 1
            pools_out.append({
                "pool_id": pool.pool_id,
                "pool_name": pool.pool_name,
                "pool_type": pool.pool_type.value if hasattr(pool.pool_type, "value") else str(pool.pool_type),
                "total_capacity_bytes": pool.total_capacity_bytes,
                "used_capacity_bytes": pool.used_capacity_bytes,
                "usage_rate": round((used / total) * 100, 2),
                "warning_threshold": pool.warning_threshold_pct,
                "depletion_threshold": pool.depletion_threshold_pct,
                "status": pool.status.value if hasattr(pool.status, "value") else str(pool.status),
                "backing_parity_group_ids": list(getattr(pool, "backing_parity_group_ids", [])),
                "bound_ldev_count": len(pool.bound_ldev_ids),
            })

        pgs_out = []
        for pgid, pg in st.parity_groups.items():
            pgs_out.append({
                "parity_group_id": pg.pg_id,
                "raid_level": pg.raid_level if isinstance(pg.raid_level, str) else str(pg.raid_level),
                "layout": getattr(pg, "layout", ""),
                "drive_type": pg.drive_family.value if hasattr(pg.drive_family, "value") else str(pg.drive_family),
                "total_capacity_bytes": pg.total_capacity_bytes,
                "available_capacity_bytes": pg.available_capacity_bytes,
                "drive_count": len(pg.drive_ids),
                "drive_ids": list(pg.drive_ids),
                "clpr_id": getattr(pg, "clpr_id", 0),
                "resource_group_id": getattr(pg, "resource_group_id", 0),
                "bound_ldev_count": len(pg.bound_ldev_ids),
                "status": pg.status.value if hasattr(pg.status, "value") else str(pg.status),
            })

        # Compute real mapped port counts per LDEV from host groups
        ldev_ports: Dict[int, Set[str]] = {}
        for hg in txn_engine.state.connectivity.host_groups.values():
            for lm in hg.lun_mappings.values():
                ldev_ports.setdefault(lm.ldev_id, set()).add(hg.port_id)

        ldevs_out = []
        for lid, ldev in st.ldevs.items():
            ldevs_out.append({
                "ldev_id": ldev.ldev_id,
                "ldev_name": ldev.name,
                "capacity_blocks": ldev.size_bytes // 512,
                "capacity_bytes": ldev.size_bytes,
                "status": ldev.status.value if hasattr(ldev.status, "value") else str(ldev.status),
                "pool_id": ldev.pool_id,
                "parity_group_id": ldev.parity_group_id,
                "emulation_type": ldev.emulation_type,
                "num_ports": len(ldev_ports.get(ldev.ldev_id, set())),
                "is_command_device": ldev.is_command_device,
                "is_pool_vol": getattr(ldev, "is_pool_vol", False),
                "is_external": getattr(ldev, "is_external", False),
                "external_mapping_id": getattr(ldev, "external_mapping_id", None),
                "clpr_id": getattr(ldev, "clpr_id", 0),
            })

        return {
            "pools": pools_out,
            "parity_groups": pgs_out,
            "ldevs": ldevs_out,
            "resource_groups": [
                {"id": rg.resource_group_id, "name": rg.name, "ldev_ids": list(rg.assigned_ldev_ids)}
                for rg in st.resource_groups.values()
            ],
            "vsm_instances": [
                {"vsm_id": v.vsm_id, "vsm_name": v.vsm_name, "serial": v.virtual_serial_number}
                for v in st.vsms.values()
            ],
        }

    @router.get("/api/v1/trainee/ports")
    def get_ports() -> List[Dict[str, Any]]:
        conn = txn_engine.state.connectivity
        hg_counts: Dict[str, int] = {}
        for hg in conn.host_groups.values():
            hg_counts[hg.port_id] = hg_counts.get(hg.port_id, 0) + 1
        ports_out = []
        for pid, port in conn.ports.items():
            raw_speed = getattr(port, "speed", 32)
            speed_str = raw_speed.value if hasattr(raw_speed, "value") else str(raw_speed)
            speed_num = int("".join(ch for ch in speed_str if ch.isdigit()) or 0)
            p_attr = getattr(port, "port_attribute", "Target")
            p_conn = getattr(port, "connection_type", "P-to-P")
            ports_out.append({
                "port_id": port.port_id,
                "protocol": port.protocol.value if hasattr(port.protocol, "value") else str(port.protocol),
                "speed": speed_str,
                "speed_gbps": speed_num,
                "status": port.state.value if hasattr(port.state, "value") else str(port.state),
                "wwn": port.wwn or f"50:06:0e:80:{pid}",
                "port_attribute": p_attr.value if hasattr(p_attr, "value") else str(p_attr),
                "port_security_enabled": bool(getattr(port, "port_security_enabled", True)),
                "fabric_mode": bool(getattr(port, "fabric_mode", True)),
                "connection_type": p_conn.value if hasattr(p_conn, "value") else str(p_conn),
                "host_group_count": max(len(port.host_group_ids), hg_counts.get(port.port_id, 0)),
            })
        return ports_out

    @router.get("/api/v1/trainee/hosts")
    def get_hosts() -> List[Dict[str, Any]]:
        from vsp5600.domain.host.simulator import HostVisibilityEngine
        state = txn_engine.state
        conn = state.connectivity
        hg_out = []
        for hg in conn.host_groups.values():
            init_statuses = [
                HostVisibilityEngine.evaluate_wwn_login_status(
                    hg.port_id, hg.host_group_id, wwn, conn, state.storage, state.host
                )
                for wwn in hg.registered_initiators
            ]
            # Derive overall HG status from initiators / port connectivity
            port = conn.ports.get(hg.port_id)
            if not init_statuses:
                hg_login_status = "Logged Out"
            elif any(s["is_logged_in"] for s in init_statuses):
                hg_login_status = "Logged In"
            else:
                hg_login_status = "Logged Out"
            hg_out.append({
                "port_id": hg.port_id,
                "port_state": port.state.value if port else "UNKNOWN",
                "host_group_id": hg.host_group_id,
                "host_group_name": hg.name,
                "host_mode": hg.host_mode.value if hasattr(hg.host_mode, "value") else str(hg.host_mode),
                "host_mode_options": list(hg.host_mode_options),
                "initiator_wwns": list(hg.registered_initiators),
                "initiator_statuses": init_statuses,
                "login_status": hg_login_status,
                "lun_mappings": [
                    {"lun_id": lun.lun_id, "ldev_id": lun.ldev_id}
                    for lun in hg.lun_mappings.values()
                ],
            })
        return hg_out

    @router.post("/api/v1/trainee/hosts/map-lun")
    def map_lun(req: Dict[str, Any]) -> Dict[str, Any]:
        port_id = str(req.get("port_id") or "CL1-A").strip()
        hg_id_raw = req.get("host_group_id", 0)
        try:
            hg_id = int(hg_id_raw)
        except (ValueError, TypeError):
            hg_id = 0

        if ":" in port_id:
            parts = port_id.split(":")
            port_id = parts[0].strip()
            try:
                hg_id = int(parts[1])
            except (ValueError, TypeError):
                pass

        try:
            lun_id = int(req.get("lun_id", 0))
            ldev_id = int(req.get("ldev_id", 0))
        except (ValueError, TypeError):
            return {"success": False, "error": "Invalid LUN ID or LDEV ID (must be integer)."}
        if hg_id < 0:
            return {"success": False, "error": f"Invalid host_group_id {hg_id} (must be >= 0)."}
        if lun_id < 0:
            return {"success": False, "error": f"Invalid LUN ID {lun_id} (must be >= 0)."}
        if port_id not in txn_engine.state.connectivity.ports:
            return {"success": False, "error": f"Port '{port_id}' does not exist."}
        if ldev_id not in txn_engine.state.storage.ldevs:
            return {"success": False, "error": f"LDEV 0x{ldev_id:04X} ({ldev_id}) does not exist."}

        hg_key = f"{port_id}:{hg_id}"
        try:
            if hg_key not in txn_engine.state.connectivity.host_groups:
                txn_engine.execute_create_host_group(
                    port_id=port_id,
                    host_group_id=hg_id,
                    name=f"HG_{port_id}_{hg_id}",
                    caller_interface="TRAINEE_UI",
                )
            txn_engine.execute_add_lun_mapping(
                port_id=port_id,
                host_group_id=hg_id,
                lun_id=lun_id,
                ldev_id=ldev_id,
                caller_interface="TRAINEE_UI",
            )
        except Exception as exc:
            return {"success": False, "error": str(exc)}

        _emit_topic_event("connectivity", "connectivity.lun_mapped", "LUN_MAPPING", f"{port_id}:{hg_id}:{lun_id}", f"Mapped LUN {lun_id} -> LDEV 0x{ldev_id:04X} on {port_id}:{hg_id}")
        return {"success": True, "message": f"Mapped LUN {lun_id} -> LDEV {ldev_id} on {port_id}:{hg_id}"}

    @router.post("/api/v1/trainee/hosts/unmap-lun")
    def unmap_lun(req: Dict[str, Any]) -> Dict[str, Any]:
        port_id = str(req.get("port_id") or "").strip()
        try:
            hg_id = int(req.get("host_group_id", 0))
            lun_id = int(req.get("lun_id", 0))
        except (ValueError, TypeError):
            return {"success": False, "error": "Invalid host_group_id or lun_id."}
        hg_key = f"{port_id}:{hg_id}"
        try:
            txn_engine.execute_delete_lun_mapping(
                port_id=port_id,
                host_group_id=hg_id,
                lun_id=lun_id,
                caller_interface="TRAINEE_UI",
            )
        except Exception as exc:
            return {"success": False, "error": str(exc)}
        _emit_topic_event("connectivity", "connectivity.lun_unmapped", "LUN_MAPPING", f"{hg_key}:{lun_id}", f"Unmapped LUN {lun_id} from {hg_key}")
        return {"success": True, "message": f"Unmapped LUN {lun_id} from {hg_key}"}

    @router.post("/api/v1/trainee/hosts/register-initiator")
    def register_initiator(req: Dict[str, Any]) -> Dict[str, Any]:
        port_id = str(req.get("port_id") or "CL1-A").strip()
        hg_id_raw = req.get("host_group_id", 0)
        try:
            hg_id = int(hg_id_raw)
        except (ValueError, TypeError):
            hg_id = 0

        if ":" in port_id:
            parts = port_id.split(":")
            port_id = parts[0].strip()
            try:
                hg_id = int(parts[1])
            except (ValueError, TypeError):
                pass

        raw_wwn = str(req.get("initiator_wwn") or "").strip()
        if hg_id < 0:
            return {"success": False, "error": f"Invalid host_group_id {hg_id} (must be >= 0)."}
        if port_id not in txn_engine.state.connectivity.ports:
            return {"success": False, "error": f"Port '{port_id}' does not exist."}
        if not raw_wwn:
            return {"success": False, "error": "Initiator WWPN cannot be empty."}
        try:
            initiator_wwn = normalize_wwn(raw_wwn)
        except Exception as exc:
            return {"success": False, "error": str(exc)}

        hg_key = f"{port_id}:{hg_id}"
        try:
            if hg_key not in txn_engine.state.connectivity.host_groups:
                txn_engine.execute_create_host_group(
                    port_id=port_id,
                    host_group_id=hg_id,
                    name=f"HG_{port_id}_{hg_id}",
                    caller_interface="TRAINEE_UI",
                )
            txn_engine.execute_register_initiator(
                port_id=port_id,
                host_group_id=hg_id,
                initiator_id=initiator_wwn,
                caller_interface="TRAINEE_UI",
            )
        except Exception as exc:
            return {"success": False, "error": str(exc)}

        _emit_topic_event("connectivity", "connectivity.initiator_registered", "HOST_GROUP", hg_key, f"Registered initiator {initiator_wwn} on {hg_key}")
        return {"success": True, "message": f"Registered initiator {initiator_wwn} on {port_id}:{hg_id}"}


    @router.get("/api/v1/trainee/host-simulator")
    def get_host_simulator() -> Dict[str, Any]:
        from vsp5600.domain.host.simulator import HostVisibilityEngine
        state = txn_engine.state
        hosts_data = []
        for h in state.host.hosts.values():
            devices = HostVisibilityEngine.discover_visible_devices(
                h.host_id, state.connectivity, state.storage, state.host
            )
            
            paths_out = []
            all_mp_states = []
            for dev in devices.values():
                all_mp_states.append(dev.multipath_state.value)
                for p in dev.paths:
                    paths_out.append({
                        "path_id": p.path_id,
                        "port_id": p.port_id,
                        "ldev_id": p.ldev_id,
                        "status": p.state.value,
                        "is_preferred": p.alua_state == "Active/Optimized"
                    })
            
            if not devices:
                mp_status = "NO_PATHS"
            elif all(s == "FULLY_AVAILABLE" for s in all_mp_states):
                mp_status = "ACTIVE_OPTIMIZED"
            elif any(s == "DEGRADED" for s in all_mp_states):
                mp_status = "DEGRADED"
            elif all(s == "UNAVAILABLE" for s in all_mp_states):
                mp_status = "ALL_PATHS_DOWN"
            else:
                mp_status = "ACTIVE_OPTIMIZED"

            hbas_out = []
            for init_id in h.initiator_ids:
                wwn_eval = HostVisibilityEngine.evaluate_wwn_across_fabric(
                    init_id, state.connectivity, state.storage, state.host
                )
                hbas_out.append({
                    "hba_id": f"HBA-{init_id[-4:]}",
                    "port_wwn": init_id,
                    "wwn": init_id,
                    "status": "ONLINE" if wwn_eval["is_logged_in"] else "OFFLINE",
                    "login_status": wwn_eval["status"],
                    "connectivity_state": wwn_eval["connectivity_state"],
                    "reason": wwn_eval["reason"],
                })

            host_login_status = "Logged In" if any(b["login_status"] == "Logged In" for b in hbas_out) else "Logged Out"

            hosts_data.append({
                "host_id": h.host_id,
                "host_name": h.name or h.host_id,
                "os_type": h.os_profile,
                "hbas": hbas_out,
                "paths": paths_out,
                "multipath_status": mp_status,
                "login_status": host_login_status,
                "visible_devices_count": len(devices),
            })
        return {"hosts": hosts_data}

    @router.get("/api/v1/trainee/replication")
    def get_replication() -> Dict[str, Any]:
        repl = txn_engine.state.replication
        return {
            "shadowimage_pairs": [p.to_dict() if hasattr(p, "to_dict") else asdict(p) for p in repl.shadowimage_pairs.values()],
            "thinimage_pairs": [p.to_dict() if hasattr(p, "to_dict") else asdict(p) for p in repl.thinimage_pairs.values()],
            "truecopy_pairs": [p.to_dict() if hasattr(p, "to_dict") else asdict(p) for p in repl.truecopy_pairs.values()],
            "ur_pairs": [p.to_dict() if hasattr(p, "to_dict") else asdict(p) for p in repl.ur_pairs.values()],
            "gad_pairs": [p.to_dict() if hasattr(p, "to_dict") else asdict(p) for p in repl.gad_pairs.values()],
            "journals": [j.to_dict() if hasattr(j, "to_dict") else asdict(j) for j in repl.ur_journals.values()],
            "quorums": [q.to_dict() if hasattr(q, "to_dict") else asdict(q) for q in repl.gad_quorums.values()],
        }

    @router.get("/api/v1/trainee/monitoring")
    def get_monitoring() -> Dict[str, Any]:
        return monitoring.generate_health_report(txn_engine.clock.current_time).to_dict()

    @router.get("/api/v1/trainee/performance")
    def get_performance() -> Dict[str, Any]:
        return perf_engine.get_snapshot(txn_engine.clock.current_time)

    @router.post("/api/v1/trainee/performance/workload")
    def set_performance_workload(req: Dict[str, Any]) -> Dict[str, Any]:
        raw_profile = str(req.get("profile", "MIXED")).upper()
        try:
            profile = WorkloadProfile(raw_profile)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail={"message": f"Invalid workload profile '{raw_profile}'. Valid profiles: {[p.value for p in WorkloadProfile]}"}
            )
        perf_engine.set_workload(
            profile=profile,
            read_ratio=req.get("read_ratio"),
            block_size_kb=req.get("block_size_kb"),
            queue_depth=req.get("queue_depth"),
            base_iops_per_lun=req.get("base_iops_per_lun"),
        )
        perf_engine.record_sample(txn_engine.clock.current_time)
        txn_engine.state.audit_journal.append({
            "tx_id": f"tx_ui_workload_{len(txn_engine.state.audit_journal) + 1}",
            "timestamp": txn_engine.clock.current_time,
            "interface": "TRAINEE_UI",
            "command": "SET_WORKLOAD_PROFILE",
            "target": profile.value,
            "details": f"Performance workload profile set to {profile.value}.",
            "status": "SUCCESS",
        })
        return perf_engine.get_snapshot(txn_engine.clock.current_time)

    @router.post("/api/v1/trainee/performance/sample")
    def record_performance_sample() -> Dict[str, Any]:
        sample = perf_engine.record_sample(txn_engine.clock.current_time)
        return {
            "sample": sample.to_dict(),
            "history_count": len(perf_engine.history),
            "classification": "SIMULATOR_MODEL_ESTIMATE",
        }

    @router.get("/api/v1/trainee/alerts")
    def get_alerts() -> List[Dict[str, Any]]:
        return [a.to_dict() for a in monitoring.list_active_alerts(current_time=txn_engine.clock.current_time)]

    @router.get("/api/v1/trainee/sims")
    def get_sims() -> List[Dict[str, Any]]:
        combined = [e.to_dict() for e in event_bus.get_events()]
        seen_ids = {str(e.get("event_id")) for e in combined if e.get("event_id")}
        for ev in txn_engine.state.events:
            eid = str(ev.get("event_id", ""))
            if not eid or eid not in seen_ids:
                combined.append(ev)
                if eid:
                    seen_ids.add(eid)
        combined.sort(key=lambda x: float(x.get("simulation_time") or x.get("timestamp") or 0), reverse=True)
        return combined

    # ─── Trainee Auth Endpoints (backed by authoritative AuthService) ─────────

    @router.post("/api/v1/trainee/auth/login")
    def trainee_login(req: Dict[str, Any]) -> Dict[str, Any]:
        username = str(req.get("username") or req.get("userId") or "").strip()
        password = str(req.get("password") or "")
        if not username or not password:
            raise HTTPException(status_code=401, detail={"message": "username and password are required"})
        try:
            session = auth.create_rest_session(username, password, txn_engine.clock.current_time)
            user = auth.get_user(username)
            txn_engine.state.audit_journal.append({
                "tx_id": f"tx_auth_login_{session.session_id}",
                "timestamp": txn_engine.clock.current_time,
                "interface": "AUTH",
                "command": "LOGIN",
                "target": username,
                "details": f"Authenticated session {session.session_id} created for '{username}'.",
                "status": "SUCCESS",
            })
            return {
                "token": session.token,
                "session_id": session.session_id,
                "username": session.username,
                "groups": list(user.user_groups) if user else [],
            }
        except Exception as exc:
            raise HTTPException(status_code=401, detail={"message": str(exc)})

    @router.post("/api/v1/trainee/auth/logout")
    def trainee_logout(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
        token = authorization.replace("Bearer ", "").strip() if authorization else ""
        if token:
            auth.invalidate_session(token)
        return {"success": True}

    @router.get("/api/v1/trainee/auth/me")
    def trainee_me(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
        token = authorization.replace("Bearer ", "").strip() if authorization else ""
        if not token:
            raise HTTPException(status_code=401, detail={"message": "Missing Authorization header"})
        try:
            session = auth.validate_token(token, txn_engine.clock.current_time)
            user = auth.get_user(session.username)
            return {
                "username": session.username,
                "session_id": session.session_id,
                "groups": list(user.user_groups) if user else [],
                "shared_lab_mode": True,
            }
        except Exception as exc:
            raise HTTPException(status_code=401, detail={"message": str(exc)})

    # ─── Users & Audit (backed by AuthService + CanonicalStateTree.audit_journal) ─

    audit_log = [
        {"timestamp": 10, "actor": "system", "action": "INITIALIZE_STATE_TREE", "details": "CanonicalStateTree initialized for VSP 5600."},
        {"timestamp": 12, "actor": "admin", "action": "SEED_BASELINE_TOPOLOGY", "details": "Loaded default storage pools and channel ports."},
    ]

    _ROLE_TO_GROUP = {
        "Storage Administrator": "Administrator",
        "Storage Operator": "Storage Administrator (Provisioning)",
        "Audit Log Viewer": "Storage Administrator (View Only)",
    }

    @router.get("/api/v1/trainee/users")
    def get_users() -> List[Dict[str, Any]]:
        return auth.list_users()

    @router.post("/api/v1/trainee/users")
    def create_user(req: Dict[str, Any]) -> Dict[str, Any]:
        user_id = str(req.get("user_id", "")).strip()
        role = str(req.get("role", "Storage Operator")).strip()
        password = str(req.get("password") or "").strip()
        if not user_id:
            return {"success": False, "error": "User ID cannot be empty"}
        if any(u.lower() == user_id.lower() for u in [x["user_id"] for x in auth.list_users()]):
            return {"success": False, "error": f"User '{user_id}' already exists"}
        if not password:
            import secrets as _secrets
            password = _secrets.token_urlsafe(12)
        group = _ROLE_TO_GROUP.get(role, role)
        auth.register_user(user_id, password, [group])
        new_user = next(u for u in auth.list_users() if u["user_id"] == user_id)
        txn_engine.state.audit_journal.append({
            "tx_id": f"tx_ui_create_user_{len(txn_engine.state.audit_journal) + 1}",
            "timestamp": txn_engine.clock.current_time,
            "interface": "ADMIN_UI",
            "command": "CREATE_USER",
            "target": user_id,
            "details": f"Created user account '{user_id}' with role '{group}'.",
            "status": "SUCCESS",
        })
        return {"success": True, "user": new_user}

    @router.delete("/api/v1/trainee/users/{user_id}")
    def delete_user(user_id: str) -> Dict[str, Any]:
        try:
            auth.delete_user(user_id)
        except Exception as exc:
            return {"success": False, "error": str(exc)}
        txn_engine.state.audit_journal.append({
            "tx_id": f"tx_ui_delete_user_{len(txn_engine.state.audit_journal) + 1}",
            "timestamp": txn_engine.clock.current_time,
            "interface": "ADMIN_UI",
            "command": "DELETE_USER",
            "target": user_id,
            "details": f"Deleted user account '{user_id}'.",
            "status": "SUCCESS",
        })
        return {"success": True, "message": f"User '{user_id}' removed"}

    _AUDIT_ACTION_ALIASES = {
        "add_lun_mapping": "MAP_LUN",
        "delete_lun_mapping": "UNMAP_LUN",
        "register_initiator": "REGISTER_INITIATOR",
        "deregister_initiator": "DEREGISTER_INITIATOR",
        "set_port_state": "PORT_STATE_CHANGE",
    }

    @router.get("/api/v1/trainee/audit")
    def get_audit() -> List[Dict[str, Any]]:
        merged = list(audit_log)
        for entry in txn_engine.state.audit_journal:
            raw_cmd = entry.get("command") or entry.get("operation") or "MUTATION"
            action_label = _AUDIT_ACTION_ALIASES.get(str(raw_cmd), raw_cmd)
            details = entry.get("details") or entry.get("target")
            if not details:
                if entry.get("port_id") is not None and entry.get("lun_id") is not None:
                    details = f"{entry.get('port_id')}:{entry.get('host_group_id', 0)} LUN {entry.get('lun_id')} -> LDEV {entry.get('ldev_id')}"
                elif entry.get("port_id") is not None and entry.get("state") is not None:
                    details = f"Port {entry.get('port_id')} state set to {entry.get('state')}"
                else:
                    details = entry.get("status") or ""
            merged.append({
                "timestamp": entry.get("timestamp", txn_engine.clock.current_time),
                "actor": entry.get("interface", "SYSTEM"),
                "action": action_label,
                "details": details,
                "result": entry.get("status", "SUCCESS"),
            })
        merged.sort(key=lambda x: float(x.get("timestamp") or 0))
        return merged

    @router.post("/api/v1/trainee/ports/toggle-state")
    def toggle_port_state(req: Dict[str, Any]) -> Dict[str, Any]:
        from vsp5600.domain.connectivity.models import PortState
        port_id = req.get("port_id")
        port = txn_engine.state.connectivity.ports.get(port_id)
        if not port:
            return {"success": False, "error": f"Port '{port_id}' not found"}
        curr_status = port.state.value if hasattr(port.state, "value") else str(port.state)
        new_status = PortState.BLOCKED if curr_status.upper() in ("NORMAL", "ONLINE") else PortState.NORMAL
        try:
            txn_engine.execute_set_port_state(
                port_id=str(port_id),
                state=new_status,
                caller_interface="TRAINEE_UI",
            )
        except Exception as exc:
            return {"success": False, "error": str(exc)}
        _emit_topic_event(
            "connectivity",
            "connectivity.path_changed",
            "PORT",
            str(port_id),
            f"Port {port_id} toggled to {new_status.value}",
            EventSeverity.WARNING if new_status == PortState.BLOCKED else EventSeverity.INFO,
        )
        return {"success": True, "port_id": port_id, "status": "ONLINE" if new_status == PortState.NORMAL else "OFFLINE"}

    @router.post("/api/v1/trainee/hardware/fru")
    def toggle_hardware_fru(req: Dict[str, Any]) -> Dict[str, Any]:
        from vsp5600.domain.hardware.models import HardwareStatus
        from vsp5600.domain.storage.models import ParityGroupStatus
        comp_id = str(req.get("component_id", "")).strip()
        action = str(req.get("action", "REMOVE")).upper()  # REMOVE or INSERT
        if action not in ("REMOVE", "INSERT"):
            return {"success": False, "error": f"Invalid FRU action '{action}'. Use REMOVE or INSERT."}
        hw = txn_engine.state.hardware

        # Look in drives
        if comp_id in hw.drives:
            drive = hw.drives[comp_id]
            drive.status = HardwareStatus.UNINSTALLED if action == "REMOVE" else HardwareStatus.NORMAL
            # Propagate drive removal/insertion to parent parity group status
            if drive.parity_group_id and drive.parity_group_id in txn_engine.state.storage.parity_groups:
                pg = txn_engine.state.storage.parity_groups[drive.parity_group_id]
                unhealthy = sum(
                    1
                    for did in pg.drive_ids
                    if did in hw.drives and hw.drives[did].status != HardwareStatus.NORMAL
                )
                if unhealthy == 0:
                    pg.status = ParityGroupStatus.NORMAL
                elif unhealthy <= 2:
                    pg.status = ParityGroupStatus.DEGRADED
                else:
                    pg.status = ParityGroupStatus.BLOCKED
            txn_engine.state.audit_journal.append({
                "tx_id": f"tx_ui_fru_{comp_id}_{len(txn_engine.state.audit_journal) + 1}",
                "timestamp": txn_engine.clock.current_time,
                "interface": "TRAINEE_UI",
                "command": f"FRU_{action}",
                "target": comp_id,
                "details": f"Drive {comp_id} {action.lower()}ed (status={drive.status.value}).",
                "status": "SUCCESS",
            })
            _emit_topic_event(
                "hardware",
                "hardware.state_changed",
                "DRIVE",
                comp_id,
                f"Drive {comp_id} FRU {action.lower()}ed -> {drive.status.value}",
                EventSeverity.CRITICAL if action == "REMOVE" else EventSeverity.INFO,
            )
            return {"success": True, "component_id": comp_id, "status": drive.status.value}

        # Look in nodes
        for node in hw.nodes.values():
            if f"NODE-{node.node_id}" == comp_id or str(node.node_id) == comp_id:
                node.status = HardwareStatus.UNINSTALLED if action == "REMOVE" else HardwareStatus.NORMAL
                node.is_active = action == "INSERT"
                txn_engine.state.audit_journal.append({
                    "tx_id": f"tx_ui_fru_node_{node.node_id}_{len(txn_engine.state.audit_journal) + 1}",
                    "timestamp": txn_engine.clock.current_time,
                    "interface": "TRAINEE_UI",
                    "command": f"FRU_{action}",
                    "target": f"NODE-{node.node_id}",
                    "details": f"Node NODE-{node.node_id} {action.lower()}ed (status={node.status.value}).",
                    "status": "SUCCESS",
                })
                _emit_topic_event(
                    "hardware",
                    "hardware.state_changed",
                    "CONTROLLER_NODE",
                    f"NODE-{node.node_id}",
                    f"Controller NODE-{node.node_id} FRU {action.lower()}ed -> {node.status.value}",
                    EventSeverity.CRITICAL if action == "REMOVE" else EventSeverity.INFO,
                )
                return {"success": True, "component_id": comp_id, "status": node.status.value}

        return {"success": False, "error": f"Component '{comp_id}' not found"}

    @router.get("/api/v1/trainee/array-info")
    def get_array_info() -> Dict[str, Any]:
        id_info = txn_engine.state.system
        return {
            "model": id_info.model,
            "serial": id_info.serial_number,
            "microcode": id_info.dkcmain_baseline,
            "svp": id_info.svp_baseline,
            "svos_version": id_info.svos_version,
            "shared_lab_mode": True,
        }

    @router.post("/api/v1/trainee/cci/exec")
    def exec_cci_command(req: Dict[str, Any]) -> Dict[str, Any]:
        cmd = req.get("command") or req.get("cmd") or ""
        if not cmd:
            return {"exit_code": 0, "stdout": "", "stderr": "", "success": True}
        exit_code, stdout, stderr = cci_adapter.execute_command(cmd)
        return {
            "exit_code": exit_code,
            "stdout": stdout,
            "stderr": stderr,
            "success": exit_code == 0
        }

    @router.post("/api/v1/trainee/load-lab")
    def load_practice_lab() -> Dict[str, Any]:
        """Seeds the array with demo replication pairs, snapshots, remote paths, and host mappings."""
        state = txn_engine.state
        seed_demo_topology(state)
        _emit_topic_event("simulation", "lab.initialized", "SYSTEM", str(state.system.serial_number), "Practice lab topology seeded.")
        return {
            "success": True,
            "message": "Practice lab topology loaded successfully.",
            "si_pairs_count": len(state.replication.shadowimage_pairs),
            "ti_snapshots_count": len(state.replication.thinimage_pairs),
            "tc_pairs_count": len(state.replication.truecopy_pairs),
            "ur_pairs_count": len(state.replication.ur_pairs),
            "gad_pairs_count": len(state.replication.gad_pairs),
            "ldevs_count": len(state.storage.ldevs),
            "pools_count": len(state.storage.pools),
            "parity_groups_count": len(state.storage.parity_groups),
            "hosts_count": len(state.host.hosts),
        }

    # Mount extended provisioning, host group, port edit, user edit, and UVM workflows
    from vsp5600.adapters.rest.workflows import create_workflows_router
    router.include_router(create_workflows_router(txn_engine, auth, _emit_topic_event))

    return router
