# Remaining Calendar Family: Source, Units And Lifecycle Review

Status: **PREPARATION_ONLY / NATIVE_PILOT_NOT_AUTHORIZED**.
This follows the owner's source/contract preparation approval, not the completed
[funding/basis/carry grant](long_campaign_admission.json). No new market request,
financial session, native build or historical receipt rewrite is performed.

## Exact Retained Witnesses

Source manifest:
`.maturin/q121-16-4/attempt-001/collection-readback-01/sources.json`, SHA256
`1b819fe6cc06a07de1edb092b7a0b5441a3b80b52b1199b3242f11bc9221a9d4`.
Its receipt is`PASS_SOURCE_SCOPE_ONLY`, not financial/lifecycle acceptance.
Original collection source/body/checksum custody is documented in the
[source report](COLLECTION_READBACK_REPORT.md); no new HTTP is permitted.

| Actual product | Listing timestamp, UTC ms | Expiry timestamp, UTC ms | Definition |
|---|---:|---:|---|
| ETH_USDC-25SEP26 |1778140813000 |1790323200000 |Linear future, ETH base, USDC quote/settlement |
| ETH_USDC-30OCT26 |1787817625000 |1793347200000 |Linear future, ETH base, USDC quote/settlement |
| ETH_USDC-8NOV26 |1793779210000 |1794124800000 |Linear future, ETH base, USDC quote/settlement |
| ETH_USDC-25DEC26 |1786003212000 |1798185600000 |Linear future, ETH base, USDC quote/settlement |

All four current definitions specify amount step/minimum0.001ETH and price
tick0.25USDC/ETH. The retained rules state order amount is underlying coin:
0.001ETH is **not** multiplied by0.001again. For a candidate modeled binding,
one native lot would represent0.001ETH and multiplier1; quantity and tick
admissibility still require exact raw-decimal validation, not nearest rounding.
These retrieved current definitions/rules are not historical rule vintages.

Eligible near/far common-hour observations before actual near expiry:
September/December66, October/December110, November/December53. Those numbers
are not fills or executable depth. October/November are not additional quarterly
expiries; do not certify three quarterly cycles from these three source windows.
March/June fails actual listing/overlap; keep that original failure.

The correct retained official`eth_usdc`fixings are2671.41for25September,
2235.49for30October and2235.74for8November2026. The earlier`eth`index is not a
substitute. Source fixing values are date-only; exact historical publication,
received and payment timestamps are **not** proved by that list.

## Current Native Building Blocks, Not A New Engine

- `src/quantbt/core/product_lifecycle.py`: supplied`ProductProfile`,
  `ProductEvent`and`ProductBundle`; last_trade/fixing_start/fixing_end/expires_at/
  earliest_payment are explicit. Quote and settlement currency are independent
  IDs, not inferred from symbol spelling.
- `tests/families_q12112/funding_calendar.py:calendar_expiry`is a small existing
  synthetic cash-claim/far-survival fixture. It is not an actual Deribit campaign.
- Product events must reference the actual fixing identity; before availability
  expiry can preserve pending state rather than borrow a later fixing. Payment
  consumes the linked claim once; near expiry never erases the far hedge.
- `family164_deribit.chart`excludes pre-listing, at/post-expiry, nonpositive and
  zero-volume source bars. Current positive volume does not prove a hypothetical
  order would fill. No after-expiry backfill or last-close settlement substitution.

## Pilot Proposal That Still Needs Approval

1. Start with September/December, the first chronologically supported actual
   quarterly pair, not whichever outcome looks profitable. If permitted, later
   monthly near/far windows are separate cadence coverage, not quarterly repeats.
2. Open with20,000**USDC**, not a converted20,000USDT balance. Use USDC reporting
   directly; no stablecoin peg or invented FX. Native lot0.001ETH, multiplier1,
   tick0.25 only after source representability admission.
3. Freeze a long-near/short-far policy, capped2,000USDC primary notional. Far hedge
   follows actual near fills, not requested size. All fees/risk/capacity and entry
   quote availability must be separately declared modeled. No perpetual leg is
   smuggled in with zero continuous funding.
4. Declare explicit opening/decision/action/source-age/last-trade clocks before
   constructing the request. An eligible closed source bar may become a modeled
   quote only with an approved delay/capacity contract. Do not use same-bar high,
   low or volume to infer an earlier execution opportunity.
5. A pre-expiry close pilot can test two actual contracts but **cannot** certify
   expiry settlement. For through-expiry acceptance, source publication/payment
   timestamps or an explicitly approved **modeled** delayed-fixing/payment profile
   are required. This preparation does not pick such timestamps silently.
6. Independently reconcile pre-expiry weighted basis, actual near/far quantities,
   realized/mark PnL, fees, pending claim, final settlement and surviving far leg.
   The ETH/USDT one-perp oracle must reject rather than certify this USDC/two-
   instrument/product path. Golden numbers precede family/generic pilots.

## Disposition

Data exists for a **conditional hybrid calendar pilot**, not an admitted run.
Actual publication/payment clocks remain a concrete through-expiry dependency;
three actual quarterly cycles are not present. The policy and any modeled clock
amendment require owner approval before execution. Current direct-cash option
versus physical-future lifecycle, missing third pre-change option cycle and real
receipt history retain their owner-reviewed BLOCKED states. No engine extension,
options substitution or whole16.4PASS follows from preparing this future pilot.
