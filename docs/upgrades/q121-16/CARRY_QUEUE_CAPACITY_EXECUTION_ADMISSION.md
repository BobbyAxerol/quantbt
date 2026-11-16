# Carry Queue - Finite Reproducible Cache Qualification

Prospective16November2026UTC, first read05:00:13, hard stop06:30:13UTC.
Under the continuing [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7) and detailed
[guide sections31/42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md).
This is fresh resource work, not renewal of any earlier source grant. The
[current114receipt](CARRY_OUTPUT_PREPARATION_REQUALIFICATION_REPORT.md) stays
canonical: do not modify src/rust/tools/examples while preparing this package.

## Exact Scope

First seal source/tests and perform pure gates, then host inventory of:
rust/target/{debug,release}/{build,.fingerprint},
rust/target/{qms04-candidate,qms08-candidate}/release/{build,.fingerprint},
.pytest_cache and pyc/pyo-only
__pycache__ directories discovered ONLY under tools/tests/src. Keep raw native
libraries, other target trees, Cargo registry/source, wheels/sdists, environments,
scientific/private data and all old/new evidence/FAILs. Inventory canonical
regular members with full stat/SHA256, exact root/member census, unique inode/
nlink allocation; reject symlink/special/new/changed members and overlap with
protected paths. Ignore directory-size guesses as reclaimable bytes.

Optional separate inventory is limited to /root/.cache/pip, under the owner's
explicit unused-cache cleanup permission. Keep every required offline dependency
and source artifact. Only if no protected/dependency reference or host owner
exists and all members are reviewed may the official local pip cache-purge CLI
be used with explicit cache-dir/isolated mode, not a new recursive external-root
deletion routine. If uncertain, retain it. No Docker image/container/volume or
VSCode/notebook/service mutations; the read-only Docker aggregates authorize none.

Repo deletion reuses controller_native.cleanup.cleanup with the exact inventory
roots and unchanged host owner/protected-source checks. Reverify all members/
stats/hashes and protected references before deletion; execution is only allowed
after source/architecture/inventory PASS. Cache members may be removed, source/
artifact/evidence may not. Keep full inventory and all failure/debit records;
source/current-receipt/qualified artifacts must still validate afterward.

The cleanup delegate runs under the controller's already inherited flock, not
a second competing acquisition. A test-side adapter must verify the exact lock
inode, singly-linked regular mode, live inherited descriptor and unchanged
parent metadata; preserve the held flock across delegate exit. It may not unlink,
replace, unlock or skip ownership checks. Save lock proof before deletion and
test missing/foreign descriptors, metadata drift and continued exclusion.
Core owner/cleanup implementations remain unchanged.

Main owns new test-side helper tests/q12116/carry167_queue_capacity.py and
tests/q12116/carry167_queue_capacity_runner.py, focused
tests/q12116/test_carry167_queue_capacity.py, controller/metadata/report.
No new tools module, request/cache engine, financial source or runtime grant.
All writers close before source seal. New lane is
`.maturin/q121-16-7/attempt-001/carry-queue-capacity-01`; no active job exists.

## Parallel Read-Only Field Review

One sidecar owns ONLY new docs/upgrades/q121-16/CARRY_ACTUAL_PUBLIC_FIELD_REVIEW.md.
It reads actual frozen Carry/WFO metadata producers and existing serializer tests,
maps field/key/type/source/coverage and unknowns, especially actual115/49key
census versus authored8/2stress fields. No imports/tests/optimizer/finance/build/
process changes/commits. <=20minutes/30seconds shell read commands, document<=64KiB;
it closes before any affected source seal. Main does not duplicate this review.
Source review is not actual endpoint/output qualification; unknowns stay explicit.

## Budgets And Gates

One source/cold/host worker/numeric thread, RSS512MiB, scratch64MiB, new retained
32MiB/global1.25GiB; RAMavailable512MiB, disk>=5GiB+96MiB/inodes10000. Commands
<=300s/900s total including source/pure/architecture/host inventory/cleanup,
failures and60s conservative administrative booking. Inventory<=20000members/
2GiBbytes read; metadata<=8MiB lossless, no truncation. Preserve the exact current
receipt reference and its original dependency/artifact/encoded input proofs.

Order: code/pure/architecture -> exact host inventory/protected reference and
owner proof -> finite recommended cleanup -> independent protected/current
receipt/artifact check -> host synthetic-scratch cleanup -> report/commit.
Prospective auto-approval covers only these reviewed reproducible candidates;
unknowns and new failures stop, retain evidence and require documented successor,
not blind retry. No historical-evidence dedup beyond owner-approved429groups.
Remeasure free bytes/inodes, actual last-link recovery and wholequeue forecast;
capacity alone cannot certify metadata fields or launch the financial study.
Full28x128Carry, remaining route owners/Mode1/soak and16.8remain required.
