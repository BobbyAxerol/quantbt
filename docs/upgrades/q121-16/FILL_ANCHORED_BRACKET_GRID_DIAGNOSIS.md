# Actual-Fill Effective Grid Lifetime Diagnosis

21 November 2026; source baseline `9d74d39`, exact local native wheel885cbbdf.
Detected before staging or any of the12new public accounts. This is a verified
source inconsistency, not a claimed observed exchange/account failure.

**Pre-execution erratum:** deeper revision-contract review found that the
original K09definition effective0is not legal after bootstrap effective0. It
was not run. Preserve that frozen input; the valid successor uses definition1
before firstdecision2. The previous wording below incorrectly called a same
effective-time revision legal; old document bytes are retained in the repair
lane's clock-erratum preimages. See the
[successor admission](FILL_ANCHORED_BRACKET_GRID_REPAIR_ADMISSION.md).

## Call Chain

1. `order_request/mod.rs` schedules algorithm metadata setup at `started_at`.
   Effective definition inputs depend on that setup and may legally revise the
   grid at1before the first permitted policy action at2. Equal effective0is
   invalid and must not be used as the counterexample.
2. `CarrySessionV1::configure_algorithms` currently calls
   `initialize_contingent_grid` immediately from the initial binding's implicit
   multiple1, even though no policy action or actual entry exists yet.
3. `AlgorithmStateV1::decide` also binds the current effective multiple.
   `FillBracketStateV1::bind_grid` correctly rejects a different already-frozen
   value. Thus a valid definition multiple5at1conflicts at first decision2. This is not
   a reason to change the expected account, skip K09 or permit arbitrary later
   repricing.

## Narrow Recommended Correction

Defer the **initial** binding to the existing first permitted transactional
`decide` call, after the effective definition prefix is available. Remove the
redundant metadata-time bind for the new actual-fill policy only. Keep
`bind_grid` immutable once set, including before activation. Do not modify
legacy algorithm behavior, numeric rounding, ledger, fee/risk predicates,
scheduler ordering or the registered financial recipes. Earlier output may
correctly report grid unresolved until first decision; no fake default1.

Before patching, admit a real Rust configuration/definition integration witness
that fails on the old source. Then qualify setup0/definition1/decision2,
actual4at100+6at110, exact VWAP106/grid5/fractionstop95, actor/cutoff prefix and
unchanged-grid legacy controls. A definition after the policy grid is frozen
must not silently reprice it. No claim of automatic regridding is added.

The correction needs genuine source/test preimages, explicit source/native
invalidation and new offline Rust/FFI/artifact qualification under a separate
admission. The completed885cbbdfunit/build receipts remain historical and are
not rewritten as public grid5acceptance. Reuse unrelated source proofs only
under exact dependency identity. All12public account slots are unused; no
optimizer or account should be replayed to repair this issue.

## Current Disposition

The public preparation lane has immutable recipes, independent cash/position
math, full callable-sidecar custody and105current pure/negative witnesses after
its explicit hold guard is qualified. Its earlier103/104PASSreceipts remain
separate; repeated node executions are not additional definitions. Native
stage/surface/account/cold dispatch is fail-closed while this diagnosis is open.
Do not call the public pack PASS, or reduce P0-P3/16.7/16.8scope to close it.
