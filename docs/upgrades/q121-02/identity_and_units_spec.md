# Q121-02 Identity And Units

This is the preparation contract for [guide Q121-02](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-02),
not certification of the later ledger, matcher, product scheduler or APF.

## Identity

- `AssetIdentityV1`: issuer, network and native asset ID. A receipt, wrapped
  token or another issuer's liability is not its underlying by string suffix.
- `InstrumentIdentityV1`: venue, legal entity and permanent product ID.
  The external key hashes this canonical content, not alias, tick, lot or revision.
- `AccountIdentityV1`: venue/entity/account/subaccount. Attribution books point
  to `PhysicalPositionKeyV1`; they do not duplicate inventory or collateral.
- Physical position side is explicitly net/long/short. Representing those keys
  does **not** implement hedging inventory or isolated margin.
- `IdentityRegistryV1` maps aliases once to dense market-column bindings. Duplicate
  aliases, aliasing the same inventory into two columns and missing bindings fail.
  Declared canonical instrument keys resolve directly; no ticker inference occurs.

`InstrumentDefinitionV1` contains a stable key plus immutable revision, effective
`[from,to)` window, knowledge timestamp, product units, exact grids and five
explicit product/fee/carry/risk/settlement references. The catalog fingerprint
includes complete custody history; a future-history mutation can change that
digest while leaving the selected causal definitions and profiles identical.
Do not use the complete custody digest as proof of a changed economic decision.

## Time And Vintage

Effective and known times are separate UTC-ns int64 values. Naive timestamps
require an explicit source timezone; floats, booleans, NaT and overflow reject.
A revision cannot be rewritten under the same key. Lookup requires both its
effective interval and knowledge cutoff. Ambiguous applicable revisions fail.
Current-only rules require explicit `allow_counterfactual=True` and retain the
`current_rules_counterfactual` label, never a historical-vintage certificate.

Static historical execution cannot import a profile vintage learned after run
start. Definition/profile changes inside a prepared run require the later
scheduler capability; this phase rejects them instead of freezing latest rules.
Old fills are not rewritten and a tick revision does not create another holding.

## Units And Numeric Authority

Quantity units are base, quote, contracts, shares and debt. Typed quantities use
an exact positive decimal quantum and checked int64 counts; additions/subtractions
require matching unit and quantum. Asset identity remains a separate explicit
binding, not something inferred from the word `base`.

Product definitions bind base/quote/settlement assets and multiplier. Inverse
contracts require positive underlying price, contract counts, fixed quote face
and base settlement. Quanto additionally requires explicit FX and payoff refs.
Those definitions do not authorize inverse/quanto execution through a linear kernel.
Signed spreads and zero option marks are permitted by their declared domains;
bounded products require finite ordered bounds. Rates are not prices: negative
funding/rebates can be represented, while negative borrow requires explicit policy.
The Python enum wire value is `"bounded"`; `bounded_inclusive` in the descriptive
numeric-policy catalog names its inclusive-bound convention, not another API enum.

For legacy linear quote-settled units, `notional=abs(q*price*multiplier)` and
`PnL=q*multiplier*(exit-entry)` for signed quantity. Thus allocation100 at price100
with multiplier10 is0.1contracts, not1contract. The public single-instrument witness
executes0.1contracts with multiplier10 at110 and marks105: PnL -5 in settlement units.

The rational common-lot solver works in native quantities per package unit.
Steps0.06/0.10 and equal ratios have common step0.30; capacity0.50 admits0.30,
not sequentially rounded0.40. Unequal ratios are explicit; infeasible precision
or overflow rejects. This is lattice planning, not residual execution optimization.

## Budgets, Fees And Rounding

`quote_budget_to_base` is a one-price planning calculation. Notional budgetB gives
gross base atB/P; quote-fee-inclusive budget usesB/[P*(1+fee)]. Actual posting
rounding, fee minimums, reservations, fills and acquired net base are **not**
simulated by that helper. Fee-inclusive base/third-currency fees fail until a
separate net-output/FX policy is supplied. Base-fee next-leg spending belongs to
the execution/product phases, not a claim made by this helper.

IDs/counts/grids have no tolerance. Analytical f64 comparisons use explicit
absolute-plus-relative tolerances in a named unit. Exact posting amounts use a
currency quantum and locked per-event rounding mode; coalescing two events can
change the booked result. See [numeric policy](numeric_policy.json) and the
Python/Rust shared finite corpus, not a universal epsilon.

## Current Lowering

The opt-in catalog adapter validates existing V2 public fields; it does not silently
override them. Its certified legacy subset is positive-price, linear, quote-settled
contract units, one settlement asset, explicit venue/settlement binding, one-way
quote fees, disabled carry and gross-cross risk. Metadata can no longer declare
unconsumed arbitrary risk/carry fields on this path. Existing routes without a
catalog retain their V2 behavior and fingerprints. Known duplicate/mis-keyed
`InstrumentSpec` inputs now fail before a dictionary can silently overwrite them.

Event preparation and all five V2 target/package wrappers check canonical history
before execution. Event account numeraire must match the declared settlement asset.
Canonical raw fields must survive the legacy float projection without a silent
precision change. Commands must already be on their declared grids and respect
quantity maxima; apply explicit purpose-aware quantization before submission.
Bundle unit bindings include asset IDs and exact price/quantity scales. Missing
context or a noncanonical scale blocks legacy execution. Canonical partial-fill
volume conversion is not yet certified and is explicitly refused.
The mini-bundle bar projection cannot consume debt/FX/book/carry as financial events.
New native requests require an independent explicit descriptor; the installed
0.4.3 wheel has no Q121 descriptor and is correctly rejected for those requests.
