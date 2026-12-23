# Final Known Limitations — Hitachi VSP 5600 Simulator

These limitations are intentionally documented so trainees, instructors, and operators never mistake simulated educational behavior for physical Hitachi VSP 5600 hardware or production-grade multi-tenant infrastructure.

## 1. Hardware & Firmware Modeling Limits
- **No Universal Firmware Baseline (`GAP-001`):** Official documentation confirms software baselines (`SVOS 9.8.6`, REST API `v1` / `1.55.0`), but not a universal DKCMAIN/SVP microcode string. UI and CCI explicitly show `Simulator Reference Profile (Not Modeled)` instead of inventing firmware strings.
- **Logical-Only Formatting:** `raidcom initialize ldev` updates logical status (`NML`) and formatting flags immediately without block-level zeroing or background I/O.
- **No Physical Hardware Telemetry:** ASIC counters, physical temperature curves, and power draw are not modeled.

## 2. Simulated Replication & Performance
- **In-Memory Replication State Machines:** ShadowImage, Thin Image, TrueCopy, Universal Replicator, and Global-Active Device execute state transitions, dependency checks, journal/quorum faults, and sync progress through `TransactionEngine`, but perform **no block-level data copying** and have **no real remote FC/TCP links**.
- **Deterministic Performance Estimates:** All metrics are produced by `PerformanceSimulationEngine` and labeled `SIMULATOR_MODEL_ESTIMATE`. They are reproducible training estimates driven by state, workload profile, and faults — **never physical VSP 5600 hardware benchmarks**.
- **No Real OS Multipath Failover:** Host visibility and ALUA path status are derived from the simulated port/host-group graph rather than an actual Linux/ESXi/Windows multipath stack.

## 3. Unsupported Commands & Partial Catalogs
- **Unsupported Brocade FOS Commands:** `fabriclog`, `errdump`, `fabricprincipal`, `slotshow`, and `slot/port` return non-zero exit codes with explicit `UNSUPPORTED` messages.
- **Unsupported `raidcom` Actions:** `delete/map/unmap resource`, `modify lun`, `initialize/modify parity_grp`, and `monitor/reallocate pool` return non-zero exit codes with explicit `UNSUPPORTED` messages.
- **SIM Code Catalog (`GAP-004`):** Only documented SIM codes are emitted; no fabricated Hitachi SIM codes are used.

## 4. Shared-State, Persistence & Multi-User Limitations
- **Single Shared `CanonicalStateTree`:** All connected users and browser tabs operate against **one shared in-memory array**. Per-user isolated lab sandboxes are **not** implemented.
- **No Automatic Disk Persistence:** Array mutations live in memory and are lost on backend restart unless explicitly exported/imported via `/sim/v1/snapshots` JSON.
- **Single Worker Required:** Running `uvicorn` with `--workers > 1` would split in-memory state across worker processes. `deploy_ec2.sh` enforces `--workers 1`.

## 5. Security & Deployment Limitations
- **Local Dev Default Auth Mode:** `VSP_REQUIRE_AUTH` defaults to `false` so local dev and pytest work seamlessly (explicitly supplied invalid/expired Bearer tokens are still always rejected). Shared or networked deployments **must** set `VSP_REQUIRE_AUTH=true`.
- **Default Dev Credentials:** Built-in accounts fall back to `raid`/`storage`/`view`/`security` unless overridden via `VSP_ADMIN_PASSWORD`, `VSP_STORAGE_ADMIN_PASSWORD`, `VSP_VIEW_ADMIN_PASSWORD`, and `VSP_SECURITY_ADMIN_PASSWORD`.
- **TLS Termination:** The repository provides HTTP/WS Nginx config only; HTTPS/WSS TLS termination must be placed in front of Nginx before any non-local exposure.
- **Global Editable Install:** The host Python environment has an editable `vsp5600` install pointing at `E:\VSP5600\src`. `main.py` and `pytest.ini` explicitly force `F:\vsp5600v01\src`; standalone scripts should set `PYTHONPATH=src`.
- **Live Browser QA Quota Interruption:** The Chrome 158 QA session passed all 15 pages, Brocade CLI, CCI WS, Monitoring KPI match, 5/5 performance profiles, Fault inject/recover, and Pool `9` wizard creation, but hit a subagent quota (`429`) before GUI LDEV `0x0250` create/reload/extend/delete. Equivalent mutations are fully covered by `pytest`.
- **Cosmetic Favicon 404:** `frontend/public/favicon.ico` is absent, producing one benign 404 in browser console.
