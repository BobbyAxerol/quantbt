# Correctness Blockers: Durable Publication And Union Scheduler

24 November 2026 UTC. Opening read05:43:57; hard stop07:13:57 UTC.
Continuing [owner completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[Q121-16.7](../../../upgrade/implement.md#q121-16-7),
[Q121-16.8](../../../upgrade/implement.md#q121-16-8), and the
[original exit gate](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
Previous turn is PROGRESS: `d3de8bd` qualified two selected profiles, retained
eight account debits and two reproduced failures, and completed host custody.
No whole-phase or release claim.16.6 remains scoped complete; R05 stays
INCONCLUSIVE under its accepted exception. All prior FAILs remain immutable.

## Main: Exact Union Scheduler Cause

Use the preserved union fixture and native partial from runtime-invariants-01.
The baseline failed after one committed fill and decisions22/22/25/28;
terminal NAV is unavailable. Do not guess another economics profile, widen
risk/clock guards, change zero latencies or call an incomplete account complete.
Locate the exact native ClockError through a tiny Rust unit witness on current
source, retaining inputs, first divergence and all logs. Test-only diagnostic
instrumentation must not enter the default native build. A demonstrated
source defect may receive a narrow repair with an independent oracle and
neighboring regressions; record invalidation before any affected artifact use.

Offline engine-unit compilation/testing is admitted only after source/roster
pins and resource preflight. It is not a native wheel build or Python finance
grant. Fixed controls and their exact owner counts must be registered before
execution. No completed scenario, study, optimizer or historical control replay.
Any new wheel or Python union/mutation successor needs its own prospective
request/oracle/attempt/output/forecast manifest under standing approval.

## Independent Sidecar: Publication Repair

Write scope: `tools/mode5_diagnostics/audit.py`, a small protocol helper only if
needed, and `tests/mode5/test_diagnostic_audit.py` plus a dedicated storage-only
regression file. No core accounting, checkpoint CAS/money semantics or native
source changes. Main captures genuine preimages before delegation and reviews
all changes before running tests.

Freeze protocol before implementation: a new audit has a durable publication-
pending sentinel before chunks can publish. A versioned completion record is
written/fsynced with the existing primitive; pending is released only after
that durable commit. Readers cannot certify completion while pending remains.
Late commit failure or process death before that boundary preserves chunks
and reports incomplete; never fabricate missing rows or edit the old marker.
After durable completion, failure to fsync only the pending-sentinel cleanup
must be distinguished explicitly from failure to commit data, preserving the
warning/exception without falsely undoing the already durable result. Crash
after release may conservatively recover pending, never falsely complete data
that had not reached the durable boundary. Preserve old v1 archive logical
compatibility without silently requalifying its historical durability.

Keep single-producer synchronous backpressure; do not introduce an async queue,
another financial ledger or optimizer. New controls use synthetic PRUNED rows,
not invented financial executions. Cover exact late-fsync red before patch,
success/cancel/failure, pending-marker corruption, legacy/version validation,
ordered I/O and actual child-death barriers where necessary. Actual process
controls need a named finite roster before launch. Main owns final adoption;
sidecar cannot promote R121-16 or final release.

## Budget And Custody

Lane `.maturin/q121-16-8/attempt-002/correctness-repair-01`.
One numeric thread and one build/test worker. Source commands <=600seconds,
<=60seconds/command, RSS512MiB; initial45seconds plus one disjoint sidecar120s
are reservations, not measured runtime. Sidecar edits/reads only until main
source seal; no SDK/native/JIT/account/optimizer/test/build/network execution.

Offline Rust-unit producer <=900seconds/command and1200seconds total including
errors, one Cargo job, RSS2GiB. Register the exact unit filter/expected owners
before compilation, do not execute an anonymous whole suite. Combined scratch
<=2GiB with a measured/guarded peak forecast, retained<=64MiB. Keep512MiB RAM
available and disk>=5GiB plus admitted2GiB peak. No download, installer, native
wheel, Python financial account, optimizer, CI, push or publication in this
initial preparation. Do not reset old grants or omit failures from cost.

Anchor runtime-invariants-01's actual terminal/protected delta. Archive genuine
pre-edit bytes for every inherited live path before changes. After writers stop,
qualify exact affected source/tests, preserve source/artifact invalidation,
check host ownership and exact inactive inventory, perform two full protected
reads and cleanup (<=360seconds within the hard stop). No broad cache deletion.
New failures require retained evidence and a narrow documented successor; the
owner's standing auto-approval applies without repeated questions.
