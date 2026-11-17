# Reactive Work Joins - Prospective Source Admission

17 November 2026 UTC. Source baseline `07e3cad8ba1541e03c03bd15ce6985d6c097ad22`.
Planning starts 16:00 UTC, hard stop 18:00 UTC. New scope under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[Q121-16.7](../../../upgrade/implement.md#q121-16-7), guide Q121-03/15 and
chapter 42. This is not renewal of the completed interactive-source lane.

## Goal And Contracts

Join physical work to the existing feedback and numeric reactive owners before
one later current-native qualification. No second account, engine, scheduler or
bridge, no default callback/wake/scoring/retention/economic change.

1. Feedback's legacy FullSession branch exposes the existing versioned physical
   snapshot on actual begin/step/retry/commit/abort. The financial-request branch
   retains its own canonical financial-work authority and explicitly rejects this
   legacy probe. Snapshot/reset/close and error ownership remain separate.
2. Numeric every-bar/sparse/block runners attach to their actual FullSession and
   preserve per-run work even when local output is dropped on a callback/provider
   failure. Existing execution loops, including sparse gaps, are not skipped.
3. Callback counters observe the actual Python call after context/writer is
   ready, including raises. Existing logical diagnostics keep their meaning.
   A candidate-batch dispatch is one physical Python call, not one per candidate;
   publish its shared owner separately, with unallocated participant counts.
4. Metric observations are counted only around the actual optional native
   reducer's `observe`, not `bars_processed`, requested horizon, path padding or
   finalization. When scalar reduction is off, scoring work remains unavailable.
   Observation units and execution steps remain distinct.
5. Capture is opt-in. Capture-off keeps existing public output shape and does
   not allocate work snapshots. Return/exception/cancellation paths preserve
   known prefixes, pending/unknown fields and the original exception. No implicit
   retry, getter-driven execution or partial success certificate.
6. Detached work must survive output consumption, reset and release. New capture
   after a terminal lifetime requires explicit reset; independent candidates do
   not share mutable account/order/RNG/work state. Shared batch-dispatch state is
   telemetry only, not an account. Exact caller identities are validated before
   mutation; full caller/input/FFI lineage still needs actual integration proof.

## Work Ownership And Verification

Main owns `reactive_numeric.rs` and a focused native work-state module/tests.
One agent owns only `feedback_session.rs` and focused Rust feedback tests; no
overlap, tests/imports/finance/build/network or commits by the agent. Record
source preimages before edits and close all writers before sealing.

Reuse unchanged engine/physical-snapshot and Python dispatch witnesses only by
exact source/dependency binding. Execute affected native offline units and new
literal tests for callback success/raise/preflight, scalar-on/off, sparse gap,
batch deduplication/partial candidate failure, failure-prefix capture, reset and
frozen output. Source/cold and architecture gates precede offline compilation.
This does not certify release-wheel/public-WFO/process/soak coverage or latency.

## Resources And Cleanup

One test/compiler worker and numeric thread, symbol-free offline test profiles;
libpython linkage only for test binary. Source RSS <=512 MiB; compiler/tests
<=2 GiB, RAM available >=512 MiB. Scratch <=384 MiB, retained <=64 MiB; require
disk >=5 GiB plus remaining full forecast and >=10,000 free inodes. The previous
fresh FFI target sampled 263,352,320 scratch bytes; do not retain unrelated Cargo
stages beside it. Commands <=1,800 s, each <=900 s, plus 600 s planning booking;
hard stop above is not reset by failure. No release build or external Python
financial runner/optimizer/JIT/network/CI/release in this source lane. Embedded
Python strategy/array calls in Rust unit fixtures are counted as unit work, not
misreported as an absence of execution.

Reuse only authenticated serial-owner command/guard utility code from the prior
source lane with a new explicit root, source manifest, deadline, resource plan
and receipts; no old registration/grant is borrowed. Preserve every failure and
cost; diagnose before an in-scope successor, never retry finance blindly.
Disposable inventory is only this lane's compiler/test scratch. Host PID/FD/maps,
protected source/artifact/evidence hashes, exact test-binary retention and actual
free-space cleanup receipt precede local commit. All old wheels/evidence/data/
source/preimages/env/offline cache remain protected. Numeric/process full WFO,
remaining owners/scoring, active cancel/reset/soak/performance and 16.8 stay open.
