# General portfolio execution upgrade

**RETIRED for new work** — unordered candle matching, legacy DCA including
`static_legacy`, and legacy or `native_vectorized` portfolio rebalancing.
Read [active replacements and the fail-fast guard](ohlcv_execution.md#retired-execution-profiles).
Examples using these profiles are historical compatibility examples.


**Current cross-endpoint readback:** [report](upgrades/q121-16/CROSS_ENDPOINT_READBACK_REPORT.md)
verifies current705core/native04 across owned DCA, strategy inventory, actual
conditional portfolio sizing/limit/TP/SL and shared capital originals.403packet
paths in the combined current union, zero financial replay/new build. Ordinary
allocation keeps its close-target model; general native margin remains OPEN.

**Current native stop package successor:** [report](upgrades/q121-16/NAUTILUS_LATCHED_STOPS_REPORT.md)
joins705core1d29195f/sdistf8bec5ab/native04,756pure/55originals cold per
target. Two actual BTC/ETH shared-wallet controls verify stop activation,
native market-child fills/fees and independent symbol cancellation. This is
static owned orders; ordinary portfolio allocation remains close-target and
does not gain a conditional matcher by selecting this profile.

**Current package/outcome successor:** [report](upgrades/q121-16/FUNDED_REVISION_REPORT.md)
joins705coree58d4e99/sdist6871231b/native04. Two new native correction/funding
phase controls and complete cold accounting qualify the named reporting
composition. Portfolio matchers and ordinary close-target semantics are
unchanged; general native margin/restore remainsOPEN.

**Current canonical-side artifact successor:** [report](upgrades/q121-16/CHRONOLOGICAL_SIDE_GUARD_REPORT.md)
joins704-member core9b050c61/sdist26a24f2d/native04,283pure/44original packets
cold per target. Valid margin economics are unchanged; four accepted public
V4/V5 Python/Rust malformed-side guards start zero accounts. Source/installed
financial margin evidence below remains the actual authority. Ordinary
allocation and wider native/FX/hedge/general outcome limitations retain scope.

**Current margin artifact successor:** [installed report](upgrades/q121-16/STRATEGY_MARGIN_INSTALLED_REPORT.md)
qualifies704-member core0cba96d5/sdist14d4771f with native04,273pure/43original
packets cold per target and two new three-account comparisons. This closes
the named isolated/cross Python static margin artifact gap below. Ordinary
portfolio allocation and wider hedge/native/FX/general outcomes retain scope.

**Strategy margin comparison:** [public contract](strategy_margin.md) and
[source report](upgrades/q121-16/STRATEGY_MARGIN_PAIR_REPORT.md) add explicit
isolated strategy accounts and an actual pooled cross NETTING account through
existing static `orders` backtest/simulate. Both share one immutable market;
forced fills/fees/residual, buying power, contagion, funding and conditional
orders have named Python V4/V5 controls.704-source artifacts remain pending.
This does not change ordinary portfolio allocation/close-target behavior or
certify independent hedge, spot-loan/FX or native general-margin accounts.

**Current installed qualification:** [report](upgrades/q121-16/SIX_EXECUTION_FINAL_REPORT.md)
closes the named conditional adapter/ownership/adaptive/clock artifact gates
on core91ab77ad/native9e29b7ef. Explicit longshort `PortfolioConditionalV1` supports
Python/Rust, units/notional/weights, limit and TP/SL with actual shared capital.
Ordinary allocation/close-target modes retain their separate contracts. Older
Python-only/transport-pending rows below are historical source checkpoints.

**Current Rust source:** [report](upgrades/q121-16/RUST_OWNED_SOURCE_REPORT.md)
adds `PortfolioConditionalV1` on explicit native_event/Rust V4 or V5. Units,
notional and weights resolve from actual eligible price/NAV inside FullSession;
limit offset, partial TP/SL and explicit flatten share that account. Native
f793c9b2/ELF354a06c0 is locally verified; current core/installed composition
remains pending. This supersedes earlier Python-only source restrictions below;
ordinary close-target allocation and Nautilus target limitations retain scope.

[Quantity/close source successor](upgrades/q121-16/QUANTITY_LEGACY_SOURCE_REPORT.md)
adds explicit close ingress to `PortfolioConditionalV1` on the same Python
account. Units/notional/weight and limit controls size from actual eligible
close equity/price, after funding/standing orders; V4 remains next-open. Small
positive material-notional targets are no longer discarded by a global epsilon.
Current artifacts, actual Rust transport and final composition remain pending.

The [Nautilus source successor](upgrades/q121-16/OWNED_NAUTILUS_SOURCE_REPORT.md)
implements explicit native owned cycles, not portfolio target lowering.
`PortfolioConditionalV1` remains the Python V4 source-qualified target+TP/SL/
limit route; Rust/installed/final and wider allocation composition stay pending.

`QuantBTEndpoint.portfolio()` defaults to a close-target API. Explicit
`PortfolioConditionalV1` adds Python V4 target+TP/SL/limit execution on its shared
event matcher. [Source proof and limits](upgrades/q121-16/OWNED_ADAPTIVE_SOURCE_REPORT.md):
40 accepted new source accounts/cold accounting; distributions/native pending.
Allocation methods and
execution models are separate capabilities. A weight matrix, risk-parity
transform or `PortfolioDomainSpec` does not create conditional orders. See
[conditional execution](conditional_execution.md) and the
[acceptance matrix](upgrades/q121-16/OHLCV_EXECUTION_MATRIX.md).

## Current workloads

| Workload | Current owner | Boundary |
|---|---|---|
| Signal/notional/unit; longshort, market-neutral, directional, equal-weight | Supporting native/legacy portfolio target backend | Shared gross-cross netting at close. `unit` uses allocation/first-price scaling; literal units require supported `target_units`. |
| Equity weights, target notional/units, gross/net exposure | `native_portfolio` sizing/account loop | Equity-dependent sizing cannot be precomputed from a hypothetical equity curve. |
| Risk-parity/beta-neutral | Native portfolio allocation transforms | Current risk-parity is inverse rolling volatility, not a covariance risk-budget solver. Beta is supplied by the caller. |
| Scheduled/threshold rebalances | Caller supplies appropriately timed targets | `PortfolioDomainSpec.rebalance_policy` is declarative, not a general execution scheduler. |
| Several symbols with limits/TP/SL and actual-state targets | Explicit `PortfolioConditionalV1` on portfolio/native_event/Python | Units/notional/weights at next-open; owned protection, target supersession, explicit reentry/limit offset. Source verified, installed/native pending. |
| Static DCA with cycle retirement | `native_event_dca_grid`, explicit Python V4, `cancel_pending_on_exit_v1` | Full eligible quantities, declared reference/quantities, one net symbol position. Rust/Nautilus and adaptive actual-VWAP protection are unsupported for this policy. |
| Several alphas trading the same symbol | Python V4 `strategy_id` and shared owned inventory | Actual owner basis/PnL/costs and owner-only reductions reconcile to one net account; no separately margined/hedged accounts. |
| Book/async/product/package execution | Their existing specialized contracts | Candle paths do not supply queue priority, cancel acknowledgements or venue margin. Arb/book/FFI work stays separately deferred. |

`portfolio_capability_matrix()` identifies the target backend, close timing,
absence of a conditional matcher, vectorized allocation boundary and actual
risk-parity method. Its mode/sizing flags are capability declarations, not
installed acceptance/performance certificates. The vectorized route uses
sequential symbol-order admission; audited rebalance owners can reject an
over-budget rebalance atomically. A pure allocation reference in
`core/portfolio_execution_contracts.py` is not an executing account timeline.

The candidate corrects a reached `beta_neutral` allocation defect under
`allocation_contract="beta_neutral_two_sided_v2"`. Non-equity sizing previously
halved a one-pole beta exposure instead of going flat. Both sizing branches now
require positive and negative beta contributions; without both, the requested
allocation is flat. With both, zero-beta legs are retained consistently with
the existing equity-sizing kernel. Two-sided nonzero-beta scaling is unchanged.
This version describes requested allocation: lot rounding, tradability and
margin can still leave accepted beta residuals, which need explicit reporting
and policy before any exact-neutrality claim. Stored older results keep their
original allocations and are not rewritten.

## Shared extension in dependency order

1. **Typed intent and clock.** Extend existing planning/prepared requests with
   target units/notional/weights or orders, observed/available/effective times,
   schedule, price source and re-entry policy. Strategies own forecasts,
   covariance, beta, risk budgets and alpha combination. Open-effective orders
   cannot use that bar's closing price. Declare the weight-sizing valuation point.
2. **One account and matcher.** Reuse existing multi-symbol V4 lifecycle and
   accounting for supported candle orders. Lower targets at their execution
   frontier from actual accepted inventory, outstanding leaves and equity.
   Requested target rows are insufficient after rejection, protection or partial
   fills. Summed standalone equity curves cannot represent shared capital.
3. **Versioned admission.** Declare sequential, all-or-none, pro-rata or
   reduce-first behavior; reserve costs/margin once and define reductions,
   increases, lot/minimum rules, atomicity and rejection reasons. Reference
   policies need account-level implementation/oracles before promotion. Keep
   existing target economics versioned. Funding, borrow, FX and multipliers use
   their actual instrument/account contracts.
4. **Protective ownership.** Declare account-netted versus campaign inventory
   before adding multi-alpha brackets. Define actual-fill/VWAP anchors, TP/SL
   resizing, partial exit/OCO behavior, effective cancellation and target re-entry
   after protection. Group closure owns order lifetime; it cannot supply missing
   inventory attribution. Unsupported async/refill/ownership combinations refuse.
5. **One ledger and derived reports.** Link requested/accepted targets, orders,
   fills, position/basis, realized/unrealized PnL, fees, slippage, funding,
   cash/FX/margin and lifecycle facts. Symbol/strategy attribution must reconcile
   to the account once. Closed-trade/action metrics require actual-outcome
   authority. Carry, correction and WFO continuity retain their specific scopes.
6. **Certification and adoption.** Gate source and exact wheel/sdist consumers
   with independent controls, then representative workloads. Profiles change
   retained output, not economics. Native support needs an explicit compatible
   capability; never drop a Python lifecycle field from a numeric tape or
   silently change an explicit Rust request into Python.

## Required acceptance controls

| Gate | Independent witness |
|---|---|
| Timing | Future OHLC/signal/fitted-input mutation leaves prior commands/fills fixed; next-open activation, gaps, sparse/stale calendars and unavailable observations. |
| Matcher | Both sides and paths; limit price bounds; stop gaps/stop-limit arming; TP-before-entry, parent/OCO, equal-time ties, expiry, replace and cancellation; no unprotected reopening. |
| Shared capital | Symbol permutations under invariant policies; declared sequential order dependence; simultaneous demand, reduction/reversal, partial rejection, costs and post-fill margin/liquidation. |
| Ownership | Same group across symbols, different groups on one symbol, partial reductions, future placements, rejected replacements and explicit multi-alpha netting conflicts. |
| Accounting | Every fill's quantity/price/fee, multipliers, basis, realized/unrealized PnL, funding entitlement, cash/NAV/margin and attribution reconciliation. |
| Output/lifetime | Audit/score economics; immutable outputs across reset/new accounts, prepared reuse, error/cancel boundaries, exact installed imports/RECORD/ELF and bounded retention. |

The target-plus-conditional adapter, campaign inventory segregation, adaptive
DCA and native fill-triggered group closure remain OPEN. The
[continuation report](upgrades/q121-16/DCA_CYCLE_PORTFOLIO_REPORT.md) records the
narrower implementation and actual proof. It does not close this roadmap or
the main 16.7/16.8 program.
