# Native Financial Outcome Source: Source Admission

22 November 2026 UTC; baseline `4519ba0`, after the
[12 qualified public audit controls](FINANCIAL_AUDIT_PUBLIC_CONTROLS_REPORT.md).
This is a source increment within Q121-16.7 EXM-04/05, not a new phase or scope
reduction. Follow the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[Reporting V1](../../metrics/REPORTING_CONTRACT_V1.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md).

## Registered Work

1. Shared lossless immutable audit-page consumer: exact schema, account owner /
   generation, scope, section roster and continuous page coverage. Explicit
   bounded page/row/byte budgets, no dropped fields, fabricated empty sections
   or account replay. Can cold-read already retained evidence; capture COMPLETE
   still does not establish successful full request or action completion.
2. Exact native-count position-episode projection: gross PnL only from committed
   realized-before/after deltas; signed fees/rebates allocated once. Partial
   reductions remain open, reversals split the actual fee by closed/opened
   lots using rational counts, scale-in/out maintain native continuity. Convert
   to report floats only after exact count reconciliation. No PnL from bars,
   requested quantities, a shadow ledger or a new financial engine.
3. Bind financial outcome-source identity to actual request/result, native
   facts, currency/quantum, opening/closing horizon and profile before any
   automatic official report can use it. Reuse existing shared ledger reducers
   and distinguish closed position episode from fill and completed action.

First source-supported numeric profile is flat-opening, one account, linear
net-position episodes in one declared settlement/reporting currency. Carry-in,
correction-restated per-episode costs, delayed funding, other cost-bearing
carry/products, mixed-currency aggregation and asynchronous action closure need
separate authority; reject as unavailable rather than discard those rows or
report zero. This is not a disposition closing their mandatory wider work.
No automatic action roster from a correlation ID or from flat inventory.
External flows do not silently bypass Reporting V1's cashflow contract.

## Source Gates And Evidence

Literal native-count tests: positive/negative/breakeven, partial/scale-in/out,
reversal, signed rebate, no trade, open residual, exact fee conservation and
large counts/IDs. Adversarial page tests: missing/extra sections, wrong owner /
generation/horizon/version, gaps/duplicates/cursor, unknown row types, oversized
output, immutable ownership and copy/pickle. Unsupported evidence remains N/A;
contradictory posting continuity is invalid, never a successful empty ledger.

Use saved public packets for cold source/data proofs without rerunning any
original account or optimizer. Actual producer/report integration and new short
public/installed controls require their own admission after source qualification;
pure tests do not certify them. Default V1/score paths, native accounting, old
report keys, objectives, Ridge and samplers remain unchanged in this increment.

## Resources And Custody

Lane `.maturin/q121-16-7/attempt-001/financial-outcome-source-01`; parent the
public-control final protected delta/terminal. Close disjoint writers before
seal; source/pure/negative/format/architecture then independent cold review.
One test worker/thread, source RSS<=512MiB,600command seconds (<=180 per command),
hard stop22November11:00UTC. Scratch64MiB, retained96MiB plus16MiB publication;
RAM available>=512MiB, disk>=5GiB plus complete remaining forecast, inodes>=10000.
Zero native/account/session/JIT/build/optimizer/network/CI/release calls.

Genuine preimages before existing-file edits. Retain every failure and debit;
document diagnosed source successors before use, never replay finance for a
consumer error. Final host PID/FD/maps checks, two inherited hash passes and
exact ignored inactive scratch cleanup protect all source, evidence/artifacts,
private data/alphas, active environment and required offline dependencies.
Commit coherent verified source locally; whole16.7/16.8 and release stay OPEN.
