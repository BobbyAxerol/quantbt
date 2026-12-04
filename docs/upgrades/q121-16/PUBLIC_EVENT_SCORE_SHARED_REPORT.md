# Shared Public Event Score: Source Qualification

19 November 2026 UTC. Baseline `ff4dd20`.
**SHARED_SCORE_SOURCE_LIBRARY_QUALIFIED / PUBLIC_WFO_AND_FULL_P0_OPEN**.
[Admission](PUBLIC_EVENT_SCORE_SHARED_ADMISSION.md),
[machine evidence](public_event_score_shared_result.json),
[approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Purpose And Actual Changes

The chronological execution owner must not silently replace the objective's
metric estimator when integrated into WFO. Native MET V2 and the established
public event scalar score have different observation populations and formulas.
They remain separate, explicitly selected contracts over the same committed
account observations; neither recalculates trades or replays an equity path.

The existing Rust reactive reducer moved into the shared engine metric layer.
The old FFI module re-exports that same implementation, not a second calculator.
An optional `public-event-scalar-score-v1` plan is prepared once per immutable
market/window and reused across candidate requests. It has its own request
identity, annualization and pandas-microsecond elapsed-time convention. The
existing native-reactive nanosecond convention remains the default there.

Two confirmed defects are corrected in source:

- `FullSession.set_metric_contract` now preserves the explicitly selected
  zero-base return policy after validation. Failed validation is atomic.
- The metric fingerprint now distinguishes a nondefault zero-base policy;
  the exact default-policy encoding is unchanged.

Public legacy callback execution also now rejects a non-full prepared window
before creating an account. Previously that loop accepted the bounds but ran
the entire tape. This prevents a wrong-window score; it **does not implement
windowed callback execution or certify financial WFO**. That integration remains
required before claiming support.

## Metric Meaning

| Aspect | Preserved Public Scalar Convention |
| --- | --- |
| Population | Daily returns when at least two observed daily closes exist; otherwise bar returns, including the initial zero |
| Zero previous equity | Keep a zero return in the legacy population, including post-liquidation tails |
| Annualization | Caller trading days for daily samples; prepared median positive bar interval for bar fallback |
| Variance | DDOF 1 |
| Sortino | Downside mean-square over negative samples; established zero/infinite cases retained |
| Omega / profit factor | Established no-loss infinities retained, not replaced by native MET V2 zeros |
| CAGR | Existing public duration, short-horizon, nonpositive-equity and clipping conventions retained |
| DD duration | Counts observed underwater daily closes, not continuous peak-to-recovery elapsed time |
| Trade/activity fields | Historical position-state/change count and bar-side hit rates; **not** closed-trade count or net realized trade win rate |

Native fill count remains a separate field. This work does not fix the remaining
official closed-trade/campaign reporting obligation by relabeling old metrics.

## Executed Evidence

| Gate | Current Result |
| --- | --- |
| Python pure/preflight | 129 unique PASS: 12 no-account window gates, 6 scalar-reduction controls and 111 routing controls |
| Domain library | 61 PASS |
| Engine library | 677 PASS, including 12 new policy/metric controls and 10 relocated reducer/work controls |
| Execution library | 128 PASS, including 8 new integrated policy cases and 2 metric-identity controls |
| FFI library | 172 unique PASS: 149 exact-binary successes retained plus 23 environment-blocked nodes completed separately |
| Rust union | 1,038 unique named nodes, none ignored; relocated tests are not added again as new coverage |
| Formatting / architecture | PASS; no architecture threshold changed |
| External Python/native financial requests | 0; Rust library tests do execute synthetic financial transitions |
| Wheel producers / optimizer / study reruns | 0 / 0 / 0 |

The tests distinguish daily/bar populations, no-loss/flat/negative returns,
bankruptcy tails, custom trading days, negative epochs, submicrosecond clocks,
calendar overflow, duplicate finalization and measured reducer observations.
Integrated requests compare complete financial outputs with scoring off/on,
score/audit retention, local clocks, source mismatch, runner reset and fresh
accounts. A rejected foreign request leaves the correct runner usable.

For the integrated flat-price round trip, both policies retain equity `999.92`,
fee `0.08` and two fills. Its historical activity count is three, demonstrating
why activity must not be reported as two closed trades. For the genuine opening
margin-failure control, both retain equity path `[1000, 999.24, 0, 0]`, liquidation,
and all four score observations; public CAGR is -100% and three daily returns
remain represented. No exit-first exception or disabled liquidation was added.

## Retained Failures And Limits

The first compile failed on six test-array slice coercions; no Rust tests ran.
Two cold retention harness failures (syntax and exact compiler target name)
are retained. Already copied binaries were hash-verified, not rebuilt.
The first FFI process had 149 PASS and 23 failures because embedded Python
could not find the existing NumPy dependency. After adding the explicit venv
site-packages path, only those 23 nodes ran. No production source changed in
that recovery. A cold census parser failure was recovered from the original
libtest failure footer, successful node list and exact collected roster, with
no additional unit or account execution. All original logs and costs remain.

The 129 Python nodes were run once and their exact Python dependency hashes
checked after the Rust-fixture recovery. The current 1,038-node Rust union is
not a claim of one wholly successful unfiltered FFI invocation.

There is no current-wheel/public/installed or whole-WFO certificate for the new
score policy yet. Remaining work includes typed FFI/cache/public/WFO consumption,
actual supported-window execution, native scoped cancellation, public multi-TP,
venue profiles, closed-net-outcome reporting, original 16.7 performance/soak and
16.8 final artifacts. No default promotion, speed claim, CI or release.

## Resource Exit

Only this admission's inactive compiler/pytest scratch may be removed after
host PID/FD/maps checks and two protected-file hash passes. Exact exercised
binaries, all source preimages, logs, FAILs and prior artifacts remain retained.
Actual bytes, command costs, sampled RSS and cleanup/custody are recorded in the
linked machine evidence; command time is not total task time or a speedup claim.
