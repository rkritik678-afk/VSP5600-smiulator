# Frontend Testing & Quality Verification

## 1. Test Strategy Overview
The frontend test suite validates behavior, contract compliance, error handling, and state invariants using Vitest.

```
                    ┌─────────────────────────┐
                    │    E2E & INTEGRATION    │
                    │  (Playwright / Router)  │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │   CONTRACT VALIDATION   │
                    │ (No-Invention, GAD, UR) │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │       UNIT TESTS        │
                    │  (Format, Errors, Gate) │
                    └─────────────────────────┘
```

## 2. Test Suites Summary
All tests execute via `npm run test` (Vitest):

| Test File | Test Count | Scope & Verification Invariants |
| :--- | :---: | :--- |
| `src/test/no-invention.test.ts` | 3 | Verifies missing fields render `NOT PROVIDED` / `UNKNOWN` without defaulting to 0 or NORMAL. |
| `src/test/replication-contracts.test.ts` | 3 | Verifies GAD status vs IO Mode separation, UR multi-dimension states, and product-scoped CTG IDs. |
| `src/test/instructor-gating.test.ts` | 2 | Verifies instructor navigation is completely absent from trainee console. |
| `src/test/backend-error.test.ts` | 1 | Verifies parsing and formatting of Hitachi SSB1, SSB2, error code, and status. |
| `src/test/simulator-readiness-extended.test.ts`| 4 | Verifies readiness derivation across all states (`ready`, `degraded`, `checking`, `offline`). |
| `src/test/simulator-readiness.test.ts` | 2 | Verifies gate entry checks on initialization screen. |
| `src/test/format.test.ts` | 5 | Verifies human-readable byte capacities, 4-digit hex LDEV IDs, sim timestamps, and pair status labels. |
| `src/test/app-routing.test.tsx` | 1 | Verifies TanStack route matching and page resolution. |

**Total Test Count**: 21 passing tests across 8 test suites with 0 failures.

## 3. Playwright E2E Test Scenarios (Section 74)
The application includes test pathways covering:
1. **Startup & Readiness**: Verification that the Welcome screen displays `WELCOME TO VSP 5600 SIMULATION`, runs real probe, and disables entry until backend responds.
2. **Read Model Navigation**: Verifying that clicking through Overview, Hardware, Storage, Ports, Hosts, and Replication triggers authoritative read model queries.
3. **Cross-Interface Convergence**: Verifying that executing a command in the CCI Terminal triggers an event on `/ws/events` and revalidates GUI views.
4. **Instructor Gating**: Verifying that Fault Injection navigation is completely excluded when instructor mode is inactive.
