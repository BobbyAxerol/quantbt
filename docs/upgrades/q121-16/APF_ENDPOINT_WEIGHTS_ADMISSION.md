# A121-17 Endpoint-Choice Audit: Contract And Qualification

24 November 2026 UTC. Opening read03:23:33UTC, new hard stop04:53:33UTC.
Existing [Q121-16.8](../../../upgrade/implement.md#q121-16-8) and
[owner completion contract](COMPLETION_EXECUTION_CONTRACT.md). Previous goal
turn made authoritative progress:6source nodes/4literal remainders/A121-20reuse,
public regression promotion and terminal custody, commit3c76f61. It did not
close A121-17 or renew an earlier grant.

## Exact Missing Behavior

The guide requires post-outcome changes to statistical endpoint weights to be
marked exploratory. Current registration covers recipe/mandate/baseline only.
Do not substitute allocator `max_weight` or capital allocation; do not invent
a new weighted statistical estimator, composite utility, CI allocation or
automatic candidate decision merely to make the test green.

Add an explicit immutable `APFEndpointWeights` declaration with the three
existing contrast endpoints `mean_return`, `max_drawdown`, `loss_es`. Fields
are finite nonnegative priorities, at most1 each, sum1 within relative1e-12;
no implicit renormalization, defaults, learned weights or cross-unit sum.
Canonical serialization uses explicit float values and a versioned schema.
These are **caller-declared endpoint priorities for audit**, not coefficients
applied to covariance, bootstrap intervals, materiality or canonical verdicts.
The report must retain this distinction and never advertise weighted execution.

Extend `APFResearchRegistration` only opt-in. Absent endpoint weights keeps the
exact V1 serialization/identity/default outputs. Explicit frozen weights use
registrationV2; V1 cannot smuggle that field, V2 requires it, unknown versions
fail. Current weights are supplied separately to existing `apf(...)` and CLI
`--endpoint-weights`, with an explicit research registration/recipe. A frozen
weighted registration with missing current weights is rejected before source
work; never infer that missing means unchanged. A previously unregistered
endpoint choice may be reviewed as a changed choice, not retroactively frozen.

Review binds registered/current weight identities in the same choice/cache
contract. Changed choices with a prior accessed result receive
EXPLORATORY_POST_OUTCOME_REVISION; no prior/access evidence is invented.
Unknown chronology remains unverified. Retain both vectors privately; public
summary hides them and private IDs/reasons. Markdown explicitly distinguishes
endpoint priorities from capital weights and statistical calculation. Old
registrations/results/thresholds remain immutable. Existing numerical methods,
Ridge/sampler/financial paths, defaults and all native sources are unchanged.

## Tests And Invalidation

Before patching, retain genuine source/document preimages and complete V1
baseline JSON/public JSON/Markdown/identity on fixed small synthetic APF inputs.
Then test validation, schema round-trip/copy/pickle/immutability, literal
endpoint-weight changes after outcomes, original/current vectors and chronology,
materiality preservation, cache miss/hit/rejection-before-work, redaction and
CLI/service parity. New numerical paths and existing registration regressions
must use actual unchanged canonical functions, not fake fitted results. No
account, optimizer or learning-procedure study is needed to test this audit.

Changes invalidate the affected core APF registration/dispatch/render/CLI
proof, not native accounting or all old financial studies. After source gates
PASS, freeze source once, produce one wheel/sdist and one wheel from that sdist
offline, and qualify affected APF/default/CLI consumers on each exact target.
Reuse the already qualified native0.4.4 wheel, no Rust build. Verify RECORD,
source members, origins, optional exports and full requested outputs. Do not
relabel historical receipts or unrelated installed cases as current execution.

## Resource And Output Admission

Lane `.maturin/q121-16-8/attempt-002/apf-endpoint-weights-01`. Source commands
at most600s, each60s; reserve initial30s and up to45s for one disjoint test
writer, main owns production/harness. One worker/numeric thread. Source RSS
512MiB, build/installed RSS2GiB; available RAM512MiB. Source work at most256
canonical normalizations/128APFcalls,0covariance/Ridge fits,0financial accounts/
optimizer proposals. Snapshot-return analyses are not simulated accounts.

Build commands at most900s combined,300s per command, one producer with no
automatic retry. Installed consumers at most600s combined,300s per target,
up to32APFanalyses/128normalizations total,0financial invocations/fits/optimizers.
Native import is permitted only for exact installed metadata/handshake, never
session/account execution; source workers deny it. No new data/network/CI/
push/merge/tag/release/publication or default promotion.

Combined scratch512MiB (source scratch64MiB), retained64MiB including exact
artifacts/logs/pins; public JSON2MiB, each APF consumer JSON1MiB and full command
log4MiB. Keep disk5GiB plus1GiB whole forecast. Capture results before assertions;
no truncation, field/audit dropping, score0 or hidden numerical rerun. A new
failure is retained and diagnosed before a narrow documented successor.

## Custody And Exit

Anchor the last certified APF source image and its terminal receipt. Exact
genuine pre-edit bytes authorize later document/source transitions; new files
are explicit additions. Host ownership/exact scratch inventory/two complete
protected reads, custody at most240s within the same hard stop. All prior
controls/artifacts/FAILs/data/alphas/environments/offline dependencies are kept.
Only this lane's inactive reproducible build/consumer/synthetic scratch is
removed. No global cache purge or historical dedup repetition.

Exit requires actual source and affected exact-artifact proof, bounded API
documentation, additive original A121-17 field decisions and final cleanup.
It does not close other310/734/five-manifest/16.7/16.8 obligations by counts.
16.6 remains scoped complete, R05INCONCLUSIVE/accepted conditional exception
and fidelity/activity/data/lifecycle limits remain. No release claim.
