# Literal Carry/Product Compositions And Selected Witness Reuse

24 November2026UTC, opening09:35, hard stop11:35. Finite completion work under
the [continuing contract](COMPLETION_EXECUTION_CONTRACT.md) and
[16.8plan](../../../upgrade/implement.md#q121-16-8), following the
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
Predecessor c7e2a17 qualifies126selected literal profiles,3accepted limits and
leaves181records open.16.6stays scoped complete; R05INCONCLUSIVE is unchanged.

## Exact New Request Roster And Expected Money

Five unique public `fill_replay/accounting_backend=native_currency_v1` calls
use recorded facts and supplied marks, not a matching/venue-calibration claim.
Native is the sole ledger; no Python equity surrogate. Before execution, seal
all typed requests and expected amounts and pass independent pure checks.

| Case | Fixed input | Expected actual native result |
|---|---|---|
|Dated funding|Cash1000USD, long1linear dated future basis/mark100. Funding at day1, rate1% of reference100; official fixing110, expiry day2, payment day2+1ns.|Funding-1, payoff+10; cash/NAV1009, position flat. Both funding and maturity operate on the same dated contract.|
|No-bar stale valuation|Same dated tape with opening principal100USD, per-day borrowing1%, explicit accrual at day2, FX maximum age1day; no market bars.|Funding-1, interest liability2, maturity/payment+10; cash1009, principal100/interest2remain. Closing FX is stale: NAV unavailable with reason, not zero or erased obligations. Valid-FX arithmetic would be907, but that is only an independent oracle, not a substituted NAV.|
|Premium long|Cash1000, buy1premium call at6, mark6, fee1USD; expiry beyond horizon.|Cash993, option asset6, NAV999; fee1alone reduces equity.|
|Premium short|Same mark/fee, sell1premium call at6.|Cash1005, option liability6, NAV999; premium proceeds are not profit.|
|Partial-fill funding boundary|Recorded linear fills+1at100ns and+2at200ns, both price100. Funding entitlement/payment at150/200/300ns, requested3, reference100, rate1%.|FundingBoundary precedes Execution at equal timestamp: eligible1/1/3, payments-1/-1/-3USD; final lots3, cash/NAV995. No requested-size funding or retrospective entitlement change.|

USD quantum0.01, multiplier/quantity quantum1; no leverage/risk/matching
assurance is inferred from recorded-fact admission. The dated product uses an
explicit European/direct-cash profile and official synthetic fixing; no last-
close settlement. Missing/stale valuation is a valid declared status only when
independent evidence confirms the actual missing/stale FX reason. All financial
fields and native buffers must still be captured and reconciled. A financial
exception or unknown incomplete capture is FAIL and stops the queue.

The new cases target T07/T18/E121-11/E121-31only to the extent their original
fields are actually covered. Do not promote broader risk/margin/market/observed
requirements or combine independent accounts into a fictitious same-account
witness. Any newly found source defect requires a documented narrow successor
and affected-source/artifact qualification; no blind account retry.

## Disjoint Reuse Readers

Economic reader audits existing exact E121-12/19,HDA-10/12/13,LEG-02/10/12
packets and changed selected Python/FFI/native dependencies. Guard reader audits
existing exact T06/T08/T11/T62/T75/ECO-05witnesses and public fail-closed/returned
status branches. Reuse the new T20default-path proof where its absent-feature
preconditions truly apply, never for active product/order/risk branches by
analogy. Each keeps all original fields/hashes, named actual execution and
selected current scope, or a concrete OPEN next action. Neither executes tests,
SDK/native/account, build, network, optimizer or fits. Main verifies proposals
independently; source/suite similarity alone is not adoption.

## Resource, Output, Failure And Cleanup Contract

Lane `.maturin/q121-16-8/attempt-002/literal-carry-products-01`;
fresh disposable target `/tmp/quantbt-q121-literal-carry-products-01`.
Two readers each<=90seconds commands, source RSS512MiB, disjoint `economic_`
and `guard_` outputs only. Main source allowance600seconds combined, reserving
420for exploration/readers/orchestration and180for guarded gates. One runtime
worker/thread, RSS<=2GiB, <=300seconds combined staging/identity/finance;
each command/account<=120seconds and exactly five unique financial invocations.
No build/download/optimizer/fit/analysis/bootstrap or successful-account rerun.

Retained<=64MiB including public successors; scratch64MiB, staged target96MiB,
combined160MiB; disk>=5GiB+256MiB forecast, RAM available>=512MiB. Reuse exact
core9a8fb8af/native d8 artifacts and validate full RECORD/source/origin/handshake
before debit. Native output<=256arrays/256KiBheader/4MiB; complete financial
JSON<=256KiB, other public JSON<=2MiB. Save complete output before assertions;
overflow retains the failure, not truncation or an implicit cap raise.

On new failure retain output/log/debit, stop, then document the smallest in-
scope source/cold successor under owner's auto-approval. All workers finish
before final sealing. Capture genuine inherited four-file status/plan preimages,
preserve owner edits/all earlier FAILs/negative economics/accepted limits, then
host-owner checks and two complete inherited protected-image reads; custody
<=360seconds/RSS512MiB, same11:35hard stop. Delete only exact inactive scratch/
target inventory, no-follow internal links; never evidence or global caches.
No CI/push/release, phase reopening, default promotion or new alpha research.
