# Actual-Fill Effective-Grid Repair

21 November 2026; baseline `f667430`. Local native qualification PASS within
the [admission](FILL_ANCHORED_BRACKET_GRID_REPAIR_ADMISSION.md), subject to the
final custody linked below. This does not close P0--P3, Q121-16.7 or16.8.

## Reproduction And Correction

The original prepared K09 had an invalid equal-effective-time revision. It was
never executed. Preserve that request and its source receipts; they are not
native feasibility proof. The valid integration successor uses setup0,
definition1 and first decision2, with the same prices, fees and expected money.

On the unchanged production source the first integration execution failed at
the first policy action with `DuplicateConflict`. Its definition/grid5 and
empty-command-prefix assertions had already passed. The initial red oracle
incorrectly expected the public projection to reveal internal setup binding;
the exact log/binary/exit101 were retained and cold-recovered without rerun.
See [recovery](FILL_ANCHORED_BRACKET_GRID_RED_RECOVERY.md).

Remove only eager grid initialization in `configure_algorithms`. The existing
transactional `decide` now makes the initial binding to the then-effective
grid. The strict immutable binding thereafter, numeric resolver, fills, fees,
risk, account ledger and scheduler are unchanged. This intentionally corrects
new-policy behavior; it is not a performance-only change or automatic regrid.
The [contract](../../contracts/fill_anchored_bracket.md) names the boundary.

## Current Qualification

| Roster | Unfiltered PASS | Scope |
|---|---:|---|
| Engine unit |793|Includes33existing actual-fill/basis/grid witnesses|
| New integration |4|Each checks native and client loci|
| Execution unit |166|Existing execution/accounting contracts|
| FFI unit |254|Includes two existing exact sidecar witnesses|

Total1,217 executed green tests, zero failed/ignored/filtered. The35existing
feature witnesses are subsets, not additional tests. Other integration targets
compiled by `--tests` were not executed and are not claimed PASS.

The four new witnesses cover valid definition before action; actual4at100 plus
6at110 with full-fill anchor1060/10, grid5, stop95, TP115/125/135/145 (two lots
each), runner2; future-definition mutation invariance through cutoff2; and
matched legacy absolute fills/accounting. Each leaves quote18,940/base10 and
NAV19,940 where applicable, not a forced terminal flatten. The future test is
a prefix proof, not successful continuation through incompatible later rules.

One default offline native0.4.4 wheel:
`060028d629ea8792624c71628a7bb4d0e4218caceb4964bc5b4e9adc3c9b45e7`.
Source/output seal, RECORD, exact loaded ELF origin, API0.4/ABI0.5, unchanged
24-capability descriptor, callable detached state reader and full binary/log
cold readback PASS. Prior885cbbdf artifact remains historical, not current
grid-repair qualification. No Python financial/session, optimizer or JIT call.

18current source/negative tests, format and architecture PASS. The expected-red
wrapper FAIL and rejected prelaunch label are retained; the
[mapping clarification](FILL_ANCHORED_BRACKET_GRID_GATE_MAPPING.md) does not
reset costs or alter execution. Original and green exercised binaries/rosters
are retained losslessly; no financial or build retry was used.

## Resources And Remaining Work

Release build222.107948seconds, observed tree RSS1,203,138,560B and scratch peak
640,114,688B. All guarded commands through initial cold proof402.291103seconds;
publication/cleanup and metadata costs are additional in the final index.
These are build costs, not a simulation speedup benchmark.

Next: a separately sealed public successor on this exact wheel, carrying all
12unused account slots. Eleven recipes are unchanged; K09S corrects only the
definition clock to1 before decision2. Preserve old K09/hold, do not rerun any
completed account or call source arithmetic actual financial acceptance.
Broader supported P0matrix, venue lifecycle, generic/async closed-action
authority, R04/R05 and final installed qualification remain open.

[Result index](fill_anchored_bracket_grid_repair_result.json) and
[cleanup](../../maintenance/Q121_16_7_FILL_BRACKET_GRID_REPAIR_CLEANUP.md) require
two inherited hash passes and host PID/FD/maps checks. Preserve exact artifacts,
all FAILs/source/data/alphas/environments/offline dependencies. Fresh staging is
required after scratch cleanup. No CI, push, release or default promotion.
