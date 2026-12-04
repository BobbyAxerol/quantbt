# Q121-16.4 Witness Reconciliation Cleanup

Date: 10 November 2026 UTC. Scope: approved read-only D05-D09 witness join.
[Admission](../upgrades/q121-16-4/WITNESS_RECONCILIATION_ADMISSION.md) and
[report](../upgrades/q121-16-4/WITNESS_RECONCILIATION_REPORT.md).
Operational metadata preservation is not financial, whole-phase or release PASS.

## Inventory

No build/test/native-import/consumer scratch is created or deleted. No service,
environment or unrelated process is changed. Old staged native remains absent;
future native use requires separate exact restore/admission. No reclaimed bytes
are claimed and no host-deletion check is reissued when nothing is removed.
Both disjoint read-only agents, Jason and Banach, are closed after their reviews.

Entry inventory: 12,985,782,272 free bytes, 6,208,350 free inodes and 124,641,280
allocated phase bytes. The subsequent entry-custody reading records
12,976,041,984 free bytes / 6,208,343 free inodes. Host free-space changes are
observations, not bytes reclaimed by this no-deletion review.

The exact new retained root is
`.maturin/q121-16-4/attempt-001/witness-reconciliation-01/`. It holds only compact
metadata: entry custody/pins, D08 and named witness joins, preserved failed join
attempts and final static/resource receipts. Cap is 2 MiB new metadata; allocated
phase cap remains 128 MiB, counting directories/hard links once. Exit must
preserve 5 GiB plus 2 MiB disk forecast and 10,000 free inodes. No data, wheel,
private alpha, receipt, log/JUnit or environment is a cleanup candidate.

## Verification And Retained History

The entry manifest protects 2,798 previous phase files and all 57 registered
economic intents. Its SHA-256 is
`75f62aa030c1866f0bb7aefc3cfc0fb1840939091af85de8598a073fe3a5182d`.
Current source manifest still checks 2,260 pins with zero mismatch.

Named joins validate saved selectors/assertion locations, actual passing JUnit
nodes, receipt/log hashes, source files or explicit historical definition slices,
two actual Rust `... ok` records and artifact identity. The native component
proof binds 784 unchanged source-tree members (`src/quantbt/` plus the Rust
tree, including Rust tests/build metadata), not 784 production modules or the
five generated egg-info files.
The APF component proof binds 66 selected unchanged source/test/support members.
The old ownership suite remains FAIL_RETAINED; individual named PASS nodes do
not promote that aggregate or qualify an untested current artifact.

The main named join takes 0.331 seconds, peak RSS 33,386,496 bytes. D08 component
join references 23 saved selectors/62 parameter cases. Across both inventories,
113 retained parameter-case identities are deduplicated. These are metadata
measurements and old executions, not a benchmark or new numerical test count.

Two metadata wrapper failures are preserved: historical rename was initially
looked up only in inherited cases, and a runtime-set comparison initially
included five generated egg-info metadata files. The successor reads both
original projection forms and checks the exact runtime set. No production file,
test expectation, monetary tolerance or old receipt is modified or exempted.

## Final Receipt

Create-only `witness-reconciliation-01/final-receipt.json` binds final document/
JSON/architecture/whitespace checks, all historical file hashes, source pins,
unchanged intent ledgers, zero scratch and terminal byte/inode/RSS readings.
The additive `wording-followup.json` pins the final source-tree count wording;
no hash, selector, count, execution scope or previous receipt is replaced.
The machine inventory issues zero whole-card PASS decisions. U01-U11, D01/D02
owner scope choices and the 16.6/16.8 dependencies remain explicit.

No finance/account recomputation, cold financial replay, numerical suite,
native/core import, optimizer/model fit, build/restore/install, HTTP, CI/push/
release or later phase is executed. The unrelated owner edit in the plan is
preserved and excluded from the task commit.
