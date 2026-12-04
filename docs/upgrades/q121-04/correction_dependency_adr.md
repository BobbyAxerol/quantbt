# Q121-04 Source-Linked Financial Corrections

Status: accepted for the explicit financial request v1; no public default change.

## Decision

Keep the original operation tape, IDs, supplied source revisions and committed
knowledge frontier. A correction must identify an earlier financial operation,
preserve its physical scope/product kind and advance its revision. An unrelated
operation with a reused source ID cannot masquerade as a new fill.

Restate only financial facts on the cold path from the certified opening state.
Later fills retain their actual quantities and prices; recompute their basis and
realized cash under the corrected predecessor. Independently supplied interest,
funding, fees and capital facts retain their own authority. Apply the difference
to current state at correction availability; do not rewind historical callbacks,
matching, RNG or market observations.

Resource controls belong to the original facts. Exhausted reservations cannot
erase later actual fills or create cash on a later release. A zero-quantity
replacement is a bust; an explicitly supplied surviving fee is still a fact.
The original as-observed trace and correction posting remain separately visible.

## Boundaries

Derived carry/settlement/attribution entitlement needs a declared dependency and
its own authorized replacement in Q121-05/06/11/13. This financial restatement
does not assert that an external provider's downstream records are complete.
Cross-account/product changes and nested corrections are refused by v1.
Postcommit failure preserves the committed watermark and poisons unsafe reuse;
it never restores a prefill state or retries an uncertain operation as new.

## Evidence

The final pure-Rust suite includes nine focused correction/numeric regression
tests in `q121_correction_regressions.rs` and the account transaction controls in
`q121_currency_ledger.rs`. Native tests cover same-source revision rejection and
linked replacement. Red-before/green-after receipts are retained, including fee
reservation exhaustion, surviving later fills, correction causation and voids.
See [the phase report](phase-report.md) for exact source and artifact bindings.
