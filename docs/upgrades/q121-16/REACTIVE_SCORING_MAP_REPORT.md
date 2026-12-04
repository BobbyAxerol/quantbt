# Reactive Scoring-Bar Mapping Qualification

20 November 2026 UTC. **SOURCE_AND_SAVED_ACTUAL_MAPPING_PASS / WHOLE_STUDY_OPEN**.
Baseline `db7013a`; [admission](REACTIVE_SCORING_MAP_ADMISSION.md),
[import successor](REACTIVE_SCORING_MAP_IMPORT_SUCCESSOR.md),
[custody successor](REACTIVE_SCORING_MAP_CUSTODY_SUCCESSOR.md),
[machine result](reactive_scoring_map_result.json).

## What Changed

The reactive ledger previously forced `scored_bars=null` even when the separate
native calendar had authoritative completed visits. The explicit keyword-only
unit option now maps that source to ledger V3. Existing default V1/V2 output,
execution, mathematical metrics, request identity and native artifact are
unchanged. This is a cold reducer and reader option, not another work producer.

Unit: `reactive_scalar_reducer_calendar_bar_visits_v1`. It counts completed
native scalar-reducer visits, including genuine terminal-padding visits, not
account steps, requested/reused bars, selected return samples or report calls.
Disabled native scalar metrics are NOT_APPLICABLE for this unit, never zero
Python work. Shared callback owners do not receive duplicate candidate bars.

The mapping requires matching source/task/request/physical/reducer/calendar
owners and complete local custody. Invalid/missing/open/error custody keeps
UNAVAILABLE and raw receipts; it cannot export a qualified local counter merely
because a calendar was retained. Actual completed visits in a valid terminal
failed prefix remain observable without making that attempt successful.

## Original Actual Evidence Reused

No new native/account/optimizer/build invocation. All eight original plain
metadata packets from the [actual metric qualification](EXTERNAL_METRIC_ACTUAL_REPORT.md)
were decoded with a restricted scalar/container unpickler and current source
parsers. Original hashes, owner revisions and financial outputs remain intact.

| Saved Case | Dispatches / Slots | Actual Native Visits | Full Scoped Total |
|---|---:|---:|---|
| Mode 4 scalar | 16 / 16 | 360 | 360 |
| Mode 1 process | 12 / 12 | 300 | 300 |
| Mode 5 batch/local | 4 / 7 | 363 | 363 |
| Original metric, local | 2 / 2 | 76 | 76 |
| Original metric, process | 2 / 2 | 76 | 76 |
| Private batch witness | 2 / 4 | 152 | 152 |
| Expected process error | 1 / 1 | 3 | UNAVAILABLE: 11 tasks not started |
| Expected scalar error | 1 / 1 | 3 | UNAVAILABLE: 11 tasks not started |

Total saved work: 40 dispatches, 45 account slots, 36 native-scalar applicable
owners and nine disabled owners. All 1,333 local visits reconcile. The six
complete case scopes total 1,327; six visits belong to two error prefixes and
must not be advertised as complete expected-plan totals. The full roster keeps
73 tasks: 45 executed physical slots, six cache hits, 22 unstarted tasks.
The private batch witness is not a new optimizer or mature public WFO study.

The other five counters match the previous ledger exactly. No accounting,
Ridge, sampler, objective, candidate selection or timing benchmark was rerun.

## Verification And Retained Failures

Final current source qualification: **70 new tests + 288 affected regression
tests = 358 distinct nodes**, architecture PASS. Six cold-loader/publication
guards are separate. Earlier 50/62/67-node rosters and repeated regressions are
not added to the final support count. Tests cover six routes, disabled/zero/
failed/pending states, all custody gaps, missing expected work, shared ownership,
cache reuse, overflow, immutable/detached copy/pickle, option strictness and
lazy default behavior.

Independent review found a real per-unit custody qualification gap in the
first implementation. It was fixed before acceptance and covered by negative
tests; aggregate totals had already been correctly blocked. The first cold
audit FAIL is retained: an old loader attempted the eager SDK/Numba import and
the source-only guard stopped it. Its successor uses isolated exact source
namespaces, not a relaxed guard or installed/public-import claim. One duplicate
registration-filename prelaunch FAIL is also retained; no seal was overwritten.

Final protected-history checks, host ownership, exact scratch cleanup and both
hash passes are required in the machine index/custody receipt. Only ignored
inactive source-test scratch is disposable; no data, alpha, distribution,
environment, dependency cache or scientific evidence is deleted.

## Scope And Remaining Work

`execution_counter_values_available` describes numerical availability in the
explicit execution scope. It is not producer authentication, accounting proof,
external Python measurement completeness or whole-study qualification.
`six_counter_complete`, `coverage_complete` and `whole_study_qualified` remain
false; the original outer-report attribution gap is not hidden by this mapper.

A separate read-only route inventory found:

| Route | Remaining Distinction |
|---|---|
| Legacy Rust target/vectorized | Producers and unit mappings already exist; complete the required population/expected-leaf qualification, not another counter producer. |
| Numba units | Explicit mapping already exists; unbound historical generations remain unqualified. |
| Numba portfolio | Physical producers exist; portfolio-specific source reconciliation/scored-unit qualification is still needed. Physical steps alone are not silently promoted. |
| Financial event-only execution | Scored bars legitimately NOT_APPLICABLE; measurement ownership is separate. |
| Financial daily NAV / bar controller | Scorer support is not executed bars. Controller calendar producer/unit and financial measurement-route integration remain separate gaps. |

R04 whole-work/remaining owner coverage, R05 strict performance disposition,
R07 remaining lifetimes, 16.7/16.8 and final installed artifacts remain OPEN.
No historical missing-first-public work is recreated, no optimizer is rerun to
manufacture it, no benchmark is retagged and no CI/release authority is used.
