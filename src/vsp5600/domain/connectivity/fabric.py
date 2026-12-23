"""Authoritative Simulated Brocade SAN Fabric Read Model.

Derives a single consistent fabric view strictly from CanonicalStateTree so
all Brocade Fabric OS (FOS) CLI commands agree on switch identity, port
inventory, link status, WWPNs, zoning, ISLs, name server entries, health
dashboard metrics, and deterministic error counters.

No separate mutable fabric state is introduced.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.replication.common.models import RemotePathStatus


def format_wwn_colon(raw_wwn: str, fallback: str = "0000000000000000") -> str:
    """Normalizes a WWN/WWPN hex string to lowercase colon-separated octets."""
    cleaned = (raw_wwn or fallback).replace(":", "").replace("-", "").strip().lower()
    if len(cleaned) < 16:
        cleaned = cleaned.ljust(16, "0")
    cleaned = cleaned[:16]
    return ":".join(cleaned[i:i + 2] for i in range(0, 16, 2))


@dataclass
class FabricPortView:
    index: int
    slot: int
    port_id: str
    address: str
    speed: str
    state: str          # "Online" or "Offline" or "No_Light"
    online: bool
    wwn: str
    role: str           # "F-Port" or "E-Port"
    attached_initiators: List[str] = field(default_factory=list)
    link_fail: int = 0
    loss_sync: int = 0
    loss_sig: int = 0
    enc_out: int = 0
    crc_err: int = 0
    tx_frames: int = 0
    rx_frames: int = 0


@dataclass
class FabricZoneView:
    zone_name: str
    port_id: str
    host_group_id: int
    host_group_name: str
    target_wwn: str
    initiator_wwns: List[str] = field(default_factory=list)


@dataclass
class FabricIslView:
    isl_index: int
    local_address: str
    remote_address: str
    remote_switch_wwn: str
    remote_domain: int
    remote_switch_name: str
    remote_serial: int
    local_port_id: str
    remote_port_id: str
    speed: str
    status: str         # "UP" or "DOWN"


@dataclass
class FabricSwitchPeer:
    domain_id: int
    switch_id: str
    fabric_address: str
    model: str
    mgmt_ip: str
    name: str
    is_principal: bool
    status: str


@dataclass
class FabricReadModel:
    switch_name: str
    switch_type: str
    switch_state: str
    switch_mode: str
    switch_role: str
    switch_domain: int
    switch_id: str
    switch_wwn: str
    active_cfg_name: str
    array_serial: int
    ports: List[FabricPortView]
    zones: List[FabricZoneView]
    isls: List[FabricIslView]
    peers: List[FabricSwitchPeer]
    aliases: Dict[str, str]
    bad_port_count: int
    power_healthy: bool
    fan_healthy: bool
    chassis_name: str
    chassis_status: str


def build_fabric_read_model(state: CanonicalStateTree) -> FabricReadModel:
    """Computes the consistent Brocade fabric read model directly from CanonicalStateTree."""
    serial = getattr(state.system, "serial_number", 900001)
    hw_ch = state.hardware.chassis
    power_healthy = bool(getattr(hw_ch, "power_redundancy", True))
    fan_healthy = bool(getattr(hw_ch, "cooling_redundancy", True))
    ch_status_raw = getattr(hw_ch.status, "value", str(hw_ch.status))

    # Build initiator map by port_id
    inits_by_port: Dict[str, List[str]] = {}
    zones: List[FabricZoneView] = []
    aliases: Dict[str, str] = {}

    # Track host nicknames for friendlier alias/NSS output
    init_to_host: Dict[str, str] = {}
    for h in state.host.hosts.values():
        for iid in h.initiator_ids:
            init_to_host[iid.replace(":", "").upper()] = h.name or h.host_id

    ports: List[FabricPortView] = []
    sorted_ports = sorted(state.connectivity.ports.items(), key=lambda kv: kv[0])

    for idx, (port_id, port) in enumerate(sorted_ports):
        raw_wwn = getattr(port, "wwn", "") or f"50060e80123456{idx:02x}"
        wwn_fmt = format_wwn_colon(raw_wwn)
        st_val = getattr(port.state, "value", str(port.state)).upper()
        online = st_val in ("NORMAL", "ONLINE")
        state_str = "Online" if online else "Offline"

        sp = getattr(port, "speed", "32G")
        speed_val = getattr(sp, "value", str(sp))
        speed_str = speed_val if "G" in str(speed_val) else f"{speed_val}G"

        # Count mapped LUNs to drive deterministic simulated frame counters (no randomness)
        mapped_luns = 0
        attached_inits: List[str] = []
        for hg in sorted(state.connectivity.host_groups.values(), key=lambda g: (g.port_id, g.host_group_id)):
            if hg.port_id == port_id:
                mapped_luns += len(hg.lun_mappings)
                for w in hg.registered_initiators:
                    wf = format_wwn_colon(w)
                    if wf not in attached_inits:
                        attached_inits.append(wf)

        tx_frames = (mapped_luns * 120000) + (len(attached_inits) * 45000) if online else 0
        rx_frames = (mapped_luns * 95000) + (len(attached_inits) * 52000) if online else 0

        # Deterministic error counters strictly reflect port health
        link_fail = 0 if online else 1
        loss_sig = 0 if online else 1
        loss_sync = 0 if online else 2
        enc_out = 0 if online else 3

        ports.append(FabricPortView(
            index=idx,
            slot=1,
            port_id=port_id,
            address=f"01{idx:02x}00",
            speed=speed_str,
            state=state_str,
            online=online,
            wwn=wwn_fmt,
            role="F-Port",
            attached_initiators=attached_inits,
            link_fail=link_fail,
            loss_sync=loss_sync,
            loss_sig=loss_sig,
            enc_out=enc_out,
            crc_err=0,
            tx_frames=tx_frames,
            rx_frames=rx_frames,
        ))
        aliases[f"VSP{serial}_{port_id.replace('-', '')}"] = wwn_fmt

    # Build zones from host groups with registered initiators
    for hg in sorted(state.connectivity.host_groups.values(), key=lambda g: (g.port_id, g.host_group_id)):
        if not hg.registered_initiators:
            continue
        target_port = state.connectivity.ports.get(hg.port_id)
        if not target_port:
            continue
        target_wwn = format_wwn_colon(target_port.wwn)
        init_list = [format_wwn_colon(w) for w in hg.registered_initiators]
        zone_name = f"Zone_{hg.port_id.replace('-', '')}_HG{hg.host_group_id}"
        zones.append(FabricZoneView(
            zone_name=zone_name,
            port_id=hg.port_id,
            host_group_id=hg.host_group_id,
            host_group_name=hg.name,
            target_wwn=target_wwn,
            initiator_wwns=init_list,
        ))
        for raw_w in hg.registered_initiators:
            norm = raw_w.replace(":", "").upper()
            hname = init_to_host.get(norm, f"INIT_{norm[-4:]}").replace(" ", "_")
            aliases[f"{hname}_{norm[-4:]}"] = format_wwn_colon(raw_w)

    # Build ISL & peer switch views from real remote systems and remote paths
    peers: List[FabricSwitchPeer] = [
        FabricSwitchPeer(
            domain_id=1,
            switch_id="fffc01",
            fabric_address="010000",
            model="G620",
            mgmt_ip="192.168.1.50",
            name="Brocade_G620_SAN_A",
            is_principal=True,
            status="Online",
        )
    ]
    isls: List[FabricIslView] = []
    isl_idx = 1
    next_domain = 2
    for rs_serial, rs in sorted(state.replication.remote_systems.items()):
        dom = next_domain
        next_domain += 1
        sw_name = f"Brocade_G620_RMT_{rs_serial}"
        sw_wwn = format_wwn_colon(f"1000c4f57c{rs_serial:06x}")
        any_up = False
        for pg_id, rpg in sorted(rs.path_groups.items()):
            for pid, rpath in sorted(rpg.paths.items()):
                local_port = state.connectivity.ports.get(rpath.local_port_id)
                local_port_ok = local_port is not None and getattr(local_port.state, "value", str(local_port.state)).upper() in ("NORMAL", "ONLINE")
                path_ok = rpath.status == RemotePathStatus.NORMAL and local_port_ok
                if path_ok:
                    any_up = True
                speed_val = getattr(local_port.speed, "value", "32G") if local_port else "32G"
                isls.append(FabricIslView(
                    isl_index=isl_idx,
                    local_address=f"01{len(ports) + isl_idx - 1:02x}00",
                    remote_address=f"{dom:02x}{isl_idx:02x}00",
                    remote_switch_wwn=sw_wwn,
                    remote_domain=dom,
                    remote_switch_name=sw_name,
                    remote_serial=rs_serial,
                    local_port_id=rpath.local_port_id,
                    remote_port_id=rpath.remote_port_id,
                    speed=str(speed_val),
                    status="UP" if path_ok else "DOWN",
                ))
                isl_idx += 1
        peers.append(FabricSwitchPeer(
            domain_id=dom,
            switch_id=f"fffc{dom:02x}",
            fabric_address=f"{dom:02x}0000",
            model="G620",
            mgmt_ip=f"192.168.1.{49 + dom}",
            name=sw_name,
            is_principal=False,
            status="Online" if (any_up or not rs.path_groups) else "Isolated/Degraded",
        ))

    bad_port_count = sum(1 for p in ports if not p.online)
    return FabricReadModel(
        switch_name="Brocade_G620_SAN_A",
        switch_type="162.1",
        switch_state="Online",
        switch_mode="Native",
        switch_role="Principal",
        switch_domain=1,
        switch_id="fffc01",
        switch_wwn="10:00:c4:f5:7c:12:34:56",
        active_cfg_name="Production_Fabric_Active",
        array_serial=serial,
        ports=ports,
        zones=zones,
        isls=isls,
        peers=peers,
        aliases=aliases,
        bad_port_count=bad_port_count,
        power_healthy=power_healthy,
        fan_healthy=fan_healthy,
        chassis_name=f"SAN_Switch_Chassis_{hw_ch.chassis_id}",
        chassis_status=ch_status_raw,
    )


@dataclass
class FabricLogEntry:
    """Single chronological event derived from CanonicalStateTree.events."""
    timestamp: float
    event_type: str
    target: str
    severity: str
    description: str


def build_fabric_log(state: CanonicalStateTree, port_filter: Optional[str] = None) -> List[FabricLogEntry]:
    """Derives Brocade fabric event history strictly from CanonicalStateTree.events.

    Does NOT fabricate historical events. Detects:
    - Port state changes, port up, and port down events
    - Port flapping (3+ state transitions on the same port within the event stream)
    - Switch/fabric connectivity changes (external path events, LUN path/HG changes, faults)
    """
    entries: List[FabricLogEntry] = []
    # Keep track of port state transitions to detect flapping deterministically
    port_transitions: Dict[str, List[float]] = {}
    flap_reported: Dict[str, int] = {}

    relevant_types = {
        "PORT_STATE_CHANGED",
        "connectivity.port_updated",
        "connectivity.path_changed",
        "connectivity.lun_mapped",
        "connectivity.lun_unmapped",
        "connectivity.host_group_created",
        "connectivity.host_group_deleted",
        "connectivity.initiator_registered",
        "INITIATOR_REGISTERED",
        "uvm.path_group_created",
        "uvm.path_disconnected",
        "uvm.path_reconnected",
        "uvm.path_deleted",
        "uvm.system_disconnected",
        "uvm.system_reconnected",
        "FAULT_ACTIVATED",
        "FAULT_CLEARED",
        "hardware.state_changed",
    }

    sorted_events = sorted(
        list(state.events),
        key=lambda ev: (
            float(ev.get("simulation_time") if ev.get("simulation_time") is not None else ev.get("timestamp") or 0.0),
            int(ev.get("event_sequence") or 0),
        ),
    )

    for ev in sorted_events:
        etype = str(ev.get("event_type") or "")
        if etype not in relevant_types:
            continue

        ts = float(ev.get("simulation_time") if ev.get("simulation_time") is not None else ev.get("timestamp") or 0.0)
        res_type = str(ev.get("resource_type") or "").upper()
        res_id = str(ev.get("resource_id") or ev.get("port_id") or ev.get("host_group") or "FABRIC")
        prev_st = str(ev.get("previous_state") or "").upper()
        new_st = str(ev.get("new_state") or "").upper()
        desc = str(ev.get("description") or "").strip()
        sev = str(ev.get("severity") or "INFO").upper()

        # Filter FAULT events to fabric/port/connectivity/hardware power/fan faults only
        if etype in ("FAULT_ACTIVATED", "FAULT_CLEARED") and res_type not in (
            "PORT", "REMOTE_PATH", "REMOTE_PATH_GROUP", "HOST_PATH", "POWER_SUPPLY", "FAN", "CHASSIS"
        ):
            continue

        if port_filter and port_filter.lower() not in res_id.lower() and port_filter.lower() not in desc.lower():
            continue

        # Classify port up / down / state change / flapping
        mapped_type = etype
        if etype == "PORT_STATE_CHANGED":
            port_id = str(ev.get("port_id") or res_id)
            if new_st in ("NORMAL", "ONLINE"):
                mapped_type = "PORT_UP"
                sev = "INFO"
                if not desc:
                    desc = f"Port {port_id} transitioned UP ({prev_st or 'UNKNOWN'} -> {new_st})"
            elif new_st in ("BLOCKED", "FAILED", "OFFLINE", "UNINSTALLED"):
                mapped_type = "PORT_DOWN"
                sev = "WARNING"
                if not desc:
                    desc = f"Port {port_id} transitioned DOWN ({prev_st or 'UNKNOWN'} -> {new_st})"
            else:
                mapped_type = "PORT_STATE_CHANGE"
                if not desc:
                    desc = f"Port {port_id} state changed to {new_st}"

            entries.append(FabricLogEntry(
                timestamp=ts,
                event_type=mapped_type,
                target=port_id,
                severity=sev,
                description=desc,
            ))

            hist = port_transitions.setdefault(port_id, [])
            hist.append(ts)
            # Detect flapping: 3 or more transitions on the same port (emit on every 3rd+ event burst)
            if len(hist) >= 3 and len(hist) > flap_reported.get(port_id, 0):
                flap_reported[port_id] = len(hist)
                entries.append(FabricLogEntry(
                    timestamp=ts,
                    event_type="PORT_FLAPPING",
                    target=port_id,
                    severity="CRITICAL",
                    description=f"Port flapping detected on {port_id} ({len(hist)} state transitions recorded)",
                ))
            continue

        if etype == "connectivity.path_changed":
            if "BLOCKED" in desc.upper() or "OFFLINE" in desc.upper() or "DOWN" in desc.upper():
                mapped_type = "PORT_DOWN"
            elif "NORMAL" in desc.upper() or "ONLINE" in desc.upper() or "UP" in desc.upper():
                mapped_type = "PORT_UP"
            else:
                mapped_type = "SWITCH_CONNECTIVITY"
        elif etype == "connectivity.port_updated":
            mapped_type = "PORT_CONFIG_CHANGE"
        elif etype in ("uvm.path_disconnected",):
            mapped_type = "EXT_PATH_DOWN"
        elif etype in ("uvm.path_reconnected",):
            mapped_type = "EXT_PATH_UP"
        elif etype in ("uvm.path_deleted",):
            mapped_type = "EXT_PATH_DELETE"
        elif etype in ("uvm.path_group_created",):
            mapped_type = "FABRIC_CONFIG"
        elif etype in ("uvm.system_disconnected", "uvm.system_reconnected"):
            mapped_type = "SWITCH_CONNECTIVITY"
        elif etype in ("connectivity.lun_mapped", "connectivity.lun_unmapped", "connectivity.host_group_created", "connectivity.host_group_deleted", "connectivity.initiator_registered", "INITIATOR_REGISTERED"):
            mapped_type = "FABRIC_CONFIG"
            if not desc:
                desc = f"{etype}: {res_id}"
        elif etype in ("FAULT_ACTIVATED", "FAULT_CLEARED"):
            mapped_type = "SWITCH_FAULT" if etype == "FAULT_ACTIVATED" else "SWITCH_RECOVERY"
        elif etype == "hardware.state_changed":
            mapped_type = "SWITCH_HARDWARE"

        entries.append(FabricLogEntry(
            timestamp=ts,
            event_type=mapped_type,
            target=res_id,
            severity=sev,
            description=desc or f"{etype} on {res_id}",
        ))

    return entries
