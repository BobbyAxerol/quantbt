# Completion Retained Evidence - Aggregate Reconciliation

15 November 2026 UTC, before the target-public producer or any new account.
**RETAINED_AGGREGATE_GUARD_GAP / NEW_PROSPECTIVE_GUARD_REQUIRED**.

Read-only inventory found 665,608,192 allocated unique file bytes in 125 sealed
16.6--16.8 completion lanes whose seal start is at/after the owner continuation
14 November18:13UTC. This exceeds the initial incremental256MiB allowance.
It is not an exact all-incremental peak: unsealed/preimage directories were not
in that first selection. Existing per-lane receipts and failed/negative evidence
remain unchanged. They do not certify that aggregate256MiB gate passed.

A broader no-follow, hardlink-deduplicated inventory of **all current and
historical non-scratch files** under `.maturin/q121-16-6`, `q121-16-7` and
`q121-16-8` found 912,265,216 allocated file bytes:431,403,008 /444,772,352 /
36,089,856 by phase. This deliberately includes more than the incremental goal
scope. It excludes directory allocation and scratch; admission must count those
explicitly rather than claiming this file total is the exact full peak.

Under existing owner auto-approval for documented resource recommendations,
retain the aggregate-limit gap as an operational exception, **not retrospective
PASS**, and adopt a prospective1.25GiB whole-three-phase non-scratch guard,
including directories and hardlink deduplication. Keep the new target-public
lane <=64MiB and scratch<=3GiB, disk>=5GiB plus remaining full lane forecast.
Fresh aggregate scans are required at entry/exit; monitoring may use the frozen
other-lane allocation plus this lane's current allocation because only the
registered lane is writable during its execution. Preserve all original files;
no account, sampler, measurement, scientific gate or output cap changes.

This envelope admits only the named target-public controls after all other
gates. It does **not** admit full Carry output or certify historical resource
compliance. The long study needs its own storage/time admission. Final16.8
handoff must include this retained exception, current usage and original budget;
never erase the exception by updating an old receipt or deleting test logs.
