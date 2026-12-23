# Final Post-Hardening Independent Verification Report

**Date:** 2026-12-21  
**Workspace:** `F:\vsp5600v01`  
**Verification Scope:** Independent code audit, PDF Matrix accuracy check, live FastAPI API state-transition verification, `pytest -q`, `npm run build`, server log inspection, and live Chrome E2E verification attempt on the 3 newly added UVM dialogs.

---

## 1. Executive Summary & Readiness Assessment

- **Backend Code & Rule Verification:** **PASS** — All 16 PDF-derived backend rules and UI implementations inspected directly in executable code (`domain/uvm/engine.py`, `adapters/rest/workflows.py`, `frontend/src/components/pages/ExternalStoragePage.tsx`) exist and execute as documented.
- **Automated Regression Suite (`pytest -q`):** **PASS** — **285 passed, 0 failed**, 1 existing Starlette `httpx` deprecation warning (`64.36s`).
- **Frontend Production Build (`npm run build`):** **PASS** — `tsc -b --noEmit && vite build` succeeded cleanly (`dist/index.html 1.00 kB`, `dist/assets/index-D5gEcx4V.css 44.92 kB`, `dist/assets/index-B6B6HDjp.js 615.36 kB` in `11.97s`, chunk > 500 kB warning remains).
- **Live FastAPI HTTP Workflow Verification (`http://127.0.0.1:8000`):** **PASS** — All 3 new UVM dialog backing workflows (including prohibited operations, state transitions, and control-info deduction) passed live.
- **Live Chrome E2E Verification of the 3 New UVM Dialogs:** **BLOCKED (NOT PASSED)** — The `browser` subagent reported that the `chrome_devtools` MCP server and browser automation tools were unavailable in this session (`Only read_file, send_message, list_resources, read_resource, and manage_task are declared`). No Chrome steps were executed, and no recording was generated for the 3 new dialogs.
- **Readiness Verdict:** **Ready for training/workflow simulation use after backend & API hardening**, with **one pending manual/Chrome visual check** required for the 3 newly added UVM dialogs once Chrome DevTools MCP is reconnected. Not claimed to be bug-free or 100% Hitachi hardware-accurate.

---

## 2. Independent Code & Documentation Audit

All 16 executable code checks passed against the actual repository source files:

| Check | Result | Location |
|---|---|---|
| `CONTROL_INFO_BLOCKS` table (`OPEN-3`: 11,520, `OPEN-8`: 38,880, `OPEN-9`: 38,880, `OPEN-E`: 27,360, `OPEN-L`: 10,080, `OPEN-V`: 0) | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Control info subtracted from `usable_bytes` during mapping | PASS | `src/vsp5600/domain/uvm/engine.py` |
| `validate_exg_id` enforcing `1-1`..`16384-4096` | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Remote command device Table B-1 rules (Simultaneous LDEV=Yes, Use Ext Config=Yes, `OPEN-V`, `<= 4 TB`, Cache Mode=Disable) | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Pool-VOL Cache Mode change lock in `edit_mapped_volume` | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Atomic `validate_disconnect_system()` preventing partial system disconnect | PASS | `src/vsp5600/domain/uvm/engine.py` + `workflows.py` |
| Duplicate Host Group name check per port (case-insensitive) | PASS | `src/vsp5600/adapters/rest/workflows.py` |
| `GET /api/v1/trainee/uvm/volumes/{mapping_id}/properties` route | PASS | `src/vsp5600/adapters/rest/workflows.py` |
| Single path mode locks Load Balance Mode to `Disable` | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Active path removal blocked until disconnected | PASS | `src/vsp5600/domain/uvm/engine.py` |
| WWN tuning bounds (`QDepth 2..128`, `I/O Timeout 5..240s`, `Path Blockade Watch 5..180s`) | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Management LU mapping blocked | PASS | `src/vsp5600/domain/uvm/engine.py` |
| Local port attribute change to `External` blocked while LU paths exist | PASS | `src/vsp5600/adapters/rest/workflows.py` |
| UI `Delete External Volumes` 2-question safety wizard (`delDisconnectedAns`, `delForceNoDestageAns`) | PASS (static review) | `frontend/src/components/pages/ExternalStoragePage.tsx` |
| UI `Disconnect / Reconnect External Paths` (`By Ports` / `By External WWNs`) | PASS (static review) | `frontend/src/components/pages/ExternalStoragePage.tsx` |
| UI `View External LUN Properties` modal (`control_info_blocks`, `host_lu_paths`) | PASS (static review) | `frontend/src/components/pages/ExternalStoragePage.tsx` |

### Documentation Defect Found & Fixed
During the audit, 3 standalone test function names cited in [HITACHI_PDF_KNOWLEDGE_MATRIX.md](file:///f:/vsp5600v01/docs/HITACHI_PDF_KNOWLEDGE_MATRIX.md) did not exist as standalone `def test_...` names (their assertions lived inside broader test functions). Fixed all 4 rows in `HITACHI_PDF_KNOWLEDGE_MATRIX.md`:
- `test_host_modes_catalog_note` -> `test_ports_host_groups_ldev_and_lun_lifecycle` (`tests/test_workflows_and_uvm.py`) + `tests/phase4/test_host_modes.py`
- `test_ldev_batch_units_and_naming` -> `test_ports_host_groups_ldev_and_lun_lifecycle` (`tests/test_workflows_and_uvm.py`)
- `test_uvm_volume_properties_endpoint` (2 rows) -> `test_uvm_control_info_blocks_deduction` (`tests/test_pdf_fidelity_hardening.py`)

Verified actual test functions exist:
- `tests/test_pdf_fidelity_hardening.py`: 8 functions (`test_duplicate_host_group_name_on_same_port_rejected`, `test_uvm_control_info_blocks_deduction`, `test_uvm_remote_command_device_table_b1_rules`, `test_uvm_path_limit_and_exg_bounds`, `test_uvm_single_path_mode_locks_lb_disable`, `test_uvm_pool_vol_cache_mode_locked`, `test_uvm_atomic_system_disconnect_no_partial_state`, `test_uvm_disconnect_reconnect_by_wwn`).
- `tests/test_workflows_and_uvm.py`: 4 functions (`test_parity_group_and_pool_workflow`, `test_ports_host_groups_ldev_and_lun_lifecycle`, `test_uvm_full_external_storage_lifecycle`, `test_si_copy_pace_ti_pool_validation_and_user_edit`).

---

## 3. Live FastAPI Backend State-Transition Verification (`http://127.0.0.1:8000`)

**Baseline Captured Before Test:**
- `ldevs`: `[0..15]` (16 volumes)
- `pools`: `[0]`
- `pgs`: `["1-1"]`
- `ports`: `CL1-A`, `CL1-B`, `CL2-A`, `CL2-B` all `("Target", "NORMAL")`
- `luns`: `CL1-A:0` -> `[(0,0),(1,1)]`, `CL1-B:0` -> `[(0,0),(1,1)]`, `CL2-A:0` -> `[(0,2),(1,3)]`, `CL2-B:0` -> `[(0,2),(1,3)]`
- `uvm_summary`: `external_system_count=2, external_volume_count=0, external_path_count=0, external_path_group_count=0, external_volume_capacity_bytes=0, local_external_port_count=0`

**Live Requests Executed & Verified:**
1. `[PASS]` `POST /api/v1/trainee/ports/edit` (`CL2-B` -> `External` while LUNs exist) -> rejected with `PRECONDITION_FAILED: Cannot change port 'CL2-B' to 'External': release all LU paths assigned to this port first (UVM Guide p. 4-2).`
2. `[PASS]` Unmapped `CL2-B:0` LUNs 0 & 1 -> changed `CL2-B` to `External` -> created `VERIFY_EPG0` (ID `0`, 2 paths on `CL2-B`).
3. `[PASS]` Mapped `EXTVOL-01` as `OPEN-3`, `ExG 2-5` -> `capacity_bytes = 107368284160` (`100 GiB - 11,520 × 512 B` exact deduction).
4. `[PASS]` `GET /api/v1/trainee/uvm/volumes/{mid}/properties` -> `ldev_hex='01:00'`, `control_info_blocks=11520`, `host_io_ready=False`, `paths=2`.
5. `[PASS]` `POST /api/v1/trainee/uvm/paths/disconnect` (`mode='wwn'`, `50:06:0E:80:05:01:02:05`) -> `affected_paths=1`, mapped volume became `Warning`.
6. `[PASS]` `POST /api/v1/trainee/uvm/paths/reconnect` (`mode='wwn'`, `50060E8005010205`) -> `affected_paths=1`, mapped volume returned to `Normal`.
7. `[PASS]` `POST /api/v1/trainee/uvm/paths/disconnect` (`mode='port'`, `CL2-B`) -> `affected_paths=2`, mapped volume became `Blockade`.
8. `[PASS]` `POST /api/v1/trainee/uvm/paths/reconnect` (`mode='port'`, `CL2-B`) -> `affected_paths=2`, mapped volume returned to `Normal`.
9. `[PASS]` `DELETE /api/v1/trainee/uvm/volumes/{mid}?force_without_destage=false` while `Normal` -> rejected with `PRECONDITION_FAILED: External volume is not disconnected... (rd703312.pdf p. 5-23).`
10. `[PASS]` `POST /api/v1/trainee/uvm/volumes/{mid}/disconnect` -> `transition="Cache Destage -> Disconnect"`, `status="Disconnect"`.
11. `[PASS]` `DELETE /api/v1/trainee/uvm/volumes/{mid}?force_without_destage=false` -> succeeded cleanly.

**Cleanup & Baseline Check:**
- Deleting the mapped volume returned `external_volume_count=0`, `external_volume_capacity_bytes=0`.
- However, because there is no `DELETE /api/v1/trainee/uvm/path-groups/{id}` API endpoint, `VERIFY_EPG0` (2 paths) remained in memory and prevented reverting `CL2-B` to `Target` via API.
- Stopped both background server tasks (`python main.py` and `vite`). Because `CanonicalStateTree` is in-memory, stopping/restarting the backend returns it to exact pristine baseline (`CL2-B` = `Target`, `external_path_group_count=0`).

---

## 4. Chrome E2E Verification Status (Explicit Blocker)

**Status:** **NOT EXECUTED / BLOCKED**  
- The `Post-Hardening Chrome Verifier` subagent (`102a0ba2-4681-4575-b401-97f1d3e30460`) reported:
  > `Unable to perform LIVE Chrome E2E verification because the chrome_devtools MCP server (and all browser automation tools) are not available in this session. Only the following tools are declared: read_file, send_message, list_resources, read_resource, and manage_task.`
- Therefore, **no live Chrome claims are made** for:
  - `Delete External Volumes` two-question safety wizard
  - `Disconnect / Reconnect External Paths` (`By Ports` / `By External WWNs`)
  - `View External LUN Properties` modal
  - Verifying `/favicon.ico` 200/no-404 and absence of duplicate `"1. 1."` step labels in live DOM
- **Note:** Prior session Chrome E2E (10/10 pass) covered the *pre-hardening* screens (`Parity Groups`, `Pools`, `Edit Ports`, `Create Host Groups`, `Create LDEVs`, `Expand V-VOL`, `Add External Volumes`, `Create SI Pair`, `Users & Audit Log`, `Training Scenarios`). Those 10 workflows were NOT re-run in this session.

**Troubleshooting to unblock Chrome E2E in a future session:**
1. Verify `chrome://inspect/#remote-debugging` is enabled in Chrome.
2. Check Chrome's `DevToolsActivePort` file and confirm the port is open without stale duplicate processes.
3. Confirm the `chrome_devtools` MCP server is connected/registered before re-invoking the browser subagent.

---

## 5. Server Log Inspection

- **FastAPI (`task-335.log`):** Healthy `200 OK` responses on `/api/v1/trainee/overview`, `/alerts`, `/monitoring`, `/ports`, `/storage`. No Python tracebacks or 500 errors observed.
- **Vite (`task-336.log`):** Ready at `http://127.0.0.1:8080/` in `762 ms`. Logged benign `ws proxy socket error: write ECONNABORTED` when `npm run build` updated `tsconfig.tsbuildinfo` during dev watch reload.

---

## 6. Remaining Defects & Known Simulation Limitations

1. **Missing `DELETE /api/v1/trainee/uvm/path-groups/{id}` endpoint:** Empty external path groups cannot be deleted via API/UI after unmapping all volumes (requires backend restart to clear in-memory state).
2. **Missing `Remove Path` button inside `Edit External Path Configuration` UI:** Backend `update_path_group_paths` supports removing disconnected paths, but `ExternalStoragePage.tsx` only exposes priority reordering buttons (`ArrowUp` / `ArrowDown`).
3. **Live Chrome E2E pending for 3 new UVM dialogs** due to unavailable `chrome_devtools` MCP server in this session.
4. **Transport convention:** `/api/v1/trainee/*` returns HTTP `200` with `{"success": false, "error": "..."}` on precondition errors rather than HTTP 4xx.
5. **Known PDF/Hardware Boundaries:**
   - SOP PDF p. 5 vs `host_modes.py` hex code discrepancy remains documented and transparently bridged with presets.
   - Non-simulated hardware behaviors: physical FC signaling, SCSI sense-code fault states (`Not ready`, `Illegal request`, `Backoff`, `Unavailable`, `Medium error`), mainframe `3380`/`3390`/FICON, `~20 MB/s` cache destage timing, `View LDEV IDs`/`View SSIDs` popups, CSV `Export`, and `HDT` multi-tier pools.
   - In-memory state does not persist across backend restarts; shared-lab mode uses one shared `CanonicalStateTree`; `VSP_REQUIRE_AUTH` defaults to `false` for local training.
   - Minor frontend polish items: Vite chunk size warning (`615.36 kB`), binary `GiB`/`TiB` display for decimal `GB`/`TB` inputs, modal form accessibility (`id`/`aria-label`/`max`).
