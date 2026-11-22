# Bound Funded Source And Shared Reporting: Admission

22 November 2026 UTC, baseline `ae509f2`, Q121-16.7 EXM-04/05/06 within the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), not a new phase.
Follow [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[funding foundation](FINANCIAL_FUNDING_ATTRIBUTION_SOURCE_REPORT.md),
[architecture](../../architecture/execution-plan.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). All work is local; no CI/release.

## Gap And Final Behavior

The foundation attributes counts but is not yet bound to the executed result or
selected by the shared financial producer. Complete that path for original
Linear fills, one physical account/native currency, flat opening inventory and
discharged reservations, on static financial and ordinary-order routes. Do not
add a matching/account engine, a strategy-specific endpoint or a separate metric
reducer. Unqualified products/borrow/mixed currencies/fill corrections and
economic action completion remain explicit, not silently promoted.

For each complete episode at the actual result's as-of horizon:

`net = native realized gross - recorded signed fees + paid signed funding`.

`allocated_funding_cost = -paid signed funding`. Funding credits are not fees.
Open residual realized net includes its assigned paid funding, but stays open.
Unpaid entitlement or unavailable membership blocks a complete funded report;
neither is zero cost. Final native payment vintages are as-of authoritative;
do not claim missing per-correction-event targets or general fill-restatement
lineage. Do not fabricate holding bars, denominators, unrealized PnL, action
completion, FX NAV or a return panel from these counts.

## Versioned Source And Immutable Ownership

Add a typed funded source composed from the unchanged FinancialOutcomeSourceV1
and the immutable complete native carry chronology. Preserve old V1 dataclass
fields, identities, copy/pickle and default no-funding output byte semantics.
Do not relax the old producer to accept monetary carry without the new source.
The source digest joins executed binding, full page identity and full chronology
identity, native currency and declared limits. A free adapted old result cannot
mint the original before-execution witness.

Read `carry_trace` as the existing native readonly one-dimensional int64 buffer
and exact visited count; no cast from float/unsigned/mutable arrays. Check limits
before tuple materialization. Native header/owner/generation/horizon must agree
before and after collection. Before reduction, re-read complete page and trace
facts from that same original owner and compare identities. Copy/pickle reuses
immutable facts, never account/order/RNG state. Getter failures retain their
original exception/owner, not a score0 or partial successful report.

Budget the combined pages plus trace rows/JSON and both reading passes. Report
metadata contains identities/counts/clock scope, not a duplicate full trace;
the full retained source/native audit stays available. Limits are caller-visible
resource declarations; exceeding them is unavailable, never truncation or a
shorter financial horizon. The existing200,000-row chronology ceiling remains
explicit; do not promise unbounded history support or silently raise it.

## Normalization And Shared Consumer

Use focused funded normalization and existing unit/position/resource/cash
validators. Small explicit private helper extensions may admit only validated
Funding SettledCashflow roots and entitlement/payment facts. Defaults still
reject those roots. Reconcile every operation, Available/Reserved transfer,
fill/fee link, funding cash root, complete terminal position and total native
cash: wallet delta equals all-episode net plus assigned paid funding. Do not
strip funding rows and present filtered pages as an original complete audit.

Retain native carry clock/frontier checks on both routes; static carry has no
configured order owner, while ordinary-order carry must retain exact links.
Keep strict risk/product/algorithm guards; no generic boolean means skip all
account checks. New funded normalization has its own versioned result because
the original projection's cash identity intentionally excludes funding.

The common factory/producer registry recognizes the new exact source type and
feeds the same RecordedOutcome, ReportingContractV1 and completed-outcome
reducer. Existing non-funding branches, statistics, policy/objectives and
score/legacy hot paths remain unchanged. Add explicit as-of funding provenance,
opening/terminal cash reconciliation and source limits to JSON/public docs.

## Qualification And Resources

Disjoint normalizer/source/test writers close before seal. Test actual shared
consumer/summary groups over literal getter doubles, including paid long debit,
short credit, partials, reversal, equal-time funding-before-fill, delayed
entitlement/payment, final corrected vintage and discharged reservations.
Counterexamples cover row/owner/clock/amount/revision tampering, unpaid/missing
facts, foreign units, dtype/ownership/limits, copy/pickle and unknown errors.
Run affected old source/report/binding/feature regressions and architecture.
No source-only fixture is described as an installed or actual native witness.

This grant is source/cold only:0native imports, accounts, sessions, optimizer,
fits, JIT, build, network or private alpha. Current public/native funded controls
require a subsequent exact-roster/runtime/output admission after source gates.
Reuse valid old accounts rather than replaying them for a newer receipt; old
A09 remains carry-in unavailable. Final installed consumers remain16.8 work.

Lane `.maturin/q121-16-7/attempt-001/financial-funded-source-integration-01`.
Prospective maximum900source-command seconds,180publisher and360custody within
1,800total, <=300seconds/source command, hard stop22Nov15:00UTC. One worker and
numeric thread, source RSS512MiB, scratch64MiB, retained96+16MiB, available
RAM512MiB, disk5GiB plus whole remaining forecast, inodes10000. Before edits,
retain genuine preimages of changed existing source/docs/plan; new files have
no ancestor. Preserve all previous FAILs, costs, post-custody validations and
owner plan hunk. Diagnose then document narrow successors; no blind retries.

Exit needs source/cold/architecture/publisher proof, honest report/index,
failure-inclusive work ledger, two full inherited hash passes, two host
PID/FD/maps checks, exact ignored inactive scratch cleanup and local commit.
Funded public/runtime, wider correction/action/R04/R05/16.7and16.8remain OPEN
until their own evidence is complete; no CI/push/release or default promotion.

## Opening-Baseline Review Amendment

Source review found a real foundation gap: a complete flat opening may retain
explicit zero-lot rows and an already-realized baseline. Rebuilding its comparison
projection with an empty opening tuple rejects that valid native representation.
Preserve all recorded zero-lot/realized baseline rows, validate their account /
instrument, and compare with the same native opening state. Do not strip rows,
erase prior realized counts or count them as current PnL. Nonzero carry-in lots
remain unavailable. The additional existing foundation source preimage is
retained before this narrow fix; add explicit flat-row/baseline and invalid-owner
tests to the new normalization suite and retain the existing164regression cases.
