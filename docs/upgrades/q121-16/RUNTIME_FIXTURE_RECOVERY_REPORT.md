# Fixture Recovery And P-EXEC Cold Stop

**Disposition: source gates PASS; P-EXEC cold oracle FAIL_RETAINED.**
This is the approved two-loader recovery, not whole-phase acceptance.
The original grant remains 13 November 2026, 17:19:09--18:19:09 UTC,
900 command seconds including predecessors. No deadline or count reset.
See [registration](RUNTIME_FIXTURE_RECOVERY_REGISTRATION.md) and the
[unchanged predecessor failure](RUNTIME_ACTUAL_PREPARATION_REPORT.md).

## Verified Work

Only the two approved mock loaders changed: both now provide the real
`runtime_custody` helper, preserving the retention and save-order assertions.
The create-only controller preserves original source and verifies all other
test functions by AST before dependency-valid reuse.

| Gate | Result |
|---|---|
| Fresh collection/qualification | 24 nodes / 24 PASS |
| Historical dependency-valid PASS | 58 reused, not rerun |
| Architecture | PASS |
| Offline exact wheel/sdist staging | PASS / PASS |
| Zero-account origin/identity | PASS / PASS |
| P-EXEC | One account executed; full packet saved; cold oracle FAIL |
| Installed wheel/sdist consumer rosters | NOT_RUN / NOT_RUN |

Entry: `.maturin/q121-16-8/attempt-001/runtime-actual-03/entry.json`,
928 source pins, SHA-256
`b140ed2c7d9c843efd223992d97f8c8425ff96de02a7af53a12274e4f59d583d`.
Eight command receipts total 26.151662586 seconds; predecessor command/cleanup
cost 5.270083308 seconds is also charged. These are not total authoring wall
time or a waiver of final metadata/cleanup reserve. Peak owned RSS 209428480 B.
One financial/native invocation, zero proposals; no account retry.

## Cold Diagnosis, Not A Replacement PASS

Full saved packet manifest SHA-256:
`e72c4d67d5f927522b9a83e2102f952f25120d2911f284839eda3fee7c2df081`.
`complete_output=true`, exception null, no capture errors. The saved amounts
are cash 19489, base 5 and NAV 19989, with three fills and quote spent 511 in
the fixture's native units. The oracle passed the preceding amount, posting,
fill and parent checks before rejecting `final book identity/validity`.

Read-only source/packet diagnosis finds six retained levels: two current
levels have valid=true; four replaced, zeroed audit tombstones have valid=false.
The existing oracle wrongly requires all six masks true. Rust snapshot
replacement retains old rows; `snapshots_at` marks inaccessible rows invalid.
The emitter preserves those masks. Identity/epoch/sequence match on all six.
Separate cold inspection also finds three consumptions/five lots, zero gaps,
zero queue counters and no residual reservations. This inspection does not
replace a successful execution of the complete corrected cold oracle.

No oracle repair or qualification rerun was made after this first new failure.
The proposed narrow recovery is source-derived mask expectations, negative
controls and re-audit of this packet, never another P-EXEC account. Only after
owner approval and PASS may the two still-unused installed consumers run.
Every existing FAIL, complete packet and account debit remains immutable.

## Resource Custody And Remaining Work

The registered wheel/sdist targets and current scratch are temporarily held
for that pending recovery; no background worker remains from these commands.
This is not a cleanup PASS or phase exit. Final host PID/cwd/fd/maps checks,
protected-hash verification and exact-inventory cleanup are still required.
All exact artifacts, production/Rust/accounting/objective/defaults are unchanged.
No rebuild, network, CI, push or release. Broader acceptance holds remain.
