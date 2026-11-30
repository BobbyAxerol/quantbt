# Atomic correction batches across recorded cumulative orders

`OrderExecutionRecordedCorrectionBatchV1` joins at least two distinct
cumulative orders under one source event in the Rust `recorded_orders`
route. Each `OrderExecutionRecordedCorrectionLegV1` names its own last
committed quantity report, revised total and one or more actual fill
replacements. The native owner checks the identity, quantity, price,
economic time and monetary root of each replacement against that order.

The financial journal applies the whole batch atomically. It releases the
superseded working holds in the preview before funding any replacement.
Each successive spot reduction reserve uses the remaining unreserved
settled base after debts and earlier holds. An untouched order's token
stays outside that capacity. The original lot and maker/taker fee bounds
apply to every working remainder. The linear owner checks the affected
orders' aggregate remaining reduction for each physical position.

Each affected order produces one receipt at the source received time.
The receipt retains its own lot and fee deltas. The native account delta
appears once on the first receipt for that physical account. Other receipts
for the same account leave its received balance intact. The V6 report joins
the original monetary roots and receipts by source event and order. Exact
retries preserve the original order, cash and report history.

| Actual controls | Observed book and report |
| --- | --- |
| Two working spot reductions in the same account | Quote Available is 103,300. The orders reserve 105 and 210 base counts. Each client receipt observes the same quote balance at 29. |
| The quantity correction completes one order and voids the other's fill | Filled deltas are +1 and −1. Quote Available is 103,200. The still-working order holds 315 base counts. |
| The orders use separate spot accounts | Quote Available is 102,100 and 81,200, with the base holds of 105 and 210 under their actual owners. |
| Interest or a payable leaves one missing base count, or the second order has a stale frontier | Neither correction commits. The original three fills, quote 103,000 and both original holds remain. |
| Both spot orders receive actual fills after restore | Two correction receipts at 29 and actual fill receipts at 34 and 36. Quote Available is 106,900 with zero base or holds. |
| Linear terminal reductions under isolated and pooled cross | Native net PnL is 11 and −9 with fees of 4 and 2. At time 32 both await receipt. Each closes at 37 with its own dispatch. The closed population has net PnL 2, fees 6 and win rate 50%. |

The same 461 tests pass from current source, the direct core wheel and a
core wheel built from the sdist using the exact candidate native wheel.
They include 15 batch controls. The initial fixture run is retained with
two incorrect receipt-count expectations and six cases with colliding IDs.
The corrected fixtures use distinct event IDs and check the two receipts
at their shared timestamp separately.

A fresh installed process restores four current checkpoints and the `/113`
single-correction checkpoint. Each spot restore commits two suffix fills.
The linear restores commit zero, and `/113` commits its one expected suffix
fill. Component and envelope-mapping ingress also reproduce the terminal
spot book. The preceding native wheel refuses typed ingress, component
ingress and append before changing the existing owner.

Rust passes 1,039 engine tests, 47 product-lifecycle tests and eight
recorded-order tests. The ordinary engine run leaves 12 dedicated financial
roster controls ignored. Architecture and documentation checks pass.
All 11 disposable scratch paths are absent. Sharing the storage of two
byte-identical core wheels reclaimed 2,363,392 filesystem bytes. Both
custody reads verified 1,439 pinned hashes. Historical full archive custody
remains open.

The typed capability is `order_recorded_correction_batch_v1`. The single
correction and single-order group records retain their schemas. The named
controls cover ordinary recorded spot reductions and terminal linear
reductions on separate physical accounts. General package, algorithm,
depth and product-claim compositions,
imported ownership, outcome and restore, and broader native margin, partial
liquidity, async, FX and hedge remain open. Q121-16.7 and 16.8 remain open.
Older Rust boundary evidence remains unavailable. Nautilus remains opt-in
for owned stops. OHLC/OLHC remain declared simulation paths. CI and release
await approval.
[Structured result](recorded_correction_batch_result.json)
