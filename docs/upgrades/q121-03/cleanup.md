# Q121-03 Cleanup Inventory

Registered before execution in [the resource plan](test_execution_plan.json).
The terminal receipt is required before the phase exit is asserted.

## Exact Eligible Paths

Only the owned ignored scratch children under
`.maturin/q121-03/attempt-001/scratch/` are eligible: `cargo`, `pytest`, `numba`,
`hypothesis`, `native-import`, `native-import-v2` and `native-import-v3`.
The currently reused compiler/test caches remain active until all qualification
and fixed-control owners have ended. They are not removed between dependent
commands just to require a rebuild. No whole `.maturin` or shared cache is eligible.

## Preserve

All source/Git and the unrelated owner plan edit; every failed/passing receipt,
command/JUnit log, native wheel and exact source/extension pin; the installed
baseline and offline dependencies; borrowed Hypothesis/sortedcontainers in the
historical tooling environment; all private alpha/market/research evidence.
Existing `rust/target`, shared environments, services and unrelated caches are
outside this inventory. Imported candidate trees can be removed only after
their owners terminate; rerunning then requires extraction from retained wheels.

## Terminal Procedure

Use host PID/FD visibility, not the sandbox's PID1/codex-only process view.
Confirm no process references an eligible path, reject symlinked/unreviewed roots,
verify protected hashes, delete only exact eligible children, then reverify hashes
and source. Record real filesystem available-byte/inode deltas separately from
logical directory size. A failed test/build receipt stays failed after cleanup.

## Terminal Result

The two delegated source/review owners and all required build/test/benchmark
owners are terminal. [The host receipt](evidence/cleanup.json) records 160 PIDs
checked, no active references, all seven registered children removed and 797
protected files unchanged. Observed filesystem availability increased by
335,970,304 bytes (320.41 MiB), to 16,268,533,760 bytes (15.15 GiB), with
6,227,438 free inodes. These are filesystem observations, not a claim that every
byte of a directory listing was uniquely reclaimable.

Exact candidate wheels and raw PASS/FAIL receipts remain. Removed import trees
are not installed consumers; fresh extraction is required before rerunning.
No shared environment/cache, private data, service or unrelated process was
removed. No operational exception or resource guard breach is hidden as PASS.
