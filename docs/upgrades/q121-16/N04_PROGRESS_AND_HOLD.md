# N04 - Fixed Controls, Measured Hotspot And Qualification Hold

## Current Disposition

Current:11 fixed accounts retained; exact encoder/account ablation PASS, no
full-WFO speedup claim.405 nodes qualified via139 unaffected PASS reuse plus266
fresh PASS; three APF source tests and architecture PASS.
[Ablation](N04_ENCODER_ABLATION_REPORT.md). Fresh P-TA admitted/running28x128.
Carry forecast37313.792709s exceeds remaining N04 wall: HOLD, no lower trials/
horizon/headroom. Failure checkpoint below stays historical, not changed to
PASS.17-cell public timing/APF work and final closeout remain pending.

Runtime custody is `.maturin/q121-16-7/attempt-001/night-n04-02` (initial import
failure separately retained in `night-n04-01`). Source and economic authority:
[package](NIGHT_EXECUTION_PACKAGE_2026_11_13.md#n04-fixed-performance-protocol),
[registration](N04_PERFORMANCE_REGISTRATION.md),
[hotspot/ablation](N04_HASH_OPTIMIZATION_REGISTRATION.md).

## Controls Actually Executed

Original ETHUSDT pack, rolling730D and registered params, one fresh original
account per cell, zero optimizer proposals. Carry is score retention, TA
minimal; complete returned evidence retained before assertions. Times below
are instrumented descriptive partitions, not comparative public benchmarks.

| Cell | Compile s | Execute/reduce s | Archive/report s | Fills | Closing NAV |
|---|---:|---:|---:|---:|---:|
| TA IS0 |0.073330|0.091578|1.151865|1904|19420.527109|
| TA IS13 |0.068612|0.086796|1.258462|1846|19505.911029|
| TA IS27 |0.082385|0.097633|1.141660|1678|18096.117960|
| TA forward0 |0.060337|0.020302|0.063719|91|20226.218773|
| TA forward27 |0.077594|0.027003|0.077069|88|19727.043026|
| Carry IS0 |0.072403|5.121664|23.185948|54|24071.724652|
| Carry IS13 |0.079108|16.693703 profiled|22.345391|206|20814.456294|
| Carry IS27 |0.075060|6.253861|22.405611|190|20295.326031|
| Carry forward0 |0.130050|0.406135|0.804932|12|19997.040195|
| Carry forward27 |0.083526|0.259820|0.729232|2|20015.968718|

All carry metric statuses VALID. Currency/scorer/account conventions remain
recipe-specific; this table does not compare TA and carry economic edge.
IS13 is profiled and excluded from uninstrumented forecast. Market loading,
imports and command-guard work are additional, recorded separately. Archiving
the complete control packet is not the same work as a search trial's retained
daily measurements/history; no23s-per-trial claim is made.

## Measured Hotspot And Proposed Change

Carry IS13 retained pstats attributes11.988 of16.692 profiled seconds to five
request-identity traversals; native `advance_orders` contributes2.316s.
The draft optimization reuses per-call frozen field-layout/key encodings and
bounded immutable atom bytes. It does not skip any traversal/value, use global
state, alter identity schema or bypass pre/post/scorer provenance checks.
Exact stream/digest/rejection parity and financial control11 are still required.
No native/Rust source changed; no native build has been launched.

## First Divergence And Safe Stop

Fresh405-node collection PASS. The suite reached146PASS then stopped at
`test_pinned_finder_rejects_foreign_and_unpinned_resolution[namespace-_quantbt_native-native_root]`.
The synthetic fixture asks PathFinder to resolve a namespace child while its
parent package is absent from `sys.modules`, raising KeyError before the
intended explicit reject assertion. Full traceback and JUnit remain immutable.
No benchmark worker/account ran as part of this pure test.

N01 used2 successors, N03 used3 including the owner's newest exception, and
N04 used1 import successor at that checkpoint: global6/6. An additional fixture successor was
requested and subsequently approved in
[the explicit second N04 successor](N04_NAMESPACE_SUCCESSOR_02.md). Global7/6
is an owner-authorized exception, not an unchanged-cap PASS. Source/encoder and
control11 subsequently PASS as above; no automatic successor remains. Final
artifacts still require N05 qualification.

## Remaining Work

If separately approved: qualify the corrected fixture and uncompleted source
nodes, architecture, five-pair descriptive hash comparison and control11 exact
financial/measurement parity. Refresh B2 identity while preserving B1. Admit
full studies only from the fixed-control distribution/headroom and remaining
six-hour/resource budget; do not lower trials/folds/horizon to fit. Complete
the registered17 matched workloads and APF costs only after source gates.
P-EXEC needs an exact registered request before using the final control slot.
Retain old27 timing INCONCLUSIVE; no universal speedup claim.

N04 stage clock remains09:38..15:38 UTC and21600 command seconds. All costs,
failed scratch, old artifacts and scientific evidence remain charged/protected.
No cleanup or final N04 exit is claimed by this progress document. Main env,
services, private alphas and original snapshots have not been modified.
