"""Workflow & UVM API Router for VSP 5600 Simulator.

Implements documentation-backed administration workflows requested in:
- Senior Engineer Meeting Review (Anil Kumar 003.txt)
- Hitachi Device Manager (Storage Navigator) Administrator SOP PDF
- Hitachi Universal Volume Manager User Guide (rd703312.pdf)
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
from fastapi import APIRouter, HTTPException

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.connectivity.host_modes import (
    DOCUMENTED_HOST_MODE_OPTIONS,
    DOCUMENTED_HOST_MODES,
)
from vsp5600.domain.connectivity.models import (
    HostMode,
    PortAttribute,
    PortConnectionType,
    PortSpeed,
    PortState,
)
from vsp5600.domain.connectivity.validation import normalize_wwn
from vsp5600.domain.events.models import EventSeverity
from vsp5600.domain.hardware.capabilities import DOCUMENTED_RAID_LAYOUTS
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.host.models import Host
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.storage.capacity import (
    BLOCK_SIZE_BYTES,
    align_capacity_to_block,
    calculate_raid_usable_capacity,
)
from vsp5600.domain.storage.models import (
    LdevStatus,
    LogicalDevice,
    ParityGroupStatus,
    PoolStatus,
    PoolType,
    StoragePool,
)
from vsp5600.domain.uvm.engine import (
    ALLOWED_EMULATION_TYPES,
    ALLOWED_MP_BLADES,
    UvmEngine,
)
from vsp5600.domain.uvm.models import (
    ExternalLoadBalanceMode,
    ExternalPathMode,
    ExternalStorageStatus,
    ExternalStorageSystem,
    ExternalTargetPort,
    ExternalVolumeSource,
)


_ROLE_TO_GROUP = {
    "Storage Administrator": "Administrator",
    "Storage Operator": "Storage Administrator (Provisioning)",
    "Audit Log Viewer": "Storage Administrator (View Only)",
    "Administrator": "Administrator",
    "Storage Administrator (Provisioning)": "Storage Administrator (Provisioning)",
    "Storage Administrator (View Only)": "Storage Administrator (View Only)",
    "Security Administrator (View & Modify)": "Security Administrator (View & Modify)",
}

# SOP PDF p.5 quick-reference presets mapped onto simulator's existing HostMode enum
# NOTE: Preserves existing enum values required by Phase 4 unit tests and flags the SOP discrepancy transparently.
SOP_HOST_MODE_PRESETS = [
    {"label": "Windows (SOP: 2C / Sim: 0F)", "sop_code": "2C", "sim_mode": "0F", "recommended_hmos": [13, 40, 73, 2, 25]},
    {"label": "VMware (SOP: 21 / Sim: 0C)", "sop_code": "21", "sim_mode": "0C", "recommended_hmos": [2, 22, 40, 54, 63, 68, 110, 114]},
    {"label": "Linux (SOP: 00 / Sim: 09)", "sop_code": "00", "sim_mode": "09", "recommended_hmos": [7, 68, 54]},
    {"label": "AIX (SOP: 0F / Sim: 03)", "sop_code": "0F", "sim_mode": "03", "recommended_hmos": [13, 68]},
    {"label": "HP-UX (SOP: 03 / Sim: 07)", "sop_code": "03", "sim_mode": "07", "recommended_hmos": [13, 40]},
    {"label": "Solaris (SOP: 09 / Sim: 01)", "sop_code": "09", "sim_mode": "01", "recommended_hmos": [13, 68]},
]


def _unit_to_bytes(value: float, unit: str) -> int:
    u = unit.strip().upper()
    if u in ("BLOCK", "BLOCKS", "BLK"):
        return int(round(value * BLOCK_SIZE_BYTES))
    if u in ("MB", "MIB"):
        return int(round(value * 1024 * 1024))
    if u in ("GB", "GIB"):
        return int(round(value * 1024 * 1024 * 1024))
    if u in ("TB", "TIB"):
        return int(round(value * 1024 * 1024 * 1024 * 1024))
    raise PreconditionError(f"Unsupported capacity unit '{unit}'. Use Block, MB, GB, or TB.")


def _err(exc: Exception) -> Dict[str, Any]:
    return {"success": False, "error": str(exc)}


def create_workflows_router(
    txn_engine: TransactionEngine,
    auth_service: AuthService,
    emit_event: Callable[..., None],
) -> APIRouter:
    router = APIRouter()

    def _audit(interface: str, command: str, target: str, details: str, status: str = "SUCCESS") -> None:
        txn_engine.state.audit_journal.append({
            "tx_id": f"tx_wf_{len(txn_engine.state.audit_journal) + 1}",
            "timestamp": txn_engine.clock.current_time,
            "interface": interface,
            "command": command,
            "target": target,
            "details": details,
            "status": status,
        })

    # ─── 1. Physical Drives & Parity Groups CRUD ─────────────────────────────

    @router.get("/api/v1/trainee/drives")
    def list_drives() -> Dict[str, Any]:
        hw = txn_engine.state.hardware
        drives = []
        for d in sorted(hw.drives.values(), key=lambda x: x.drive_id):
            drives.append({
                "drive_id": d.drive_id,
                "box_id": d.box_id,
                "slot_number": d.slot_number,
                "family": d.family.value if hasattr(d.family, "value") else str(d.family),
                "capacity_bytes": d.capacity_bytes,
                "status": d.status.value if hasattr(d.status, "value") else str(d.status),
                "parity_group_id": d.parity_group_id,
                "is_spare": bool(d.is_spare),
                "is_available": d.parity_group_id is None and not d.is_spare and d.status == HardwareStatus.NORMAL,
            })
        return {
            "drives": drives,
            "raid_layouts": DOCUMENTED_RAID_LAYOUTS,
            "total": len(drives),
            "available": sum(1 for d in drives if d["is_available"]),
        }

    @router.post("/api/v1/trainee/parity-groups")
    def create_parity_group(req: Dict[str, Any]) -> Dict[str, Any]:
        pg_id = str(req.get("pg_id", "")).strip()
        raid_level = str(req.get("raid_level", "RAID6")).strip().upper()
        layout = str(req.get("layout", "6D+2P")).strip().upper()
        drive_ids = [str(d).strip() for d in (req.get("drive_ids") or []) if str(d).strip()]
        clpr_id = int(req.get("clpr_id", 0) or 0)
        rg_id = int(req.get("resource_group_id", 0) or 0)
        if not pg_id:
            return _err(PreconditionError("Parity Group ID is required (e.g. '1-2')."))
        if len(drive_ids) != len(set(drive_ids)):
            return _err(PreconditionError("Duplicate drive IDs selected."))
        if raid_level not in DOCUMENTED_RAID_LAYOUTS or layout not in DOCUMENTED_RAID_LAYOUTS[raid_level]:
            return _err(PreconditionError(f"Unsupported RAID level/layout: {raid_level} {layout}."))
        required_count = DOCUMENTED_RAID_LAYOUTS[raid_level][layout]
        if len(drive_ids) != required_count:
            return _err(PreconditionError(
                f"Layout {raid_level} ({layout}) requires exactly {required_count} drives; {len(drive_ids)} selected."
            ))
        try:
            pg = txn_engine.execute_create_parity_group(
                pg_id=pg_id,
                raid_level=raid_level,
                layout=layout,
                drive_ids=drive_ids,
                clpr_id=clpr_id,
                resource_group_id=rg_id,
                caller_interface="TRAINEE_UI",
            )
            emit_event("storage", "storage.parity_group_created", "PARITY_GROUP", pg.pg_id,
                       f"Created Parity Group {pg.pg_id} ({pg.raid_level} {pg.layout}, {len(pg.drive_ids)} drives)")
            return {
                "success": True,
                "parity_group": {
                    "parity_group_id": pg.pg_id,
                    "raid_level": pg.raid_level,
                    "layout": pg.layout,
                    "drive_type": pg.drive_family.value,
                    "drive_ids": list(pg.drive_ids),
                    "total_capacity_bytes": pg.total_capacity_bytes,
                    "available_capacity_bytes": pg.available_capacity_bytes,
                    "status": pg.status.value,
                },
            }
        except Exception as exc:
            _audit("TRAINEE_UI", "CREATE_PARITY_GROUP", pg_id, str(exc), "FAILED")
            return _err(exc)

    @router.put("/api/v1/trainee/parity-groups/{pg_id}")
    def update_parity_group(pg_id: str, req: Dict[str, Any]) -> Dict[str, Any]:
        st = txn_engine.state.storage
        hw = txn_engine.state.hardware
        pg = st.parity_groups.get(pg_id)
        if not pg:
            return _err(ResourceNotFoundError("Parity Group", pg_id))

        new_clpr = req.get("clpr_id")
        new_rg = req.get("resource_group_id")
        new_raid = req.get("raid_level")
        new_layout = req.get("layout")
        new_drives = req.get("drive_ids")

        has_dependents = bool(pg.bound_ldev_ids) or any(
            pg_id in p.backing_parity_group_ids for p in st.pools.values()
        )

        if (new_raid or new_layout or new_drives is not None) and has_dependents:
            return _err(PreconditionError(
                f"Cannot change RAID layout or drive membership of Parity Group '{pg_id}' while bound to pools or LDEVs."
            ))

        try:
            if new_raid or new_layout or new_drives is not None:
                eff_raid = str(new_raid or pg.raid_level).upper()
                eff_layout = str(new_layout or pg.layout).upper()
                eff_drives = [str(d).strip() for d in (new_drives if new_drives is not None else pg.drive_ids)]
                if eff_raid not in DOCUMENTED_RAID_LAYOUTS or eff_layout not in DOCUMENTED_RAID_LAYOUTS[eff_raid]:
                    raise PreconditionError(f"Unsupported RAID level/layout: {eff_raid} {eff_layout}.")
                req_cnt = DOCUMENTED_RAID_LAYOUTS[eff_raid][eff_layout]
                if len(eff_drives) != req_cnt:
                    raise PreconditionError(f"Layout {eff_raid} ({eff_layout}) requires {req_cnt} drives; got {len(eff_drives)}.")
                if len(eff_drives) != len(set(eff_drives)):
                    raise PreconditionError("Duplicate drives specified.")
                for d_id in eff_drives:
                    d = hw.drives.get(d_id)
                    if not d:
                        raise ResourceNotFoundError("Drive", d_id)
                    if d.parity_group_id is not None and d.parity_group_id != pg_id:
                        raise PreconditionError(f"Drive '{d_id}' is already assigned to Parity Group '{d.parity_group_id}'.")
                    if d.is_spare:
                        raise PreconditionError(f"Spare drive '{d_id}' cannot be assigned to a Parity Group.")
                # Release old drives not in new set
                for old_id in pg.drive_ids:
                    if old_id not in eff_drives and old_id in hw.drives:
                        hw.drives[old_id].parity_group_id = None
                for d_id in eff_drives:
                    hw.drives[d_id].parity_group_id = pg_id
                d0 = hw.drives[eff_drives[0]]
                raw_cap, usable_cap = calculate_raid_usable_capacity(eff_raid, eff_layout, d0.capacity_bytes)
                pg.raid_level = eff_raid
                pg.layout = eff_layout
                pg.drive_ids = eff_drives
                pg.total_capacity_bytes = raw_cap
                pg.available_capacity_bytes = usable_cap

            if new_clpr is not None:
                c = int(new_clpr)
                if not (0 <= c <= 31):
                    raise PreconditionError("CLPR ID must be between 0 and 31.")
                pg.clpr_id = c
            if new_rg is not None:
                rg_val = int(new_rg)
                if rg_val not in st.resource_groups:
                    raise ResourceNotFoundError("Resource Group", str(rg_val))
                if pg.resource_group_id in st.resource_groups and pg_id in st.resource_groups[pg.resource_group_id].assigned_parity_group_ids:
                    st.resource_groups[pg.resource_group_id].assigned_parity_group_ids.remove(pg_id)
                pg.resource_group_id = rg_val
                if pg_id not in st.resource_groups[rg_val].assigned_parity_group_ids:
                    st.resource_groups[rg_val].assigned_parity_group_ids.append(pg_id)

            _audit("TRAINEE_UI", "EDIT_PARITY_GROUP", pg_id, f"Updated Parity Group {pg_id} ({pg.raid_level} {pg.layout}, CLPR {pg.clpr_id})")
            emit_event("storage", "storage.parity_group_updated", "PARITY_GROUP", pg_id, f"Updated Parity Group {pg_id}")
            return {"success": True, "parity_group_id": pg_id}
        except Exception as exc:
            return _err(exc)

    @router.delete("/api/v1/trainee/parity-groups/{pg_id}")
    def delete_parity_group(pg_id: str) -> Dict[str, Any]:
        st = txn_engine.state.storage
        if any(pg_id in p.backing_parity_group_ids for p in st.pools.values()):
            return _err(PreconditionError(
                f"Cannot delete Parity Group '{pg_id}': it is backing an existing storage pool."
            ))
        try:
            txn_engine.execute_delete_parity_group(pg_id=pg_id, caller_interface="TRAINEE_UI")
            emit_event("storage", "storage.parity_group_deleted", "PARITY_GROUP", pg_id, f"Deleted Parity Group {pg_id}")
            return {"success": True, "message": f"Deleted Parity Group {pg_id}"}
        except Exception as exc:
            return _err(exc)

    # ─── 2. Pools CRUD Linked to Parity Groups ───────────────────────────────

    @router.post("/api/v1/trainee/pools")
    def create_pool_from_pgs(req: Dict[str, Any]) -> Dict[str, Any]:
        st = txn_engine.state.storage
        try:
            pool_id = int(req.get("pool_id"))
            pool_name = str(req.get("pool_name", "")).strip()
            pool_type_raw = str(req.get("pool_type", "DP")).strip().upper()
            pg_ids = [str(x).strip() for x in (req.get("parity_group_ids") or []) if str(x).strip()]
            warn_pct = int(req.get("warning_threshold_pct", 80) or 80)
            depl_pct = int(req.get("depletion_threshold_pct", 100) or 100)

            if not pool_name:
                raise PreconditionError("Pool Name is required.")
            if pool_id in st.pools:
                raise PreconditionError(f"Pool ID {pool_id} already exists.")
            if not (0 <= pool_id <= 127):
                raise PreconditionError("Pool ID must be between 0 and 127.")
            if not (1 <= warn_pct <= 100) or not (warn_pct <= depl_pct <= 100):
                raise PreconditionError("Thresholds must satisfy 1 <= warning <= depletion <= 100.")
            if not pg_ids:
                raise PreconditionError("Select at least one Parity Group to back this pool.")
            if len(pg_ids) != len(set(pg_ids)):
                raise PreconditionError("Duplicate Parity Groups selected.")

            pool_type = PoolType.HTI if pool_type_raw in ("HTI", "TI", "SNAP", "SNAP_POOL") else (
                PoolType.DEDUP if pool_type_raw == "DEDUP" else PoolType.DP
            )

            # Validate parity groups and compute sum of usable capacity
            used_by_pools = {pgid for p in st.pools.values() for pgid in p.backing_parity_group_ids}
            total_usable = 0
            total_raw = 0
            for pgid in pg_ids:
                pg = st.parity_groups.get(pgid)
                if not pg:
                    raise ResourceNotFoundError("Parity Group", pgid)
                if pgid in used_by_pools:
                    raise PreconditionError(f"Parity Group '{pgid}' is already allocated to another pool.")
                if pg.available_capacity_bytes <= 0:
                    raise PreconditionError(f"Parity Group '{pgid}' has no available usable capacity.")
                total_usable += pg.available_capacity_bytes
                total_raw += pg.total_capacity_bytes

            pool = txn_engine.execute_create_pool(
                pool_id=pool_id,
                pool_name=pool_name,
                pool_type=pool_type,
                warning_threshold_pct=warn_pct,
                depletion_threshold_pct=depl_pct,
                caller_interface="TRAINEE_UI",
            )
            pool.total_capacity_bytes = total_usable
            pool.backing_parity_group_ids = list(pg_ids)

            # Create backing Pool-VOL LDEV entries and decrement PG available capacity
            for pgid in pg_ids:
                pg = st.parity_groups[pgid]
                pvol_id = 0x0800
                while pvol_id in st.ldevs:
                    pvol_id += 1
                alloc_bytes = pg.available_capacity_bytes
                pvol = LogicalDevice(
                    ldev_id=pvol_id,
                    name=f"PVOL_P{pool_id}_{pgid}",
                    size_bytes=alloc_bytes,
                    status=LdevStatus.NML,
                    emulation_type="OPEN-V",
                    parity_group_id=pgid,
                    is_formatted=True,
                    is_pool_vol=True,
                )
                st.ldevs[pvol_id] = pvol
                pool.pool_vols.append(pvol_id)
                pg.bound_ldev_ids.append(pvol_id)
                pg.available_capacity_bytes = 0

            _audit("TRAINEE_UI", "CREATE_POOL", f"POOL:{pool_id}",
                   f"Created {pool.pool_type.value} pool '{pool_name}' (ID={pool_id}) from PGs {pg_ids}, usable={total_usable}B")
            emit_event("storage", "storage.pool_created", "POOL", str(pool_id),
                       f"Created Pool {pool_name} ({pool_id}) from PGs {', '.join(pg_ids)}")
            return {
                "success": True,
                "pool": {
                    "pool_id": pool.pool_id,
                    "pool_name": pool.pool_name,
                    "pool_type": pool.pool_type.value,
                    "total_capacity_bytes": pool.total_capacity_bytes,
                    "raw_capacity_bytes": total_raw,
                    "used_capacity_bytes": pool.used_capacity_bytes,
                    "backing_parity_group_ids": pool.backing_parity_group_ids,
                },
            }
        except Exception as exc:
            return _err(exc)

    @router.put("/api/v1/trainee/pools/{pool_id}")
    def update_pool(pool_id: int, req: Dict[str, Any]) -> Dict[str, Any]:
        st = txn_engine.state.storage
        pool = st.pools.get(pool_id)
        if not pool:
            return _err(ResourceNotFoundError("Storage Pool", str(pool_id)))
        try:
            if "pool_name" in req and str(req["pool_name"]).strip():
                pool.pool_name = str(req["pool_name"]).strip()
            if "warning_threshold_pct" in req:
                w = int(req["warning_threshold_pct"])
                if not (1 <= w <= 100):
                    raise PreconditionError("Warning threshold must be 1..100%.")
                pool.warning_threshold_pct = w
            if "depletion_threshold_pct" in req:
                d = int(req["depletion_threshold_pct"])
                if not (pool.warning_threshold_pct <= d <= 100):
                    raise PreconditionError("Depletion threshold must be >= warning threshold and <= 100%.")
                pool.depletion_threshold_pct = d
            # Optional expansion with additional parity groups
            add_pgs = [str(x).strip() for x in (req.get("add_parity_group_ids") or []) if str(x).strip()]
            if add_pgs:
                used_by_pools = {pgid for p in st.pools.values() for pgid in p.backing_parity_group_ids}
                for pgid in add_pgs:
                    pg = st.parity_groups.get(pgid)
                    if not pg:
                        raise ResourceNotFoundError("Parity Group", pgid)
                    if pgid in used_by_pools:
                        raise PreconditionError(f"Parity Group '{pgid}' is already assigned to a pool.")
                    alloc = pg.available_capacity_bytes
                    if alloc <= 0:
                        raise PreconditionError(f"Parity Group '{pgid}' has no free capacity.")
                    pvol_id = 0x0800
                    while pvol_id in st.ldevs:
                        pvol_id += 1
                    st.ldevs[pvol_id] = LogicalDevice(
                        ldev_id=pvol_id,
                        name=f"PVOL_P{pool_id}_{pgid}",
                        size_bytes=alloc,
                        status=LdevStatus.NML,
                        emulation_type="OPEN-V",
                        parity_group_id=pgid,
                        is_formatted=True,
                        is_pool_vol=True,
                    )
                    pool.pool_vols.append(pvol_id)
                    pool.backing_parity_group_ids.append(pgid)
                    pool.total_capacity_bytes += alloc
                    pg.bound_ldev_ids.append(pvol_id)
                    pg.available_capacity_bytes = 0
            _audit("TRAINEE_UI", "EDIT_POOL", f"POOL:{pool_id}", f"Updated pool '{pool.pool_name}' (warn={pool.warning_threshold_pct}%, total={pool.total_capacity_bytes}B)")
            emit_event("storage", "storage.pool_updated", "POOL", str(pool_id), f"Updated Pool {pool.pool_name}")
            return {"success": True, "pool_id": pool_id}
        except Exception as exc:
            return _err(exc)

    @router.delete("/api/v1/trainee/pools/{pool_id}")
    def delete_pool(pool_id: int) -> Dict[str, Any]:
        st = txn_engine.state.storage
        pool = st.pools.get(pool_id)
        if not pool:
            return _err(ResourceNotFoundError("Storage Pool", str(pool_id)))
        bound = [l.ldev_id for l in st.ldevs.values() if l.pool_id == pool_id and not l.is_pool_vol]
        if bound or pool.bound_ldev_ids:
            return _err(PreconditionError(
                f"Cannot delete Pool {pool_id}: {len(set(bound) | set(pool.bound_ldev_ids))} DP-VOL(s) remain bound."
            ))
        # Release backing Pool-VOLs and restore PG available capacity
        for pvol_id in list(pool.pool_vols):
            pvol = st.ldevs.get(pvol_id)
            if pvol:
                if pvol.parity_group_id and pvol.parity_group_id in st.parity_groups:
                    pg = st.parity_groups[pvol.parity_group_id]
                    pg.available_capacity_bytes += pvol.size_bytes
                    if pvol_id in pg.bound_ldev_ids:
                        pg.bound_ldev_ids.remove(pvol_id)
                del st.ldevs[pvol_id]
        del st.pools[pool_id]
        _audit("TRAINEE_UI", "DELETE_POOL", f"POOL:{pool_id}", f"Deleted Pool {pool_id} and released backing Parity Groups.")
        emit_event("storage", "storage.pool_deleted", "POOL", str(pool_id), f"Deleted Pool {pool_id}")
        return {"success": True, "message": f"Deleted Pool {pool_id}"}

    # ─── 3. Ports Edit (Security, Speed, Fabric, Connection Type, Attribute) ──

    @router.post("/api/v1/trainee/ports/edit")
    def edit_ports(req: Dict[str, Any]) -> Dict[str, Any]:
        conn = txn_engine.state.connectivity
        port_ids = req.get("port_ids") or ([req["port_id"]] if req.get("port_id") else [])
        port_ids = [str(p).strip() for p in port_ids if str(p).strip()]
        if not port_ids:
            return _err(PreconditionError("Select at least one port to edit."))

        try:
            updated = []
            for pid in port_ids:
                port = conn.ports.get(pid)
                if not port:
                    raise ResourceNotFoundError("Port", pid)

                if req.get("port_attribute") is not None:
                    new_attr = PortAttribute(str(req["port_attribute"]))
                    if new_attr == PortAttribute.EXTERNAL and port.port_attribute != PortAttribute.EXTERNAL:
                        # UVM User Guide p. 4-2: release LU paths before changing attribute to External
                        has_luns = any(
                            hg.port_id == pid and len(hg.lun_mappings) > 0
                            for hg in conn.host_groups.values()
                        )
                        if has_luns:
                            raise PreconditionError(
                                f"Cannot change port '{pid}' to 'External': release all LU paths assigned to this port first (UVM Guide p. 4-2)."
                            )
                    if new_attr != PortAttribute.EXTERNAL and port.port_attribute == PortAttribute.EXTERNAL:
                        in_uvm = any(
                            p.local_port_id == pid
                            for pg in txn_engine.state.uvm.path_groups.values()
                            for p in pg.paths
                        )
                        if in_uvm:
                            raise PreconditionError(
                                f"Cannot change External port '{pid}' to '{new_attr.value}': it is used in an active UVM External Path Group."
                            )
                    port.port_attribute = new_attr

                if req.get("port_security_enabled") is not None:
                    port.port_security_enabled = bool(req["port_security_enabled"])

                if req.get("speed") is not None:
                    raw_sp = str(req["speed"]).strip().replace("Gbps", "").replace("G", "").strip()
                    if raw_sp.lower() == "auto":
                        port.speed = PortSpeed.SPEED_AUTO
                    else:
                        port.speed = PortSpeed(f"{raw_sp}G")

                if req.get("fabric_mode") is not None:
                    port.fabric_mode = bool(req["fabric_mode"])

                if req.get("connection_type") is not None:
                    port.connection_type = PortConnectionType(str(req["connection_type"]))

                if req.get("state") is not None:
                    prev_state = port.state.value
                    st_val = str(req["state"]).upper()
                    port.state = PortState.NORMAL if st_val in ("NORMAL", "ONLINE") else PortState.BLOCKED
                    if prev_state != port.state.value:
                        txn_engine.state.events.append({
                            "event_id": f"EVT-PORT-{len(txn_engine.state.events) + 1:06d}",
                            "event_type": "PORT_STATE_CHANGED",
                            "timestamp": txn_engine.clock.current_time,
                            "simulation_time": txn_engine.clock.current_time,
                            "source_component": "connectivity",
                            "resource_type": "PORT",
                            "resource_id": pid,
                            "port_id": pid,
                            "previous_state": prev_state,
                            "new_state": port.state.value,
                            "severity": "WARNING" if port.state != PortState.NORMAL else "INFO",
                            "description": f"Port {pid} changed state from {prev_state} to {port.state.value}",
                        })

                updated.append(port.to_dict())
                _audit("TRAINEE_UI", "EDIT_PORT", pid,
                       f"Port {pid}: attr={port.port_attribute.value}, security={port.port_security_enabled}, "
                       f"speed={port.speed.value}, fabric={port.fabric_mode}, topo={port.connection_type.value}, state={port.state.value}")

            emit_event("connectivity", "connectivity.port_updated", "PORT", ",".join(port_ids),
                       f"Updated configuration on port(s): {', '.join(port_ids)}")
            return {"success": True, "ports": updated}
        except Exception as exc:
            return _err(exc)

    # ─── 4. Host Modes / HMO Catalog & Host Groups CRUD ──────────────────────

    @router.get("/api/v1/trainee/host-modes")
    def get_host_modes_catalog() -> Dict[str, Any]:
        return {
            "host_modes": [
                {
                    "code": code,
                    "name": info.name,
                    "description": info.description,
                    "supported_hmos": sorted(info.supported_hmos),
                }
                for code, info in DOCUMENTED_HOST_MODES.items()
            ],
            "host_mode_options": [
                {
                    "hmo_id": hmo_id,
                    "name": info.name,
                    "description": info.description,
                    "applicable_modes": sorted(m.value for m in info.applicable_modes),
                }
                for hmo_id, info in sorted(DOCUMENTED_HOST_MODE_OPTIONS.items())
            ],
            "sop_presets": SOP_HOST_MODE_PRESETS,
            "note": (
                "SOP PDF p.5 lists legacy/regional Host Mode hex mappings (e.g., 2C=Windows, 21=VMware). "
                "This simulator retains its canonical MK-98RD9015-13 enum mappings (0F=Windows, 0C=VMware, 21=Hyper-V, 2C=Linux NVMe) "
                "to preserve Phase 4 backend contract compatibility. Presets map automatically to the active simulator mode."
            ),
        }

    @router.post("/api/v1/trainee/host-groups/create")
    def create_host_groups(req: Dict[str, Any]) -> Dict[str, Any]:
        conn = txn_engine.state.connectivity
        name = str(req.get("name", "")).strip()
        port_ids = [str(p).strip() for p in (req.get("port_ids") or []) if str(p).strip()]
        host_mode_code = str(req.get("host_mode", "00")).strip().upper()
        hmo_ids = [int(x) for x in (req.get("host_mode_options") or [])]
        hosts_input = req.get("hosts") or []

        if not name:
            return _err(PreconditionError("Host Group Name is required."))
        if len(name) > 64:
            return _err(PreconditionError("Host Group Name must be 64 characters or fewer."))
        if not port_ids:
            return _err(PreconditionError("Select at least one Port for the Host Group."))

        try:
            # Validate & normalize WWNs before mutating state
            normalized_hosts = []
            seen_wwns = set()
            for h in hosts_input:
                raw_wwn = str(h.get("wwn") or h.get("initiator_id") or "").strip()
                if not raw_wwn:
                    continue
                nw = normalize_wwn(raw_wwn)
                if nw in seen_wwns:
                    raise PreconditionError(f"Duplicate WWN '{nw}' in request.")
                seen_wwns.add(nw)
                normalized_hosts.append({
                    "wwn": nw,
                    "host_name": str(h.get("host_name") or h.get("nickname") or f"HOST_{nw[-4:]}").strip(),
                    "wwnn": str(h.get("wwnn") or "").strip(),
                })

            created = []
            for pid in port_ids:
                port = conn.ports.get(pid)
                if not port:
                    raise ResourceNotFoundError("Port", pid)
                if port.port_attribute == PortAttribute.EXTERNAL:
                    raise PreconditionError(f"Port '{pid}' has Attribute 'External' and cannot host target Host Groups.")
                if any(
                    hg.port_id == pid and hg.name.lower() == name.lower()
                    for hg in conn.host_groups.values()
                ):
                    raise PreconditionError(f"Host Group name '{name}' already exists on port '{pid}'.")
                # Find next available HG ID (1..254)
                hg_id = 1
                while f"{pid}:{hg_id}" in conn.host_groups and hg_id < 255:
                    hg_id += 1
                hg = txn_engine.execute_create_host_group(
                    port_id=pid,
                    host_group_id=hg_id,
                    name=name,
                    host_mode=host_mode_code,
                    host_mode_options=hmo_ids,
                    caller_interface="TRAINEE_UI",
                )
                for nh in normalized_hosts:
                    txn_engine.execute_register_initiator(
                        port_id=pid,
                        host_group_id=hg_id,
                        initiator_id=nh["wwn"],
                        nickname=nh["host_name"],
                        caller_interface="TRAINEE_UI",
                    )
                    # Register in host environment for Host Visibility discovery
                    host_key = nh["host_name"]
                    if host_key not in txn_engine.state.host.hosts:
                        txn_engine.state.host.hosts[host_key] = Host(
                            host_id=host_key,
                            name=host_key,
                            os_profile=DOCUMENTED_HOST_MODES[host_mode_code].name if host_mode_code in DOCUMENTED_HOST_MODES else "Standard",
                            initiator_ids=[nh["wwn"]],
                        )
                    elif nh["wwn"] not in txn_engine.state.host.hosts[host_key].initiator_ids:
                        txn_engine.state.host.hosts[host_key].initiator_ids.append(nh["wwn"])

                created.append({"port_id": pid, "host_group_id": hg.host_group_id, "name": hg.name, "host_mode": hg.host_mode.value})

            _audit("TRAINEE_UI", "CREATE_HOST_GROUP", name, f"Created Host Group '{name}' on ports {port_ids} (HM={host_mode_code}, HMOs={hmo_ids}, WWNs={len(normalized_hosts)})")
            emit_event("connectivity", "connectivity.host_group_created", "HOST_GROUP", name, f"Created Host Group {name} on {', '.join(port_ids)}")
            return {"success": True, "created": created}
        except Exception as exc:
            return _err(exc)

    @router.put("/api/v1/trainee/host-groups/{port_id}/{hg_id}")
    def update_host_group(port_id: str, hg_id: int, req: Dict[str, Any]) -> Dict[str, Any]:
        conn = txn_engine.state.connectivity
        hg = conn.host_groups.get(f"{port_id}:{hg_id}")
        if not hg:
            return _err(ResourceNotFoundError("Host Group", f"{port_id}:{hg_id}"))
        try:
            if req.get("name") is not None and str(req["name"]).strip():
                hg.name = str(req["name"]).strip()
            if req.get("host_mode") is not None:
                hm_code = str(req["host_mode"]).strip().upper()
                txn_engine.execute_set_host_mode(port_id, hg_id, hm_code, caller_interface="TRAINEE_UI")
            if req.get("host_mode_options") is not None:
                hmo_ids = [int(x) for x in req["host_mode_options"]]
                txn_engine.execute_set_host_mode_options(port_id, hg_id, hmo_ids, caller_interface="TRAINEE_UI")
            _audit("TRAINEE_UI", "EDIT_HOST_GROUP", f"{port_id}:{hg_id}", f"Updated HG '{hg.name}' (HM={hg.host_mode.value}, HMOs={hg.host_mode_options})")
            return {"success": True, "host_group": hg.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.delete("/api/v1/trainee/host-groups/{port_id}/{hg_id}")
    def delete_host_group(port_id: str, hg_id: int) -> Dict[str, Any]:
        conn = txn_engine.state.connectivity
        key = f"{port_id}:{hg_id}"
        hg = conn.host_groups.get(key)
        if not hg:
            return _err(ResourceNotFoundError("Host Group", key))
        if hg_id == 0:
            return _err(PreconditionError("Cannot delete default Host Group 0."))
        if hg.lun_mappings:
            return _err(PreconditionError(
                f"Cannot delete Host Group '{key}': {len(hg.lun_mappings)} LUN path(s) are still mapped. Delete LUN paths first."
            ))
        del conn.host_groups[key]
        port = conn.ports.get(port_id)
        if port and hg_id in port.host_group_ids:
            port.host_group_ids.remove(hg_id)
        _audit("TRAINEE_UI", "DELETE_HOST_GROUP", key, f"Deleted Host Group '{hg.name}' ({key})")
        emit_event("connectivity", "connectivity.host_group_deleted", "HOST_GROUP", key, f"Deleted Host Group {key}")
        return {"success": True, "message": f"Deleted Host Group {key}"}

    # ─── 5. LDEVs Batch Create / Expand / Delete ─────────────────────────────

    @router.post("/api/v1/trainee/ldevs/create")
    def create_ldevs_batch(req: Dict[str, Any]) -> Dict[str, Any]:
        st = txn_engine.state.storage
        try:
            prov_type = str(req.get("provisioning_type", "DP")).strip().upper()
            pool_id = req.get("pool_id")
            pg_id = req.get("parity_group_id")
            cap_val = float(req.get("capacity_value", 0))
            cap_unit = str(req.get("capacity_unit", "GB"))
            count = int(req.get("count", 1))
            prefix = str(req.get("name_prefix", "")).strip()
            init_num_raw = str(req.get("initial_number", "")).strip()
            initial_ldev_id = req.get("initial_ldev_id")
            interval = int(req.get("interval", 0) or 0)
            clpr_id = int(req.get("clpr_id", 0) or 0)
            emulation = str(req.get("emulation_type", "OPEN-V")).strip().upper()

            if cap_val <= 0:
                raise PreconditionError("LDEV capacity must be greater than 0.")
            if not (1 <= count <= 128):
                raise PreconditionError("Number of LDEVs per batch must be between 1 and 128.")
            if not (0 <= interval <= 255):
                raise PreconditionError("LDEV ID interval must be between 0 and 255.")
            if not (0 <= clpr_id <= 31):
                raise PreconditionError("CLPR ID must be between 0 and 31.")

            size_bytes = align_capacity_to_block(_unit_to_bytes(cap_val, cap_unit))

            if prov_type == "DP":
                if pool_id is None:
                    raise PreconditionError("Pool ID is required for Dynamic Provisioning (DP-VOL) creation.")
                pid = int(pool_id)
                if pid not in st.pools:
                    raise ResourceNotFoundError("Storage Pool", str(pid))
                pool = st.pools[pid]
                if pool.total_capacity_bytes <= 0:
                    raise PreconditionError(f"Pool {pid} ({pool.pool_name}) has 0 B capacity.")
                total_req = size_bytes * count
                if total_req > pool.free_capacity_bytes and pool.subscription_limit_pct > 0:
                    raise PreconditionError(
                        f"Requested total capacity ({total_req} B) exceeds pool free capacity ({pool.free_capacity_bytes} B)."
                    )
            else:
                if not pg_id or pg_id not in st.parity_groups:
                    raise PreconditionError("Valid Parity Group ID is required for Basic LDEV creation.")
                pg = st.parity_groups[pg_id]
                if size_bytes * count > pg.available_capacity_bytes:
                    raise PreconditionError(
                        f"Requested total capacity ({size_bytes * count} B) exceeds Parity Group '{pg_id}' available capacity ({pg.available_capacity_bytes} B)."
                    )

            # Determine IDs
            allocated_ids: List[int] = []
            cursor = int(initial_ldev_id) if initial_ldev_id is not None and str(initial_ldev_id).strip() != "" else 0
            step = max(1, interval + 1)
            for i in range(count):
                while cursor in st.ldevs and cursor <= 0xFFFF:
                    cursor += 1 if initial_ldev_id is None else step
                if cursor > 0xFFFF:
                    raise PreconditionError("Exhausted available LDEV IDs.")
                if cursor in st.ldevs:
                    raise PreconditionError(f"LDEV ID 0x{cursor:04X} already exists.")
                allocated_ids.append(cursor)
                cursor += step

            created = []
            for idx, lid in enumerate(allocated_ids):
                if prefix:
                    if init_num_raw:
                        pad = len(init_num_raw)
                        num = int(init_num_raw) + idx
                        ldev_name = f"{prefix}{str(num).zfill(pad)}"[:32]
                    else:
                        ldev_name = prefix if count == 1 else f"{prefix}{idx + 1}"
                else:
                    ldev_name = f"LDEV_{lid:04X}"

                ldev = txn_engine.execute_create_ldev(
                    ldev_id=lid,
                    size_bytes=size_bytes,
                    name=ldev_name,
                    pool_id=int(pool_id) if prov_type == "DP" else None,
                    parity_group_id=str(pg_id) if prov_type != "DP" else None,
                    emulation_type=emulation,
                    clpr_id=clpr_id,
                    caller_interface="TRAINEE_UI",
                )
                created.append({"ldev_id": ldev.ldev_id, "ldev_hex": ldev.ldev_hex, "name": ldev.name, "size_bytes": ldev.size_bytes})

            _audit("TRAINEE_UI", "CREATE_LDEVS", f"{len(created)} LDEVs",
                   f"Created {len(created)} {prov_type} LDEV(s) ({cap_val} {cap_unit} each, CLPR {clpr_id})")
            emit_event("storage", "storage.ldev_created", "LDEV", ",".join(c["ldev_hex"] for c in created),
                       f"Created {len(created)} LDEV(s): {created[0]['name']}...")
            return {"success": True, "created": created}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/ldevs/expand")
    def expand_ldev(req: Dict[str, Any]) -> Dict[str, Any]:
        st = txn_engine.state.storage
        try:
            ldev_id = int(req.get("ldev_id"))
            mode = str(req.get("mode", "additional")).strip().lower()  # "total" or "additional"
            value = float(req.get("capacity_value", 0))
            unit = str(req.get("capacity_unit", "GB"))
            ldev = st.ldevs.get(ldev_id)
            if not ldev:
                raise ResourceNotFoundError("LDEV", f"0x{ldev_id:04X}")
            if value <= 0:
                raise PreconditionError("Expansion capacity must be greater than 0.")
            delta_or_total = align_capacity_to_block(_unit_to_bytes(value, unit))
            min_add_bytes = int(0.01 * 1024 * 1024 * 1024)  # 0.01 GB per SOP PDF p. 15

            if mode == "additional":
                if delta_or_total < min_add_bytes:
                    raise PreconditionError("Additional capacity must be at least 0.01 GB (SOP PDF p. 15).")
                new_total = ldev.size_bytes + delta_or_total
            elif mode == "total":
                if delta_or_total <= ldev.size_bytes:
                    raise PreconditionError("New total capacity must be strictly greater than current LDEV capacity.")
                if (delta_or_total - ldev.size_bytes) < min_add_bytes:
                    raise PreconditionError("Capacity increase must be at least 0.01 GB (SOP PDF p. 15).")
                new_total = delta_or_total
            else:
                raise PreconditionError("Mode must be 'total' or 'additional'.")

            if ldev.is_external:
                raise PreconditionError("External-backed LDEVs cannot be expanded via V-VOL expansion. Expand the external volume on the external storage array.")
            pair_ref = UvmEngine._ldev_in_copy_pair(txn_engine.state, ldev_id)
            if pair_ref:
                raise PreconditionError(f"Cannot expand LDEV {ldev.ldev_hex} while participating in active {pair_ref}.")

            delta_bytes = new_total - ldev.size_bytes
            if ldev.pool_id is not None and ldev.pool_id in st.pools:
                pool = st.pools[ldev.pool_id]
                if pool.subscription_limit_pct > 0 and delta_bytes > pool.free_capacity_bytes:
                    raise PreconditionError(
                        f"Expansion (+{delta_bytes} B) exceeds pool {pool.pool_id} free capacity ({pool.free_capacity_bytes} B)."
                    )
                ldev.size_bytes = new_total
                pool.used_capacity_bytes = min(pool.total_capacity_bytes, pool.used_capacity_bytes + delta_bytes)
            elif ldev.parity_group_id and ldev.parity_group_id in st.parity_groups:
                pg = st.parity_groups[ldev.parity_group_id]
                if delta_bytes > pg.available_capacity_bytes:
                    raise PreconditionError(
                        f"Expansion (+{delta_bytes} B) exceeds Parity Group '{pg.pg_id}' available capacity ({pg.available_capacity_bytes} B)."
                    )
                ldev.size_bytes = new_total
                pg.available_capacity_bytes -= delta_bytes
            else:
                ldev.size_bytes = new_total

            updated = ldev
            _audit("TRAINEE_UI", "EXPAND_LDEV", updated.ldev_hex,
                   f"Expanded LDEV {updated.ldev_hex} ({updated.name}) to {updated.size_bytes} B ({mode}={value} {unit})")
            emit_event("storage", "storage.ldev_expanded", "LDEV", updated.ldev_hex,
                       f"Expanded LDEV {updated.ldev_hex} to {round(updated.size_bytes / (1024**3), 2)} GB. Rescan host OS to see new size.")
            return {
                "success": True,
                "ldev_id": updated.ldev_id,
                "new_size_bytes": updated.size_bytes,
                "host_notice": "Storage size increased. Perform a host/server rescan to recognize the expanded volume capacity (SOP PDF p. 18).",
            }
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/ldevs/delete")
    def delete_ldevs_batch(req: Dict[str, Any]) -> Dict[str, Any]:
        ldev_ids = [int(x) for x in (req.get("ldev_ids") or [])]
        if not ldev_ids:
            return _err(PreconditionError("Select at least one LDEV to delete."))
        conn = txn_engine.state.connectivity
        st = txn_engine.state.storage
        try:
            # Pre-validate all before deleting any
            for lid in ldev_ids:
                ldev = st.ldevs.get(lid)
                if not ldev:
                    raise ResourceNotFoundError("LDEV", f"0x{lid:04X}")
                path_cnt = sum(1 for hg in conn.host_groups.values() for lm in hg.lun_mappings.values() if lm.ldev_id == lid)
                if path_cnt > 0:
                    raise PreconditionError(
                        f"Cannot delete LDEV {ldev.ldev_hex}: Number of Paths is {path_cnt} (must be 0 per SOP PDF p. 18). Unmap LUN paths first."
                    )
                if ldev.is_external:
                    raise PreconditionError(
                        f"Cannot delete external-backed LDEV {ldev.ldev_hex} directly here. Delete its mapping from Universal Volume Manager (External Storage)."
                    )
                pair_ref = UvmEngine._ldev_in_copy_pair(txn_engine.state, lid)
                if pair_ref:
                    raise PreconditionError(f"Cannot delete LDEV {ldev.ldev_hex}: in use by {pair_ref}.")

            deleted = []
            for lid in ldev_ids:
                txn_engine.execute_delete_ldev(ldev_id=lid, caller_interface="TRAINEE_UI")
                deleted.append(lid)
            _audit("TRAINEE_UI", "DELETE_LDEVS", ",".join(f"0x{x:04X}" for x in deleted), f"Deleted {len(deleted)} LDEV(s)")
            emit_event("storage", "storage.ldev_deleted", "LDEV", ",".join(f"0x{x:04X}" for x in deleted), f"Deleted {len(deleted)} LDEV(s)")
            return {"success": True, "deleted": deleted}
        except Exception as exc:
            return _err(exc)

    # ─── 6. Batch LUN Mapping & Unmapping (SOP PDF §§6–7) ────────────────────

    @router.post("/api/v1/trainee/hosts/map-lun-batch")
    def map_lun_batch(req: Dict[str, Any]) -> Dict[str, Any]:
        """Maps one or more LDEVs to one or more Host Groups with explicit or auto-assigned LUN IDs."""
        mappings = req.get("mappings") or []
        if not mappings:
            return _err(PreconditionError("No LUN path mappings provided."))
        try:
            results = []
            for m in mappings:
                port_id = str(m["port_id"]).strip()
                hg_id = int(m["host_group_id"])
                ldev_id = int(m["ldev_id"])
                hg = txn_engine.state.connectivity.host_groups.get(f"{port_id}:{hg_id}")
                if not hg:
                    raise ResourceNotFoundError("Host Group", f"{port_id}:{hg_id}")
                raw_lun = m.get("lun_id")
                if raw_lun is None or str(raw_lun).strip() == "":
                    lun_id = 0
                    while lun_id in hg.lun_mappings and lun_id < 2048:
                        lun_id += 1
                else:
                    lun_id = int(raw_lun)
                txn_engine.execute_add_lun_mapping(
                    port_id=port_id,
                    host_group_id=hg_id,
                    lun_id=lun_id,
                    ldev_id=ldev_id,
                    caller_interface="TRAINEE_UI",
                )
                results.append({"port_id": port_id, "host_group_id": hg_id, "lun_id": lun_id, "ldev_id": ldev_id})
            _audit("TRAINEE_UI", "MAP_LUN_BATCH", f"{len(results)} path(s)", f"Created {len(results)} LUN path(s).")
            emit_event("connectivity", "connectivity.lun_mapped", "LUN_MAPPING", f"{len(results)}_paths", f"Added {len(results)} LUN path(s).")
            return {"success": True, "mappings": results}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/hosts/unmap-lun-batch")
    def unmap_lun_batch(req: Dict[str, Any]) -> Dict[str, Any]:
        """Deletes selected LUN paths or all defined LUN paths for selected LDEVs (SOP PDF p. 26)."""
        conn = txn_engine.state.connectivity
        delete_all_for_ldevs = req.get("delete_all_for_ldev_ids") or []
        explicit_paths = req.get("paths") or []
        try:
            removed = []
            if delete_all_for_ldevs:
                target_set = {int(x) for x in delete_all_for_ldevs}
                to_delete = []
                for hg in conn.host_groups.values():
                    for lm in list(hg.lun_mappings.values()):
                        if lm.ldev_id in target_set:
                            to_delete.append((hg.port_id, hg.host_group_id, lm.lun_id, lm.ldev_id))
                for pid, hgid, lun_id, lid in to_delete:
                    txn_engine.execute_delete_lun_mapping(pid, hgid, lun_id, caller_interface="TRAINEE_UI")
                    removed.append({"port_id": pid, "host_group_id": hgid, "lun_id": lun_id, "ldev_id": lid})
            else:
                for p in explicit_paths:
                    pid = str(p["port_id"]).strip()
                    hgid = int(p["host_group_id"])
                    lun_id = int(p["lun_id"])
                    txn_engine.execute_delete_lun_mapping(pid, hgid, lun_id, caller_interface="TRAINEE_UI")
                    removed.append({"port_id": pid, "host_group_id": hgid, "lun_id": lun_id})
            if not removed:
                raise PreconditionError("No matching LUN paths found to delete.")
            _audit("TRAINEE_UI", "UNMAP_LUN_BATCH", f"{len(removed)} path(s)", f"Removed {len(removed)} LUN path(s).")
            emit_event("connectivity", "connectivity.lun_unmapped", "LUN_MAPPING", f"{len(removed)}_paths", f"Deleted {len(removed)} LUN path(s).")
            return {"success": True, "removed": removed}
        except Exception as exc:
            return _err(exc)

    # ─── 7. User Account Editing (Meeting Requirement) ───────────────────────

    @router.put("/api/v1/trainee/users/{user_id}")
    def update_user_account(user_id: str, req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            role_raw = req.get("role")
            groups = [_ROLE_TO_GROUP.get(str(role_raw).strip(), str(role_raw).strip())] if role_raw else None
            is_locked = req.get("is_locked")
            password = req.get("password") or None
            auth_service.update_user(user_id, user_groups=groups, is_locked=is_locked, password=password)
            updated = next(u for u in auth_service.list_users() if u["user_id"] == user_id)
            _audit("ADMIN_UI", "EDIT_USER", user_id, f"Updated user '{user_id}' (role={updated['role']}, status={updated['status']})")
            return {"success": True, "user": updated}
        except Exception as exc:
            return _err(exc)

    # ─── 8. Universal Volume Manager (UVM) API (rd703312.pdf) ────────────────

    @router.get("/api/v1/trainee/uvm/overview")
    def get_uvm_overview() -> Dict[str, Any]:
        uvm = txn_engine.state.uvm
        conn = txn_engine.state.connectivity
        ext_ports = [p.to_dict() for p in conn.ports.values() if p.port_attribute == PortAttribute.EXTERNAL]
        total_paths = sum(len(pg.paths) for pg in uvm.path_groups.values())
        total_mapped_cap = sum(m.capacity_bytes for m in uvm.mapped_volumes.values())

        # Include host LU path counts for each mapped external volume
        mapped_out = []
        for mv in uvm.mapped_volumes.values():
            d = mv.to_dict()
            d["host_lu_path_count"] = (
                sum(1 for hg in conn.host_groups.values() for lm in hg.lun_mappings.values() if lm.ldev_id == mv.ldev_id)
                if mv.ldev_id is not None else 0
            )
            d["ldev_hex"] = f"{(mv.ldev_id >> 8) & 0xFF:02X}:{mv.ldev_id & 0xFF:02X}" if mv.ldev_id is not None else None
            d["host_io_ready"] = mv.status == ExternalStorageStatus.NORMAL and d["host_lu_path_count"] > 0
            mapped_out.append(d)

        systems_out = []
        for s in uvm.systems.values():
            sd = s.to_dict()
            sd["path_group_count"] = sum(1 for pg in uvm.path_groups.values() if pg.external_system_id == s.system_id)
            sd["mapped_volume_count"] = sum(1 for mv in uvm.mapped_volumes.values() if mv.external_system_id == s.system_id)
            systems_out.append(sd)

        paths_flat = []
        for pg in uvm.path_groups.values():
            sys_obj = uvm.systems.get(pg.external_system_id)
            for p in pg.paths:
                pd = p.to_dict()
                pd["path_group_id"] = pg.path_group_id
                pd["path_group_name"] = pg.name
                pd["external_display_name"] = sys_obj.display_name if sys_obj else p.external_system_id
                paths_flat.append(pd)

        return {
            "summary": {
                "external_system_count": len(uvm.systems),
                "external_volume_count": len(uvm.mapped_volumes),
                "external_path_count": total_paths,
                "external_path_group_count": len(uvm.path_groups),
                "external_volume_capacity_bytes": total_mapped_cap,
                "local_external_port_count": len(ext_ports),
            },
            "systems": systems_out,
            "path_groups": [pg.to_dict() for pg in uvm.path_groups.values()],
            "paths": paths_flat,
            "discovered_volumes": [v.to_dict() for v in uvm.discovered_volumes.values()],
            "mapped_volumes": mapped_out,
            "default_policies": uvm.default_policies.to_dict(),
            "local_external_ports": ext_ports,
            "allowed_emulations": ALLOWED_EMULATION_TYPES,
            "allowed_mp_blades": ALLOWED_MP_BLADES,
            "simulation_notice": (
                "SIMULATED UVM: External arrays, target ports, Cache Mode async/sync write propagation, and "
                "destaging are modeled in software for training aligned with rd703312.pdf. No physical FC fabric I/O occurs."
            ),
        }

    @router.post("/api/v1/trainee/uvm/systems")
    def register_external_system(req: Dict[str, Any]) -> Dict[str, Any]:
        uvm = txn_engine.state.uvm
        try:
            sys_id = str(req.get("system_id", "")).strip()
            vendor = str(req.get("vendor", "HITACHI")).strip().upper()
            model = str(req.get("model", "VSP")).strip()
            serial = str(req.get("serial_number", "")).strip()
            path_mode = ExternalPathMode(str(req.get("path_mode", "Multi")))
            if not sys_id or not serial:
                raise PreconditionError("System ID and Serial Number are required.")
            if sys_id in uvm.systems:
                raise PreconditionError(f"External system '{sys_id}' already exists.")
            wwn_a = normalize_wwn(str(req.get("target_wwn_1") or "50060E8020000001"))
            wwn_b = normalize_wwn(str(req.get("target_wwn_2") or "50060E8020000002"))
            sys_obj = ExternalStorageSystem(
                system_id=sys_id,
                vendor=vendor,
                model=model,
                serial_number=serial,
                path_mode=path_mode,
                target_ports=[
                    ExternalTargetPort(port_id="EXT-P1", wwn=wwn_a, speed_gbps=16, discovered=False),
                    ExternalTargetPort(port_id="EXT-P2", wwn=wwn_b, speed_gbps=16, discovered=False),
                ],
                is_generic=(model.lower() == "(generic)"),
            )
            uvm.systems[sys_id] = sys_obj
            # Seed a discoverable volume if requested
            vol_gb = int(req.get("sample_volume_gb", 100) or 100)
            vol_id = f"EXTVOL-{len(uvm.discovered_volumes) + 1:02d}"
            uvm.discovered_volumes[vol_id] = ExternalVolumeSource(
                ext_vol_id=vol_id,
                external_system_id=sys_id,
                lun_id=0,
                name=f"{sys_id}_LUN0",
                capacity_bytes=vol_gb * 1024 * 1024 * 1024,
                wwn=f"60060E80{serial.zfill(8)}00000001"[:24],
            )
            _audit("TRAINEE_UI", "UVM_REGISTER_SYSTEM", sys_id, f"Registered external storage system {sys_obj.display_name} ({path_mode.value})")
            return {"success": True, "system": sys_obj.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/discover-ports")
    def uvm_discover_ports(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            local_ports = [str(p).strip() for p in (req.get("local_port_ids") or []) if str(p).strip()]
            discovered = UvmEngine.discover_external_target_ports(txn_engine.state, local_ports)
            _audit("TRAINEE_UI", "UVM_DISCOVER_PORTS", ",".join(local_ports), f"Discovered {len(discovered)} external target path candidate(s).")
            return {"success": True, "discovered": discovered}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/path-groups")
    def uvm_create_path_group(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            pg = UvmEngine.create_path_group(
                state=txn_engine.state,
                external_system_id=str(req.get("external_system_id", "")),
                paths_spec=req.get("paths") or [],
                initial_pg_id=int(req.get("initial_pg_id", 0) or 0),
                name=str(req.get("name", "")),
            )
            _audit("TRAINEE_UI", "UVM_CREATE_PATH_GROUP", str(pg.path_group_id), f"Created {pg.name} for {pg.external_system_id} with {len(pg.paths)} path(s)")
            emit_event("storage", "uvm.path_group_created", "EXT_PATH_GROUP", str(pg.path_group_id), f"Created External Path Group {pg.name}")
            return {"success": True, "path_group": pg.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.put("/api/v1/trainee/uvm/path-groups/{path_group_id}/paths")
    def uvm_update_path_group_paths(path_group_id: int, req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            pg = UvmEngine.update_path_group_paths(txn_engine.state, path_group_id, req.get("paths") or [])
            _audit("TRAINEE_UI", "UVM_EDIT_PATHS", str(path_group_id), f"Updated {len(pg.paths)} path(s)/priorities in {pg.name}")
            return {"success": True, "path_group": pg.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/paths/disconnect")
    def uvm_disconnect_paths(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            count = UvmEngine.set_paths_connection_state(
                txn_engine.state,
                mode=str(req.get("mode", "port")).lower(),
                value=str(req.get("value", "")),
                disconnect=True,
            )
            _audit("TRAINEE_UI", "UVM_DISCONNECT_PATHS", str(req.get("value")), f"Disconnected {count} path(s) by {req.get('mode')}")
            emit_event("connectivity", "uvm.path_disconnected", "EXT_PATH", str(req.get("value")), f"Disconnected {count} external path(s)", EventSeverity.WARNING)
            return {"success": True, "affected_paths": count}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/paths/reconnect")
    def uvm_reconnect_paths(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            count = UvmEngine.set_paths_connection_state(
                txn_engine.state,
                mode=str(req.get("mode", "port")).lower(),
                value=str(req.get("value", "")),
                disconnect=False,
            )
            _audit("TRAINEE_UI", "UVM_RECONNECT_PATHS", str(req.get("value")), f"Reconnected {count} path(s) by {req.get('mode')}")
            emit_event("connectivity", "uvm.path_reconnected", "EXT_PATH", str(req.get("value")), f"Reconnected {count} external path(s)")
            return {"success": True, "affected_paths": count}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/paths/delete")
    def uvm_delete_paths(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path_ids = req.get("path_ids") or []
            delete_all = bool(req.get("delete_all", False))
            removed = UvmEngine.delete_external_paths(
                txn_engine.state,
                path_ids=path_ids,
                delete_all=delete_all,
            )
            summary_ids = ", ".join(r["path_id"] for r in removed[:5]) + ("..." if len(removed) > 5 else "")
            _audit("TRAINEE_UI", "UVM_DELETE_PATHS", f"{len(removed)} path(s)", f"Deleted external path(s): {summary_ids}")
            emit_event(
                "connectivity",
                "uvm.path_deleted",
                "EXT_PATH",
                f"{len(removed)}_paths",
                f"Deleted {len(removed)} external path(s): {summary_ids}",
                EventSeverity.WARNING,
            )
            return {"success": True, "removed": removed, "deleted_count": len(removed)}
        except Exception as exc:
            return _err(exc)

    # ─── 9. Volume Migration (External -> Internal) ───────────────────────────

    @router.get("/api/v1/trainee/uvm/migrations")
    def uvm_get_migrations() -> Dict[str, Any]:
        return UvmEngine.get_migration_overview(txn_engine.state)

    @router.post("/api/v1/trainee/uvm/migrations/validate")
    def uvm_validate_migration(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            src_id = int(req.get("source_ldev_id"))
            dst_id = int(req.get("dest_ldev_id"))
            info = UvmEngine.validate_volume_migration(txn_engine.state, src_id, dst_id)
            return {
                "success": True,
                "valid": True,
                "source_ldev_id": info["source_ldev"].ldev_id,
                "source_ldev_hex": info["source_ldev"].ldev_hex,
                "source_external_system": info["source_system_name"],
                "dest_ldev_id": info["dest_ldev"].ldev_id,
                "dest_ldev_hex": info["dest_ldev"].ldev_hex,
                "dest_pool_name": info["dest_pool_name"],
                "capacity_bytes": info["source_ldev"].size_bytes,
                "dest_capacity_bytes": info["dest_ldev"].size_bytes,
                "message": "Migration configuration is valid. Destination internal volume is empty and unmapped.",
            }
        except Exception as exc:
            return {"success": False, "valid": False, "error": str(exc)}

    @router.post("/api/v1/trainee/uvm/migrations/start")
    def uvm_start_migration(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            src_id = int(req.get("source_ldev_id"))
            dst_id = int(req.get("dest_ldev_id"))
            task = UvmEngine.start_volume_migration(
                txn_engine.state,
                source_ldev_id=src_id,
                dest_ldev_id=dst_id,
                sim_time=txn_engine.clock.current_time,
            )
            _audit(
                "TRAINEE_UI",
                "UVM_MIGRATION_START",
                task.task_id,
                f"Started simulated migration {task.task_id}: external LDEV 0x{src_id:04X} -> internal LDEV 0x{dst_id:04X}",
            )
            emit_event(
                "storage",
                "uvm.migration_started",
                "VOLUME_MIGRATION",
                task.task_id,
                f"Started simulated volume migration {task.task_id} (0x{src_id:04X} -> 0x{dst_id:04X})",
            )
            return {"success": True, "migration": task.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/migrations/{task_id}/complete")
    def uvm_complete_migration(task_id: str) -> Dict[str, Any]:
        try:
            task = UvmEngine.complete_volume_migration(
                txn_engine.state,
                task_id=task_id,
                sim_time=txn_engine.clock.current_time,
            )
            if task.status.value == "Failed":
                _audit("TRAINEE_UI", "UVM_MIGRATION_FAILED", task.task_id, task.result_summary, "FAILED")
                emit_event("storage", "uvm.migration_failed", "VOLUME_MIGRATION", task.task_id, task.result_summary, EventSeverity.ERROR)
                return {"success": False, "error": task.error_message or task.result_summary, "migration": task.to_dict()}
            _audit("TRAINEE_UI", "UVM_MIGRATION_COMPLETED", task.task_id, task.result_summary)
            emit_event("storage", "uvm.migration_completed", "VOLUME_MIGRATION", task.task_id, task.result_summary)
            return {"success": True, "migration": task.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/migrations/{task_id}/fail")
    def uvm_fail_migration(task_id: str, req: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        try:
            reason = str((req or {}).get("reason") or "Migration aborted by operator.").strip()
            task = UvmEngine.fail_volume_migration(
                txn_engine.state,
                task_id=task_id,
                reason=reason,
                sim_time=txn_engine.clock.current_time,
            )
            _audit("TRAINEE_UI", "UVM_MIGRATION_FAILED", task.task_id, task.result_summary, "FAILED")
            emit_event("storage", "uvm.migration_failed", "VOLUME_MIGRATION", task.task_id, task.result_summary, EventSeverity.WARNING)
            return {"success": True, "migration": task.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.put("/api/v1/trainee/uvm/paths/wwn")
    def uvm_edit_wwn(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            count = UvmEngine.edit_external_wwn_settings(
                txn_engine.state,
                external_wwn=str(req.get("external_wwn", "")),
                q_depth=int(req["q_depth"]) if req.get("q_depth") is not None else None,
                io_timeout_sec=int(req["io_timeout_sec"]) if req.get("io_timeout_sec") is not None else None,
                path_blockade_watch_sec=int(req["path_blockade_watch_sec"]) if req.get("path_blockade_watch_sec") is not None else None,
            )
            _audit("TRAINEE_UI", "UVM_EDIT_WWN", str(req.get("external_wwn")), f"Updated WWN settings on {count} path(s)")
            return {"success": True, "updated_paths": count}
        except Exception as exc:
            return _err(exc)

    @router.put("/api/v1/trainee/uvm/policies")
    def uvm_edit_policies(req: Dict[str, Any]) -> Dict[str, Any]:
        pol = txn_engine.state.uvm.default_policies
        try:
            if "allow_simultaneous_ldev_creation" in req:
                pol.allow_simultaneous_ldev_creation = bool(req["allow_simultaneous_ldev_creation"])
            if "use_external_system_config" in req:
                pol.use_external_system_config = bool(req["use_external_system_config"])
            if "base_emulation_type" in req:
                em = str(req["base_emulation_type"]).upper()
                if em not in ALLOWED_EMULATION_TYPES:
                    raise PreconditionError(f"Unsupported emulation type '{em}'.")
                pol.base_emulation_type = em
            if "clpr_id" in req:
                c = int(req["clpr_id"])
                if not (0 <= c <= 31):
                    raise PreconditionError("CLPR ID must be 0..31.")
                pol.clpr_id = c
            if "cache_mode_enabled" in req:
                pol.cache_mode_enabled = bool(req["cache_mode_enabled"])
            if "inflow_control_enabled" in req:
                pol.inflow_control_enabled = bool(req["inflow_control_enabled"])
            if "load_balance_mode" in req:
                pol.load_balance_mode = ExternalLoadBalanceMode(str(req["load_balance_mode"]))
            if "mp_blade" in req:
                mb = str(req["mp_blade"])
                if mb not in ALLOWED_MP_BLADES:
                    raise PreconditionError(f"Invalid MP Blade '{mb}'.")
                pol.mp_blade = mb
            _audit("TRAINEE_UI", "UVM_EDIT_POLICIES", "default_policies", f"Updated UVM policies (CacheMode={pol.cache_mode_enabled}, Inflow={pol.inflow_control_enabled}, LB={pol.load_balance_mode.value})")
            return {"success": True, "policies": pol.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/volumes/map")
    def uvm_map_volume(req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            mv = UvmEngine.map_external_volume(
                state=txn_engine.state,
                path_group_id=int(req.get("path_group_id")),
                ext_vol_id=str(req.get("ext_vol_id", "")),
                exg_id=str(req.get("exg_id", "1-1")),
                allow_simultaneous_ldev=req.get("allow_simultaneous_ldev_creation"),
                use_ext_system_config=req.get("use_external_system_config"),
                base_emulation_type=req.get("base_emulation_type"),
                clpr_id=req.get("clpr_id"),
                cache_mode_enabled=req.get("cache_mode_enabled"),
                inflow_control_enabled=req.get("inflow_control_enabled"),
                load_balance_mode=req.get("load_balance_mode"),
                mp_blade=req.get("mp_blade"),
                ldev_name=str(req.get("ldev_name", "")),
                requested_ldev_id=int(req["requested_ldev_id"]) if req.get("requested_ldev_id") not in (None, "") else None,
                sim_time=txn_engine.clock.current_time,
            )
            _audit("TRAINEE_UI", "UVM_MAP_VOLUME", mv.mapping_id, f"Mapped {mv.ext_vol_id} -> LDEV {mv.ldev_id} (CacheMode={mv.cache_mode_enabled}, CLPR={mv.clpr_id})")
            emit_event("storage", "uvm.volume_mapped", "EXT_VOLUME", mv.mapping_id, f"Mapped external volume {mv.ext_vol_id} to local LDEV {mv.ldev_id}")
            return {"success": True, "mapped_volume": mv.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.put("/api/v1/trainee/uvm/volumes/{mapping_id}")
    def uvm_edit_volume(mapping_id: str, req: Dict[str, Any]) -> Dict[str, Any]:
        try:
            mv = UvmEngine.edit_mapped_volume(
                state=txn_engine.state,
                mapping_id=mapping_id,
                cache_mode_enabled=req.get("cache_mode_enabled"),
                inflow_control_enabled=req.get("inflow_control_enabled"),
                load_balance_mode=req.get("load_balance_mode"),
                mp_blade=req.get("mp_blade"),
            )
            _audit("TRAINEE_UI", "UVM_EDIT_VOLUME", mapping_id, f"Updated volume {mapping_id} (CacheMode={mv.cache_mode_enabled}, Inflow={mv.inflow_control_enabled}, LB={mv.load_balance_mode.value}, MPB={mv.mp_blade})")
            return {"success": True, "mapped_volume": mv.to_dict()}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/volumes/{mapping_id}/disconnect")
    def uvm_disconnect_volume(mapping_id: str) -> Dict[str, Any]:
        try:
            mv = UvmEngine.disconnect_mapped_volume(txn_engine.state, mapping_id)
            _audit("TRAINEE_UI", "UVM_DISCONNECT_VOLUME", mapping_id, f"Cache destage completed; volume {mapping_id} disconnected.")
            emit_event("storage", "uvm.volume_disconnected", "EXT_VOLUME", mapping_id, f"External volume {mapping_id} disconnected (simulated cache destage complete).", EventSeverity.WARNING)
            return {"success": True, "mapped_volume": mv.to_dict(), "transition": "Cache Destage -> Disconnect"}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/volumes/{mapping_id}/reconnect")
    def uvm_reconnect_volume(mapping_id: str) -> Dict[str, Any]:
        try:
            mv = UvmEngine.reconnect_mapped_volume(txn_engine.state, mapping_id)
            _audit("TRAINEE_UI", "UVM_RECONNECT_VOLUME", mapping_id, f"Reconnected volume {mapping_id} -> status={mv.status.value}")
            emit_event("storage", "uvm.volume_reconnected", "EXT_VOLUME", mapping_id, f"External volume {mapping_id} reconnected -> {mv.status.value}")
            return {"success": True, "mapped_volume": mv.to_dict(), "transition": f"Checking -> {mv.status.value}"}
        except Exception as exc:
            return _err(exc)

    @router.delete("/api/v1/trainee/uvm/volumes/{mapping_id}")
    def uvm_delete_volume_mapping(mapping_id: str, force_without_destage: bool = False) -> Dict[str, Any]:
        try:
            UvmEngine.delete_mapped_volume(
                txn_engine.state,
                mapping_id=mapping_id,
                force_without_destage=force_without_destage,
            )
            _audit("TRAINEE_UI", "UVM_DELETE_MAPPING", mapping_id, f"Deleted external volume mapping {mapping_id} (force_without_destage={force_without_destage})")
            emit_event("storage", "uvm.volume_unmapped", "EXT_VOLUME", mapping_id, f"Deleted external volume mapping {mapping_id}")
            return {"success": True, "message": f"Deleted mapping {mapping_id}"}
        except Exception as exc:
            return _err(exc)

    @router.post("/api/v1/trainee/uvm/systems/{system_id}/disconnect")
    def uvm_disconnect_system(system_id: str) -> Dict[str, Any]:
        uvm = txn_engine.state.uvm
        if system_id not in uvm.systems:
            return _err(ResourceNotFoundError("External Storage System", system_id))
        try:
            # Atomic pre-validation so no volume is disconnected if another volume has a blocker (p. 5-14..5-15)
            mvs = UvmEngine.validate_disconnect_system(txn_engine.state, system_id)
            for mv in mvs:
                UvmEngine.disconnect_mapped_volume(txn_engine.state, mv.mapping_id)
            uvm.systems[system_id].status = ExternalStorageStatus.DISCONNECT
            _audit("TRAINEE_UI", "UVM_DISCONNECT_SYSTEM", system_id, f"Disconnected external system {system_id} ({len(mvs)} mapped volume(s)).")
            emit_event("storage", "uvm.system_disconnected", "EXT_SYSTEM", system_id, f"Disconnected external storage system {system_id}", EventSeverity.WARNING)
            return {"success": True, "disconnected_volumes": len(mvs)}
        except Exception as exc:
            return _err(exc)

    @router.get("/api/v1/trainee/uvm/volumes/{mapping_id}/properties")
    def uvm_volume_properties(mapping_id: str) -> Dict[str, Any]:
        """Returns View External LUN Properties projection (rd703312.pdf p. D-41..D-43)."""
        from vsp5600.domain.uvm.engine import CONTROL_INFO_BLOCKS
        uvm = txn_engine.state.uvm
        conn = txn_engine.state.connectivity
        mv = uvm.mapped_volumes.get(mapping_id)
        if not mv:
            return _err(ResourceNotFoundError("Mapped External Volume", mapping_id))
        ext_vol = uvm.discovered_volumes.get(mv.ext_vol_id)
        sys_obj = uvm.systems.get(mv.external_system_id)
        pg = uvm.path_groups.get(mv.path_group_id)
        lu_paths = (
            [
                {"port_id": hg.port_id, "host_group_id": hg.host_group_id, "host_group_name": hg.name, "lun_id": lm.lun_id}
                for hg in conn.host_groups.values()
                for lm in hg.lun_mappings.values()
                if lm.ldev_id == mv.ldev_id
            ]
            if mv.ldev_id is not None else []
        )
        ctrl_blocks = CONTROL_INFO_BLOCKS.get(mv.emulation_type, 0)
        return {
            "success": True,
            "mapping": mv.to_dict(),
            "ldev_hex": f"{(mv.ldev_id >> 8) & 0xFF:02X}:{mv.ldev_id & 0xFF:02X}" if mv.ldev_id is not None else None,
            "external_system": sys_obj.display_name if sys_obj else mv.external_system_id,
            "source_volume": ext_vol.to_dict() if ext_vol else None,
            "control_info_blocks": ctrl_blocks,
            "path_group": pg.name if pg else str(mv.path_group_id),
            "external_paths": [p.to_dict() for p in (pg.paths if pg else [])],
            "host_lu_paths": lu_paths,
            "host_io_ready": mv.status == ExternalStorageStatus.NORMAL and len(lu_paths) > 0,
        }

    @router.post("/api/v1/trainee/uvm/systems/{system_id}/reconnect")
    def uvm_reconnect_system(system_id: str) -> Dict[str, Any]:
        uvm = txn_engine.state.uvm
        if system_id not in uvm.systems:
            return _err(ResourceNotFoundError("External Storage System", system_id))
        try:
            mvs = [m for m in uvm.mapped_volumes.values() if m.external_system_id == system_id and m.status == ExternalStorageStatus.DISCONNECT]
            for mv in mvs:
                UvmEngine.reconnect_mapped_volume(txn_engine.state, mv.mapping_id)
            UvmEngine._recompute_system_status(txn_engine.state, system_id)
            _audit("TRAINEE_UI", "UVM_RECONNECT_SYSTEM", system_id, f"Reconnected external system {system_id} ({len(mvs)} volume(s)).")
            emit_event("storage", "uvm.system_reconnected", "EXT_SYSTEM", system_id, f"Reconnected external storage system {system_id}")
            return {"success": True, "reconnected_volumes": len(mvs), "status": uvm.systems[system_id].status.value}
        except Exception as exc:
            return _err(exc)

    return router
