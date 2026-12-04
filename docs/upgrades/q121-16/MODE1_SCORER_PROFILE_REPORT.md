# Mode1 Fixed-Request Profile Results

15 November2026UTC. **PASS_SCOPED_FIXED_PROFILES; MATCHED_REGRESSION_STILL_OPEN**.
[Admission](MODE1_SCORER_PROFILE_ADMISSION.md),
[inventory successor](MODE1_SCORER_INVENTORY_SUCCESSOR.md),
[complete index](mode1_scorer_profile_result.json).

## What Actually Ran

Published B0 core1.2.0/native0.4.3 versus pinned current source1.2.1 and exact
qualified native0.4.4`e18239bc...`. Original public4096daily synthetic BTC
fixture/account/funding/fee/slippage; fixed amplitude0.4/period20, no optimizer.
Each arm executes first-fold365-row IS,184-row forward and independent4096-row
final account. Four original folds are constructed, not searched. The final
fixed signal is not the old selected/stitched WFO result. CURRENT is not the
historical B2source state. Six accounts total, no retries or qualified timing
samples. Two zero-account arm surfaces and27current cold nodes/architecture PASS.

Full requested scalar reports and final account fields were saved through the
shared lossless packet writer/readback before assertions, without JSON array
expansion. Per-role intents, original input/signal packets, profiles, exact
imports, request dispatches and every receipt remain. Both arms record exactly
one direct-target dispatch per role, no denied operation or optimizer dispatch.
This diagnostic does not manufacture full legacy work counters.

## Accounting And Scope

All three pairs have **exact economic parity**. Scalar checks include final
equity/positions, complete metrics, liquidation and the scorer metric map;
final-account checks include complete equity/returns/positions/fees/funding/
margin, capital and liquidation fields. Version/source/cache IDs are not money.
This is original-route fixed-request parity, not a mature WFO or alpha claim.

## Profile Evidence

Times below are one instrumented call each, in milliseconds. They are not
warm paired repeats, confidence intervals or speedup/threshold verdicts.

| Function / role | B0 | CURRENT | Interpretation |
|---|---:|---:|---|
| Native`execute_typed`, IS365 |0.2235 |0.3297 |One native pass; one sample cannot diagnose binary regression. |
| Native`execute_typed`, forward184 |0.0731 |0.0629 |No basis to blame Rust matching from this pair. |
| Native`execute_typed`, final4096 |0.7182 |0.7045 |Native kernel is small within these fixed public calls. |
| Scalar`full_report`, forward |0.0092 |0.0090 |Copies the existing metric map, not a heavy reporting pipeline. |
| `compute_performance_metrics`, forward |1.5177 |1.6984 |Metric computation is earlier inside scalar execution. |
| `build_tradable_matrix`, forward |2.0622 |2.9694 |Reachable pandas alignment plus Python per-row validation. |
| `build_tradable_matrix`, final |8.9889 |9.9971 |A concrete inherited hotspot; same body in both versions. |
| `prepare_funding`, final |9.0863 |10.5788 |Includes calendar conversion; financial semantics must remain. |

Cumulative rows overlap: do not add this table into an end-to-end total.
First IS incurs Numba sizing compilation/cache-load work:2.1064s B0 and0.6836s
CURRENT inside`_compile_for_args`. These are fresh process/path effects, not
steady-state WFO latency or proof that CURRENT improved by that difference.
The profiler-plus-statistics wrapper reports2.2420/0.7735s IS,13.8467/15.1145ms
forward and60.3945/60.1420ms final. Preparation and capture outside the operation
are additional command cost, not native execution latency.

Read-only exact-wheel/source comparison finds unchanged scorer, scalar report,
performance reducer, direct-target execution/preparation/cache/probe bodies.
`build_tradable_matrix` also has an identical AST. Therefore neither a reporting
rewrite nor a measured native slowdown has been established as the historical
Mode1+80.0246ms cause. The historical p50ratio1.106559 and its CI remain open.

## Next Supported Action

The ordinary zero-stale tradability path still loops in Python for every row.
A narrow vectorized zero-stale path is worth source/oracle qualification before
affected matched measurements. Preserve all alignment, missing/stale rules,
actual account outputs and the old nonzero-stale contract. It would remove an
inherited cost, not retrospectively prove the cause of the old regression.
Whole-call scheduler/optimizer work still needs authoritative measurement;
these three role shapes cannot replace the original full-study latency gate.

## Failures, Resources And Cleanup

Lane01retains24coldPASS/architecturePASS and stagingFAIL: five existing
`.egg-info`files outside the package code were included in an overly broad
inventory comparison. No account ran. Its denied surface launch also ran no
worker/account. Exact edited source preimages and every FAIL remain. Successor
compares sealed`src/quantbt`members and rejects additions/missing/changed code;
27current tests, stages, surfaces, six accounts and cold parity PASS.

All command receipts total31.650427s; two cleanup receipts add1.581252s within
the same900s cumulative budget/deadline. Host checks167then168PIDs and2034then
2270protected files PASS. Only registered inactive staging/pytest scratch was
removed: observed free gains15,994,880B and16,072,704B. Final free9,436,975,104B;
combined retained6,025,216B/32MiB at the last cleanup, two empty scratch parents
8,192B. Peak owned RSS339,226,624B, scratch16,084,992B. Source, artifacts,
complete inputs/outputs/profiles/FAILs/logs/env/cache remain; staging is no longer
installed. Later report/index writes create no scratch or deletion.

No production change/build/network/CI/release. Legacy owners, Mode1matched
regression, lossless current Carry study/phase-cost admission, reset/cancel/soak
and16.8remain mandatory. Q121-16.7 is not closed by these diagnostics.
