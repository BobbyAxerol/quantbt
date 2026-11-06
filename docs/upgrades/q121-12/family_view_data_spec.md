# Family View-Data Contract

Q121-12 specifies inputs to later Q121-15/16 charts; it does not certify rendering.
Only canonical output buffers and supplied identities may feed these views.
Never recompute finance from chart marks or sum independent leg equity curves.

## Shared Fields

Every view binds `family_spec_digest`, schema, facade, native owner/artifact,
source/data/profile identities, request retention, opening state and `as_of`.
Definition JSON retains asset/currency, custody account and instrument aliases,
grids, fees and bound account scopes. Display aliases are not physical IDs.
Use separate panels/axes for money, price, lots, currency counts and ratios.

| Panel | Authoritative Source | Missing/Scope Policy |
|---|---|---|
| Physical value | native NAV/status, balance keys/counts, position keys/lots/basis | Preserve negative NAV; unavailable FX is null, not0 |
| Cash/debt/claims | seven native balance buckets and carry outstanding/trace | Principal, accrued interest, locked and pending are not free cash |
| Execution | order report IDs/keys/times, actual fill deltas, quantity/completion buffers | Economic/available/received clocks distinct; omitted audit rows are omitted, not zero |
| Fees/carry | actual fee counts/currencies and source-linked carry event IDs | Funding estimate is not payment; no extra chart-side fee/interest |
| Products | profile metadata, fixing/expiry/payment and pending claims | Official fixing publication distinct from expiry and payment |
| Risk | native actual/projected risk and declared factor/numeraire | Display-currency changes do not redefine risk mandate |
| Parent/package | quantity, hedge, settlement and lifecycle completion separately | Complete package can retain owned asset/hedge exposure |
| Returns/DD | later canonical return service | `UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL`; no physical-NAV-as-TWR surrogate |

## Family Layouts

Funding/basis: price/basis above, actual entitlement/payment below; debt/interest
separate from funding and actual spot/perp fills. Calendar: actual dated
near/far/successor prices, roll overlap and official fixing/claim timeline;
never show synthetic continuous-contract fills. Stat pair/basket: strategy's
cutoff/activation and ratio vintage, actual per-leg versus requested quantities,
shared cash/reservations, missing/stale constituent state.

Triangle: directed net currency-flow steps with fees and spendable leftovers,
separate from FX value; partial/unwind markers must not hide unswept currency.
Cross-venue: one cash/debt/reservation/transfer-in-transit band per custody
partition; no netted spendability or false atomicity across accounts.

Receipt: distinguish distribution, rebase and share ratio; show debt-adjusted
exposure, reward claims, partial redemption and hedge drift/actual corrections.
Options: premium, mark, official fixing/payoff and hedge lots; local Greek risk
and finite-shock scenarios are separate diagnostics, never extra PnL postings.

Gap/invalidity/retention markers must remain visible. No smoothing missing bars,
no replacing unavailable amounts with zero, no hiding losing observations or
plotting per-leg mixed units on one unexplained scale. Family schema/profile
guards are negative conformance, not observed-market or calibration support.
