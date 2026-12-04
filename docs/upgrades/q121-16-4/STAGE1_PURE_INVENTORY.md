# Stage 1 Pure Gate Inventory

Status: OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY; results pending.
Read the [machine grant](stage1_pure_admission.json),
[family proposal](REMAINING_FAMILY_PILOT_PROPOSAL.md) and
[phase plan](../../../upgrade/implement.md#q121-16-4).

## Before Execution

- One serial owner/thread; tests plus preflight at most 600 seconds aggregate,
  including failures. RSS at most 2 GiB; scratch at most 64 MiB.
- Entire Q121-16.4 retained cap 128 MiB, target 96 MiB; incremental retained
  forecast 4 MiB. Require free disk at least 5 GiB plus 512 MiB and 10,000 free
  inodes, and RAM available at least 512 MiB. Admission rechecks before/during
  each command. Preparation read: 14,015,311,872 free bytes, 6,211,787 free inodes.
- Exact disposable root:
  `.maturin/q121-16-4/attempt-001/scratch/stage1-pure-pytest`.
  It contains only pytest fixtures and optional transient library configuration.
  No environment, source, market data or evidence is disposable.
- Preserve all source and Git state, both exact native artifacts, original raw
  archives/checksums, source-week receipts, prior 16 pilot intents, four traded
  controls, nine long-campaign intents, all logs/failures, and existing environments.
- Freeze source pins before tests; use the same exact pins for preflight. The
  child disables repository conftest/plugin autoload, imports typed contract
  modules without executing eager runtime exports, and fail-sticky denies native
  imports, networking and subprocesses. One explicitly cold family validator is
  allowed; endpoint execution adapters are not.
- No native import/restoration/financial session/build/HTTP/optimizer; no CI,
  push, release or Q121-16.5. Eight future pilots require a separate grant.

## Exit Cleanup

After owners exit, inspect the host PID/FD/maps/cwd view and protected hashes;
remove only the exact ignored, inactive scratch root above. Preserve all receipts
and canonical request blobs. Recheck hashes, financial intent counts, absent
native staging, disk/inodes and actual recovery. Do not report a pure check as
native execution/accounting or full-family qualification.
