# Stage 3 Calendar And Shared-Account Pure Admission

Status: **OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY**, 9 November 2026 UTC.
The owner approved pre-expiry plus separate synthetic lifecycle witnesses and
shared-account contracts/budget before qualification. This is not a native pilot
grant. [Unified plan](../../../upgrade/implement.md#q121-16-4) remains open.

## Authority And Scope

Read the linked guide clauses for [ledger](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[carry](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[products](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06),
[risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07),
[families](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12)
and [data requirements](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
Reuse typed requests, CarrySession/FinancialAccount, products, package risk updates
and ordinary order callbacks; no new account, matcher, endpoint or estimator.
Core/Rust and the previously qualified native wheel remain unchanged.

## Calendar Contract

- Use the first chronologically supported quarterly pair, actual
  `ETH_USDC-25SEP26` / `ETH_USDC-25DEC26`, from retained original source bodies.
  Lot is 0.001 ETH, multiplier **1**, tick 0.25 USDC; no double multiplication.
  Opening/reporting currency is USDC itself, not an assumed USDT/USD peg.
- Net capital 20,000 USDC; long-near primary notional at most 2,000 at the
  eligible prefix price. Freeze upper bands at 125% of prefix close, ceil to
  exact tick. Out-of-band source blocks; no later widening or price clipping.
- Source start is the earliest common eligible positive-volume bar. Its close
  becomes available at next UTC hour +1 ms, entry at +2 ms. Completed volume
  only admits a modeled quote; it does not prove observed executable depth.
- A meaningful existing native package enters primary once. The callback
  hedges only received actual near lots, not requested lots. Exit near at
  September expiry minus one hour +2 ms; far reduction is bounded by received
  near exposure actually released. No retries, forced flatten or residual wipe.
- Base has finite modeled depth on both entry/exit legs. Adverse has quarter
  hedge capacity, quarter near exit and missing far exit. Unmatched positions
  remain. Fees 0.0004 quote-notional each actual fill; gross IM100%/MM5%, not
  venue-calibrated margin. No new credit or implicit liquidation planner.
- Declare actual distinct expiry identities through product definition events.
  The required future profile fields `last_trade=expiry-1ns`, fixing start/end,
  earliest payment at expiry are **unexercised model metadata only**. There are
  no fixing, expiry, variation or payment events in this pre-expiry request.
  These fields are not claimed historical publication/payment facts.
- Ordinary committed-price risk V1 rejects product-managed marks. Use the
  existing package risk-update path with eligible fresh final marks instead;
  never remove that guard or silently extend a price timestamp. Initial and
  terminal marks preserve source economic/available clocks and two-hour age.
- Sparse event NAV deliberately leaves intermediate stale-mark masks visible.
  No continuous mark/maintenance or hold-through-expiry acceptance follows.

The retained calendar manifest has only 66 common eligible hours for this pair.
Actual fixing values exist, but historical publication/received/payment clocks
and three quarterly lifecycle cycles remain missing. Separate synthetic literal
claim/payment/far-survival arithmetic cannot close those observed-data gaps.
See the immutable [source review](REMAINING_CALENDAR_SOURCE_REVIEW.md).

## Shared-Account Contract

- Two newly instantiated exogenous spot policies, ETH then BTC fixed priority,
  share one physical account, available cash, reservations, finite opportunity
  depth and net inventory. No addition of standalone equity curves or free
  sleeve-level risk inventory. The native engine alone owns admission/fills.
- Retained ETH/BTC/USDT source week: opening 3 January 2022 00:00 +1 ms;
  actions use completed hourly closes available +1 ms. Entry 01:00 +1 ms,
  cancel 10 January 01:00 +1 ms; exit only after received reservations clear
  and the registered exit frontier. No future candle open/high/low/volume.
- Net opening NAV is 20,000 USDT, including 0.5 ETH and 500 USDT existing
  principal debt. Gross quote cash is `20000 + 500 - 0.5 * prefix_ETH_close`.
  Adverse locks 15,000 from this same cash, leaving enough for first but not
  both 2,000 fee-inclusive order budgets. Lock/reserve moves are not losses,
  deposits, income or new borrowing. No additional draw or principal repayment.
- Existing 500 principal accrues modeled simple 5% Actual/365 from opening,
  with terminal partial-period accrual. Interest/principal remain liabilities.
  Credit cap is finite 500, not extra unused buying power silently borrowed.
- GTC buy demands have at most 2,000 quote including fee per policy, bounded
  prefix limit prices. Cancel latency and feedback latency are each 1 ms.
  Adverse includes quarter depth, an eligible late buy before cancel takes
  effect and missing BTC exit. Sell only received available acquired inventory,
  floored to lot after preserving opening 0.5 ETH; dust/debt/residuals survive.
- Fees 0.0004 quote-notional; no slippage outside modeled supplied prices;
  gross risk profile as above. No independent sleeve equity or hedging claim.

## Tests And Output

Freeze complete request/spec/policy bytes for base/adverse of both families.
Pure validation checks typed transport/capability requirements, actual product
identities, units, fees, clock/price age, band affordability, finite source/debt,
prefix mutations, fresh mutable policy state and conditional capture bounds.
Literal independent exact-rational arithmetic covers weighted derivative basis,
long/short/reversal PnL, fees, partial claims/payments and surviving far leg;
shared goldens distinguish net capital, reservations, actual fill costs and debt.
Hand transport sentinels cover signed derivative lots/basis, counts above 2^53,
all seven wallet columns, invalid masks, immutable history and lexical request.
These are not actual native output/accounting or observed liquidity proofs.

Affected reusable guard regression is included. Fresh fail-sticky child blocks
native/runtime imports, dynamic library execution, networking and child processes.
Any failure retains its original receipt; no automatic financial retry exists.
Preflight must use latest passing same-source tests, not an older green receipt.

## Budget, Cleanup And Exit

[Machine grant](stage3_pure_admission.json), [inventory](STAGE3_PURE_INVENTORY.md).
One worker/numeric thread; 600 seconds aggregate tests, preflight, cleanup and
readback including failures; RSS 2 GiB, scratch 64 MiB, entire-phase retained
128 MiB, incremental retained forecast 16 MiB. Disk reserve 5 GiB plus 512 MiB
forecast, at least 512 MiB available RAM and 10,000 free inodes.
Stage2 baseline retained 87,228,416 bytes; before launch measure current resources.
No package environment, rebuild, native restoration or source data download.

Exit is same-source tests + four full intent seals + hand oracle/packet gates,
old custody/hash preservation and host-verified exact scratch cleanup/readback.
This closes only Stage3 code/pure readiness. Financial pilot (including actual
family/generic accounting and output completeness) requires separate approval;
Q121-16.4, 16.5/16.6, CI/publication are not activated by this receipt.
