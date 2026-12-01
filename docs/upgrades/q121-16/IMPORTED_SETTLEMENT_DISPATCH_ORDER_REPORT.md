# Same-timestamp correction and payment after a detached owner

The `/124` wheel rejected payment from a newly reopened linear expiry claim
when the authorized correction and payment shared a timestamp. The same
ordered facts succeeded on the uninterrupted owner. Payment at the
ordinary scheduled phase before the correction was invalid on both routes.

The native admission now checks the staged causal clock for an equal
timestamp. It honors the dispatch order established by microstep, a
dependency or source sequence. The native transaction then checks the
actual signed balance and posts the payment. Restored claims read committed
dispatch ordinals, since event IDs can sort in a different order. Root and
append rejection for payment ahead of correction leave the original book
intact.

| V6 margin in the control | Already paid or received | Latest total | New payment | Final reporting PnL |
| --- | ---: | ---: | --- | ---: |
| Isolated | 16 received | 8 receivable | 8 payable | -27 |
| Pooled cross | 16 paid | 8 payable | 8 receivable | -75 |

The detached and uninterrupted controls agree on cash, fees, funding and
win rate. The client sees the correction and payment on their original
receipt clocks. The focused tests place the payment event ID below the
correction event ID and restore after both operations have committed.
In separate installed controls, an attempted payment of 9 against a revised
balance of 8 was rejected. Its partial native balances, claim and raw cash
postings matched the correction-only control exactly.

## Local qualification

Eight focused cases and 169 direct installed cases passed. One new native
wheel was compiled. The core wheel and sdist were recovered from `/124`
after their source, producer dependencies and archive hashes were checked.
A clean install from the byte-identical sdist-built wheel took
6.17 seconds and shares the exact
direct regression. Separate processes restored both new accounting cases
and an earlier `/124` checkpoint. Rust passed 1,095 tests with 12 ignored.
The module ownership check passed.

Cleanup confirmed 9 temporary roots absent,
recovered 300,728,320 tmpfs bytes, and verified
1,896 retained hashes. The prior `/124` index
reference was updated after the native build-receipt seal was added to that
result.

## Scope

This proof covers recorded V6 incremental reduce-only orders and a sealed
native linear expiry claim with an authorized historical correction.
General outcome and durable restore, arbitrary native margin, liquidity,
async, FX, and hedge, and further strategy ownership remain open. Historical
Rust still lacks boundary evidence. Nautilus remains opt-in for owned
stops. OHLC/OLHC remain declared simulation paths.
Q121-16.7 and 16.8 remain open. CI and release await approval.
[Structured result](imported_settlement_dispatch_order_result.json).
