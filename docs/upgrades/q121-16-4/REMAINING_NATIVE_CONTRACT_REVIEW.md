# Q121-16.4 Remaining Native Contract Review

Status: SOURCE_INSPECTION_ONLY / ADMISSION_PREPARATION / NO_NEW_EXECUTION.
Scope: stat-pair, shared basket, triangle, cross-venue and shared composition.
Owner approval covers preparation only: no tests, native finance, build, network,
CI or release. Proposed recipes below have NOT been tested in this review.
Existing fixture assertions are implementation references, not fresh PASS receipts.
Keep the accepted basis/financed-carry activity shortfall; do not retune for support.

Read with [phase plan](../../../upgrade/implement.md#q121-16-4),
[prospective recipes](CAMPAIGN_PROTOCOL.md) and the authoritative
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md)
sections 5-7, 9, 11, 14-15, 17, 38-40 and 42.
Actual market/product calendars and receipt-source admission belong to separate
reviews; a structurally executable route does not establish data readiness.

## 1. Existing Public Boundary And Ownership

- Use `QuantBTEndpoint.arbitrage(family, spec, backend="rust",
  accounting_backend="native_currency_v1", input_mode="orders"|"strategy",
  report_level="audit")`, then `simulate(financial_request=request, strategy=...)`.
  Shared composition uses `QuantBTEndpoint.portfolio(financial_family=spec, ...)`.
  The comparison route is existing `event_driven` with the identical request,
  callback, native backend and audit profile; no new financial endpoint is needed.
- `FamilyExecutionSpec` is a declaration, NOT a strategy/intent compiler or
  certificate. `FamilyAssetBinding`, `FamilyAccountBinding` and
  `FamilyInstrumentBinding` map stable identities to dense currency/account/
  symbol IDs, exact definitions and permitted physical accounts. Bind every
  currency (including fee assets), account and position instrument exactly once.
- `FinancialReplayRequest` supplies currencies, instruments, opening balances/
  positions/reservations/transfer claims, FX/marks, carry, risk and order bundles.
  Do not mix facade `initial_capital`, `fee_rate` or other legacy overrides with
  this path: family construction explicitly rejects them.
- Family execution delegates to `run_native_financial_orders`; static requests
  use native batch execution, callbacks use `NativeFeedbackSessionCore`.
  `CarrySessionV1/FinancialAccountV1` owns money, reservations, positions, fills,
  debt and claims. Python sees received facts and stages intent only; callback
  commands are validated against account/symbol bindings before submission.
- Stable instrument identity includes venue/legal entity; numeric symbols alone
  do not. Instruments may bind multiple accounts only within their actual
  custody scope. A family name never merges wallets, fits beta, creates buying
  power or manufactures an execution quote.

Source: [family contracts](../../../src/quantbt/core/financial_family.py),
[validation](../../../src/quantbt/backends/financial_family_adapter.py),
[runtime](../../../src/quantbt/backends/financial_family_runtime.py),
[callback owner](../../../src/quantbt/backends/financial_order_adapter.py).

## 2. Units, Resources And Accounting To Freeze

- Money = integer counts times `FinancialCurrency.quantum`; prices = ticks times
  `price_quantum`; quantity = lots times `quantity_quantum`. A position's
  `FinancialInstrument.multiplier` applies exactly once. Asset counts, lots,
  quote notional and quote-fee-inclusive budgets are NOT interchangeable.
- Spot buys spend quote and receive actual base; sells need available owned or
  explicitly borrowed base. No implicit short from a negative spot target.
  Fees use each fill's actual role, declared currency/basis/minimum and currency
  rounding. Third-asset fees require that asset's own spendable balance.
- For ancestor positive net output P in currency counts, a resource allocation
  is `min(maximum_count, floor(P*numerator/denominator))`; retries retain that
  allocation. Remaining budget deducts actual consumer debits. Fractions sharing
  `(from_node, account, currency)` cannot exceed one, including recovery nodes.
  `PackageResource` is not credit and does not spend unrealized FX value.
- Resource-funded spot buys with quote-paid fees must use compatible lots sizing
  or `quote_fee_inclusive`; native rejects `quote_notional` in that combination.
  Resource trades must match the actual spot input currency. Conversions round
  down to admissible lots; residual currency remains dust, not synthetic cash.
- Native wallet buckets are available, reserved, locked, principal, interest,
  receivable and payable. Let `net_c = available + reserved + locked + receivable
  - principal - interest - payable`. NAV sums `net_c * quantum_c * FX_c` plus
  native derivative UPL converted by its settlement currency's FX. Realized PnL
  already posted to cash is not added again; transfer-claim records index
  receivables, not extra NAV.
- Loan draw increases cash AND principal, not income. Proposed financed-package
  admission requires finite capacity, `principal_limit`, eligible collateral and
  current terms; currency principal limits apply per physical account, not pool.
  Interest/accrual/recall/repayment stay explicit. Base debt remains a negative
  asset exposure after sale; net exposure is not just remaining owned inventory.
- Keep physical account state distinct from delayed received knowledge. Cancel-
  pending quantities/reservations stay committed until effective release; absent
  or unrepresentable knowledge must not silently become zero/fresh knowledge.

Sources: [financial inputs](../../../src/quantbt/core/financial_replay.py),
[order units](../../../src/quantbt/core/order_execution.py),
[package DAG](../../../src/quantbt/core/package_execution.py), native
[resource sizing](../../../rust/crates/quantbt-engine/src/account/carry/orders/packages/trade.rs).

## 3. Executable Route Map And Remaining Admission

| Family / route | Existing executable contract | Required admission; blocked substitutions |
|---|---|---|
| Stat-pair / `stat_arb_pair` | Supplied two-position intents or received-fact callback; explicit ratio vintage and actual-fill hedge. Existing `stat_pair` fixture is derivative-based. | The prospective ETH/BTC **spot** long/borrowed-short recipe is a different composition: explicit base-currency loan, fees, accrual, exit/buyback and repayment. Freeze ratio units, prefix cutoff/activation and per-asset credit; derivative fixture is NOT its financial proof. |
| Shared basket / `index_basket` | At least three bound instruments, one wallet, deterministic order priority and shared reservations/capacity; partial fills survive. | Freeze total budget, weights, quantity grids, fee headroom, missing constituent rule and residual policy. Existing sequential priority does not imply pro-rata allocation. No per-leg duplicated 20,000 capital or silent weight renormalization. |
| Triangle / `triangular` | Three distinct spot edges on three assets, directed cycle, package bundle; sequential `PackageTrade` nodes use ancestor net outputs through `PackageResource`. | Bind all three genuine pair prices and input/output/third-asset fees. Exact decimal grids, latency and finite opportunities require admission. OHLC consistency is not simultaneous executable liquidity; three independent targets/FOKs are not atomic conversion. |
| Cross-venue / `cross_exchange` | At least two custody scopes; `packages` + `prefunded_partitions` required. Separate single-account plans execute on one owner; carry can represent delayed transfers. | Freeze balances/inventory/fees/risk per venue, common valuation numeraire and available-at joins. No use of venue A cash to fund venue B before credit; no cross-account `PackagePlan`, cross-venue atomic transaction or assumed stablecoin peg. |
| Shared composition / portfolio family | Multiple ordinary orders/plans in the SAME financial request share actual cash, liquidity, reservations and net positions. | Freeze priorities, total overlapping budgets, ownership IDs and terminal obligations. Re-run policies against shared received state, not captured independent-account tapes. Same instrument nets within each account; strategy-level hedge inventories/isolated collateral are not created by labels. |

Each `PackagePlan` is a bounded DAG for ONE account; resource/financial nodes
must respect that scope. Bundle limits include 64 plans, 64 nodes/plan and
100,000 combined package facts; order/clock/history ceilings are separate.
Long repeated cycles therefore need an admitted bounded representation, not
unapproved account resets, split NAV curves or a silent capacity increase.

## 4. Risk, Hedge And Execution Combination Limits

- `RiskRequest(RiskFrame, RiskProfile, ...)` supplies explicit gross/scenario
  economics. Collateral tiers/locked eligibility, IM/MM floors/addons, debt,
  liquidity obligations and risk numeraire are separate from display currency.
  `venue_exact` has no supported assessment; do not advertise exchange margin.
- `PackageHedge` needs `ProductFactor`, risk currency, target, tolerance,
  exposure-per-lot and maximum lots. Native sizes against actual account factor
  exposure plus signed working/cancel-pending hedge commitments, floor-to-lot.
  It does not fit ratios; unlike-asset quantities cannot be summed as one delta.
  Factor risk is account-wide, so shared-package mandates must not fight each other.
- Ordinary `OrderRiskObservationPlan` only supports bounded gross modeled
  orders; it forbids packages, algorithms, liquidity bundles and recorded reports.
  Its integration also excludes product-managed marks and requires matching
  risk/reporting numeraire. Do not attach it to the proposed triangle/package.
- Packages instead accept explicit `PackageRiskUpdate` snapshots: frame as-of
  equals availability; updates cannot contain commitments/planner. Initial risk,
  ongoing market freshness and received-versus-native locus must be explicit.
  A terminal risk report alone does not prove intrahorizon maintenance actions.
- Sequential/concurrent recovery never erases committed fills or fees. Atomic
  modeled policies allow fixed-lots trades within one account, not financial/
  resource/hedge nodes. RFQ/native-spread need their own eligible firm quote;
  independent books/public trades cannot stand in for an observed firm quote.

Sources: [risk](../../../src/quantbt/core/risk.py),
[order-risk limits](../../../src/quantbt/core/order_risk_observations.py),
[package updates](../../../src/quantbt/core/package_events.py),
[native hedge](../../../rust/crates/quantbt-engine/src/account/carry/orders/packages/hedge.rs).

## 5. Tiny Independent Oracles Required Before Any New Pilot

| Boundary | Existing reference / prospective independent check |
|---|---|
| Pair | Fixture: long 3 at 10, short 6 at 5, marks 11/6 implies UPL -3 and NAV 997 from 1,000. New spot recipe additionally needs literal base-loan/sale/buyback/interest/repayment counts, partial hedge and fee-currency shortfall. |
| Basket | Fixture: 150 opening quote, fills 4 at 10 and 2 at 20, 1% fees, leaves 28.80 available + 40.40 reserved + 80 inventory = 149.20 NAV. Require missing/stale constituent, partial/cancel release and actual remaining weight error. |
| Triangle | Existing fractional oracle: 100 A -> 198 B -> 588.06 C -> 97.0299 A with 1% output fees. Partial resource case retains 49.5 A + 288.06 C. Require input/output/third-asset fees, delayed receipt, exhausted allocation and unswept lot dust. |
| Cross-venue | Existing fixture: A ends 798 quote + 2 base, B ends 201.96 quote + 0 base; at mark 100 total NAV 1,199.96. Unfunded B cannot sell. In the transfer fixture both base and lot quanta are 0.01: two credits of 100 base counts permit a 200-lot sale only after the second receipt, never at request time. |
| Shared account | Existing two-package fixture consumes one 10,000-lot opportunity only once. Require contention for the last currency counts/reserve, nonflat opening plus existing debt, conflicting hedge mandates and preserved losing/partial leg. No oracle sums standalone equity curves. |

Reference files: [pair/basket builders](../../../tests/families_q12112/funding_calendar.py),
[family assertions](../../../tests/families_q12112/test_public_families.py),
[triangle/venue assertions](../../../tests/families_q12112/test_triangle_venues.py),
[shared-owner assertions](../../../tests/packages_q12111/test_public_prefix_and_sharing.py),
[borrow/repayment assertions](../../../tests/packages_q12111/test_public_financial_packages.py).

These values are read from existing fixtures, NOT executed during this review.
Before pilot approval: seal data/unit/profile identities and literal adverse
traces; price/label suffix mutation must preserve earlier authorized decisions.
Then separately propose family/generic policy, execution and financial parity,
all requested retention, per-checkpoint NAV/currency bridge and debt/residual
readback. Count actual fills/closed episodes, not signals or scheduled slots.
Source-only preparation adds no runtime budget or permission: present exact
pilot counts, time/RSS/output forecast, scratch inventory and protected evidence
before launch; reuse verified immutable inputs/artifact and clean only reviewed
inactive scratch afterward. No financial pilot or wider-family PASS is claimed.
