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

High-churn generic callback, numeric reactive controls, static/target/pct-equity,
shared portfolio, intrabar, bounded package, options, all five public WFO modes
and reporting have their own registered rows. Final-source warm/cold completion,
APF fresh/prepared costs and resource synthesis remain open at this checkpoint.
Earlier short/noisy fast-route results remain retained and INCONCLUSIVE; they
are not silently promoted to PASS or used as the final-source matrix.

Cold means a fresh interpreter, not a flushed operating-system page cache.
The registered five cold samples are descriptive and do not replace the warm
twenty-pair gate. APF new capabilities have no B0 implementation; unavailable
is not a zero-cost or passing comparison. APF research costs retain the exact
Q121-14 request and five descriptive repetitions, not a new economics study.
