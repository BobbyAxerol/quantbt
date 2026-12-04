# P-EXEC Cold Qualification; Installed Continuation Held

**Disposition: saved P-EXEC packet cold PASS; installed continuation HOLD.**
Owner approved [the narrow recovery](RUNTIME_COLD_RECOVERY_REGISTRATION.md).
The 13 November 2026 grant remains17:19:09--18:19:09UTC/900command seconds;
no old deadline, cost, count, failure or output cap was reset.

## Completed Qualification

The oracle now checks the two accessible levels valid and four replaced,
zeroed audit levels invalid for this exact sealed snapshot fixture. It still
requires every retained level's identity, quantity, price, epoch, sequence
and clock. No raw output, engine, Rust or financial convention changed.

| Gate | Actual result |
|---|---|
| Fresh collection/pure | 29 nodes / 29 PASS |
| Existing P-EXEC source controls | 19 PASS within those 29, not additive |
| New saved-packet/controller controls | 10 PASS within those 29 |
| Architecture | PASS |
| Complete saved-packet cold audit | PASS |
| Fresh identity/installed consumers | NOT_RUN, held before launch |
| Additional accounts/proposals | 0 / 0 |

Positive cold checks cover all accounting, balances/buckets, posting journal,
fills/prices/lots/clocks, parent and children, book masks/tombstones, source
consumption, queues and residual reservations. Six negative mutations cover
both valid/invalid masks, identity, displayed/consumed quantities and clock.
The fixture yields three fills, quote spent511, cash19489, base5, NAV19989.
One account was executed in the predecessor; none was rerun here.

Immutable predecessor manifest:
`e72c4d67d5f927522b9a83e2102f952f25120d2911f284839eda3fee7c2df081`.
Its original FAIL remains unchanged. New cold result:
`.maturin/q121-16-8/attempt-001/runtime-actual-04/cold-result.json`.
New entry has931pins, SHA-256
`b298d8158d601832a4d5849334d6e23d47ea43c30fec8a185bac9102e528aff4`.
Four command receipts total7.026135786s, plus31.421745894s predecessor
command/cleanup cost. Metadata, authoring wall and final cleanup are separate;
these numbers do not reset the unchanged900s cap. Peak owned RSS81428480B.

## Independent Review Blocks Installed Launch

A read-only reviewer identified two controller defects before identity launch:

1. The new entry uses `SEALED_COLD_RECOVERY_NOT_EXECUTED`, but the existing
   installed worker requires `SEALED_NOT_EXECUTED`. Preserve the accepted
   schema status and carry recovery provenance in a separate field.
2. Live scratch accounting omits still-held predecessor scratch. Its26777248B
   must be included in the unchanged512MiB guard, not just cleanup inventory.

No failed identity/account attempt was knowingly launched. Independent
metadata inventory finds total actual scratch/targets53112832B, below536870912B;
this shows no actual overflow, not a correct enforcement implementation.
Existing29PASS do not cover or waive these review findings. The reviewer is
closed. Owner approval was requested for a bounded controller successor with
tests/fresh seal, retaining the old entry and all PASS/FAIL/costs; not assumed.

## Resource Custody

Disposable roots remain exactly the two registered scratch directories and
the two exact existing installed targets. They are held for that decision,
not declared cleaned or recertified. No account worker is running from this
lane. Final host PID/cwd/fd/maps/hash checks and cleanup remain mandatory;
no phase exit or full installed certification is claimed. No build, network,
optimizer research, CI, push, release or production/accounting change occurred.
See [predecessor report](RUNTIME_FIXTURE_RECOVERY_REPORT.md) for original custody.
