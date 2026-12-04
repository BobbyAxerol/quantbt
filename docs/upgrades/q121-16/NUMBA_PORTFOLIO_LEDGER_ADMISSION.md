# Numba Portfolio Work-Ledger Admission

20 November 2026, 06:55 UTC; baseline `fd0b64e`. R04/16.7 under the
[completion authority](COMPLETION_EXECUTION_CONTRACT.md), not a new phase or
renewal of an expired lane. Follow [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[16.7](../../../upgrade/implement.md#q121-16-7),
[work definitions](ACTUAL_WORK_TELEMETRY_CONTRACT.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). Preserve the owner's unrelated plan edit.

## Scope And Exact Unit Mapping

Implement the missing portfolio-specific reconciliation of the existing neutral
source plan and original `NumbaPortfolioCaptureSnapshot`. No new account engine,
kernel counter, JIT compilation, optimizer, native build or financial formula.
Extract only genuinely shared source-plan/generation/physical-task validation
from the existing Numba unit ledger; preserve its output and existing defaults.
Backend account types, raw layouts and economics remain distinct.

Disjoint strategy generation units own strategy evaluations; portfolio physical
task units own submitted leg changes and committed leg executions. Partial
execution is retained; reversal is one signed-delta execution, liquidation
zeroing is not a fill/closed trade. User event callbacks and Rust execution FFI
are NOT_APPLICABLE for these Numba kernels, not measured zero Rust work.

Scored-bar mapping is explicit opt-in only, with the existing named unit
`numba_portfolio_opening_exclusive_calendar_steps_v1`. The owner increments
`STEPS_COMPLETED` only after writing the completed account/equity result for a
visited executable bar, including actual liquidation/tail steps. This is the
portfolio execution-calendar work feeding scoring, not an observation of the
external Python return reducer. Opening writes and requested/reused bars are
not included; no multiplication by symbols. This prospective backend mapping
follows the already qualified Numba-units executable-calendar convention, not
a claim of equality with opening-inclusive target or reactive metric units.
Default new ledger view leaves scored bars unavailable; raw owner V1 unchanged.

Strict task/request/generation/reuse/parent/source identity is mandatory. Reject
foreign/duplicate owners and invalid parent graphs, retain unknown/overflow/
integrity flags and expected unstarted/unreturned tasks. Complete numerical
capture is not a whole-study, accounting or producer certificate. Adapter/report
failure after completed execution remains distinct from kernel failure.

## Gates And Evidence

1. Preserve exact source/docs before edits; implement shared source-plan
   reconciliation, portfolio ledger and lazy reader through existing capture.
2. Pure/cold tests for all roles, fixed/equity shape, opening/flat/active/failed/
   partial/preflight, all unknown flags, source/reuse/parent conflicts, duplicate
   or missing work, copy/pickle/detached mutation, strict unit option and lazy
   disabled capture. Requalify affected existing Numba-unit ledger/capture tests.
3. Compare shared-source extraction against preserved original planner outputs
   on valid/unsupported source plans; retain invalid-graph counterexamples.
4. Cold-audit existing original portfolio packets without account reruns. Raw
   counts do not supply missing generation/task lineage. Preserve the one
   historically cold-reconstructed public packet's distinct authority.
5. Architecture, docs/report/index, host-owned exact cleanup, two protected hash
   passes and local commit. Current bound public/JIT transport qualification is
   still required after source gates; register its exact small roster/admission
   separately before any finance. Do not declare R04 complete from helpers.

## Resource And Cleanup Admission

Source/cold only: one worker/thread, RSS <=512 MiB, <=600 seconds commands total,
<=120 seconds per command with <=180 seconds reserved for custody. Fresh hard
deadline 08:30 UTC today. Scratch <=64 MiB, retained <=48 MiB; disk >=5 GiB plus
the remaining 112 MiB peak, RAM available >=512 MiB and >=10,000 free inodes.
Full summary <=256 KiB; preserve complete compressed cold packets/manifests.

Only disposable path:
`.maturin/q121-16-7/attempt-001/numba-portfolio-ledger-01/scratch`.
Verify ignored/inactive exact inventory, host PID/FD/maps and protected hashes;
never follow scratch symlinks or delete evidence, data/alphas, source, Git,
distributions, environments or offline dependencies. Preserve every FAIL and
all source/cold costs. No native/account/JIT/fork/network/build/benchmark/CI/
release in this admission; no narrowing of full 16.7/16.8 targets.
