# RI Phase 12 — OMA scoped checkpoint and rollback evidence

RI authenticates OMA receipt commit `b79f0bb` and the exact OMA
candidate `e1842fa`. It checks six compressed/raw archive identities
against Q121 `fd80034` and rechecks the four original working-order
checkpoints on recorded producer, direct and rebuilt roles. All roles
agree on suffix operations 220 and 255, callback clocks
`[17, 18, 23, 31, 34]`, terminal clocks `[34, 31]`, the signed audit
and action outcome, and zero remaining reservations.

Campaign, package cash budget and STP have identical economic
prefixes, suffixes and receipt traces on their own generations.
RI rehashes all six packets and verifies nine same-generation
matches and nine native foreign-root refusals across the three
roles. Each refusal leaves the target frontier unchanged. The
`/112` rollback uses its original exact core/native pair.

The custody audit revalidates 97 pins, including the OMA cleanup
inventory and both retained nonpass attempts. RI uses zero scratch
and reads the sealed records without new execution. These checks
qualify the named OMA-12 tuple and leave final RI rollback and
broader signed campaign and independent review with their owners.

The coordination check on Q121 `a886322` plus its in-progress
maintenance change and OMA `b79f0bb` finds two overlapping hunks in
`orders/risk/maintenance.rs`. Q121 owns maintenance admission and
the response clock. OMA owns its modeled book inputs and affected
partial-close, deficit, cash and fee regression. A later shared
candidate needs coordinated resolution and reruns. The OMA tests
here retain the approved `/122` binding.
[Machine receipt](ri-full-closure-p12-oma-checkpoint-rollback-readback-130.json)
