# Options P0 Correctness Containment

QuantBT V1.1 keeps options Python-primary. The supported route is
`QuantBTEndpoint.options(...)`; Rust-primary promotion is not claimed for any
option lifecycle, margin, or settlement policy.

## Supported Contract

The backend supports European cash-settled options with either:

- `PremiumConvention.LINEAR_QUOTE`; or
- `PremiumConvention.INVERSE_BASE` with explicit conversion rates.

The capability result is evaluated before option-chain preparation. The
following requests fail with an actionable `OptionCapabilityError.code`:

| Request | Code |
|---|---|
| American exercise without an authoritative model | `OPTION_EXERCISE_MODEL_REQUIRED` |
| Quanto premium/payoff | `OPTION_QUANTO_UNSUPPORTED` |
| Physical settlement | `OPTION_PHYSICAL_SETTLEMENT_UNSUPPORTED` |
| Future-then-cash without explicit research opt-in | `OPTION_FUTURE_SETTLEMENT_MODEL_REQUIRED` |
| Venue-exact margin without an external validator | `OPTION_VENUE_EXACT_MARGIN_VALIDATOR_REQUIRED` |

`OptionLimitFidelity.MAKER_TOUCH` and the opt-in future-then-cash economic
bridge remain visibly labelled `research_approximation`. They do not model L2
queue priority or a delivered-future lifecycle.

Inspect the same public matrix used by the endpoint:

```python
from quantbt import option_capability_registry_v1

matrix = option_capability_registry_v1()
```

## Financial Authority

Every package follows one sequence:

```text
observable BBO quote
-> authoritative per-leg fee
-> cloned OptionLedger preview
-> premium and fee cashflows
-> post-fill positions
-> initial-margin calculation
-> reporting-currency max-debit/min-credit guard
-> atomic commit or immutable rejection
```

`execute_option_package(...)` remains a snapshot quote simulator. Inside the
backend its provisional cash guard is disabled, then reapplied from the exact
fills and fee schedule that the `OptionLedger` commits. Rejected admission
leaves cash, positions, fees, realized PnL, ledger events, and quote capacity
unchanged. Fills share the bid or ask size of the same snapshot across legs
and packages. A newer observed snapshot supplies its own capacity. For
multiple updates to one contract at the same snapshot timestamp, the highest
`sequence_id` supplies the complete quote, mark and Greeks. Incoming row
order has no effect. A zero or missing size supplies no executable depth,
and infinite sizes are rejected. Prepare existing tapes again to bind this
quote policy. Margin and liquidation fees use the held contract's quote
and units. A shared underlying alias is available when the observed
contracts agree on index identity and quote currency.

IOC, FOK and the compatibility GTC label are evaluated once at the package
snapshot. A GTC attempt cancels any unfilled balance at that snapshot.
GTD requests fail with `OPTION_TIF_UNSUPPORTED` because this route has no GTD
expiry clock. Prepared tapes bind the chain's quote, Greek and clock fields
and enforce the current spread and source-latency limits on reuse.

Package debit and credit guards are denominated in `reporting_currency`.
Passing another `package.metadata["guard_currency"]` fails closed in V1.1.

## Margin And Liquidation

`OptionMarginModel.STANDARD_VENUE_APPROX` and
`OptionMarginModel.SCENARIO_PM_APPROX` retain their approximation names.
`venue_exact_margin=True` is only valid when an
`OptionMarginModel.EXTERNAL_VALIDATOR` returns `venue_exact=True`.

Margin is evaluated after package admission, settlement, and every observable
market snapshot. The configured valuation mark determines the maintenance
breach. Liquidation buys at the ask and sells at the bid of the eligible
snapshot, subject to the configured quote age and the remaining side size.
Liquidation leaves the unmatched quantity on the ledger and reports why it
remains. The account blocks later packages once forced closeout starts.
Residual maintenance breaches can retry on later eligible snapshots.
`result.liquidated` comes from committed liquidation fills.
The standalone `liquidate_option_positions()` helper uses midpoint valuation
when `valuation_marks` is omitted. It rejects crossed quotes before posting
and releases the option margin locks when it closes all positions.

The approximate short margin floor uses underlying notional in quote
currency, converted once to reporting currency. Premium and scenario loss
use the instrument's premium currency. Long-side margin follows the
configured long premium rate. When supplied, a liquidation quote timestamp
must be at or before the decision timestamp.

Useful evidence:

```python
result.metadata["margin_timeline_report"]
result.metadata["liquidation_report"]
result.metadata["accounting_reconciliation"]
```

## Settlement Contract

The default policy is `OptionSettlementPolicy.EXPLICIT_EVENTS_ONLY`.
Certified settlement provenance requires an official source and all relevant
timestamps:

```python
from quantbt import OptionSettlementEvent

event = OptionSettlementEvent(
    symbol="BTC-27SEP26-100000-C.DERIBIT",
    timestamp_ns=settlement_ns,
    settlement_price=103_250.0,
    source="deribit_delivery_price",
    source_timestamp_ns=settlement_ns,
    last_trading_timestamp_ns=last_trade_ns,
    expiry_timestamp_ns=expiry_ns,
    source_is_official=True,
)

result = endpoint.backtest(
    chain=chain,
    instruments=registry,
    packages=packages,
    settlement_events=[event],
)
```

Settlement before expiry, a source timestamp after posting, duplicate events,
mismatched expiry provenance, and orders at or after expiry fail before
financial state changes. Settlements with the same posting timestamp are
applied together before the maintenance check and new packages at that
timestamp. An expired position awaiting settlement is ineligible for quote
execution.

For live positions a chain snapshot must include their marks. If a snapshot
omits a mark for an expired, unsettled position, the ledger retains its cash
and position until the settlement receipt. `valuation_status_report` records
`awaiting_expiry_settlement` and the unvalued symbols. NAV, returns spanning
the gap, and maintenance are unavailable at the affected clocks. New packages
are rejected while valuation is unavailable, and automatic delta hedging
requires a continuous valuation path. Settlement posts only at the explicit
receipt. A run ending with an expired position still requires an explicit
settlement under the default policy.

The legacy `settle_expired=True` alias maps to
`legacy_last_tape_mark_research`. It is retained for compatibility, but result
metadata and `settlements_report` record:

```text
settlement_certified = false
settlement_fallback_used = true
source = last_tape_mark_research_fallback
```

It must not be used as exchange settlement evidence.

The opt-in last-tape research settlement looks for a terminal quote with the
expired contract's underlying, index identity and quote currency. A run
without a compatible price requires an explicit settlement event.

## Endpoint Configuration

See the [ACC-01 configuration matrix and migration guide](portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md)
for the exact generic-field rejection/default table and source test references.
Only generic account capital and `margin_buffer` affect the option account;
use `reporting_currency`, `option_execution` and `option_margin` for domain
behavior. Unsupported non-default generic account/execution fields raise
`OPTION_GENERIC_ACCOUNT_CONFIG_UNSUPPORTED` or
`OPTION_GENERIC_EXECUTION_CONFIG_UNSUPPORTED`. Unsupported endpoint-only
multiplier/quantity/funding/clock controls raise
`OPTION_GENERIC_ENDPOINT_CONFIG_UNSUPPORTED`; conflicting financial overrides
alongside a complete `option_config` raise `OPTION_CONFIG_OVERRIDE_CONFLICT`.

Opening wallet value must match declared capital in reporting currency with
relative tolerance `1e-10` and absolute tolerance `1e-8`. Omitted/empty balances
use capital in reporting currency. Applied fees retain their original currency
and conversion witness; common fees use reporting currency at effective fill
time, not quote time. Expiry realized PnL retires remaining entry basis, while
payoff cashflow and fees stay separate. The delta-hedge price overlay uses
the option quote currency for the implicit chain index. An explicit
underlying series can declare its unit with
`OptionHedgeConfig(underlying_price_currency=...)`. All supplied underlying
row clocks must agree, including `timestamp_ns`, `time`, and timestamp
labels. The overlay uses the latest eligible price at each option snapshot.
Use integers or integer strings for epoch nanoseconds in chain and hedge data
to preserve the full clock. The combined NAV uses
hedge PnL converted once at the run's constant FX rate. The hedge report
retains native and reporting PnL with the rate and both currency codes. The
overlay models price PnL without hedge trading costs. Mixed currencies remain separate ledger
components. Fee equality in `accounting_reconciliation` is explicitly not full
account reconciliation. None of these repairs adds a new execution/risk model.

```python
endpoint = QuantBTEndpoint.options(
    initial_capital=100_000,
    reporting_currency="USD",
    initial_balances={"USD": 100_000},
    conversion_rates={"BTC": 100_000},
    option_execution=execution,
    option_margin=margin,
    fee_schedule=fee_schedule,
    settlement_policy="explicit_events_only",
    require_venue_exact_margin=False,
    liquidate_on_maintenance_breach=True,
)
```

The result exposes the usual metrics/report helpers plus:

- `fills_report` with quoted and applied fees;
- `packages_report` with preflight debit, credit, equity, margin, and rejection;
- `ledger_event_report` and `accounting_reconciliation`;
- `margin_timeline_report` and `liquidation_report`;
- `settlements_report` with source/timestamp provenance;
- per-instrument `capability_assessments` and effective settlement policy.

The independent Phase 70 corpus covers European linear/inverse accounting,
fee reconciliation, immutable margin rejection, timeline liquidation,
official and fallback settlement, and unsupported capability rejection.
