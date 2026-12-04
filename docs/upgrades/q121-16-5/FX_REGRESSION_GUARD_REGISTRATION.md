# FX Regression Guard Successor Registration

12 November 2026, Asia/Saigon. **OWNER_APPROVED; gates initially NOT_RUN.**
[Approved proposal](FX_REGRESSION_GUARD_SUCCESSOR_PROPOSAL.md),
[phase](../../../upgrade/implement.md#q121-16-5),
[acceptance roster](FX_NATIVE_ACCEPTANCE_PLAN.md) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11).

## Scope And Guard Contract

Only the qualification retained-read guard and successor harness change.
`RetainedReadGuard` resolves descriptor-relative `os.open` from its actual
`dir_fd` via `/proc/self/fd`; ContextVar attribution is isolated by thread and
restored after success/error. Audit flags account for CPython-added CLOEXEC.
Directory-only/no-follow traversal may reach declared lane/staging/pytest
roots through their ancestors; it does not grant ancestor file access.

Registered file subtrees remain readable/writable. Sibling/old payloads,
retained path escapes, symlink following and network remain denied. Final
O_NOFOLLOW symlink attempts may be rejected by the OS without exposing data;
parent symlink aliases are not accepted. Source/environment paths outside
the retained root keep their existing behavior. This is a CPython harness
guard, not a general OS sandbox or authorization to read real market payloads.

Pure tests use new synthetic files only. Installed hooks run in fresh bounded
child processes to avoid polluting pytest. Positive controls include packet
store directory/FD roundtrip; negatives include ancestor/sibling files, relative
FDs, symlinks/no-follow, network and concurrent attribution/error reset.
No financial input, assertion, expected amount, packet codec, production,
Rust, objective or timing change is permitted.

## Evidence Reuse And Exact Execution

Authenticate committedf597a40facts, source/seal/JUnit/report/artifact chain.
All2709reused regression nodes must have setup/call/teardownPASS. Freeze the
2816-node original roster and its exact107remaining nodeids in the new seal:
one prior guard failure and106NOT_RUN from ledger/bound/guard test files.
No new optimizer, case dropping, skip-to-green or rerun of the2709PASS nodes.
Preserve42actual FX controls and N13coldPASS without rerun. All old FAILs,
including N13native pytest and the missing owner output, remain historical.

Explicit context `fx-guard-v5` permits only this serial sequence:

1. `pure`: existing qualification/ownership plus new scoped-read guard controls;
   unchanged197N13pure cases are reused, not run again.
2. `stage`: fresh exact-wheel RECORD/source verification, no build.
3. `identity`: actual module origin/hash/API/ABI/FX capability handshake.
4. `regression`: only107sealed remaining nodeids, with exact collected-roster
   equality checked before any case executes; no observed-source task added.
5. `architecture`: existing module/import/ownership gate, unchanged thresholds.
6. Cold source/evidence/coverage reconciliation and host cleanup before exit.

`fx`, `cold`, `collect`, Cargo tests and build are closed to this context.
Any new failure retains evidence and stops, without automatic repair/retry.
Keep the45/64bounded-control ledger; additional bounded-control accounts0.
Earlier broad native-regression account calls remain NOT_INSTRUMENTED, not zero.

Exact retained wheel SHA256:
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
Historical580engine/82dependent/16includedFX tests are reused, not rerun.

## Resources And Cleanup Inventory

Carry573.5348806813126charged seconds into the same1800second budget;
900seconds/command, one worker/numeric thread, ownedRSS2GiB, scratch512MiB,
newlane16MiB and whole-phase nonraw96MiB. Require freeinodes10000,
RAMavailable512MiB and diskreserve5GiB plus outstanding512MiBscratch/16MiB
retained forecast. Registration measures actual bytes/inodes/RAM. Pure child
processes are serial, within the owned-tree limits, and at most20s each.

New create-only lane `.maturin/q121-16-5/attempt-001/fx-regression-guard-successor-01`
and candidate `native-candidate-fx-guard-v5.json`. Only these ignored inactive
reproducible scratch roots may be removed after host PID/cwd/FD/maps checks
and the shared runtime-owner lock:

- `.maturin/q121-16-5/attempt-001/scratch/fx-guard-import`
- `.maturin/q121-16-5/attempt-001/scratch/fx-guard-pytest`

Keep source/Git, receipts/logs/JUnit/packets/partials, exact wheel, private
alphas/data, active environments and offline cache. Check hashes/stat custody
before/after and record actual free-space delta/scratch absence. The worker is
closed before cleanup; no services are stopped. Cleaned staging is not reusable.

## Unchanged Limits

Six source cases and actual full-output/error bounds remainHELD/UNKNOWN;
positive financial checkpoint/fork/reset/private package maps remain unclaimed.
Local source-core/exact-native evidence is not installed-core/fleet/PyPI or
observed calibration certification. No Rust build/retest, optimizer, market
pilot, retained market/normalized/derived-checkpoint decode, HTTP, CI, push/
release or16.6. This grant does not authorize a whole-phase PASS.
