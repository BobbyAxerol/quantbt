# Atomic cumulative correction groups on recorded orders

The public Rust `recorded_orders` route accepts an
`OrderExecutionRecordedCorrectionGroupV1` for two or more corrections on one
cumulative order. The group declares the source clocks, the last committed
quantity-bearing report and the revised total through that report. Each
member names its previous report, economic timestamp, cumulative sequence
and actual financial replacement. Member quantities are the revised
snapshot totals after all earlier members in the same group.

The native owner validates every member against the original revision,
accepted limit price and monetary root. It checks the final cumulative
history and the group's final reserve against revised balances and
positions. It publishes one corrected client receipt at the actual
received time. The receipt carries the net lot and fee changes. Individual
prices stay on the linked audit operations. Retrying the same group leaves
its original receipt and booked effects intact.

| Native controls | Observed result |
| --- | --- |
| Two spot purchases redistributed to the earlier fill | Two original fills, two linked correction roots and one receipt. The final book has Available 97,193, Reserved 1,000 and base 200. The net lot change is zero and the fee adjustment is −13. |
| Cumulative cutoff, member limit price or reserve funding fails | Neither correction root commits. The account and public order reports retain the preceding state. |
| Linear reductions with isolated and pooled cross | Individually applying the first resize would exceed the order limit. The combined changes close the intended quantity. The two physical actions have net PnL −10 and +5, with fees of 3 each. |
| Delayed correction and earlier confirmation | Only the second owner qualifies at time 35. The first is complete after actual client delivery at 38. Both closed actions produce net −5, fees 6 and win rate 50%. |

The source, directly installed wheel and installed wheel built from
sdist each passed 406 selected tests, including eight group controls.
The Rust engine passed 1,039 tests with 12 ignored. Product accounting
passed 47 and the recorded-order integration suite passed eight.
Fresh processes restored four current checkpoints and one preceding
single-correction checkpoint. The older native wheel refused grouped
typed ingress, component ingress and append. The rejected append kept
the original stream state.

Build, test and restore scratch was reclaimed. The two byte-identical
core wheel paths share one verified file, returning 2,363,392 bytes.
Both custody reads matched all 1,428 pinned paths. Historical full
artifact custody remains open.

The capability is `order_recorded_correction_group_v1`. Groups are scoped
to one cumulative order, admitted spot accounts and linear reduce-only
accounts. The successors qualify named working spot and cross-order profiles.
[Working spot](RECORDED_SPOT_REDUCTION_GROUP_REPORT.md).
[Cross-order batches](RECORDED_CORRECTION_BATCH_REPORT.md).
General product-claim restatement, outcome/import/restore and native
margin/partial/async/FX/hedge outside the qualified profiles remain open.
Q121-16.7 and 16.8 remain open. Older Rust boundary evidence remains
unavailable. Nautilus remains opt-in for owned stops, and OHLC/OLHC remain
declared simulation paths. CI and release await approval.
[Structured result](recorded_correction_group_result.json)
