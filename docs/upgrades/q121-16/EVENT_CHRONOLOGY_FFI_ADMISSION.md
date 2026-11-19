# P0 Chronology FFI And Exact Native Boundary Admission

18 November 2026 UTC, baseline `352cde3`; fresh three-hour grant starts
23:54:34 UTC. Continue the [approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide 13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide 42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and cleanup rules.

## Contract Before Source Changes

1. Preserve the exact V4 bundle and public Python financial semantics. Put its
   existing spec in a separate canonical JSON registry and generate shared
   Python/Rust binding constants. Prove the old bundle SHA-256 unchanged; the
   historical classification string is not native routing authority. Do not
   alter frozen V2/V3 registries, API 0.4/core ABI 0.5 or defaults.
2. Extend the existing `FullReactiveSessionCore`, not another account/bridge.
   Configure explicit opening clocks, path, minimum notionals and exact bundle
   identity before stepping. Old wheels lack the new raw capability and must
   fail before execution. The separate descriptor claims only this typed-step
   transport, not batched/static/public-facade/WFO superiority or support.
3. Add exact legacy-event/fill offsets to trigger, funding and liquidation
   records. Join by these offsets and phase spans; do not sort by timestamp or
   confuse trigger with fill. Keep integer IDs/clocks exact beyond 2**53.
   Legacy counters stay legacy; expose separately named semantic event counts.
4. Return a versioned detached snapshot with primitive tuples, explicit schema,
   bundle identity, phase codes, offsets, amounts and inventory witnesses.
   Unknown fields/versions, invalid clocks/cursors/nonfinite values and missing
   phase coverage reject. Caller mutation/reset must not mutate prior snapshots.
   Codec failure after commit preserves actual owner/diagnostics and fails;
   no account replay, guessed output or fabricated zero score.
5. A shared pure Python decoder will consume this actual FFI output, not a
   parallel financial evaluator. Existing public V4 Rust guards stay until
   callback/static transport, complete result and accounting parity are ready.
   This required boundary increment does not reduce the remaining P0/P3 scope.

## Gates And Bounded Controls

Seal only after disjoint source writers finish. Run generator/frozen-hash,
pure/negative/ownership decoder tests, scoped formatting and architecture.
Compile offline library/FFI tests with test-only libpython linkage, retain exact
binaries, list names and execute required current nodes. Default native wheel
has no test linkage override. Produce at most one wheel after source/unit gates;
stage exact RECORD/hash/origin/descriptor before direct financial controls.

At most 20 fresh direct-FFI account controls (separate from Rust synthetic unit
accounts), each <=120 seconds; original opening/gap/MM geometries, trigger and
suffix, funding/expiry, integer identity, output-mask parity and reset/ownership.
Save full inputs and flattened complete typed outputs before assertions. Cap
each native packet at 256 arrays/256 KiB header/4 MiB, financial JSON256 KiB and
public JSON2 MiB; no truncation. Decoder testing uses saved packets if a report
assertion fails; financial failures stop and require registered diagnosis.
No optimizer, old study/account rerun, benchmark, network, CI or release.

## Resources And Exit

One build/financial/test worker and numeric thread. Source/pure RSS512 MiB,
compiler/FFI/runtime RSS2 GiB, available RAM>=512 MiB. Source commands <=600
seconds; build/qualification <=1,800 seconds cumulatively, <=900 per build.
Retained <=128 MiB plus16 MiB publication, scratch<=4 GiB; disk reserve5 GiB
plus4,240 MiB whole peak. Direct controls <=600 seconds total, budget separate
but within the same three-hour wall. No deadline reset on a failure.

Retain all FAILs, exact source preimages, exercised binaries/wheel/raw packets;
register narrow successors under existing auto-approval, never blind retry.
Host-visible ownership, full protected hash readbacks and exact inactive
scratch/staging cleanup precede report/current-status update and local commit.
Final native/public/compiled/WFO and 16.8 qualification remain mandatory.

## Pre-Seal Independent Review

Read-only review found three source gaps before any compile or account: IR
methods could bypass V4 transport admission; a cancellation at commit discarded
the completed result; a failed next step could overwrite previous trace buffers.
Guard all three IR routes; preserve the legacy error while making the completed
step available to the existing output owner; separate working/committed trace
storage. Retain an exact runtime-source preimage and add a boundary-cancellation
unit. This is output/ownership correction, not a margin or matching change.
