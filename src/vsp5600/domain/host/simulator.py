"""Host Visibility & Multi-path Discovery Engine.

Deterministically derives visible LUNs and aggregate multipath health states for any host
based on canonical connectivity, port states, host groups, and logical paths.
"""

from typing import Any, Dict, List, Optional

from vsp5600.domain.connectivity.models import (
    ConnectivityTopology,
    PathState,
    PortState,
)
from vsp5600.domain.host.models import (
    Host,
    HostEnvironment,
    HostVisibleDevice,
    LogicalPath,
    MultipathAggregateState,
)
from vsp5600.domain.storage.models import LdevStatus


class HostVisibilityEngine:
    """Calculates deterministic host-side device discovery from canonical state."""

    @staticmethod
    def discover_visible_devices(
        host_id: str,
        connectivity: ConnectivityTopology,
        storage: Any,
        host_env: HostEnvironment
    ) -> Dict[int, HostVisibleDevice]:
        """Discovers and aggregates all storage devices visible to the given host.
        
        Returns:
            Dict[lun_id, HostVisibleDevice] mapping host-visible LUN IDs to device descriptors.
        """
        if host_id not in host_env.hosts:
            return {}

        host = host_env.hosts[host_id]
        host_initiators = set(host.initiator_ids)

        # Map of (lun_id, ldev_id) -> List[LogicalPath]
        device_paths: Dict[int, List[LogicalPath]] = {}

        # 1. Traverse all ports and host groups to find matches for this host's initiators
        for hg_key, hg in connectivity.host_groups.items():
            port = connectivity.ports.get(hg.port_id)
            if not port:
                continue

            # Check if any initiator registered in this Host Group belongs to this host
            matched_initiators = set(hg.registered_initiators).intersection(host_initiators)
            if not matched_initiators:
                continue

            for init_id in matched_initiators:
                for lun_id, mapping in hg.lun_mappings.items():
                    ldev_id = mapping.ldev_id
                    ldev = storage.ldevs.get(ldev_id)
                    if not ldev or ldev.status == LdevStatus.BLK:
                        # Blocked or non-existent LDEVs cannot be discovered
                        continue

                    path_id = f"{host_id}:{hg.port_id}:{hg.host_group_id}:LUN{lun_id}:LDEV{ldev_id:04X}"
                    
                    # Determine logical path state based on port state and administrative path status
                    path_state = PathState.AVAILABLE
                    if port.state != PortState.NORMAL:
                        path_state = PathState.FAILED
                    elif path_id in host_env.paths:
                        path_state = host_env.paths[path_id].state

                    log_path = LogicalPath(
                        path_id=path_id,
                        host_id=host_id,
                        initiator_id=init_id,
                        port_id=hg.port_id,
                        host_group_id=hg.host_group_id,
                        ldev_id=ldev_id,
                        lun_id=lun_id,
                        state=path_state
                    )

                    if lun_id not in device_paths:
                        device_paths[lun_id] = []
                    device_paths[lun_id].append(log_path)

        # 2. Build aggregate HostVisibleDevice objects
        discovered_devices: Dict[int, HostVisibleDevice] = {}
        for lun_id, paths in device_paths.items():
            if not paths:
                continue
            first_path = paths[0]
            ldev = storage.ldevs[first_path.ldev_id]

            total_paths = len(paths)
            active_paths = sum(1 for p in paths if p.state == PathState.AVAILABLE)

            if active_paths == total_paths and total_paths > 0:
                mp_state = MultipathAggregateState.FULLY_AVAILABLE
            elif active_paths > 0:
                mp_state = MultipathAggregateState.DEGRADED
            else:
                mp_state = MultipathAggregateState.UNAVAILABLE

            dev = HostVisibleDevice(
                host_id=host_id,
                ldev_id=first_path.ldev_id,
                lun_id=lun_id,
                size_bytes=ldev.size_bytes,
                emulation_type=ldev.emulation_type,
                multipath_state=mp_state,
                total_path_count=total_paths,
                active_path_count=active_paths,
                paths=paths
            )
            discovered_devices[lun_id] = dev

        return discovered_devices

    @staticmethod
    def evaluate_wwn_login_status(
        port_id: str,
        host_group_id: int,
        initiator_wwn: str,
        connectivity: ConnectivityTopology,
        storage: Any,
        host_env: HostEnvironment,
    ) -> Dict[str, Any]:
        """Dynamically derives WWN login status strictly from port & path connectivity.

        A registered WWN is NOT automatically considered Logged In:
        - If the port is missing or not NORMAL (e.g., BLOCKED/FAILED/UNINSTALLED): Logged Out.
        - If there are no valid connected LUN paths on this Host Group/port: Logged Out.
        - If the host has all paths connected: Logged In (Full).
        - If partially available (some paths up, some down/failed): Logged In (Degraded).
        """
        norm_wwn = initiator_wwn.replace(":", "").replace("-", "").upper()
        port = connectivity.ports.get(port_id)
        hg = connectivity.host_groups.get(f"{port_id}:{host_group_id}")

        if not port or not hg:
            return {
                "wwn": initiator_wwn,
                "status": "Logged Out",
                "is_logged_in": False,
                "connectivity_state": "DISCONNECTED",
                "total_paths": 0,
                "connected_paths": 0,
                "reason": "Port or Host Group not found",
            }

        port_online = port.state == PortState.NORMAL

        # Count LUN paths belonging to this Host Group and check whether each is available
        total_paths = 0
        connected_paths = 0
        matched_host_id = None
        for h in host_env.hosts.values():
            if any(i.replace(":", "").replace("-", "").upper() == norm_wwn for i in h.initiator_ids):
                matched_host_id = h.host_id
                break

        for lun_id, mapping in hg.lun_mappings.items():
            total_paths += 1
            ldev = storage.ldevs.get(mapping.ldev_id)
            if not port_online or not ldev or ldev.status == LdevStatus.BLK:
                continue
            path_ok = True
            if matched_host_id:
                pid = f"{matched_host_id}:{port_id}:{host_group_id}:LUN{lun_id}:LDEV{mapping.ldev_id:04X}"
                if pid in host_env.paths and host_env.paths[pid].state != PathState.AVAILABLE:
                    path_ok = False
            if path_ok:
                connected_paths += 1

        if not port_online:
            return {
                "wwn": initiator_wwn,
                "status": "Logged Out",
                "is_logged_in": False,
                "connectivity_state": "PORT_OFFLINE",
                "total_paths": total_paths,
                "connected_paths": 0,
                "reason": f"Port {port_id} is {port.state.value}",
            }

        if total_paths == 0:
            return {
                "wwn": initiator_wwn,
                "status": "Logged Out",
                "is_logged_in": False,
                "connectivity_state": "NO_PATHS",
                "total_paths": 0,
                "connected_paths": 0,
                "reason": "No connected LUN paths on this Host Group",
            }

        if connected_paths == 0:
            return {
                "wwn": initiator_wwn,
                "status": "Logged Out",
                "is_logged_in": False,
                "connectivity_state": "PATHS_UNAVAILABLE",
                "total_paths": total_paths,
                "connected_paths": 0,
                "reason": "All mapped paths are unavailable or blocked",
            }

        if connected_paths < total_paths:
            return {
                "wwn": initiator_wwn,
                "status": "Logged In",
                "is_logged_in": True,
                "connectivity_state": "DEGRADED",
                "total_paths": total_paths,
                "connected_paths": connected_paths,
                "reason": f"Partially available ({connected_paths}/{total_paths} paths connected)",
            }

        return {
            "wwn": initiator_wwn,
            "status": "Logged In",
            "is_logged_in": True,
            "connectivity_state": "CONNECTED",
            "total_paths": total_paths,
            "connected_paths": connected_paths,
            "reason": f"All {connected_paths} path(s) connected on {port_id}",
        }

    @staticmethod
    def evaluate_wwn_across_fabric(
        initiator_wwn: str,
        connectivity: ConnectivityTopology,
        storage: Any,
        host_env: HostEnvironment,
    ) -> Dict[str, Any]:
        """Aggregates a WWN's login status across all Host Groups where it is registered."""
        norm_wwn = initiator_wwn.replace(":", "").replace("-", "").upper()
        total_paths = 0
        connected_paths = 0
        found_any_hg = False
        reasons: List[str] = []

        for hg in connectivity.host_groups.values():
            if any(w.replace(":", "").replace("-", "").upper() == norm_wwn for w in hg.registered_initiators):
                found_any_hg = True
                res = HostVisibilityEngine.evaluate_wwn_login_status(
                    hg.port_id, hg.host_group_id, initiator_wwn, connectivity, storage, host_env
                )
                total_paths += res["total_paths"]
                connected_paths += res["connected_paths"]
                reasons.append(f"{hg.port_id}:{hg.host_group_id} {res['status']}")

        if not found_any_hg:
            return {
                "wwn": initiator_wwn,
                "status": "Logged Out",
                "is_logged_in": False,
                "connectivity_state": "UNREGISTERED",
                "total_paths": 0,
                "connected_paths": 0,
                "reason": "WWN is not registered in any Host Group",
            }
        if connected_paths == 0:
            return {
                "wwn": initiator_wwn,
                "status": "Logged Out",
                "is_logged_in": False,
                "connectivity_state": "NO_PATHS" if total_paths == 0 else "PATHS_UNAVAILABLE",
                "total_paths": total_paths,
                "connected_paths": 0,
                "reason": "; ".join(reasons) or "No connected paths",
            }
        if connected_paths < total_paths:
            return {
                "wwn": initiator_wwn,
                "status": "Logged In",
                "is_logged_in": True,
                "connectivity_state": "DEGRADED",
                "total_paths": total_paths,
                "connected_paths": connected_paths,
                "reason": f"Degraded ({connected_paths}/{total_paths} connected)",
            }
        return {
            "wwn": initiator_wwn,
            "status": "Logged In",
            "is_logged_in": True,
            "connectivity_state": "CONNECTED",
            "total_paths": total_paths,
            "connected_paths": connected_paths,
            "reason": f"Connected ({connected_paths}/{total_paths} paths)",
        }
