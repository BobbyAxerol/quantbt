# Q121-15 Public Performance

Status: **MEASUREMENTS_COMPLETE / PERFORMANCE_OWNER_REVIEW**, not a phase
exit or release certificate. No performance threshold has been waived.
Frozen registration: [test_execution_plan.json](test_execution_plan.json).
See [qualification boundaries](qualification_boundaries.md) and
[optimization scope](optimization_ablation.md).

## Comparators

| Arm | Identity | Meaning |
|---|---|---|
| B0 | Published core 1.2.0 / native 0.4.3, verified wheel members | Public historical comparator |
| B1 | Source `cd50883` and exact pre-patch Q121-12 native binary | Entry to this phase |
| B2 | Current reviewed source and compatibility-fixed native artifact | Local candidate, not a new public release |

The candidate native wheel SHA-256 is
`8dedbb1051c03a45d963a888eddf4f0a4f449e41a137fca05db4e3f6199b4f6c`;
its extension SHA-256 is
`c8c298b6a927aae3d390a1397c9521fdda0a7de8ef95076590e309344b380d59`.
Exact source trees, loaded module paths, factories, financial buffers, counters
and thread-pool observations are retained per sample. Comparisons do not pool
smoke, instrumented, cold or different-source measurements.

## Completed Warm Workload

Generic callback, 100,000 bars, low churn, minimal retention; twenty paired
triplets split into two bounded shards, each with three disclosed warmups.

| Comparator | Baseline p50 | B2 p50 | p50 ratio, 95% interval | p95 ratio, 95% interval | RSS ratio | Gate |
|---|---|---|---|---|---|---|
| B2/B0 | 15.2627 s | 9.2366 s | 0.6052 [0.5932, 0.6413] | 0.6128 [0.5836, 0.6454] | 1.0062 | PASS |
| B2/B1 | 17.3941 s | 9.2366 s | 0.5310 [0.5161, 0.5541] | 0.5281 [0.5004, 0.5531] | 1.0301 | PASS |

Financial buffers, callbacks, commands and actual fills match in all twenty
pairs. Each threshold is evaluated independently; faster callback execution
does not certify the remaining routes. The full source-bound evidence is
`.maturin/q121-15/attempt-001/public15-benchmarks/warm-generic-low-complete/aggregation.json`.

High-churn generic callback also completes20paired triplets, with25,000actual
fills/commands per run. Four shards retain36separate warmup rows; warmups and
the earlier interrupted partial study are excluded from measurement aggregation.

| Comparator | Baseline p50 | B2 p50 | p50 ratio, 95% interval | p95 ratio, 95% interval | RSS ratio | Gate |
|---|---|---|---|---|---|---|
| B2/B0 | 20.9916 s | 16.8836 s | 0.8043 [0.7796, 0.8186] | 0.8038 [0.7554, 0.8233] | 1.0169 | PASS |
| B2/B1 | 23.4546 s | 16.8836 s | 0.7198 [0.7061, 0.7396] | 0.7268 [0.7081, 0.7513] | 0.9830 | PASS |

Financial buffers and actual counters match. Source:
`public15-benchmarks/warm-generic-high-complete-v2/aggregation.json`.

## Measurement Completion

All 17 primary workloads have 20 final-core warm pairs and five cold samples
per arm. APF fresh/prepared requests are complete at both registered sizes.
Financial hashes match throughout; all recorded WFO lineage hashes also match.
Earlier smoke, partial and superseded-source studies remain retained and are
not pooled into the final matrix. Resource/cleanup status is separate.

Of 34 warm comparisons, seven PASS, 22 are inconclusive because historical
actual counters are unavailable, and five have inconclusive timing intervals.
Descriptive timing-only reanalysis does not upgrade any of these gates.

Cold means a fresh interpreter, not a flushed operating-system page cache.
The registered five cold samples are descriptive and do not replace the warm
twenty-pair gate. APF new capabilities have no B0 implementation; unavailable
is not a zero-cost or passing comparison. APF research costs retain the exact
Q121-14 request and five descriptive repetitions, not a new economics study.

## Additional Completed Warm Rows

Each row below has twenty pairs on the final production source. Ratios are
B2 time divided by baseline time; lower is faster. Command success means
measurements were retained, not that every statistical gate passed.

| Workload | B0 p50 | B1 p50 | B2 p50 | B2/B0 Gate | B2/B1 Gate |
|---|---|---|---|---|---|
| Numeric every-bar, 100k | 348.264 ms | 334.337 ms | 330.971 ms | PASS | PASS |
| Static commands, 100k | 214.472 ms | 237.843 ms | 246.740 ms | INCONCLUSIVE | INCONCLUSIVE |
| Options, 1k snapshots | 1321.389 ms | 1320.758 ms | 1299.555 ms | INCONCLUSIVE | PASS |

Static-command point estimates are slower: p50 ratio1.1505 versusB0 and1.0374
versusB1. Its respective p95 ratios are1.2066 and1.1090; wide confidence
intervals cross the frozen boundaries. These are not reported as no-regression
PASS, nor offset by the faster generic callback. The raw final-source summary
is `public15-benchmarks/warm-fast-final/summary.json` in the retained lane.

## What The WFO Timing Fixture Means

The registered matched five-mode performance fixture is a complete public
`walk_forward.backtest` with4,096daily bars and16TPE attempted proposals in a
finite16-point space. Duplicates remain; this is not an exhaustive grid. It
uses global selection, native-prepared WFO off, execution reuse off, full trial
ledger and compact financial retention. Mode2 uses its declared proxy scorer;
the other modes use endpoint scoring. These settings are identical across arms.

Consequently these timings do not certify mature-meta latency, arbitrary
strategies, the best available prepared/batch configuration, causal retraining
speed or every sampler/profile combination. Those contracts have separate
functional, maturity, RNG and information-rights evidence. Mode5 timing is
full-development calibration, not independent OOS. No new native-currency WFO
route is timed or inferred from a terminal balance.

## Additional Final-Core Warm Measurements

Each row has20 matched repetitions; p50 values below are public-call milliseconds.
Financial hashes match. WFO lineage, ask/tell order, duplicates and pruning
also match. Missing historical counters remain unavailable, not inferred zeros.

| Workload | B0 p50 ms | B1 p50 ms | B2 p50 ms | Full gate |
|---|---:|---:|---:|---|
| WFO Mode1 | 889.73 | 936.47 | 931.12 | INCONCLUSIVE: counters |
| WFO Mode2 proxy | 933.84 | 847.29 | 917.88 | INCONCLUSIVE: counters |
| WFO Mode3 | 947.24 | 908.34 | 906.07 | INCONCLUSIVE: counters and latency interval |
| WFO Mode4 | 1192.12 | 1160.17 | 1185.18 | INCONCLUSIVE: counters and latency interval |
| WFO Mode5 | 799.38 | 748.81 | 765.22 | INCONCLUSIVE: counters and latency interval |
| Plot/report | 602.80 | 567.37 | 570.43 | INCONCLUSIVE: counters and latency interval |

Mode3/4/5 and reporting retain the original20-pair timing intervals even when
counters are absent. Their descriptive latency/RSS-only classifications do
not replace the overall counter-unavailable gate. Report p95 ratios are1.1688
versusB0 and1.1399 versusB1, with intervals crossing the frozen limits; faster
median versusB0 is not a tail-latency PASS. Sources:
`public15-benchmarks/warm-wfo12-final/summary.json` and
`public15-benchmarks/warm-wfo345-report-v2/summary.json`.

The six extended rows also retain their actual point estimates, including
slower p50 for target-units and pct-equity; no callback speedup offsets them.
Their source is `public15-benchmarks/warm-extended-final/summary.json`.

## Retention Amendment

The original64MiB guard failure remains retained; partial Mode3/4 samples from
that failed command do not enter the completed replacement study. The owner
approves [96MiB retained only](retention_amendment_v2.json), without changing
RSS, scratch, disk reserve, methods or performance gates. Exact pin deduplication
preserves83 paths/hashes and recovers4,472,832 allocated/available bytes. Failed
JUnit remains intact. The worker's64MiB logical per-result output ceiling is
distinct from the amended96MiB total on-disk lane budget; it remains unchanged.

## APF Fresh And Prepared Request Costs

Same Q121-14 three-run request, train128,1,024draws/seed731, five descriptive
repetitions per section. Canonical outputs match acrossB1/B2 and across each
repeat. There are zero financial replays. B0 has no APF implementation and is
not assigned zero cost or a passing comparison.

| Rows/run | B1 fresh p50 | B2 fresh p50 | B1 prepared p50 | B2 prepared p50 |
|---|---:|---:|---:|---:|
| 384 | 4.1951 s | 3.4666 s | 298.588 ms | 66.534 ms |
| 2048 | 22.1726 s | 16.1307 s | 21.0945 s | 338.9998 ms |

At2,048rows, both arms retain exactly14,816,525cache bytes under the unchanged
budget. B1 records6analyses/18normalizations/23evictions; B2 records1analysis,
3normalizations,5analysis-cache hits and3evictions. B2 reauthorizes before
returning an existing result, avoiding redundant input/panel work that displaced
the reusable result. It does not skip authorization, alter the bootstrap or
replay finance. Observed process peak492.81MiB(B1) versus464.36MiB(B2) is
descriptive, not a20-pair memory gate. The prepared request is62.23x faster on
this identical repeated request, not on changing requests or full WFO runs.

Sources are `apf-{384,2048}-{B1,B2}.json` in the retained lane. New observations
also flush compact per-repeat hash/timing witnesses before final output, outside
the timed public call. Original B1/384 historical measurement stays unchanged;
this five-repeat cost study is not paired into the registered fast-path gate.

## Complete Warm Matrix

`IC` = unavailable historical actual counters; `IN` = timing interval crosses
the registered limit. Both mean INCONCLUSIVE, not PASS or proof of regression.
Gate columns are B2/B0 then B2/B1. Ratios below one are faster; p50 alone
does not decide the gate. Full p95, confidence intervals, RSS, cold timings
and evidence hashes are in [the machine-readable summary](performance_summary.json).

| Workload | B2 p50 ms | p50 B2/B0 | p50 B2/B1 | Gates |
|---|---:|---:|---:|---|
| bounded_package | 12.540 | 0.9580 | 0.9733 | IC/IC |
| generic_callback | 9236.642 | 0.6052 | 0.5310 | PASS/PASS |
| generic_high_churn | 16883.615 | 0.8043 | 0.7198 | PASS/PASS |
| intrabar | 193.574 | 1.0481 | 0.9984 | IC/IC |
| numeric_every_bar | 330.971 | 0.9503 | 0.9899 | PASS/PASS |
| numeric_high_churn | 505.708 | 1.0684 | 1.0036 | IN/IN |
| options | 1299.555 | 0.9835 | 0.9839 | IN/PASS |
| pct_transition | 358.051 | 1.1866 | 1.1285 | IC/IC |
| plot_report | 570.427 | 0.9463 | 1.0054 | IC/IC |
| shared_portfolio | 81.245 | 0.9552 | 1.0056 | IC/IC |
| static_commands | 246.740 | 1.1505 | 1.0374 | IN/IN |
| target_units | 310.114 | 1.0899 | 1.0253 | IC/IC |
| wfo_mode1 | 931.119 | 1.0465 | 0.9943 | IC/IC |
| wfo_mode2 | 917.884 | 0.9829 | 1.0833 | IC/IC |
| wfo_mode3 | 906.074 | 0.9565 | 0.9975 | IC/IC |
| wfo_mode4 | 1185.175 | 0.9942 | 1.0216 | IC/IC |
| wfo_mode5 | 765.220 | 0.9573 | 1.0219 | IC/IC |

Point estimates for pct-equity, static commands and target units are slower;
they are not hidden or offset against callback/APF gains. Working-RSS ratios
use maximum pre/post sampled process RSS, distinct from kernel high-watermark
and the separate owned-process resource guard. These repeated-run observations
are not an unlimited-duration leak proof. No native-currency WFO or mature-meta
speed claim follows from the five-mode timing fixture described above.
