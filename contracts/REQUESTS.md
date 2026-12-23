# Backend Contract Requests & Dependencies (REQUESTS.md)

This document tracks all backend data dependencies or specialized hardware/telemetry properties where the backend read model does not yet provide explicit fields.
Per the system design rules, the frontend NEVER invents or hardcodes defaults for these items. Instead, the UI displays `NOT PROVIDED BY BACKEND` or uses documented generic fallbacks.

---

### REQUEST 1: High-Fidelity 3D CAD / GLTF Mesh Assets for NVMe Enclosures
- **REQUEST**: Specialized high-polygon GLTF asset models for VSP 5600 2U24 NVMe drive boxes and front bezel.
- **USED BY**: 3D Hardware Explorer (`/console/hardware`).
- **WHY NEEDED**: To render high-fidelity 3D chassis meshes with precise LED light pipes.
- **EXPECTED TYPE**: `string (URL or relative asset path)` in `HardwareComponent.details.mesh_url`.
- **SOURCE**: `trainee-ui.openapi.json` -> `HardwareComponent`.
- **FRONTEND BEHAVIOR**: Displays labeled `GENERIC COMPONENT` geometric box with status-colored LED shader; 2D hardware view remains authoritative.

---

### REQUEST 2: Per-Path IOPS & Real-Time Round-Trip Microsecond Latency Telemetry
- **REQUEST**: Fine-grained per-initiator LUN path IOPS, queue depth, and round-trip latency (RTT) metrics.
- **USED BY**: Host Simulator & LUN Path View (`/console/hosts`, `/console/paths`).
- **WHY NEEDED**: Visualizing active multipath load distribution across active/optimized vs active/non-optimized paths.
- **EXPECTED TYPE**: `object { iops: number, latency_us: number, queue_depth: number }` in `LogicalPath`.
- **SOURCE**: `trainee-ui.openapi.json` -> `HostSimulatorState`.
- **FRONTEND BEHAVIOR**: Displays `NOT PROVIDED BY BACKEND` for latency/IOPS metrics; renders authoritative path state (Active/Failed) and port binding.

---

### REQUEST 3: Detailed Fan RPM and Power Supply Real-Time Wattage Draw
- **REQUEST**: Real-time environmental telemetry: Fan Tachometer RPM and PSU AC input wattage / thermal BTU output.
- **USED BY**: Hardware Detail Panel & Monitoring Center (`/console/hardware`, `/console/monitoring`).
- **WHY NEEDED**: Deep environmental diagnostics during simulated power supply and cooling failure drills.
- **EXPECTED TYPE**: `object { fan_rpm: number, psu_watts: number, temp_celsius: number }`.
- **SOURCE**: `trainee-ui.openapi.json` -> `HardwareComponent`.
- **FRONTEND BEHAVIOR**: Displays `NOT PROVIDED BY BACKEND` for raw tachometer/wattage values; displays authoritative status badge (`NORMAL`, `WARNING`, `CRITICAL`).

---

### REQUEST 4: Remote Array Dynamic Round-Trip Time (RTT) Sampling
- **REQUEST**: Dynamically sampled millisecond ping RTT between VSP 5600 DKC and remote DKC across Fibre Channel links.
- **USED BY**: TrueCopy and Universal Replicator Remote Paths table (`/console/replication/truecopy`).
- **WHY NEEDED**: Monitoring remote link degradation prior to RIO MIH timeout.
- **EXPECTED TYPE**: `number (milliseconds)` in `RemotePath`.
- **SOURCE**: `array-rest.openapi.json` -> `RemoteMirrorCopyPairResponse`.
- **FRONTEND BEHAVIOR**: Displays `NOT PROVIDED BY BACKEND`; shows authoritative path state (`Normal`, `Failed`).
