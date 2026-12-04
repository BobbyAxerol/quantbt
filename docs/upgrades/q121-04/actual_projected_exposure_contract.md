# Q121-04 Actual And Projected Exposure Contract

Status: `QUALIFIED_FINANCIAL_FOUNDATION`. No public capability is promoted.
Measured controls and their exact source/artifact bindings are in the
[phase report](phase-report.md) and [coverage matrix](acceptance_coverage_matrix.json).
The numerical catalogue remains a contract; examples not explicitly bound in
that matrix are not retroactively claimed as executed.

## Authority And Compatibility

This contract defines the Q121-04-W01/W02/W03/W04/W06 boundary in guide
Chapters 7, 17, 27.3, 30.2-30.4, 31.2 and 37-43. The requirement-level ownership
map is [acceptance_coverage_matrix.json](acceptance_coverage_matrix.json).

The implementation owner extends the existing Rust account substrate under
`rust/crates/quantbt-engine/src/account/`. The existing `AccountState` /
`PositionBook` and `LinearGrossCrossAccountV1` are reuse points, not permission
to add a competing Python account engine. Native-currency state and postings
have one run-local mutation owner; specialized linear/product storage remains
valid. Rust owns committed account facts, valuations and journals. Python
adapters validate/translate typed inputs and project returned state, not replay
the account to manufacture callback balances or PnL.

The explicit internal adapter is `quantbt.core.financial_replay.run_financial_replay`
with `FinancialReplayRequest` v1, `_quantbt_native.run_financial_account_v1` and
typed `FinancialReplayOutputCore` v1. This is not public facade promotion.
`QuantBTEndpoint.fill_replay(accounting_backend="numba_v1")`, its
`"rust_v2"` alternative, `FillReplayTapeV2` and
`run_fill_replay_v2_native` retain their existing versioned contracts and defaults.
Their existing linear replay support is not evidence of new mixed-currency
support. Missing native support must fail explicitly, not fall back to an
unidentified authority. No new endpoint or mandatory universal account layout
is required.

## Actual Financial State

The current financial state keys are `(AccountId, CurrencyId)` for balances and
`(AccountId, InstrumentId)` for net positions. Dense immutable request bindings
identify the physical scopes and definitions. They do not implement a separate
long/short inventory, venue risk pool or isolated collateral merely by assigning
another ID. Position-side and venue/account-profile extensions require their
later qualified contracts. Attribution labels do not confer custody, credit or
cross-account netting.

| Component | Actual meaning | Accounting constraint |
|---|---|---|
| Owned assets | Available, reserved and locked units of an asset | These are disjoint availability buckets of one owned total. |
| Principal debt | Actual native-asset borrowing | Do not also subtract the same principal as a signed wallet deficit. |
| Interest/payables | Accrued, capitalized and paid amounts with event lineage | Capitalization/payment do not recognize the same expense again. |
| Receivables | Recognized but unpaid claims under a valuation contract | Custody value is not spendable cash. |
| Positions | Actual executed quantity, basis and unposted product value | Gross derivative notional is not an owned NAV asset. |
| Reservations | Resource encumbrance by currency/resource/parent/package | Neither a fill, asset increment, expense nor economic hedge. |
| External flows | Cross-boundary capital with scope and source references | Not investment PnL; see the capital contract. |

For reporting currency R, sum nonoverlapping components:

```text
NAV_R = sum_c FX(c -> R) * (A_c + Receivable_c - Debt_c - Payable_c)
        + sum_j unposted_product_value_R(j)
```

Each component declares whether its value is already in the wallet. Realized
PnL counters, settled income and already-paid premiums cannot be added a second
time. A premium-based option is valued once as signed inventory/value, with
its actual premium cash exchange. Spot inventory is not also derivative UPL.

Economic NAV, wallet, UPL, collateral-adjusted value, spendable by currency,
withdrawable amount, available margin and borrow quota are separate outputs.
Haircuts alter risk capacity, not economic asset ownership or price PnL.
Reporting FX does not execute a conversion or move cash between partitions.
Missing/stale/unpriceable material components carry validity/reason and source
coverage; they are not zero amounts, unit FX or zero exposure. Negative equity,
unpaid debt and unresolved deficits remain actual facts (ADJ-07).

## Exposure Views

For factor x and fixed actual state s, economic exposure is the sensitivity
of the whole value in R, `d V_R(s, x) / d x`. Units include the factor unit and
numeraire. Freeze positions, debt, claims and product conventions when checking
a sensitivity; do not rerun strategy or hedge policy inside the oracle.

For a qualified linear/base-price example only:

```text
delta_base = receipt_units * conversion_ratio
             + owned_base + receivable_base
             - principal_base - interest_base - payable_base
             + actual_perp_contracts * base_per_contract
```

An underlying-equivalent receipt representation and its same underlying claim
cannot both appear. Quote-denominated debt affects quote/FX exposure, not a
subtraction of the same numeric amount from base delta. Inverse, quanto,
nonlinear options and changing conversion conventions require product-specific
valuation laws; Q121-06 closes those integrations, not a linear fallback.

| View | Inputs | Prohibited interpretation |
|---|---|---|
| `ACTUAL_FILLED_EXPOSURE` | Committed assets, liabilities, claims and positions, including valid opening state | Pending orders or approved targets cannot reduce actual residual. |
| `PROJECTED_IF_WORKING_FILLED` | Actual state plus an explicitly identified eligible commitment scenario | Not current NAV, carry entitlement, spendable proceeds or a completed hedge. |
| `ADVERSE_COMPLETION_ENVELOPE` | Explicit reject/partial/cancel/late-fill scenarios under a declared model | Not a measured risk bound until its Q121-07/08/11 policy is qualified. |

No probability-weighted pending quantity is called actual exposure. A reservation
does not receive funding or price PnL. Actual eligible opening inventory can
receive supplied financial events even when there are no new fills (ADJ-01).

Current output contains actual native balances, positions and qualified marked
values. The whole-value linear/FX sensitivities above are oracle-checked; this
phase does not export a universal Greek/projection engine. Commitment-derived
projected/adverse-completion views remain unavailable until their order/risk
owners are integrated, never silently substituted with numeric zero.

Commitment records require signed instrument quantity, target/order/parent and
revision IDs, cumulative actual filled, live leaves, cancellation state, actor
clock and eligibility policy. Part-filled quantity is counted in actual state;
only remaining eligible leaves enter projection. Pending cancel remains a
commitment until effective; rejected/expired/effectively canceled leaves do not.
Superseded revisions and duplicate cumulative reports cannot multiply exposure.
These are required downstream state-machine semantics, not a claim that
Q121-04 has implemented Q121-08/10/11 order algorithms.

Under one qualified signed-quantity hedge contract:

```text
new_request = target_hedge - actual_filled_hedge - eligible_working_leaves
```

Actual and projected output fields must be distinct even if one is unavailable.
Do not fill an unavailable projection with actual zero or declare neutrality
from order submission alone.

## Snapshot And Clock Fields

Canonical financial/exposure records must identify:

- Run/scenario, operation, source event, execution and correction revisions;
  causation/correlation IDs and account/partition/attribution scope.
- Asset/instrument definition, product/fee/valuation/profile versions; factor,
  numeraire, native quantity units and explicit conversion assumptions.
- Economic execution/effective/settlement time, source availability/publication,
  receive time and actor decision frontier, plus valuation timestamp.
- Native actual balances/debt/claims/position/basis; NAV/wallet/UPL and distinct
  availability, reservation and risk outputs with individual validity/status.
- Actual, desired and projected factor exposures; commitments/scenario references,
  residual, declared tolerance, reason for change and missing-input reason.
- Committed watermark and revision keys for state, marks, FX, debt/accrual,
  claims, reservations, wallet, profiles and corrections.

Economic truth is updated at the supplied fill/event boundary. A client callback
sees only its received frontier; it cannot learn an economically executed fill
before the corresponding observation. Exchange-local and client-known exposure
are separately timestamped projections of authority. Restated analytics have
an identified vintage and cannot replace the as-observed decision tape.

## Numerical Witness Catalogue

All examples use explicit constant prices/FX, exact stated units and no omitted
costs unless specified. They require per-event postings and intermediate states.

| Fixture | Expected accounting/exposure |
|---|---|
| Borrow 100 QUOTE at FX 1 | Owned QUOTE +100 and principal +100; NAV/PnL delta 0; bounded authorization/quota is consumed once. |
| Buy 2 BASE at 100 QUOTE/BASE, fee 0.002 BASE | QUOTE -200, gross BASE +2, fee BASE -0.002; actual owned 1.998, NAV cost 0.2 QUOTE at that mark. Short 2 base-equivalent leaves -0.002 BASE residual. |
| Fee-inclusive budget 100 QUOTE, price 100, quote fee 1%, quantity step 0.01, currency quantum 0.01 | Admit 0.99 BASE for total debit 99.99. A partial 0.40 costs 40.40; only 59.59 remains required for 0.59 BASE, with 0.01 budget dust. Trade-notional budget 100 is a different contract. |
| Receipt equivalent +500 BASE, debt 400 BASE, actual linear hedge -100 BASE | Base delta 0 under the specified fixed-ratio valuation; haircut is not a delta multiplier. |
| Spot +1 BASE financed by 100 QUOTE debt at S=100 | Base-price delta +1 BASE-equivalent, QUOTE debt -100 in its own currency/FX channel; debt is not -100 BASE. |
| Already-marked claim 5 BASE, then payout 5 BASE | Claim -5, owned +5; unchanged NAV/delta at identical mark/FX. Availability changes; income is not earned twice. |
| Primary +3 BASE, hedge filled -1, eligible working -1, target hedge -3 | Actual residual +2; projected residual +1; new request -1. A cancel request alone does not remove working leaves. |
| Long spot 1 and short linear 1 with equal multiplier, S 100 -> 110 | Spot value +10 and derivative value -10; price PnL 0, fees/carry remain separate. |
| No fill; opening owned 1 BASE, S 100 -> 110 | NAV/PnL +10; no-fill is not a zero-return rule. Missing mark instead gives an unavailable valuation, not +0. |

The matrix also plans quote/base/third-asset fee, option-premium, triangle,
currency-shortfall and per-event reconciliation witnesses. No observed L2,
private alpha or live account access is needed for these accounting cases.

## Transactions, Facts And Corrections

Proposal flow is `validate -> preview -> reserve -> execute -> commit actual ->
release unused`. Preview and commit share authoritative fee, product/account
and supported risk conventions. Budgets explicitly distinguish trade notional
from fee-inclusive total debit. Fees reserve/debit their actual currencies;
base-output fees reduce actual received units, and third-asset fees require
that asset's capacity. Partial outcomes retain only the required remainder.

Before the declared simulated transaction commits, stage all relevant balances,
debt/claims/basis/positions, fee/reservation deltas, order/task state, candidate
liquidity consumption, generated events/cursors and metric deltas. Inject faults
at validate, reserve, risk preview, match plan, account postings, child/task
updates and precommit. Each precommit failure restores the logical economic
fingerprint and publishes no phantom fill/fee/child event. Shared independent
market history is not rewound. Address/capacity changes are not financial changes.

After a fill commits, output/audit failure must retain the economic result and
watermark, report typed incompleteness, and prevent unsafe session reuse. It
must not erase/reapply the fill on retry. Recovery trades incur actual costs;
they are not rollback. `SIM_ACCOUNT_TRANSACTION`, `VENUE_MATCHED_PACKAGE` and
`SETTLEMENT_FINALITY` are different boundaries. Q121-04's journal alone certifies
neither native package execution nor immediate settlement availability.

RecordedFillReplay accepts supplied, identified facts through the same accounting
authority. Modeled admission/risk discrepancies are reported separately, not
used to delete a recorded fill. Structural invalidity, absent units or missing
valuation inputs produce an explicit refusal/incomplete scope, not fabricated
prices, fills or fees. Replay is financial validation, not reconstructed matching.

Corrections are append-only, source-authorized revisions with original execution
ID, corrected revision, economic/known times, reversal/replacement postings and
dependency references (ADJ-05). Duplicate revisions apply once; conflicting
payloads fail explicitly. Separately sourced downstream funding/settlement facts
remain unless their source revises them. Derived entitlements require a declared
retain/revise/recompute policy with compensating postings. An unresolved policy
blocks that correction case, not all independent ledger operations. Never reverse
a fill while silently retaining inconsistent derived liabilities, or rerun old
decisions using new knowledge.

## Incremental And Downstream Acceptance

Incremental valuation invalidates on every relevant position/basis, wallet,
mark, FX, debt/interest, claim, reservation, fee/product/risk profile and
event/correction revision. Dependency-only changes must be compared with full
recomputation at the same frontier. Risk snapshots include their version keys;
a position-only cache key is insufficient. Score/compact/audit must have equal
financial outcomes and safety counters, including invalid-input behavior;
retention controls detail only, with explicit truncation and reconstruction limits.

Q121-04 must supply and verify the posting/valuation/reservation/replay facts
above. Q121-05 adds event calendars, rates, entitlement and transfer/reward
lifecycle; Q121-06 adds product settlement/expiry/Greek laws; Q121-07 adds
collateral-sensitive policy and actions; Q121-08/09/10/11 add order, matching and
package execution. Q121-12/15/16 close family/public-route/installed-artifact
evidence. These owners must requalify their actual interactions; they do not
excuse missing Q121-04 accounting or turn a foundation witness into full-chain acceptance.
