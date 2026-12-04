# Combined Hedge Cold Projection Recovery

Within the [admission](COMBINED_HEDGE_QUALIFICATION_ADMISSION.md) and owner's
[completion recovery authority](COMPLETION_EXECUTION_CONTRACT.md), retain the
original final-reducer FAIL and all three completed accounts. Each account's
independent fill, fee, wallet, NAV, callback/deadline oracle already passed.
No account, installer, optimizer, engine or request may be rerun or changed.

Full saved-packet comparison found exactly two differing paths: `carry_visited`
28/29 and `order_ids` column5 (`terminal_economic_ordinal`) 72/76 and96/100.
These are not a fill, money, report ID, clock or command discrepancy.
Source `account/carry/orders/dispatch.rs` increments visited once per dispatched
input; `metadata.rs::order_ordinal` uses dispatched_count*4 without liquidity.
`observed.rs` preserves a prior logical report's ordinal on an exact retry.
One extra transport event therefore shifts subsequent terminal provenance by4.
The exact original raw ordinal values and complete packets remain retained.

Prospective cold successor: require exactly one additional visited event;
require each terminal ordinal to advance by exactly4 and no working-order
ordinal change; compare the first five ID columns, terminal clocks/masks,
logical report IDs/quantities/times/fees, every other native financial field
and all callback decisions/actions exactly. No broad metadata skip or clock
normalization. Existing explicitly excluded optional actual-work/history
remain disclosed. Add helper positives and negatives for identity/ordinal/
working-state corruption, then audit the saved packets and architecture.

Same90minute deadline, source600s/runtime900s/whole2400s and resource/output
caps apply, including all prior FAIL costs. Original3owner debit stays3;
successor grants zero finance/build/network. Genuine oracle/test/custody
preimages and exact changed-source seal are retained before patching.
