# N04 - Final Matched Performance And Bounded Study Disposition

## Current Result

**ALL_REGISTERED_TIMING_MEASUREMENTS_COMPLETE / PERFORMANCE_PARTIAL / CLEANUP_PASS.**
This report supersedes the current-status paragraphs in the earlier
[progress](N04_PROGRESS_AND_HOLD.md) and
[study checkpoint](N04_STUDY_AND_TIMING_CHECKPOINT.md); their historical failures
and observations remain unchanged. It is not a whole-guide or release-ready PASS.

Authority: [fixed protocol](NIGHT_EXECUTION_PACKAGE_2026_11_13.md#n04-fixed-performance-protocol),
[registration](N04_PERFORMANCE_REGISTRATION.md),
[cold continuation](N04_COLD_CONTINUATION_ADMISSION.md), and
[launch-guard successor](N04_CONTINUATION_LAUNCH_GUARD_SUCCESSOR.md).
Current structured measurements, all result/receipt hashes, source binding,
cost ledger and holds: [closeout JSON](NIGHT_LOCAL_CLOSEOUT_RESULT.json).
Source branch is `feat/v1.2.1-economics-apf`; no CI, network, push or release.

## Actual Work And Comparability

- All 17 public workloads completed the original sample design: three warmups,
  20 measured warm calls and five fresh-process cold calls per arm.
- Total successful public calls: **1,428**, including 153 warmups, 1,020 measured
  warm calls and 255 complete cold calls. One extra interrupted cold attempt is
  retained with unknown completion; total possible attempts is **1,429**.
- WFO Mode 1--5 benchmark calls each contain 16 registered finite-space attempts:
  **6,720 benchmark proposal slots**, separate from the fresh P-TA study's 3,584.
  These small benchmark fixtures do not replace the mature causal study.
- B0 is the frozen published core 1.2.0 / native 0.4.3 arm. B1 is the frozen
  pre-optimization 1.2.1 source with native 0.4.4. B2 is the current 1.2.1 source,
  same exact native wheel, after the one request-identity optimization.
- All **873 current entry pins** match after execution. No observed financial,
  contract or recorded work-field difference was found in the 34 comparisons.
  Missing counters are still missing, not inferred zero or certified equal work.
- Warm timing covers `case.call`; fixture/import preparation and result evidence
  collection are separate worker fields. Cold process-to-sample includes
  startup/fixture/evidence. Full cell wrapper time also includes staging,
  resource checks and custody. Do not label a 200-second cell wrapper as a
  200-second engine call.

The callback timeout was too short in lane08. Its FAIL remains:
901.606737 seconds, guard exit -9, 69 complete warm and seven complete cold calls.
The approved lane010 continuation reused those calls, ran only eight missing
cold calls and used exactly one explicitly allowed unknown-cold replacement.
It ran **zero new warm calls**. Cold observations span process epochs and are
descriptive; the censored attempt is not silently dropped from the work ledger.

## Statistical Gates

Exactly 20 ordered warm pairs, paired nonwrapping moving blocks of four,
16,384 draws, PCG64 seed 731, linear quantiles and two-sided 95% per-cell
intervals. These are timing intervals, not economic intervals or simultaneous
all-route superiority. Limits remain p50 <=1.05, p95 <=1.10, maximum RSS <=1.10.
PASS requires the timing points and CI upper bounds within limits and complete
work support. Missing counters force overall INCONCLUSIVE even when a latency
subgate is PASS or REGRESSION. No trimming, new repeats or threshold changes.

| Comparison | PASS | INCONCLUSIVE | Overall REGRESSION |
|---|---:|---:|---:|
| B2 / B0 | 4 | 13 | 0 |
| B2 / B1 | 2 | 15 | 0 |
| Total | 6 | 28 | 0 |

**Do not read the last column as absence of regression evidence.** Mode 1
B2/B0 has a latency-only REGRESSION: p50 ratio 1.106559, CI
[1.066604, 1.153291], above the 1.05 margin. The overall gate is INCONCLUSIVE
because callback/command/fill counters are unavailable. No financial divergence
was observed, but the latency finding remains an unresolved performance item.

## All Workload Results

Ratios below are candidate/baseline; smaller is faster. p50/p95 are point
estimates, not sufficient by themselves for PASS. Full intervals and missing
field counts are in the linked JSON and authenticated original result files.
B2 p50 is the measured public-call median in milliseconds.

| Workload | B2 p50 ms | B2/B0 p50 / p95 (gate) | B2/B1 p50 / p95 (gate) | B2/B1 peak RSS ratio |
|---|---:|---|---|---:|
| bounded_package | 12.403 | 1.1296 / 1.0524 (INCONCLUSIVE) | 1.1277 / 1.3691 (INCONCLUSIVE) | 0.9994 |
| generic_callback | 8428.035 | 0.5696 / 0.6113 (PASS) | 1.0033 / 1.0541 (INCONCLUSIVE) | 0.9981 |
| generic_high_churn | 16424.938 | 0.7749 / 0.8083 (PASS) | 0.9979 / 1.0309 (PASS) | 0.9985 |
| intrabar | 202.454 | 1.0821 / 1.0700 (INCONCLUSIVE) | 1.0266 / 0.8628 (INCONCLUSIVE) | 0.9990 |
| numeric_every_bar | 329.226 | 1.0057 / 0.8954 (INCONCLUSIVE) | 0.9498 / 1.0897 (INCONCLUSIVE) | 1.0001 |
| numeric_high_churn | 455.384 | 1.0312 / 1.0742 (INCONCLUSIVE) | 0.9669 / 0.9394 (INCONCLUSIVE) | 0.9934 |
| options | 1240.952 | 0.9979 / 0.9154 (PASS) | 1.0214 / 0.9253 (INCONCLUSIVE) | 0.9953 |
| pct_transition | 318.566 | 1.0597 / 0.9908 (INCONCLUSIVE) | 1.0138 / 1.0248 (INCONCLUSIVE) | 1.0004 |
| plot_report | 543.552 | 1.0053 / 0.9945 (INCONCLUSIVE) | 1.0228 / 1.1202 (INCONCLUSIVE) | 1.0021 |
| shared_portfolio | 77.531 | 0.9424 / 0.9523 (INCONCLUSIVE) | 0.9788 / 0.8130 (INCONCLUSIVE) | 1.0041 |
| static_commands | 207.063 | 0.8540 / 0.8338 (PASS) | 0.9718 / 0.7730 (PASS) | 0.9998 |
| target_units | 285.574 | 0.9652 / 0.9639 (INCONCLUSIVE) | 0.9561 / 0.9338 (INCONCLUSIVE) | 1.0007 |
| wfo_mode1 | 831.017 | 1.1066 / 1.1167 (INCONCLUSIVE) | 0.9908 / 0.9695 (INCONCLUSIVE) | 1.0000 |
| wfo_mode2 | 827.558 | 1.0705 / 1.0991 (INCONCLUSIVE) | 1.0550 / 1.1561 (INCONCLUSIVE) | 0.9983 |
| wfo_mode3 | 789.310 | 1.0097 / 0.9850 (INCONCLUSIVE) | 0.9914 / 0.9523 (INCONCLUSIVE) | 0.9994 |
| wfo_mode4 | 1091.811 | 1.0034 / 1.0458 (INCONCLUSIVE) | 0.9609 / 0.9868 (INCONCLUSIVE) | 1.0003 |
| wfo_mode5 | 717.796 | 1.0603 / 1.2913 (INCONCLUSIVE) | 1.0139 / 1.1873 (INCONCLUSIVE) | 1.0051 |

The original 27 Q121-15 INCONCLUSIVE records remain historical, separate from
these 28 new comparisons. Generic callback, generic high churn, static commands
and options pass against B0; high churn and static commands pass against B1.
This is a non-regression gate result in these fixtures, not proof that the
request-identity optimization caused those B0 improvements.

Against B1, slower point estimates remain visible: bounded-package p50 +12.77% /
p95 +36.91%; plot/report p95 +12.02%; Mode 2 p50 +5.50% / p95 +15.61%;
Mode 5 p95 +18.73%. Their intervals and/or work support do not establish a
qualified regression, but neither do they establish no regression.
Generic callback B2/B1 p50 ratio 1.003304 and p95 1.054103 have CIs
[0.979920, 1.056823] and [0.970541, 1.180503]: INCONCLUSIVE, not a speedup.
All observed peak-RSS ratios are below 1.10; maximum RSS is descriptive without CI.

## APF Fresh, Prepared And Cached JSON

Four cells, five descriptive repeats per section and arm, zero financial replays.
B0 is NOT_COMPARABLE_CAPABILITY_ABSENT, not zero cost. The fresh/prepared/result
hashes agree within every cell, and B1/B2 identities agree at each row count.

| Arm / rows | Fresh median s | Prepared median s | Cached to_json median us | Peak process RSS MiB |
|---|---:|---:|---:|---:|
| B1 / 2048 | 15.309359 | 0.328867 | 5.345 | 433.94 |
| B1 / 384 | 3.389799 | 0.074251 | 6.498 | 255.34 |
| B2 / 2048 | 14.990773 | 0.355670 | 5.610 | 434.43 |
| B2 / 384 | 3.398659 | 0.063254 | 5.802 | 257.29 |

`json_readback` is the harness's historical section name for cached
`result.to_json()`. It is **not** a filesystem read/parse benchmark. JSON text
generation/identity checking outside each measured call and full-result
retention are not included in those microsecond cached-call figures.
Prepared requests use an authorized retained analysis result; they are not fresh
APF analyses or simulated account executions. Each cell records one analysis,
five analysis-cache hits, three normalizations and zero financial replays.
At 2,048 rows there are three cache evictions, not silent unbounded retention.
The five repeats do not support the 20-pair inferential gate or a universal
speedup claim. B2 prepared-2,048 median is slower than B1; retain that trade-off.

## One Optimization, Not A Method Change

Only the measured immutable request-identity encoder hotspot was changed.
The per-call bounded cache reuses frozen field/key/atom encodings, never skips
values, and does not share mutable account/order/model/RNG state.
[Independent stream and account ablation](N04_ENCODER_ABLATION_REPORT.md)
retains byte/digest/rejection parity and one full carry IS control:
54 fills, NAV 24,071.72465237, exact native/score result parity.
Kernel median 0.755729 -> 0.514823 seconds is about 1.47x for that kernel.
The single execute/reduce observation 5.121664 -> 5.024114 seconds is not a
whole-study speedup. No second hotspot or native rebuild was performed here.

## Mature P-TA Study And Economics

The fresh P-TA Mode 4 study completed 28 monthly folds, rolling 730D IS,
128 attempted trials/fold, legacy TPE seed 731 and unchanged Ridge V1.
Attempts: **3,584 = 1,959 COMPLETE + 1,625 PRUNED**. Guarded time 456.690296
seconds; public workload 452.515132 seconds; peak owned RSS 1,517,215,744 bytes.
Four final-account replays are additional counted work, not optimizer proposals.

All 28 origins have paired valid/activity witnesses. Actual mature fit/rank:
15 origins over 425 days, using at least 12 matured origins before each fit.
Thirteen fallback folds retain the anchor. Original engine account and
native/applied score/audit replay parity pass in the scope recorded by the study.

| Population | Mean R | IS contribution | Mean Q | Q helps / hurts |
|---|---:|---:|---:|---:|
| All 28 folds | -0.227175 | +0.485476 | -0.712651 | 7 / 8, plus 13 unchanged |
| 15 mature, changed folds | -0.424060 | +0.906222 | -1.330280 | 7 / 8 |

R = anchor decay - selected decay; Q = selected forward - anchor forward;
R = IS contribution + Q on the same four-operand mask. This study does not
show mean forward improvement. Both policies have positive forward Sharpe at
6/15 mature folds and 10/28 overall; no rule requires every fold positive.

Continuous final equity is 18,986.234578 -> 19,202.496122 from 20,000;
daily-grid max DD 8.674970% -> 7.633573%. These different estimands do not reverse
negative fold-Q. The full account includes the declared initial flat training
period, 1,582 daily returns, not only the 28 forward months.
Accepted selected-Q is negative at 8/15 mature origins; acquired-witness macro
MSE 15.7641 versus zero-prediction reference 14.6721 is not a full-pool oracle.
Supplemental fold fills/fee/exposure fields remain UNAVAILABLE, not zero.
No economic CI was registered for this fresh study: NOT_ESTIMATED; no retune or
economic-promotion claim. Full economics/measurement limitations remain in the
[study checkpoint](N04_STUDY_AND_TIMING_CHECKPOINT.md#economics-is-not-a-timing-gate).

## Resource And Failure Ledger

76 command receipts, **9 FAIL_RETAINED**, guarded subtotal 7,521.182661 seconds.
Every command path/hash/status/cost is in the closeout JSON. Add final cleanup
13.201896 seconds and a conservative 180-second read-only reporting/validation
allowance: **7,714.384557 / 21,600 seconds**. This is not the six-hour wall clock:
authoring, approval waits, N05 interleaving and report work also consume wall.
N04 clock remains 09:38--15:38 UTC, 16:38--22:38 Asia/Saigon, 13 November.
Maximum measured owned RSS across commands is 1,517,215,744 bytes, below 2 GiB.
Post-command resource minima are discrete observations, not continuous minima.

Final host cleanup checked **171 PIDs / 7,621 protected files / zero busy**.
Only nine registered N04 scratch/staging roots were removed. Removed allocation:
115,286,016 bytes; actual observed free-space delta: **+113,311,744 bytes**.
Those are different measurements, not two savings to add. Scratch remaining: 0.
Retained N04 evidence was 137,674,752 bytes at cleanup, below 224 MiB; the new
tracked handoff forecast is 128 KiB within remaining package budgets.
Source, original data, exact wheels, all failed/successful rows, logs and archives
are preserved. Staged arms have been removed and are not currently installed.
Cleanup is operational PASS, not financial/performance qualification.

## Remaining Required Dispositions

1. Fresh full carry study: **NOT_ADMITTED**, forecast 37,313.792709 seconds does
   not fit this N04 wall. Do not substitute the earlier 10,887.957862-second run.
2. Full P-EXEC fixed-policy control: **NOT_REGISTERED / NOT_RUN**.
3. Missing public work counters, noisy cells, Mode 1 legacy latency finding and
   independent full-study meta-off/on performance remain unqualified.
4. N03 joint APF replay and N02 exact ingress/observed-calibration holds are
   separate. Local N05 artifacts do not close them.
5. No new independent memory-soak or complete all-domain/full-study claim.
   The preserved tests/observed RSS are scoped evidence, not those missing tests.

No more benchmark/account retry is authorized by this report. Closing the
overnight measurement round does not close mandatory performance/release gates.
A next proposal must choose which held claims to execute, explicitly exclude
or retain, with owner approval and a new finite admission rather than resetting
the old clocks or relabeling these results.
