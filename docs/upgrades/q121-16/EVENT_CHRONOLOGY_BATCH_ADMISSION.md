# P0 Bounded Native Chronology Batch Admission

19 November 2026 UTC; baseline `187153f`. Continue the
[approved correction](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [completion contract](COMPLETION_EXECUTION_CONTRACT.md). Parent evidence:
[public Rust qualification](EVENT_CHRONOLOGY_PUBLIC_RUST_REPORT.md).

## Contract Before Source

1. Add `advance_chronological_v1(first_bar, command_ptr, codes, values, expiry)`
   on the existing FullReactiveSessionCore. One native owner advances 1..16
   consecutive bars with the GIL released once. Copy each input buffer once to
   Rust-owned vectors before releasing the GIL; no alias-dependent request.
   Reuse the exact single-step financial transition and committed completion
   projection, not a new engine/ledger or Python execution callback.
2. Structural preflight validates the complete chunk before mutation: current
   frontier, explicit V4 profile, mask 7, enabled exact order views/journal,
   contiguous matrix shapes, finite values, local CSR pointers and at most
   4096 input rows. Codes retain their exact IDs/source indexes; expiry remains
   exact UTC nanoseconds. Financial infeasibility still follows native reasons.
3. Return exact envelope `schema,bundle_fingerprint,first_bar,next_bar,tuple_cells,steps`;
   schema `quantbt.native_event.chronology_batch.v1`. Each step has exactly
   `step,orders,journal`, reusing all three already qualified V1 schemas.
   Preserve every requested field, actual phase offset and cumulative cursor.
   The combined normalized tuple-cell ceiling is 100000: root 6 plus per-step
   wrapper 3 and existing step/view/journal cell counts. Count native-owned
   captures before starting another financial step. On overflow/error retain
   the whole committed prefix and stopped owner, mark incomplete, and fail;
   do not truncate, replay or return partial success. The threshold is an
   enforced output limit, not a claim of a universal static bound or long audit.
4. Retain a detached native committed chunk until replaced by a later commit or
   reset. Getter requires its exact committed frontier; uncertain/tentative
   owners reject. Boundary cancellation includes the just-committed step in
   exception custody. Reset preserves immutable configuration, not prior output.
5. Public static V4 Rust uses bounded chunks through the existing adapter. It
   compiles commands once per chunk, then only projects native results; callbacks
   remain per-step and never observe a future chunk. Output retention, costs,
   command identities and financial policy stay unchanged. Deferred report
   compaction must not discard later input metadata inside the chunk.
   Split chunks at the input-row ceiling. A single existing bar with more than
   4096 commands retains the already qualified Rust single-step transport with
   explicit `static_native_step_compat_bars`/transport metadata; no Python
   financial fallback, rejected formerly valid tape or claim of batch coverage
   for that shape. Tiny source tests qualify this dispatch before native work.
6. Register separate raw capability `native_event_chronological_batch_v1` and
   normalized `chronological_batch_v1`. Keep V4 bundle and legacy lifecycle/
   runtime descriptors/defaults frozen; no auto promotion. A new native wheel
   must match regenerated product identity. Prepared FullRunner ABI0.5, compiled
   Numba, IR and WFO remain required downstream; this is not their certificate.

## Verification And Work

Disjoint source writers, then serial generation/format/source/architecture.
Pure tests cover exact DTO fields/cells/cursors/partial rejection, frozen
retention, compaction/identity, static versus callback dispatch, old-wheel guards
and original historical unsupported-test migration. Rust tests cover input
ownership and pre-mutation rejection, single-step/chunk state and trace parity,
cross-chunk frontier, reset, native cancellation/failure custody and output limits.
Offline exact binaries and one default wheel precede all external finance.

At most64 new tiny public/direct account invocations, no optimizer/study:
original open100/later-adverse and gap/MM/insolvent controls in both paths/sides;
16/17/33-bar chunk boundaries; actual parent/OCO/funding/expiry/minimum/anonymous
facts; multi-symbol joint-path arithmetic; fixed-tape future-suffix mutation;
fresh/reset/segmented ownership and report-level parity. Reuse saved outputs
only by matching fixture/source/policy identity. Do not rerun the prior fifty
public, twenty raw or eight order-view accounts. No matched speed claim without
separately registered measurements; report actual boundary counts and costs.

Fresh four-hour lane from02:45UTC. Source<=600 command seconds; native build/
qualification<=1800, <=900/build; short controls<=600 total/120per account. One
worker/numeric thread, source RSS512MiB/native2GiB, RAM available>=512MiB.
Retained128MiB plus16MiBpublication, scratch4GiB; disk reserve5GiB plus4240MiB
whole forecast. Keep native256arrays/256KiBheader/4MiB, financialJSON256KiB and
public2MiB caps; full captures precede assertions/renderer, overflow is retained.
Host ownership and protected-hash custody precede exact inactive scratch cleanup
and local commit. No network, JIT, private alpha, optimizer, CI, push or release.

The full P0--P3 and remaining16.7/16.8 objective stays open. Historical failures,
negative economics and INCONCLUSIVE performance are not upgraded by this lane.
