# Q121-16.4 Public Campaign Protocol Draft

Status: FUNDING_BASIS_FINANCED_LONG_TRANCHE_COMPLETE / OTHER_FAMILIES_ADMISSION_OPEN.
Current [nine-run report](LONG_CAMPAIGN_REPORT.md) preserves partial activity
support and remaining families;prospective wording below is historical,not a
claim that the remaining financial recipes were executed or admitted.
Current[finite pilot](PILOT_REPORT.md) completes16native sessions. All statements
below about unexecuted finance describe the original prospective entry, not the
current pilot status. The[next long tranche](LONG_CAMPAIGN_PROPOSAL.md) still
requires admission; no full-family certificate follows from the fixed week.
Current source findings:[readback](COLLECTION_READBACK_REPORT.md) supersedes
source-feasibility assumptions below,not approved recipe semantics. March/June
calendar overlap is unavailable; September/October/November alternatives need
explicit campaign admission. Post-Aprillinear-option lifecycle is not the
core direct-cash profile,and Januarycall2500has no prices. The
[initial three-recipe pilot](PILOT_ADMISSION.md) is submitted separately; no
financial execution is authorized by a successful source collection alone.
Read with[registration](registration.md),[collection proposal](COLLECTION_PROPOSAL.md)
and[authoritative plan](../../../upgrade/implement.md#q121-16-4).
At the original draft no new finance/optimizer had run in16.4. These recipes are
prospective test strategies, not investment recommendations or private alphas.

## Shared Measurement And Execution Rules

Use existing typed financial requests, native account/carry/product authority
and applicable family facade; generic comparison receives the exact same
request/economics/retention. No new simulator or cash-only proxy. Mode4/Mode5
optimizer results from16.3are retained, not rerun for these campaigns.

Net opening capital20,000in the account's declared quote currency; no USDT/USD
or USDC/USDpeg. Baseline leverage1, fixed maximum2,000quote entry budget,
one-way modeled fee0.0004, zero modeled slippage in the base control. Fixed
fee stress0.0008is separate; this does not claim calibrated venue execution.
Constraints/multipliers follow each admitted unit binding, not a universal
one-contract-equals-one-ETH shortcut. Orders observe only committed available
facts; close-based decisions act at the next permitted open. No high/low/volume
of an unfinished candle is visible. Gaps/stale marks never become fresh quotes.

Base period for two-year bar campaigns is2022-01-01through2023-12-31, with
preceding retained preload where available. Reuse actual ETHfunding timestamps
without rounding. Other fees/rules/finite credit and publication delays must be
explicitly declared modeled; genuine product/fixing prerequisites remain mandatory.
Public cutoff/entry rules below are frozen before opening new campaign outcomes.

Every account keeps native currency cash, actual positions, borrow/debt, pending
claims, reservations, fees/funding/interest and terminal obligations. Reconstruct
per-checkpoint NAV independently from those facts. Compare actual family versus
generic policy/execution/financial parity separately; no end-equity-only oracle.
At least one literal nonflat/preexisting-debt case accompanies the real-price
campaign; a new loan is not income. No automatic terminal flatten or debt erasure.

## Proposed Family Recipes

| Family | Fixed prospective rule | Source/dependency and interpretation |
|---|---|---|
|Funding|Weekly entry at first permittedMondayopen; shortETHperp for positive mean of the preceding3available funding records,longfornegative; fixed2,000notional; close after7days.|Actual rate/boundary, no forward funding predictor. Cash-only carry16.3is not rerun or renamed as this family witness. |
|Basis / cash carry|At the same weekly decision, lagged spot/perp basis>0opens spot and oppositeperp; hedge lots follow actual spot fills; close spot first,then reduce hedge by released exposure.|Retained ETHspot/perp pack; finite actual holdings/resources and missing-price residual behavior. No simultaneous independent target assumed filled. |
|Financed carry|Same policy, plus explicit1,000quote loan from finite5,000credit capacity; modeled simple5%annual interest on Actual/365clock; repay principal/accrual from received cash,retain residual debt.|Declared generic financing sensitivity, not historical borrow availability or observed lender-rate evidence. Debt-adjusted opening NAVmust remain20,000. |
|Stat pair|EachMondaycompare preceding24hour ETH/BTCspot simple returns; long the laggard and borrow/sell the leader,1,000quote perleg; fixed notional hedge ratio1; exit after7days and repay actual base debt.|Finite modeled base credit capped at2,000quote-equivalent using the opening price,5%Actual/365simpleinterest; no implicit free short,whole-history beta/cointegration fit or claimed proven edge. Exact borrow/repay units need pilot admission. |
|Shared basket|Three assetsETH/BTC/SOL, fixed40/30/30weights, maximum2,000totalquote budget perweeklycycle; explicitly close oldcyclebefore the next, unless a declared partial leaves obligations.|One shared native wallet, not summation of independently funded accounts. Missing symbol prevents that cycle; no renormalizing weights silently. |
|Triangle|Once perUTCday, followUSDT->BTC->ETH->USDTusing the three actual spot edges; initial maximum200quote; downstream requests spend actual net received resources.|Synthetic executable quote/latency/capacity profile must be admitted separately from observed OHLC. No profitability-based direction switching or implied atomicity. |
|Prefunded cross-venue|Eachvenueopens with1ETHandUSDTcash equal to10,000minus its own openingETHvalue; once daily compare priorclosed ETHprices,buy0.01ETHoncheaper venue and sell0.01on dearer,subject to actual local resources.|Binance/OKXactual prices,dailycadence,total openingNAV20,000USDT; no borrow/free transfer/globalwallet. Inventory depletion/rejectedlegs remain visible,not refilled silently. |
|Dated calendar|RegisteredMarch/June/September2026near expiry and actual next-quarter far product; equal economicETHexposure,enter at the first permitted hour of the registeredweek; settle near from official fixing,then explicitly close farwhen priced.|Actual overlap/listing/last-trade/fixing/payment clocks mandatory. Threecycles,not three filename labels. Far residual remains if close unavailable. |
|European option / perp|Registered2500call at threeactual expiries; fixed0.1ETH-equivalent call with a declared fixed-ratio0.5perphedge percall; premium paid once,official payoff,hedge survives expiryuntil explicit exit.|Not a new delta/IV estimator or claim of venue Greeks. Optionprice/volume support,productconventions,fixingandhedgefunding must be admitted; no OHLCzero-volume fill truth. |
|Receipt / debt / hedge|No admissible real recipe yet.|Issuer ratio/reward/claim clocks,actual receipt price and debt terms missing. Do not replace receipt with ETHor infer issuer ratio from secondary-market price. |
|Shared portfolio composition|Combine admitted carry and pair/basket packets under one20,000wallet, finite joint budgets and supplied risk frames.|Actual rejected/partial/working legs and obligations survive; not a weighted sum of standalone NAVcurves. |

The stat-pair base borrowing, exact quantity/risk bindings,
triangle executable observations and dated/option publication/payment clocks
are deliberate admission items, not silently resolved implementation choices.
This draft cannot authorize financial execution until those fields are frozen.

## Pilot And Long-Campaign Admission

Propose one fixed control plus literal adverse/independent-oracle cases per
admitted family before long campaigns. Do not run an optimizer. The command
list, per-command duration, aggregate output forecast and native artifact hash
must be sealed after actual pack admission. Restore the exact qualified native
wheel rather than rebuild unchanged Rust. Source fixes, if discovered, get a
separate red/green boundary and requalification; no fixture or tolerance edit
to hide accounting divergence.

Long-run support retains two calendar years where admitted,30actual fills and
20closed campaigns where applicable,20genuine carry boundaries and3datedcycles.
Report actual support/shortfalls; never multiply copied scenarios or count
requested/rejected orders or settlement facts as actual fills. A short three-cycle
product panel is not two-year strategy robustness or venue-calibrated evidence.
No positive-PnL gate or new confidence interval/estimator is introduced here.

## Required Proof And Output

- Literal wallet/debt/fee/funding/claim/settlement arithmetic, plus complete
  checkpoint recomputation and terminal nonzero obligations.
- Missing/stale/future-mark, finite credit/recall, partial hedge, rounding and
  cancellation/recovery cases; precommit rollback versus committed-leg retention.
- Score/compact/audit financial parity, stable identity rename and declared
  unit-scale metamorphisms. Actual fees and conversion currencies stay attached.
- Future price/fixing/ratio/reward mutation cannot change earlier authorized
  decisions or sealed entitlements. Positive controls must show the suffix
  mutation was real; do not reuse a full-history fit under a causal label.
- Native NAV/spendable cash, per-currency attribution, activity/exposure,
  completion/remaining distributions, obligations and regime support. Financial
  correctness does not establish alpha edge or superiority.

One financial worker/one numeric thread,RSS<=2GiB,scratch<=4GiB,retained<=64MiB,
RAMavailable>=512MiBand diskreserve>=5GiBbeyond admitted peak. Exact inactive
scratch cleanup after every tranche, protected source/data/artifact/evidence
hash readback and host-owner checks. No CI/push/release/default promotion.
