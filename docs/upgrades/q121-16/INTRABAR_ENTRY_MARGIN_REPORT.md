# Intrabar Post-Fee Entry Margin Qualification

19 November 2026 UTC; baseline `b87f1d2`. Status:
**PYTHON_AND_COMPILED_NUMBA_CONTROLS_PASS / RUST_LIBRARY_PASS /
NATIVE_WHEEL_RUNTIME_NOT_YET_QUALIFIED**.

This closes the bounded P0 entry-capacity implementation/control work in the
[admission](INTRABAR_ENTRY_MARGIN_ADMISSION.md), not full P0 or phase 16.7.
See the [policy contract](../../contracts/intrabar_entry_margin_v1.md),
[machine index](intrabar_entry_margin_result.json) and
[parent correction plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Financial Change

An explicit `EntryMarginPolicy.POST_ENTRY_FEE_V1` now uses actual proposed
execution price/quantity, multiplier and one-way entry fee before initial-margin
admission in the existing Python reference, regular/session Numba kernels and
Rust intrabar owner. It does not change the margin predicate, sizing, leverage,
maintenance rules, price paths or reducing-exit convention.

The frozen default remains named `legacy_pre_fee_v1`; its serialized contract
metadata and Rust default fingerprint path are preserved in scoped controls.
Corrected policy metadata and prepared cache/request/terminal identities are
distinct. Multi-TP cannot opt out of post-fee admission; construction order has
canonical identity. Keeping legacy reproduction is not approval of its capacity
gap or a completed default-migration decision.

## Independent Expected Results

Capital is 1,000; base price 100 and fee 0.0004 unless stated. These are synthetic
execution/accounting controls, not alpha profitability or venue calibration.
Every financial case checks Python versus compiled Numba and independently
reconciles saved cash, position, execution fees, funding and every equity mark.

| Control | Corrected Result |
|---|---|
| Long/short 10, leverage 1 | Reject; no fill/fee, equity 1,000, flat. Legacy admits 10 and leaves equity 999.6 against IM 1,000. |
| Long/short 9, leverage 1 | Admit; one fill, fee 0.36, equity 999.64. |
| Quantity 10, fee zero | Equality is admissible; equity 1,000. |
| Quantity 5, multiplier 2 | Reject because post-fee equity 999.6 is below IM 1,000; no 2x exposure mistake. |
| Requested 10.9, lot step 3 | Actual quantity 9, fee 0.36, equity 999.64. |
| Quantity 9.9, buffer 1% | Reject: post-fee equity 999.604 is below buffered IM 999.9. |
| Quantity 10, leverage 2 | Admit against IM 500; equity 999.6. |
| Slippage 0.1%, quantity 10 | Buy at 100.1 rejects against IM 1,001. Sell at 99.9 admits against IM 999; close mark 100 leaves equity 998.6004. Admission is not based on an optimistic signal price. |
| Enter 9, exit and try reversal 9.99 at 100 | Actual two fees leave equity 999.28. Proposed replacement would leave 998.8804 against IM 999: reject replacement, keep valid exit, flat. |
| Long/short 19, leverage 2, adverse opening gap 20, reverse with 9 | Valid reducing exit remains allowed below initial margin; replacement uses actual residual funds. Final equity 618.344 / 617.896 respectively. |
| Same gap, replacement quantity 19 | Reject replacement, preserve actual exit and fees; equity 618.632 / 618.328. |

All financial groups run for both sides and regular/session routes. Existing
whole-bar maintenance, liquidation and path fidelity are not re-certified by
these flat/gap controls. The previous chronology/multi-TP evidence keeps its
registered scope.

## Evidence And Units

- **79 unique Python test nodes qualified**: 12 metadata nodes executed once
  before a preparation error and reused by unchanged source identity; **67
  fresh remaining nodes** PASS, including 52 financial cases and 15 transport
  controls. This is not a fresh unfiltered 79-node run.
- **104 financial interface calls**: 52 reference + 52 Numba. Numba audit runs
  two internal passes, so the work is **104 Numba passes + 52 reference passes**,
  not 104 native sessions. Actual nopython signatures, JIT-enabled status and no
  object-mode overloads are captured for both Numba dispatchers.
- **104 complete result packets** and matching registered intent packets are
  retained before financial assertions. Independent cold accounting PASS for
  all 104; no account was replayed for that audit.
- **91 fresh Rust execution-crate unit tests PASS**, including three new named
  policy tests, 21 multi-TP regressions and the previous 67 controls. Unchanged
  616 engine/48 domain library witnesses are hash-validated reuse, not new runs.
- Offline native `cargo check --tests` PASS: source/type/PyO3 boundary proof, not
  linked FFI execution or a wheel/runtime certificate. Format/architecture PASS.
- Transport controls use fake constructors, not fake financial outputs: they
  verify old/wrong capability rejection before request construction, numeric
  validation, corrected cache separation, guarded cache hits/one-shot requests,
  and unchanged legacy keyword shape. Real native runtime remains required.

## Failure And Resources

The first runtime command completed 12 metadata nodes then errored while pytest
created `tmp_path`: the registered scratch basetemp parent was missing. No
financial case had started. The scoped harness successor created that directory
and ran only the 67 remaining nodes, keeping the original ERROR, 12 PASS and all
costs. There was no financial retry or production-source change for this repair.

Guarded commands, including the failed preparation attempt, total
**107.298702577 seconds**; maximum sampled owned RSS **901,308,416 bytes**.
These are command measurements, not full task duration or a speedup claim.
Compiler logs retain the two existing private-interface warning headers and four
PyO3 migration warnings; this result is not a warning-free build certificate.
Exact host inactive-scratch cleanup and protected/source/artifact hashes are in
the machine index. Exercised binary, complete packets, source preimages, logs
and the failed receipt remain retained.

## Required Next Work

Qualify the policy/schema/getter and actual corrected financial outputs through
an exact newly built native wheel, including prepared/public routes and
retention/ownership. No existing wheel is relabeled as supporting the new policy.
Then finish the remaining chronological Python/Numba/Rust, public multi-TP,
venue-profile, campaign outcome/win-rate and Mode4/5/holdout continuity gates.
Default migration, final artifacts/installed consumers and parent 16.7/16.8
acceptance remain open. No optimizer, wheel producer, external native financial
call, network, CI, push or release occurred in this lane.
