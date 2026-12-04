# Numba Units Capture, Identity And Ledger

16 November 2026 UTC. **SCOPED_SOURCE_COLD_PASS; ACTUAL_JIT_PUBLIC_PENDING.**
[Admission](NUMBA_CAPTURE_LEDGER_SOURCE_ADMISSION.md),
[machine index](numba_capture_ledger_source_result.json),
[cleanup](../../maintenance/Q121_16_7_NUMBA_CAPTURE_LEDGER_SOURCE_CLEANUP.md).
Isolated worktree commit `7ee8cc5`; not integrated into the running checkout.

## Implemented

An additive `capture_actual_work(..., numba_units=False)` option requires explicit
lineage. The default does not allocate a raw buffer, hash inputs or create a
Numba record. The backend's disabled observation wrapper performs an owner
lookup; this is not a zero-overhead or measured performance claim. It does not
import the optimizer package merely to use the standalone disabled backend.

The Numba-units branch reserves one source attempt before its preparation and
binds the post-quantization request before dispatch. Its original dispatcher is
called once with a fresh `uint64[24]` owner. The owner is frozen immediately on
dispatcher return/error, before metric/result adaptation. Preparation, dispatch,
adaptation and capture failures remain separate. An adaptation failure retains
the original twelve-value return; secondary capture errors do not replace the
original exception. Snapshots contain immutable words, not account/array/RNG
state. No account retry, alternate engine or financial reconstruction was added.

The exact 23-field request digest covers the complete normalized arrays, clock,
symbol order, constraints, account scalars/currency and output/calendar contract.
It streams at most 1 MiB per hash update without copying full numeric arrays.
Finite Python/NumPy config scalar representations remain distinct; array NaN,
infinity and signed-zero bits are retained. Caller-quiescent native contiguous
arrays are required. This is content identity, not financial validation, source
authentication, a cache authorization or a new FX assumption.

The ledger joins those owners to the independent source planner. One strategy
generation is counted once with all consumers retained. Aliases/cache hits do
not create physical executions. Missing/conflicting owners, raw error flags,
unsupported mixed owners and incomplete rosters cannot become certified zeros.
Known prefixes remain visible even when totals are unavailable.

The new ledger explicitly declares `numba_units_executable_calendar_steps_v1`:
completed executable steps, including liquidation transitions/tails, excluding
the opening equity write. This differs from the Rust target opening-inclusive
unit. Raw standalone `scored_bars` remains unratified/null; the ledger supplies
the explicit mapping. Numba callbacks/FFI are NOT_APPLICABLE/null, not measured
zero or a fabricated FFI call for JIT entry. Counter reconciliation does not
certify clocks, economics, the compiled producer or whole-study coverage.

## Evidence And Failures

Collection stopped first on pytest's reserved `request` parameter name; no test
bodies ran. Its test-only successor collected 1,356 nodes. Shared-process testing
then retained 761 PASS and one import-boundary FAIL: the harness omitted the
existing typed `legacy_native_bridge` consumer. Inspection confirmed that this
fixture uses its absent-native-module branch and a literal delegate. Only that
helper was added to the allowlist; native/JIT/account guards were not relaxed.

All production/test pins matched, permitting reuse of 761 PASS. The remaining
595 nodes passed. Three additional real-collector/source-plan/ledger joins
passed for normal return, preparation error and adaptation error. Thus **1,359
current unique nodes**, not 1,359 plus historical/reused tests. The prior 497
nodes were executed once in this matrix because shared capture plumbing changed.

Tests cover once-only/error/cancellation prefixes, ownership, exact identity,
streaming, alias/cache/independent rosters, incomplete/flagged owners, scalar/full
backend adaptation and unchanged original financial/Rust-branch AST. Backend
execution uses exact source bodies with literal dispatch outputs, not a real
account or compiled kernel. Architecture passes without threshold changes.

All FAILs/logs/JUnit/preimages remain. Two reporter/prelaunch mistakes also remain:
an incorrect allocation-helper import, and treating origin `outcomes` as a list
instead of its existing integer schema. Neither ran an account or changed study
data. Recovery changed only harness/fixture/report handling; no successful test
or financial study was rerun merely to replace a receipt.

## Resources And Next Gates

Charge 220.333520 s measured/booked plus explicit 10 s final-index/closeout
booking, within 600 s and the original 12:28 UTC stop. Peak owned test RSS was
124,628,992 B. Before execution, the 1,356-node forecast justified prospective
proof retention 24 to 48 MiB and conservative source peak 168 to 192 MiB. Inclusive
worktree 128 MiB, scratch 16 MiB and all financial/output caps stayed unchanged.

Host custody checked 166 PIDs and 9,185 source/proof files, with no busy scratch
owner and no scratch to delete. Final free 10,434,166,784 B/6,004,352 inodes;
worktree 111,542,272 B includes proof 37,453,824 B. Observed free delta -16,384 B
is not cleanup recovery. Carry's original 7,977 pins and seal were unchanged;
no source integration, wheel mutation or runtime-lock acquisition occurred.

At the host check, controller 444917/worker 445001 remained live with **17/28
origin receipts through May 2023**. That does not certify final account, archive,
chronology, mature meta or economic results. Original Carry continues unchanged.

Still mandatory: actual compiled twelve-value/error-prefix parity and disabled
cost; Mode 1 original-return writer/census/profile; remaining owner families;
matched regression/reset/cancel/soak; final 16.8 artifacts/installed consumers and
310-requirement/96-work-package reconciliation. No CI/push/release occurred.
