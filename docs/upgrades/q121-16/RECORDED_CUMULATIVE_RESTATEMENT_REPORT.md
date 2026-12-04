# Restating an older recorded cumulative fill

The Rust recorded-orders endpoint can now correct the quantity of one older
actual fill after later cumulative reports have committed. The source must
provide an `OrderExecutionRecordedRestatementV2` with the previous report ID,
the original sequence and economic timestamp, an actual financial correction,
the last quantity-bearing report ID in `through_report_id`, and the new total
at that point in `through_quantity_lots`.

The owner checks that changing the named fill produces the declared total and
leaves later actual fill amounts intact. It checks the affected snapshots
against their accepted order revisions. The original inputs, receipts and
financial roots are retained. The corrected total, balances, fees, inventory
and remaining reserve commit together. A working order completed by the
correction uses the downstream economic time and the actual correction
knowledge clocks. A correction to a terminal order preserves its terminal
lifecycle. An exact retry produces one correction receipt.

| Native control | Verified result |
| --- | --- |
| Increase an older spot fill to two lots, leaving one of four lots working | Quote Available 96,185, quote Reserved 1,000 and base 300. The original later fill keeps its operation and fee. |
| Bust an older spot fill while working, or after terminal completion | Quote total 98,990 and base 100 in both cases. The working order retains reserve of 2,000. The terminal order has zero reserve. |
| Append a new fill and revise the same older fill again | Three original fills and two corrections. Quote Available 95,050, Reserved 2,000 and base 300. |
| Reprice a downstream snapshot after an earlier amount restatement | The price/fee correction uses the effective cumulative amount. Four actual lots remain, with Available 95,308 and Reserved 1,000. |
| Physical linear V6 on isolated and pooled cross | Owners reconcile to net −8 and +5 with fees of 3 each. At time 35 one action is closed. The original confirmation arrives at 38. Both actions then qualify, with net −3 and win rate 50%. |
| Invalid source authority, amount, actual replacement, overfill or conflicting retry | The request stops at the rejected event and the committed book remains intact. |

The refusal fixture deliberately charges 20 native fee counts outside the
order's declared fee reserve. Those fees leave 980 of the requested 1,000
funded and 97,000 available. The first test run assumed the full reserve.
The final assertions preserve the actual funded remainder and both runs
are retained.

This typed capability is `order_recorded_cumulative_restatement_v2`. The
earlier record type still supports its existing contracts. A change to more
than one monetary root in the same source correction needs a separate atomic
contract with authority for all affected fills.

The source, directly installed wheel and installed wheel built from sdist
each passed 398 selected tests. These include 21 new controls and all 377
from the preceding qualification. Fresh installed processes read five
current checkpoints and one preceding V1 checkpoint. The readback
reconciles inherited fills, physical suffix fills and delayed client
receipts. The predecessor native wheel refuses the V2 request through
typed ingress, direct component ingress and stream append. The existing
stream state remains intact after the rejected append.

The Rust engine passed 1,035 tests with 12 ignored. Product accounting
passed 47 and the Rust recorded-order integration suite passed six.
All test and build scratch was reclaimed. The identical core wheels share
one file under both verified paths, returning 2,363,392 bytes. Historical
full artifact custody remains open.

General outcome ownership, imports and restore, arbitrary partial liquidity,
native margin, async, FX and hedge across unsupported profiles remain open.
Sections 16.7 and 16.8 remain open. Older Rust boundary evidence is missing.
Nautilus remains opt-in for owned stops. OHLC/OLHC remain declared simulation
paths. CI and release await approval.
[Structured result](recorded_cumulative_restatement_result.json)
