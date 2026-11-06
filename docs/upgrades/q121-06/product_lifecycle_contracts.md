# Product Lifecycle Contracts

Q121-06 extends the existing native-currency financial replay and causal carry
session. It does not create a second account engine or a generic matching route.
The registration and ADR are authoritative for this local supplied-input slice:
[test plan](test_execution_plan.json),
[ADR](../../adr/ADR-Q121-006-product-lifecycle-and-risk.md),
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06).

## Ownership And Public Binding

`FinancialReplayRequest.product_bundle` is optional. Frozen Python events lower
once into Rust's existing causal session. Rust owns balances, quantities, claims,
settlement basis, product state and whole-value risk for the batch. No Python
ledger or financial replay is used to adapt results. The loaded extension must
advertise `FINANCIAL_PRODUCT_SCHEMA_VERSION == 1`; an old wheel fails before
dispatch. Existing endpoints/defaults and the no-product contract remain intact.

```python
from quantbt import QuantBTEndpoint
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile

# request is a fully bound FinancialReplayRequest with supplied exact facts.
result = QuantBTEndpoint.fill_replay(
    accounting_backend="native_currency_v1", report_level="audit"
).simulate(financial_request=request)
summary = result.summary()
```

This explicit financial replay is not order acceptance, an order book, venue
margin, strategy callbacks or whole-WFO product-route promotion. Those bindings
remain the work of phases07/08/11/12/15/16. Current candidate artifact filenames
retain0.4.3; only the later qualified release is intended to be0.4.4.

## Variation And Cash Availability

For a linear position, variation is `q * multiplier * (fixing - settlement_basis)`.
It transfers UPL to available cash or a signed unsettled claim and resets only
the settlement basis. Quantity and original trade-basis metadata are preserved.
The current market mark remains a separate observation: a fixing is not a mark
update. At the same mark, cash/claim plus residual UPL conserves whole NAV, apart
from the declared per-event native quantum residual. Pending receipts are not
spendable. Partial payments transfer the same claim exactly once without income.

Inverse fixed-face positions use `q * face * (1 / basis - 1 / fixing)` in base
settlement currency and harmonic entry basis for same-side adds. Positive prices
are mandatory. Wallet, debt and native UPL are converted together for reporting;
the derivative of base UPL alone is not account delta. Derived inverse funding
is not enabled by this settlement contract; supplied cashflow facts remain distinct.

Delayed variation publication is allowed only when its fixing vintage matches
the economic boundary and no intervening position/basis mutation has occurred.
Otherwise the request fails explicitly; this phase does not reconstruct an
unqualified historical holdings path from present inventory.

## Expiry And Product Conventions

Profiles bind stable instrument ID, native units, last-trade, fixing window,
expiry and earliest payment. Fixing observations have separate economic and
available times. Metadata/fixing/halt observations precede scheduled lifecycle
events at the same clock instant; explicit causes/microsteps still apply. A
managed fill requires a known, tradable, non-halted profile. Missing official
fixing never falls back to the last candle. After expiry an unsettled position
has unavailable valuation until its authorized fixing/expiry fact is processed.

European cash call/put payoff per underlying is `max(S-K,0)` / `max(K-S,0)`;
inverse/coin payoff is that amount divided by positive official `S`. Multiply
by actual signed quantity and contract multiplier. Premium-paid positions settle
gross payoff because premium was already booked by actual fills/opening state.
Futures-style options settle payoff less the last settlement basis in the same
native currency. Shorts create payables, zero payoffs close without fake fills.
Premium-paid premium and payoff currencies may differ with explicit FX; realized
counts in one currency never add amounts denominated in another currency.

Expiry closes only the named product/account inventory. A spot/perp hedge, debt,
cash claim or lock is not auto-flattened or rolled. Early cash termination is
opt-in for declared future profiles. American/quanto/physical delivery and
unqualified economic definition transformations fail closed; they are not
implemented merely because a metadata enum can name them.

## Corrections And Resume

Identical events are deduplicated; conflicting identities/revisions fail. A
fully paid settlement can receive an explicit, increasing-revision cash delta
under retain-observed policy. It does not retroactively change old decisions or
reset settled basis again. Pending-claim corrections, arbitrary historical
restatement, redenomination/dividend/coupon transforms require a separately
qualified contract. Joint native checkpoints include account, causal cursor,
product basis/fixings/claims, halted/closed state and risk snapshot. They are not
Python-strategy or exact full-WFO/process checkpoint recovery.

## Risk And Source Rights

`ProductRiskRequest` consumes supplied or fixed-state model marks/derivatives.
The existing Python Black76 model may provide these at the cold boundary; this
phase does not claim a new Rust option-pricing model or future-calibrated surface.
Rust assembles derivatives of the same full NAV that it values, including
wallet/debt/claims, native product value, FX and cross terms. Factors have stable
IDs and explicit price/absolute-vol/year/FX units; vega per vol point is the
absolute-vol derivative divided by100. Time shock changes model marks, not the
observed knowledge frontier or financial state. Greeks/theta never post cash.

All scenarios retain the risk event's knowledge frontier and actual quantities.
Unknown/stale/future source inputs and nonsmooth payoff points return unavailable
Greek status, not zero. A kink can be inspected with explicit one-sided scenarios;
a central number must not be represented as a unique analytic derivative.
Local zero delta can coexist with gamma/vega/FX/basis finite-shock PnL.

## Reporting And Chart Data

Read-only SoA fields expose product trace, native claims, trade/settlement basis,
factor ID/unit/status, local derivatives, full scenario NAV and risk-event
ID/as-of/base-NAV. Summary maps unavailable values to JSON null. It does not
fabricate CAGR/Sharpe or a bar equity curve from a terminal financial snapshot.
Chart consumers in15/16 must distinguish mark versus fixing, accrual versus
payment, actual residual hedge, local versus scenario risk and missing values.
No plot computes a new cashflow or silently interpolates an unavailable fixing.

Expected-data fixture files are not execution receipts. Final qualified scope,
counts, failures and artifact identities live in the phase report; observed venue,
remote and publication remain separate, unrun gates.
