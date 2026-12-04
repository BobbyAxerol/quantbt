# Carry Capacity - Approved Historical Dedup

15November2026UTC. **EXACT429GROUP_DEDUP_PASS / FULL_CARRY_NOT_ADMITTED**.
This supersedes only the pending-permission disposition in the historical
[capacity report](CARRY_CAPACITY_RECOVERY_REPORT.md); it does not rewrite that
report, its denial, original metadata or failed receipts.
[Execution](CARRY_DEDUP_APPROVED_EXECUTION.md),
[cleanup](CARRY_DEDUP_CLEANUP_ADMISSION.md),
[machine index](carry_approved_dedup_result.json).

## Actual Operation

The owner explicitly approved the sealed429groups/2611paths. All original
paths/content/SHA256remain readable;0644to0444/shared-inode metadata changes
were expressly approved. Original stats remain in the plan. Future editing
requires an independent copy, not chmod/write of an archived shared inode.

| Measurement | Result |
|---|---:|
| Completed groups / original paths |429 /2611 |
| Replaced duplicate paths / final canonical inodes |2182 /429 |
| Proved last-link file allocation released |3024433152B |
| Observed filesystem free increase during operation |3021918208B |
| Free immediately after operation |12440657920B |
| Helper read debit |7299684880B |
| Execution plus final verification |48.411032791s |
| Process peak RSS |94117888B |
| HostPIDs / protected pins checked |167 /7059 |
| Content mutations / financial calls |0 /0 |

The helper debit is not all source/dependency/readback IO. Full per-intent
journal, exact plan, source bindings and independent canonical hash checks
remain private. All2611paths were checked for size/read-only/shared inode;
each final canonical digest matches its group's original SHA256. Allocation
released and observed free delta are deliberately separate measurements.

## Failures And Qualification

The unchanged mutation helper retains its40source tests. Current successor
additionally passed6exact-roster negative/binding tests and architecture.
Earlier setup failure and two premutation resource failures remain, not PASS:
no mutation journal existed for them. A bounded nonmutating trace reached the
execution site through the imported entry at55MBpeak; the successful intent
used that entry and still enforced512MiB. The `-m` discrepancy has no certified
root cause. No RSS/output/accounting gate was relaxed or failed mutation retried.

All four synthetic scratch cleanups PASS with host/protected checks. Their
observed free deltas were-28672/+937984/+851968/+970752B; do not call every
cleanup a positive recovery. Original failures/logs/preimages/artifacts/envs
and the read-only memory diagnostic are retained.

Recorded custody plus inherited booking totals654.551677477seconds. An additional
300second conservative booking for source gates/seals, prelaunch failures,
read-only diagnostics and control/report reads gives954.551677477/1200seconds;
this is accounting allowance, not a measured benchmark. Original23:23:28UTC
hard stop is not reset; the retained-cap exception below is not waived.

## Remaining Gates

Cold storage suites279PASS/architecture did not complete the real revision
inspection: a redundant verifier attempted subprocess after IO denial. The
[narrow successor](CARRY_METADATA_DISPATCH_SUCCESSOR.md) fixes dispatch and
passes one no-decode regression, without changing any financial source.
Historical imports remain unverified; no model fit or optimizer was run.

Its additional cleanup stopped before deletion: combined retained reached
33906688B, above32MiB, while RSS41803776Bwas within cap. Preserve that failed
cleanup and all evidence; it is not one of the four successful dedup cleanups.
This operational retained overrun needs separate reconciliation/admission, not
a retrospective cap increase or a whole-package resource PASS. No real history
or account result is invalidated by this later source-test custody gap.

Actual-work/public metadata, full archive/RSS/journal/resource admission and
the unchanged28x128Carry study remain mandatory. The conditional6GiBplanning
scenario needs12348030976freeB including scratch/reserve; current free is only
narrowly above it, not automatic admission. Other native owners/Numba (proposal
only), Mode1matched, reset/cancel/soak and final16.8artifacts remain open.
No push/CI/release, accounting/default/recipe change or financial rerun.
