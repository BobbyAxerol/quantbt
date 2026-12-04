# Package View Data Contract

This is canonical view-data qualification, not chart-render or venue certification.
The native `PackageExecutionCore` is available under the existing financial result's
`native.order_execution.packages`; `result.summary()["packages"]` is its cold JSON
adapter. It does not replay finance or synthesize an account equity curve.

## Identity And Clocks

- Package/profile/account and node/task/command/order IDs are unsigned typed
  buffers; do not convert IDs through floating point.
- Quote commits come from actual Filled report causes and committed atomic
  source events. `atomic_commits` contains actual source event ID, optional quote
  ID, matched units and economic/available times. An indicative/requested quote
  has no commit row.
- `actor_at` and `physical_observed_at` have independent validity flags. Native
  observations use availability; client feedback uses receipt. Future receipts
  are not physical clock advances.
- Trace IDs/counts/clocks and kind/reason dictionaries retain event order.
  Trace truncation is `PARTIAL_TRACE`, not a completed audit.

## Quantities, Funds And Completion

`leg_values` retains requested count, actual fill lots, actor-known filled and
working counts, terminal remainder, attempts and allocation. `demand_unit` makes
lot requests distinct from quote-notional requests. `actual_fill_lots` is always
lots even when the requested count was quote money.

Account/currency `balance_counts` retain available, reserved, locked, principal,
interest, receivable and payable native counts. Resolve currency/quantity quanta
from the bound immutable request. Repeated account snapshots across packages are
NOT independent wallets and must not be summed. A valued leftover is not cash in
the requested sweep currency.

Quantity, sweep and lifecycle completion remain separate flags. The primary
10/fill3 oracle stays30% even after all three actual units have been hedged.
Outstanding order/debt/claim/locked balances or unswept currencies cannot disappear
behind terminal child reports.

## Risk Panels

The declared hedge mandate supplies factor, unit, risk currency, target, tolerance,
lot exposure and factor vintage. No display currency or chart choice fits beta or
modifies that mandate. Render these distinct fields with their status masks:

| View | Meaning |
|---|---|
| actual residual | Physical canonical holdings, debt, claims and priced factor |
| known residual | Delivered account/market projection used by the actor |
| projected residual | Known exposure plus eligible working hedge commitments |
| adverse min/max | Audit-only full-fill subset envelope at frozen reserve prices |
| peak, integral, time above tolerance | Native physical residual accumulator |
| unknown duration | Missing/stale support; never a healthy zero-risk interval |

The adverse packet reuses canonical fill operations and Q121-07 risk assessment.
It is bounded to eight independent packets, with explicit unavailable status for
reduce-only/path-dependent packets, ambiguous maker/taker fees, dynamic volume
fees, missing risk/price inputs or unsupported combinations. It is not a queue
forecast or a universal intrabar partial-fill model. Score/compact omit this
optional audit expansion, while preserving the same actual finance.

## Rendering Handoff

Pair/hedge panels compare compatible per-leg quantities and actual/projected risk;
triangle panels show directed net currency flows and leftovers; RFQ panels show
signed quote/net limit, validity and matched/remaining units. Read fees, carry,
PnL and NAV from the canonical financial outputs, not sums of per-leg equity.
Do not smooth unknown periods or overlay unlike units. Image/layout/installed
consumer certification remains with Q121-15/16.
