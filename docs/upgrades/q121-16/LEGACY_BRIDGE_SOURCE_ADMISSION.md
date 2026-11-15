# Legacy Execution Bridge - Source Qualification

15 November2026UTC. Authority:[completion](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and[owner inventory](LEGACY_ACTUAL_WORK_NEXT_HOOK_REVIEW.md).
First main read10:29:20UTC; hardstop11:29:20UTC, without renewal of other lanes.

## Contract Before Implementation

Add explicit`legacy=True`to existing run-local`capture_actual_work`, requiring
its existing lineage opt-in. Keep all disabled defaults, financial schemas and
financial collector behavior unchanged. A separate versioned detached legacy
snapshot records execution-bridge attempts, not invented financial windows.
Reuse existing strategy-generation and planned logical-task IDs; do not copy
strategy counts or a shared batch crossing into every account.

Wire direct-target`execute_typed`and both prepared`execute_score`routes at the
actual delegation. Record an independently allocated bridge ID and exact
prepared request/binding identities before dispatch. Count crossing attempts
including raises; construction/metadata/getters/adaptation are not execution
crossings. Preserve returned execution versus later adaptation failure. Direct
same-pass owner getters may be retained as raw observations; source capture
alone does not certify the native binary or six-counter totals. Preserve raw
batch row identities/status/error slots only after returned getters; a queued,
failed or canceled row is not inferred to have started an account. Missing
owner fills/commands/scored-bar/callback authorities stay unavailable/null.

Scorer fallback must enter existing`physical_task`in planner order. Native
batch keeps its independently planned task roster and one shared crossing;
missing native start/progress exports remain explicit. Standalone/deployment
crossings without a logical task remain visible/unbound, not silently dropped
or declared complete. Other Numba/event/intrabar/package owner hooks and complete
legacy reduction are follow-up obligations, not replaced by this bridge patch.

Snapshot must be bounded, immutable/detached, owner PID/thread/task checked;
cross-run/nested scopes, capacity, error/cleanup custody and request rebinding
are fail-closed. No strategy/account/order/RNG/native owner is retained after
capture, no automatic execution retry or getter call from a cold snapshot.

## Scope And Gates

Focused shared capture/legacy bridge modules, read-only lineage accessors,
endpoint scalar fallback dispatch, native-vectorized target and prepared-eval
bridges. Source/cold tests use exact-method doubles: disabled parity, success,
native failure, adaptation failure, malformed owner getter, partial batch,
unstarted/cancel statuses, shared generation, aliases/cache and ownership/
capacity/release. Reuse unaffected existing capture/financial/lineage tests.
Review before seal; pure/negative -> architecture -> host cleanup. No actual
native/account/optimizer/build/network/benchmark/CI/release or completed-study
rerun. Original failure evidence and all historical performance verdicts stay.

Lane`.maturin/q121-16-7/attempt-001/legacy-bridge-source-01`:
source commands<=600s combined,<=180s each,1worker/thread,RSS<=512MiB,
scratch<=64MiB,retained<=32MiB,disk>=5GiB+remaining96MiB,>=10000inodes,
RAMavailable>=512MiB. Cleanup only its registered ignored pytest scratch after
host PID/FD/maps checks; preserve all source/artifacts/data/receipts/FAILs/env/
offline cache. Physical native owner proof, complete legacy counters, affected
matched Mode1measurement, fullcurrentCarry/writer/phasecost, soak and16.8remain.
