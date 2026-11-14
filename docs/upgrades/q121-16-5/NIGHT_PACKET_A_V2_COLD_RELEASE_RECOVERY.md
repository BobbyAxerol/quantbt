# Packet A V2 Cold Release-Order Recovery

The first actual G01control ran once and saved complete native packet, plain
financial/public JSON and manifest before the oracle assertion. It stopped on
posting_metadata. Packet manifest SHA256:
`259fddac6374cc1c1218e4bba310797222f2885719cb564ca341b3ae67c50de8`.

Cold comparison found exactly two differing arrays: posting_metadata and
posting_counts. All other getters, complete traces/frontiers and both histories
matched the authored oracle. The arithmetic and terminal wallet were unchanged.
The authored `_release` helper reused negative `_reserve`, putting Available
before Reserved. The canonical release contract debits Reserved then credits
Available; source `rust/crates/quantbt-engine/src/account/native_currency/operations.rs`
lines457--458independently states that order. The oracle now writes those literal
release rows in canonical order; no sorting, amount/tolerance or raw-data change.
New tests check bucket order/conservation and reject swapped posting rows.

The original FAIL, packet and debit remain unchanged. Cold recovery must qualify
that same packet, never rerun its account. Getter ownership was not reached in
that process; mark it unmeasured there and use separate remaining same-class
nonempty controls for the ownership witness, not a fabricated recovered getter.

## Same-Dispatch Terminal Ordinals

The subsequent G01future account also saved complete output, then stopped in
the oracle's unique-ordinal binding. The model had incorrectly assigned a unique
ordinal per terminal report. `orders/metadata.rs::order_ordinal()` derives it
from dispatched_count, while `orders/matching.rs::order_match()` fills multiple
orders within the same dispatch and `orders/fills.rs` uses that ordinal for each.
Thus TP and retry stop may have distinct order/report IDs and the same terminal
ordinal. Authored ordinals now name dispatch events; consistency and strict
ordering across distinct dispatches remain checked. A negative test rejects
different ordinal values for those same-dispatch terminal rows. No runtime,
report, amount, clock or tolerance change. The original future packet requires
cold qualification, not rerun. Both original FAILs and native debits remain intact.

The subsequent cold audit also exposed the corresponding SELL posting-order
assumption: SpotFill debits the spent base currency before crediting quote,
while the old table always put quote first. `native_currency/operations.rs`
lines248--311establish spent/received by side and call spend before credit.
The authored trade helper now keeps debit-before-credit for both BUY and SELL;
tests require this for every literal/future/default trade. The two saved G01
trees are compared field-for-field cold, without ignoring/sorting postings.
