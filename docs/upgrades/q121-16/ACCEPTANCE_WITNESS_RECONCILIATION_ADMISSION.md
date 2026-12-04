# Existing Witness Reconciliation Admission

Continuing Q121-16.8 C/E/F under the owner-approved
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), not a new phase or
runtime grant. Follow the [phase](../../../upgrade/implement.md#q121-16-8),
[guide 16.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16)
and [cleanup rules](../../BUILD_TEST_CLEANUP.md).

## Work And Decision

Reconcile the specific missing-witness cards from the immutable
[clause map](ACCEPTANCE_SCOPE_MAP_REPORT.md) against existing source assertions,
executed logs, original packets and exact dependency rosters. Main reviews the
receipt/reward golden and public real-policy family/generic pairs. Two disjoint
read-only delegates inspect hedge/atomic cards and APF/causal/reference cards;
their only writes are their own ignored JSON findings. No new tests of the
financial engine, accounts, optimizer, model fit, artifacts, data or fidelity.

Publish an additive field-level reconciliation, keeping the original map and
every FAIL. Finding an exact source assertion resolves a source-search gap, not
an executed/current acceptance gap. An old real-policy pair is valid historical
evidence; private alpha code is not required. Current promotion requires the
actual exercised receipt and affected dependency identity. Separate current
kernel, public, installed, historical and absent evidence. Do not manufacture
whole-requirement acceptance, data calibration or a new runtime requirement.

## Budget, Failure And Custody

Lane `.maturin/q121-16-8/attempt-002/acceptance-witness-reconciliation-01`.
Opening and a new 60-minute hard stop are persisted before work; prior grants
are neither reset nor reused. Source commands <=600 seconds, including two
delegates <=90 seconds each; whole lane including host custody <=1,800 seconds.
Source RSS <=512 MiB each, aggregate <=1.5 GiB, RAM available >=512 MiB.
Retained <=16 MiB, scratch zero; disk reserve >=5 GiB plus32 MiB forecast.
No SDK/native import, execution, build, network, benchmark, CI or release.

Keep input/code hashes, full findings and negative boundary tests. A failed
reader/assertion is saved before diagnosis; a narrow prospective source-only
successor must preserve all previous work and costs. No financial retry.
Before exit, close delegates, verify report/index and current source identities,
then perform no-deletion host custody inheriting the clause-map terminal chain,
with two complete protected-file hash passes. No caches/environments are created
or deleted. Commit only the scoped report/index/journal changes locally.
