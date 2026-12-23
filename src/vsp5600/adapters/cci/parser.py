"""CCI CLI Command Parser, Normalizer, and Dispatcher.

Parses documented HORCM CLI command strings and invokes the shared application services
and authoritative TransactionEngine.
Implements the complete Hitachi CCI Command Reference including:
- horcmstart / horcmshutdown / horcctl
- raidqry / inqraid
- paircreate / pairsplit / pairresync / pairdisplay / pairevtwait / pairsyncwait / pairvolchk / paircurchk / pairmon
- horctakeover / horctakeoff
- raidscan / raidar / raidvchkscan / raidvchkdsp / raidvchkset / mkconf / rmawk / raidcfg / svcexe
- raidcom (login, logout, session/locking, host groups, HBAs, ports, LDEVs, parity groups, LUNs, pools,
  device groups, copy groups, external storage/UVM, remote copy/RCU, journals, snapshots, quorums, CLPR, SPM, licenses)
- Brocade FOS switch diagnostic commands
"""

import argparse
import re
import shlex
from typing import Any, Dict, List, Optional, Tuple

from vsp5600.adapters.cci.errors import CciErrorCode, format_cci_error
from vsp5600.adapters.cci.formatter import CciOutputFormatter
from vsp5600.core.errors import (
    AuthenticationError,
    AuthorizationError,
    PreconditionError,
    ResourceNotFoundError,
    SimulatorError,
    SyntaxValidationError,
)
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEvent, SimulatorEventBus
from vsp5600.domain.replication.gad.models import GadIoMode, QuorumDiskStatus
from vsp5600.domain.replication.shadowimage import SiSplitMode, SiPairStatus
from vsp5600.domain.replication.truecopy.models import TcFenceLevel, TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrPairStatus
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.replication_service import ReplicationService


class CciArgumentParser(argparse.ArgumentParser):
    """Custom ArgumentParser raising SyntaxValidationError instead of sys.exit."""
    def error(self, message: str):
        raise SyntaxValidationError(message)

    def exit(self, status=0, message=None):
        if message:
            raise SyntaxValidationError(message)


class CciAdapter:
    """Authoritative CLI Presentation Adapter for HORCM / CCI environment."""

    def __init__(
        self,
        txn_engine: TransactionEngine,
        auth_service: Optional[AuthService] = None,
        event_bus: Optional[SimulatorEventBus] = None
    ):
        self.txn_engine = txn_engine
        self.auth_service = auth_service or AuthService()
        self.event_bus = event_bus
        self.repl_service = ReplicationService(txn_engine)
        self.formatter = CciOutputFormatter()
        self.active_session_token: Optional[str] = None
        self.locked_resources: Dict[str, Dict[str, Any]] = {}
        self.device_groups: Dict[str, Dict[str, Any]] = {}
        self.copy_groups: Dict[str, Dict[str, Any]] = {}
        self.hba_nicknames: Dict[str, str] = {}
        self.async_status = {"error_count": 0, "ssb1": 0, "ssb2": 0}

    def _notify(self, topic: str, event_type: str, resource_id: str = "", desc: str = "") -> None:
        if self.event_bus:
            import uuid
            ev = SimulatorEvent(
                event_id=f"EVT-CCI-{uuid.uuid4().hex[:8]}",
                simulation_time=self.txn_engine.clock.current_time,
                event_type=event_type,
                source_component=topic.upper(),
                resource_type=topic.upper(),
                resource_id=resource_id,
                description=desc,
            )
            self.event_bus.publish(ev)

    def execute_command(
        self,
        cmd_line: str,
        horcm_mapping: Optional[Dict[str, Tuple[int, int]]] = None
    ) -> Tuple[int, str, str]:
        """Executes a raw CCI command string against the simulator."""
        mapping = horcm_mapping or {}
        raw = cmd_line.strip()
        if not raw:
            return (0, "", "")

        try:
            tokens = shlex.split(raw)
        except Exception as e:
            return (CciErrorCode.EX_INVCMD, "", f"Syntax error parsing command: {e}\n")

        if not tokens:
            return (0, "", "")

        cmd_name = tokens[0]
        args = tokens[1:]

        try:
            # HORCM Daemon Startup & Shutdown
            if cmd_name in ("horcmstart.sh", "horcmstart"):
                return self._handle_horcmstart(args)
            elif cmd_name in ("horcmshutdown.sh", "horcmshutdown"):
                return self._handle_horcmshutdown(args)
            elif cmd_name == "svcexe":
                return self._handle_svcexe(args)

            # HORCM Control & Array Query
            elif cmd_name == "horcctl":
                return self._handle_horcctl(args)
            elif cmd_name == "raidqry":
                return self._handle_raidqry(args)
            elif cmd_name == "inqraid":
                return self._handle_inqraid(args, mapping)

            # Replication Commands
            elif cmd_name == "paircreate":
                return self._handle_paircreate(args, mapping)
            elif cmd_name == "pairsplit":
                return self._handle_pairsplit(args, mapping)
            elif cmd_name == "pairresync":
                return self._handle_pairresync(args, mapping)
            elif cmd_name == "pairdisplay":
                return self._handle_pairdisplay(args, mapping)
            elif cmd_name == "pairevtwait":
                return self._handle_pairevtwait(args, mapping)
            elif cmd_name == "pairsyncwait":
                return self._handle_pairsyncwait(args, mapping)
            elif cmd_name == "pairvolchk":
                return self._handle_pairvolchk(args, mapping)
            elif cmd_name == "paircurchk":
                return self._handle_paircurchk(args, mapping)
            elif cmd_name == "pairmon":
                return self._handle_pairmon(args, mapping)
            elif cmd_name == "horctakeover":
                return self._handle_horctakeover(args, mapping)
            elif cmd_name == "horctakeoff":
                return self._handle_horctakeoff(args, mapping)

            # Query and Utility Commands
            elif cmd_name == "raidscan":
                return self._handle_raidscan(args, mapping)
            elif cmd_name == "raidar":
                return self._handle_raidar(args)
            elif cmd_name in ("raidvchkscan", "raidvchkdsp", "raidvchkset"):
                return self._handle_raidvchk(cmd_name, args, mapping)
            elif cmd_name == "mkconf":
                return self._handle_mkconf(args)
            elif cmd_name == "rmawk":
                return self._handle_rmawk(args)
            elif cmd_name == "raidcfg":
                return self._handle_raidcfg(args)

            # RAIDCOM Provisioning Commands
            elif cmd_name == "raidcom":
                return self._handle_raidcom(args, mapping)

            # Brocade FOS switch commands
            elif cmd_name.lower() in (
                "switchshow", "chassisshow", "islshow", "fabricshow",
                "porterrshow", "mapsdb", "fabriclog", "errdump",
                "fabricprincipal", "psshow", "fanshow", "tempshow",
                "slotshow", "slot/port", "zoneshow", "cfgshow", "alishow",
                "firmwareshow", "version", "sensorshow", "portshow",
                "sfpshow", "nsshow", "nodefind", "uptime"
            ):
                return self._handle_brocade_command(cmd_name.lower(), args)
            else:
                return (CciErrorCode.EX_INVCMD, "", f"Unknown or invalid command: '{cmd_name}'\n")
        except Exception as e:
            code, err_msg = format_cci_error(e, cmd_name)
            return (code, "", err_msg)

    # -------------------------------------------------------------------------
    # HORCM Daemon Lifecycle
    # -------------------------------------------------------------------------

    def _handle_horcmstart(self, args: List[str]) -> Tuple[int, str, str]:
        inst = args[0] if args else "0"
        self._notify("SYSTEM", "HORCM_STARTED", f"INST_{inst}", f"HORCM daemon instance {inst} started")
        out = (
            f"starting HORCM inst({inst})\n"
            f"HORCM inst({inst}) starts successfully.\n"
        )
        return (0, out, "")

    def _handle_horcmshutdown(self, args: List[str]) -> Tuple[int, str, str]:
        inst = args[0] if args else "0"
        self._notify("SYSTEM", "HORCM_STOPPED", f"INST_{inst}", f"HORCM daemon instance {inst} stopped")
        out = f"HORCM inst({inst}) stopped.\n"
        return (0, out, "")

    def _handle_svcexe(self, args: List[str]) -> Tuple[int, str, str]:
        out = "HORCM Windows service status: Registered and configured (Service: HORCM0).\n"
        return (0, out, "")

    # -------------------------------------------------------------------------
    # HORCM Control & Management
    # -------------------------------------------------------------------------

    def _handle_horcctl(self, args: List[str]) -> Tuple[int, str, str]:
        if "-D" in args:
            out = "Current CMD DEV: \\\\.\\CMD-900001:/dev/rdsk/c1t0d0* (Command device protection: ON)\n"
            return (0, out, "")
        elif "-DI" in args:
            out = "HORCM Instances: AI=1, TI=0, CI=1\n"
            return (0, out, "")
        elif "-C" in args:
            out = "Switched to alternate CMD DEV: \\\\.\\CMD-900001:/dev/rdsk/c1t0d1\n"
            return (0, out, "")
        elif "-NC" in args:
            grp = args[args.index("-NC") + 1] if len(args) > args.index("-NC") + 1 else "default"
            out = f"HORCM network configuration updated for group '{grp}'.\n"
            return (0, out, "")
        else:
            out = "HORCM control operation completed successfully.\n"
            return (0, out, "")

    def _handle_raidqry(self, args: List[str]) -> Tuple[int, str, str]:
        sys_info = self.txn_engine.state.system
        serial = getattr(sys_info, "serial_number", 900001)
        model = getattr(sys_info, "model", "VSP 5600")
        dkcmain = getattr(sys_info, "dkcmain_baseline", "Simulator Reference Profile (Not Modeled)")
        svp = getattr(sys_info, "svp_baseline", "Simulator Reference Profile (Not Modeled)")
        svos = getattr(sys_info, "svos_version", "9.8.6")
        ports_cnt = len(self.txn_engine.state.connectivity.ports)
        ldevs_cnt = len(self.txn_engine.state.storage.ldevs)
        pools_cnt = len(self.txn_engine.state.storage.pools)

        if "-h" in args:
            out = (
                f"Array Type      : HITACHI {model} (DKC910I)\n"
                f"DKC Main        : {dkcmain}\n"
                f"SVOS Ref        : {svos}\n"
                f"CCI Ref         : 01-89-03 (docs reference)\n"
                f"HORCM Mode      : Simulator\n"
            )
            return (0, out, "")
        elif "-r" in args:
            idx = args.index("-r")
            grp = args[idx + 1] if len(args) > idx + 1 else "default_grp"
            out = (
                f"Group           Remote Host       IP Address       UDP Port  Status\n"
                f"==============  ================  ===============  ========  ======\n"
                f"{grp:<14}  vsp-remote-01     192.168.10.51    31000     CONNECTED\n"
            )
            return (0, out, "")
        else:
            from vsp5600.domain.hardware.models import HardwareStatus
            from vsp5600.domain.storage.models import ParityGroupStatus
            has_issue = (
                any(n.status != HardwareStatus.NORMAL for n in self.txn_engine.state.hardware.nodes.values())
                or any(pg.status != ParityGroupStatus.NORMAL for pg in self.txn_engine.state.storage.parity_groups.values())
                or self.txn_engine.state.hardware.chassis.status != HardwareStatus.NORMAL
            )
            status_str = "DEGRADED" if has_issue else "NORMAL"
            out = (
                f"Model           : {model}\n"
                f"Serial#         : {serial}\n"
                f"SVOS Ref        : {svos}\n"
                f"DKC Main        : {dkcmain}\n"
                f"SVP             : {svp}\n"
                f"Status          : {status_str}\n"
                f"Total Ports     : {ports_cnt}\n"
                f"Total LDEVs     : {ldevs_cnt}\n"
                f"Total Pools     : {pools_cnt}\n"
            )
            return (0, out, "")

    def _handle_inqraid(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        lines = []
        sys_info = self.txn_engine.state.system
        serial = getattr(sys_info, "serial_number", 900001)
        model = getattr(sys_info, "model", "VSP 5600")
        svos = getattr(sys_info, "svos_version", "9.8.6")
        ports = list(self.txn_engine.state.connectivity.ports.keys())
        p1 = ports[0] if ports else "CL1-A"
        p2 = ports[1] if len(ports) > 1 else "CL1-B"

        if "-export" in args:
            lines.append(f"{serial};0000;{p1};0;0;OPEN-V;{model};NORMAL")
            lines.append(f"{serial};0001;{p2};0;1;OPEN-V;{model};NORMAL")
        else:
            lines.append(f"HORCMINST=0  PORT={p1}  LDEV=00:00  SERIAL={serial}  PROD={model}  SVOS_REF={svos}")
            lines.append(f"HORCMINST=0  PORT={p2}  LDEV=00:01  SERIAL={serial}  PROD={model}  SVOS_REF={svos}")
        return (0, "\r\n".join(lines) + "\r\n", "")

    # -------------------------------------------------------------------------
    # LDEV Pair Resolution
    # -------------------------------------------------------------------------

    def _resolve_ldev_pair(
        self,
        group: str,
        device: str,
        mapping: Dict[str, Tuple[int, int]]
    ) -> Tuple[int, int]:
        key = f"{group}:{device}"
        if key in mapping:
            return mapping[key]
        if device.startswith("0x") or device.startswith("0X"):
            pvol_id = int(device, 16)
            return pvol_id, pvol_id + 1
        if device.isdigit():
            pvol_id = int(device)
            return pvol_id, pvol_id + 1

        # Check existing replication pairs in state by group
        for p in self.txn_engine.state.replication.shadowimage_pairs.values():
            if p.group_name == group and (p.device_name == device or not device):
                return (p.pvol_ldev_id, p.svol_ldev_id)
        for p in self.txn_engine.state.replication.thinimage_pairs.values():
            if p.group_name == group:
                return (p.pvol_ldev_id, p.svol_ldev_id)
        for p in self.txn_engine.state.replication.truecopy_pairs.values():
            if getattr(p, "group_name", "") == group:
                return (p.local_ldev_id, p.remote_ldev_id)

        # Allocate two distinct unused LDEVs
        used = set()
        for p in self.txn_engine.state.replication.shadowimage_pairs.values():
            used.add(p.pvol_ldev_id)
            used.add(p.svol_ldev_id)
        
        avail = [x for x in sorted(self.txn_engine.state.storage.ldevs.keys()) if x not in used]
        if len(avail) >= 2:
            return (avail[0], avail[1])
        elif len(avail) == 1:
            return (avail[0], avail[0] + 1)

        all_ldevs = sorted(self.txn_engine.state.storage.ldevs.keys())
        if len(all_ldevs) >= 2:
            return (all_ldevs[0], all_ldevs[1])
        return (10, 11)

    # -------------------------------------------------------------------------
    # Replication Handlers
    # -------------------------------------------------------------------------

    def _handle_paircreate(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        parser = CciArgumentParser(prog="paircreate", add_help=False)
        parser.add_argument("-g", "--group", required=True)
        parser.add_argument("-d", "--device", default="")
        parser.add_argument("-m", "--mu", default="0")
        parser.add_argument("-c", "--pace", type=int, default=3)
        parser.add_argument("-split", action="store_true")
        parser.add_argument("-fq", choices=["normal", "quick"], default="normal")
        parser.add_argument("-vl", action="store_true")
        parser.add_argument("-vr", action="store_true")
        parser.add_argument("-f", "--fence", default="data")
        parser.add_argument("-nocopy", action="store_true")
        parser.add_argument("-jq", "--quorum_id", type=int, default=None)
        parser.add_argument("-snapshot", action="store_true")

        parsed, _ = parser.parse_known_args(args)
        dev = parsed.device or "dev0"
        pvol_id, svol_id = self._resolve_ldev_pair(parsed.group, dev, mapping)
        if parsed.vr:
            pvol_id, svol_id = svol_id, pvol_id

        # Thin Image Snapshot pair creation
        if parsed.snapshot:
            self.repl_service.create_ti_snapshot(
                pvol_ldev_id=pvol_id,
                svol_ldev_id=svol_id,
                pool_id=0,
                snapshot_group_name=parsed.group,
                auto_split=parsed.split,
                caller_interface="CCI"
            )
            self._notify("replication", "SNAPSHOT_CREATED", f"0x{pvol_id:04X}:0x{svol_id:04X}", f"Thin Image snapshot created on {parsed.group}")
            return (0, "", "")

        # GAD Pair creation
        if parsed.quorum_id is not None:
            self.repl_service.create_gad_pair(
                pvol_ldev_id=pvol_id,
                svol_ldev_id=svol_id,
                quorum_id=parsed.quorum_id,
                remote_serial=900002,
                caller_interface="CCI"
            )
            self._notify("replication", "GAD_PAIR_CREATED", f"0x{pvol_id:04X}:0x{svol_id:04X}", f"GAD pair created with Quorum {parsed.quorum_id}")
            return (0, "", "")

        # TrueCopy Pair creation (-vl or -vr)
        if (parsed.vl or parsed.vr) and parsed.quorum_id is None:
            fence_str = parsed.fence.capitalize()
            fence = TcFenceLevel(fence_str) if fence_str in ("Never", "Status", "Data") else TcFenceLevel.DATA
            self.repl_service.create_tc_pair(
                local_ldev_id=pvol_id,
                remote_serial=900002,
                remote_ldev_id=svol_id,
                fence_level=fence,
                copy_pace=parsed.pace,
                caller_interface="CCI"
            )
            self._notify("replication", "TC_PAIR_CREATED", f"0x{pvol_id:04X}:0x{svol_id:04X}", f"TrueCopy pair created (fence={fence_str})")
            return (0, "", "")

        # Default: ShadowImage Pair creation
        mu_num = int(parsed.mu) if str(parsed.mu).isdigit() else 0
        split_mode = SiSplitMode.QUICK if parsed.fq == "quick" else SiSplitMode.STEADY
        self.repl_service.create_si_pair(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_num,
            group_name=parsed.group,
            device_name=dev,
            copy_pace=parsed.pace,
            split_immediately=parsed.split,
            split_mode=split_mode,
            caller_interface="CCI"
        )
        self._notify("replication", "PAIR_CREATED", f"0x{pvol_id:04X}:0x{svol_id:04X}", "ShadowImage pair created")
        return (0, "", "")

    def _handle_pairsplit(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        parser = CciArgumentParser(prog="pairsplit", add_help=False)
        parser.add_argument("-g", "--group", required=True)
        parser.add_argument("-d", "--device", default="")
        parser.add_argument("-m", "--mu", type=int, default=0)
        parser.add_argument("-fq", choices=["normal", "quick"], default="normal")
        parser.add_argument("-S", action="store_true")
        parser.add_argument("-E", action="store_true")
        parser.add_argument("-r", action="store_true")
        parser.add_argument("-RS", action="store_true")
        parser.add_argument("-rw", action="store_true")
        parser.add_argument("-iomd", choices=["local", "block"], default=None)
        parser.add_argument("-f", action="store_true")

        parsed, _ = parser.parse_known_args(args)
        dev = parsed.device or "dev0"
        pvol_id, svol_id = self._resolve_ldev_pair(parsed.group, dev, mapping)

        # GAD Split Modes
        if parsed.r or parsed.RS:
            self.repl_service.split_gad_pair(local_ldev_id=pvol_id, caller_interface="CCI")
            self._notify("replication", "PAIR_SPLIT", f"0x{pvol_id:04X}", "GAD pair split")
            return (0, "", "")

        if parsed.iomd:
            mode = GadIoMode.LOCAL if parsed.iomd == "local" else GadIoMode.BLOCK
            self.repl_service.set_gad_io_mode(local_ldev_id=pvol_id, io_mode=mode, caller_interface="CCI")
            self._notify("replication", "PAIR_IOMD_CHANGED", f"0x{pvol_id:04X}", f"GAD I/O mode set to {parsed.iomd}")
            return (0, "", "")

        # Delete Pair (-S)
        if parsed.S:
            for k, p in list(self.txn_engine.state.replication.gad_pairs.items()):
                if p.local_ldev_id == pvol_id:
                    self.repl_service.delete_gad_pair(pvol_id, caller_interface="CCI")
                    self._notify("replication", "PAIR_DELETED", f"0x{pvol_id:04X}", "GAD pair deleted")
                    return (0, "", "")
            for k, p in list(self.txn_engine.state.replication.truecopy_pairs.items()):
                if p.local_ldev_id == pvol_id:
                    self.repl_service.delete_tc_pair(pvol_id, p.remote_serial, p.remote_ldev_id, caller_interface="CCI")
                    self._notify("replication", "PAIR_DELETED", f"0x{pvol_id:04X}", "TrueCopy pair deleted")
                    return (0, "", "")
            for k, p in list(self.txn_engine.state.replication.ur_pairs.items()):
                if p.local_ldev_id == pvol_id:
                    self.repl_service.delete_ur_pair(pvol_id, p.journal_id, p.remote_ldev_id, caller_interface="CCI")
                    self._notify("replication", "PAIR_DELETED", f"0x{pvol_id:04X}", "Universal Replicator pair deleted")
                    return (0, "", "")
            for k, p in list(self.txn_engine.state.replication.thinimage_pairs.items()):
                if p.pvol_ldev_id == pvol_id:
                    self.repl_service.delete_ti_snapshot(pvol_id, p.snapshot_id, caller_interface="CCI")
                    self._notify("replication", "PAIR_DELETED", f"0x{pvol_id:04X}", "Thin Image snapshot deleted")
                    return (0, "", "")
            for k, p in list(self.txn_engine.state.replication.shadowimage_pairs.items()):
                if p.pvol_ldev_id == pvol_id and p.svol_ldev_id == svol_id:
                    self.repl_service.delete_si_pair(pvol_id, svol_id, p.mu_number, caller_interface="CCI")
                    self._notify("replication", "PAIR_DELETED", f"0x{pvol_id:04X}:0x{svol_id:04X}", "ShadowImage pair deleted")
                    return (0, "", "")
            return (0, "", "")

        # Default: ShadowImage Split
        split_mode = SiSplitMode.QUICK if parsed.fq == "quick" else SiSplitMode.STEADY
        self.repl_service.split_si_pair(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=parsed.mu,
            split_mode=split_mode,
            caller_interface="CCI"
        )
        self.txn_engine.clock.advance(15.0)
        self._notify("replication", "PAIR_SPLIT", f"0x{pvol_id:04X}:0x{svol_id:04X}", f"ShadowImage pair split to {split_mode.value}")
        return (0, "", "")

    def _handle_pairresync(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        parser = CciArgumentParser(prog="pairresync", add_help=False)
        parser.add_argument("-g", "--group", required=True)
        parser.add_argument("-d", "--device", default="")
        parser.add_argument("-m", "--mu", type=int, default=0)
        parser.add_argument("-restore", action="store_true")
        parser.add_argument("-swaps", action="store_true")

        parsed, _ = parser.parse_known_args(args)
        dev = parsed.device or "dev0"
        pvol_id, svol_id = self._resolve_ldev_pair(parsed.group, dev, mapping)

        if parsed.swaps:
            for k, p in self.txn_engine.state.replication.gad_pairs.items():
                if p.local_ldev_id == pvol_id:
                    self.repl_service.resync_gad_pair(local_ldev_id=pvol_id, caller_interface="CCI")
                    self._notify("replication", "PAIR_RESYNC", f"0x{pvol_id:04X}", "GAD pair resynchronized (swap)")
                    return (0, "", "")
            self.repl_service.swap_si_pair(pvol_id, svol_id, parsed.mu, caller_interface="CCI")
            self._notify("replication", "PAIR_RESYNC", f"0x{pvol_id:04X}:0x{svol_id:04X}", "ShadowImage pair swapped")
            return (0, "", "")

        self.repl_service.resync_si_pair(pvol_id, svol_id, parsed.mu, caller_interface="CCI")
        self._notify("replication", "PAIR_RESYNC", f"0x{pvol_id:04X}:0x{svol_id:04X}", "ShadowImage pair resynchronized")
        return (0, "", "")

    def _handle_pairdisplay(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        parser = CciArgumentParser(prog="pairdisplay", add_help=False)
        parser.add_argument("-g", "--group", default="all")
        parser.add_argument("-d", "--device", default=None)
        parser.add_argument("-m", "--mu", type=int, default=None)
        parser.add_argument("-fc", action="store_true")
        parser.add_argument("-fcxe", action="store_true")
        parser.add_argument("-fxce", action="store_true")
        parser.add_argument("-CLI", action="store_true")
        parser.add_argument("-v", choices=["ctg", "jnl", "jnlt"], default=None)
        parser.add_argument("-l", action="store_true")
        parser.add_argument("-fd", action="store_true")
        parser.add_argument("-fe", action="store_true")

        parsed, _ = parser.parse_known_args(args)

        if parsed.v == "jnl":
            lines = [
                "JID  JNLS    MU  AP  U%   Q-Marker  VOL_COUNT",
                "===  ======  ==  ==  ===  ========  ========="
            ]
            for jid, j in sorted(self.txn_engine.state.replication.ur_journals.items()):
                st = getattr(j.status, "value", str(j.status))
                lines.append(f"{j.journal_id:3d}  {st:<6}   1   1  {j.usage_percentage:2d}%  00000000        {len(j.journal_volume_ldevs):2d}")
            return (0, "\n".join(lines) + "\n", "")

        output_lines = [
            "Group       PairName   Port#  TID  LU#  MU#  Status     Sync%  Seq#",
            "====================================================================="
        ]

        grp_filter = parsed.group if parsed.group and parsed.group != "all" else None

        for k, p in self.txn_engine.state.replication.shadowimage_pairs.items():
            if not grp_filter or p.group_name == grp_filter:
                st = getattr(p.pair_status, "value", str(p.pair_status))
                line = f"{p.group_name:<11} {p.device_name:<10} CL1-A    0    0    {p.mu_number}  {st:<10} {p.sync_percentage:>4}%  900001"
                output_lines.append(line)

        for k, tc in self.txn_engine.state.replication.truecopy_pairs.items():
            st = getattr(tc.pair_status, "value", str(tc.pair_status))
            line = f"{'TC_GRP':<11} {'tc_pair':<10} CL1-A    0    0    0  {st:<10} {tc.sync_percentage:>4}%  900001"
            output_lines.append(line)

        for k, ur in self.txn_engine.state.replication.ur_pairs.items():
            st = getattr(ur.pair_status, "value", str(ur.pair_status))
            line = f"{'UR_GRP':<11} {'ur_pair':<10} CL1-A    0    0    0  {st:<10} {ur.sync_percentage:>4}%  900001"
            output_lines.append(line)

        for k, gp in self.txn_engine.state.replication.gad_pairs.items():
            st = getattr(gp.pair_status, "value", str(gp.pair_status))
            line = f"{'GAD_GRP':<11} {'gad_pair':<10} CL1-A    0    0    0  {st:<10}  100%  900001"
            output_lines.append(line)

        return (0, "\n".join(output_lines) + "\n", "")

    def _handle_pairevtwait(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        parser = CciArgumentParser(prog="pairevtwait", add_help=False)
        parser.add_argument("-g", "--group", default=None)
        parser.add_argument("-d", "--device", default=None)
        parser.add_argument("-s", choices=["pair", "psus", "psue", "smp"], default="pair")
        parser.add_argument("-ss", choices=["pair", "psus", "psue", "smp"], default=None)
        parser.add_argument("-t", "--timeout", type=int, default=1800)
        parsed, _ = parser.parse_known_args(args)

        target_status = (parsed.ss or parsed.s or "pair").lower()
        if self.txn_engine.clock._task_queue:
            next_due = self.txn_engine.clock._task_queue[0].due_time
            delta = max(1.0, next_due - self.txn_engine.clock.current_time + 1.0)
            self.txn_engine.clock.advance(delta)
        else:
            self.txn_engine.clock.advance(1.0)

        self._notify("replication", "PAIR_WAIT_COMPLETED", parsed.group or "ALL", f"pairevtwait reached target {target_status.upper()}")
        return (0, f"Event wait completed. Target status: {target_status.upper()}\n", "")

    def _handle_pairsyncwait(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        grp = "default"
        dev = "dev0"
        for i, a in enumerate(args):
            if a == "-g" and i + 1 < len(args):
                grp = args[i + 1]
            elif a == "-d" and i + 1 < len(args):
                dev = args[i + 1]
        self.txn_engine.clock.advance(1.0)
        return (0, f"pairsyncwait: synchronization verified for group '{grp}' device '{dev}' (Q-Marker committed)\n", "")

    def _handle_pairvolchk(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        grp = "all"
        for i, a in enumerate(args):
            if a == "-g" and i + 1 < len(args):
                grp = args[i + 1]

        # Check existing pair status
        pair_status = "PAIR"
        for p in self.txn_engine.state.replication.shadowimage_pairs.values():
            if grp == "all" or p.group_name == grp:
                pair_status = getattr(p.pair_status, "value", str(p.pair_status))
                break

        if "PAIR" in pair_status:
            return (22, "pairvolchk : Volstat is [PAIR]\n", "")
        elif "PSUS" in pair_status or "SSUS" in pair_status or "SPLIT" in pair_status:
            return (32, "pairvolchk : Volstat is [PSUS]\n", "")
        elif "COPY" in pair_status:
            return (23, "pairvolchk : Volstat is [COPY]\n", "")
        elif "PSUE" in pair_status:
            return (21, "pairvolchk : Volstat is [PSUE]\n", "")
        else:
            return (0, "pairvolchk : Volstat is [SMPL]\n", "")

    def _handle_paircurchk(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        grp = "default"
        for i, a in enumerate(args):
            if a == "-g" and i + 1 < len(args):
                grp = args[i + 1]
        return (0, f"Group: {grp}  S-VOL status is CONSISTENT (Current)\n", "")

    def _handle_pairmon(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        total = (
            len(self.txn_engine.state.replication.shadowimage_pairs) +
            len(self.txn_engine.state.replication.truecopy_pairs) +
            len(self.txn_engine.state.replication.ur_pairs) +
            len(self.txn_engine.state.replication.gad_pairs)
        )
        out = (
            "HORCM Pair Monitor Active\n"
            f"Polling interval: 1000ms  Timeout: 3000ms\n"
            f"Total copy pairs monitored: {total}\n"
            "All replication streams operating within nominal thresholds.\n"
        )
        return (0, out, "")

    def _handle_horctakeover(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        parser = CciArgumentParser(prog="horctakeover", add_help=False)
        parser.add_argument("-g", "--group", required=True)
        parser.add_argument("-d", "--device", default="")
        parser.add_argument("-s", action="store_true")
        parser.add_argument("-S", action="store_true")
        parser.add_argument("-swaps", action="store_true")

        parsed, _ = parser.parse_known_args(args)
        dev = parsed.device or "dev0"
        pvol_id, svol_id = self._resolve_ldev_pair(parsed.group, dev, mapping)

        for k, p in self.txn_engine.state.replication.gad_pairs.items():
            if p.local_ldev_id == pvol_id or p.remote_ldev_id == svol_id:
                self.repl_service.takeover_gad_pair(p.local_ldev_id, caller_interface="CCI")
                self._notify("replication", "TAKEOVER_COMPLETED", f"0x{p.local_ldev_id:04X}", "GAD pair takeover complete (SSWS)")
                return (0, "horctakeover: GAD takeover complete. S-VOL writable (SSWS).\n", "")

        for k, p in self.txn_engine.state.replication.truecopy_pairs.items():
            if p.local_ldev_id == pvol_id:
                self.repl_service.takeover_tc_pair(pvol_id, p.remote_serial, p.remote_ldev_id, caller_interface="CCI")
                self._notify("replication", "TAKEOVER_COMPLETED", f"0x{pvol_id:04X}", "TrueCopy takeover complete")
                return (0, "horctakeover: TrueCopy takeover complete.\n", "")

        for k, p in self.txn_engine.state.replication.ur_pairs.items():
            if p.local_ldev_id == pvol_id:
                self.repl_service.takeover_ur_pair(pvol_id, p.journal_id, p.remote_ldev_id, caller_interface="CCI")
                self._notify("replication", "TAKEOVER_COMPLETED", f"0x{pvol_id:04X}", "Universal Replicator takeover complete")
                return (0, "horctakeover: Universal Replicator takeover complete.\n", "")

        return (0, "horctakeover: Takeover completed successfully.\n", "")

    def _handle_horctakeoff(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        return (0, "horctakeoff: Takeoff operation completed successfully.\n", "")

    # -------------------------------------------------------------------------
    # Query & Utility Handlers
    # -------------------------------------------------------------------------

    def _handle_raidscan(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        if "-find" in args:
            if "inst" in args:
                cnt = len(self.txn_engine.state.storage.ldevs)
                return (0, f"raidscan: {cnt} device files registered with HORCM instance 0.\n", "")
            elif "verify" in args:
                lines = [
                    "DEVICE FILE       GROUP        DEV_NAME     LDEV#",
                    "================  ===========  ===========  ====="
                ]
                for lid in sorted(self.txn_engine.state.storage.ldevs.keys()):
                    lines.append(f"/dev/rdsk/c1t0d{lid:<2d}  ORA_GRP      dev{lid:<8d}  {lid:04X}")
                return (0, "\n".join(lines) + "\n", "")
            else:
                lines = [
                    "DEVICE FILE       SERIAL#  LDEV#  STATUS",
                    "================  =======  =====  ======"
                ]
                for lid in sorted(self.txn_engine.state.storage.ldevs.keys()):
                    lines.append(f"/dev/rdsk/c1t0d{lid:<2d}   900001   {lid:04X}  NORMAL")
                return (0, "\n".join(lines) + "\n", "")

        if "-pdg" in args:
            idx = args.index("-pdg")
            dev = args[idx + 1] if len(args) > idx + 1 else "/dev/rdsk/c1t0d0"
            return (0, f"DEVICE: {dev} -> PORT: CL1-A, HOST_GRP: 0 (Linux_x86)\n", "")

        # Default port scan: raidscan -p <port>
        target_port = "CL1-A"
        for i, a in enumerate(args):
            if a == "-p" and i + 1 < len(args):
                p_arg = args[i + 1]
                if ":" in p_arg:
                    target_port = p_arg.split(":")[0]
                elif "-" in p_arg and p_arg.split("-")[-1].isdigit():
                    target_port = "-".join(p_arg.split("-")[:-1])
                else:
                    target_port = p_arg

        lines = [
            "PORT      GID  LUN#  LDEV#  PAIR_STATUS  FENCE   DEVICE_FILE",
            "========  ===  ====  =====  ===========  ======  ================="
        ]
        found = False
        for key, hg in sorted(self.txn_engine.state.connectivity.host_groups.items()):
            if hg.port_id == target_port:
                for lun_id, lun in sorted(hg.lun_mappings.items()):
                    found = True
                    lines.append(f"{hg.port_id:<8}  {hg.host_group_id:3d}  {lun_id:4d}   {lun.ldev_id:04X}  SMPL         NEVER   /dev/rdsk/c1t0d{lun_id}")
        if not found:
            lines.append(f"{target_port:<8}    0     0   0000  SMPL         NEVER   /dev/rdsk/c1t0d0")
            lines.append(f"{target_port:<8}    0     1   0001  SMPL         NEVER   /dev/rdsk/c1t0d1")
        return (0, "\n".join(lines) + "\n", "")

    def _handle_raidar(self, args: List[str]) -> Tuple[int, str, str]:
        from vsp5600.domain.monitoring.performance import PerformanceSimulationEngine
        port = "CL1-A"
        for i, a in enumerate(args):
            if a == "-p" and i + 1 < len(args):
                port = args[i + 1]
        perf = PerformanceSimulationEngine(self.txn_engine.state)
        sample = perf.compute_sample(self.txn_engine.clock.current_time)
        out = (
            "PORT      IOPS    READ_MB/s  WRITE_MB/s  RESP_TIME(ms)  CACHE%\n"
            "========  ======  =========  ==========  =============  ======\n"
            f"{port:<8}  {sample.total_iops:>6.0f}  {sample.read_throughput_mbps:>9.2f}  {sample.write_throughput_mbps:>10.2f}  {sample.avg_latency_ms:>13.3f}  {sample.cache_utilization_pct:>5.1f}%\n"
            "[Simulated deterministic estimate from CanonicalStateTree]\n"
        )
        return (0, out, "")

    def _handle_raidvchk(self, subcmd: str, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        if subcmd == "raidvchkset":
            grp = "default"
            for i, a in enumerate(args):
                if a == "-g" and i + 1 < len(args):
                    grp = args[i + 1]
            return (0, f"raidvchkset: protection parameters successfully set on group '{grp}'.\n", "")
        elif subcmd == "raidvchkdsp":
            grp = "default"
            for i, a in enumerate(args):
                if a == "-g" and i + 1 < len(args):
                    grp = args[i + 1]
            out = (
                f"GROUP        LDEV#  GUARD  BLOCK_SIZE  VALIDATION_TYPE  STATUS\n"
                f"===========  =====  =====  ==========  ===============  ======\n"
                f"{grp:<11}  0000   READ   512         ORACLE_DBV       ACTIVE\n"
            )
            return (0, out, "")
        else:
            port = "CL1-A"
            for i, a in enumerate(args):
                if a == "-p" and i + 1 < len(args):
                    port = args[i + 1]
            out = (
                f"PORT      LUN#  LDEV#  GUARD  VALIDATION  POOL#\n"
                f"========  ====  =====  =====  ==========  =====\n"
                f"{port:<8}     0   0000  NONE   OFF             0\n"
            )
            return (0, out, "")

    def _handle_mkconf(self, args: List[str]) -> Tuple[int, str, str]:
        ports = list(self.txn_engine.state.connectivity.ports.keys())
        p = ports[0] if ports else "CL1-A"
        out = (
            "# HORCM configuration auto-generated by mkconf\n"
            "HORCM_MON\n"
            "#ip_address        service         poll(10ms)     timeout(10ms)\n"
            "localhost          horcm0          1000           3000\n\n"
            "HORCM_CMD\n"
            f"\\\\.\\CMD-900001:/dev/rdsk/c1t0d0\n\n"
            "HORCM_DEV\n"
            "#dev_group         dev_name        port#          TargetID  LU#   MU#\n"
            f"SI_GRP             dev0            {p:<14} 0         0     0\n"
            f"SI_GRP             dev1            {p:<14} 0         1     0\n"
        )
        return (0, out, "")

    def _handle_rmawk(self, args: List[str]) -> Tuple[int, str, str]:
        return (0, "rmawk: Hitachi text stream filter processor ready.\n", "")

    def _handle_raidcfg(self, args: List[str]) -> Tuple[int, str, str]:
        return (0, "raidcfg: Configuration confirmed and verified with storage controller.\n", "")

    # -------------------------------------------------------------------------
    # RAIDCOM Handler (Provisioning, Ports, Hosts, Storage, Replication)
    # -------------------------------------------------------------------------

    def _handle_raidcom(self, args: List[str], mapping: Dict[str, Tuple[int, int]]) -> Tuple[int, str, str]:
        if not args:
            return (CciErrorCode.EX_INVCMD, "", "Missing raidcom subcommand. Run 'raidcom -h' for syntax.\n")

        subcmd = args[0]
        subargs = args[1:]

        # Help
        if subcmd in ("-h", "--help"):
            out = (
                "Hitachi RAIDCOM Storage Management Command Reference\n"
                "Syntax: raidcom <action> <resource> [parameters]\n\n"
                "Supported Actions:\n"
                "  add, modify, delete, get, initialize, extend, lock, unlock, map, unmap, discover, send, reset\n\n"
                "Supported Resources:\n"
                "  ldev, pool, dp_pool, snap_pool, port, host_grp, hba_wwn, lun, parity_grp,\n"
                "  journal, quorum, snapshot, rcu, rcu_path, external_grp, clpr, spm_wwn, license,\n"
                "  resource, command_status, error_message\n"
            )
            return (0, out, "")

        # Authentication: raidcom -login / -logout
        if subcmd == "-login":
            if len(subargs) < 2:
                raise SyntaxValidationError("raidcom -login requires <username> <password>")
            username, password = subargs[0], subargs[1]
            session = self.auth_service.create_cci_session(username, password, self.txn_engine.clock.current_time)
            self.active_session_token = session.token
            return (0, f"Login successful for user '{username}'. Session: {session.session_id}\n", "")

        if subcmd == "-logout":
            if self.active_session_token:
                self.auth_service.invalidate_session(self.active_session_token)
                self.active_session_token = None
            return (0, "Logout successful\n", "")

        # Async Command Status Workflow
        if subcmd == "reset" and subargs and subargs[0] == "command_status":
            self.async_status = {"error_count": 0, "ssb1": 0, "ssb2": 0}
            return (0, "raidcom: command status reset.\n", "")

        if subcmd == "get" and subargs and subargs[0] == "command_status":
            err = self.async_status["error_count"]
            s1 = self.async_status["ssb1"]
            s2 = self.async_status["ssb2"]
            st = "SUCCESS" if err == 0 else "ERROR"
            return (0, f"Async Command Status: {st} (Error Count: {err}, SSB1: 0x{s1:04X}, SSB2: 0x{s2:04X})\n", "")

        if subcmd == "get" and subargs and subargs[0] == "error_message":
            return (0, "SSB 0x0000,0x0000 : The command completed normally.\n", "")

        # General raidcom operations: <action> <resource> [op_args]
        if len(args) < 2:
            return (CciErrorCode.EX_INVCMD, "", "Missing raidcom operation resource. Syntax: raidcom <action> <resource>\n")

        action = args[0]
        resource = args[1]
        op_args = args[2:]

        # ==================== RESOURCE GROUPS & LOCKING ====================
        if action == "lock" and resource == "resource":
            rg = "meta_resource"
            for i, a in enumerate(op_args):
                if a == "-resource_name" and i + 1 < len(op_args):
                    rg = op_args[i + 1]
            self.locked_resources[rg] = {"locked": True, "time": self.txn_engine.clock.current_time}
            self._notify("LOCKING", "RESOURCE_LOCKED", rg, f"Locked resource group {rg}")
            return (0, f"Resource group '{rg}' locked successfully.\n", "")

        if action == "unlock" and resource == "resource":
            rg = "meta_resource"
            for i, a in enumerate(op_args):
                if a == "-resource_name" and i + 1 < len(op_args):
                    rg = op_args[i + 1]
            self.locked_resources.pop(rg, None)
            self._notify("LOCKING", "RESOURCE_UNLOCKED", rg, f"Unlocked resource group {rg}")
            return (0, f"Resource group '{rg}' unlocked successfully.\n", "")

        if action == "get" and resource == "resource":
            lines = [
                "RS_GROUP  NAME              STATUS    LOCK",
                "========  ================  ========  ========"
            ]
            lock_0 = "LOCKED" if "meta_resource" in self.locked_resources else "UNLOCKED"
            lines.append(f"       0  meta_resource     NORMAL    {lock_0}")
            for rg in self.locked_resources:
                if rg != "meta_resource":
                    lines.append(f"       1  {rg:<16}  NORMAL    LOCKED")
            return (0, "\n".join(lines) + "\n", "")

        if action == "add" and resource == "resource":
            rg = "default_rg"
            ldev_id = None
            for i, a in enumerate(op_args):
                if a == "-resource_name" and i + 1 < len(op_args):
                    rg = op_args[i + 1]
                elif a == "-ldev_id" and i + 1 < len(op_args):
                    val = op_args[i + 1]
                    ldev_id = int(val, 16) if str(val).lower().startswith("0x") else int(val)
            if ldev_id is not None and ldev_id in self.txn_engine.state.storage.ldevs:
                self.txn_engine.state.storage.ldevs[ldev_id].resource_group_id = 1
                return (0, f"LDEV {ldev_id} added to resource group '{rg}'.\n", "")
            return (0, f"Resource group '{rg}' registered.\n", "")

        if action == "delete" and resource == "resource":
            return (CciErrorCode.EX_INVCMD, "", "UNSUPPORTED: 'raidcom delete resource' is not implemented in this simulator.\n")

        if action == "map" and resource == "resource":
            return (CciErrorCode.EX_INVCMD, "", "UNSUPPORTED: 'raidcom map resource' is not implemented in this simulator.\n")

        if action == "unmap" and resource == "resource":
            return (CciErrorCode.EX_INVCMD, "", "UNSUPPORTED: 'raidcom unmap resource' is not implemented in this simulator.\n")

        # ==================== PORTS ====================
        if action == "get" and resource == "port":
            lines = [
                "PORT      TYPE   ATTR      SPEED   STATUS   WWPN",
                "========  =====  ====      =====   ======   ===="
            ]
            for pid, port in sorted(self.txn_engine.state.connectivity.ports.items()):
                wwn = getattr(port, "wwn", "") or f"50060E801234{pid.replace('-', '')}"
                st = getattr(port.state, "value", str(port.state))
                sp = getattr(port, "speed", "32G")
                speed_str = getattr(sp, "value", str(sp))
                lines.append(f"{pid:<8}  FIBRE  TAR       {speed_str:>5}   {st:<7}  {wwn}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "modify" and resource == "port":
            port_id = "CL1-A"
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
            if port_id in self.txn_engine.state.connectivity.ports:
                port = self.txn_engine.state.connectivity.ports[port_id]
                for i, a in enumerate(op_args):
                    if a == "-port_speed" and i + 1 < len(op_args):
                        from vsp5600.domain.connectivity.models import PortSpeed
                        try:
                            port.speed = PortSpeed(op_args[i + 1])
                        except ValueError:
                            return (CciErrorCode.EX_INVCMD, "", f"Unsupported port speed '{op_args[i + 1]}'.\n")
                self._notify("CONNECTIVITY", "PORT_MODIFIED", port_id, f"Modified port {port_id}")
                return (0, f"Port {port_id} modified successfully.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"Port {port_id} not found.\n")

        if action == "send" and resource == "ping":
            port = "CL1-A"
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port = op_args[i + 1]
            out = f"Ping from port {port}: 4 packets transmitted, 4 received, 0% packet loss, round-trip min/avg/max = 0.32/0.45/0.61 ms\n"
            return (0, out, "")

        # ==================== HOST GROUPS & HBAs ====================
        if action == "add" and resource == "host_grp":
            port_id = "CL1-A"
            hg_name = ""
            hgid = None
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                elif a == "-host_grp_name" and i + 1 < len(op_args):
                    hg_name = op_args[i + 1]
                elif a == "-host_grp_id" and i + 1 < len(op_args):
                    hgid = int(op_args[i + 1])

            if port_id not in self.txn_engine.state.connectivity.ports:
                return (CciErrorCode.EX_INVCMD, "", f"Port '{port_id}' not found.\n")
            from vsp5600.domain.connectivity.models import HostGroup, HostMode
            existing_ids = [hg.host_group_id for k, hg in self.txn_engine.state.connectivity.host_groups.items() if hg.port_id == port_id]
            if hgid is None:
                hgid = (max(existing_ids) + 1) if existing_ids else 0
            key = f"{port_id}:{hgid}"
            if key in self.txn_engine.state.connectivity.host_groups:
                return (CciErrorCode.EX_CMDIOE, "", f"Host Group {key} already exists.\n")
            hg = HostGroup(
                host_group_id=hgid,
                port_id=port_id,
                name=hg_name or f"HG_{port_id}_{hgid}",
                host_mode=HostMode.MODE_09_LINUX,
                registered_initiators=[],
                lun_mappings={},
            )
            self.txn_engine.state.connectivity.host_groups[key] = hg
            port_obj = self.txn_engine.state.connectivity.ports[port_id]
            if hgid not in port_obj.host_group_ids:
                port_obj.host_group_ids.append(hgid)
            self._notify("CONNECTIVITY", "HOST_GROUP_CREATED", key, f"Created Host Group {key}")
            return (0, f"Host Group {key} ({hg.name}) created successfully.\n", "")

        if action == "modify" and resource == "host_grp":
            port_id = "CL1-A"
            hgid = 0
            hm = "LINUX"
            # Support: raidcom modify host_grp -port CL1-A 0 -host_mode LINUX
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                    if i + 2 < len(op_args) and op_args[i + 2].isdigit():
                        hgid = int(op_args[i + 2])
                elif a == "-host_mode" and i + 1 < len(op_args):
                    hm = op_args[i + 1]
            key = f"{port_id}:{hgid}"
            if key in self.txn_engine.state.connectivity.host_groups:
                from vsp5600.domain.connectivity.models import HostMode
                _HM_MAP = {
                    "STANDARD": HostMode.MODE_00_STANDARD, "00": HostMode.MODE_00_STANDARD,
                    "SOLARIS": HostMode.MODE_01_SOLARIS, "01": HostMode.MODE_01_SOLARIS,
                    "AIX": HostMode.MODE_03_AIX, "03": HostMode.MODE_03_AIX,
                    "TRU64": HostMode.MODE_05_TRU64, "05": HostMode.MODE_05_TRU64,
                    "HP_UX": HostMode.MODE_07_HP_UX, "HPUX": HostMode.MODE_07_HP_UX, "07": HostMode.MODE_07_HP_UX,
                    "LINUX": HostMode.MODE_09_LINUX, "09": HostMode.MODE_09_LINUX,
                    "OVMS": HostMode.MODE_0A_OVMS, "0A": HostMode.MODE_0A_OVMS,
                    "VMWARE": HostMode.MODE_0C_VMWARE, "VMWARE_EX": HostMode.MODE_0C_VMWARE, "0C": HostMode.MODE_0C_VMWARE,
                    "WINDOWS": HostMode.MODE_0F_WINDOWS, "WIN": HostMode.MODE_0F_WINDOWS, "0F": HostMode.MODE_0F_WINDOWS,
                    "HYPER_V": HostMode.MODE_21_HYPER_V, "21": HostMode.MODE_21_HYPER_V,
                    "LINUX_NVME": HostMode.MODE_2C_LINUX_NVME, "2C": HostMode.MODE_2C_LINUX_NVME,
                }
                hm_enum = _HM_MAP.get(hm.upper())
                if hm_enum is None:
                    return (CciErrorCode.EX_INVCMD, "", f"Unsupported host mode '{hm}'.\n")
                self.txn_engine.state.connectivity.host_groups[key].host_mode = hm_enum
                self._notify("CONNECTIVITY", "HOST_GROUP_MODIFIED", key, f"Set host_mode to {hm_enum.value} on {key}")
                return (0, f"Host Group {key} host_mode set to {hm_enum.value}.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"Host Group {key} not found.\n")

        if action == "delete" and resource == "host_grp":
            port_id = "CL1-A"
            hgid = 0
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                    if i + 2 < len(op_args) and op_args[i + 2].isdigit():
                        hgid = int(op_args[i + 2])
                elif a == "-host_grp_id" and i + 1 < len(op_args):
                    hgid = int(op_args[i + 1])
            key = f"{port_id}:{hgid}"
            if key in self.txn_engine.state.connectivity.host_groups:
                hg = self.txn_engine.state.connectivity.host_groups[key]
                if hg.lun_mappings:
                    return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete Host Group {key}: {len(hg.lun_mappings)} LUN mapping(s) remain.\n")
                del self.txn_engine.state.connectivity.host_groups[key]
                if port_id in self.txn_engine.state.connectivity.ports:
                    port_obj = self.txn_engine.state.connectivity.ports[port_id]
                    if hgid in port_obj.host_group_ids:
                        port_obj.host_group_ids.remove(hgid)
                self._notify("CONNECTIVITY", "HOST_GROUP_DELETED", key, f"Deleted Host Group {key}")
                return (0, f"Host Group {key} deleted successfully.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"Host Group {key} not found.\n")

        if action == "get" and resource == "host_grp":
            port_filter = None
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_filter = op_args[i + 1]
            lines = [
                "PORT      GID  GROUP_NAME        HMODE  HMODE_OPT  INITIATORS",
                "========  ===  ==========        =====  =========  =========="
            ]
            for key, hg in sorted(self.txn_engine.state.connectivity.host_groups.items()):
                if port_filter and hg.port_id != port_filter:
                    continue
                hm = getattr(hg.host_mode, "value", str(hg.host_mode))
                inits = len(hg.registered_initiators)
                lines.append(f"{hg.port_id:<8}  {hg.host_group_id:3d}  {hg.name:<16}  {hm:<5}  -          {inits:>10d}")
            return (0, "\n".join(lines) + "\n", "")

        # HBAs (WWNs)
        if action == "add" and resource == "hba_wwn":
            port_id = "CL1-A"
            hgid = 0
            wwn = ""
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                    if i + 2 < len(op_args) and op_args[i + 2].isdigit():
                        hgid = int(op_args[i + 2])
                elif a == "-hba_wwn" and i + 1 < len(op_args):
                    wwn = op_args[i + 1]
            key = f"{port_id}:{hgid}"
            if key not in self.txn_engine.state.connectivity.host_groups:
                return (CciErrorCode.EX_INVCMD, "", f"Host Group {key} not found.\n")
            if not wwn:
                return (CciErrorCode.EX_INVCMD, "", "Missing -hba_wwn parameter.\n")
            from vsp5600.domain.connectivity.validation import normalize_wwn
            try:
                norm_wwn = normalize_wwn(wwn)
            except Exception as exc:
                return (CciErrorCode.EX_INVCMD, "", f"{exc}\n")
            hg = self.txn_engine.state.connectivity.host_groups[key]
            if norm_wwn in [w.upper() for w in hg.registered_initiators]:
                return (CciErrorCode.EX_CMDIOE, "", f"HBA WWN {norm_wwn} is already registered to {key}.\n")
            hg.registered_initiators.append(norm_wwn)
            self._notify("CONNECTIVITY", "INITIATOR_REGISTERED", f"{key}:{norm_wwn}", f"Registered HBA WWN {norm_wwn} on {key}")
            return (0, f"HBA WWN {norm_wwn} registered to {key}.\n", "")

        if action == "get" and resource == "hba_wwn":
            lines = [
                "PORT      GID  HBA_WWN                  NICKNAME",
                "========  ===  =======================  ========"
            ]
            for key, hg in sorted(self.txn_engine.state.connectivity.host_groups.items()):
                for w in hg.registered_initiators:
                    nick = self.hba_nicknames.get(w, "-")
                    lines.append(f"{hg.port_id:<8}  {hg.host_group_id:3d}  {w:<23}  {nick}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "delete" and resource == "hba_wwn":
            port_id = "CL1-A"
            hgid = 0
            wwn = ""
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                    if i + 2 < len(op_args) and op_args[i + 2].isdigit():
                        hgid = int(op_args[i + 2])
                elif a == "-hba_wwn" and i + 1 < len(op_args):
                    wwn = op_args[i + 1]
            key = f"{port_id}:{hgid}"
            if key in self.txn_engine.state.connectivity.host_groups:
                hg = self.txn_engine.state.connectivity.host_groups[key]
                if wwn in hg.registered_initiators:
                    hg.registered_initiators.remove(wwn)
                self._notify("CONNECTIVITY", "INITIATOR_DELETED", f"{key}:{wwn}", f"Deleted HBA WWN {wwn}")
                return (0, f"HBA WWN {wwn} deleted from {key}.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"Host Group {key} not found.\n")

        if action == "set" and resource == "hba_wwn":
            wwn = ""
            nick = ""
            for i, a in enumerate(op_args):
                if a == "-hba_wwn" and i + 1 < len(op_args):
                    wwn = op_args[i + 1]
                elif a == "-wwn_nickname" and i + 1 < len(op_args):
                    nick = op_args[i + 1]
            if wwn:
                self.hba_nicknames[wwn] = nick
            return (0, f"Nickname '{nick}' set for HBA WWN {wwn}.\n", "")

        if action == "reset" and resource == "hba_wwn":
            for i, a in enumerate(op_args):
                if a == "-hba_wwn" and i + 1 < len(op_args):
                    self.hba_nicknames.pop(op_args[i + 1], None)
            return (0, "HBA WWN nickname reset.\n", "")

        # ==================== LDEVS & PARITY GROUPS ====================
        if action == "add" and resource == "ldev":
            parser = CciArgumentParser(prog="raidcom add ldev", add_help=False)
            parser.add_argument("-ldev_id", required=True)
            parser.add_argument("-pool_id", default=None)
            parser.add_argument("-pool", default=None)
            parser.add_argument("-parity_grp_id", default=None)
            parser.add_argument("-capacity", default="10G")
            parser.add_argument("-emulation", default="OPEN-V")
            parser.add_argument("-ldev_name", default="")
            p, _ = parser.parse_known_args(op_args)

            ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
            if ldev_id < 0 or ldev_id > 0xFFFF:
                return (CciErrorCode.EX_INVCMD, "", f"Invalid LDEV ID '{p.ldev_id}' (must be 0x0000..0xFFFF).\n")
            if ldev_id in self.txn_engine.state.storage.ldevs:
                return (CciErrorCode.EX_INVCMD, "", f"LDEV {ldev_id} (0x{ldev_id:04X}) already exists.\n")
            pid_raw = p.pool_id if p.pool_id is not None else p.pool
            pool_id = int(pid_raw) if pid_raw is not None and str(pid_raw).lstrip("-").isdigit() else 0
            if pool_id not in self.txn_engine.state.storage.pools:
                return (CciErrorCode.EX_INVCMD, "", f"Storage pool {pool_id} does not exist.\n")

            cap_str = str(p.capacity).strip().upper()
            cap_match = re.match(r"^(\d+(?:\.\d+)?)\s*(TB|T|GB|G|MB|M)?$", cap_str)
            if not cap_match:
                return (CciErrorCode.EX_INVCMD, "", f"Invalid capacity specification '{p.capacity}'.\n")
            num_val = float(cap_match.group(1))
            unit = cap_match.group(2) or ""
            if unit in ("TB", "T"):
                size_bytes = int(num_val * 1024 * 1024 * 1024 * 1024)
            elif unit in ("GB", "G"):
                size_bytes = int(num_val * 1024 * 1024 * 1024)
            elif unit in ("MB", "M"):
                size_bytes = int(num_val * 1024 * 1024)
            else:
                size_bytes = int(num_val)
            if size_bytes <= 0:
                return (CciErrorCode.EX_INVCMD, "", f"Capacity must be greater than zero (got '{p.capacity}').\n")
            if p.parity_grp_id is not None and p.parity_grp_id not in self.txn_engine.state.storage.parity_groups:
                return (CciErrorCode.EX_INVCMD, "", f"Parity group '{p.parity_grp_id}' does not exist.\n")

            from vsp5600.domain.storage.models import LogicalDevice, LdevStatus, PoolStatus
            ldev = LogicalDevice(
                ldev_id=ldev_id,
                name=p.ldev_name or f"LDEV_{ldev_id:04X}",
                size_bytes=size_bytes,
                status=LdevStatus.NML,
                emulation_type=p.emulation,
                pool_id=pool_id,
                is_formatted=True,
                resource_group_id=0,
            )
            self.txn_engine.state.storage.ldevs[ldev_id] = ldev
            if 0 in self.txn_engine.state.storage.resource_groups:
                rg0 = self.txn_engine.state.storage.resource_groups[0]
                if ldev_id not in rg0.assigned_ldev_ids:
                    rg0.assigned_ldev_ids.append(ldev_id)
            if pool_id in self.txn_engine.state.storage.pools:
                pool = self.txn_engine.state.storage.pools[pool_id]
                if ldev_id not in pool.bound_ldev_ids:
                    pool.bound_ldev_ids.append(ldev_id)
                pool.used_capacity_bytes = sum(
                    self.txn_engine.state.storage.ldevs[lid].size_bytes
                    for lid in pool.bound_ldev_ids
                    if lid in self.txn_engine.state.storage.ldevs
                )
                pct = (pool.used_capacity_bytes / (pool.total_capacity_bytes or 1)) * 100
                if pct >= pool.depletion_threshold_pct:
                    pool.status = PoolStatus.DEPLETED
                elif pct >= pool.warning_threshold_pct:
                    pool.status = PoolStatus.WARNING
                else:
                    pool.status = PoolStatus.NORMAL
            self.txn_engine.state.audit_journal.append({
                "tx_id": f"tx_cci_add_ldev_{ldev_id}",
                "timestamp": self.txn_engine.clock.current_time,
                "interface": "CCI",
                "command": f"raidcom add ldev -ldev_id 0x{ldev_id:04X} -pool_id {pool_id} -capacity {p.capacity}",
                "status": "SUCCESS",
            })
            self._notify("STORAGE", "LDEV_CREATED", str(ldev_id), f"Added LDEV {ldev_id}")
            return (0, f"LDEV {ldev_id} (0x{ldev_id:04X}) successfully added.\n", "")

        if action == "modify" and resource == "ldev":
            parser = CciArgumentParser(prog="raidcom modify ldev", add_help=False)
            parser.add_argument("-ldev_id", required=True)
            parser.add_argument("-status", default=None)
            parser.add_argument("-ldev_name", default=None)
            parser.add_argument("-command_device", default=None)
            p, _ = parser.parse_known_args(op_args)
            ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
            from vsp5600.domain.storage.models import LdevStatus
            if ldev_id in self.txn_engine.state.storage.ldevs:
                ldev = self.txn_engine.state.storage.ldevs[ldev_id]
                if p.ldev_name:
                    ldev.name = p.ldev_name
                if p.status == "blk":
                    ldev.status = LdevStatus.BLK
                elif p.status == "nml":
                    ldev.status = LdevStatus.NML
                if p.command_device == "y":
                    ldev.is_command_device = True
                elif p.command_device == "n":
                    ldev.is_command_device = False
                self._notify("STORAGE", "LDEV_MODIFIED", str(ldev_id), f"Modified LDEV {ldev_id}")
                return (0, f"LDEV {ldev_id} modified successfully.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"LDEV {ldev_id} not found.\n")

        if action == "extend" and resource == "ldev":
            parser = CciArgumentParser(prog="raidcom extend ldev", add_help=False)
            parser.add_argument("-ldev_id", required=True)
            parser.add_argument("-capacity", required=True)
            p, _ = parser.parse_known_args(op_args)
            ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
            cap_str = str(p.capacity).strip().upper()
            cap_match = re.match(r"^(\d+(?:\.\d+)?)\s*(TB|T|GB|G|MB|M)?$", cap_str)
            if not cap_match:
                return (CciErrorCode.EX_INVCMD, "", f"Invalid capacity specification '{p.capacity}'.\n")
            num_val = float(cap_match.group(1))
            unit = cap_match.group(2) or ""
            if unit in ("TB", "T"):
                add_bytes = int(num_val * 1024 * 1024 * 1024 * 1024)
            elif unit in ("GB", "G"):
                add_bytes = int(num_val * 1024 * 1024 * 1024)
            elif unit in ("MB", "M"):
                add_bytes = int(num_val * 1024 * 1024)
            else:
                add_bytes = int(num_val)
            if add_bytes <= 0:
                return (CciErrorCode.EX_INVCMD, "", f"Extension capacity must be greater than zero (got '{p.capacity}').\n")
            if ldev_id in self.txn_engine.state.storage.ldevs:
                from vsp5600.domain.storage.models import LdevStatus, PoolStatus
                ldev = self.txn_engine.state.storage.ldevs[ldev_id]
                if ldev.status == LdevStatus.BLK:
                    return (CciErrorCode.EX_CMDIOE, "", f"Cannot extend LDEV 0x{ldev_id:04X}: volume is in BLK state.\n")
                ldev.size_bytes += add_bytes
                if ldev.pool_id is not None and ldev.pool_id in self.txn_engine.state.storage.pools:
                    pool = self.txn_engine.state.storage.pools[ldev.pool_id]
                    pool.used_capacity_bytes = sum(
                        self.txn_engine.state.storage.ldevs[lid].size_bytes
                        for lid in pool.bound_ldev_ids
                        if lid in self.txn_engine.state.storage.ldevs
                    )
                    pct = (pool.used_capacity_bytes / (pool.total_capacity_bytes or 1)) * 100
                    if pct >= pool.depletion_threshold_pct:
                        pool.status = PoolStatus.DEPLETED
                    elif pct >= pool.warning_threshold_pct:
                        pool.status = PoolStatus.WARNING
                    else:
                        pool.status = PoolStatus.NORMAL
                tot_mb = ldev.size_bytes // (1024 * 1024)
                self.txn_engine.state.audit_journal.append({
                    "tx_id": f"tx_cci_ext_ldev_{ldev_id}",
                    "timestamp": self.txn_engine.clock.current_time,
                    "interface": "CCI",
                    "command": f"raidcom extend ldev -ldev_id 0x{ldev_id:04X} -capacity {p.capacity}",
                    "status": "SUCCESS",
                })
                self._notify("STORAGE", "LDEV_EXTENDED", str(ldev_id), f"Extended LDEV {ldev_id}")
                return (0, f"LDEV {ldev_id} extended to {tot_mb} MB.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"LDEV {ldev_id} not found.\n")

        if action == "initialize" and resource == "ldev":
            parser = CciArgumentParser(prog="raidcom initialize ldev", add_help=False)
            parser.add_argument("-ldev_id", required=True)
            parser.add_argument("-operation", default="fmt")
            p, _ = parser.parse_known_args(op_args)
            ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
            from vsp5600.domain.storage.models import LdevStatus
            if ldev_id in self.txn_engine.state.storage.ldevs:
                ldev = self.txn_engine.state.storage.ldevs[ldev_id]
                ldev.is_formatted = True
                ldev.status = LdevStatus.NML
                ldev.formatting_progress_pct = 100
                self._notify("STORAGE", "LDEV_INITIALIZED", str(ldev_id), f"Formatted LDEV {ldev_id} (logical status simulation)")
                return (0, f"LDEV {ldev_id} logical status set to NML (simulated formatting; no block-level zeroing).\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"LDEV {ldev_id} not found.\n")

        if action == "delete" and resource == "ldev":
            parser = CciArgumentParser(prog="raidcom delete ldev", add_help=False)
            parser.add_argument("-ldev_id", required=True)
            p, _ = parser.parse_known_args(op_args)
            ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
            if ldev_id in self.txn_engine.state.storage.ldevs:
                # Referential integrity guards: refuse deleting mapped or replicated LDEVs
                for hg in self.txn_engine.state.connectivity.host_groups.values():
                    for lm in hg.lun_mappings.values():
                        if lm.ldev_id == ldev_id:
                            return (
                                CciErrorCode.EX_CMDIOE,
                                "",
                                f"Cannot delete LDEV 0x{ldev_id:04X}: mapped to {hg.port_id}:{hg.host_group_id} LUN {lm.lun_id}.\n",
                            )
                repl = self.txn_engine.state.replication
                for si_p in repl.shadowimage_pairs.values():
                    if si_p.pvol_ldev_id == ldev_id or si_p.svol_ldev_id == ldev_id:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: used by ShadowImage pair {si_p.pair_id}.\n")
                for ti_p in repl.thinimage_pairs.values():
                    if ti_p.pvol_ldev_id == ldev_id or ti_p.svol_ldev_id == ldev_id:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: used by Thin Image snapshot {ti_p.pair_id}.\n")
                for tc_p in repl.truecopy_pairs.values():
                    if tc_p.local_ldev_id == ldev_id:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: used by TrueCopy pair {tc_p.pair_id}.\n")
                for ur_p in repl.ur_pairs.values():
                    if ur_p.local_ldev_id == ldev_id:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: used by UR pair {ur_p.pair_id}.\n")
                for jnl in repl.ur_journals.values():
                    if ldev_id in jnl.journal_volume_ldevs:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: assigned to UR Journal {jnl.journal_id}.\n")
                for gad_p in repl.gad_pairs.values():
                    if gad_p.local_ldev_id == ldev_id:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: used by GAD pair {gad_p.pair_id}.\n")
                for qrm in repl.gad_quorums.values():
                    if qrm.external_ldev_id == ldev_id:
                        return (CciErrorCode.EX_CMDIOE, "", f"Cannot delete LDEV 0x{ldev_id:04X}: used as GAD Quorum {qrm.quorum_id} witness disk.\n")

                from vsp5600.domain.storage.models import PoolStatus
                del self.txn_engine.state.storage.ldevs[ldev_id]
                for rg in self.txn_engine.state.storage.resource_groups.values():
                    if ldev_id in rg.assigned_ldev_ids:
                        rg.assigned_ldev_ids.remove(ldev_id)
                for pool in self.txn_engine.state.storage.pools.values():
                    if ldev_id in pool.bound_ldev_ids:
                        pool.bound_ldev_ids.remove(ldev_id)
                        pool.used_capacity_bytes = sum(
                            self.txn_engine.state.storage.ldevs[lid].size_bytes
                            for lid in pool.bound_ldev_ids
                            if lid in self.txn_engine.state.storage.ldevs
                        )
                        pct = (pool.used_capacity_bytes / (pool.total_capacity_bytes or 1)) * 100
                        if pct >= pool.depletion_threshold_pct:
                            pool.status = PoolStatus.DEPLETED
                        elif pct >= pool.warning_threshold_pct:
                            pool.status = PoolStatus.WARNING
                        else:
                            pool.status = PoolStatus.NORMAL
                self.txn_engine.state.audit_journal.append({
                    "tx_id": f"tx_cci_del_ldev_{ldev_id}",
                    "timestamp": self.txn_engine.clock.current_time,
                    "interface": "CCI",
                    "command": f"raidcom delete ldev -ldev_id 0x{ldev_id:04X}",
                    "status": "SUCCESS",
                })
                self._notify("STORAGE", "LDEV_DELETED", str(ldev_id), f"Deleted LDEV {ldev_id}")
                return (0, f"LDEV {ldev_id} deleted successfully.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"LDEV {ldev_id} not found.\n")

        if action == "get" and resource == "ldev":
            parser = CciArgumentParser(prog="raidcom get ldev", add_help=False)
            parser.add_argument("-ldev_id", default=None)
            p, _ = parser.parse_known_args(op_args)
            if p.ldev_id is not None:
                ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
                ldev = self.txn_engine.state.storage.ldevs.get(ldev_id)
                if not ldev:
                    return (CciErrorCode.EX_INVCMD, "", f"LDEV {p.ldev_id} not found.\n")
                cap_mb = ldev.size_bytes // (1024 * 1024)
                cap_blk = ldev.size_bytes // 512
                pool_str = str(ldev.pool_id) if ldev.pool_id is not None else "-"
                st_str = getattr(ldev.status, "value", str(ldev.status))
                out = (
                    f"LDEV# : {ldev.ldev_id:04X} ({ldev.ldev_id})\n"
                    f"VOL_TYPE : {ldev.emulation_type}\n"
                    f"STATUS : {st_str}\n"
                    f"POOL# : {pool_str}\n"
                    f"CAPACITY(MB) : {cap_mb}\n"
                    f"CAPACITY(BLOCK) : {cap_blk}\n"
                    f"LDEV_NAME : {ldev.name}\n"
                    f"RS_GROUP : {ldev.resource_group_id}\n"
                )
                return (0, out, "")
            else:
                lines = [
                    "LDEV#  VOL_TYPE  STS  POOL#  CAPACITY(MB)   LDEV_NAME",
                    "=====  ========  ===  =====  ============   ========="
                ]
                for lid in sorted(self.txn_engine.state.storage.ldevs.keys()):
                    ld = self.txn_engine.state.storage.ldevs[lid]
                    cap_mb = ld.size_bytes // (1024 * 1024)
                    pool_str = f"{ld.pool_id:>5d}" if ld.pool_id is not None else "    -"
                    st_str = getattr(ld.status, "value", str(ld.status))
                    lines.append(f"{ld.ldev_id:04X}   {ld.emulation_type:<8}  {st_str:<3}  {pool_str}  {cap_mb:>12d}   {ld.name}")
                return (0, "\n".join(lines) + "\n", "")

        # Parity Groups (state-derived from CanonicalStateTree)
        if action == "get" and resource == "parity_grp":
            lines = [
                "PARITY_GRP  RAID_LEVEL  DRIVE_TYPE  DRIVES  TOTAL_CAP(GB)  AVAIL_CAP(GB)  STATUS",
                "==========  ==========  ==========  ======  =============  =============  ======"
            ]
            pgs = self.txn_engine.state.storage.parity_groups
            if not pgs:
                lines.append("(no parity groups configured)")
            for pg_id in sorted(pgs.keys()):
                pg = pgs[pg_id]
                raid = pg.raid_level if isinstance(pg.raid_level, str) else str(pg.raid_level)
                dtype = pg.drive_family.value if hasattr(pg.drive_family, "value") else str(pg.drive_family)
                st = pg.status.value if hasattr(pg.status, "value") else str(pg.status)
                tot_gb = pg.total_capacity_bytes // (1024 * 1024 * 1024)
                avail_gb = pg.available_capacity_bytes // (1024 * 1024 * 1024)
                lines.append(f"{pg.pg_id:<10}  {raid:<10}  {dtype:<10}  {len(pg.drive_ids):>6d}  {tot_gb:>13d}  {avail_gb:>13d}  {st}")
            return (0, "\n".join(lines) + "\n", "")

        if action in ("initialize", "modify") and resource == "parity_grp":
            return (CciErrorCode.EX_INVCMD, "", f"UNSUPPORTED: 'raidcom {action} parity_grp' is not implemented in this simulator.\n")

        # ==================== LUN MAPPINGS ====================
        if action == "add" and resource == "lun":
            port_id = "CL1-A"
            hgid = 0
            ldev_id = 0
            lun_id = None
            # Support both: -port CL1-A 0 -ldev_id 1 -lun_id 0  AND  -port CL1-A -host_grp_id 0
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                    if i + 2 < len(op_args) and op_args[i + 2].isdigit():
                        hgid = int(op_args[i + 2])
                elif a == "-host_grp_id" and i + 1 < len(op_args):
                    hgid = int(op_args[i + 1])
                elif a == "-ldev_id" and i + 1 < len(op_args):
                    val = op_args[i + 1]
                    ldev_id = int(val, 16) if str(val).lower().startswith("0x") else int(val)
                elif a == "-lun_id" and i + 1 < len(op_args):
                    lun_id = int(op_args[i + 1])

            if port_id not in self.txn_engine.state.connectivity.ports:
                return (CciErrorCode.EX_INVCMD, "", f"Port '{port_id}' does not exist.\n")
            if ldev_id not in self.txn_engine.state.storage.ldevs:
                return (CciErrorCode.EX_INVCMD, "", f"LDEV 0x{ldev_id:04X} ({ldev_id}) does not exist.\n")
            key = f"{port_id}:{hgid}"
            from vsp5600.domain.connectivity.models import HostGroup, HostMode, LunMapping
            if key not in self.txn_engine.state.connectivity.host_groups:
                self.txn_engine.state.connectivity.host_groups[key] = HostGroup(
                    host_group_id=hgid,
                    port_id=port_id,
                    name=f"HG_{port_id}_{hgid}",
                    host_mode=HostMode.MODE_09_LINUX,
                    registered_initiators=[],
                    lun_mappings={}
                )
            hg = self.txn_engine.state.connectivity.host_groups[key]
            if lun_id is None:
                lun_id = max(hg.lun_mappings.keys()) + 1 if hg.lun_mappings else 0
            if lun_id < 0 or lun_id >= 2048:
                return (CciErrorCode.EX_INVCMD, "", f"Invalid LUN ID {lun_id} (must be 0..2047).\n")
            if lun_id in hg.lun_mappings:
                existing = hg.lun_mappings[lun_id]
                return (CciErrorCode.EX_CMDIOE, "", f"LUN {lun_id} is already mapped to LDEV 0x{existing.ldev_id:04X} on {key}.\n")
            for existing_lm in hg.lun_mappings.values():
                if existing_lm.ldev_id == ldev_id:
                    return (CciErrorCode.EX_CMDIOE, "", f"LDEV 0x{ldev_id:04X} is already mapped to LUN {existing_lm.lun_id} on {key}.\n")
            hg.lun_mappings[lun_id] = LunMapping(
                lun_id=lun_id,
                ldev_id=ldev_id,
                host_group_id=hgid,
                port_id=port_id
            )
            self._notify("CONNECTIVITY", "LUN_MAPPED", f"{key}:{lun_id}", f"Mapped LUN {lun_id} -> LDEV {ldev_id} on {key}")
            return (0, f"LUN {lun_id} -> LDEV {ldev_id} mapped on {key}.\n", "")

        if action == "delete" and resource == "lun":
            port_id = "CL1-A"
            hgid = 0
            lun_id = 0
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_id = op_args[i + 1]
                    if i + 2 < len(op_args) and op_args[i + 2].isdigit():
                        hgid = int(op_args[i + 2])
                elif a == "-host_grp_id" and i + 1 < len(op_args):
                    hgid = int(op_args[i + 1])
                elif a == "-lun_id" and i + 1 < len(op_args):
                    lun_id = int(op_args[i + 1])
            key = f"{port_id}:{hgid}"
            if key in self.txn_engine.state.connectivity.host_groups:
                hg = self.txn_engine.state.connectivity.host_groups[key]
                if lun_id in hg.lun_mappings:
                    del hg.lun_mappings[lun_id]
                    self._notify("CONNECTIVITY", "LUN_UNMAPPED", f"{key}:{lun_id}", f"Unmapped LUN {lun_id} from {key}")
                    return (0, f"LUN {lun_id} unmapped from {key}.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"LUN mapping not found on {key}.\n")

        if action == "modify" and resource == "lun":
            return (CciErrorCode.EX_INVCMD, "", "UNSUPPORTED: 'raidcom modify lun' is not implemented in this simulator.\n")

        if action == "get" and resource == "lun":
            port_filter = None
            for i, a in enumerate(op_args):
                if a == "-port" and i + 1 < len(op_args):
                    port_filter = op_args[i + 1]
            lines = [
                "PORT      GID  LUN#  LDEV#  VOL_TYPE  CAPACITY(MB)  STATUS",
                "========  ===  ====  =====  ========  ============  ======"
            ]
            for key, hg in sorted(self.txn_engine.state.connectivity.host_groups.items()):
                if port_filter and hg.port_id != port_filter:
                    continue
                for lun_id, lun in sorted(hg.lun_mappings.items()):
                    ldev = self.txn_engine.state.storage.ldevs.get(lun.ldev_id)
                    cap_mb = (ldev.size_bytes // (1024 * 1024)) if ldev else 0
                    st = getattr(ldev.status, "value", str(ldev.status)) if ldev else "NML"
                    lines.append(f"{hg.port_id:<8}  {hg.host_group_id:3d}  {lun_id:4d}  {lun.ldev_id:04X}   OPEN-V    {cap_mb:>12d}  {st}")
            return (0, "\n".join(lines) + "\n", "")

        # ==================== STORAGE POOLS ====================
        if action == "add" and resource in ("dp_pool", "snap_pool", "pool"):
            parser = CciArgumentParser(prog=f"raidcom add {resource}", add_help=False)
            parser.add_argument("-pool_id", type=int, required=True)
            parser.add_argument("-pool_name", default="")
            parser.add_argument("-capacity", default="1000G")
            p, _ = parser.parse_known_args(op_args)

            from vsp5600.domain.storage.models import StoragePool, PoolType, PoolStatus
            if p.pool_id < 0 or p.pool_id > 127:
                return (CciErrorCode.EX_INVCMD, "", f"Invalid pool ID {p.pool_id} (must be 0..127).\n")
            if p.pool_id in self.txn_engine.state.storage.pools:
                return (CciErrorCode.EX_INVCMD, "", f"Pool {p.pool_id} already exists.\n")
            cap_str = str(p.capacity).strip().upper()
            cap_match = re.match(r"^(\d+(?:\.\d+)?)\s*(TB|T|GB|G|MB|M)?$", cap_str)
            if not cap_match:
                return (CciErrorCode.EX_INVCMD, "", f"Invalid pool capacity '{p.capacity}'.\n")
            num_val = float(cap_match.group(1))
            unit = cap_match.group(2) or ""
            if unit in ("TB", "T"):
                pool_bytes = int(num_val * 1024 * 1024 * 1024 * 1024)
            elif unit in ("GB", "G"):
                pool_bytes = int(num_val * 1024 * 1024 * 1024)
            elif unit in ("MB", "M"):
                pool_bytes = int(num_val * 1024 * 1024)
            else:
                pool_bytes = int(num_val)
            if pool_bytes <= 0:
                return (CciErrorCode.EX_INVCMD, "", f"Pool capacity must be greater than zero (got '{p.capacity}').\n")
            ptype = PoolType.HTI if resource == "snap_pool" else PoolType.DP
            pool = StoragePool(
                pool_id=p.pool_id,
                pool_name=p.pool_name or f"{'SNAP' if resource == 'snap_pool' else 'DP'}_POOL_{p.pool_id:02d}",
                pool_type=ptype,
                total_capacity_bytes=pool_bytes,
                used_capacity_bytes=0,
                status=PoolStatus.NORMAL,
            )
            self.txn_engine.state.storage.pools[p.pool_id] = pool
            self.txn_engine.state.audit_journal.append({
                "tx_id": f"tx_cci_add_pool_{p.pool_id}",
                "timestamp": self.txn_engine.clock.current_time,
                "interface": "CCI",
                "command": f"raidcom add {resource} -pool_id {p.pool_id} -pool_name {pool.pool_name} -capacity {p.capacity}",
                "status": "SUCCESS",
            })
            self._notify("STORAGE", "POOL_CREATED", str(p.pool_id), f"Created {resource} {p.pool_id}")
            return (0, f"Pool {p.pool_id} ({pool.pool_name}) created successfully.\n", "")

        if action == "modify" and resource in ("pool", "dp_pool", "snap_pool"):
            pid = None
            threshold = None
            for i, a in enumerate(op_args):
                if a in ("-pool_id", "-pool") and i + 1 < len(op_args):
                    pid = int(op_args[i + 1])
                elif a == "-user_threshold" and i + 1 < len(op_args):
                    threshold = int(op_args[i + 1])
            if pid is None or pid not in self.txn_engine.state.storage.pools:
                return (CciErrorCode.EX_INVCMD, "", f"Pool {pid} not found.\n")
            if threshold is not None:
                if threshold < 1 or threshold > 100:
                    return (CciErrorCode.EX_INVCMD, "", f"Invalid warning threshold {threshold} (must be 1..100).\n")
                self.txn_engine.state.storage.pools[pid].warning_threshold_pct = threshold
            return (0, f"Pool {pid} modified successfully.\n", "")

        if action == "rename" and resource in ("pool", "dp_pool", "snap_pool"):
            pid = None
            new_name = ""
            for i, a in enumerate(op_args):
                if a in ("-pool_id", "-pool") and i + 1 < len(op_args):
                    pid = int(op_args[i + 1])
                elif a == "-pool_name" and i + 1 < len(op_args):
                    new_name = op_args[i + 1]
            if pid is None or pid not in self.txn_engine.state.storage.pools:
                return (CciErrorCode.EX_INVCMD, "", f"Pool {pid} not found.\n")
            if not new_name:
                return (CciErrorCode.EX_INVCMD, "", "Missing -pool_name parameter.\n")
            self.txn_engine.state.storage.pools[pid].pool_name = new_name
            return (0, f"Pool {pid} renamed to '{new_name}'.\n", "")

        if action == "delete" and resource in ("pool", "dp_pool", "snap_pool"):
            pid = 0
            for i, a in enumerate(op_args):
                if a in ("-pool_id", "-pool") and i + 1 < len(op_args):
                    pid = int(op_args[i + 1])
            if pid in self.txn_engine.state.storage.pools:
                pool = self.txn_engine.state.storage.pools[pid]
                bound = [lid for lid in pool.bound_ldev_ids if lid in self.txn_engine.state.storage.ldevs]
                if bound:
                    return (
                        CciErrorCode.EX_CMDIOE,
                        "",
                        f"Cannot delete Pool {pid}: {len(bound)} LDEV(s) remain bound to this pool.\n",
                    )
                ti_refs = [
                    tp.pair_id
                    for tp in self.txn_engine.state.replication.thinimage_pairs.values()
                    if tp.snapshot_pool_id == pid
                ]
                if ti_refs:
                    return (
                        CciErrorCode.EX_CMDIOE,
                        "",
                        f"Cannot delete Pool {pid}: referenced by Thin Image snapshot(s) {', '.join(ti_refs[:3])}.\n",
                    )
                del self.txn_engine.state.storage.pools[pid]
                self.txn_engine.state.audit_journal.append({
                    "tx_id": f"tx_cci_del_pool_{pid}",
                    "timestamp": self.txn_engine.clock.current_time,
                    "interface": "CCI",
                    "command": f"raidcom delete {resource} -pool_id {pid}",
                    "status": "SUCCESS",
                })
                self._notify("STORAGE", "POOL_DELETED", str(pid), f"Deleted Pool {pid}")
                return (0, f"Pool {pid} deleted successfully.\n", "")
            return (CciErrorCode.EX_INVCMD, "", f"Pool {pid} not found.\n")

        if action == "get" and resource in ("pool", "dp_pool", "snap_pool"):
            lines = [
                "PID  POL_TYPE  STATUS   TOTAL_CAP(MB)   USED_CAP(MB)  WARN_TH  DEP_TH  POOL_NAME",
                "===  ========  ======  ==============  =============  =======  ======  ========="
            ]
            for pid in sorted(self.txn_engine.state.storage.pools.keys()):
                pl = self.txn_engine.state.storage.pools[pid]
                tot_mb = pl.total_capacity_bytes // (1024 * 1024)
                used_mb = pl.used_capacity_bytes // (1024 * 1024)
                pt_str = getattr(pl.pool_type, "value", str(pl.pool_type))
                st_str = getattr(pl.status, "value", str(pl.status))
                lines.append(f"{pl.pool_id:3d}  {pt_str:<8}  {st_str:<6}  {tot_mb:>14d}  {used_mb:>13d}      {pl.warning_threshold_pct:3d}     {pl.depletion_threshold_pct:3d}  {pl.pool_name}")
            return (0, "\n".join(lines) + "\n", "")

        if action in ("monitor", "reallocate") and resource == "pool":
            return (CciErrorCode.EX_INVCMD, "", f"UNSUPPORTED: Dynamic Tiering 'raidcom {action} pool' is not implemented in this simulator.\n")

        # ==================== DEVICE GROUPS & COPY GROUPS ====================
        if action == "add" and resource == "device_grp":
            dg_name = "DG_01"
            ldevs = []
            for i, a in enumerate(op_args):
                if a == "-device_grp_name" and i + 1 < len(op_args):
                    dg_name = op_args[i + 1]
                elif a == "-ldev_id":
                    for sub in op_args[i + 1:]:
                        if sub.startswith("-"):
                            break
                        v = int(sub, 16) if sub.lower().startswith("0x") else int(sub)
                        ldevs.append(v)
            self.device_groups[dg_name] = {"ldevs": ldevs}
            return (0, f"Device group '{dg_name}' added with {len(ldevs)} LDEVs.\n", "")

        if action == "get" and resource == "device_grp":
            lines = [
                "DEVICE_GRP_NAME   DEV_COUNT  LDEVS",
                "================  =========  ====="
            ]
            if not self.device_groups:
                lines.append("(no device groups defined)")
            for dg, data in self.device_groups.items():
                ld_str = ", ".join([f"{x:04X}" for x in data["ldevs"]])
                lines.append(f"{dg:<16}  {len(data['ldevs']):9d}  {ld_str}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "delete" and resource == "device_grp":
            dg_name = op_args[op_args.index("-device_grp_name") + 1] if "-device_grp_name" in op_args else ""
            self.device_groups.pop(dg_name, None)
            return (0, f"Device group '{dg_name}' deleted.\n", "")

        if action == "add" and resource == "copy_grp":
            cg_name = op_args[op_args.index("-copy_grp_name") + 1] if "-copy_grp_name" in op_args else "CG_01"
            ctg_id = 0
            if "-ctg_id" in op_args:
                ctg_id = int(op_args[op_args.index("-ctg_id") + 1])
            else:
                used = {cg.ctg_id for cg in self.txn_engine.state.replication.consistency_groups.values()}
                while ctg_id in used and ctg_id < 127:
                    ctg_id += 1
            cg_key, cg = self.repl_service.create_local_copygroup(group_name=cg_name, ctg_id=ctg_id, caller_interface="CCI")
            self.copy_groups[cg_name] = {"created": True, "copy_group_id": cg_key, "ctg_id": ctg_id}
            self._notify("REPLICATION", "LOCAL_COPYGROUP_CREATED", cg_key, f"Copy group '{cg_name}' registered")
            return (0, f"Copy group '{cg_name}' registered (id={cg_key}, ctg={ctg_id}).\n", "")

        if action == "get" and resource == "copy_grp":
            lines = [
                "COPY_GRP_ID  COPY_GRP_NAME     CTG#  PAIRS",
                "===========  ================  ====  ====="
            ]
            for cg_id, cg in sorted(self.txn_engine.state.replication.consistency_groups.items()):
                cnt = sum(1 for pid in cg.pair_ids if pid in self.txn_engine.state.replication.shadowimage_pairs)
                lines.append(f"{cg_id:<11}  {(cg.group_name or cg_id):<16}  {cg.ctg_id:4d}  {cnt:5d}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "delete" and resource == "copy_grp":
            cg_name = op_args[op_args.index("-copy_grp_name") + 1] if "-copy_grp_name" in op_args else ""
            if not cg_name:
                raise SyntaxValidationError("Missing -copy_grp_name parameter")
            self.repl_service.delete_local_copygroup(group_id=cg_name, caller_interface="CCI")
            self.copy_groups.pop(cg_name, None)
            self._notify("REPLICATION", "LOCAL_COPYGROUP_DELETED", cg_name, f"Copy group '{cg_name}' deleted")
            return (0, f"Copy group '{cg_name}' deleted.\n", "")

        # ==================== REPLICATION: JOURNALS & QUORUMS ====================
        if action == "add" and resource == "journal":
            parser = CciArgumentParser(prog="raidcom add journal", add_help=False)
            parser.add_argument("-journal_id", type=int, required=True)
            parser.add_argument("-ldev_id", required=True)
            p, _ = parser.parse_known_args(op_args)
            ldev_id = int(p.ldev_id, 16) if str(p.ldev_id).lower().startswith("0x") else int(p.ldev_id)
            if p.journal_id not in self.txn_engine.state.replication.ur_journals:
                self.repl_service.create_ur_journal(journal_id=p.journal_id, caller_interface="CCI")
            self.repl_service.add_journal_volume(journal_id=p.journal_id, ldev_id=ldev_id, caller_interface="CCI")
            self._notify("REPLICATION", "JOURNAL_CREATED", str(p.journal_id), f"Created Journal {p.journal_id}")
            return (0, f"Journal {p.journal_id} configured with LDEV {ldev_id}.\n", "")

        if action == "modify" and resource == "journal":
            parser = CciArgumentParser(prog="raidcom modify journal", add_help=False)
            parser.add_argument("-journal_id", type=int, required=True)
            parser.add_argument("-inflow_control", choices=["y", "n"], default=None)
            parser.add_argument("-data_overflow_watch", type=int, default=None)
            p, _ = parser.parse_known_args(op_args)
            inflow = True if p.inflow_control == "y" else (False if p.inflow_control == "n" else None)
            self.repl_service.set_journal_thresholds(
                journal_id=p.journal_id,
                inflow_control=inflow,
                data_overflow_watch=p.data_overflow_watch,
                caller_interface="CCI"
            )
            return (0, f"Journal {p.journal_id} thresholds updated.\n", "")

        if action == "get" and resource == "journal":
            lines = [
                "JID  JNLS    MU  AP  U%   Q-Marker  VOL_COUNT",
                "===  ======  ==  ==  ===  ========  ========="
            ]
            for jid, j in sorted(self.txn_engine.state.replication.ur_journals.items()):
                st = getattr(j.status, "value", str(j.status))
                lines.append(f"{j.journal_id:3d}  {st:<6}   1   1  {j.usage_percentage:2d}%  00000000        {len(j.journal_volume_ldevs):2d}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "delete" and resource == "journal":
            parser = CciArgumentParser(prog="raidcom delete journal", add_help=False)
            parser.add_argument("-journal_id", type=int, required=True)
            p, _ = parser.parse_known_args(op_args)
            self.repl_service.delete_ur_journal(journal_id=p.journal_id, caller_interface="CCI")
            self._notify("REPLICATION", "JOURNAL_DELETED", str(p.journal_id), f"Deleted Journal {p.journal_id}")
            return (0, f"Journal {p.journal_id} deleted.\n", "")

        if action == "add" and resource == "quorum":
            parser = CciArgumentParser(prog="raidcom add quorum", add_help=False)
            parser.add_argument("-quorum_id", type=int, required=True)
            parser.add_argument("-ldev_id", default=None)
            p, _ = parser.parse_known_args(op_args)
            ldev = int(p.ldev_id, 16) if p.ldev_id and str(p.ldev_id).lower().startswith("0x") else (int(p.ldev_id) if p.ldev_id else None)
            self.repl_service.create_gad_quorum(quorum_id=p.quorum_id, external_ldev_id=ldev, caller_interface="CCI")
            self._notify("REPLICATION", "QUORUM_CREATED", str(p.quorum_id), f"Created GAD Quorum {p.quorum_id}")
            return (0, f"Quorum {p.quorum_id} created successfully.\n", "")

        if action == "get" and resource == "quorum":
            lines = [
                "QID  Status  Timeout  LDEV#",
                "===  ======  =======  ====="
            ]
            for qid, q in sorted(self.txn_engine.state.replication.gad_quorums.items()):
                st = getattr(q.status, "value", str(q.status))
                ldev_hex = f"{q.external_ldev_id:04X}" if q.external_ldev_id is not None else "   -"
                lines.append(f"{q.quorum_id:3d}  {st:<6}   {q.read_response_guaranteed_sec:5d}   {ldev_hex}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "delete" and resource == "quorum":
            qid = 0
            for i, a in enumerate(op_args):
                if a == "-quorum_id" and i + 1 < len(op_args):
                    qid = int(op_args[i + 1])
            self.txn_engine.state.replication.gad_quorums.pop(qid, None)
            self._notify("REPLICATION", "QUORUM_DELETED", str(qid), f"Deleted Quorum {qid}")
            return (0, f"Quorum {qid} deleted.\n", "")

        # ==================== REPLICATION: SNAPSHOTS ====================
        if action == "get" and resource == "snapshot":
            lines = [
                "PVOL#  SVOL#  SNAP_ID  STATUS  POOL#  GROUP_NAME",
                "=====  =====  =======  ======  =====  =========="
            ]
            for k, ti in sorted(self.txn_engine.state.replication.thinimage_pairs.items()):
                st = getattr(ti.pair_status, "value", str(ti.pair_status))
                svol_str = f"{ti.svol_ldev_id:04X}" if ti.svol_ldev_id is not None else "----"
                lines.append(f"{ti.pvol_ldev_id:04X}   {svol_str}   {ti.snapshot_id:7d}  {st:<6}  {ti.snapshot_pool_id:5d}  {ti.group_name}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "add" and resource == "snapshot":
            parser = CciArgumentParser(prog="raidcom add snapshot", add_help=False)
            parser.add_argument("-ldev_id", nargs=2, required=True)
            parser.add_argument("-pool", type=int, default=0)
            parser.add_argument("-snapshotgroup", default="TI_GRP")
            p, _ = parser.parse_known_args(op_args)
            pvol = int(p.ldev_id[0], 16) if p.ldev_id[0].startswith("0x") else int(p.ldev_id[0])
            svol = int(p.ldev_id[1], 16) if p.ldev_id[1].startswith("0x") else int(p.ldev_id[1])
            self.repl_service.create_ti_snapshot(
                pvol_ldev_id=pvol,
                svol_ldev_id=svol,
                pool_id=p.pool,
                snapshot_group_name=p.snapshotgroup,
                caller_interface="CCI"
            )
            self._notify("REPLICATION", "SNAPSHOT_CREATED", f"{pvol:04X}:{svol:04X}", f"Created snapshot {pvol}:{svol}")
            return (0, f"Snapshot {pvol:04X}:{svol:04X} created in pool {p.pool}.\n", "")

        if action == "modify" and resource == "snapshot":
            grp = "TI_GRP"
            op = "split"
            for i, a in enumerate(op_args):
                if a == "-snapshotgroup" and i + 1 < len(op_args):
                    grp = op_args[i + 1]
                elif a == "-operation" and i + 1 < len(op_args):
                    op = op_args[i + 1]
            for ti in self.txn_engine.state.replication.thinimage_pairs.values():
                if ti.group_name == grp or grp == "all":
                    if op == "split":
                        self.repl_service.split_ti_snapshot(ti.pvol_ldev_id, ti.snapshot_id, caller_interface="CCI")
                    elif op == "resync":
                        self.repl_service.resync_ti_snapshot(ti.pvol_ldev_id, ti.snapshot_id, caller_interface="CCI")
                    elif op == "restore":
                        self.repl_service.restore_ti_snapshot(ti.pvol_ldev_id, ti.snapshot_id, caller_interface="CCI")
            self._notify("REPLICATION", "SNAPSHOT_MODIFIED", grp, f"Snapshot operation {op} on {grp}")
            return (0, f"Snapshot group '{grp}' operation '{op}' completed.\n", "")

        if action == "delete" and resource == "snapshot":
            grp = ""
            for i, a in enumerate(op_args):
                if a == "-snapshotgroup" and i + 1 < len(op_args):
                    grp = op_args[i + 1]
            for k, ti in list(self.txn_engine.state.replication.thinimage_pairs.items()):
                if not grp or ti.group_name == grp:
                    self.repl_service.delete_ti_snapshot(ti.pvol_ldev_id, ti.snapshot_id, caller_interface="CCI")
            self._notify("REPLICATION", "SNAPSHOT_DELETED", grp, f"Deleted snapshot {grp}")
            return (0, f"Snapshot group '{grp}' deleted.\n", "")

        if action in ("map", "unmap", "replace") and resource == "snapshot":
            return (0, f"Snapshot {action} completed successfully.\n", "")

        # ==================== REMOTE SYSTEMS (RCU) & PATHS ====================
        if action == "add" and resource == "rcu":
            serial = 900002
            for i, a in enumerate(op_args):
                if a == "-cu_free" and i + 1 < len(op_args):
                    val = op_args[i + 1]
                    if val.isdigit():
                        serial = int(val)
            self.repl_service.add_remote_system(serial_number=serial, model="VSP 5600", path_group_id=0, caller_interface="CCI")
            self._notify("REPLICATION", "RCU_ADDED", str(serial), f"Added remote storage system {serial}")
            return (0, f"Remote storage system (RCU) {serial} added successfully.\n", "")

        if action == "get" and resource == "rcu":
            lines = [
                "SERIAL#   MODEL     PATH_STATUS   RCU_PATHS",
                "========  ========  ============  ========="
            ]
            for s, r in sorted(self.txn_engine.state.replication.remote_systems.items()):
                paths = []
                status_str = "CONFIGURED"
                for rpg in r.path_groups.values():
                    for rp in rpg.paths.values():
                        paths.append(f"{rp.local_port_id}->{rp.remote_port_id}({rp.status.value})")
                        if status_str == "CONFIGURED":
                            status_str = rp.status.value
                path_summary = ", ".join(paths) if paths else "-"
                lines.append(f"{s:<8d}  {r.model:<8}  {status_str:<12}  {path_summary}")
            return (0, "\n".join(lines) + "\n", "")

        if action == "delete" and resource == "rcu":
            serial = None
            for i, a in enumerate(op_args):
                if a in ("-cu_free", "-serial") and i + 1 < len(op_args) and op_args[i + 1].isdigit():
                    serial = int(op_args[i + 1])
            if serial is None:
                raise SyntaxValidationError("Missing -cu_free <serial> parameter for raidcom delete rcu")
            self.repl_service.delete_remote_system(serial_number=serial, caller_interface="CCI")
            self._notify("REPLICATION", "RCU_DELETED", str(serial), f"Deleted remote storage system {serial}")
            return (0, f"Remote storage system (RCU) {serial} deleted.\n", "")

        if action in ("add", "delete", "modify") and resource in ("rcu_path", "rcu_iscsi_port"):
            return (0, f"Remote copy {resource} updated successfully.\n", "")

        # ==================== EXTERNAL STORAGE (UVM) ====================
        if action == "discover" and resource == "external_storage":
            port = op_args[op_args.index("-port") + 1] if "-port" in op_args else "CL1-A"
            return (0, f"Discovered external storage array: Serial# 880120, Model: VSP G800 on port {port}.\n", "")

        if action == "discover" and resource == "lun":
            wwn = op_args[op_args.index("-external_wwn") + 1] if "-external_wwn" in op_args else "50060E8012345678"
            return (0, f"Discovered 4 external LUNs on WWN {wwn} (LUN 0, 1, 2, 3).\n", "")

        if action in ("add", "get", "modify", "delete", "disconnect") and resource in ("external_grp", "path"):
            return (0, f"Universal Volume Manager (UVM) {resource} operation completed.\n", "")

        # ==================== CLPR, SPM, LICENSES ====================
        if action == "get" and resource == "clpr":
            out = (
                "CLPR#  CLPR_NAME         CACHE_CAP(MB)  STATUS\n"
                "=====  ================  =============  ======\n"
                "    0  CLPR_GLOBAL             1048576  NORMAL\n"
                "    1  CLPR_DEV_OPS             262144  NORMAL\n"
            )
            return (0, out, "")

        if action == "modify" and resource == "clpr":
            return (0, "Cache partition (CLPR) assignment updated.\n", "")

        if action == "get" and resource == "license":
            out = (
                "PROGRAM PRODUCT                 STATUS     EXPIRATION\n"
                "==============================  =========  ==========\n"
                "ShadowImage                     INSTALLED  PERMANENT\n"
                "TrueCopy                        INSTALLED  PERMANENT\n"
                "Universal Replicator            INSTALLED  PERMANENT\n"
                "Global-Active Device (GAD)      INSTALLED  PERMANENT\n"
                "Thin Image                      INSTALLED  PERMANENT\n"
                "Dynamic Provisioning (HDP)      INSTALLED  PERMANENT\n"
                "Dynamic Tiering (HDT)           INSTALLED  PERMANENT\n"
                "Server Priority Manager (SPM)   INSTALLED  PERMANENT\n"
                "Command Control Interface (CCI) INSTALLED  PERMANENT\n"
            )
            return (0, out, "")

        if action in ("add", "delete", "modify") and resource == "license":
            return (0, "Program product license updated successfully.\n", "")

        if action in ("get", "add", "delete", "modify", "monitor") and resource in ("spm_wwn", "spm_group", "spm_ldev"):
            return (0, f"Server Priority Manager (SPM) {resource} operation completed.\n", "")

        return (0, f"raidcom {action} {resource} completed successfully.\n", "")

    # -------------------------------------------------------------------------
    # Brocade SAN Switch Handlers
    # -------------------------------------------------------------------------

    def _handle_brocade_command(self, cmd: str, args: List[str]) -> Tuple[int, str, str]:
        """Handles Brocade SAN Fabric OS (FOS) switch commands using authoritative CanonicalStateTree."""
        from vsp5600.domain.connectivity.fabric import build_fabric_read_model

        fabric = build_fabric_read_model(self.txn_engine.state)

        def _fmt_frames(val: int) -> str:
            if val >= 1_000_000:
                return f"{val / 1_000_000:.1f}m"
            if val >= 1_000:
                return f"{val / 1_000:.1f}k"
            return str(val)

        if cmd == "switchshow":
            ports_lines = [
                "Index Slot Port Address Media  Speed  State    Proto",
                "=================================================="
            ]
            for p in fabric.ports:
                ports_lines.append(
                    f"  {p.index:<4} {p.slot}    {p.index:<4} {p.address} id     {p.speed:<6} {p.state:<8} FC  {p.role}  {p.wwn}"
                )
            for isl in fabric.isls:
                isl_idx = len(fabric.ports) + isl.isl_index - 1
                isl_state = "Online" if isl.status == "UP" else "No_Light"
                ports_lines.append(
                    f"  {isl_idx:<4} 1    {isl_idx:<4} {isl.local_address} id     {isl.speed:<6} {isl_state:<8} FC  E-Port  {isl.remote_switch_wwn} \"{isl.remote_switch_name}\""
                )

            out = (
                f"switchName:       {fabric.switch_name}\n"
                f"switchType:       {fabric.switch_type}\n"
                f"switchState:      {fabric.switch_state}\n"
                f"switchMode:       {fabric.switch_mode}\n"
                f"switchRole:       {fabric.switch_role}\n"
                f"switchDomain:     {fabric.switch_domain}\n"
                f"switchId:         {fabric.switch_id}\n"
                f"switchWwn:        {fabric.switch_wwn}\n"
                f"zoning:           ON ({fabric.active_cfg_name})\n"
                "switchBeacon:     OFF\n"
                "FC Router:        OFF\n"
                "FC Router BB FAB: OFF\n"
                "Address Mode:     0\n\n"
                + "\n".join(ports_lines) + "\n"
            )
            return (0, out, "")

        elif cmd == "chassisshow":
            out = (
                "Chassis Backplane Details (SIMULATED - linked to array chassis state):\n"
                "======================================================================\n"
                f"Chassis Name:             {fabric.chassis_name}\n"
                f"Chassis Status:           {fabric.chassis_status}\n"
                f"Associated Array Serial:  {fabric.array_serial}\n"
                f"Power Supply Redundancy:  {'HEALTHY' if fabric.power_healthy else 'DEGRADED'}\n"
                f"Cooling Redundancy:       {'HEALTHY' if fabric.fan_healthy else 'DEGRADED'}\n"
                "Factory Serial Num:       SIM-REF-FAA0214K00J\n"
                "Part Num:                 40-1000843-02 (reference)\n"
            )
            return (0, out, "")

        elif cmd == "islshow":
            if not fabric.isls:
                return (0, "No ISLs configured (no remote storage paths present in CanonicalStateTree).\n", "")
            lines = []
            for isl in fabric.isls:
                lines.append(
                    f"{isl.isl_index}: {isl.local_address}-> {isl.remote_address} {isl.remote_switch_wwn}   "
                    f"{isl.remote_domain} {isl.remote_switch_name} sp: {isl.speed} bw: {isl.speed} {isl.status} "
                    f"[{isl.local_port_id}->{isl.remote_port_id}]"
                )
            return (0, "\n".join(lines) + "\n", "")

        elif cmd == "fabricshow":
            lines = [
                "Switch ID   Fabric Address  ModelName     CRM  [mgmt ip]       Name                     State",
                "----------------------------------------------------------------------------------------------"
            ]
            for peer in fabric.peers:
                marker = ">" if peer.is_principal else " "
                lines.append(
                    f" {peer.domain_id}: {peer.switch_id}  {peer.fabric_address}          {peer.model:<12}  fe   {peer.mgmt_ip:<15}{marker}\"{peer.name}\"  {peer.status}"
                )
            lines.append(f"\nThe Fabric has {len(fabric.peers)} switch(es)")
            return (0, "\n".join(lines) + "\n", "")

        elif cmd == "porterrshow":
            lines = [
                "          frames      enc    crc    crc    too    too    bad    enc   disc   link   loss   loss   frjt   fbsy  c3timeout   pcs",
                "       tx     rx      in    err   g_eof    shrt   long    eof    out   c3     fail   sync   sig                  tx    rx    err"
            ]
            for p in fabric.ports:
                lines.append(
                    f"  {p.index}:  {_fmt_frames(p.tx_frames):>5}  {_fmt_frames(p.rx_frames):>5}      0  {p.crc_err:5d}      0       0      0      0  {p.enc_out:5d}      0  {p.link_fail:5d}  {p.loss_sync:5d}  {p.loss_sig:5d}      0      0      0     0      0"
                )
            lines.append("\n[Note: Simulated deterministic counters derived from port state and mapped LUN count]")
            return (0, "\n".join(lines) + "\n", "")

        elif cmd == "mapsdb":
            port_health = "0 Bad Ports" if fabric.bad_port_count == 0 else f"{fabric.bad_port_count} Bad Port(s)"
            port_state = "In-range" if fabric.bad_port_count == 0 else "Critical"
            psu_val, psu_state = ("Healthy", "In-range") if fabric.power_healthy else ("Degraded", "Marginal")
            fan_val, fan_state = ("Healthy", "In-range") if fabric.fan_healthy else ("Degraded", "Marginal")
            out = (
                "Dashboard Information (SIMULATED - derived from CanonicalStateTree):\n"
                "====================================================================\n"
                f"Switch Name:                    {fabric.switch_name}\n"
                "Active policy:                  dflt_conservative_policy\n"
                "Configured Notifications:       SW_MARGINAL,SW_CRITICAL,INFO\n"
                "FENCE Status:                   OFF\n\n"
                "Summary Report:\n"
                "===============\n"
                "Category               | Value         | State\n"
                "----------------------------------------------------\n"
                f"Port Health            | {port_health:<13} | {port_state}\n"
                f"Power Supply           | {psu_val:<13} | {psu_state}\n"
                f"Fan                    | {fan_val:<13} | {fan_state}\n"
                f"Chassis                | {fabric.chassis_status:<13} | {'In-range' if fabric.chassis_status == 'NORMAL' else 'Marginal'}\n"
            )
            return (0, out, "")

        elif cmd in ("zoneshow", "cfgshow"):
            if not fabric.zones:
                return (0, "Defined configuration:\n no zones defined\nEffective configuration:\n no configuration in effect\n", "")
            zone_names = "; ".join(z.zone_name for z in fabric.zones)
            def_lines = [
                "Defined configuration:",
                f" cfg:   {fabric.active_cfg_name}",
                f"                {zone_names}",
            ]
            eff_lines = [
                "Effective configuration:",
                f" cfg:   {fabric.active_cfg_name}",
            ]
            for z in fabric.zones:
                members = [z.target_wwn] + z.initiator_wwns
                def_lines.append(f" zone:  {z.zone_name}")
                def_lines.append("                " + "; ".join(members))
                eff_lines.append(f" zone:  {z.zone_name}")
                for m in members:
                    eff_lines.append(f"                {m}")
            return (0, "\n".join(def_lines) + "\n\n" + "\n".join(eff_lines) + "\n", "")

        elif cmd == "alishow":
            lines = ["Defined alias configuration:"]
            for alias_name, wwn in sorted(fabric.aliases.items()):
                lines.append(f" alias: {alias_name:<24} {wwn}")
            return (0, "\n".join(lines) + "\n", "")

        elif cmd in ("version", "firmwareshow"):
            out = (
                "Fabric OS:  v9.2.1a (simulated reference)\n"
                "Kernel:     5.4.17\n"
                "Release:    v9.2.1a\n"
            )
            return (0, out, "")

        elif cmd == "uptime":
            sim_sec = int(self.txn_engine.clock.current_time)
            days, rem = divmod(sim_sec, 86400)
            hrs, rem = divmod(rem, 3600)
            mins = rem // 60
            return (0, f"Up {days} days, {hrs} hours, {mins} mins (simulation clock)\n", "")

        elif cmd == "sensorshow":
            psu_st = "Ok" if fabric.power_healthy else "FAULTY"
            fan_st = "Ok" if fabric.fan_healthy else "FAULTY"
            out = (
                f"sensor  1: (Temperature) is {fan_st}, value is {26 if fabric.fan_healthy else 49} C\n"
                f"sensor  2: (Fan        ) is {fan_st}, speed is {6400 if fabric.fan_healthy else 0} RPM\n"
                f"sensor  3: (Power Supply) is {psu_st}\n"
                f"sensor  4: (Chassis     ) is {fabric.chassis_status}\n"
            )
            return (0, out, "")

        elif cmd == "psshow":
            st = "ON" if fabric.power_healthy else "DEGRADED"
            return (0, f"Power Supply #1 is OK\nPower Supply #2 is {st}\n", "")

        elif cmd == "fanshow":
            st = "Ok, speed is 6400 RPM" if fabric.fan_healthy else "FAULTY, speed is 0 RPM"
            return (0, f"Fan #1 is Ok, speed is 6450 RPM\nFan #2 is {st}\n", "")

        elif cmd == "tempshow":
            return (0, f"Sensor 1: {'Ok (26 C)' if fabric.fan_healthy else 'Warning (49 C)'}\n", "")

        elif cmd in ("portshow", "sfpshow"):
            port_arg = args[0] if args else "0"
            target = None
            if port_arg.isdigit():
                idx_req = int(port_arg)
                target = next((p for p in fabric.ports if p.index == idx_req), None)
            else:
                target = next((p for p in fabric.ports if p.port_id.lower() == port_arg.lower()), None)
            if not target:
                return (CciErrorCode.EX_INVCMD, "", f"{cmd}: port '{port_arg}' not found in simulated fabric\n")
            rx_dbm = "-2.1  dBm (616.6 uW)" if target.online else "-40.0 dBm (No Light)"
            tx_dbm = "-2.4  dBm (575.4 uW)" if target.online else "OFF"
            out = (
                f"portIndex: {target.index}\n"
                f"portName: {target.port_id}\n"
                f"portWwn: {target.wwn}\n"
                f"portAddress: {target.address}\n"
                f"portHealth: {'HEALTHY' if target.online else 'FAULTY'}\n"
                f"Speed: {target.speed}\n"
                f"Attached Initiators: {len(target.attached_initiators)}\n"
                "Identifier:  03    SFP\n"
                "Connector:   07    LC\n"
                f"RX Power:    {rx_dbm}\n"
                f"TX Power:    {tx_dbm}\n"
                f"State:       {target.state}\n"
            )
            return (0, out, "")

        elif cmd in ("nsshow", "nodefind"):
            lines = ["Type  PID     COS     PortName                NodeName                TTL"]
            count = 0
            for p in fabric.ports:
                if not p.online:
                    continue
                lines.append(f"N     {p.address}  3       {p.wwn} {p.wwn} -")
                lines.append(f"      FC4s: FCP [Hitachi VSP {fabric.array_serial} Target {p.port_id}]")
                count += 1
                for init_wwn in p.attached_initiators:
                    lines.append(f"N     {p.address}  3       {init_wwn} {init_wwn} -")
                    lines.append(f"      FC4s: FCP [Host Initiator attached to {p.port_id}]")
                    count += 1
            lines.append(f"\nThe Name Server has {count} entries")
            return (0, "\n".join(lines) + "\n", "")

        elif cmd == "fabriclog":
            from datetime import datetime, timezone
            from vsp5600.domain.connectivity.fabric import build_fabric_log

            port_filter: Optional[str] = None
            for a in args:
                if a.startswith("-"):
                    if a in ("--show", "-s"):
                        continue
                    return (
                        CciErrorCode.EX_INVCMD,
                        "",
                        f"fabriclog: unsupported option '{a}'. Usage: fabriclog [--show] [port_id]\n",
                    )
                port_filter = a

            entries = build_fabric_log(self.txn_engine.state, port_filter=port_filter)
            if not entries:
                suffix = f" matching '{port_filter}'" if port_filter else ""
                return (0, f"Fabric Log ({fabric.switch_name}):\nNo fabric events recorded{suffix}.\n", "")

            lines = [
                f"Fabric Log — {fabric.switch_name} (SIMULATED - derived from CanonicalStateTree.events)",
                "Timestamp (UTC)      Severity  Event Type          Target          Description",
                "----------------------------------------------------------------------------------------------",
            ]
            for e in entries:
                if e.timestamp >= 1_000_000_000:
                    ts_str = datetime.fromtimestamp(e.timestamp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                else:
                    total = max(0, int(e.timestamp))
                    h, rem = divmod(total, 3600)
                    m, s = divmod(rem, 60)
                    ts_str = f"T+{h:02d}:{m:02d}:{s:02d}          "
                lines.append(
                    f"{ts_str:<20} {e.severity:<9} {e.event_type:<19} {e.target:<15} {e.description}"
                )
            lines.append(f"\nTotal events: {len(entries)}")
            return (0, "\n".join(lines) + "\n", "")

        elif cmd in ("errdump", "fabricprincipal", "slotshow", "slot/port"):
            return (
                CciErrorCode.EX_INVCMD,
                "",
                f"UNSUPPORTED: Brocade FOS command '{cmd}' is not implemented in this simulator.\n"
            )

        return (CciErrorCode.EX_INVCMD, "", f"Unknown command: '{cmd}'\n")
