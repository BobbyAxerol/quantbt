# Q121-16.3 Source And Qualification Map

Read-only review at entry `e4d4584`; not a passing test or data certificate.
No private alpha source or market payload was loaded during this inventory.

## Shared Implementation Boundaries

| Layer | Existing source | Integration constraint |
|---|---|---|
| Public planning | `src/quantbt/endpoint.py:QuantBTEndpoint.walk_forward` | Keep endpoint stable; opt-in typed execution adapter, no new optimizer. |
| Window/final execution | `src/quantbt/wfo_execution.py:validate_execution_route`, `WfoExecutionWindow`, `execute_window`, `assemble_final_execution` | Current native-currency rejection is real; replace only for supported versioned inputs. Never concatenate reset-capital accounts. |
| Scoring | `src/quantbt/endpoint.py:_WalkForwardEndpointScorer` | Current report/result adapter is legacy-account-specific; financial NAV alone is not a score. |
| Native ownership | `src/quantbt/backends/financial_order_adapter.py`, `financial_replay_adapter.py` | Existing Rust account/session and observed-fact authority, no Python financial replay. |
| Immutable observations | `src/quantbt/backends/financial_observations.py` | Use valid native marks/clocks/flow prefixes; preserve score retention inputs. |
| Daily/flow reducers | `src/quantbt/metrics/reporting/account.py`, `flow_units.py` | Separate financial metric version, exact boundary unitization, no legacy metric change. |
| Evaluation/cache | `src/quantbt/core/wfo_evaluation.py`, `wfo_preparation.py` | Run-local immutable preparation; no unqualified skip of adaptive ask/tell work. |
| Meta domain SPI | `src/quantbt/optimization/meta_selection/domains/` | Explicit financial compatibility and stage bindings; no shape-based scalar label reuse. |
| Maturity/sealing | `src/quantbt/optimization/meta_selection/runtime.py`, `history.py` | Past-only exact revisions; full eligible pool ranking and panel after seal. |
| Sampler continuation | `src/quantbt/optimization/continuation/session.py` | Exact sampler event/RNG continuation, not financial/full-WFO recovery. |

## Representative Acceptance Cells

| Cell | Required new or exact-scope reusable witness |
|---|---|
| Fresh IS/forward | Opening state, independent native account and no cross-candidate orders/debt/RNG sharing; literal money/quantity oracle. |
| Final deployment | One account through fold switch, pending fill/funding/loan/claim boundary, terminal remaining obligations. |
| Measurement | Daily opening/closing grid, first-period loss, flow/cost reconciliation, invalid/stale marks, liquidation/zero variance, direct replay matches original native facts. |
| Modes1/3/4/5 | Applicable schedule and metric/source roles, actual objectives/winners/applied params; Mode5retrospective labels. |
| Mode2negative | Financial/execution rejection before optimizer; retain qualified legacy proxy/bootstrap witnesses. |
| Meta chronology | Same pool off/shadow/active;>=12matured origins, real fit/rank; earlier decisions invariant under future market/labels/model/profile mutation. |
| Corrections | Later correction during search cannot mutate frozen snapshot; permitted earlier changes produce sensitive positive controls. |
| Cross-route | Targets, intrabar/session, callback, commands, numeric/W3 only when clock/sizing/protection/account semantics match. W3reset-flat remains separate. |
| Four samplers | Compatibility/conditional feasibility, COMPLETE/FAIL/PRUNED, seeded ask/tell, fresh-process exact sampler continuation where exposed. |
| Public studies | P-TA plus admitted P-CARRY;128attempts/fold,256Mode5formal control; registered maturity/evaluation/activity counts and full work bill. |
| Ownership/failure | Cached/fresh equivalence, reset/clear/source invalidation, poison/cancel behavior, no recycled mutable account state. |

Reusable templates, not new16.3PASS:
`tests/q12115/test_wfo_contracts.py`,
`tests/meta_selection/test_pre_e06_02_conformance.py`,
`tests/meta_selection/test_e07_mature.py`,
`tests/meta_selection/test_c04_continuation.py` and
`tests/meta_selection/test_c04_checkpoint_safety.py`.
Historical [16.2receipt](../q121-16-2/local_phase_receipt.json) certifies its
exact transport/observation scope, not the forthcoming financial WFO adapter.
Production changes require a reviewed exact source-contract successor; old
receipts and negative outcomes remain immutable.

## Local Data Inventory

| Reviewed manifest | Recorded coverage | Current limitation |
|---|---|---|
| `data/local/qms-real-review/registration.json` | ETHUSDT1h,2020-01-01through2024-04-30,37,968bars,no missing hours, recorded digest | Price history research-exposed; old funding0.0001was constant, not observed. Instrument and bar availability need fresh admission. |
| `data/local/qms-real-review/e04-portfolio-diagnostic-v1/registration.json` | ETH/BTC price snapshots over the same calendar | Not a synchronized spot/perp funding/credit pack. |
| Earlier long-ETH Mode4 manifest | Recorded730D IS/57monthly origins2022-01through2026-09 | Longer snapshot exists; not newly hash/clock-qualified, and prior study had zero funding. |
| [Q121-09observed slice](../q121-09/observed_mini_slice_qualification.json) | Spot ETHUSDT,14.11seconds,2026-11-06 | Execution control only; insufficient WFO calendar/funding/credit support. |
| [Q121-05manifest](../q121-05/acceptance_data_manifest.json) and [Q121-12manifest](../q121-12/acceptance_data_manifest.json) | Synthetic financial controls | Not an observed financial-carry history. |

This is a bounded manifest review, not a claim that no suitable pack exists
anywhere on the host. The owner approved bounded public collection. Freeze
source/date/object/byte limits first; validate checksums/calendar/units/clocks,
then submit admission before a study. Observed price/funding values do not
establish unrecorded publication, credit or fee-rule history. Those assumptions
must be explicitly modeled or block the affected claim.
