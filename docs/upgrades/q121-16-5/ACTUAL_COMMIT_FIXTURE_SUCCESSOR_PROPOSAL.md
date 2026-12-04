# Synthetic COMMIT Fixture Successor Proposal

**PROPOSED / NOT_AUTHORIZED.** Still Q121-16.5, not16.6.
[Current failure](ACTUAL_OUTPUT_DTYPE_SUCCESSOR_REPORT.md) and its source seal,
JUnit/log/receipts remain immutable. The dtype repair is not reverted or rerun
through a privileged bypass to hide a fixture error.

## Narrow Repair

Change only the synthetic wrong-COMMIT fixture: replace its scratch pathname
with an explicitly corrupted COMMIT object using a test-owned replacement,
instead of opening a mode0444 published file for in-place overwrite. Assert
the real cold reader rejects the wrong pinned manifest hash. Keep the positive
and missing-COMMIT cases, exact values and negative assertion. Do not chmod,
relax, catch-and-ignore or modify the production create-only/read-only writer.
No retained actual packet or receipt may be replaced.

## Successor Execution After Approval

Register a fresh create-only context/lane and exact synthetic scratch root;
authenticate both spent source lanes and their committed source/evidence.
Carry the current70.608864s upper debit into the original600s, not a new grant.
Retain every original/current FAIL and test cost. Keep <=300s/command, one
worker/thread, RSS2GiB, scratch64MiB, combined source-package retained4MiB,
phase96MiB, disk5GiB+512MiB/RAMavailable512MiB. Reserve cleanup/metadata costs.

Fresh collect and full375-case pure run are cheap compared with reconstructing
a complicated reuse exception. Cover all207 unexecuted primary cases, including
the eight unrun harness tests; do not inflate historical
PASS counts. Only after purePASS run architecture/static and host cleanup.
First new failure stops without automatic repair/retry. Cleanup remains required.

No accounting/Rust/array cast, wheel/staging/native/account/pilot, checkpoint
decode, HTTP, optimizer, CI/push/release or16.6. Six source cases/output remain
HELD. This proposal does not authorize its own repair or execution.
