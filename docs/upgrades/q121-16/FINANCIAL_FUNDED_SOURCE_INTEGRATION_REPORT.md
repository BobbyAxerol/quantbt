# Bound Funded Source And Shared Reporting

22 November 2026 UTC, baseline `ae509f2`, planning commit `d007897`, existing
Q121-16.7 EXM-04/05/06. [Admission](FINANCIAL_FUNDED_SOURCE_INTEGRATION_ADMISSION.md),
[index](financial_funded_source_integration_result.json),
[funding foundation](FINANCIAL_FUNDING_ATTRIBUTION_SOURCE_REPORT.md).

**Qualification is source/cold only. No new native account, public funded run,
installed consumer, build, optimizer or economic study was executed.** Final
exit also requires the publisher tests and host custody receipt named in the
index; source tests alone are not a completed financial-runtime certificate.

## Implemented Contract

`FinancialFundedOutcomeSourceV1` composes the unchanged original financial
source and an immutable complete native carry chronology. The common factory
requires an actual before-execution binding, exact carry V1 profile and positive
retained entitlement/payment population; metadata injection alone cannot grant
authority. Both bounded page/trace passes must agree on owner, generation,
horizon and content. Copy/pickle retains facts and identities, not mutable
account/order/RNG state. Invalid dtype or mutable buffers are not silently cast.

The funded normalizer checks original complete pages without removing carry
rows. It joins original fills, fees, native positions, Available/Reserved
journals, paid entitlements and final payment vintages. Terminal native cash is
exactly opening cash plus realized trade net plus paid signed funding. Static
carry and configured ordinary orders retain their distinct execution/link
requirements. Outstanding reservations, unsupported products/currencies/debt,
unpaid funding and incomplete lifetimes are not treated as complete outcomes.

The existing shared producer, ReportingContractV1 and completed-outcome reducer
now consume the exact new source type. For each episode:

`net_pnl = native_realized_gross - signed_fill_fees + signed_paid_funding`.

`allocated_funding_cost = -signed_paid_funding`. Funding is not relabeled as a
fee. Partial exits remain open, with assigned funding included in open realized
net; closed win rate is undefined when there are no closed episodes. Delayed
payment remains assigned to the episode entitled at the economic boundary.
Funding precedes an equal-time fill. All amounts are retained native facts, not
rate-times-price or a Python shadow account.

Explicit zero-lot opening rows may contain an old realized baseline. The narrow
foundation fix preserves those rows and validates owner/instrument; prior PnL
is subtracted as a baseline, not reported again. Nonzero carry-in lots still
require unavailable lifetime authority. Old non-funding source fields,
identities, output and legacy V1/score behavior remain unchanged.

## Literal Source Controls

Values below are authored getter/page facts, **not additional native accounts**.

| Control | Gross | Fees | Paid Funding | Realized Net / Disposition |
|---|---:|---:|---:|---|
| Closed long | 20.00 | 0.08 | -0.17 | 19.75, one winner |
| Losing trade, funding credit | -20.00 | 0.08 | +21.00 | +0.92, one winner after all costs |
| Winning trade, funding debit | +20.00 | 0.08 | -21.00 | -1.08, one loser after all costs |
| Partial exit | 12.00 | 0.05 | -0.23 | 11.72 open realized; zero closed episodes |
| Long/short reversal | 25.00 | 0.06 | +0.08 total | 25.02 across two separately attributed episodes |
| Final revised payment | 20.00 | 0.08 | -0.05 | 19.87; do not add original and final amounts |
| Zero-lot opening baselines 77/13 counts | 20.00 | 0.08 | -0.17 | 19.75; no old realized profit added |

Delayed entitlement/payment, equal-time entry/reversal/exit, explicit zero
funding, high u64 IDs, foreign ownership, money/clock/revision mutations,
combined page/trace budgets and transport immutability have dedicated tests.

## Evidence And Retained Failure

| Current Test Roots | PASS |
|---|---:|
| New funded normalization | 70 |
| New funded source/shared reporting | 130 |
| Existing funding attribution | 164 |
| Existing static/order/shared reporting | 193 |
| Existing binding / feature roots | 827 |
| Existing audit pages / episodes / static and order projections | 668 |
| Existing executed/intrabar/event outcomes and capture | 177 |
| **Distinct current source nodes, 16 roots** | **2,229** |

Architecture PASS. Cold consumers over the five originally bound public
packets reproduce their saved report groups exactly; no before witness was
minted retrospectively. Old unbound A09 remains unavailable before page/trace
reads. This is current Python consumer compatibility on saved native facts,
not a new native execution or funded runtime witness.

The first source attempt retained 75 PASS / 1 FAIL: correct funding amounts
were exported as immutable tuple rows in new report provenance, breaking exact
JSON round-trip equality. Only the new report containers were converted to
detached JSON lists; immutable attribution, digests, accounting, estimators and
old report fields were unchanged. The producer change invalidated the attempted
bundle, which was requalified in full. Those 75 historical overlapping passes
are not added to 2,229. Both attempts, exact failed producer preimage, logs,
JUnit and failure-inclusive costs are retained.

The source lane contains zero native imports/builds, financial invocations,
account replays, optimizer proposals and JIT compilations. The index requires
separate publisher negative tests, two full inherited hash passes, two host
PID/FD/maps checks and exact ignored inactive scratch cleanup. Their final
counts, resource observations and outcome are in `publication/final-custody.json`
under the registered lane, not inferred from this report's source-test total.

## Remaining Scope

Current public/native funded controls require a new exact roster and admission
after source qualification, using the existing certified native wheel when its
dependencies still match. No optimizer/study is replayed to obtain receipts.
Final installed consumers remain Q121-16.8 work.

Payment revisions are authoritative **as of the observation horizon**. Native
facts do not expose every correction-event target, so no per-correction-event
membership or general fill-restatement lineage is claimed. Carry-in lifetime,
mixed products/currencies, debt, economic action completion, FX NAV, unrealized
PnL, risk/return denominators and holding bars are not invented. Missing facts
are unavailable; known contradictions invalid; unknown source errors propagate.

Remaining correction/action authority, R04/R05, wider Q121-16.7 and final16.8
remain OPEN. This report does not approve CI, publication or default promotion.
