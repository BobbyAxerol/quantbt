# Recorded linear futures expiry and owned order retirement

On `/114`, an expiry could close a native position while its reduce-only
order still reported two working lots and held 20 settlement counts. A
later authorized correction to a pre-expiry fill then failed because the
order still had a working remainder against a flat native account. The
incumbent produced both results under isolated and pooled cross margin.

The explicit `expiry_retire_orders_v1` product event books the settlement
and releases every affected working reservation in one native financial
journal. The recorded gross order owner retires orders for that physical
account and instrument. It preflights the account and order receipts as
one publication sequence before either money or lifecycle can commit.
The account receipt delivers the settlement and released cash once. Each
retired order has a separate `Expired` receipt at the supplied receive time.

| Native witness | Literal result |
| --- | --- |
| Product expiry before the later correction | Position zero and two terminal unfilled lots. Settlement available turns from 70 with 20 reserved into 90 with zero reserved. The 16-count claim has 11 remaining after the recorded first payment. |
| Expiry known at 16 or 17 with a receipt at 18 | Both use economic expiry 16. A late availability clock does not replace the economic cutoff or the client receipt. |
| Late authorized correction | Effective filled lots increase from two to three out of four while working remains zero. The terminal unfilled count becomes one. |
| Original funding and later claim reclassification | Funding entitlement retains three lots and actual revised funding cash of −6 native counts. The claim can retain a three-count receivable or become a three-count payable after an overpayment. The later recorded payment settles it. |
| Shared margin with a working order on another physical account | The other account's one working lot and its one-lot position remain live. |
| The order receipt exceeds capacity | Original position, working order and hold remain. The settlement operation and claim are absent. |

The final V6 actions under both margin laws preserve fees, actual FX
fixings and their individual terminal receipts at 32 and 33. The named
receivable and overpayment outcomes report two closed actions, a 50% win
rate, 12 reporting units of execution fees and 14 units of funded cost.
Their total net PnL is −27 and −36 respectively.

The same 514-test roster passes on source, the direct core wheel and a
core wheel built from the sdist with the exact candidate native wheel.
It contains 13 expiry retirement controls and the preceding 461 tests.
The first fixture run is retained. Its expectations needed the actual
FX basis, the applicable limit of three order reports and the original
fill receipt that shares the expiry receipt timestamp.

Fresh installed processes restore four product checkpoints and one `/114`
checkpoint. The product checkpoints cover both margin laws before expiry
receipt delivery or after claim restatement. Each executes the two actual
FX suffix fills. The supplementary same-account control verifies two
released holds, settlement Available 90 and three receipts under one
expiry event. The preceding native wheel refuses typed and component
preflight and append before any change to the existing owner.

The Rust suites pass 1,039 engine, 47 product-lifecycle and eight
recorded-order tests. The ordinary engine run leaves 12 dedicated financial
roster controls ignored. Architecture and documentation checks pass.
All 12 disposable scratch paths are absent. Sharing the storage of two
byte-identical core wheels reclaimed 2,367,488 filesystem bytes. Both
custody reads verified 1,446 pinned hashes. Historical full archive custody
remains open.

The new kind uses the ordinary expiry payload `(account, instrument,
fixing, pending)`. The typed capability is
`order_recorded_linear_product_expiry_retirement_v1`. Select the new kind
when the supplied expiry should terminate the recorded orders for that
position. The ordinary `expiry` record retains the historical result
for sessions that supply separate order lifecycle facts. The capability
covers ordinary recorded linear future orders with gross margin and an
explicit expiry. General product/order correction batches, native
liquidation, shared package ownership, imported outcome and durable
restore, and native margin/partial/async/FX/hedge beyond qualified profiles
remain open. Q121-16.7 and 16.8 remain open. Older Rust boundary evidence
remains unavailable. Nautilus remains opt-in for owned stops and OHLC/OLHC
remain declared simulation paths. CI and release await approval.
[Structured result](product_order_expiry_retirement_result.json)
