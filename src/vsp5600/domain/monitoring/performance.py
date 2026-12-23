"""Deterministic Performance Simulation Engine for Hitachi VSP 5600 Simulator.

Computes reproducible, workload- and fault-responsive storage metrics derived
strictly from CanonicalStateTree and SimulationClock.

IMPORTANT:
- Metrics are deterministic simulator estimates for training and diagnostics.
- They do NOT represent physical VSP 5600 hardware benchmark figures.
- Zero randomness is used: identical state + workload + clock yields identical output.
"""

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Deque, Dict, List, Optional

from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.storage.models import ParityGroupStatus, PoolStatus


class WorkloadProfile(str, Enum):
    IDLE = "IDLE"
    READ_HEAVY = "READ_HEAVY"
    WRITE_HEAVY = "WRITE_HEAVY"
    MIXED = "MIXED"
    HIGH_QUEUE = "HIGH_QUEUE"


PROFILE_DEFAULTS: Dict[WorkloadProfile, Dict[str, Any]] = {
    WorkloadProfile.IDLE: {
        "base_iops_per_lun": 120.0,
        "read_ratio": 0.65,
        "block_size_kb": 16.0,
        "queue_depth": 1,
        "description": "Idle baseline background housekeeping workload",
    },
    WorkloadProfile.READ_HEAVY: {
        "base_iops_per_lun": 4200.0,
        "read_ratio": 0.85,
        "block_size_kb": 32.0,
        "queue_depth": 16,
        "description": "OLAP / reporting read-dominant workload (85% read, 32 KiB)",
    },
    WorkloadProfile.WRITE_HEAVY: {
        "base_iops_per_lun": 3600.0,
        "read_ratio": 0.25,
        "block_size_kb": 16.0,
        "queue_depth": 16,
        "description": "Logging / ingest write-dominant workload (75% write, 16 KiB)",
    },
    WorkloadProfile.MIXED: {
        "base_iops_per_lun": 3200.0,
        "read_ratio": 0.60,
        "block_size_kb": 16.0,
        "queue_depth": 12,
        "description": "Balanced OLTP mixed workload (60% read / 40% write, 16 KiB)",
    },
    WorkloadProfile.HIGH_QUEUE: {
        "base_iops_per_lun": 6200.0,
        "read_ratio": 0.55,
        "block_size_kb": 64.0,
        "queue_depth": 64,
        "description": "High-concurrency queue saturation workload (QD 64, 64 KiB)",
    },
}


@dataclass
class WorkloadConfig:
    profile: WorkloadProfile = WorkloadProfile.MIXED
    read_ratio: float = 0.60
    block_size_kb: float = 16.0
    queue_depth: int = 12
    base_iops_per_lun: float = 3200.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile": self.profile.value,
            "read_ratio": round(self.read_ratio, 4),
            "block_size_kb": round(self.block_size_kb, 2),
            "queue_depth": int(self.queue_depth),
            "base_iops_per_lun": round(self.base_iops_per_lun, 2),
            "description": PROFILE_DEFAULTS.get(self.profile, {}).get("description", "Custom workload"),
        }


@dataclass
class PerformanceSample:
    simulation_time: float
    workload_profile: str
    read_iops: float
    write_iops: float
    total_iops: float
    read_throughput_mbps: float
    write_throughput_mbps: float
    total_throughput_mbps: float
    avg_latency_ms: float
    cache_utilization_pct: float
    pool_utilization_pct: float
    active_queue_depth: int
    online_ports: int
    mapped_luns: int
    degradation_factors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "simulation_time": self.simulation_time,
            "workload_profile": self.workload_profile,
            "read_iops": self.read_iops,
            "write_iops": self.write_iops,
            "total_iops": self.total_iops,
            "read_throughput_mbps": self.read_throughput_mbps,
            "write_throughput_mbps": self.write_throughput_mbps,
            "total_throughput_mbps": self.total_throughput_mbps,
            "avg_latency_ms": self.avg_latency_ms,
            "cache_utilization_pct": self.cache_utilization_pct,
            "pool_utilization_pct": self.pool_utilization_pct,
            "active_queue_depth": self.active_queue_depth,
            "online_ports": self.online_ports,
            "mapped_luns": self.mapped_luns,
            "degradation_factors": list(self.degradation_factors),
        }


class PerformanceSimulationEngine:
    """Deterministic, bounded time-series performance model backed by CanonicalStateTree."""

    MAX_HISTORY_POINTS = 240

    def __init__(self, state: CanonicalStateTree, max_history: int = MAX_HISTORY_POINTS):
        self.state = state
        self.max_history = max_history
        self.workload = WorkloadConfig()
        self.history: Deque[PerformanceSample] = deque(maxlen=max_history)

    def set_workload(
        self,
        profile: WorkloadProfile,
        read_ratio: Optional[float] = None,
        block_size_kb: Optional[float] = None,
        queue_depth: Optional[int] = None,
        base_iops_per_lun: Optional[float] = None,
    ) -> WorkloadConfig:
        defaults = PROFILE_DEFAULTS[profile]
        rr = defaults["read_ratio"] if read_ratio is None else max(0.0, min(1.0, float(read_ratio)))
        bs = defaults["block_size_kb"] if block_size_kb is None else max(4.0, min(1024.0, float(block_size_kb)))
        qd = defaults["queue_depth"] if queue_depth is None else max(1, min(256, int(queue_depth)))
        iops = defaults["base_iops_per_lun"] if base_iops_per_lun is None else max(0.0, float(base_iops_per_lun))
        self.workload = WorkloadConfig(
            profile=profile,
            read_ratio=rr,
            block_size_kb=bs,
            queue_depth=qd,
            base_iops_per_lun=iops,
        )
        return self.workload

    def compute_sample(self, simulation_time: float) -> PerformanceSample:
        """Pure deterministic computation of current performance metrics."""
        state = self.state
        cfg = self.workload
        degradations: List[str] = []

        # Connectivity / port capacity
        ports = list(state.connectivity.ports.values())
        total_ports = len(ports)
        online_ports = sum(
            1 for p in ports if getattr(p.state, "value", str(p.state)).upper() in ("NORMAL", "ONLINE")
        )
        mapped_luns = sum(len(hg.lun_mappings) for hg in state.connectivity.host_groups.values())
        # Unique mapped LDEVs (at least 1 active unit only if ports online & LDEVs exist)
        effective_luns = max(1, min(mapped_luns, 64)) if mapped_luns > 0 else (1 if state.storage.ldevs else 0)

        # Pool utilization from authoritative state
        total_pool_cap = sum(p.total_capacity_bytes for p in state.storage.pools.values())
        used_pool_cap = sum(p.used_capacity_bytes for p in state.storage.pools.values())
        pool_util_pct = round((used_pool_cap / total_pool_cap) * 100.0, 2) if total_pool_cap > 0 else 0.0

        # Hardware / fault multipliers
        throughput_factor = 1.0
        latency_ms = 0.28  # Base NVMe controller round-trip (simulated)

        if online_ports == 0 or effective_luns == 0:
            throughput_factor = 0.0
            degradations.append("No online front-end ports available (host I/O halted)" if online_ports == 0 else "No logical devices present")
        elif total_ports > 0 and online_ports < total_ports:
            ratio = online_ports / total_ports
            throughput_factor *= max(0.35, ratio)
            latency_ms += (1.0 - ratio) * 0.65
            degradations.append(f"{total_ports - online_ports} front-end port(s) offline ({online_ports}/{total_ports} online)")

        # Controller nodes
        nodes = list(state.hardware.nodes.values())
        total_nodes = len(nodes)
        healthy_nodes = sum(1 for n in nodes if n.status == HardwareStatus.NORMAL)
        if total_nodes > 0 and healthy_nodes == 0:
            throughput_factor = 0.0
            degradations.append("All controller nodes unavailable")
        elif total_nodes > 0 and healthy_nodes < total_nodes:
            node_ratio = healthy_nodes / total_nodes
            throughput_factor *= max(0.5, node_ratio)
            latency_ms *= 1.45
            degradations.append(f"{total_nodes - healthy_nodes} controller node(s) degraded/blocked")

        # Parity groups & drives
        pg_list = list(state.storage.parity_groups.values())
        degraded_pgs = sum(1 for pg in pg_list if pg.status == ParityGroupStatus.DEGRADED)
        blocked_pgs = sum(1 for pg in pg_list if pg.status == ParityGroupStatus.BLOCKED)
        if degraded_pgs > 0:
            throughput_factor *= 0.80
            latency_ms *= 1.35
            degradations.append(f"{degraded_pgs} parity group(s) DEGRADED (rebuild/parity overhead)")
        if blocked_pgs > 0:
            throughput_factor *= 0.45
            latency_ms *= 2.10
            degradations.append(f"{blocked_pgs} parity group(s) BLOCKED")

        # Depleted pool penalty
        depleted_pools = sum(1 for p in state.storage.pools.values() if p.status == PoolStatus.DEPLETED)
        if depleted_pools > 0:
            throughput_factor *= 0.65
            latency_ms *= 1.80
            degradations.append(f"{depleted_pools} storage pool(s) DEPLETED")

        # Synchronous TrueCopy write overhead
        active_tc = sum(
            1 for p in state.replication.truecopy_pairs.values() if p.pair_status == TcPairStatus.PAIR
        )
        write_ratio = cfg.read_ratio
        if active_tc > 0 and (1.0 - write_ratio) > 0:
            tc_penalty = min(1.5, 0.35 * active_tc) * (1.0 - write_ratio)
            latency_ms += tc_penalty
            degradations.append(f"{active_tc} synchronous TrueCopy pair(s) adding remote write RTT")

        # Deterministic queue scaling curve (diminishing returns as QD climbs)
        qd = cfg.queue_depth
        queue_scaling = 1.0 + (min(qd, 64) - 1) * 0.015
        if qd > 16:
            latency_ms += ((qd - 16) / 16.0) * 0.55

        # Gentle deterministic wave from simulation_time so charts reflect clock steps without randomness
        # Zero amplitude during IDLE so IDLE stays flat and predictable
        time_wave = 1.0 if cfg.profile == WorkloadProfile.IDLE else (1.0 + 0.03 * (((int(simulation_time) // 5) % 5) - 2) / 2.0)

        # Compute final IOPS & throughput
        raw_total_iops = cfg.base_iops_per_lun * min(effective_luns, 8) * (queue_scaling / 1.165) * time_wave
        total_iops = round(max(0.0, raw_total_iops * throughput_factor), 1)
        read_iops = round(total_iops * cfg.read_ratio, 1)
        write_iops = round(total_iops - read_iops, 1)

        # Throughput in MB/s (binary MiB/s approximation: IOPS * block_size_kb / 1024)
        read_mbps = round((read_iops * cfg.block_size_kb) / 1024.0, 2)
        write_mbps = round((write_iops * cfg.block_size_kb) / 1024.0, 2)
        total_mbps = round(read_mbps + write_mbps, 2)

        # Cache utilization driven by write pressure, queue depth, and capacity
        write_pressure = (1.0 - cfg.read_ratio) * 42.0
        load_pressure = min(40.0, (total_iops / 1200.0)) if total_iops > 0 else 2.0
        cache_util = round(max(0.0, min(98.0, 8.0 + write_pressure * (0.3 if cfg.profile == WorkloadProfile.IDLE else 1.0) + load_pressure)), 1)
        if online_ports == 0:
            cache_util = round(min(cache_util, 12.0), 1)

        # Latency scales slightly with write ratio
        avg_latency = round(latency_ms + (1.0 - cfg.read_ratio) * 0.12, 3) if total_iops > 0 else 0.0

        return PerformanceSample(
            simulation_time=float(simulation_time),
            workload_profile=cfg.profile.value,
            read_iops=read_iops,
            write_iops=write_iops,
            total_iops=total_iops,
            read_throughput_mbps=read_mbps,
            write_throughput_mbps=write_mbps,
            total_throughput_mbps=total_mbps,
            avg_latency_ms=avg_latency,
            cache_utilization_pct=cache_util,
            pool_utilization_pct=pool_util_pct,
            active_queue_depth=qd if total_iops > 0 else 0,
            online_ports=online_ports,
            mapped_luns=mapped_luns,
            degradation_factors=degradations,
        )

    def record_sample(self, simulation_time: float) -> PerformanceSample:
        sample = self.compute_sample(simulation_time)
        self.history.append(sample)
        return sample

    def get_snapshot(self, simulation_time: float) -> Dict[str, Any]:
        if not self.history:
            self.record_sample(simulation_time)
        latest = self.compute_sample(simulation_time)
        return {
            "classification": "SIMULATOR_MODEL_ESTIMATE",
            "disclaimer": "Deterministic simulation metrics driven by CanonicalStateTree state, workload profile, and faults. Not physical hardware benchmark accuracy.",
            "workload": self.workload.to_dict(),
            "current": latest.to_dict(),
            "history": [s.to_dict() for s in self.history],
            "history_capacity": self.max_history,
            "supported_profiles": [p.value for p in WorkloadProfile],
        }
