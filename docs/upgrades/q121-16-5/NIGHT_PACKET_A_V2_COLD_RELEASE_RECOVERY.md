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
