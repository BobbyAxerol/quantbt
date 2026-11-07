# Q121-15 Public Performance

Status: **MEASUREMENT_IN_PROGRESS**, not a phase or release certificate.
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

## Pending Measurements

High-churn generic callback, the five-sample cold matrix, remaining APF
fresh/prepared costs and final resource synthesis remain open at this checkpoint.
Numeric high-churn, target/pct-equity, shared portfolio, intrabar, bounded
package, all five WFO modes and reporting now have twenty final-core warm pairs.
Earlier short/noisy fast-route results remain retained and INCONCLUSIVE; they
are not silently promoted to PASS or used as the final-source matrix.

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
