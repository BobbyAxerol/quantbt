# Recorded Facts And Bracket Policies: Source Admission

21 November 2026, baseline`f71a465`. Continuing approved P2/16.7 scope under
the [completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[unified execution plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Read the detailed guide's
[algorithm authority](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[integration](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-41),
[acceptance ladder](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [architecture](../../architecture/execution-plan.md).

## Confirmed Gap And Versioned Extension

Python and Rust explicitly reject any nonempty recorded-report/algorithm
combination. That is a valid capability guard, not a financial bug. The existing
native ObservedReport authority already deduplicates source reports, applies
actual financial operations once and refreshes native/client algorithms at
their respective available/received frontiers. Do not merely remove the guard.

Introduce exact frozen`RecordedAlgorithmOrderBundleV2`, a versioned variant of
the existing order bundle, with schema2 and fixed`execution_facts_v1` policy.
The schema1class/fields/defaults/pickle shape are unchanged. Initially permit
only existing`ActualFillBracket`tasks, native or client, and nonempty original
incremental/cumulative recorded executions. Reuse all shared constraints,
clocks, IDs, actor dispatch, reservations, reports and financial owner.

Every quantity-changing report still requires its actual operation. Identical
retries retain the existing report/operation identity and must not add PnL,
fees, quantity or anchor weight. Quantity-only reconciliation cannot invent a
fill. Block corrections/replacements before mutation: changing a historical
fill underneath active children needs another qualified contract. Do not alter
the existing standalone-recorded correction path.

Reject synthetic opportunities/liquidity, package tasks, declared business
responses, fee-volume/definition revisions, unsupported policy types and
quote-budget commands in this variant. Bar-controller exclusive authority
continues to reject it. Native order placement/cancel/acceptance are modeled;
executions are caller-recorded facts, not authenticated venue observations.
This does not certify OKX attached activation, Close-All or real reconnect.

Add capability`order_recorded_algorithms_v1` for this exact variant. Both
legacy-component and envelope callers require it; old wheels reject before
account mutation, never ignore schema2 or silently fall back to schema1.
Native cold ingress independently validates the exact class and combinations.
The financial envelope remains version1; its supported component variants are
explicit. Output metadata identifies modeled task generation separately from
recorded fill/accounting authority, without changing legacy-default metadata.

### Pre-Implementation Safety Review

Independent read-only review confirmed report publication already normalizes
fill delta and execution-detail watermark; no repair to that authority is
justified. Keep it unchanged. V2 must additionally reject nonzero recorded fees
in any declared spot base currency (gross-entry quotas do not certify net
acquired-base sizing), and IOC/FOK/post-only entry templates or scheduled places
on this liquidity-free route. Permit GTC/GTD only; do not relax arrival rules.
Reject top-level financial fill/correction operations as a competing execution
authority; recorded operations remain the sole fill ingress. Product-managed
position lifecycle is not admitted in this first recorded-policy variant.
These are explicit capability exclusions, not widened margin predicates.
The base-fee exclusion deliberately covers every declared spot binding, not
an unqualified inference of campaign ownership from a shared account. Native
V2 recognition must also reject subclass/schema-downgrade attempts, rather
than treating a mutated V2object as a legacy modeled request. Review found and
closed that source-boundary issue before any native execution.
The second review also identified callback ingress as a bypass of the same
TIF/post-only exclusion. Extend the exact same predicate to native feedback,
before staging commands, deriving its scope from the already-lowered recorded
report/algorithm plan. Do not disable feedback or relax any existing lots,
namespace or amendment guard. Keep a genuine extra pre-edit image of
`feedback_financial.rs` before changing it (18initial images plus this one).
Native schema1detection must not import a new Python module on an old core;
consult an already-loaded variant class only, while schema2still requires it.
One documentation patch was rejected before mutation because of a context
typo; the corrected admission precedes all financial-source changes.

## Source Witnesses And Later Native Gates

Current increment: typed positive/negative fixtures, strict component traversal,
capability discovery/old-reader rejection, mutable/subclass/unknown-field
rejection, copy/pickle and unchanged schema1 roster. Focused recorded/transport/
bracket regressions, touched Rust formatting and architecture. Author native
cold-ingress tests but mark them NOT_RUN; no Rust compile/account/build here.

Later native acceptance must prove exact financial/posting identity: 3lots at
100 plus2at110 gives VWAP104, not requested-price100. With one-unit fee per
fill and opening20,000, cash after those two entries is19,478. Two exits at
114for2lots and94for3lots, each fee1, yield final19,986: net-14. Retry of the
same cumulative5lots must not make8/10lots or duplicate fees/anchor weight.
Also require quantity-only/fact mismatch errors, partial/strict-full/terminal
activation, delayed feedback/pending-cancel, future mutation, retention parity
and unsupported-correction rollback. Those actual controls need their own
artifact/source/output admission; source tests do not substitute for them.

## Budget And Custody

New source grant: hard stop21November19:15UTC, source commands<=600seconds
cumulative, metadata120/host custody360 within1,200seconds failure-inclusive.
One worker/numeric thread; RSS<=512MiB, scratch<=64MiB, retained<=64MiB plus
8MiBpublication. Keep RAMavailable>=512MiB, disk>=5GiB+136MiBwholeforecast,
inodes>=10,000; each guarded command<=180seconds. Exact scratch inventory is
the new`recorded-algorithm-source-01/scratch` only.

Before edits retain genuine current images and inherited hashes; pin all
transitive source/tests/runtime guards. Preserve every FAIL and debit. On an
in-scope recovery document the cause/new source and remaining work, then
requalify affected nodes; no financial retry or broadened gate. Finish with
two host PID/FD/maps checks, two inherited hash passes, lossless synthetic
scratch custody and exact inactive cleanup/local commit. Keep original sources,
artifacts, all research evidence/private alphas/env/offline dependencies.
No HTTP, optimizer, financial execution, native import/JIT/compile/build,
CI/push/release/default promotion. P2/P3/16.7/16.8remain open.
