# Public P-CARRY Recipe Registration

Status: **COMMITTED_RISK_INTEGRATION_LOCAL_PASS / LONG_QUEUE_NOT_ADMITTED**.
The owner-approved [risk-observation contract](order_risk_observations_contract.md)
now uses committed source prices under the original 8-hour age budget. Its
[native/public proof](RISK_OBSERVATIONS_REPORT.md) has six real fixed controls,
including active full development and independent actual-fill accounting.
Current recipe/provider/strategy identity is `q121-public-carry-committed-risk-v3`;
old v1/v2 histories are not silently compatible. Output/time and full-study
support gates remain open. No venue-calibration or economic-superiority claim.

Historical admission context:
The queue admission round found and corrected the sample exit's actual-fill
handling, with owner approval. Later native exit tests also establish that the
configured order-risk snapshot becomes stale: NAV mark/FX streams do not replace
that separately declared initial frame. No real-data age limit is relaxed.
The required risk-observation integration is not qualified by the old pilot.
Earlier corrected sample identity: `q121-public-carry-actual-exit-v2`, also an explicit
strategy version. Do not import old `q121-public-carry-v1` history as compatible.
The [fixed-pilot result](SCHEDULER_TRANSACTION_REPORT.md) retains one valid and
two zero-variance controls; it does not certify adequate strategy activity,
alpha edge or a long WFO study. No native profile promotion is made here.
The study calendar/budget is separately [approved](public_study_protocol.md).

## Public Policy

- Cash-and-carry only: buy spot, hedge actual received base quantity by selling
  linear perpetual. No short-spot/reverse carry, pyramiding, free borrowing,
  loan erasure or implicit terminal flatten. Fixed entry budget2,000USD from
  declared20,000USD cash; no leverage enlargement. Native account remains owner.
- Predict funding using the arithmetic mean of the last `funding_lookback`
  settled rates strictly available before the daily decision cutoff.
  `funding_lookback`:3..60records, step3. Rates are decimal fractions/event.
- Enter when the forecast exceeds `entry_bps`; unwind the hedge and primary
  when the forecast is at/below half that threshold. `entry_bps`:0..2bps/event,
  step0.1. Hysteresis is fixed, not a third fitted parameter.420feasible parameter
  dictionaries;128attempts are not a promise of128unique candidates.
- A latched exit sells executable actual spot first, then reduces only the
  short lots exceeding actual remaining spot backing. Submitted/accepted sale
  is not a fill. Missing hedge quote preserves backing; missing spot quote does
  not close a matched hedge. Partial/rejected legs remain and retry at later
  daily action frontiers; IOC/zero-latency limits one attempt per leg/frontier.
  Residual short is repaired before any new entry. Lot dust remains owned.
- Decision cutoff daily00:00UTC, first order action01:00UTC after a sealed
  decision. Actual-fill feedback determines hedge/exit quantity. Missing spot
  source bars provide no new execution opportunity. No future high/low/volume
  or later funding outcome enters a signal.

## Declared Hybrid Economics

The account numeraire is the source quote USDT, not a claimed USDT/USD peg.
The20,000/2,000 monetary amounts above are quote units. One-way modeled
fee0.0004, slippage0bps, no invented maker rebate or tiered
exchange-margin/liquidation convention. Execution opportunities use only source
open prices at the declared action time, with exact tick/lot/money quantization
registered in code before finance. Funding settlement uses supplied rates and
actual canonical lots at its economic boundary, not a requested hedge amount.
Funding calculation-time publication/payment is modeled at the exact source
calc_time, including millisecond offsets; it is not rounded to a nominal
00/08/16timestamp or treated as observed receipt history. A record after a
window close is next-period economics; no closing payment is inferred as zero.
Signals exclude equal-time and later facts. Reference marks use only candles
already closed before the exact calculation instant. This clarification was
owner-approved before the carry pilot.
Valuation uses admitted source marks/FX at explicitly registered grids; a stale
or missing required valuation is invalid, never fabricated or forward-filled.
Code registers price tick0.01, base currency quantum1e-8 and contract/spot
lots0.001; actual received base counts must be divided by100,000 for hedge
lots. Fees are quote-denominated.
Execution uses IOC marketable limits at the source action-open, with an explicit
modeled admissible price band0.01..100,000quote units. The band is a conservative
reservation bound, not a future maximum learned from this pack or a claimed
venue rule. Missing action opens create no order/quote. Native acceptance and
actual-fill risk checks remain enabled; a violation is not clipped into range.

Spot FX refreshes only on available source hourly closes and action-time opens;
perpetual marks refresh at funding/daily checkpoints and action opens. Declared
maximum age is8hours; missing observations do not reset that clock. A required
daily close must have an actual source candle, even if an older native FX is
not yet stale. Cash numeraire identity1 is not a cross-currency FX assumption.
Gross risk uses100% initial/0.5% maintenance rates in the existing native
completion-envelope preflight, with explicit committed-price opt-in for this
sample. Risk rules/profile clocks and initial per-slot age budgets do not refresh.
This is not a continuous venue margin/liquidation
engine, a loan facility or a claim of observed funding mark prices.

The exact terminal May1boundary is outside the existing half-open funding pack.
A single bounded official May2024funding archive/checksum may supply that one
closing calculation fact after source registration; later rows cannot enter
signals, earlier identities or evaluations. If not admitted, block the terminal
claim rather than assume zero funding or silently shorten the study.

## Undefined Outcomes

Owner-approved opt-in optimization-only policy: explicitly retain and mark zero-variance or
insufficient-sample IS attempts PRUNED/undefined, not score0 or an eligible label.
It does not apply to forward outcomes. Bankruptcy/censoring, missing valuation,
invalid accounting or provenance remain distinct adverse/error dispositions,
never excused by this feasibility policy. Native/meta see the same attempted
pool and dispositions. Activation must be explicit in study metadata and be
qualified before optimizer execution; the legacy default remains raise.

## Admission Still Required

Freeze exact source/code/profile hashes, original native command/funding and
measurement oracles, literal fill-feedback cases, finite capacities, source-clock
mapping and missing-data tests. Then run fixed candidates, measure complete
runtime/RSS and retain all activity/invalidity. Admit the long queue only if its
forecast fits approved resources. None of this is substituted by a toy income
fixture or a favorable price-only result.
