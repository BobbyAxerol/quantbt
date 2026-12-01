# Cumulative recorded order handoff

The `/125` wheel refused detached handoff while cumulative reduce-only
orders were still working. The continuous recorded route had a
well-defined book before and after the correction. The V6 successor now
carries the sealed order lifecycle, report mode, execution lineage,
reservations, and the pending receive frontier. It advertises
`financial_imported_cumulative_order_history_v1`.

A correction of an inherited fill prices the new reservation from the
same native financial history used for the correction. The actual
correction and reserve changes commit in the successor journal. The
checkpoint compares retained order histories against the sealed prefix
and checks new reports against their original or current monetary links.
Inherited reports retain their original client receipt times.

Existing terminal receipt-only requests retain their established profile
and claim behavior. To keep cumulative lifecycle history after every order
is terminal, include the new capability in the original owner's handshake.
Segment and receipt capture use the same original request authority.
The first package attempt incorrectly captured terminal cumulative history
for receipt-only requests and failed 15 existing tests. The corrected
package reuses the same successful native wheel and retains that failed
attempt as evidence.

| Cut | Confirmed filled lots | Working leaves | Reservation on the corrected order |
| --- | ---: | ---: | ---: |
| Before correction | 1 | 2 | 20 |
| After correction | 2 | 1 | 10 |
| After the next fill | 3 | 0 | 0 |

Both isolated and pooled cross finished with cash counts 92 and 105,
fees 6, net PnL -3 and win rate 50%. The two actions completed at 32 and
31. A cumulative fill behind the retained confirmation was rejected with
matching partial native balances, positions and postings. A second detached
owner retained the pending confirmation without replaying the correction.

An explicit request to retain terminal cumulative history enabled one
authorized batch to revise two expiry claims after detachment. Both
margin profiles finished with zero open claims, net
PnL 32 and zero new original fills in the restored suffix.

## Local qualification

Eight new cases and the 15 previously failing controls passed from source.
A total of 197 cases ran successfully from the
current direct wheel. The rebuilt sdist wheel had identical bytes.
Its separate clean installation and import verification took
6.20 seconds. Separate processes restored
two cumulative checkpoints and one `/125` settlement checkpoint. With the
current core and older native wheel, both import entry points rejected the
new authority. Rust passed 1,095 tests, with 12 ignored. The module ownership
gate passed.

Cleanup confirmed 23 temporary roots absent.
It reclaimed 308,797,440 tmpfs bytes and
4,767,744 bytes of identical wheel storage and
verified 1,993 retained hashes.

## Scope

The certificate covers recorded V6 linear reduce-only working orders with
cumulative reports and the opted-in terminal expiry batch above. A detached cut at 7 with
a raw opening-fill account receipt due at 8 still requires full-state
restore. At this cut the cumulative order handoff itself is present.
General outcome and durable restore, native liquidity, async, FX, margin
and hedge compositions remain open. Historical Rust lacks boundary evidence.
Nautilus remains opt-in for owned stops. OHLC/OLHC are declared simulation
paths. Q121-16.7 and 16.8 remain open. CI and release await approval.
[Structured result](imported_cumulative_order_handoff_result.json).
