# Controller Unit Cold Recovery

The first retained cold attempt stopped at A01 before any account execution:
the complete default ledger matched, but the new-unit support did not match the
literal expected counters. Its input and FAIL remain unchanged. A bounded cold
diagnostic will save the complete mapped result before assertions, then identify
the exact support reason. No old result is rewritten or account repeated.

The diagnostic saved A01 in full and found no support reasons; all six literal
counts matched. Complete successor output identifies the actual failing case
as A07: execution ranges are not applicable, but the order contract does have
an observed command count of zero, not a missing command count. Correct that
literal oracle expectation, keeping the original packet and both FAILs. The
successor saves every result before checking it, reuses the
same original packet, and must independently reproduce all eight exact inputs
and default ledgers. A cold re-read is not an account retry.

Independent review COR-FUP-001 also found a valid unconfigured opening with an
unknown counter being rejected as contradictory. Accept unknown values through
the existing UNAVAILABLE path; still reject known nonzero unconfigured counters.
Add the exact negative/support boundary. Requalify the affected parametrized
test and default/new-unit source tests, retaining prior failures and costs.

This is the existing source/cold completion scope and original deadline/caps;
no finance, native producer, Rust, accounting, margin or recipe change.

The final metadata explicitly names the new execution unit in its aggregate
definition. A test caught an attempted incompatible leaf-authority spelling;
retain the shared `execution_owner.scored_bars` authority (no shared guard change)
and expose the precise unit/deltas through V4's existing explicit section.
Retain that source-test FAIL and requalify the final new-unit source.
