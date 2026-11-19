# P0 Shared Prepared Cache And Consumer Admission

19 November 2026 UTC; baseline `3df5973`, under approved
[P0--P3](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Scope And Invariants

Extend the existing NativeExecutionPreparationCache through a focused sibling
builder: immutable V2 templates/windows/command requests, exact clock/mask
inputs, complete cache keys, current capability/schema checks even on reuse,
and no cached mutable account/order/RNG state. Keep legacy V1/default behavior.
Allow explicit one-shot request preparation without duplicate Python digest,
while native validation/fingerprinting remains authoritative.

Add strict, immutable versioned consumer snapshots for the complete native V2
output. Reuse shared RawEngineSummary and snapshot storage/copy/pickle machinery;
preserve chronology, retention, terminal facts and original native MET V2 fields.
RawEngineResult V1 lacks required chronology and some per-bar counters: do not
invent zero counters, derive an independent account/metric path, or silently
replace the legacy Python metric owner. This is preparation and retained-fact
adaptation, not whole EngineSPI/public/IR/WFO qualification.

## Test Ladder

Fake-module pure tests for missing/old capability, exact dtype/range, keys and
source invalidation, retention/copy/lifetime/budgets, plus targeted legacy pure
regressions. Synthetic snapshot/trace negatives check schema, identity, clocks,
array/header ownership, complete versus truncated support, counters and lineage.
Cold-consume all20 already saved native packets from the exact previous wheel;
no native replay for decoder recovery. Only after these gates, stage/verify the
same wheel and execute at most16 small registered prepared-cache controls,
covering candidate/profile separation, fresh/reset independence, eviction and
window clocks. Save whole inputs/outputs before assertions; no error retry,
optimizer/study rerun, Rust build, download, CI/release or default promotion.

## Resources And Custody

90minutes from initialization; at most1,200 guarded commandseconds,300 per
command, one worker/numeric thread. Source RSS512MiB/native2GiB, RAMavailable
512MiB; scratch256MiB, retained64MiB+8MiBpublication; disk reserve5GiB plus
whole328MiB remaining forecast and10,000 inodes. Parent custody is the typed
request FFI lane. Exact lane is
`.maturin/q121-16-7/attempt-001/event-chronology-prepared-01/`; cleanup inventory
is only its inactive `scratch`. Retain all source/preimages/FAILs/logs and
complete packets; host PID/FD/maps checks and two protected-hash passes before
exit. Python cache/consumer scope only; fullP0/P1--3/16.7/16.8 remains open.
