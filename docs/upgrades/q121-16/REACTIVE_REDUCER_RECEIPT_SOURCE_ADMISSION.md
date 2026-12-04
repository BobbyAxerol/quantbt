# Reactive Reducer Receipt Source Admission

18 November 2026 UTC, baseline `015ef79`, continuing auto-approved Q121-16.7
actual-work closure. This is not P0 clock implementation, a new scorer or a
weaker replacement for the complete six-counter/whole-study requirements.

## Producer Contract
Add a fixed-size, versioned internal receipt to the original
`ReactiveOnlineScoreV1` only when existing physical-work capture is enabled.
Record entered/completed account-mark reductions at the actual `observe`;
record finite accepted bar/daily return samples at their actual acceptance;
record final population choice/sample count only after the original `finish`.
The first mark is one actual mark, not an inferred return. Day-close/terminal
flush may produce a different sample count. Invalid inputs retain an entered,
not completed mark. Counter overflow or duplicate finalization invalidates the
telemetry without changing financial/scoring exceptions or numeric formulas.

Mirror snapshots to the existing shared physical-work owner after observations
and finish so failure/output destruction cannot erase the known prefix. Do not
call finish while harvesting errors. Batch participants keep their own scorer;
the shared callback owner does not acquire fictitious score observations.

V1 external payload/validator and `scored_bars=None` remain unchanged. This
internal source increment does not advertise a new wheel capability or publish
a new mapping. Versioned getter/transport, original Python observer reduction,
native/public/installed proof and explicit scored-bar mapping remain required
subsequent work before six-counter completeness. No counts from requested
window length, result-array length or native steps merely matching a fixture.

## Evidence And Admission
Freeze source before patch; preserve baseline and corrected source tests.
Direct `rustc --test` compiles the actual standalone reducer plus receipt module
offline and executes its full unit roster. It is scoring-unit proof, not FFI
or account execution. Author source integration tests for shared-owner custody,
failure/scoring-disabled/batch/reset paths; type-check all native tests offline
if admitted within forecast. Do not call authored tests PASS without execution.
Compare original score snapshots to capture-disabled/enabled paths; preserve
NaN/inf legacy numeric behavior and default output shape. Architecture/source
checks are additional, not runtime/native substitutes.

Fresh 90 minutes from initialization, 900 command seconds total including
publication; source/test commands<=120 seconds, offline compilation/check<=600.
One worker/thread, source RSS512 MiB and compile RSS2 GiB, scratch<=2 GiB,
retained<=64 MiB plus publication8 MiB; disk>=5 GiB plus whole forecast and
available RAM>=512 MiB. No wheel producer, Python financial calls, optimizer,
private alpha, network, CI/release or change to scope/estimator/defaults.
Host ownership/protected-hash checks precede exact inactive compiler scratch
cleanup. Keep every original/failed receipt and exact exercised unit binary.
Parent custody: `outcome-projection-source-01/publication/final-protected-delta.json`.
