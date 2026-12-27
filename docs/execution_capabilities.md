# Choosing a QuantBT backtest

See the [1.5.0 test roster and hosted evidence](qualification_1_5_0.md)
for qualification following the P0 review at `13f799e`. A checkout, a GitHub release and an installed
wheel can have different capabilities. Check [installation](native/install.md)
and record the resolved backend before comparing two runs.

## Choose the event that makes a decision executable

| Strategy or question | Start with | What the result can establish |
|---|---|---|
| Single-symbol signal | `pct_equity()` or `signal_notional()` | Recompute exposure from equity or retain units between signal changes. These produce different turnover. |
| Entry with TP, SL or trailing | `intrabar_bracket_chronological()` | Test the declared path and activation order. Use the reference implementation only for matching semantics. |
| Reactive grid, DCA or order revisions | `event_driven_chronological()`, `native_event_strategy()` or `native_event_lifecycle()` | Use V4 with verified next opens or V5 for supported close ingress. Check command, fill, posting and receipt times separately. |
| Higher-timeframe signals, finer execution | [BAR1M](upgrades/p0/bar1m.md), opt-in | Use complete effective minute bars and parent receipts. Compare both paths. Modeled paths reject unsupported algorithmic trailing. |
| Reconcile an external fill ledger | `fill_replay()`, explicit Rust V2 for supported multi-symbol accounts | Compare fees, funding, position, liquidation and NAV with supplied fills. Test the production of fills separately. |
| Multi-symbol target weights or units | `portfolio(backend="native_portfolio")` | Check sizing, fees and portfolio constraints at rebalance. A target does not create a conditional order. |
| Multiple strategies sharing capital | [alpha_portfolio](alpha_portfolio.md) or [SharedNettingV1](upgrades/p0/shared.md) | Use disjoint instruments for the basic linear allocation profile. Scheduled shared orders can allocate lots by owner. Check actual liquidation fills separately from breach reports. |
| Spread or custom basket | [arbitrage](upgrades/p0/arbitrage.md), `basket()` | For `linear_package_v1`, two or more distinct linear contracts share one venue and quote wallet. MARKET IOC legs fill together at observed closes with declared slippage. A failed leg blocks the change. No queue, inter-leg transfer or venue atomicity is implied. |
| Options | `options()` and `options_support_matrix()` | Check premium, post-fee admission and settlement under the selected profile. Internal exchange margin formulas remain unverified. |
| Optimization and out-of-sample evaluation | `walk_forward()` or `train_test_split()` | Declare fold cutoffs, retained paths and account resets. The tested schedules do not qualify every environment or provide a speed guarantee. |
| Regime Intelligence | RI payment and outcome readers | Descriptive readback requires availability and receipt. Production selection and holdout access remain outside this review. |
| Metrics and financial outcomes | `metrics()`, `full_report()`, APF | Check NAV coverage, cash flows, annualization and the denominator for win rate. Missing valuation can invalidate drawdown even when endpoint returns exist. |
| Independent execution comparison | `nautilus_validation()` and `nautilus_support_matrix()` | Match tick size, volume, costs and clocks. A close-time margin observation does not enforce liquidation. Six FOK fixtures differed on depth available to the next order. |

## Two decisions that can change PnL

**When does protection start?** A long already open at 100 with TP 105
and SL 98 on a 100/106/97/101 minute exits at TP on OHLC and SL on OLHC
under a first-touch model without gaps or costs. If entry itself is a
buy limit at 99, a turn from 99 to 105 before the low can change the
winner again. The two paths are scenarios, never guaranteed PnL bounds.
Replay ordered events when the strategy depends on that distinction.

**When can an owner reuse lots?** In the tested shared profile, a cancel
at t9 received at t12 releases unused lots for a new decision at t13.
A decision at t12 cannot reuse them. Select `received_release_v2`
explicitly for residual rights after a fully filled revision. The default
`opening_only` draws on starting inventory.

## Before accepting a result

1. Check [retired profiles](ohlcv_execution.md#retired-execution-profiles).
   Unordered V1/V2 candles, static legacy DCA and legacy portfolio
   rebalancing remain compatibility paths. V3 rejects new execution.
   A candle facade without a clock can still select V2.
2. Pin the data revision, instrument rules, fee schedule, mark, FX,
   funding and declared liquidity. Confirm the requested order type and
   time-in-force are supported by that backend. A limit touch alone
   cannot prove available depth or a place in the exchange queue.
3. Retain audit output when checking orders. Compare fills, charges,
   reserved balances and positions before final NAV. Keep checkpoint
   compatibility tied to the runtime. Paper/live parity requires
   independent observations with the same account and receipt clocks.

## How to read the qualification evidence

The [method inventory](upgrades/p0/ack152-routes.tsv) has 30 GREEN,
12 GREEN_PARTIAL and 9 SUPPORT_NO_LEDGER entries. These are classifications
of public methods. A green method can expose retired configurations.
A zero in the last column means the method was outside that selection.

The [1,861 case IDs](upgrades/p0/r094-paired.tsv) were reconciled across
direct and sdist-built core wheels with the same native binary. The set
includes inherited evidence. The [91 source and API checks](upgrades/p0/r024-successors.tsv)
cover 85 earlier failures, four after integration and two API checks.
Rollback covered 24 BAR1M states in two directions on each installation.
The local archive check validated 268 historical records. These counts
overlap and do not represent a fresh run of every test.

See the [scope and exclusions](upgrades/p0/R094_PRE_CI_VI.md) and
[release gates](release_packaging.md). Recheck changed inputs and package
identities before promotion. Local checks do not establish hosted CI,
public installation or exchange equivalence.
