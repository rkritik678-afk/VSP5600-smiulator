"""Universal Volume Manager (UVM) Validation & Lifecycle Engine.

Implements documented workflows and restrictions from:
Hitachi Virtual Storage Platform Hitachi Universal Volume Manager User Guide (rd703312.pdf).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import PortAttribute, PortState
from vsp5600.domain.storage.models import LdevStatus, LogicalDevice

if TYPE_CHECKING:
    from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.uvm.models import (
    ExternalLoadBalanceMode,
    ExternalMappingPolicies,
    ExternalPath,
    ExternalPathGroup,
    ExternalPathMode,
    ExternalPathStatus,
    ExternalStorageStatus,
    ExternalStorageSystem,
    ExternalTargetPort,
    MappedExternalVolume,
    VolumeMigrationStatus,
    VolumeMigrationTask,
)


# Documented limits (rd703312.pdf pp. 2-3, 4-7, 4-8, 5-8)
MAX_PATH_GROUP_ID = 63231
MAX_PATHS_PER_VOLUME = 8
MIN_OPEN_V_BLOCKS = 96_000          # ~47 MB (p. 2-3)
MIN_OTHER_BLOCKS = 77_760           # ~38 MB (p. 2-3)
MAX_EXT_VOL_BYTES = int(59.99 * 1024 * 1024 * 1024 * 1024)
MAX_OPEN_V_LDEV_BYTES = 4 * 1024 * 1024 * 1024 * 1024
ALLOWED_EMULATION_TYPES = ["OPEN-V", "OPEN-3", "OPEN-8", "OPEN-9", "OPEN-E", "OPEN-L"]
ALLOWED_MP_BLADES = ["Auto", "MPB0", "MPB1", "MPB2", "MPB3", "MPB4", "MPB5", "MPB6", "MPB7"]

# Documented Control Information Area (blocks) per emulation type (rd703312.pdf pp. 2-9..2-10)
CONTROL_INFO_BLOCKS: dict[str, int] = {
    "OPEN-V": 0,
    "OPEN-3": 11_520,
    "OPEN-8": 38_880,
    "OPEN-9": 38_880,
    "OPEN-E": 27_360,
    "OPEN-L": 10_080,
}

# Documented External Volume Group ID range (rd703312.pdf p. 4-8, D-41)
MAX_EXG_GROUP = 16_384
MAX_EXG_SEQ = 4_096


def validate_exg_id(exg_id: str) -> str:
    """Validates External Volume Group ID format 'G-S' (1-1 to 16384-4096)."""
    cleaned = (exg_id or "1-1").strip()
    parts = cleaned.split("-")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        raise PreconditionError(
            f"Invalid ExG ID '{exg_id}'. Must be '<group>-<seq>' in range 1-1 to {MAX_EXG_GROUP}-{MAX_EXG_SEQ} (UVM Guide p. 4-8)."
        )
    grp, seq = int(parts[0]), int(parts[1])
    if not (1 <= grp <= MAX_EXG_GROUP) or not (1 <= seq <= MAX_EXG_SEQ):
        raise PreconditionError(
            f"ExG ID '{cleaned}' out of documented range (1-1 to {MAX_EXG_GROUP}-{MAX_EXG_SEQ})."
        )
    return f"{grp}-{seq}"


class UvmEngine:
    """State-driven coordinator for Universal Volume Manager operations."""

    @staticmethod
    def _port_has_lu_paths(state: CanonicalStateTree, port_id: str) -> bool:
        for hg in state.connectivity.host_groups.values():
            if hg.port_id == port_id and len(hg.lun_mappings) > 0:
                return True
        return False

    @staticmethod
    def _ldev_has_lu_paths(state: CanonicalStateTree, ldev_id: Optional[int]) -> bool:
        if ldev_id is None:
            return False
        for hg in state.connectivity.host_groups.values():
            for lm in hg.lun_mappings.values():
                if lm.ldev_id == ldev_id:
                    return True
        return False

    @staticmethod
    def _ldev_in_copy_pair(state: CanonicalStateTree, ldev_id: Optional[int]) -> Optional[str]:
        if ldev_id is None:
            return None
        for p in state.replication.shadowimage_pairs.values():
            if p.pvol_ldev_id == ldev_id or p.svol_ldev_id == ldev_id:
                return f"ShadowImage pair {p.pair_id}"
        for p in state.replication.thinimage_pairs.values():
            if p.pvol_ldev_id == ldev_id or p.svol_ldev_id == ldev_id:
                return f"Thin Image snapshot #{p.snapshot_id}"
        for p in state.replication.truecopy_pairs.values():
            if p.local_ldev_id == ldev_id:
                return f"TrueCopy pair {p.pair_id}"
        for p in state.replication.ur_pairs.values():
            if p.local_ldev_id == ldev_id:
                return f"UR pair {p.pair_id}"
        for p in state.replication.gad_pairs.values():
            if p.local_ldev_id == ldev_id:
                return f"GAD pair {p.pair_id}"
        return None

    @staticmethod
    def _recompute_path_group_status(pg: ExternalPathGroup) -> None:
        if not pg.paths:
            pg.status = ExternalStorageStatus.UNKNOWN
            return
        statuses = [p.status for p in pg.paths]
        if all(s == ExternalPathStatus.NORMAL for s in statuses):
            pg.status = ExternalStorageStatus.NORMAL
        elif all(s == ExternalPathStatus.DISCONNECT for s in statuses):
            pg.status = ExternalStorageStatus.DISCONNECT
        elif all(s == ExternalPathStatus.BLOCKADE for s in statuses):
            pg.status = ExternalStorageStatus.BLOCKADE
        elif any(s == ExternalPathStatus.NORMAL for s in statuses):
            pg.status = ExternalStorageStatus.WARNING
        else:
            pg.status = ExternalStorageStatus.BLOCKADE

    @staticmethod
    def _recompute_mapped_volume_statuses(state: CanonicalStateTree, path_group_id: Optional[int] = None) -> None:
        for mv in state.uvm.mapped_volumes.values():
            if path_group_id is not None and mv.path_group_id != path_group_id:
                continue
            if mv.status == ExternalStorageStatus.DISCONNECT:
                continue
            pg = state.uvm.path_groups.get(mv.path_group_id)
            if not pg or not pg.paths:
                mv.status = ExternalStorageStatus.BLOCKADE
            else:
                normal_paths = [p for p in pg.paths if p.status == ExternalPathStatus.NORMAL]
                if len(normal_paths) == len(pg.paths):
                    mv.status = ExternalStorageStatus.NORMAL
                elif len(normal_paths) > 0:
                    mv.status = ExternalStorageStatus.WARNING
                elif all(p.status == ExternalPathStatus.DISCONNECT for p in pg.paths):
                    mv.status = ExternalStorageStatus.BLOCKADE
                else:
                    mv.status = ExternalStorageStatus.BLOCKADE
            # Sync LDEV status with mapped volume availability
            if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs:
                ldev = state.storage.ldevs[mv.ldev_id]
                if mv.status == ExternalStorageStatus.NORMAL:
                    ldev.status = LdevStatus.NML
                elif mv.status == ExternalStorageStatus.WARNING:
                    ldev.status = LdevStatus.WRN
                else:
                    ldev.status = LdevStatus.BLK

    @staticmethod
    def _recompute_system_status(state: CanonicalStateTree, system_id: str) -> None:
        sys_obj = state.uvm.systems.get(system_id)
        if not sys_obj:
            return
        mvs = [m for m in state.uvm.mapped_volumes.values() if m.external_system_id == system_id]
        if not mvs:
            pgs = [p for p in state.uvm.path_groups.values() if p.external_system_id == system_id]
            if not pgs:
                sys_obj.status = ExternalStorageStatus.NORMAL
            elif all(p.status == ExternalStorageStatus.DISCONNECT for p in pgs):
                sys_obj.status = ExternalStorageStatus.DISCONNECT
            elif any(p.status in (ExternalStorageStatus.WARNING, ExternalStorageStatus.BLOCKADE) for p in pgs):
                sys_obj.status = ExternalStorageStatus.WARNING
            else:
                sys_obj.status = ExternalStorageStatus.NORMAL
            return
        if all(m.status == ExternalStorageStatus.NORMAL for m in mvs):
            sys_obj.status = ExternalStorageStatus.NORMAL
        elif all(m.status == ExternalStorageStatus.DISCONNECT for m in mvs):
            sys_obj.status = ExternalStorageStatus.DISCONNECT
        elif all(m.status == ExternalStorageStatus.BLOCKADE for m in mvs):
            sys_obj.status = ExternalStorageStatus.BLOCKADE
        else:
            sys_obj.status = ExternalStorageStatus.WARNING

    @staticmethod
    def discover_external_target_ports(state: CanonicalStateTree, local_port_ids: List[str]) -> List[dict]:
        """Discovers external target ports via local ports configured as 'External' (rd703312.pdf p. 4-2, D-38)."""
        if not local_port_ids:
            raise PreconditionError("Select at least one local port configured with Attribute = 'External'.")
        for pid in local_port_ids:
            port = state.connectivity.ports.get(pid)
            if not port:
                raise ResourceNotFoundError("Port", pid)
            if port.port_attribute != PortAttribute.EXTERNAL:
                raise PreconditionError(
                    f"Port '{pid}' has Attribute '{port.port_attribute.value}'. "
                    "Per UVM User Guide (p. 4-2), change the port attribute to 'External' before discovery."
                )
            if port.state != PortState.NORMAL:
                raise PreconditionError(f"Local External port '{pid}' is '{port.state.value}' and cannot scan for external target ports.")

        discovered = []
        for sys_obj in state.uvm.systems.values():
            for tp in sys_obj.target_ports:
                tp.discovered = True
                for lpid in local_port_ids:
                    discovered.append({
                        "local_port_id": lpid,
                        "external_system_id": sys_obj.system_id,
                        "external_display_name": sys_obj.display_name,
                        "external_port_id": tp.port_id,
                        "external_wwn": tp.wwn,
                        "speed_gbps": tp.speed_gbps,
                    })
        return discovered

    @staticmethod
    def create_path_group(
        state: CanonicalStateTree,
        external_system_id: str,
        paths_spec: List[dict],
        initial_pg_id: int = 0,
        name: str = "",
    ) -> ExternalPathGroup:
        if external_system_id not in state.uvm.systems:
            raise ResourceNotFoundError("External Storage System", external_system_id)
        if not (0 <= initial_pg_id <= MAX_PATH_GROUP_ID):
            raise PreconditionError(f"External Path Group ID {initial_pg_id} out of range (0..{MAX_PATH_GROUP_ID}).")
        if not paths_spec:
            raise PreconditionError("At least one external path is required to create an External Path Group.")
        if len(paths_spec) > MAX_PATHS_PER_VOLUME:
            raise PreconditionError(f"Maximum {MAX_PATHS_PER_VOLUME} external paths allowed per path group (rd703312.pdf p. 2-3).")

        # Allocate next free ID starting at initial_pg_id (rd703312.pdf p. 4-7)
        pg_id = initial_pg_id
        while pg_id in state.uvm.path_groups and pg_id <= MAX_PATH_GROUP_ID:
            pg_id += 1
        if pg_id > MAX_PATH_GROUP_ID:
            raise PreconditionError("No available External Path Group IDs remaining.")

        sys_obj = state.uvm.systems[external_system_id]
        valid_wwns = {tp.wwn.upper(): tp for tp in sys_obj.target_ports}
        seen_pairs = set()
        paths: List[ExternalPath] = []
        for idx, spec in enumerate(paths_spec, start=1):
            local_pid = str(spec.get("local_port_id", "")).strip()
            ext_wwn = str(spec.get("external_wwn", "")).strip().upper().replace(":", "")
            port = state.connectivity.ports.get(local_pid)
            if not port:
                raise ResourceNotFoundError("Port", local_pid)
            if port.port_attribute != PortAttribute.EXTERNAL:
                raise PreconditionError(
                    f"Local port '{local_pid}' must have Attribute 'External' (currently '{port.port_attribute.value}')."
                )
            if ext_wwn not in valid_wwns:
                raise PreconditionError(f"External WWN '{ext_wwn}' does not belong to system '{external_system_id}'.")
            pair_key = (local_pid, ext_wwn)
            if pair_key in seen_pairs:
                raise PreconditionError(f"Duplicate path endpoint combination: {local_pid} -> {ext_wwn}.")
            seen_pairs.add(pair_key)
            paths.append(
                ExternalPath(
                    path_id=f"EP-{pg_id}-{local_pid}-{ext_wwn[-4:]}",
                    local_port_id=local_pid,
                    external_system_id=external_system_id,
                    external_wwn=ext_wwn,
                    priority=int(spec.get("priority", idx)),
                    status=ExternalPathStatus.NORMAL if port.state == PortState.NORMAL else ExternalPathStatus.BLOCKADE,
                )
            )
            valid_wwns[ext_wwn].discovered = True

        # Normalize priorities 1..N
        paths.sort(key=lambda p: p.priority)
        for i, p in enumerate(paths, start=1):
            p.priority = i

        pg = ExternalPathGroup(
            path_group_id=pg_id,
            name=name.strip() or f"EPathGroup{pg_id}",
            external_system_id=external_system_id,
            paths=paths,
        )
        UvmEngine._recompute_path_group_status(pg)
        state.uvm.path_groups[pg_id] = pg
        UvmEngine._recompute_system_status(state, external_system_id)
        return pg

    @staticmethod
    def update_path_group_paths(
        state: CanonicalStateTree,
        path_group_id: int,
        paths_spec: List[dict],
    ) -> ExternalPathGroup:
        """Updates paths and priorities in a path group. Removing a path requires it to be Disconnected (p. 5-12)."""
        pg = state.uvm.path_groups.get(path_group_id)
        if not pg:
            raise ResourceNotFoundError("External Path Group", str(path_group_id))
        if not paths_spec:
            raise PreconditionError("Path group must retain at least one path (or remove volumes first).")
        if len(paths_spec) > MAX_PATHS_PER_VOLUME:
            raise PreconditionError(f"Maximum {MAX_PATHS_PER_VOLUME} paths allowed per path group.")

        existing_by_key = {(p.local_port_id, p.external_wwn): p for p in pg.paths}
        new_keys = {
            (str(s["local_port_id"]).strip(), str(s["external_wwn"]).strip().upper().replace(":", ""))
            for s in paths_spec
        }

        # Guard: removed paths must be in Disconnect status (rd703312.pdf p. 5-12)
        for key, old_path in existing_by_key.items():
            if key not in new_keys and old_path.status == ExternalPathStatus.NORMAL:
                raise PreconditionError(
                    f"Cannot remove active path {old_path.local_port_id} -> {old_path.external_wwn}. "
                    "Disconnect the path before removing it (UVM Guide p. 5-12)."
                )

        sys_obj = state.uvm.systems[pg.external_system_id]
        valid_wwns = {tp.wwn.upper() for tp in sys_obj.target_ports}
        updated_paths: List[ExternalPath] = []
        seen = set()
        for idx, spec in enumerate(paths_spec, start=1):
            local_pid = str(spec["local_port_id"]).strip()
            ext_wwn = str(spec["external_wwn"]).strip().upper().replace(":", "")
            key = (local_pid, ext_wwn)
            if key in seen:
                raise PreconditionError(f"Duplicate path {local_pid} -> {ext_wwn}.")
            seen.add(key)
            if key in existing_by_key:
                ep = existing_by_key[key]
                ep.priority = int(spec.get("priority", idx))
                updated_paths.append(ep)
            else:
                port = state.connectivity.ports.get(local_pid)
                if not port or port.port_attribute != PortAttribute.EXTERNAL:
                    raise PreconditionError(f"Local port '{local_pid}' must be configured as Attribute 'External'.")
                if ext_wwn not in valid_wwns:
                    raise PreconditionError(f"External WWN '{ext_wwn}' not found on system '{pg.external_system_id}'.")
                updated_paths.append(
                    ExternalPath(
                        path_id=f"EP-{path_group_id}-{local_pid}-{ext_wwn[-4:]}",
                        local_port_id=local_pid,
                        external_system_id=pg.external_system_id,
                        external_wwn=ext_wwn,
                        priority=int(spec.get("priority", idx)),
                        status=ExternalPathStatus.NORMAL if port.state == PortState.NORMAL else ExternalPathStatus.BLOCKADE,
                    )
                )

        updated_paths.sort(key=lambda p: p.priority)
        for i, p in enumerate(updated_paths, start=1):
            p.priority = i
        pg.paths = updated_paths
        UvmEngine._recompute_path_group_status(pg)
        UvmEngine._recompute_mapped_volume_statuses(state, path_group_id)
        UvmEngine._recompute_system_status(state, pg.external_system_id)
        return pg

    @staticmethod
    def edit_external_wwn_settings(
        state: CanonicalStateTree,
        external_wwn: str,
        q_depth: Optional[int] = None,
        io_timeout_sec: Optional[int] = None,
        path_blockade_watch_sec: Optional[int] = None,
    ) -> int:
        """Updates QDepth, I/O Timeout, Path Blockade Watch (rd703312.pdf p. 5-8)."""
        norm_wwn = external_wwn.strip().upper().replace(":", "")
        if q_depth is not None and not (2 <= q_depth <= 128):
            raise PreconditionError(f"QDepth {q_depth} out of documented range (2..128).")
        if io_timeout_sec is not None and not (5 <= io_timeout_sec <= 240):
            raise PreconditionError(f"I/O Timeout {io_timeout_sec}s out of documented range (5..240s).")
        if path_blockade_watch_sec is not None and not (5 <= path_blockade_watch_sec <= 180):
            raise PreconditionError(
                f"Path Blockade Watch {path_blockade_watch_sec}s out of documented range (5..180s)."
            )

        updated = 0
        for pg in state.uvm.path_groups.values():
            for p in pg.paths:
                if p.external_wwn.upper() == norm_wwn:
                    if q_depth is not None:
                        p.q_depth = q_depth
                    if io_timeout_sec is not None:
                        p.io_timeout_sec = io_timeout_sec
                    if path_blockade_watch_sec is not None:
                        p.path_blockade_watch_sec = path_blockade_watch_sec
                    updated += 1
        if updated == 0:
            raise ResourceNotFoundError("External Path WWN", external_wwn)
        return updated

    @staticmethod
    def set_paths_connection_state(
        state: CanonicalStateTree,
        mode: str,
        value: str,
        disconnect: bool,
    ) -> int:
        """Disconnects or reconnects paths by local port ('port') or external WWN ('wwn') (p. 5-9..5-11)."""
        norm_val = value.strip().upper()
        if mode == "wwn":
            norm_val = norm_val.replace(":", "")
        elif mode != "port":
            raise PreconditionError("Mode must be 'port' or 'wwn'.")

        changed = 0
        affected_systems = set()
        for pg in state.uvm.path_groups.values():
            for p in pg.paths:
                match = (p.local_port_id.upper() == norm_val) if mode == "port" else (p.external_wwn.upper() == norm_val)
                if match:
                    if disconnect:
                        p.status = ExternalPathStatus.DISCONNECT
                    else:
                        local_port = state.connectivity.ports.get(p.local_port_id)
                        p.status = (
                            ExternalPathStatus.NORMAL
                            if local_port and local_port.state == PortState.NORMAL
                            else ExternalPathStatus.BLOCKADE
                        )
                    changed += 1
                    affected_systems.add(pg.external_system_id)
            UvmEngine._recompute_path_group_status(pg)
            UvmEngine._recompute_mapped_volume_statuses(state, pg.path_group_id)

        if changed == 0:
            raise ResourceNotFoundError("External Path", f"{mode}={value}")
        for sid in affected_systems:
            UvmEngine._recompute_system_status(state, sid)
        return changed

    @staticmethod
    def map_external_volume(
        state: CanonicalStateTree,
        path_group_id: int,
        ext_vol_id: str,
        exg_id: str = "1-1",
        allow_simultaneous_ldev: Optional[bool] = None,
        use_ext_system_config: Optional[bool] = None,
        base_emulation_type: Optional[str] = None,
        clpr_id: Optional[int] = None,
        cache_mode_enabled: Optional[bool] = None,
        inflow_control_enabled: Optional[bool] = None,
        load_balance_mode: Optional[str] = None,
        mp_blade: Optional[str] = None,
        ldev_name: str = "",
        requested_ldev_id: Optional[int] = None,
        sim_time: float = 0.0,
    ) -> MappedExternalVolume:
        pg = state.uvm.path_groups.get(path_group_id)
        if not pg:
            raise ResourceNotFoundError("External Path Group", str(path_group_id))
        if not pg.paths:
            raise PreconditionError(f"Path Group {path_group_id} has no external paths configured.")
        ext_vol = state.uvm.discovered_volumes.get(ext_vol_id)
        if not ext_vol:
            raise ResourceNotFoundError("External Volume", ext_vol_id)
        if ext_vol.external_system_id != pg.external_system_id:
            raise PreconditionError(
                f"External volume '{ext_vol_id}' belongs to '{ext_vol.external_system_id}', "
                f"not path group system '{pg.external_system_id}'."
            )
        if ext_vol.is_mapped:
            raise PreconditionError(f"External volume '{ext_vol_id}' is already mapped.")
        if ext_vol.is_management_lu:
            raise PreconditionError(
                f"Volume '{ext_vol.name}' is a management LU and cannot be mapped as an external volume (rd703312.pdf p. 2-5)."
            )

        policies = state.uvm.default_policies
        validated_exg = validate_exg_id(exg_id)
        create_ldev = policies.allow_simultaneous_ldev_creation if allow_simultaneous_ldev is None else allow_simultaneous_ldev
        use_ext_cfg = policies.use_external_system_config if use_ext_system_config is None else use_ext_system_config

        # Remote command device rules (rd703312.pdf p. 4-8..4-9, Table B-1 p. B-3)
        if ext_vol.is_command_device:
            if not create_ldev or not use_ext_cfg:
                raise PreconditionError(
                    "Mapping a remote command device requires both 'Allow Simultaneous Creation of LDEVs = Yes' "
                    "and 'Use External Storage System Configuration = Yes' (UVM Guide p. 4-8..4-9, Table B-1)."
                )
            if ext_vol.capacity_bytes > MAX_OPEN_V_LDEV_BYTES:
                raise PreconditionError(
                    "Remote command device capacity exceeds documented 4 TB maximum (UVM Guide Table B-1)."
                )

        emulation = (
            "OPEN-V"
            if (create_ldev and use_ext_cfg)
            else (base_emulation_type or policies.base_emulation_type)
        )
        if emulation not in ALLOWED_EMULATION_TYPES:
            raise PreconditionError(f"Unsupported emulation type '{emulation}'. Allowed: {ALLOWED_EMULATION_TYPES}")

        # Validate capacity bounds (rd703312.pdf p. 2-3, 2-9..2-10, 4-8)
        blocks = ext_vol.capacity_blocks
        min_blocks = MIN_OPEN_V_BLOCKS if emulation == "OPEN-V" else MIN_OTHER_BLOCKS
        if blocks < min_blocks:
            raise PreconditionError(
                f"External volume capacity ({blocks} blocks) is below minimum {min_blocks} blocks for {emulation}."
            )
        if ext_vol.capacity_bytes > MAX_EXT_VOL_BYTES:
            raise PreconditionError("External volume capacity exceeds documented 59.99 TB maximum.")
        ctrl_blocks = CONTROL_INFO_BLOCKS.get(emulation, 0)
        usable_bytes = max(0, (blocks - ctrl_blocks) * 512)
        if (blocks - ctrl_blocks) < min_blocks:
            raise PreconditionError(
                f"External volume usable capacity after {ctrl_blocks} control info blocks is below minimum {min_blocks} blocks for {emulation} (p. 2-9..2-10)."
            )

        eff_clpr = policies.clpr_id if clpr_id is None else int(clpr_id)
        if not (0 <= eff_clpr <= 31):
            raise PreconditionError(f"CLPR {eff_clpr} out of range (0..31).")

        # Remote command device forces Cache Mode = Disable (rd703312.pdf p. 4-10, 5-11)
        eff_cache_mode = False if ext_vol.is_command_device else (
            policies.cache_mode_enabled if cache_mode_enabled is None else bool(cache_mode_enabled)
        )
        eff_inflow = policies.inflow_control_enabled if inflow_control_enabled is None else bool(inflow_control_enabled)
        sys_obj = state.uvm.systems[ext_vol.external_system_id]

        if sys_obj.path_mode == ExternalPathMode.SINGLE:
            eff_lb = ExternalLoadBalanceMode.DISABLE
        elif load_balance_mode:
            eff_lb = ExternalLoadBalanceMode(load_balance_mode)
        else:
            eff_lb = ExternalLoadBalanceMode.DISABLE if sys_obj.is_generic else policies.load_balance_mode

        eff_blade = mp_blade or policies.mp_blade
        if eff_blade not in ALLOWED_MP_BLADES:
            raise PreconditionError(f"Invalid Processor Blade '{eff_blade}'. Allowed: {ALLOWED_MP_BLADES}")

        # Allocate local LDEV if requested
        ldev_id: Optional[int] = None
        if create_ldev:
            if requested_ldev_id is not None:
                if requested_ldev_id in state.storage.ldevs:
                    raise PreconditionError(f"LDEV ID 0x{requested_ldev_id:04X} is already in use.")
                ldev_id = requested_ldev_id
            else:
                candidate = 0x0100
                while candidate in state.storage.ldevs:
                    candidate += 1
                ldev_id = candidate

            mapping_id = f"EXTMAP-{len(state.uvm.mapped_volumes) + 1:04d}-{ext_vol.ext_vol_id}"
            local_size = min(usable_bytes, MAX_OPEN_V_LDEV_BYTES) if emulation == "OPEN-V" else usable_bytes
            new_ldev = LogicalDevice(
                ldev_id=ldev_id,
                name=ldev_name.strip() or f"EXT_{ext_vol.name}",
                size_bytes=local_size,
                status=LdevStatus.NML,
                emulation_type=emulation,
                parity_group_id=f"E{validated_exg}",
                is_formatted=True,
                formatting_progress_pct=100,
                is_command_device=ext_vol.is_command_device,
                clpr_id=eff_clpr,
                is_external=True,
                external_mapping_id=mapping_id,
            )
            state.storage.ldevs[ldev_id] = new_ldev
            if 0 in state.storage.resource_groups and ldev_id not in state.storage.resource_groups[0].assigned_ldev_ids:
                state.storage.resource_groups[0].assigned_ldev_ids.append(ldev_id)
        else:
            mapping_id = f"EXTMAP-{len(state.uvm.mapped_volumes) + 1:04d}-{ext_vol.ext_vol_id}"
            local_size = usable_bytes

        mv = MappedExternalVolume(
            mapping_id=mapping_id,
            exg_id=validated_exg,
            ext_vol_id=ext_vol_id,
            external_system_id=ext_vol.external_system_id,
            path_group_id=path_group_id,
            ldev_id=ldev_id,
            emulation_type=emulation,
            capacity_bytes=local_size,
            clpr_id=eff_clpr,
            cache_mode_enabled=eff_cache_mode,
            inflow_control_enabled=eff_inflow,
            load_balance_mode=eff_lb,
            mp_blade=eff_blade,
            path_mode=sys_obj.path_mode,
            status=ExternalStorageStatus.NORMAL,
            is_command_device=ext_vol.is_command_device,
            mapped_at=sim_time,
        )
        ext_vol.is_mapped = True
        ext_vol.mapped_ldev_id = ldev_id
        state.uvm.mapped_volumes[mapping_id] = mv
        UvmEngine._recompute_mapped_volume_statuses(state, path_group_id)
        UvmEngine._recompute_system_status(state, ext_vol.external_system_id)
        return mv

    @staticmethod
    def edit_mapped_volume(
        state: CanonicalStateTree,
        mapping_id: str,
        cache_mode_enabled: Optional[bool] = None,
        inflow_control_enabled: Optional[bool] = None,
        load_balance_mode: Optional[str] = None,
        mp_blade: Optional[str] = None,
    ) -> MappedExternalVolume:
        mv = state.uvm.mapped_volumes.get(mapping_id)
        if not mv:
            raise ResourceNotFoundError("Mapped External Volume", mapping_id)
        if cache_mode_enabled is not None:
            if mv.is_command_device and cache_mode_enabled:
                raise PreconditionError(
                    "Cannot enable Cache Mode on a remote command device (rd703312.pdf p. 5-11)."
                )
            if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs and state.storage.ldevs[mv.ldev_id].is_pool_vol:
                if bool(cache_mode_enabled) != mv.cache_mode_enabled:
                    raise PreconditionError(
                        "Cannot change Cache Mode on an external volume registered as a Pool-VOL without matching all Pool-VOLs in the pool (rd703312.pdf p. 3-3, 5-11)."
                    )
            mv.cache_mode_enabled = bool(cache_mode_enabled)
        if inflow_control_enabled is not None:
            mv.inflow_control_enabled = bool(inflow_control_enabled)
        if load_balance_mode is not None:
            if mv.path_mode == ExternalPathMode.SINGLE and load_balance_mode != ExternalLoadBalanceMode.DISABLE.value:
                raise PreconditionError(
                    "Load Balance Mode cannot be changed from 'Disable' when Path Mode is 'Single' (rd703312.pdf p. 5-6)."
                )
            mv.load_balance_mode = ExternalLoadBalanceMode(load_balance_mode)
        if mp_blade is not None:
            if mp_blade not in ALLOWED_MP_BLADES:
                raise PreconditionError(f"Invalid Processor Blade '{mp_blade}'. Allowed: {ALLOWED_MP_BLADES}")
            mv.mp_blade = mp_blade
        return mv

    @staticmethod
    def validate_disconnect_system(state: CanonicalStateTree, system_id: str) -> List[MappedExternalVolume]:
        """Atomically validates every mapped volume before disconnecting an external storage system (p. 5-14..5-15)."""
        mvs = [m for m in state.uvm.mapped_volumes.values() if m.external_system_id == system_id]
        for mv in mvs:
            pair_ref = UvmEngine._ldev_in_copy_pair(state, mv.ldev_id)
            if pair_ref:
                raise PreconditionError(
                    f"Cannot disconnect system '{system_id}': mapped volume '{mv.mapping_id}' is in active {pair_ref} (p. 5-14)."
                )
            if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs and state.storage.ldevs[mv.ldev_id].is_pool_vol:
                raise PreconditionError(
                    f"Cannot disconnect system '{system_id}': mapped volume '{mv.mapping_id}' is registered as a Pool-VOL (p. 5-15)."
                )
        return mvs

    @staticmethod
    def disconnect_mapped_volume(state: CanonicalStateTree, mapping_id: str) -> MappedExternalVolume:
        mv = state.uvm.mapped_volumes.get(mapping_id)
        if not mv:
            raise ResourceNotFoundError("Mapped External Volume", mapping_id)
        # Check prerequisites (rd703312.pdf p. 5-14..5-15)
        pair_ref = UvmEngine._ldev_in_copy_pair(state, mv.ldev_id)
        if pair_ref:
            raise PreconditionError(f"Cannot disconnect mapped external volume: LDEV is in active {pair_ref} (p. 5-14).")
        if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs and state.storage.ldevs[mv.ldev_id].is_pool_vol:
            raise PreconditionError("Cannot disconnect mapped external volume: LDEV is assigned as a Pool-VOL (p. 5-15).")
        mv.status = ExternalStorageStatus.DISCONNECT
        if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs:
            state.storage.ldevs[mv.ldev_id].status = LdevStatus.BLK
        UvmEngine._recompute_system_status(state, mv.external_system_id)
        return mv

    @staticmethod
    def reconnect_mapped_volume(state: CanonicalStateTree, mapping_id: str) -> MappedExternalVolume:
        mv = state.uvm.mapped_volumes.get(mapping_id)
        if not mv:
            raise ResourceNotFoundError("Mapped External Volume", mapping_id)
        if mv.status != ExternalStorageStatus.DISCONNECT:
            raise PreconditionError(f"Mapped volume '{mapping_id}' must be in 'Disconnect' status to reconnect.")
        pg = state.uvm.path_groups.get(mv.path_group_id)
        has_normal_path = bool(pg and any(p.status == ExternalPathStatus.NORMAL for p in pg.paths))
        if has_normal_path:
            mv.status = ExternalStorageStatus.NORMAL
            if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs:
                state.storage.ldevs[mv.ldev_id].status = LdevStatus.NML
        else:
            mv.status = ExternalStorageStatus.BLOCKADE
            if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs:
                state.storage.ldevs[mv.ldev_id].status = LdevStatus.BLK
        UvmEngine._recompute_mapped_volume_statuses(state, mv.path_group_id)
        UvmEngine._recompute_system_status(state, mv.external_system_id)
        return mv

    @staticmethod
    def delete_mapped_volume(
        state: CanonicalStateTree,
        mapping_id: str,
        confirmed_disconnected: bool = False,
        force_without_destage: bool = False,
    ) -> None:
        mv = state.uvm.mapped_volumes.get(mapping_id)
        if not mv:
            raise ResourceNotFoundError("Mapped External Volume", mapping_id)
        if UvmEngine._ldev_has_lu_paths(state, mv.ldev_id):
            raise PreconditionError(
                f"Cannot delete mapping '{mapping_id}': LDEV 0x{mv.ldev_id:04X} still has host LU path(s). Unmap LU paths first (p. 5-24)."
            )
        pair_ref = UvmEngine._ldev_in_copy_pair(state, mv.ldev_id)
        if pair_ref:
            raise PreconditionError(f"Cannot delete mapping '{mapping_id}': LDEV is in active {pair_ref} (p. 5-21).")
        if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs and state.storage.ldevs[mv.ldev_id].is_pool_vol:
            raise PreconditionError(f"Cannot delete mapping '{mapping_id}': LDEV is assigned as a Pool-VOL (p. 5-22).")
        if mv.status != ExternalStorageStatus.DISCONNECT and not force_without_destage:
            raise PreconditionError(
                "External volume is not disconnected. Disconnect it first to destage cache, "
                "or explicitly confirm force delete without cache destage (rd703312.pdf p. 5-23)."
            )
        ext_vol = state.uvm.discovered_volumes.get(mv.ext_vol_id)
        if ext_vol:
            ext_vol.is_mapped = False
            ext_vol.mapped_ldev_id = None
        if mv.ldev_id is not None and mv.ldev_id in state.storage.ldevs:
            del state.storage.ldevs[mv.ldev_id]
            for rg in state.storage.resource_groups.values():
                if mv.ldev_id in rg.assigned_ldev_ids:
                    rg.assigned_ldev_ids.remove(mv.ldev_id)
        del state.uvm.mapped_volumes[mapping_id]
        UvmEngine._recompute_system_status(state, mv.external_system_id)

    @staticmethod
    def delete_external_paths(
        state: CanonicalStateTree,
        path_ids: Optional[List[str]] = None,
        delete_all: bool = False,
    ) -> List[dict]:
        """Deletes one or more disconnected external paths atomically.

        Follows the same pre-validation + batch deletion semantics as Delete LUN Paths:
        - Active/Normal paths must be disconnected before deletion (rd703312.pdf p. 5-12).
        - Cannot remove the last remaining path of a path group that still backs mapped volumes.
        - Re-indexes remaining path priorities (1..N) and recomputes group/volume/system statuses.
        """
        path_index: dict[str, tuple[ExternalPathGroup, ExternalPath]] = {}
        for pg in state.uvm.path_groups.values():
            for ep in pg.paths:
                path_index[ep.path_id] = (pg, ep)

        if delete_all:
            target_ids = list(path_index.keys())
        else:
            target_ids = list(dict.fromkeys(str(pid).strip() for pid in (path_ids or []) if str(pid).strip()))

        if not target_ids:
            raise PreconditionError("Select at least one external path to delete.")

        # Validate existence and active status before modifying any state
        removal_by_pg: dict[int, set[str]] = {}
        for pid in target_ids:
            if pid not in path_index:
                raise ResourceNotFoundError("External Path", pid)
            pg, ep = path_index[pid]
            if ep.status == ExternalPathStatus.NORMAL:
                raise PreconditionError(
                    f"Cannot delete active external path '{ep.path_id}' ({ep.local_port_id} -> {ep.external_wwn}). "
                    "Disconnect the path before deleting it (UVM Guide p. 5-12)."
                )
            removal_by_pg.setdefault(pg.path_group_id, set()).add(pid)

        # Ensure path groups with active mapped external volumes retain at least one path
        for pg_id, rem_ids in removal_by_pg.items():
            pg = state.uvm.path_groups[pg_id]
            remaining_count = len([p for p in pg.paths if p.path_id not in rem_ids])
            dependent_mvs = [mv for mv in state.uvm.mapped_volumes.values() if mv.path_group_id == pg_id]
            if remaining_count == 0 and dependent_mvs:
                raise PreconditionError(
                    f"Cannot delete all paths from Path Group '{pg.name}' (ID {pg_id}): "
                    f"{len(dependent_mvs)} mapped external volume(s) still depend on it. "
                    "Unmap those external volumes or retain at least one path."
                )

        removed: List[dict] = []
        affected_systems: set[str] = set()
        for pg_id, rem_ids in removal_by_pg.items():
            pg = state.uvm.path_groups[pg_id]
            kept = []
            for ep in pg.paths:
                if ep.path_id in rem_ids:
                    removed.append({
                        "path_id": ep.path_id,
                        "path_group_id": pg_id,
                        "path_group_name": pg.name,
                        "local_port_id": ep.local_port_id,
                        "external_wwn": ep.external_wwn,
                        "external_system_id": ep.external_system_id,
                    })
                else:
                    kept.append(ep)
            kept.sort(key=lambda p: p.priority)
            for idx, ep in enumerate(kept, start=1):
                ep.priority = idx
            pg.paths = kept
            UvmEngine._recompute_path_group_status(pg)
            UvmEngine._recompute_mapped_volume_statuses(state, pg_id)
            affected_systems.add(pg.external_system_id)

        for sid in affected_systems:
            UvmEngine._recompute_system_status(state, sid)

        return removed

    # ─── Volume Migration (External -> Internal) ──────────────────────────────

    @staticmethod
    def _find_mapped_volume_for_ldev(state: CanonicalStateTree, ldev_id: int) -> Optional[MappedExternalVolume]:
        for mv in state.uvm.mapped_volumes.values():
            if mv.ldev_id == ldev_id:
                return mv
        return None

    @staticmethod
    def _active_migration_for_ldev(state: CanonicalStateTree, ldev_id: int) -> Optional[VolumeMigrationTask]:
        for task in state.uvm.migrations.values():
            if task.status in (VolumeMigrationStatus.PENDING, VolumeMigrationStatus.IN_PROGRESS):
                if task.source_ldev_id == ldev_id or task.dest_ldev_id == ldev_id:
                    return task
        return None

    @staticmethod
    def _is_ldev_migration_destination_used(state: CanonicalStateTree, ldev_id: int) -> Optional[VolumeMigrationTask]:
        for task in state.uvm.migrations.values():
            if task.status == VolumeMigrationStatus.COMPLETED and task.dest_ldev_id == ldev_id:
                return task
        return None

    @staticmethod
    def _source_external_accessibility_error(state: CanonicalStateTree, mv: MappedExternalVolume) -> Optional[str]:
        sys_obj = state.uvm.systems.get(mv.external_system_id)
        if not sys_obj:
            return f"External storage system '{mv.external_system_id}' is not registered or unavailable."
        if sys_obj.status in (ExternalStorageStatus.DISCONNECT, ExternalStorageStatus.BLOCKADE, ExternalStorageStatus.UNKNOWN):
            return (
                f"External storage system '{sys_obj.display_name}' is currently '{sys_obj.status.value}' "
                "and inaccessible (simulated connectivity)."
            )
        if mv.status in (ExternalStorageStatus.DISCONNECT, ExternalStorageStatus.BLOCKADE, ExternalStorageStatus.UNKNOWN, ExternalStorageStatus.DESTAGE_FAILED):
            return (
                f"Source external volume mapping '{mv.mapping_id}' is currently '{mv.status.value}' "
                "and cannot be migrated (simulated connectivity)."
            )
        pg = state.uvm.path_groups.get(mv.path_group_id)
        if not pg or not pg.paths:
            return f"Source external volume mapping '{mv.mapping_id}' has no configured external paths."
        if not any(p.status == ExternalPathStatus.NORMAL for p in pg.paths):
            return (
                f"Source external volume mapping '{mv.mapping_id}' has no active/connected external paths "
                f"in Path Group '{pg.name}' (all paths disconnected or blocked)."
            )
        return None

    @staticmethod
    def validate_volume_migration(
        state: CanonicalStateTree,
        source_ldev_id: int,
        dest_ldev_id: int,
    ) -> dict:
        """Validates an external-to-internal volume migration configuration.

        Raises PreconditionError / ResourceNotFoundError on invalid configuration;
        returns resolved source/destination metadata on success.
        """
        if source_ldev_id == dest_ldev_id:
            raise PreconditionError("Source (Primary) and Destination (Secondary) cannot be the same volume.")

        src_ldev = state.storage.ldevs.get(source_ldev_id)
        if not src_ldev:
            raise ResourceNotFoundError("Source External Volume (LDEV)", f"0x{source_ldev_id:04X}")
        if not src_ldev.is_external:
            raise PreconditionError(
                f"Source volume LDEV 0x{source_ldev_id:04X} ({src_ldev.name}) is not an external volume. "
                "Select a mapped external volume as Primary Volume."
            )
        mv = UvmEngine._find_mapped_volume_for_ldev(state, source_ldev_id)
        if not mv:
            raise PreconditionError(
                f"Source external volume LDEV 0x{source_ldev_id:04X} has no active UVM mapping record."
            )

        access_err = UvmEngine._source_external_accessibility_error(state, mv)
        if access_err:
            raise PreconditionError(access_err)

        if src_ldev.status not in (LdevStatus.NML, LdevStatus.WRN):
            raise PreconditionError(
                f"Source external volume LDEV 0x{source_ldev_id:04X} is in status '{src_ldev.status.value}' and is not eligible for migration."
            )

        src_active_mig = UvmEngine._active_migration_for_ldev(state, source_ldev_id)
        if src_active_mig:
            raise PreconditionError(
                f"Duplicate/conflicting migration: Source LDEV 0x{source_ldev_id:04X} is already participating in "
                f"active migration task '{src_active_mig.task_id}' ({src_active_mig.status.value})."
            )

        dest_ldev = state.storage.ldevs.get(dest_ldev_id)
        if not dest_ldev:
            raise ResourceNotFoundError("Destination Internal Volume (LDEV)", f"0x{dest_ldev_id:04X}")
        if dest_ldev.is_external:
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} ({dest_ldev.name}) is an external volume. "
                "Destination must be an empty internal volume."
            )
        if dest_ldev.is_pool_vol:
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} ({dest_ldev.name}) is a Pool-VOL and cannot be used as a migration destination."
            )
        if dest_ldev.is_command_device:
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} ({dest_ldev.name}) is a Command Device and cannot be used as a migration destination."
            )
        if dest_ldev.status != LdevStatus.NML:
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} is in status '{dest_ldev.status.value}' (must be Normal)."
            )
        if dest_ldev.size_bytes < src_ldev.size_bytes:
            src_gb = src_ldev.size_bytes / (1024 ** 3)
            dst_gb = dest_ldev.size_bytes / (1024 ** 3)
            raise PreconditionError(
                f"Insufficient destination capacity: destination LDEV 0x{dest_ldev_id:04X} is {dst_gb:.2f} GiB, "
                f"but source external LDEV 0x{source_ldev_id:04X} requires at least {src_gb:.2f} GiB."
            )
        if UvmEngine._ldev_has_lu_paths(state, dest_ldev_id):
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} ({dest_ldev.name}) is currently mapped to a host. "
                "Destination volume must be unmapped before and during migration."
            )
        dest_pair_ref = UvmEngine._ldev_in_copy_pair(state, dest_ldev_id)
        if dest_pair_ref:
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} is not empty/eligible: participating in {dest_pair_ref}."
            )
        dest_active_mig = UvmEngine._active_migration_for_ldev(state, dest_ldev_id)
        if dest_active_mig:
            raise PreconditionError(
                f"Duplicate/conflicting migration: Destination LDEV 0x{dest_ldev_id:04X} is already participating in "
                f"active migration task '{dest_active_mig.task_id}' ({dest_active_mig.status.value})."
            )
        prior_dest_mig = UvmEngine._is_ldev_migration_destination_used(state, dest_ldev_id)
        if prior_dest_mig:
            raise PreconditionError(
                f"Destination volume LDEV 0x{dest_ldev_id:04X} is not empty: already populated by completed migration "
                f"task '{prior_dest_mig.task_id}'."
            )

        sys_obj = state.uvm.systems.get(mv.external_system_id)
        pool_name = "—"
        if dest_ldev.pool_id is not None and dest_ldev.pool_id in state.storage.pools:
            p = state.storage.pools[dest_ldev.pool_id]
            pool_name = f"{p.pool_name} (ID:{p.pool_id})"
        elif dest_ldev.parity_group_id:
            pool_name = f"PG {dest_ldev.parity_group_id}"

        return {
            "source_ldev": src_ldev,
            "source_mapping": mv,
            "source_system_name": sys_obj.display_name if sys_obj else mv.external_system_id,
            "dest_ldev": dest_ldev,
            "dest_pool_name": pool_name,
        }

    @staticmethod
    def get_migration_overview(state: CanonicalStateTree) -> dict:
        """Returns source candidates, destination candidates, and full migration history."""
        sources: List[dict] = []
        for mv in state.uvm.mapped_volumes.values():
            if mv.ldev_id is None:
                continue
            ldev = state.storage.ldevs.get(mv.ldev_id)
            if not ldev:
                continue
            sys_obj = state.uvm.systems.get(mv.external_system_id)
            host_paths = sum(
                1 for hg in state.connectivity.host_groups.values()
                for lm in hg.lun_mappings.values() if lm.ldev_id == ldev.ldev_id
            )
            reason = UvmEngine._source_external_accessibility_error(state, mv)
            if not reason and ldev.status not in (LdevStatus.NML, LdevStatus.WRN):
                reason = f"Volume status is '{ldev.status.value}'."
            if not reason:
                active = UvmEngine._active_migration_for_ldev(state, ldev.ldev_id)
                if active:
                    reason = f"Active migration in progress ({active.task_id})."
            sources.append({
                "ldev_id": ldev.ldev_id,
                "ldev_hex": f"{(ldev.ldev_id >> 8) & 0xFF:02X}:{ldev.ldev_id & 0xFF:02X}",
                "ldev_name": ldev.name,
                "mapping_id": mv.mapping_id,
                "ext_vol_id": mv.ext_vol_id,
                "external_system_id": mv.external_system_id,
                "external_system_name": sys_obj.display_name if sys_obj else mv.external_system_id,
                "system_status": sys_obj.status.value if sys_obj else "Unknown",
                "capacity_bytes": ldev.size_bytes,
                "status": mv.status.value,
                "ldev_status": ldev.status.value,
                "host_lu_path_count": host_paths,
                "eligible": reason is None,
                "ineligible_reason": reason,
            })

        destinations: List[dict] = []
        for ldev in sorted(state.storage.ldevs.values(), key=lambda x: x.ldev_id):
            if ldev.is_external or ldev.is_pool_vol:
                continue
            host_paths = sum(
                1 for hg in state.connectivity.host_groups.values()
                for lm in hg.lun_mappings.values() if lm.ldev_id == ldev.ldev_id
            )
            pool_name = "—"
            if ldev.pool_id is not None and ldev.pool_id in state.storage.pools:
                p = state.storage.pools[ldev.pool_id]
                pool_name = f"{p.pool_name} (ID:{p.pool_id})"
            elif ldev.parity_group_id:
                pool_name = f"PG {ldev.parity_group_id}"

            reasons = []
            if ldev.is_command_device:
                reasons.append("Command device")
            if ldev.status != LdevStatus.NML:
                reasons.append(f"Status is {ldev.status.value}")
            if host_paths > 0:
                reasons.append(f"Mapped to host ({host_paths} LU path(s))")
            pair_ref = UvmEngine._ldev_in_copy_pair(state, ldev.ldev_id)
            if pair_ref:
                reasons.append(f"In use by {pair_ref}")
            active = UvmEngine._active_migration_for_ldev(state, ldev.ldev_id)
            if active:
                reasons.append(f"Active migration ({active.task_id})")
            prior = UvmEngine._is_ldev_migration_destination_used(state, ldev.ldev_id)
            if prior:
                reasons.append(f"Already populated by {prior.task_id}")

            destinations.append({
                "ldev_id": ldev.ldev_id,
                "ldev_hex": f"{(ldev.ldev_id >> 8) & 0xFF:02X}:{ldev.ldev_id & 0xFF:02X}",
                "ldev_name": ldev.name,
                "capacity_bytes": ldev.size_bytes,
                "pool_id": ldev.pool_id,
                "pool_name": pool_name,
                "parity_group_id": ldev.parity_group_id,
                "status": ldev.status.value,
                "host_lu_path_count": host_paths,
                "eligible": len(reasons) == 0,
                "ineligible_reason": "; ".join(reasons) if reasons else None,
            })

        migrations = [
            t.to_dict() for t in sorted(
                state.uvm.migrations.values(),
                key=lambda x: (x.start_time, x.task_id),
                reverse=True,
            )
        ]

        return {
            "source_volumes": sources,
            "destination_volumes": destinations,
            "migrations": migrations,
            "summary": {
                "eligible_sources": sum(1 for s in sources if s["eligible"]),
                "total_sources": len(sources),
                "eligible_destinations": sum(1 for d in destinations if d["eligible"]),
                "total_destinations": len(destinations),
                "active_count": sum(1 for m in migrations if m["status"] in ("Pending", "In Progress")),
                "completed_count": sum(1 for m in migrations if m["status"] == "Completed"),
                "failed_count": sum(1 for m in migrations if m["status"] == "Failed"),
            },
            "simulation_notice": (
                "SIMULATED VOLUME MIGRATION: Block copying from external storage volumes to internal VSP volumes "
                "is modeled in simulator state only. No physical SAN data transfer occurs. "
                "Destination internal volumes remain unmapped throughout migration."
            ),
        }

    @staticmethod
    def start_volume_migration(
        state: CanonicalStateTree,
        source_ldev_id: int,
        dest_ldev_id: int,
        sim_time: float = 0.0,
    ) -> VolumeMigrationTask:
        """Creates and starts a simulated external-to-internal volume migration task."""
        info = UvmEngine.validate_volume_migration(state, source_ldev_id, dest_ldev_id)
        src_ldev: LogicalDevice = info["source_ldev"]
        mv: MappedExternalVolume = info["source_mapping"]
        dest_ldev: LogicalDevice = info["dest_ldev"]

        task_id = f"MIG-{len(state.uvm.migrations) + 1:04d}"
        task = VolumeMigrationTask(
            task_id=task_id,
            source_ldev_id=src_ldev.ldev_id,
            source_mapping_id=mv.mapping_id,
            source_ext_vol_id=mv.ext_vol_id,
            source_external_system_id=mv.external_system_id,
            source_external_system_name=info["source_system_name"],
            dest_ldev_id=dest_ldev.ldev_id,
            dest_pool_id=dest_ldev.pool_id,
            dest_pool_name=info["dest_pool_name"],
            dest_parity_group_id=dest_ldev.parity_group_id,
            capacity_bytes=src_ldev.size_bytes,
            status=VolumeMigrationStatus.IN_PROGRESS,
            progress_pct=50,
            start_time=sim_time,
            completion_time=None,
            result_summary=(
                f"Migrating simulated data from external LDEV {src_ldev.ldev_hex} ({mv.external_system_id}) "
                f"to unmapped internal LDEV {dest_ldev.ldev_hex}. Destination remains unmapped during migration."
            ),
        )
        state.uvm.migrations[task_id] = task
        return task

    @staticmethod
    def complete_volume_migration(
        state: CanonicalStateTree,
        task_id: str,
        sim_time: float = 0.0,
    ) -> VolumeMigrationTask:
        """Finalizes an in-progress volume migration after re-validating consistency.

        If preconditions are violated at completion time (e.g. source external storage disconnected
        or destination volume was mapped), transitions the task to Failed cleanly without corrupting state.
        """
        task = state.uvm.migrations.get(task_id)
        if not task:
            raise ResourceNotFoundError("Volume Migration Task", task_id)
        if task.status not in (VolumeMigrationStatus.PENDING, VolumeMigrationStatus.IN_PROGRESS):
            raise PreconditionError(f"Migration task '{task_id}' is already '{task.status.value}' and cannot be completed.")

        # Re-validate source & destination integrity at commit time
        err_msg: Optional[str] = None
        src_ldev = state.storage.ldevs.get(task.source_ldev_id)
        dest_ldev = state.storage.ldevs.get(task.dest_ldev_id)
        mv = state.uvm.mapped_volumes.get(task.source_mapping_id)

        if not src_ldev or not mv:
            err_msg = f"Source external volume LDEV 0x{task.source_ldev_id:04X} or mapping '{task.source_mapping_id}' no longer exists."
        elif not dest_ldev:
            err_msg = f"Destination internal volume LDEV 0x{task.dest_ldev_id:04X} no longer exists."
        else:
            access_err = UvmEngine._source_external_accessibility_error(state, mv)
            if access_err:
                err_msg = access_err
            elif UvmEngine._ldev_has_lu_paths(state, task.dest_ldev_id):
                err_msg = f"Destination volume LDEV 0x{task.dest_ldev_id:04X} was mapped to a host during migration."

        if err_msg:
            task.status = VolumeMigrationStatus.FAILED
            task.completion_time = sim_time
            task.error_message = err_msg
            task.result_summary = f"Migration failed during final verification: {err_msg}"
            return task

        assert src_ldev is not None and dest_ldev is not None and mv is not None
        # Commit simulated migration state: record provenance on internal destination volume
        if dest_ldev.name.startswith("LDEV_") or not dest_ldev.name:
            dest_ldev.name = f"MIG_{src_ldev.name}"[:32]
        # Ensure pool utilization reflects used bytes if DP-VOL
        if dest_ldev.pool_id is not None and dest_ldev.pool_id in state.storage.pools:
            pool = state.storage.pools[dest_ldev.pool_id]
            pool.used_capacity_bytes = max(pool.used_capacity_bytes, sum(
                state.storage.ldevs[lid].size_bytes
                for lid in pool.bound_ldev_ids
                if lid in state.storage.ldevs
            ))
            pool.used_capacity_bytes = min(pool.total_capacity_bytes, pool.used_capacity_bytes)

        task.status = VolumeMigrationStatus.COMPLETED
        task.progress_pct = 100
        task.completion_time = sim_time
        task.error_message = None
        task.result_summary = (
            f"Completed simulated migration from external LDEV {src_ldev.ldev_hex} ({mv.ext_vol_id} / "
            f"{task.source_external_system_name}) to internal LDEV {dest_ldev.ldev_hex} ({task.dest_pool_name}). "
            f"Destination remains unmapped and ready for host path assignment."
        )
        return task

    @staticmethod
    def fail_volume_migration(
        state: CanonicalStateTree,
        task_id: str,
        reason: str = "Migration aborted by operator.",
        sim_time: float = 0.0,
    ) -> VolumeMigrationTask:
        """Marks an active volume migration as Failed without modifying source/destination volumes."""
        task = state.uvm.migrations.get(task_id)
        if not task:
            raise ResourceNotFoundError("Volume Migration Task", task_id)
        if task.status not in (VolumeMigrationStatus.PENDING, VolumeMigrationStatus.IN_PROGRESS):
            raise PreconditionError(f"Migration task '{task_id}' is already '{task.status.value}'.")
        task.status = VolumeMigrationStatus.FAILED
        task.completion_time = sim_time
        task.error_message = reason
        task.result_summary = f"Migration failed: {reason} Destination volume remains unmapped and source volume is unchanged."
        return task
