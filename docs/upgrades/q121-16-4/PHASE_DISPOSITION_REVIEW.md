# Q121-16.4 Whole-Phase Disposition Review

Date: 10 November 2026 UTC. Status: **READY_FOR_OWNER_DISPOSITION_REVIEW**.
**Q121-16.4 remains OPEN; no Q121-16.5 execution or release is authorized.**
This completes the [approved synthesis](DISPOSITION_REVIEW_ADMISSION.md), not
the outstanding economic experiments or a waiver of the original exit gate.
Machine summary: [phase_disposition_review.json](phase_disposition_review.json).

## 1. Evidence Standard And Current Conclusion

The [plan](../../../upgrade/implement.md#q121-16-4), authoritative
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12)
and [data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md#4-dataset--capability-matrix)
require different evidence for different claims. Do not merge these axes:

| Axis | Current meaning |
|---|---|
| Contract/accounting conformance | Retained supplied-fill/currency/debt/FX oracles and bounded native lifecycle checks. |
| Real-input integration | Actual historical prices/rates/product definitions with explicitly modeled execution, fees, risk, credit and some availability clocks. |
| Observed execution/calibration | Not established by hourly candles, modeled opportunities or facade parity; further 16.5 scope remains separate. |
| Current artifact/platform qualification | Local native qualification exists; older financial campaigns retain their own exact source/wheel. Final installed pair/platform proofs remain 16.8. |

Nine named family targets have financial witnesses at differing support levels;
options/perp and receipt/debt/hedge remain owner-reviewed blocked targets. This
is **not a 9/11 percentage of guide completion**. Only the funding recipe meets
the registered whole-period activity minima on its two-year account. A software
conformance PASS is not evidence of strategy profitability, generalization or
venue fidelity. No positive-PnL requirement is introduced.

This review finds remaining **qualification work**, not a new demonstrated
accounting bug. It is not a fresh code audit proving the absence of all bugs.
The shared pending-dust defect and cold consumer defects are resolved within
their approved/source-bound scopes; remaining tests cannot be called PASS just
because those fixes and 819 current pure tests pass.

## 2. What Actually Ran

These are registered economic pilot/campaign intents, not every native unit-test
call and not independent market samples. Counts come from create-only ledgers.

| Lane | Intents | Correct interpretation |
|---|---:|---|
| Original finite funding/basis/carry |16|Raw children retain `FINANCIAL_COMPLETED_AUDIT_PENDING`; separate saved-packet readback certifies the bounded results, including inactive controls. |
| Traded financing controls |4|Forced full/adverse controls, not signal-bearing alpha evidence. |
| Two-year funding/basis/carry |9|Three family/generic pairs plus three fee controls, not nine independent histories. |
| Original Stage 1 |2|Inactive basket controls retained; do not replace prescribed traded branches. |
| Stage 1 prefix-band successor |8|Basket/triangle base/adverse x family/generic. |
| Stage 2 |8|Pair/cross-venue; first failed wrapper certified by cold successor, no rerun. |
| Original Stage 3 |5|Four calendar accounts, including cold recovery; obsolete shared/base behavior failure remains. |
| Shared successor |3|Two valid base accounts; adverse source-order failure before a completed account. |
| Shared clock successor |2|Saved adverse/family cold recovery plus one generic; no base/family rerun. |
| **Total** |**57**|Not 57 PASS; raw statuses are 36 PASS-prefixed, 16 financial-completed/audit-pending and 5 FAIL_RETAINED. |

Fifty-six intents have retained financial outputs: 20 legacy numeric packets and
36 sealed campaign packets. The source-order failure has no completed financial
packet. Three raw financial FAILs have separate passing cold successors
(Stage 2 pair, first calendar, clock-family); the obsolete shared behavior failure
and invalid-source failure remain negative evidence. Do not relabel any of the
five FAIL receipts. The two inactive Stage 1 accounts are not traded-branch PASS.

All grants keep their own attempted-call ledger and costs. Unused slots in an
old stopped grant are not authority for another campaign. The current shared
grant is exhausted at 10 cumulative Stage 3 intents. Data collection is exhausted at
224 requests / 4,939,770 body bytes; no new HTTP follows from this review.

## 3. Family Disposition

All fills below are **native simulated fills**, not historical exchange fills.
Base/adverse columns are per facade; duplicated family/generic/fee copies do
not increase independent market coverage. Closed campaigns stay undefined when
the saved short-pilot report did not measure that unit.

| Target | Evidence and support | Current disposition |
|---|---|---|
| Funding |2022-01-01..2024-01-01; 730 daily returns; 179 fills, 75 closed exposure episodes, 2,184 exposed funding boundaries. One terminal short remains. | Bounded accounting/parity and registered activity minima MET on this recipe; hybrid, not alpha-edge or venue-calibration proof. [Long report](LONG_CAMPAIGN_REPORT.md). |
| Basis |Same 730 days; 44 fills, 8/20 closed episodes, 315 exposed boundaries; 84 inactive weekly slots. | Accounting/parity PASS; activity INSUFFICIENT, already accepted by owner without retuning. Not an open requirement to force 20 episodes. [Disposition](LONG_CAMPAIGN_REPORT.md#calendar-and-activity-support). |
| Financed carry |Same 730 days and 44 fills / 8 episodes / 315 boundaries; actual spot-first hedge, fixed loan accrual and final repayment. | Accounting/parity PASS; same accepted activity shortfall. One-loan law is not recall/rate-tier/fee-on-loan qualification. [Loan limits](LONG_CAMPAIGN_REPORT.md#gates-and-accounting). |
| Stat pair |Jan 3..10, 2022; 4/3 base/adverse fills, 1,141/1,136 snapshots; adverse base-currency debt survives. | Short hybrid accounting and full facade parity PASS; no two-year/30-fill/20-campaign certificate. [Stage 2](STAGE2_NATIVE_REPORT.md#actual-pilot-results). |
| Index basket |Jan 3..10, 2022; ETH/BTC/SOL; 6/4 fills, 1,241/1,234 snapshots. Adverse retains ETH/BTC. | Short shared-wallet conformance PASS, not long activity or independent margin-sizing proof. [Stage 1](STAGE1_BAND_REPORT.md#actual-results). |
| Triangle |Same week; 21/14 fills, 926/898 snapshots; base has seven three-leg flows plus dust, adverse preserves missing final legs. | Net-output/resource/currency accounting and facade parity PASS. Seven completed package flows are not automatically seven fully cleared economic campaigns. [Stage 1](STAGE1_BAND_REPORT.md#actual-results). |
| Cross-venue |Jan 3..10, 2022; 4/2 fills, 392/383 snapshots; separate prefunded wallets and opening-inventory MTM attribution. | Short account-partition/common-FX accounting PASS, not transfer-availability, atomicity, long activity or observed spread proof. [Stage 2](STAGE2_NATIVE_REPORT.md#actual-pilot-results). |
| Calendar spread |Actual September/December 2026 ETH-USDC contracts; 66 eligible common source hours; pre-expiry pilots 4/3 fills, 58/55 observations. Each has one explicit invalid/stale-mark snapshot. | Pre-expiry accounting/parity PASS only. No through-expiry/fixing/payment/roll-chain or three-quarterly-cycle certificate. Invalid masks are retained, not discarded. [Calendar result](STAGE3_COLD_RECOVERY_REPORT.md#calendar-results-and-limits). |
| Shared portfolio |Jan 3..10, 2022; one 20,000 net account, original 0.5 ETH and 500 USDT debt; base/adverse 4/3 fills, 413/406 snapshots. | Current-wheel two-policy contention/cancel-race/accounting/full parity PASS. This is not the original broad carry-plus-pair/basket composition, arbitrary competing hedge mandates or long activity. [Current recovery](STAGE3_SHARED_CLOCK_RECOVERY_REPORT.md). |
| European options/perp |Two pre-change price-supported cycles; January fixed call returns `no_data`. Post-April convention and continuous hedge funding are not covered. | Existing OWNER_REVIEWED_BLOCKED: data plus unsupported lifecycle/profile, not an accounting failure to retune. [Source findings](COLLECTION_READBACK_REPORT.md#product-and-rate-findings-that-must-not-be-hidden). |
| Receipt/debt/hedge |No admitted receipt/issuer/reward/redemption/debt-history pack. Current protocol statistics do not supply history. | Existing OWNER_REVIEWED_BLOCKED. Never substitute underlying ETH prices or inferred market ratio for issuer economics. [Discovery](DISCOVERY_REPORT.md). |

### Lifecycle And Data Boundaries

Calendar source has September/December, October/December and November/December
overlaps, respectively 66/110/53 eligible common hours. October/November are not
extra quarterly expiries. Date-only official fixings do not prove historical
publication, client receipt or payment time. The actual calendar pilot contains
no fixing/expiry/payment event; synthetic lifecycle goldens do not fill this gap.

Post-early-April 2026 USDC ITM option delivery creates an expiry future before cash
settlement in the retained source profile. Direct-cash payoff cannot certify that
inventory/event-order/fee/netting sequence. Only February/March supply the fixed
pre-change option's price-supported cycles; January `no_data` is retained.
Hourly Deribit rates do not independently reconstruct continuous accrual and
cash entitlement for a changing hedge. No new lifecycle engine or profile is
authorized here. These are retained source findings, not a fresh online claim.

Receipt blockers include actual receipt prices and issuer ratios, reward
entitlement/payout vintages, redemption locks/claims and finite base-debt terms.
Local absence is not proof of global unavailability. Quote/risk/fee/borrow
assumptions must remain modeled, with actual mandatory product/clock gaps intact.

## 4. Work-Package And Clause Disposition

| Plan task | Achieved | Remaining obligation |
|---|---|---|
| A: data admission | Retained price/rate archives, stable units, explicit gaps and modeled columns. | Calendar/options/receipt dependency closure and historical profile/availability evidence remain partial/blocked. |
| B: funded accounts | Three long recipes; nonflat/debt and actual-fill partials; short pair/basket/shared controls. | Long support for the six short-pilot targets and the broader combined-policy composition is not established. No automatic new run. |
| C: dated lifecycle | Two real dated contracts and pre-expiry/far-survival controls. | Three genuine quarterly cycles, actual fixing/publication/payment, through-expiry and option convention remain unqualified. |
| D: resource/venue families | Triangle net output, partials/dust, prefunded wallets and base-debt pair. | Actual receipt family blocked; transfer/issuer/late-claim paths cannot be credited from prefunded/spot controls. |
| E: stress/independent challenge | Fee controls, finite liquidity/cash rejection, partial hedge/repay, stale masks and cancel race. | No general recall/rate-tier/hedge-close-risk/partial-liquidation certificate; no independent margin-admission or matcher calibration. Bind prior exact-contract witnesses or retain gaps. |
| F: public route/output | Actual family/generic full parity on bounded tuples; funding retention and suffix-price mutation; daily/annual long report and figure. | All-family rename/unit metamorphisms, financial future-fixing/ratio/reward isolation, broad retention/report views, external common-contract reference and final artifact bindings remain explicit. |

The [original intake](acceptance_intake.json) covers 74 cards exactly once:
identity/units 15; ledger/carry 27; product/risk 22; public routes 4; ownership 2; APF
producer/consumer 4. Their original expected clauses and 310-record projection
are unchanged. **No card is newly marked full PASS by this synthesis.** A known
test name or a passing suite count is not a clause-level current-artifact proof.

| Gap | Classification and exact impact | Next responsibility, not permission |
|---|---|---|
| D01 | Six short targets lack long-horizon/closed-campaign support; shared composition is narrower than the draft combined recipe. |16.4 owner must approve bounded scope or admit specific missing campaigns; no brute-force reruns of completed optimizers. |
| D02 | Calendar through-expiry/roll and three quarterly cycles need clocks/products/source. |16.4 retain block or separately approve data/profile work. Pre-expiry PASS stays usable within its stated scope. |
| D03 | Option price cycles, expiry-future lifecycle and continuous hedge-funding reconstruction. |Retain existing owner-reviewed block. New implementation is a separate scientific/domain decision. |
| D04 | Receipt source/profile dependency closure. |Retain existing owner-reviewed block; no invented issuer data or generic-underlying substitution. |
| D05 | Real financial suffix isolation is bounded to the funding exit-price mutation; future fixing/ratio/reward and sealed entitlement channels are not all certified. |16.4 exact-witness join first; only separately admitted missing financial controls later. APF learner/selection causality remains 16.6. |
| D06 | Current units and facade parity do not prove full renamed/rescaled public economic traces. |16.4 reuse explicit compatible metamorphic witnesses where valid; final installed binding 16.8. No automatic grant to execute more. |
| D07 | Recall/rate/profile/liquidation/risk combinations and independent margin sizing are not certified by partials alone. |16.4 bind earlier conformance or retain limitations; unsupported capability requires scope decision, not a fabricated planner. Observed matching is 16.5. |
| D08 | Per-family retention, canonical residual/risk output and APF producer/consumer/revision handoff are incomplete at full-chain level. |Producer/data rights remain 16.4; consumer/rendering/estimator proofs 16.6; installed outputs 16.8. Original cards are not reassigned. |
| D09 | Historical campaign wheel/source tuples differ from the current pending-dust artifact; ownership and external-reference joins are incomplete. |Explicit dependency/invalidation review; 16.8 final wheel/sdist/platform qualification. Reuse unaffected evidence only with proof, not terminal-NAV similarity. |

`CAU-12/15,ECO-09/10` have cross-phase 16.6 dependencies; ingestion of saved
packets alone does not certify APF normalization, as-of covariance/pool fitting,
counterfactual replay or rendered/exported parity. Likewise `ECO-11` is not
closed by two facades calling the same authority. `R121-04/06` need their exact
ownership/cancel/GIL witnesses and dependency bindings, not a suite-count proxy.

## 5. Source, Artifact And Defect History

| Native wheel SHA-256 | Retained economic evidence | What it does not certify |
|---|---|---|
| `762c4078471c8280981f5918d3706057199bb5710108b8e48b8576f2d2b4a8f1` |16finite pilot accounts. | Later observation-V2/pending-dust behavior or final source. |
| `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c` | Traded controls, long campaigns, Stage1/2 and original calendar/shared attempts. | Automatic requalification on a newer wheel or promotion of its failed shared behavior. |
| `7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c` | Local pending-dust source/native regression; two current shared base accounts plus two adverse accounts/cold recovery. | All previous long/other-family campaigns on this wheel; installed final core/native pair, manylinux/platform or PyPI proof. |

The pending-dust repair has 618 Rust and 2,586 native/public Python regression
witnesses; later 819 pure research tests and shared market pilots have different
roles. Counts are not added into one scientific confidence score. A later source
change does not erase historical truth, but current source/artifact equivalence
requires an explicit dependency join or targeted successor. No new build or
account replay was run to make that join during this review.

Closed narrow defects: pending-dust envelope on the qualified artifact; immutable
Mapping cold calendar decoding; exchange-available/client-received distinction;
carry-event/financial-operation lineage; adverse source-sequence admission;
pending-cancel provenance/response joins; cold owner wiring; spent-cleanup debit
custody before generic. Original failed traces/receipts and their separate passing
successors remain. Acknowledging remaining evidence gaps is not reopening those
fixed bugs or a claim that the whole engine is defect-free.

## 6. Existing Owner Decisions Versus New Decisions

Already decided, not requested again: retain basis/carry INSUFFICIENT without
retuning; retain option/receipt OWNER_REVIEWED_BLOCKED; accept the limited
pre-expiry and simple shared-policy pilots; keep negative/inactive outcomes and
exact funding/source clocks. None of those decisions waives another expected
clause or authorizes new collection, long campaigns or 16.5.

**Proposed next disposition, not applied by this report:**

1. Accept the completed bounded tranche results with their original source and
   fidelity limits; retain all shortfall/block statuses as written.
2. Keep D01-D09 explicit. Before any new expensive campaign, reconcile reusable
   named witnesses for D05-D09 and present only the genuinely missing tuples.
   This is a recommendation for a next approval, not an execution order now.
3. Decide D01/D02 scope separately: fulfill the remaining registered campaigns/
   lifecycle tests, or explicitly restrict the acceptance target and claims.
   A restricted target must still say **not full-guide PASS**; unsupported
   product/risk behavior cannot be hidden behind research-only labels.

Only after that owner decision can a bounded closeout proposal and the separate
16.5 protocol be considered. Do not promise that 16.5 or 16.6 automatically clears
the parent economics gaps. Final installed/public artifacts and CI/release remain
separate authorization and qualification gates.

## 7. This Review's Verification And Cleanup

Read-only JSON/hash/ledger/card/document checks use the existing interpreter,
standard library and static documentation tooling only. No financial account,
replay, model fit, optimizer, native/core import, test suite, restore/build,
environment change, HTTP, CI or publication runs. Existing 819 test results are
referenced, not newly executed or combined with older repetitions.

The generated receipt under
`.maturin/q121-16-4/attempt-001/disposition-review-01/` binds the original
projection/intake, selected cold/qualification/packet identities, all 57 intents
and current documentation. It checks the saved numbers without rebuilding
financial accounts. Source/evidence preservation and zero new scratch/deletions
are recorded in the [cleanup receipt](../../maintenance/Q121_16_4_DISPOSITION_REVIEW_CLEANUP.md).
This report's completion changes only the review-readiness status, not the
scientific or release verdicts of the outstanding rows.
