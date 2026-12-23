# Final Browser QA Report — Hitachi VSP 5600 Simulator

**Test URL:** `http://127.0.0.1:8080`  
**Backend:** `http://127.0.0.1:8000` (`uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1`)  
**Browser:** Chrome `158.0.0.0` (Windows x64), viewport `1366x585`  
**Session Window:** `2026-12-20T23:35:35+05:30` to `2026-12-20T23:47:21+05:30` (~12 minutes)  
**Recordings:**
- `recording.mp4` (`3,945,797` bytes)
- `recording_2.mp4` (`166,161` bytes)
- `recording_3.mp4` (`1,525,336` bytes)  
*(Located in conversation artifact directory `C:\Users\Ritik\.gemini\antigravity\brain\e29f90de-9793-46ea-a968-5343ce7ebeb8\`)*

---

## 1. Pages Tested & Verification Results

All 15 major pages rendered cleanly in live Chrome:

| Page | Observed Result | Status |
| :--- | :--- | :--- |
| **System Overview** | `VSP 5600 (S/N:900001)`, `2023-11-14 22:13:20 UTC`, `DKC Main Microcode`: **`Simulator Reference Profile (Not Modeled)`**, `SVP Baseline`: **`Simulator Reference Profile (Not Modeled)`** (zero `TBD`, zero `QA_E2E_VOL`) | **PASS** |
| **Components (Hardware Topology)** | Rendered chassis, nodes, drive boxes, and drives (`DRV-00-00..`) | **PASS** |
| **Parity Groups** | Rendered PG `1-1` (`RAID6`); updated live to **`DEGRADED`** during drive fault injection | **PASS** |
| **Logical Devices** | Rendered baseline 16 LDEVs cleanly | **PASS** |
| **Pools** | Rendered `DP_POOL_0 (0)`; **created `QA_BR_POOL (9)` via GUI wizard**, verified in Explorer sidebar & grid | **PASS** |
| **Resource Groups & VSM** | Rendered resource groups and VSM section | **PASS** |
| **Ports / Host Groups (SAN)** | 4 ports Online; **Brocade CLI** `switchshow` showed 4 F-Ports (`CL1-A..CL2-B`) + 2 E-Ports (`Brocade_G620_RMT_900002`); `mapsdb` showed `0 Bad Ports | In-range`, `Power Supply | Healthy` | **PASS** |
| **Local Replication** | Rendered SI/TI views with **`Simulated Replication:`** banner | **PASS** |
| **Remote Replication** | Rendered TC/UR/GAD/Journals/Quorums views with **`Simulated Remote Replication:`** banner | **PASS** |
| **Users & Security Audit Log** | Displayed **`Shared-Lab Architecture Notice:`** and built-in accounts (`admin`, `storage_admin`, `view_admin`, `security_admin`) | **PASS** |
| **CCI Command Terminal** | Badge **`LIVE /ws/cci`** connected; `raidqry -l` showed `SVOS Ref: 9.8.6`, `DKC Main: Simulator Reference Profile (Not Modeled)`, `Total Ports: 4`, `Total LDEVs: 16`, `Total Pools: 1` (zero `90-08-01` or `TBD`); `raidcom get parity_grp` showed `1-1 RAID6 NVMe-SSD 8 28610 21457 NORMAL` | **PASS** |
| **API & Connection Diagnostics** | **11 / 11** backend endpoints reported **`OK (200)`** | **PASS** |
| **Monitoring & Performance** | **Recent Events KPI = `0`**, **SIM / Event Log tab count = `0`** (exact match, D-004 resolved!); `SIMULATOR_MODEL_ESTIMATE` label visible; all 5 workload profiles rendered valid numeric values with **`hasNaN: false`**: | **PASS** |
| — `IDLE` | `536 / 288 / 824` IOPS, `8.4R / 4.5W / 12.9` MB/s, `0.445 ms`, cache `13.1%`, QD `1` | PASS |
| — `READ_HEAVY` | `29130 / 5141 / 34271` IOPS, `910.3R / 160.6W / 1071.0` MB/s, `0.351 ms`, cache `42.9%`, QD `16` | PASS |
| — `WRITE_HEAVY` | `7344 / 22031 / 29375` IOPS, `114.8R / 344.2W / 459.0` MB/s, `0.632 ms`, cache `64.0%`, QD `16` | PASS |
| — `HIGH_QUEUE` | `44178 / 36146 / 80324` IOPS, `2761.2R / 2259.1W / 5020.3` MB/s, `2.142 ms`, cache `66.9%` | PASS |
| — `MIXED` | `14899 / 9933 / 24832` IOPS, `232.8R / 155.2W / 388.0` MB/s, `0.468 ms`, cache `45.5%`, QD `12` | PASS |
| **Snapshots, Clock & Replay** | Rendered cleanly | **PASS** |
| **Training Scenarios** | Rendered cleanly | **PASS** |
| **Fault Injection (Instructor)** | Injected `DRIVE_FAILURE` on `DRV-00-00` -> PG `1-1` `DEGRADED`, footer `Array: CRITICAL`; clicked **Recover** -> fault `CLEARED`, footer `Array: NORMAL` | **PASS** |

---

## 2. Console, Network & WebSocket Findings

- **Application JS Console Errors:** **0**
- **Cosmetic Asset 404:** 1x `GET http://127.0.0.1:8080/favicon.ico [404]` (tracked as `D-012`, non-blocking)
- **WebSocket:** Initial Vite dev mount logged 1 transient warning (`ws://127.0.0.1:8080/ws/events` closed before established during React StrictMode double-mount); subsequent `/ws/cci` connected cleanly as `LIVE /ws/cci`.
- **HTTP Requests:** 84 initial requests inspected; 0 API failures (only `favicon.ico` 404 and transient in-flight `/sim/v1/clock` during initial poll).

---

## 3. Interruption & Cleanup Status

- Immediately after confirming **`QA_BR_POOL (9)`** creation in the live Pools GUI, the browser subagent terminated due to an external quota limit (`RESOURCE_EXHAUSTED (code 429)`).
- Consequently, GUI steps for creating/reloading/extending/deleting LDEV `0x0250` (`QA_BR_VOL`) and deleting `QA_BR_POOL` were **not executed in Chrome** (all equivalent operations passed in `pytest`).
- **Cleanup Verified:** Both dev servers (`task-221` backend, `task-222` frontend) were terminated cleanly afterward; because `CanonicalStateTree` is in-memory, the simulator automatically restarts on the pristine baseline of **16 LDEVs, 1 pool (`DP_POOL_0`), 4 ports**, with neither `QA_E2E_VOL` nor `QA_BR_POOL` present.
