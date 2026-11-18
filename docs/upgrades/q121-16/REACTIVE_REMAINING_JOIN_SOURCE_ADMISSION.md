# Reactive WFO: Batch, Precomputed Reuse And Cold-OOS Source Joins

18 November 2026 UTC, baseline `17c53f1`, existing Q121-16.7 completion authority.
Previous turn PROGRESS: twelve actual public controls, no whole-study claim.
Read [phase](../../../upgrade/implement.md#q121-16-7),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), ownership/WFO ADRs and
cleanup. Preserve all prior failures, economics and INCONCLUSIVE measurements.

## Scope And Invariants

Join the existing R3B scheduler to one shared native capture per actual chunk,
with ordered participant task/request IDs and a separate shared callback owner.
Do not multiply callbacks or execution crossings by candidate count. Reserve
source tasks before original strategy/native dispatch; retain prepare, execution,
candidate-local failure and output-adaptation prefixes before runner reset.
Logical evaluation completion and native participant validity stay distinct.

Reuse the original precomputed scores without a new account or native capture.
Add capture-local origin references from each reused task to the exact earlier
physical participant, preserving cutoff/params/metric/economics/retention identity.
Missing, stale or foreign provenance must be explicit, never inferred from row
order or promoted to complete. Do not change cache lookup, score, pruning,
sampler ask/tell, RNG draws, ranking or tie-breaks to satisfy telemetry.

Join selected reset-flat cold-OOS through the existing prepared `run_window`
control hook. Keep the original account/profile/clock/funding/fill/metric path;
do not enable a new metric reducer, force audit, add a shadow account or change
deadline/cancellation behavior. Preserve original exceptions and available work.
Capture off remains lazy and original delegates are called exactly once.

Existing work schemas/collector, shared lineage and original execution are
authorities. Extend small focused helpers, not endpoints/ledgers/cache engines.
Native reducer observations retain their unit; no scored-bar/six-counter or
whole-study certificate follows from source tests. Actual public, original-metric,
mature-meta, performance/soak and final16.8 qualification remain required.

## Work, Tests And Boundaries

Main owns batch/shared/reuse helpers and narrow integration; a disjoint agent
may own only cold-OOS helper/tests. Close all writers before source seal.
Test shared versus participant identity/counts, local/global failures, missing
work, exactly-once delegation, cache reuse with zero new execution, source
origin/role/generation/cutoff invalidation, cold profile preservation, rollback,
error precedence, detached lifetime, disabled paths and capacity-before-work.
Run affected source/cold regression and architecture; no native/account/optimizer/
model fit/build/network/benchmark/CI/release in this source lane.

Fresh hard stop 14:00 UTC today; source commands at most120s each/600s cumulative,
including failures and180s conservative final allowance. One worker/thread,
RSS512MiB, RAM available512MiB, retained6MiB/scratch1MiB/publication2MiB;
9MiB prospective peak above unchanged5GiB disk reserve. Parent custody is
`reactive-wfo-public-controls-01/final-protected-delta.json`. Save exact affected
source/document preimages before edits; bounded two full hash passes32GiB each.
Disposable scratch only `reactive-remaining-join-source-01/scratch` under the
same ignored attempt root. Keep actual work/FAILs and cleanup receipt.

## Optional Bytecode Recovery

Read-only inventory found no32MiB recovery; do not claim otherwise. Before source
edits, register an exact bounded allowlist of generated unprotected `.pyc` with
regular in-repo sources, matching current header/source timestamp-size, no links,
no RECORD ownership and no preserved scientific/JIT artifacts. Exclude stale,
unknown or external paths, `.nbc/.nbi`, source/dependencies/env and all historical
evidence. Host PID/cwd/FD/maps plus file/source identity checks precede unlink;
save inventory/observed free delta and verify source hashes afterwards. This is
cache-only recovery, never the historical429-group dedup or environment deletion.
No deletion occurs merely because an agent's sandbox process view is empty.

The unchanged previously qualified bytecode helper selected zero current files:
431 RECORD-owned excluded,92 unsafe-source and113 unsafe-header candidates
excluded. The plan/entry remain read-only evidence; no cleanup or reclaimed-byte
claim follows. Do not weaken that helper. Before source execution, refine only
this small source lane's storage forecast to retained5.5MiB/scratch0.25MiB/
publication1.5MiB (7.25MiB total), using parent-linked manifests and compression.
Previous source-lane retention was3.4MiB and its pytest scratch tiny; the new
lane also retains the unsuccessful read-only inventory. Caps/actual sizes are
enforced;5GiB reserve and every financial/methodology gate remain unchanged.

After all writers closed, the concrete files permit a tighter final source
forecast before tests: retained4.5MiB/scratch0.25MiB/publication1MiB (5.75MiB).
Two preimage archives are about1.3MiB each; source seals/JUnit/logs/deltas and
the read-only inventory fit the remaining1.9MiB. The previous scoped commit
used about0.55MiB filesystem allocation;1MiB publication is reserved here.
No data/native staging exists in this source-only lane. These are lower enforced
storage ceilings, not permission to drop evidence; overflow or reserve loss
stops the lane. Do not delete rejected bytecode candidates to make it fit.
