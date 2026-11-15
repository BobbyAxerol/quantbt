# Performance And Work-Producer Review

## Read-Only Scope

Delegated review inspected current source and retained receipts only. It made
no project imports, edits, timing, tests, financial runs, builds or network
requests. This informs Q121-16.7 preparation; it does not close any of its gates.
Keep the existing performance margins and all original non-PASS results.

## Exact Mode 1 Regression

The measured case is 4,096 synthetic daily bars, Mode1/global, rolling365D,
semi-yearly splits, 16 legacy-TPE attempts/seed731, Rust signal-notional,
funding+pyramiding, compact financial/full-trial retention, prepared/reuse off.
See `tools/q121_runtime/public15_cases.py` and the deterministic workload in
`benchmarks/native_event/benchmark_phase77_1_public_matrix.py`.

Retained `night-n04-010/benchmarks/wfo_mode1/result.json` under the 16.7 attempt
has medians B0 750.992147ms, B1 838.7321035ms, B2 831.016788ms. B2/B0 p50 is
1.106558559, CI [1.066604264,1.153291288], a latency regression; overall remains
INCONCLUSIVE because actual callbacks/commands/fills were not captured. B2/B1
0.990801 localizes the gap before the encoder optimization, not to that patch.
Seven COMPLETE/nine duplicate PRUNED and 60 score rows are not physical work
counters, and no internal timing has been measured for this case.

Preparation candidates are funding settlement/reindex/bincount, repeated clock
validation, immutable calendar copies, and per-score capability/preparation.
They are hypotheses, not proven contributors. The scorer caches a full market
and window views; do not multiply full funding preparation by all score rows.
The saved Carry profile is not Mode1 evidence. First admit a zero-account
exact-clock/rate helper comparison with full output parity and allocations;
if it does not explain the roughly80ms gap, prospectively profile the unchanged
public workload separating preparation/probes/native/reduction. Instrumented
diagnostics must not enter uninstrumented timing samples.

## Authoritative Producer Gaps

The immutable `optimization/work_telemetry.py` is a reducer, not a producer.
Start a focused invocation-capture helper and integrate `walkforward.py`,
`backends/financial_order_adapter.py` and `financial_wfo_runtime.py`:

- Count strategy dispatch before delegation, including raises.
- Count actual user callbacks before delegation, excluding suppressed closing
  boundary wrapper calls.
- Count command elements before owner submission, including failed submission;
  staged policy intentions and retained unique commands are different quantities.
- Capture constructor/advance/submit/failure/finalization crossings separately
  from getters/cleanup, freezing partial evidence before owner close.
- Create expected execution intents before dispatch, resolve request identity
  after preparation and retain failures through the financial scorer.
- Cover observer/counterfactual execution, continuous deployment and selected
  audit bypasses. Logical aliases are not extra physical executions, and shared
  strategy generation/history publication must not be counted twice.

Native `original_fill_count` counts Filled reports: qualify its nonzero,
cumulative/correction semantics before asserting original economic fill totals.
Internal order actors need an authoritative submitted-command counter; unique
retained commands cannot replace attempts. Financial scored-bars has no current
authoritative producer and remains UNAVAILABLE until an explicit scoring-window
counter is implemented. Do not fabricate old counters or silently call unknown
zero. Test fake-owner exact counts and callback/submission/construction/advance
failure custody first, then integration/aliases and unchanged default/accounting/
RNG behavior. This document authorizes no source patch by itself.

## Carry Reuse And Required Current Evidence

Recipe, input/policy and numerical scorer retain their original hashes and the
ETHUSDT1h/730D/28monthly/128attempt/seed731/Ridge protocol. The original native
wheel `762c4078...` is not the current exact artifact: risk admission/completion
price/fee source changed, and Carry submits SELL limits reaching that code.
One saved54-fill parity account or encoder parity does not prove every study
candidate's admission/objective/selection equivalent. Whole-study counters and
physical invocation lineage are independently missing. Preserve historical
3,584 attempts, undefined folds and negative/inconclusive outcomes.

After final relevant native/source and producer qualification, run one full
unchanged Carry study with complete lineage and required account witnesses.
First obtain a current fixed-parameter pilot forecast; neither historical
10,887.96seconds nor old37,313.79second forecast is a current ETA. Do not rerun
unaffected P-TA/P-EXEC or substitute a saved-winner replay. Affected-only matched
benchmarks and sustained reset/cancel/soak still follow under prospective
admission, separately from this read-only review.

References: [existing Mode1 review](MODE1_SOURCE_REVIEW.md),
[actual-work contract](ACTUAL_WORK_TELEMETRY_CONTRACT.md),
[Carry audit](CARRY_REUSE_AUDIT.md), [performance report](N04_FINAL_PERFORMANCE_REPORT.md),
and [Q121-16.7 plan](../../../upgrade/implement.md#q121-16-7).
