# Partitioned Risk Snapshot Contract

Q121-07 adds an optional `RiskRequest` to the existing `FinancialReplayRequest`.
It does not change the default account model or add a second ledger. The single
native call executes financial facts, then assesses that exact account. A risk
error exposes `quantbt_financial_partial`; committed facts are not erased.
The candidate extension must expose `FINANCIAL_RISK_SCHEMA_VERSION == 1`.
An older wheel fails explicitly instead of silently dropping risk.

## Public Route

```python
from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters,
    RiskFrame, RiskProfile, RiskRequest,
)

usd = FinancialPrice(1.0, 10, 10, maximum_age_ns=100)
profile = RiskProfile(
    account=0, profile_id=7001, revision=1,
    effective_at=10, available_at=10, maximum_age_ns=100,
    method="gross",
    collateral=(CollateralSchedule(0, (CollateralTier(None, 1.0),)),),
    margin=MarginParameters(initial_rate=0.2, maintenance_rate=0.1),
)
request = FinancialReplayRequest(
    accounts=(0,), currencies=(FinancialCurrency("0.01"),),
    operations=(), as_of=10, reporting_currency=0, fx=(usd,),
    opening_balances=((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),),
    risk_request=RiskRequest(RiskFrame(10, 0, (usd,)), (profile,)),
    retention="audit",
)
endpoint = QuantBTEndpoint.fill_replay(
    accounting_backend="native_currency_v1", report_level="audit",
)
result = endpoint.simulate(financial_request=request)
report = result.summary()["risk"]
```

These are supplied synthetic model parameters, not exchange margin rates.
The example requires the qualified local candidate; publication is not implied.

## Units And Interpretation

Each physical account owns one risk unit. A portfolio/sleeve label does not
permit netting across accounts. Asset tier thresholds use native currency units,
not converted NAV. Native financial postings remain integer counts; the risk
output uses explicitly labelled risk-currency analytics. Display conversion
cannot change admission or actions. A real FX shock can change both.

`gross` uses the declared gross exposure proxy; `scenario` jointly revalues
supplied price/volatility/basis/FX marks and collateral factors. Scenario inputs
are a model, not an inferred historical path. `venue_exact` remains unavailable
without independently qualified versioned reference evidence. Unsupported
isolated or hedge-inventory configurations must not masquerade as these models.

Marginal schedules weight each band; whole-balance schedules choose the factor
for the entire positive balance. Native debt, accrued interest, payables and
negative assets have weight one. Receivables are economic value, not spendable
cash or eligible collateral. Reservations appear once in owned assets and are
already excluded from available balances. Margin is not a cash expense.
The top-level financial `collateral_adjusted_value` belongs to the separate
financial valuation-frame haircut convention. Margin panels use each risk
unit's `eligible_collateral`, not that top-level display. A zero gross proxy at
a zero option/spread mark is not a claim of zero economic or finite-shock risk;
profiles requiring that risk need qualified joint scenarios/floors.

## Snapshot And Action Views

- `actual` uses only committed holdings, liabilities and claims.
- `projected` means all supplied live commitment packets completed, with an
  explicit rejected path when the financial model cannot fund that combination.
- `completion_paths` enumerates every subset, at most256 for eight packets.
- `adverse` is a componentwise envelope, not a single realizable portfolio or
  historical equity curve. A good all-completed hedge does not erase legging risk.
- `planner` exposes restriction/cancellation intentions, supplied action
  feasibility, rejection reason, fee cost, full preview and deterministic ranking.
  It never reports an intention as executed liquidation or available cash.

Each unit includes positions, native net currency exposures, NAV, eligible
collateral, gross exposure, IM/MM and both shortfalls. Initial-only shortfall is
distinct from maintenance shortfall. At exact equality (`eligible == MM`),
maintenance policies differ intentionally by profile: native `gross` and
`cross_gross` hold at equality (breach requires `shortfall > tolerance(eligible, MM)`),
OKX breaches on `maintenance > 0 and eligible <= MM` (even when `flags.margin_breach`
is false), and Binance breaches on `maintenance > 0 and eligible <= 1.05 * MM`. Currency ladders retain horizon, available,
reserved, locked, due, liquidity and shortfall counts. Outstanding debt, claims
and repayment obligations are retained at dataset end. Missing/stale/future
valuation/profile input is unavailable, never zero risk.

The planner uses exact financial operation packets and actual fee currencies.
Reduce-only is not proof of lower portfolio risk: closing an offset can increase
scenario loss. Borrow candidates require bounded authorized terms and positive
collateral-sensitive assessment; no automatic conversion, credit or future
receipt funds a missing currency. Carry terms, when present, are authoritative.
Retry/capacity limits and stalled/unresolved deficit remain explicit.

## Buffers And Reporting

`native.risk_unit_keys`, `risk_unit_values` and `risk_unit_valid` are read-only
SoA buffers for actual units. Values have eight columns: NAV, collateral, gross,
IM, MM, IM shortfall, MM shortfall, currency shortfall. The validity mask, not a
zero placeholder, determines whether each value exists. `risk_summary()` builds
the nested strict-JSON explanation only on demand at the cold reporting path.
Score/compact/audit cannot change risk or financial outcomes. A terminal risk
snapshot does not create a valid account return panel, Sharpe or performance curve.
`risk_configuration` captures native currency quanta, exact profile versions and
margin/tier definitions, action kinds/priorities/capacities and the ranking law.
It is detached from mutable caller containers; rendering cannot alter decisions.

Optional `RiskFactorBand` rows reuse the Q121-06 factor derivatives at fixed
inventory, scoped to their physical account. Each actual/projected factor has
delta/gamma, target, tolerance, band membership and its own availability status.
Collateral/liquidity status is not a claim that every factor is priceable or
hedged. These bands are diagnostics, not an autonomous hedge optimizer; the
margin/currency action planner does not fit factor weights or invent a hedge
mandate. Native residual-duration reduction retains unknown intervals and uses
economic time; full order/fill time-series collection remains08/11/12.

## Boundaries

This certifies only the supplied fixed-snapshot financial/risk slice when its
actual receipts pass. Matching, order acceptance, effective cancellation, depth
consumption and liquidation execution close in08/11/12. Native options Greeks
remain the Q121-06 fixed-state derivative contract; arbitrary factor units are
never summed into a scalar "neutral" exposure. Observed historical venue PM,
insurance/ADL, market impact and a full WFO promotion are not claimed.
