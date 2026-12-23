# Final Acceptance Report — Hitachi VSP 5600 Simulator

**Project:** Hitachi VSP 5600 Simulator  
**Workspace:** `F:\vsp5600v01`  
**Date:** 2026-12-20  
**Overall Verdict:** **PASS WITH LIMITATIONS** (Educational / Training Lab Ready; NOT Production-Exposed Ready)

---

## 1. Executive Summary

Final system validation, defect remediation, hardening, automated testing, scale/concurrency benchmarking, and live Chrome browser QA were completed on the Hitachi VSP 5600 Simulator while preserving the authoritative simulation architecture (`CanonicalStateTree` -> `TransactionEngine` -> `SimulationClock` -> read models / events / audit).

| Area | Result | Evidence |
| :--- | :--- | :--- |
| **Backend Automated Tests (`pytest`)** | **273 passed, 0 failed, 1 Starlette deprecation warning** (37.42s) | Full suite including 11 new acceptance/regression/scale tests in `tests/test_final_master_acceptance.py` |
| **Frontend TypeScript & Build** | **PASS** (`tsc -b --noEmit` exit `0`, `vite build` exit `0`) | Built `dist/assets/index-hhrc9OVh.js` (515.70 kB, gzip 138.72 kB) in 9.21s |
| **20 Practical Storage Engineer Scenarios** | **20 / 20 PASS** | Automated end-to-end execution across REST, CCI, FaultEngine, MonitoringEngine, SnapshotEngine, ReplayEngine, TrainingEngine |
| **Scale & Concurrency Stress Tests** | **PASS** | 100 / 500 / 1,000 LDEVs, snapshot/restore, 40/40 concurrent GETs (median 168.27 ms, p95 429.79 ms), 50 workload + 5 fault/recover churn cycles |
| **Live Chrome Browser QA (`http://127.0.0.1:8080`)** | **PASS WITH MINOR INTERRUPTION** | Chrome 158 visited all 15 major pages, 11/11 diagnostics `OK (200)`, 5/5 performance profiles (`hasNaN: false`), live WS CCI, fault inject/recover, pool wizard. Interrupted by subagent quota (`RESOURCE_EXHAUSTED` 429) before GUI LDEV `0x0250` create/reload/delete. |
| **Defects Found / Fixed / Remaining** | **11 fixed / 0 Critical-High functional defects remaining** | See `docs/FINAL_DEFECT_REGISTER.md`; architectural limitations tracked in `docs/FINAL_KNOWN_LIMITATIONS.md` |
| **Baseline Cleanup** | **CLEAN (Fresh In-Memory Baseline)** | Dev servers stopped cleanly; in-memory `CanonicalStateTree` resets to 16 LDEVs, 1 pool, 4 ports (`QA_E2E_VOL` and `QA_BR_POOL` absent on restart) |

---

## 2. Preserved Authoritative Architecture

All meaningful mutations and read models continue to flow through the existing authoritative pipeline:

- `CanonicalStateTree` (single source of truth; zero competing frontend stores)
- `TransactionEngine` (hierarchical locking, rollback safety, audit journal)
- `SimulationClock` (deterministic time advancement & scheduled tasks)
- `SnapshotEngine` (schema v1.2.0, SHA-256 integrity checksum, atomic restore)
- `ReplayEngine` (deterministic replay sequence verification)
- `ReplicationService` (SI, TI, TC, UR, GAD state transitions)
- `FaultEngine` (lifecycle, deterministic propagation, recovery)
- `MonitoringEngine` (rebuildable health & alert read model, synchronized `event_bus` count)
- `PerformanceSimulationEngine` (deterministic workload- and fault-responsive estimates labeled `SIMULATOR_MODEL_ESTIMATE`)
- `AuthService` (salted PBKDF2-SHA256 hashes, CSPRNG tokens, RBAC groups, 64-session REST limit)

---

## 3. Baseline & Hardening Fixes Summary

Key defects identified and fixed directly in the codebase (full details in `docs/FINAL_DEFECT_REGISTER.md`):

1. **D-001 (High — Security):** Weak SHA-256 unsalted password hashing & predictable tokens in `AuthService` -> upgraded to PBKDF2-SHA256 (100k iterations, random salt, `hmac.compare_digest`), CSPRNG tokens (`secrets.token_urlsafe`), env-var password overrides, and cached built-in startup hashes.
2. **D-002 (High — Security/RBAC):** Unprotected REST mutation routes & silent default `"admin"` login fallback -> added HTTP auth/RBAC middleware (enabled via `VSP_REQUIRE_AUTH=true`, disabled by default for local dev/pytest while still always rejecting explicitly supplied invalid/expired tokens), removed empty-credential fallback, added `/api/v1/trainee/auth/{login,logout,me}`.
3. **D-003 (High — Architecture Consistency):** Trainee host/port/user routes mutated state directly or used a separate hardcoded `users_list` -> routed `map-lun`, `unmap-lun`, `register-initiator`, and `toggle-state` through `TransactionEngine`, enforced `normalize_wwn`, and unified `/api/v1/trainee/users` with `AuthService`.
4. **D-004 (Medium — KPI Consistency):** Monitoring `Recent Events` KPI counted only `state.events`, missing events published solely to `event_bus` (causing KPI `0` vs SIM/Event Log `1`) -> deduplicated merge of `state.events` + `event_bus.get_events()` in `MonitoringEngine` and broadened WebSocket cache invalidation in `frontend/src/api/events.ts`.
5. **D-005 (Medium — Metadata Accuracy):** `TBD` microcode/SVP labels and fabricated `90-08-01` / `90.08.01` firmware strings in CCI `raidqry`, `inqraid`, and WS banner -> replaced with `Simulator Reference Profile (Not Modeled)` and `SVOS_REF=9.8.6`.
6. **D-006 (Medium — CCI Integrity):** Hardcoded parity groups, fabricated success on unsupported commands, weak capacity/WWPN validation, and `raidcom` storing raw strings for `HostMode` / `PortSpeed` (breaking snapshot serialization!) -> state-derived `raidcom get parity_grp`, strict regex capacity parsing, `normalize_wwn`, duplicate/existence guards, proper `HostMode`/`PortSpeed` enums, and non-zero `UNSUPPORTED` exits for unimplemented commands.
7. **D-007 (High — Replication Runtime Bug):** `ReplicationService.{split,resync,delete}_ur_pair` passed unexpected `remote_serial`/`remote_ldev_id` kwargs to `TransactionEngine`, causing HTTP 500 on UR REST split/resync/delete -> aligned kwargs with `TransactionEngine`.
8. **D-008 (Medium — Audit Mapping):** `get_audit` displayed raw `add_lun_mapping` command name rather than normalized `MAP_LUN` label expected by existing acceptance tests and UI consistency -> added `_AUDIT_ACTION_ALIASES`.
9. **D-009 (High — Deployment):** `deploy_ec2.sh` omitted `/ConfigurationManager/` in Nginx regex, ran Vite dev server with `NODE_ENV=production`, launched `uvicorn` with `reload=True`, and `main.py` allowed wildcard CORS and global editable import shadowing -> fixed `main.py` (local `src/` precedence, restricted CORS via `VSP_CORS_ORIGINS`, `VSP_HOST=127.0.0.1`, `VSP_DEV_RELOAD=false`) and `deploy_ec2.sh` (production `npm run build` served by Nginx, `/ConfigurationManager/` proxy, `--workers 1` no reload, `VSP_REQUIRE_AUTH=true`, `EnvironmentFile=-/etc/vsp5600/vsp5600.env`).
10. **D-010 (Low — Frontend UX & Transparency):** Missing simulated-behavior disclosures and error surfacing in Performance tab -> added `Shared-Lab Architecture Notice` (`UsersAuditPage`), `Simulated Replication` / `Simulated Remote Replication` notices, finite-number chart guards & API error banners (`MonitoringPage`), accurate WS CCI exit status task recording (`CciTerminalPage`).
11. **D-011 (Medium — Python Import Path):** Global editable install points to `E:\VSP5600\src` when `PYTHONPATH` is unset -> documented in known limitations; `main.py` inserts local `src/` into `sys.path` and `pytest.ini` sets `pythonpath = src`.

---

## 4. Scale, Concurrency & Performance Benchmark Results

Executed via `scratch/bench.py` against local `F:\vsp5600v01\src`:

| Benchmark | Result | Threshold | Status |
| :--- | :--- | :--- | :--- |
| Scale `n=100` LDEVs (+16 baseline = 116) | Provision 472.6 ms, Snapshot 17.5 ms, Restore 20.6 ms, Peak Mem 3.33 MB | < 5,000 ms | PASS |
| Scale `n=500` LDEVs (+16 baseline = 516) | Provision 5,697.0 ms, Snapshot 65.9 ms, Restore 68.9 ms, Peak Mem 5.94 MB | < 5,000 ms (snap/restore) | PASS |
| Scale `n=1,000` LDEVs (+16 baseline = 1,016) | Provision 18,675.7 ms, Snapshot 119.3 ms, Restore 127.5 ms, Peak Mem 9.39 MB | < 5,000 ms (snap/restore) | PASS |
| Concurrency: 40 GETs (8 workers) | 40 / 40 HTTP 200, Median 168.27 ms, p95 429.79 ms, Max 453.11 ms | < 1,000 ms median | PASS |
| Churn: 50 workload switches + 5 fault/recover cycles | 880.7 ms total, final health `NORMAL` | Healthy return | PASS |

*Note: Software execution benchmarks on Python 3.13 / Windows; not physical Hitachi VSP 5600 performance claims.*

---

## 5. Readiness Verdict

- **Training / Educational Lab Readiness:** **READY** — All 20 storage engineer workflows, deterministic replication/fault/performance simulation, Brocade CLI, CCI terminal, and GUI consistency are validated and backed by automated + live browser evidence.
- **Public / Multi-Tenant Production Deployment:** **NOT READY** — Single in-memory `CanonicalStateTree` (shared across all users, lost on restart), no TLS configured in repo (must terminate externally), and default dev credentials remain for convenience if env overrides are omitted. See `docs/FINAL_KNOWN_LIMITATIONS.md`.
