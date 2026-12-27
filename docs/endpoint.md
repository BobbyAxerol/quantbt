# QuantBT Endpoint Contract

[Version pair and migration](migration/quantbt_1_5_0.md) · `quantbt-engine==1.5.0` and
`quantbt-native==0.4.7` on supported Linux. [Capabilities, evidence and publication status](qualification_1_5_0.md).

[Choose a route by strategy and review its evidence](execution_capabilities.md) before using the factory table. A backend default is not an execution qualification.

**RETIRED for new work** — unordered candle matching, legacy DCA including
`static_legacy`, and legacy or `native_vectorized` portfolio rebalancing.
Read [active replacements and the fail-fast guard](ohlcv_execution.md#retired-execution-profiles).
Examples using these profiles are historical compatibility examples.


Read the
[conditional execution guide](conditional_execution.md) before choosing an
OHLCV route. Target/portfolio routes execute at close and have no conditional
order matcher. Unsupported order inputs and ignored execution clocks now reject
before dispatch. V4 orders an explicit OHLC/OLHC model; default static DCA safety
orders can still reopen inventory after TP without replacement protection. The
opt-in Python V4 `cancel_pending_on_exit_v1` cycle retires pending orders at an
exit-to-flat; its declared-reference/quantity and backend requirements are in the
[execution guide](conditional_execution.md). The
[portfolio upgrade contract](portfolio_execution_upgrade.md) distinguishes
target allocation, conditional matching and multi-alpha inventory. Legacy
whole-bar matching remains explicitly unsafe for entry/TP chronology.

`QuantBTEndpoint` is the public integration layer for notebooks, alpha services,
and research jobs. Other services should import this class instead of choosing
internal engines directly.

```python
from quantbt import QuantBTEndpoint
```

The package distribution is `quantbt-engine`; the import namespace is
`quantbt`. On supported Linux x86_64 CPython 3.11-3.13 installations, the
matching `quantbt-native` wheel is an internal execution companion. It does not
introduce another public endpoint or import path.

The endpoint separates two responsibilities:

- factory/constructor: declares account, backend, sizing, execution, and strategy
  mode;
- `backtest()` / `simulate()`: receives market data, signals, positions, orders,
  or basket objects for one concrete run.

This lets QuantBT upgrade the internal engine while service code keeps a stable
call contract.

## NEXT-01 To NEXT-03 Compatibility

These phases preserve the existing endpoint factories and their call signatures,
including `event_driven`, `native_event_strategy`, `walk_forward`, `backtest`,
and `simulate`. Existing alpha configuration remains valid.

- Reactive WFO adds the optional
  `ReactiveWfoRuntimeConfigV1(preparation_policy="prepared")` setting. The
  default reuses immutable market/window setup; `"compatibility"` is the
  diagnostic comparator. Both retain fresh candidate/fold accounts.
- Numeric reactive `report_level="minimal"` retains financial paths and metrics
  but omits command/order/callback/wake diagnostic DataFrames. Use `standard`
  or `audit` when consuming those diagnostics. Scalar score results require a
  selected-candidate rerun to obtain chartable paths.
- Research audit adds `objective_components` and record-family metadata;
  existing trial/candidate tables and legacy exports remain available.
- NEXT-03 retires the repository-root source mirror. Install the local checkout
  into the notebook environment with `python -m pip install -e
  '/root/bobby/pool_alpha/quantbt[optimization]'`, then keep
  `from quantbt import QuantBTEndpoint`. A parent-directory `sys.path` injection
  no longer selects the local checkout; check `quantbt.__file__` before running.

See the [reactive WFO guide](reactive_wfo.md),
[research audit contract](performance/perf_06_research_audit.md), and
[package migration](release_packaging.md#pool-alpha-development).

## Lifecycle

```python
bt = QuantBTEndpoint.signal_notional(
    backend="native_vectorized",
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=False,
)

result = bt.backtest(
    data=df,
    signal_col="pos_weight",
    symbols=["ETHUSDT"],
)

report = bt.show_metrics()
```

The latest artifacts are stored on the endpoint:

```python
bt.result       # latest BacktestResult / BacktestResultV2
bt.engine       # latest internal engine instance
bt.metrics      # alias for bt.full_report()
```

## Factories And Routes

| Factory | Mode | Default backend | Runtime authority | Main use case |
|---|---|---|---|---|
| `QuantBTEndpoint.pct_equity()` | `pct_equity` | `legacy` | Python by default; explicit Rust transition opt-in | legacy `%_equity` signal where notional is recomputed from live equity |
| `QuantBTEndpoint.signal_notional()` | `signal_notional` | `native_vectorized` | Numba | fast single-symbol signal research with fixed units between signal changes |
| `QuantBTEndpoint.intrabar_bracket()` | `intrabar_bracket` | `native_intrabar` | Numba | fast next-open SL/TP/trailing/reversal semantics |
| `QuantBTEndpoint.intrabar_bracket_reference()` | `intrabar_bracket_reference` | `intrabar_reference` | Python oracle | readable oracle for the fast intrabar contract |
| `QuantBTEndpoint.intrabar_bracket_rust()` | `intrabar_bracket_rust` | `rust_intrabar` | explicit Rust | bounded single-symbol OHLC intrabar contract with typed whole-tape execution |
| `QuantBTEndpoint.fill_replay()` | `fill_replay` | `native_intrabar` | Numba V1 default; explicit Rust V2 | explicit-fill accounting replay; V2 adds multi-symbol funding, margin, liquidation, and canonical audit trace |
| `QuantBTEndpoint.dca_ladder()` | `dca_ladder` | `legacy` | Python | structural DCA/grid levels with high/low limit-touch simulation |
| `QuantBTEndpoint.orders()` | `orders` | `native_event` | Python compatibility | V1 `OrderIntent` market-at-close/limit; unsupported stops reject; V4 uses lifecycle commands |
| `QuantBTEndpoint.event_driven()` | strategy or orders | `auto` | Python by auto; static command tapes remain explicit Rust only | stable facade for reactive strategies or explicit lifecycle commands |
| `QuantBTEndpoint.basket()` | `basket` | `native_event` | Python package | pair/basket entry with frozen hedge-ratio units |
| `QuantBTEndpoint.arbitrage()` | `arbitrage` | `native_event` | Python package | package-style arbitrage specs and validation |
| `QuantBTEndpoint.options()` | `options` | `native_option` | Python | option contracts, multi-leg packages, and delta-hedged workflows |
| `QuantBTEndpoint.walk_forward()` | `walk_forward` | `auto` | Python orchestration; opt-in prepared Rust candidate scoring for a certified scalar matrix | folded parameter selection and OOS stitching |
| `QuantBTEndpoint.train_test_split()` | `walk_forward` | `auto` | Python orchestration; inherits eligible prepared Rust candidate scoring | single train/test holdout using the WFO scoring stack |
| `QuantBTEndpoint.portfolio()` | `portfolio` | `native_portfolio` | Numba | multi-symbol position matrix portfolio backtest |
| `QuantBTEndpoint.nautilus_validation()` | `nautilus_validation` | `nautilus` | NautilusTrader | optional third-party execution validation |

Runtime authority is workload-scoped. `quantbt-native` being installed does not
move generic portfolio, basket, arbitrage, options, callback, vectorized, or
the default Numba intrabar endpoint to Rust. The sole intrabar exception is the
explicit `intrabar_bracket_rust()` route described below. The current promotion
rules are documented in [`native/capabilities.md`](native/capabilities.md).

Manual construction is also supported:

```python
bt = QuantBTEndpoint(
    mode="single_signal",
    backend="native_event",
    sizing="signal_notional",
    initial_capital=100_000,
    leverage=3,
)
```

Use `backend="auto"` when service code wants QuantBT to choose the safest route:

- `%_equity` and `dca_ladder` route to legacy;
- `orders` and `basket` route to native event;
- `nautilus_validation` routes to Nautilus;
- other signal modes route to native vectorized.

All routes that execute through the legacy `BacktestEngine` (`pct_equity`,
`dca_ladder`, `backend="legacy"`, and `walk_forward` targeting those routes)
honor canonical one-way `fee_rate` and `slippage_bps` / `ExecutionConfig`
uniformly. When omitted, legacy defaults (`fee=0.0004` round-trip / `0.0002`
one-way, `slippage=0.0001` = 1 bps) remain unchanged. Passing conflicting
legacy and canonical cost arguments (`fee` vs `2 * fee_rate`, or `slippage`
vs `slippage_bps` / `ExecutionConfig.slippage_bps`) raises `ValueError`.

## Stable Event-Driven Facade

`QuantBTEndpoint.event_driven()` is the recommended public entry point for new
event-driven integrations. It keeps the common declaration small while leaving
the existing lifecycle engine, matching rules, accounting, and audit artifacts
unchanged underneath.

```python
from quantbt import QuantBTEndpoint, ChronologicalOHLCV1

# Use verified UTC opening times aligned with the close-labelled input.
clock = ChronologicalOHLCV1(tuple(map(int, opening_times.as_unit("ns").asi8)), "OLHC")
bt = QuantBTEndpoint.event_driven(
    input_mode="strategy",
    profile="research",
    backend="python",
    execution_contract=clock,
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0005,       # canonical one-way fee
    slippage_bps=2.0,
    use_funding=False,
)

result = bt.simulate(
    data=df,
    strategy=strategy,
    symbols=["BTCUSDT"],
)
bt.show_metrics()
```

The example uses V4 next-open execution with a modeled OLHC path.
Keep the verified opening times aligned to the close labels. You can also
pass this clock as `chronology=clock` to `event_driven_chronological()`.
For close ingress use the supported V5 clock. Omitting the clock on the
candle facade selects the RETIRED V2 compatibility default.
See [OHLCV execution](ohlcv_execution.md).

### Profiles

For explicit V4, audit uses single-pass matching with a native trace.
The table shows the base profile options before clock-specific overrides.
The profile is an explicit retention and execution policy. It does not change
fill or accounting semantics:

| Profile | Execution | Kernel | Result/report retention | Audit sink |
|---|---|---|---|---|
| `research` | `fast` | `single_pass` | `minimal` | `none` |
| `optimize` | `fast` | `single_pass` | `score` | `none` |
| `audit` | `audit` | `replay_certified` | `audit` | `memory` |

Use `research` for ordinary notebook/service runs, `optimize` for parameter
search, and `audit` when fills, order events, replay evidence, and detailed
accounting must be retained. `backend="auto"` follows the package release
policy. `backend="python"` selects the canonical portable implementation;
`backend="rust"` is an explicit capability-gated request for the optional
native wheel and never silently changes to Rust.

### Runtime limits and shadow evidence

Long-running services may pass one optional governance contract without
changing the endpoint shape:

```python
from quantbt import QuantBTEndpoint, RuntimeBudgetV1

bt = QuantBTEndpoint.event_driven(
    input_mode="orders",
    profile="audit",
    backend="auto",
    execution_contract=clock,
    runtime_budget=RuntimeBudgetV1(
        max_bars=100_000,
        max_commands=200_000,
        max_orders=100_000,
        max_fills=100_000,
        max_native_memory_bytes=512 * 1024 * 1024,
        max_wall_time_ms=60_000,
    ),
    shadow_evidence_dir="artifacts/native-shadow",
)
```

An exceeded enforceable limit raises `RuntimeBudgetError` with a stable code.
Reactive and prepared WFO runtimes expose cancellation/reset/close methods at
their advanced backend surfaces. Sampled shadow mismatches write an evidence
bundle and activate a backend-instance Rust kill switch. See
[Native runtime governance](native_runtime_governance.md).

### Input modes

`input_mode="strategy"` accepts a stateful callback object. The strategy owns
signal generation and look-ahead control; the engine owns market processing,
order lifecycle, fills, fees, slippage, margin, funding, and PnL.

```python
class MyStrategy:
    def initialize(self, context):
        return ()

    def on_bar_close(self, context):
        # Return OrderCommand objects for the next causal bar.
        return ()

    def finalize(self, context):
        return ()

bt = QuantBTEndpoint.event_driven_chronological(chronology=clock, profile="audit", backend="python")
result = bt.simulate(data=df, strategy=MyStrategy(), symbols=["BTCUSDT"])
```

`initialize` and `finalize` may return an empty tuple. A strategy may subclass
`NativeEventStrategyProtocol`, or simply satisfy the public structural
`NativeEventStrategy` protocol by duck typing. The optional
`native_context_requirements` declaration can reduce context materialization
for specialized optimization runs. Commands emitted at bar close are handled
according to the native-event lifecycle and do not become an implicit
same-bar fill.

`input_mode="orders"` is for an already-created execution tape. Use it when
the alpha or an upstream planner owns order generation but still needs the
native lifecycle to process placement, cancellation, replacement, OCO links,
trigger rules, fees, margin, and fills:

```python
bt = QuantBTEndpoint.event_driven(
    input_mode="orders",
    profile="audit",
    backend="python",
    execution_contract=clock,
    initial_capital=20_000,
)
result = bt.simulate(data=df, order_commands=commands, symbols=["BTCUSDT"])
fills = result.fills
events = result.metadata.get("order_events")
```

Legacy `OrderIntent` inputs remain supported through the existing
`QuantBTEndpoint.orders(...)` route. The new facade accepts the canonical
`OrderCommand` lifecycle tape and delegates to
`native_event_lifecycle(...)`; it does not introduce a second order engine.

### Advanced controls and compatibility

The facade owns the four low-level values in its selected profile. Passing a
conflicting `reactive_execution_mode`, `reactive_kernel_mode`, `report_level`,
or `audit_sink` raises a clear `ValueError` instead of silently overriding the
user's configuration. Use `native_event_strategy(...)` or
`native_event_lifecycle(...)` directly when an advanced, non-profile
combination is required. Existing endpoint constructors and notebook snippets
remain valid.

For the recommended stable path, users need only choose `input_mode`,
`profile`, and `backend`; account, instrument, quantity, and execution fields
remain available as normal shared endpoint parameters. See
[`execution_contracts.md`](execution_contracts.md) for exact fill policy and
[`release_packaging.md`](release_packaging.md) for backend capability and
wheel-release policy.

### Canonical Market And Instrument Preparation V2

Static multi-symbol command tapes can opt into the V1.1 prepared route. It
creates a single immutable canonical clock and a single immutable venue-rule
registry before execution. This prevents equal-length timestamp relabeling and
prevents individual workloads from resolving multiplier, leverage, or fee
rules differently.

```python
from quantbt import QuantBTEndpoint

market = QuantBTEndpoint.prepare_market(
    {"BTCUSDT": btc, "ETHUSDT": eth},
    calendar_policy="exact",
)
instruments = QuantBTEndpoint.prepare_instruments(
    symbols=market.symbols,
    contract_size=1.0,
    leverage={"BTCUSDT": 3.0, "ETHUSDT": 2.0},
    fee_rate=0.0005,
)
# RETIRED V2 clock for reproducing archived results only.
plan = QuantBTEndpoint.prepare_execution_plan(
    market=market,
    instruments=instruments,
    timing_contract="event_lifecycle_v2_next_bar_close",
)

bt = QuantBTEndpoint.event_driven(input_mode="orders", backend="auto")
result = bt.backtest(
    data=None,
    order_commands=commands,
    symbols=list(market.symbols),
    prepared_market=market,
    prepared_instruments=instruments,
)
```

`PreparedMarketHandleV2` is immutable and can be reused across static runs;
`close()`/`release()` invalidates it deliberately. A supplied V2 handle always
resolves `calendar_contract` to `exact_v2`. If supplied, `datetime_index` must
match the handle's calendar. The result records the calendar together with the requested
and resolved instrument constraints in result metadata. `union` and
`primary_clock` preserve missing raw OHLCV as missing and record observation,
stale, and tradability flags. Current static lowering accepts only an
all-observed, shared-funding-clock execution view and fails closed otherwise.

The V2 prepared route currently applies to explicit static command tapes and
the explicit bounded target/package helper routes. Stateful Python callbacks,
generic portfolio/arbitrage facades, and historical endpoint reproduction
remain on their existing contracts until their later V1.1 promotion gates.
See [Canonical Market And Calendar V2](contracts/v1_1_market_calendar_v2.md)
and [Instrument Registry V2](contracts/v1_1_instrument_registry_v2.md) for
the full policy and rounding rules.

### Event clock contracts

The RETIRED compatibility default is `event_lifecycle_v2_next_bar_close`. A market
order effective on bar `t` executes at `close[t]`. Execution and planning
requests for `event_lifecycle_v3_next_open`, its aliases `event_v3` and
`lifecycle_v3`, or numeric code `3` raise `EVENT_V3_RETIRED`. Historical
readers preserve the recorded contract identity and clock.

For supported chronological next-open execution, use
`event_lifecycle_v4_chronological` with a `ChronologicalOHLCV1` request.
Supply verified `opening_ns` aligned one-to-one with close-labeled bars and a
declared joint `OHLC` or `OLHC` path. QuantBT selects V4 only when requested.

For explicit tapes, a command timestamp denotes its effective execution bar.
Bar zero is the immutable initial snapshot and is reported as outside tape;
the final explicit bar remains executable. For reactive strategies, commands
emitted after observing close `t` are retimed to the next bar, while finalize
commands after the last bar are retained only as outside-tape audit intent.

### Fee tiers while a GTC order is working

For native order replay with an explicit `OrderExecutionFeeProfile`,
the current fill uses committed volume before that fill. Its unfilled
quantity uses the resulting volume tier when reserving cash for possible
future fills. For example, buying two lots at 100 in a single fill with
a minimum fee of 3 costs 203. If that fill changes the minimum to 1,
three remaining lots at 100 can require 303 in reserve. A later maker
rebate becomes spendable only after it posts.

A failed financial preview earns no volume and leaves depth available
for the next eligible order. Recheck available and reserved balances
when replaying older results that crossed a tier during a partial fill.
A schedule change must be both effective and available at execution.
See the [effective rule contract](upgrades/q121-08/effective-rule-contract.md#fees-and-committed-volume)
for account scope and the definition change policy.

For a resting `quote_fee_inclusive` buy on the depth route, a fill on
another symbol can change its affordable size if both share the same
account and quote currency. An increase puts the order behind existing
makers at its price. A print already qualified keeps its original size
allocation. See [maker priority](upgrades/q121-09/queue_latency_limits.md#maker-priority-across-fee-tiers)
when comparing fills across engine revisions.

### Spot sales after fees on the native order route

For a modeled spot sale with `reduce_only=True`, size the exit from
settled, spendable base. Include this order's own hold and exclude other
orders' holds. Base debt and positive fees in base reduce the amount
available to sell. For example, buying seven lots and paying one lot of
base leaves six. With another one-lot fee on sale, a single fill can
sell five. IOC can take that slice. FOK for six cannot. A sweep across
two prices can incur two minimum fees. A regular fixed sale still needs
enough funds for the split-fill reserve.

On a depth book, a standing reduction can grow after a sibling purchase,
even before the next snapshot. Growth loses time priority. Account for
the fee currency and use posted balances when reconciling fills. See
[queue and replay rules](upgrades/q121-09/queue_latency_limits.md#spot-inventory-and-queue-size).

When two symbols share a base wallet, canceling or reducing a working
order can make more units eligible for sale on the other symbol. A GTD
expiry can do the same. Use the exchange effect time for matching and
the report receipt time for a strategy decision. A larger maker estimate
joins the tail even when the only change was a released hold. See
[reserve changes and FIFO](upgrades/q121-09/queue_latency_limits.md#reserve-changes-without-a-fill).

For simultaneous IOC and FOK attempts on different symbols, a temporary
hold alone leaves the standing spot seller's priority intact. Compare
fills by account and order even when total NAV matches. See the
[two-symbol example](upgrades/q121-09/queue_latency_limits.md#simultaneous-orders-against-one-wallet).

If a trade arrives late while another instrument holds inventory, inspect
the amount available at the matching step. A partial maker fill may
leave working lots even when free inventory is momentarily zero. Follow
the [print and hold example](upgrades/q121-09/queue_latency_limits.md#late-print-during-an-immediate-hold)
to reconcile the next fill and any intervening amendment.

A posted spot rebate in base can fund a later reduce-only maker fill.
Count the next minimum fee and liabilities before treating a remaining
lot as executable. Shared turnover can change the fee even if the sale
itself has no fills yet. See [base rebates and the next sale](upgrades/q121-09/queue_latency_limits.md#base-rebates-and-the-next-spot-sale).

For working native spot reductions, recheck the actual hold after
interest accrues or a payable changes. Repaying debt reduces both the
available balance and the liability. Compare the exchange effect
and the client receipt separately. See [liabilities between spot fills](upgrades/q121-09/queue_latency_limits.md#liabilities-between-spot-fills).

For spot reductions sharing one base wallet across two quote currencies,
subtract both outstanding base liabilities and other orders' holds.
Borrowing alone cannot expand the combined sale. Reconcile fills and
fees in each quote wallet before converting to NAV. See the
[two-book example](upgrades/q121-09/queue_latency_limits.md#one-base-wallet-and-two-quote-currencies).

On the native spot order route, check whether another market spends
the asset you plan to sell. For example, a working ETH/BTC bid
reserves BTC that a BTC/USDT sale cannot use. Reconcile the exchange
balance after settlement and the later client receipt separately.
See [one asset used as both base and quote](upgrades/q121-09/queue_latency_limits.md#one-asset-used-as-both-base-and-quote).

When multiple markets charge the same fee token, size orders against
its unreserved units. Count a maker rebate only once the fill posts.
For funding and its corrections, inspect the settlement wallet and
every fee currency. See [shared fee collateral](upgrades/q121-09/queue_latency_limits.md#shared-fee-currency-across-spot-books).

For orders outstanding during a lock or transfer, track the source,
in-transit claim and destination separately. Check eligible size at
exchange availability and strategy visibility at client receipt.
Reconcile opposing transfers by request ID before aggregating wallets.
See [working orders during locks and transfers](upgrades/q121-09/queue_latency_limits.md#working-orders-during-locks-and-transfers)
and [same-time credits and retries](upgrades/q121-09/queue_latency_limits.md#opposing-transfers-and-retries).

For a spot bid with a fee-inclusive quote budget, positive working
demand can buy zero lots after a partial fill. Check the actual hold
before reusing cash. See [how to amend or cancel that remainder](upgrades/q121-09/queue_latency_limits.md#fee-inclusive-spot-bids-after-partial-fills).

### Optional BAR1M execution for higher-timeframe signals

Use `event_driven(input_mode="strategy", backend="rust", profile="audit",
accounting_backend="native_currency_v1")` with `Bar1MCloseInputsV1` in
`simulate(market_inputs=...)` when limit orders, amendments or supported
protective exits are sensitive to prices between parent closes. Supply an
audited financial request, qualified parent data and a separate trade-minute
source. The actor can read the parent close at its receipt clock. The chosen
BAR1M profile governs matching clocks, shared participation and the time at
which the actor can see the fill. Use `Bar1MCloseStreamV1` to continue a
registered plan and restore its checkpoint.

See [when to use BAR1M and which profiles to select](ohlcv_execution.md#when-to-use-bar1m)
and [the public request example](ohlcv_execution.md#modeled-bar1m-cash-spot-close).

### Static command-tape Rust ABI

When an explicit `OrderCommand` tape resolves to the Rust backend, the public
default is the typed static ABI `0.5`. It makes one whole-run native call and
adapts the resulting typed `NativeResultV2` only after Rust accounting is
complete. Existing report helpers still work because the cold adapter produces
the normal `BacktestResultV2` surface.

```python
bt = QuantBTEndpoint.event_driven(
    input_mode="orders",
    profile="audit",
    backend="rust",
    native_static_abi="0.5",  # default
    execution_contract="event_lifecycle_v2_next_bar_close",  # RETIRED reproduction only
    initial_capital=20_000,
)
result = bt.simulate(data=df, order_commands=commands, symbols=["BTCUSDT"])
```

`native_static_abi="0.4_compat"` is retained solely as an explicit rollback
or comparison route. It is never selected automatically. For a prepared
low-retention score path, call `NativeEventBackend.run_compiled_tape_score(...)`.
V2's declared close clock can use the close array. The supported V4 scalar
route separately requires its typed chronology, explicit opens and a correctly
bound prepared tape. Inspect `result.metadata["native_static_abi_resolved"]` and
`result.metadata["native_result_v2"]` rather than inferring the route from a
successful `_quantbt_native` import.

With `profile="audit"`, inspect:

```python
phase_trace = result.metadata["event_phase_trace_v1"]
outcomes = result.metadata["command_outcome_report_v1"]
lifecycle = result.metadata["lifecycle_event_report_v1"]
fill_policy = result.metadata.get("fill_policy_diagnostics")  # Python oracle
rust_fill_reasons = result.metadata["fills_report"]  # reason/ambiguity codes
```

These typed artifacts coexist with legacy `command_report` and `order_events`
so existing services continue to run. See
[`contracts/contract_registry.md`](contracts/contract_registry.md) for the
versioned clock, fill, gap, ambiguity, and lifecycle definitions.

`native_vectorized` is explicitly the `close_target_v2` execution contract:
signals are interpreted as target exposure at the same bar close, with no
engine-owned intrabar SL/TP/trailing path. Results include contract metadata
such as `engine_id`, `signal_phase`, `fill_phase`, `intrabar_exit_model`,
`kernel_version`, and `data_signature`. If a close-target run receives columns
that look like intrabar execution artifacts (`exit_price`, `stop_loss`,
`take_profit`, `trailing`, etc.), QuantBT marks the run as uncertified for those
intrabar semantics instead of silently implying correctness.

### Explicit Rust Direct Targets

For a target matrix that is already known at each close, the advanced
`NativeVectorizedBackend` surface can use the separate Rust direct-target
contract. This is explicit by design; ordinary endpoint defaults and
`target_runtime="auto"` keep their historical Numba route.

```python
from quantbt.backends import NativeVectorizedBackend, NativeVectorizedConfig
from quantbt.core.schema import AccountConfig, ExecutionConfig

backend = NativeVectorizedBackend(
    NativeVectorizedConfig(
        account=AccountConfig(initial_capital=20_000, leverage=3),
        execution=ExecutionConfig(slippage_bps=2.0),
        fee_rate=0.0005,             # canonical one-way fee
        target_runtime="rust",       # explicit, fail-closed native request
    )
)

result = backend.run_target_weights(
    datetime_index=df.index,
    target_weights={"ETHUSDT": weights},
    closes={"ETHUSDT": df["close"]},
    highs={"ETHUSDT": df["high"]},
    lows={"ETHUSDT": df["low"]},
    symbols=["ETHUSDT"],
)
```

Available direct-target methods are `run_target_units`,
`run_target_notionals`, `run_target_weights`,
`run_equity_fraction_targets`, and `run_static_dca_schedule`. They all use
the same-close `close_target_v2_same_close` contract and reject a requested
next-open/next-close target clock. `run_static_dca_schedule` accepts only a
fully predeclared absolute target schedule; dynamic grid/DCA stays on
event-driven execution. See
[V1.1 Direct Target Execution Clock](contracts/v1_1_target_execution_clock.md)
for formulas, timing, rounding, rejection, and profile semantics.

`intrabar_bracket` is the Phase 31C fast Numba implementation of
`intrabar_bracket_v1`; `intrabar_bracket_reference` is the readable Python
oracle for the same semantics. Both use strict market tape validation. They
model: signal at bar close, entry at next bar open, gap-aware stop-loss,
limit-style take-profit, same-bar SL/TP ambiguity, trailing-stop updates that
only become effective on the next bar, technical exits, reversals as two
fee/slippage legs, initial-margin rejection, simple single-symbol liquidation,
and optional final close.

Session-aware intrabar execution is opt-in on the reference route:
`QuantBTEndpoint.intrabar_bracket_reference(session_policy=...)` plus
`backtest(..., session_tape=...)`. It supports entry windows, per-session entry
quota, flat-only/no-reversal, force-flat at open, stale-signal cancellation, and
protective-exit re-entry suppression. Phase 31I adds the matching fast Numba
route on `QuantBTEndpoint.intrabar_bracket(session_policy=...)`; the non-session
kernel remains a separate path and is selected when no session policy is
supplied.

For the full contract taxonomy and certification workflow, read
[`execution_contracts.md`](execution_contracts.md),
[`fast_intrabar.md`](fast_intrabar.md), and
[`alpha_certification.md`](alpha_certification.md).

## Nautilus Support Matrix

Use unit contracts on the Nautilus signal, orders, DCA, bracket, portfolio,
basket and basis/stat-arb adapters, including supported Candle routes.
A non-unit multiplier for a traded symbol in either the request or the
instrument declaration raises an error before matching. Fractional quantities
use the lot step. A multiplier changes PnL and cannot substitute for a lot step.
These routes do not guarantee forced liquidation.
Do not use their returns to certify a leveraged account. See the
[profile checks](upgrades/p0/other.md) and verify the native account separately.

Services can inspect current Nautilus adapter coverage before constructing a
run:

```python
matrix = QuantBTEndpoint.nautilus_support_matrix()
```

Current executable routes:

| Route | Status | Endpoint | Scope |
|---|---|---|---|
| Signal series | supported | `QuantBTEndpoint.nautilus_validation(...)` | single-symbol target signal replay |
| Explicit orders | supported | `QuantBTEndpoint.orders(backend="nautilus", ...)` | single-symbol `OrderIntent` replay |
| Parity audit | supported | `build_native_nautilus_parity_report(...)` | native-vs-Nautilus order/fill/equity comparison |
| DCA/grid validation | experimental | `QuantBTEndpoint.nautilus_dca_grid(...)` | base order, safety limits, TP/SL package compiled to explicit orders |
| Bracket/OCO | experimental | `QuantBTEndpoint.nautilus_bracket_orders(...)` | entry plus linked stop-loss/take-profit exits |
| Arbitrage packages | experimental | `QuantBTEndpoint.arbitrage(..., backend="nautilus")` | selected basis/stat-arb package validation |
| Basket/pair packages | experimental | `QuantBTEndpoint.basket(backend="nautilus", ...)` | frozen hedge-ratio multi-leg packages |
| Multi-symbol portfolio packages | experimental | `QuantBTEndpoint.portfolio(backend="nautilus", ...)` | position matrix transitions in one Nautilus venue/account |

Experimental Nautilus routes are intended for controlled validation and audit,
not broad optimizer sweeps.

Explicit Nautilus orders and the structured bracket/DCA routes use the native
instrument grid. Custom lot, minimum quantity and minimum notional rules
fail with `NAUTILUS_EXPLICIT_QUANTITY_CONSTRAINTS_UNSUPPORTED`. A funding
request that requires postings fails before matching. Close-bar results
record the applied no-funding policy in `run_config`. The Nautilus signal
route also refuses nonzero configured funding or funding fields in market
data when funding is enabled. Use a funding-capable route for those inputs.

## Shared Configuration

Factories expose common account and execution fields, but their effective
support is domain-specific. See the
[ACC-01 configuration matrix and migration guide](portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md)
for applied settings, inactive defaults, explicit errors and the final sibling
admission controls. Options use their own wallet, execution and margin authorities.

```python
bt = QuantBTEndpoint.signal_notional(
    initial_capital=100_000,       # equity / initial margin
    leverage=5,                    # buying power = equity * leverage
    maintenance_ratio=0.005,
    alloc_per_trade=10_000,        # notional for notional modes
    fee_rate=0.0002,               # canonical one-way fee (preferred over legacy fee=0.0004)
    slippage_bps=1.0,              # canonical bps (do not combine with legacy slippage=)
    use_funding=False,
    funding_rate=0.0001,
    contract_size=1.0,             # PnL/notional multiplier, not lot size
    qty_step=0.001,                # exchange quantity increment
    min_qty=0.001,
    min_notional=10.0,
    use_pyramiding=True,
)
```

Important conventions:

- `initial_capital` is account equity / initial margin;
- buying power is `initial_capital * leverage` for common leverage only;
  heterogeneous leverage has no allocation-independent scalar capacity
  (`initial_buying_power=None`); use per-symbol leverage and actual margin;
- `alloc_per_trade` is not multiplied by leverage by the endpoint;
- legacy `fee` is round-trip and is converted to canonical one-way fee at the
  compatibility boundary;
- `fee_rate` is canonical one-way everywhere. If both are present,
  explicit `fee_rate` is the source of truth for native endpoints;
- legacy `slippage` is a decimal fraction, e.g. `0.0001` for 1 bp;
- V2 `slippage_bps` is basis points, e.g. `1.0` for 1 bp;
- native endpoints that do not convert legacy `slippage` (`signal_notional`,
  `orders`, `basket`, `arbitrage`, `options`, and native `walk_forward`)
  emit a `UserWarning` when a nonzero legacy `slippage` is supplied and do
  not apply it — pass `slippage_bps` or `ExecutionConfig(slippage_bps=...)`
  instead. Passing both `slippage` and `slippage_bps` raises `ValueError`.
- `options`, `fill_replay` and Nautilus routes take their prices from the option
  chain, the supplied fills or the Nautilus matcher. They apply neither
  spelling: `options` refuses `slippage_bps`, the other two emit a `UserWarning`
  and report an applied `slippage_bps` of 0 in `metadata["run_config"]`.
- exchange quantity constraints are shared across native legacy, native
  vectorized, native event/order, native portfolio, and Nautilus validation
  routes. Use `qty_step` or `lot_size` for the venue step, `slot_size` as a
  compatibility alias, and `min_qty`/`min_notional` for exchange minima.
  QuantBT rounds target/order quantity down conservatively. `contract_size`
  remains the contract multiplier.

## Data Contract

Single-symbol endpoints accept one pandas DataFrame:

```python
df.index                 # DatetimeIndex preferred
df["open"]               # optional, falls back to close
df["high"]               # recommended, required for intrabar logic quality
df["low"]                # recommended, required for intrabar logic quality
df["close"]              # required
df["volume"]             # optional, defaults to 0
df["pos_weight"]         # optional signal column
```

The endpoint normalizes common title-case columns:

```text
Open -> open
High -> high
Low -> low
Close -> close
Volume -> volume
Date/Datetime/Timestamp -> timestamp
```

When a bar has both a timestamp index and a timestamp column, they
must identify the same instant on each row. This also applies to V4/V5,
the Nautilus adapter and canonical market preparation. A timestamp column
can bind observations that have a positional row index. Equivalent ISO
timestamps with different offsets or fractional precision bind to the
same UTC clock on the compatibility routes.

Signal can be supplied as a series:

```python
bt.backtest(data=df, signal=df["pos_weight"])
```

Or by column name:

```python
bt.backtest(data=df, signal_col="pos_weight")
```

Multi-symbol endpoints accept either:

```python
data = {
    "BTCUSDT": btc_df,
    "ETHUSDT": eth_df,
}
```

Or explicit maps:

```python
closes = {"BTCUSDT": btc_close, "ETHUSDT": eth_close}
highs = {"BTCUSDT": btc_high, "ETHUSDT": eth_high}
lows = {"BTCUSDT": btc_low, "ETHUSDT": eth_low}
```

Time indexes are normalized to UTC. Compatibility routes keep each OHLCV
row bound to its timestamp when sorting. An explicit `datetime_index`
must agree with the time labels already carried by the frame.
A frame can carry one timestamp column, using `timestamp`, `datetime`,
or `date` regardless of case. Competing columns are rejected. Separate
price and target series normalize their labeled clocks before alignment.

When a route carries a sparse signal, target, or hedge ratio forward, it
uses the latest observation at or before the eligible timestamp. This
also applies when the same observations arrive in descending row order.
Supply availability-based timestamps for inputs learned after their
economic period and choose the execution contract for the actual decision
clock. [Execution validation](execution_validation.md#check-the-clocks-and-path).

## Helper Methods

Report-only additions are opt-in: `bt.full_report(reporting=request)`,
`bt.show_metrics(reporting=request)` and `bt.quick_plot(reporting=request)`
accept a lazy-exported `ReportingRequest` with a `ReportingContractV1`. The
same keywords are available on completed result helpers. Without the keyword,
the legacy output, automatic scope and scientific/WFO behavior below stay
unchanged. New output separates account-period, recorded execution,
closed-trade and closed-action populations; absent ledger attribution is N/A,
not a guessed zero count. Exact scoped baseline/currency/frequency and episode
clock are declared in the request. Read [Reporting V1](metrics/PUBLIC_REPORTING.md)
for a complete example, validity policies, raw-coverage matrix and migration.

```python
result = bt.backtest(...)
result = bt.simulate(...)

rpt = bt.full_report(trading_days=365, scope="auto")
rpt = bt.show_metrics(trading_days=365, scope="auto")

bt.quick_plot(theme="dark", figsize=(14, 6), scope="auto")
bt.tearsheet(theme="dark", scope="auto")

bt.latest_orders
bt.fills
bt.order_report
bt.fills_report

bt.export_orders("orders.csv")
bt.export_fills("fills.csv")
```

`show_metrics()` prints a stable legacy-style text report and returns the same
dictionary as `full_report()`:

`scope="auto"` reports the natural tested window for endpoint and result helper
methods. Normal endpoints use the full result; `walk_forward()` and
`train_test_split()` report/plot OOS-test bars only so CAGR, Sharpe, Sortino,
and Calmar are annualized on the period actually traded. Pass `scope="full"` to
audit the complete stitched timeline with flat train bars included.

```text
  Initial Capital   $        20,000
  Final Equity      $    106,884.96
  Total Return            +434.42%
  CAGR                     +33.54%
  Sharpe Ratio               1.981
  Sortino Ratio              0.875
  Calmar Ratio               2.885
  Omega Ratio                2.190
  Max Drawdown              11.63%
  Avg Drawdown               2.91%
  Max DD Duration           308 days
  Profit Factor              2.190
  Long Hit Rate             48.71%
  Short Hit Rate            49.75%
  Avg Win                  +1.444%
  Avg Loss                 -1.273%
```

The latest result object also exposes the same convenience methods:

```python
result.full_report(scope="auto")
result.show_metrics(scope="auto")
result.quick_plot(scope="auto")
result.tearsheet()
```

Use `backtest()` for signal/portfolio research. Use `simulate()` when the input
is closer to an execution simulation, such as orders, baskets, or Nautilus
validation. Internally both methods use the same router.

## `%_equity` Single Signal

Use this for legacy strategies where the signal is a direction/weight and the
entry notional should be recomputed from live equity when the signal changes.

```python
bt = QuantBTEndpoint.pct_equity(
    initial_capital=20_000,
    leverage=5,
    maintenance_ratio=0.005,
    contract_size=1.0,
    use_funding=True,
    funding_rate=0.0001,
    alloc_per_trade=0.5,       # 50% of current equity in legacy %_equity
    fee=0.0004,                # round-trip, legacy convention
    slippage=0.0001,
    use_pyramiding=False,
)

result = bt.backtest(
    data=df_result,
    signal_col="pos_weight",
)

bt.show_metrics()
```

Input requirement:

- `data`: one OHLCV DataFrame;
- `signal` or `signal_col`: numeric series such as `1.0`, `-0.5`, `0.0`;
- `high` and `low`: strongly recommended for liquidation checks.

Routing:

- backend: `legacy`;
- engine: `BacktestEngine`;
- sizing: `%_equity`.

Use `fee_rate` for a one-way fee or `fee` for the legacy round-trip fee.
When supplied together they must represent the same cost. For slippage,
choose `slippage_bps` or the legacy fractional `slippage`. An explicit
`slippage_bps=0` disables slippage. Omitting both costs keeps the legacy fee
and slippage defaults.

## Signal Notional, Vectorized

Use this for fast research when each signal value maps to structural notional
exposure and units should stay fixed until the next signal transition.

```python
bt = QuantBTEndpoint.signal_notional(
    backend="native_vectorized",
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=False,
)

result = bt.backtest(
    data=df,
    signal_col="pos_weight",
    symbols=["ETHUSDT"],
)
```

Input requirement:

- `data`: one OHLCV DataFrame;
- `signal` or `signal_col`: target signal series;
- `symbols`: optional single-symbol list, defaults to `["DEFAULT"]`.

Routing:

- backend: `native_vectorized`;
- engine: `BacktestEngineV2`;
- fastest path for large alpha sweeps.

## Signal Notional, Native Event

Use this when you want the same signal contract as vectorized mode, but also
want generated market rebalance orders and fill records.

```python
bt = QuantBTEndpoint.signal_notional(
    backend="native_event",
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=False,
)

result = bt.simulate(
    data=df,
    signal=df["pos_weight"],
    symbols=["ETHUSDT"],
)

fills = bt.fills
orders = bt.order_report
```

Input requirement is the same as vectorized signal-notional.

Routing:

- backend: `native_event`;
- generated market orders are emitted on signal transitions;
- `bt.fills` and `bt.order_report` are available.
- `result.fills` and `result.metadata["order_report"]` are also normalized by
  the endpoint for notebook compatibility.

For plain market rebalance signals, native vectorized and native event should
match equity closely. Use event mode when fill-level diagnostics matter.

## Intrabar Bracket, Fast And Reference

Use this for execution-certified alpha logic that depends on SL/TP/trailing
behavior inside the bar. `intrabar_bracket(...)` is the Phase 31C fast Numba
kernel. `intrabar_bracket_reference(...)` keeps the readable Phase 31B Python
oracle for debugging and parity checks.

```python
bt = QuantBTEndpoint.intrabar_bracket(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,     # one-way fee
    slippage_bps=1.0,    # source of truth for intrabar slippage
    tick_size=0.01,      # optional conservative price quantization
    use_funding=False,
    close_on_last_bar=True,
    report_level="standard",
)

result = bt.backtest(
    data=df,
    signal_col="entry_signal",       # signed qty: +1.0 long, -1.0 short, 0 no new entry
    symbols=["ETHUSDT"],
    intent_cols={
        "stop_value": "sl_pct",
        "take_profit_value": "tp_pct",
        "trailing_value": "trail_pct",
        "exit_long": "exit_long",
        "exit_short": "exit_short",
    },
)

bt.show_metrics()
fills = bt.fills_report
```

Input contract:

- `data`: strict single-symbol OHLCV DataFrame with timezone-aware
  `DatetimeIndex` or timestamp column;
- required market columns: `open`, `high`, `low`, `close`;
- no sorting, deduplication, forward-fill, or high/low fallback is performed;
- `signal` or `signal_col`: compact signed entry size, where the sign is side
  and absolute value is quantity;
- optional `intent_cols`: map strategy column names into `stop_value`,
  `take_profit_value`, `trailing_value`, `exit_long`, and `exit_short`;
- legacy `technical_exit` is still accepted and maps to both long/short exits,
  but new alphas should use side-specific exits;
- intrabar slippage uses `slippage_bps`; legacy `slippage` is converted with a
  deprecation warning, and passing both raises;
- `tick_size` is optional and quantizes entry, stop, take-profit, and trailing
  prices conservatively;
- default `level_mode="percent_distance"` interprets `0.05` as 5 percent from
  fill price. Use `level_mode="price_distance"` or `"absolute_price"` when
  supplying distance/level values in price units.

Execution contract:

- signal at close of bar `t`;
- entry/technical exit/reversal at open of bar `t + 1`;
- stop gaps fill at the open when the open is worse than trigger;
- take-profit is limit-conservative by default;
- same-bar SL/TP conflict is flagged and resolved conservatively;
- trailing stop is updated after the bar close and only applies from the next
  bar;
- reversal pays two legs: close old position and open new position;
- result metadata contains `validation_certificate`, `data_signature`,
  `execution_contract`, `fills_report`, `kernel_version`, and report-level
  details.

Report levels:

- `minimal`: optimizer/WFO path. Keeps equity, position, fees/funding, counters,
  and event flags; no fill ledger materialization.
- `standard`: default notebook/service path. Adds diagnostics such as active
  stop/TP and margin series; still no fill DataFrame.
- `audit`: runs a deterministic second pass, allocates sparse fill arrays sized
  exactly to real `fill_count`, materializes `result.fills` and
  `bt.fills_report`, and asserts parity against pass 1.

### Explicit Rust Intrabar Authority

`intrabar_bracket_rust(...)` is an explicit, whole-tape Rust implementation of
the same bounded `intrabar_bracket_v1` contract. It is not selected by
`backend="auto"`, and it does not replace the Numba endpoint. Use it only with
a matching `quantbt-native` build and exactly one strict OHLC symbol.

```python
bt = QuantBTEndpoint.intrabar_bracket_rust(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=True,
    close_on_last_bar=True,
    report_level="audit",
)

result = bt.backtest(
    data=df,
    signal_col="entry_signal",
    symbols=["ETHUSDT"],
    intent_cols={
        "stop_value": "sl_pct",
        "take_profit_value": "tp_pct",
        "trailing_value": "trail_pct",
        "exit_long": "exit_long",
        "exit_short": "exit_short",
    },
)
fills = bt.fills_report
```

Rust owns the complete market, intent, bracket, funding, margin, liquidation,
and bounded-audit state machine in one Python-to-Rust call. The cold adapter
then turns typed SoA buffers into the normal `BacktestResultV2` interface, so
`show_metrics()`, plots, and reports remain available. `minimal`, `standard`,
and `audit` are public report levels; native `score` is intentionally a
low-level scalar primitive and cannot create a `BacktestResultV2`.

`fills_report` adds `ambiguity_flag` and `same_bar_policy_id` to ordinary fill
fields. Rust supports conservative, stop-first, TP-first, OHLC-path, and
OLHC-path ambiguity resolution. `reject_ambiguous` and
`lower_timeframe_required` fail closed on this route; use
`intrabar_bracket_reference()` to inspect a diagnostic rejection or provide a
smaller-timeframe tape. See the source-of-truth
[`intrabar_contract_v1.json`](../contracts/intrabar_contract_v1.json) for the
declared ordering and non-claims. The existing Numba endpoint remains the
version-pinned rollback comparator for at least one stable release.

Use the reference endpoint for differential debugging:

```python
ref = QuantBTEndpoint.intrabar_bracket_reference(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=False,
)

ref_result = ref.backtest(
    data=df,
    signal_col="entry_signal",
    symbols=["ETHUSDT"],
    intent_cols={"stop_value": "sl_pct", "take_profit_value": "tp_pct"},
)
```

Prepared runner for optimizers:

```python
bt = QuantBTEndpoint.intrabar_bracket(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=False,
    report_level="minimal",
)

runner = bt.prepare_intrabar(data=df, symbols=["ETHUSDT"])
intent = alpha.generate(runner.market, params)
result = runner.run(intent, report_level="minimal")
audit = runner.run(intent, report_level="audit")
```

The same `prepare_intrabar(...).run(...)` surface works with
`intrabar_bracket_rust()` and reuses the immutable native market handle. Its
public runs still use `minimal`, `standard`, or `audit`; direct scalar scoring
is deliberately not exposed through the report-oriented runner.

For the Rust route, preparation avoids repeating immutable OHLCV/funding
fingerprinting across candidate runs while still validating every fresh intent.
The runner never treats a mutable intent as a reusable cache entry. This is an
opt-in service/optimizer benefit; normal `backtest(...)` remains fully
content-addressed and neither `intrabar_bracket()` nor `backend="auto"` changes
runtime because a native wheel is installed.

Funding for intrabar routes is event-causal only when the funding timestamp
matches an exact market bar timestamp. Mid-bar funding events are rejected and
require a smaller timeframe. Use `use_funding=False` when no funding is part of
the test, pass an aligned funding Series with non-zero values only on funding
bars, or pass exact-boundary `funding_event_timestamps` plus
`funding_event_rates` to `backtest(...)` / `prepare_intrabar(...)`.

Also declare the bar timestamp convention when funding is enabled:
`bar_timestamp_semantics="close"` is the default and applies funding after the
bar's intrabar path on the remaining close position. Use
`bar_timestamp_semantics="open"` for bar-open timestamped crypto feeds; funding
then applies before pending exit/entry orders at `open[t]`.

Custom execution contracts can be passed directly and are preserved in
metadata:

```python
from quantbt import ExecutionContract, IntrabarSameBarPolicy

contract = ExecutionContract.intrabar_bracket(
    same_bar_policy=IntrabarSameBarPolicy.TP_FIRST,
    close_on_last_bar=False,
)

bt = QuantBTEndpoint.intrabar_bracket(execution_contract=contract)
```

Unsupported contract fields raise `NotImplementedError`; they are not silently
reset to defaults.

## Fill Replay

Use this when an old alpha already emitted explicit fills and QuantBT should
only validate/account them. This route certifies accounting, not fill
generation.

```python
bt = QuantBTEndpoint.fill_replay(
    initial_capital=20_000,
    leverage=5,
    contract_size=1.0,
)

result = bt.backtest(
    data=df,
    symbols=["ETHUSDT"],
    fill_replay=fills_df,
)
```

`fills_df` must be sorted by `bar_index`, then `sequence`, and contain:

```text
bar_index
side       # +1 buy, -1 sell
qty
price
```

This route is Level 1 certification by design: QuantBT certifies accounting from
the supplied fills, while the alpha or external system remains responsible for
causal fill generation.

### Rust Linear Accounting V2

The default remains `accounting_backend="numba_v1"` for exact backward
compatibility with historical single-symbol replay. Request `"rust_v2"`
explicitly when the supplied tape needs shared gross-cross accounting,
multi-symbol positions, scheduled funding, deterministic post-cost margin
rejection, executable liquidation close fills, and a `canonical-trace-v2`
audit artifact.

```python
bt = QuantBTEndpoint.fill_replay(
    accounting_backend="rust_v2",
    initial_capital=20_000,
    leverage=5,
    maintenance_ratio=0.005,
    contract_size={"BTCUSDT": 1.0, "ETHUSDT": 1.0},
    funding_phase="after_fills_at_close",
    liquidation_fee_rate=0.0005,
    report_level="audit",
)

result = bt.backtest(
    data={"BTCUSDT": btc_ohlcv, "ETHUSDT": eth_ohlcv},
    symbols=["BTCUSDT", "ETHUSDT"],
    fill_replay=fills_df,
    funding_replay=funding_df,
)
trace = result.metadata["canonical_trace_v2"]
```

V2 fill rows are already committed candidates and must be strictly sorted by
`bar_index`, then `sequence`. They carry `event_id`, `symbol`, `signed_qty`,
`price`, and explicit one-way `fee`; funding rows separately carry `event_id`,
`symbol`, and `rate`. Empty DataFrames are valid zero-event tapes. V2 accepts
only close-timestamp OHLC bars and fails instead of shifting a bar-open funding
event. `funding_phase` is either `before_fills_at_close` or
`after_fills_at_close`, recorded together with the resolved
`execution_contract_id="fill_replay_v2"` in result metadata.

For reusable typed tapes rather than DataFrames, import
`FillReplayTapeV2` and `FundingReplayTapeV2` directly from `quantbt`. Use
integer columns or canonical decimal text for large event IDs and sequences.
Tapes produced by `from_frame` bind the declared symbol universe. The
endpoint preserves instrument identity when the same symbols are reordered
and rejects an incompatible universe for a nonempty bound tape. Low-level
typed array constructors without a symbol axis use positional codes.
With a matching native companion, audit results include
`fill_replay_event_receipts_v1`, which joins each supplied fill or funding
decision to the canonical trace using its exact input identity.
`fills_report` and `funding_report` expose the normalized input tapes.

This is an A2 accounting certificate, not a matching engine: inverse/quanto,
multi-currency, venue portfolio margin, queue/depth, order lifecycle, and fill
generation remain outside the route. A missing or outdated `quantbt-native`
wheel makes an explicit V2 request fail clearly; it never drops to V1 or a
different Python accounting path. Read [Linear Accounting And FillReplay
V2](contracts/v1_1_linear_accounting_fill_replay_v2.md) for the exact state,
funding, liquidation, and trace contract.

## Alpha Execution Audit

Use the scanner before migrating old alpha directories:

```bash
PYTHONPATH=/root/bobby/pool_alpha \
python3 quantbt/tools/audit_alpha_execution_contracts.py \
  /root/bobby/pool_alpha/alphas_storage/TA \
  --json-out /tmp/alpha_contracts.json \
  --md-out /tmp/alpha_contracts.md
```

Or from Python:

```python
from quantbt import (
    scan_alpha_directory,
    build_alpha_certification_report,
    alpha_report_markdown,
)

items = scan_alpha_directory("/root/bobby/pool_alpha/alphas_storage/TA")
report = build_alpha_certification_report(items)
print(alpha_report_markdown(report))
```

Certification levels:

| Level | Meaning |
|---:|---|
| 0 | legacy or unspecified execution contract |
| 1 | explicit-fill accounting replay |
| 2 | engine-causal QuantBT execution |
| 3 | native cross-backend parity |
| 4 | external validation, usually Nautilus/lower-timeframe route |

Optional columns:

```text
sequence
fee
reason
```

If `fee` is omitted, `fee_rate` is used to compute one-way fees from notional.
Result metadata declares:

```text
accounting_certified = true
execution_generation_certified = false
```

## DCA / Grid Ladder

Use this when `signal` is a structural ladder level, not a dynamic position
weight.

```python
bt = QuantBTEndpoint.dca_ladder(
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=1_000,
    fee=0.0004,
    slippage=0.0001,
    use_funding=False,
    dca_step_pct=0.01,
    dca_step_scale=1.2,
    dca_volume_scale=1.5,
    dca_max_safety_orders=5,
    dca_take_profit_pct=0.006,
    dca_allow_same_bar_exit=False,
)

result = bt.backtest(
    data=df,
    signal_col="grid_level",
)
```

Signal meaning:

- `0`: flat;
- `1`: base order active;
- `2`: base plus first safety order allowed;
- `3`: base plus second safety order allowed;
- `6`: base plus five safety orders allowed;
- negative levels model short ladders.

Input requirement:

- `data`: one OHLCV DataFrame;
- `signal` or `signal_col`: integer-like structural levels;
- real `high` and `low` are required for correct limit-touch simulation.

Execution logic:

- base order and signal exit execute at Close, after the preceding range;
- safety orders use the level in force before the bar. A new cap takes effect
  after the Close that receives it;
- each safety order fills at its trigger/grid price if `high/low` touches it;
- standing TP and safety orders retain the unordered range policy. Enable
  `dca_allow_same_bar_exit` to permit TP after a standing safety fill;
- admission of a new base includes fees and requires post-cost equity above
  maintenance. Historical reports retain the original DCA contract ID.

Routing:

- backend: `legacy`;
- engine: `BacktestEngine`;
- sizing: `dca_ladder`.

Optional Nautilus structured DCA/grid validation:

```python
from quantbt import DcaGridSpec, OrderSide, QuantBTEndpoint
from quantbt.adapters.nautilus import NautilusBackendConfig

symbol = "ETHUSDT-PERP.BINANCE"

bt = QuantBTEndpoint.nautilus_dca_grid(
    spec=DcaGridSpec(
        symbol=symbol,
        entry_timestamp=df.index[10],
        exit_timestamp=df.index[11],  # often next bar for bar-based contingent exits
        side=OrderSide.BUY,
        base_notional=1_000,
        safety_notional=500,
        safety_order_count=2,
        step_pct=0.01,
        step_scale=1.2,
        volume_scale=1.5,
        take_profit_pct=0.01,
        stop_loss_pct=0.05,
    ),
    initial_capital=20_000,
    use_funding=False,
    nautilus_config=NautilusBackendConfig(
        instrument_id=symbol,
        timeframe="1h",
        starting_balance=20_000,
        bypass_risk=True,
    ),
)

result = bt.simulate(data=df)
result.metadata["package_order_map"]
result.metadata["oco_cancellations"]
```

This route compiles a deterministic package into explicit orders. Nautilus
handles bar high/low touch behavior, order lifecycle, fills and sibling
cancellation. TP/SL exits are reduce-only and sized to the maximum planned
ladder quantity for conservative validation.

For structured DCA under V4 or Nautilus Candle V1/V2, an omitted
`entry_price` uses the Open of the effective execution bar. The same
reference sets base size, safety levels and static percentage exits.
Supply `entry_price` to replay a predeclared reference. Close execution
profiles retain the Close reference. The structured plan records the
source as `reference_price_source`.

## Explicit Orders

Use this when the strategy already produces orders instead of target positions.

```python
from quantbt import OrderIntent, OrderSide, OrderType, QuantBTEndpoint, TimeInForce

orders = [
    OrderIntent(
        timestamp=df.index[10],
        symbol="ETHUSDT",
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        qty=3.0,
        price=1800.0,
        tif=TimeInForce.GTC,
        tag="entry-1",
    )
]

bt = QuantBTEndpoint.orders(
    backend="native_event",
    initial_capital=100_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=False,
)

result = bt.simulate(
    data=df,
    orders=orders,
    symbols=["ETHUSDT"],
)

bt.export_orders("orders.csv")
bt.export_fills("fills.csv")
```

Input requirement:

- `data`: one OHLCV DataFrame for the symbol stream;
- `orders`: list of `OrderIntent`;
- `symbols`: should contain the symbols used by the orders.

`OrderIntent` fields:

- `timestamp`: bar timestamp;
- `symbol`: instrument name;
- `side`: `OrderSide.BUY` or `OrderSide.SELL`;
- `order_type`: `MARKET` or `LIMIT` on the current native-event v1 route;
- `qty`: finite positive quantity;
- `price`: finite positive value for limit orders, with `None` for an omitted price;
- `tif`: `GTC`, `IOC`, `FOK`, or `GTD`.

Lifecycle-v2 contract:

```python
from quantbt import OrderAction, OrderCommand

commands = [
    OrderCommand(
        timestamp=df.index[10],
        action=OrderAction.PLACE,
        symbol="ETHUSDT",
        side=OrderSide.BUY,
        order_type=OrderType.STOP_LIMIT,
        qty=3.0,
        price=1795.0,
        trigger_price=1800.0,
        order_id="entry-stop-limit",
        oco_group_id="eth-grid-1",
    ),
    OrderCommand(
        timestamp=df.index[12],
        action=OrderAction.CANCEL,
        target_order_id="entry-stop-limit",
    ),
]
```

Phase 30C exposes this through `QuantBTEndpoint.native_event_lifecycle(...)`
and through `QuantBTEndpoint.orders(..., event_engine_version="v2")`. Existing
`QuantBTEndpoint.orders(...)` calls still default to the v1 `OrderIntent`
route.

```python
from quantbt import AccountConfig, NativeEventBackend, NativeEventConfig

backend = NativeEventBackend(
    NativeEventConfig(account=AccountConfig(initial_capital=100_000, leverage=5))
)

result = backend.run_order_commands(
    datetime_index=df.index,
    commands=commands,
    closes={"ETHUSDT": df["close"]},
    highs={"ETHUSDT": df["high"]},
    lows={"ETHUSDT": df["low"]},
    symbols=["ETHUSDT"],
)

result.metadata["command_report"]
result.metadata["order_events"]
result.metadata["active_orders"]
```

Endpoint equivalent:

```python
bt = QuantBTEndpoint.native_event_lifecycle(
    initial_capital=100_000,
    leverage=5,
    fee_rate=0.0002,
    use_funding=False,
)

result = bt.simulate(
    data=df,
    order_commands=commands,
    symbols=["ETHUSDT"],
)
```

Native-event artifact policy:

```python
bt = QuantBTEndpoint.native_event_lifecycle(
    initial_capital=100_000,
    leverage=5,
    report_level="minimal",   # minimal | standard | audit | full
    audit_sink="none",        # none | memory | jsonl | parquet
)
```

`report_level` changes only artifact retention. It must not change equity,
positions, fees, funding, margin, liquidation, or lifecycle counters.

| Level | Intended use | Retained artifacts |
|---|---|---|
| `minimal` | WFO/service loops | accounting paths, diagnostics, compact fill/command ledgers, no Python fills/orders, no event DataFrame |
| `standard` | research | minimal artifacts plus Python fills and command terminal report |
| `audit` / `full` | certification | full command report, event report, active-order report, Python fills/orders, compact ledgers |

For long audits, use a disk sink:

```python
bt = QuantBTEndpoint.native_event_lifecycle(
    report_level="audit",
    audit_sink="jsonl",
    audit_sink_path="/tmp/quantbt_native_event_audit",
)
```

`jsonl` and `parquet` sinks require an explicit `audit_sink_path`; QuantBT does
not silently create long-lived audit bundles in arbitrary project folders.

Execution rules:

- market orders fill on the bar close with slippage;
- limit orders fill at the order price when the bar high/low touches it;
- IOC cancels if the order is not touched on its eligible bar;
- GTC remains active until filled or simulation ends.

Routing:

- backend: `native_event` by default;
- engine: `BacktestEngineV2`.

Optional Nautilus explicit-order replay:

```python
from quantbt.adapters.nautilus import NautilusBackendConfig

bt = QuantBTEndpoint.orders(
    backend="nautilus",
    initial_capital=100_000,
    use_funding=False,
    nautilus_config=NautilusBackendConfig(
        instrument_id="ETHUSDT-PERP.BINANCE",
        timeframe="1h",
        starting_balance=100_000,
        bypass_risk=True,
    ),
)

result = bt.simulate(
    data=df,
    orders=[
        OrderIntent(
            timestamp=df.index[10],
            symbol="ETHUSDT-PERP.BINANCE",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            qty=0.5,
            price=1800.0,
            tif=TimeInForce.GTC,
            tag="entry-limit",
        )
    ],
    symbols=["ETHUSDT-PERP.BINANCE"],
)
```

Phase 5.2A Nautilus order replay supports single-symbol market, limit,
stop-market, and stop-limit order factory mapping when Nautilus exposes the
route cleanly. It preserves TIF, reduce-only, and tags in the Nautilus order
reports. DCA/grid, bracket/OCO, basket, portfolio and arbitrage packages remain
higher-level adapters that compile into this explicit-order replay path.

Lifecycle commands with Nautilus:

- `QuantBTEndpoint.orders(backend="nautilus")` accepts `order_commands`;
- executable `PLACE` and `REPLACE` commands are converted to Nautilus package
  `OrderIntent` payloads;
- native lifecycle-only actions such as `CANCEL` and `AMEND` remain audited by
  native-event v2 and are not exchange-native Nautilus command objects yet.

Native structured lifecycle endpoints use verified opening times aligned with
the close labels of each candle.

```python
from quantbt import ChronologicalOHLCV1, QuantBTEndpoint

bt = QuantBTEndpoint.native_event_bracket_orders(
    spec=bracket_spec,
    execution_contract=ChronologicalOHLCV1(tuple(opening_ns), path="OHLC"),
    native_backend="python",
    initial_capital=100_000,
    leverage=5,
)
result = bt.simulate(data=df)
result.metadata["command_report"]
result.metadata["order_events"]

# Bind the actual owner, base size, safety sizes and price reference in advance.
# Use a DcaGridSpec with cycle_policy="owned_actual_fill_v2" and a strategy_id.
grid_bt = QuantBTEndpoint.native_event_dca_grid(
    spec=dca_grid_spec,
    execution_contract=ChronologicalOHLCV1(tuple(opening_ns), path="OHLC"),
    native_backend="python",
)
grid_result = grid_bt.simulate(data=df)
```

Reactive native-event strategy:

```python
from quantbt import OrderAction, OrderCommand, OrderSide, OrderType, QuantBTEndpoint, TimeInForce

class DynamicGridStrategy:
    def initialize(self, context):
        return []

    def on_bar_close(self, context):
        # Context is post-bar and read-only. Fills, positions and active orders
        # come from QuantBT, not from strategy-side fill simulation.
        if context.bar_index == 0:
            qty = context.size_order("ETHUSDT", notional=1_000, price=context.close[0] * 0.99)
            return [
                OrderCommand(
                    timestamp=context.timestamp,
                    symbol="ETHUSDT",
                    side=OrderSide.BUY,
                    order_type=OrderType.LIMIT,
                    qty=qty,
                    price=context.close[0] * 0.99,
                    tif=TimeInForce.GTC,
                    order_id="grid-c1-l1",
                    metadata={"campaign_id": "c1", "level_id": "l1"},
                )
            ]
        return []

bt = QuantBTEndpoint.native_event_strategy(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0005,
    reactive_execution_mode="fast",
    reactive_kernel_mode="replay_certified",  # replay_certified | single_pass
)

result = bt.simulate(
    data=df,
    strategy=DynamicGridStrategy(),
    symbols=["ETHUSDT"],
)

tape = result.metadata["emitted_command_tape"]
replay = QuantBTEndpoint.native_event_lifecycle(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0005,
).simulate(data=df, order_commands=tape, symbols=["ETHUSDT"])
```

Reactive timing is causal: commands returned by `on_bar_close(context_t)` are
retimed to bar `t+1`, so they cannot fill inside the same OHLC bar that the
strategy just observed.

`reactive_kernel_mode="replay_certified"` is the legacy conservative mode. It
uses the incremental callback session to build the causal command tape and
then verifies it with the static Python lifecycle oracle. It is useful during a
migration, but is intentionally not the fast production path.

`reactive_kernel_mode="single_pass"` returns accounting directly from the
incremental primary session at every public report level. Its audit behavior is
selected explicitly rather than inferred from `report_level`:

```python
bt = QuantBTEndpoint.native_event_strategy(
    native_backend="rust",             # explicit Rust; never silently falls back
    reactive_kernel_mode="single_pass",
    audit_mode="native_trace",         # one primary engine run, primary trace/report
    # audit_mode="verify_against_oracle"  # one primary run + Python oracle diff
    # audit_mode="dual_run_sampled"       # deterministic sampled oracle verification
    oracle_sample_rate=0.05,
    oracle_sample_seed=52,
)
```

`native_trace` is the normal single-run audit policy. `verify_against_oracle`
is a certification/debug policy: it keeps the primary result and raises an
`AuditMismatchError` on divergence; it never replaces the primary result with
the oracle. `dual_run_sampled` derives a deterministic sample decision from the
immutable execution-plan fingerprint and the supplied seed.

Reactive metadata:

```python
result.metadata["reactive_context_builder"]       # "incremental_session_v1"
result.metadata["reactive_incremental_compile_replays"]  # 0
result.metadata["reactive_static_replay_count"]   # 0 for single_pass minimal/score
result.metadata["emitted_command_tape"]           # replayable OrderCommand tape
result.metadata["strategy_context_requirements"]  # declared callback projection
result.metadata["reactive_retention_requirements"]  # public paths/ledgers retained
```

#### Generic callback schedule and binding

The ordinary object-callback protocol remains the default. A strategy that
declares `StrategyContextRequirements(callback=CallbackSchedule(...),
context_mode="compatibility")` may declare sparse, causal wake bars. QuantBT
still processes accounting and lifecycle on every market bar, but it does not
construct a compatibility context or resolve `on_bar_close` on bars that the
declared schedule cannot wake.

The default callback binding is dynamic, so replacing an instance lifecycle
method before its next declared wake remains supported. A strategy whose
lifecycle methods are deliberately immutable for one run may opt in to:

```python
quantbt_reactive_callback_binding_v1 = "run_stable"
```

That marker pins the available callbacks only for the active run. It must not
be used by a strategy that monkey-patches lifecycle methods while it runs. The
endpoint/configuration surface is unchanged. Inspect
`result.metadata["strategy_boundary"]` and
`result.metadata["execution_counters"]` for callback-plan, wake, context, and
timestamp-materialization counters. See [NEXT-01 reactive runtime closure](performance/next01_reactive_public_runtime.md)
for the measured public-route scope.

### Typed numeric reactive strategy

Existing callbacks which return `OrderCommand` objects remain fully supported.
For high-frequency research or a sparse reactive controller, a strategy may
declare the exact context it consumes and write primitive rows to a reusable
struct-of-arrays command writer:

```python
from quantbt import StrategyContextRequirements, TimeInForce

class NumericRebalance:
    quantbt_requirements = StrategyContextRequirements(
        market=("close",),
        account=("equity",),
        positions=("qty",),
        fills="none",
        events="none",
        active_orders="none",
        context_mode="numeric",
    )

    def on_bar_close(self, context, out):
        if context.bar_index == 20 and context.position_qty(0) == 0.0:
            out.market(0, 1, 0.25, order_handle=1, tif=TimeInForce.IOC)
```

`context` is ephemeral: retain scalar values, not the context object, after a
callback returns. Numeric commands stay primitive through the Rust full-
contract adapter for `report_level="minimal"`; `standard` and `audit`
materialize `OrderCommand` objects only when their public reports require
them. The declaration changes only callback projection/retention. It does not
change timing, matching, fees, funding, margin, liquidation, or accounting.

Compatibility callbacks receive the current account scalars on
`NativeStrategyContext`. Equity, initial margin, maintenance margin and
available equity retain their account values even with a narrower account
declaration. Numeric callbacks require a declaration for each account field
they read. Both paths use the same account owners across report levels.

For `standard` and `audit`, QuantBT deliberately retains one terminal
active-order artifact even if the strategy declares `active_orders="none"`.
This preserves the public report contract without forcing a per-bar snapshot.
`minimal` omits it; all report levels take per-bar snapshots only when the
strategy explicitly requests active orders.

### R1 numeric every-bar co-runtime (explicit)

Phase 62 adds an opt-in route for a numeric callback that must still make a
Python decision at every bar. Rust owns the market clock, active-order
lifecycle, fills, fees, funding, margin, account state, and result buffers for
one complete session. Python owns only the strategy's declared decision and
its private strategy state.

```python
from quantbt import OrderSide, QuantBTEndpoint, StrategyContextRequirements

class NumericGridR1:
    # Required opt-in marker: QuantBT never upgrades an arbitrary callback.
    quantbt_reactive_numeric_v1 = True
    quantbt_requirements = StrategyContextRequirements(
        market=("close",),
        account=("equity", "available_equity"),
        positions=("qty",),
        fills="new_only",
        events="new_only",
        active_orders="none",
        context_mode="numeric",
    )

    def on_bar_close(self, ctx, out):
        if ctx.bar_index == 0 and ctx.position_qty(0) == 0.0:
            out.market(0, OrderSide.BUY, 0.25, tif="ioc")

bt = QuantBTEndpoint.native_event_strategy(
    native_backend="rust",                   # explicit and fail-fast
    reactive_runtime="numeric_every_bar_v1",
    reactive_gil_policy="held_for_session",  # or release_between_callbacks
    reactive_kernel_mode="single_pass",
    report_level="audit",
    audit_sink="memory",
    audit_mode="native_trace",
    initial_capital=20_000,
    leverage=4,
    fee_rate=0.0004,
    execution_contract="event_lifecycle_v2_next_bar_close",  # RETIRED reproduction only
)
result = bt.simulate(data=df, strategy=NumericGridR1(), symbols=["BTCUSDT"])
```

Commands written after observing close `t` remain causal and are ingested for
bar `t + 1`. `ReactiveContextBufferV1` and `ReactiveCommandBufferV2` are
persistent Rust-owned numeric wrappers. They are valid only during the active
callback: copy scalar values rather than retaining either object. Context
fields not declared in `quantbt_requirements` raise instead of causing hidden
projection work.

#### Callback binding and staged-command boundary

The default is `dynamic_compatibility_v1`: QuantBT resolves a Python lifecycle
method at each callback boundary, so an existing strategy that replaces an
instance callback during a run keeps its historic behavior. This is the safe
default for research code.

An immutable strategy surface may explicitly opt into a one-run callback plan:

```python
class StableNumericGridR1:
    quantbt_reactive_numeric_v1 = True
    quantbt_reactive_callback_binding_v1 = "run_stable"
    quantbt_requirements = StrategyContextRequirements(
        market=("close",), account=("equity",), positions=("qty",),
        fills="none", events="none", active_orders="none", context_mode="numeric",
    )

    def on_bar_close(self, ctx, out):
        # Do not replace initialize/on_bar_close/on_wake/next_block/finalize
        # while this run is active.
        if ctx.bar_index == 0:
            out.market(0, 1, 0.25, tif="ioc")
```

`"run_stable"` binds the available lifecycle callbacks once for that single
native run; it never shares a bound callback or strategy state across a reset,
candidate, fold, or WFO task. Do not use it for a strategy that monkey-patches
its lifecycle methods during execution. Omit the marker, or set it to
`"dynamic"`, for that compatibility behavior.

The writer is one staged primitive batch per callback. A normal callback
returns `None`, then Rust validates its envelope and processes each command
with the normal per-command business admission rules. Therefore a minimum
quantity, notional, or margin rejection does not roll back other valid rows.
If a callback raises, returns an invalid value, or emits an invalid timing
envelope, every unsubmitted staged row is discarded and the reusable runner is
marked dirty/poisoned until an explicit `reset()`; QuantBT never retries a
mutated Python strategy implicitly.

Context projection is materialized only after a live callback has been
resolved. Missing optional `initialize` or `finalize` methods do not allocate
an unused numeric snapshot. Every-bar `on_bar_close` callbacks are never
silently skipped because an apparently idle callback may advance private state
or RNG.

R1 supports `CallbackSchedule(every_n_bars=1)` only. It rejects sparse wake
schedules, `audit_mode="verify_against_oracle"`, `audit_mode="dual_run_sampled"`,
and sidecar audit sinks. Those combinations would add a second execution/replay
or change callback timing; they are not silently approximated. Use
`audit_mode="native_trace"` for one-session inspection and the explicit
Python/R0 bridge/R1/static-replay A/B/C/D harness for certification.

For prepared optimization, R1, R2, and R3 also support the explicit scalar
score contract. It runs the same Rust lifecycle/accounting session but retains
only streaming metrics, final state, and bounded counters: no equity path,
command rows, callback trace, or terminal-order artifact is created.

```python
from quantbt.backends.native_event import NativeEventScoreRequirements

prepared = bt.prepare_native_event_strategy(data=df, symbols=["BTCUSDT"])
score = prepared.score(
    NumericGridR1(),
    score_requirements=NativeEventScoreRequirements.scalar_score_contract(),
)
print(score.metrics["sharpe"], score.final_equity)
```

`score` is a `NativeEventScalarScoreResult`, not a public `BacktestResult`:
it cannot plot or construct an audit ledger. Request `minimal`, `standard`, or
`audit` when a public result is needed, then rerun the selected candidate once
on that cold path. Any score request that asks for paths, ledgers, fills,
orders, or trace artifacts fails before simulation rather than silently
retaining them.

The route remains explicit even when its benchmark is faster. `backend="auto"`
and `event_driven(input_mode="strategy")` keep their existing Python callback
policy. Inspect:

```python
obs = result.metadata["reactive_numeric_observability"]
obs["native_entry_calls"]          # exactly 1 for one R1 session
obs["python_callback_calls"]       # every declared bar, plus lifecycle hooks
obs["callback_binding_mode"]       # dynamic_compatibility_v1 | run_stable_pinned_v1
obs["callback_dynamic_lookup_count"]
obs["context_projection_count"]
obs["context_getter_calls"]        # Python -> native scalar/context accesses
obs["command_writer_calls"]        # primitive writer method entries
obs["command_staged_rows_discarded"]
obs["gil_policy"]                  # held_for_session | release_between_callbacks
obs["context_projection_copy_bytes"]
obs["command_ingest_copy_bytes"]
obs["engine_ns"]
result.metadata["strategy_boundary"]
result.metadata["strategy_state_fingerprint"]
```

`held_for_session` is the lighter local option on the recorded R1 fixture;
`release_between_callbacks` releases the GIL while Rust advances each bar and
is retained for concurrent-service measurement. Choose it deliberately and
record the choice in result provenance rather than assuming it is universally
faster.

### R2 sparse wake, R3 block intent, and R3B candidate batch (explicit)

Phase 63 adds three separately declared hybrid contracts. They retain the R1
Rust-owned market clock, matching, accounting, funding, margin, liquidation,
and result buffers; Python is called only at a declared decision boundary.

| Runtime | Strategy method | Decision boundary | Public surface | Promotion |
|---|---|---|---|---|
| R2 `numeric_sparse_wake_v1` | `on_wake(ctx, out) -> WakePlanV1` | one coalesced engine-observable wake | `native_event_strategy(...)` | explicit only |
| R3 `numeric_block_intent_v1` | `next_block(ctx, start_bar, max_stop_bar, out) -> BlockPlanV1` | block end or declared invalidation | `native_event_strategy(...)` | explicit only |
| R3B `numeric_candidate_batch_v1` | `on_wake_batch(ctx_batch, out_batch) -> CandidateWakePlansV1` | one shared candidate wake bar | prepared `RustReactiveCandidateBatchCoRuntime`; W3 batch schedule | explicit only |

R2 only observes engine-level time/timestamp, fill, order event, liquidation,
funding, static price cross, and static position/equity/margin thresholds. It
does not calculate RSI, EMA, z-scores, or other alpha features. Simultaneous
conditions are coalesced after this fixed ordering:

```text
market observation -> funding -> activation/matching/fills
-> liquidation/order lifecycle -> evaluate wakes -> one Python call
```

`WakePlanV1` replaces the preceding plan completely. A timestamp must equal a
prepared-market bar; QuantBT never rounds it. A minimal R2 strategy is:

```python
from quantbt import (
    OrderSide, QuantBTEndpoint, StrategyContextRequirements,
    WakePlanV1, WakeReasonV1,
)

class CertifiedSparseStrategy:
    quantbt_reactive_sparse_v1 = True
    # Declare this only after an independent every-bar shadow comparison passes.
    quantbt_sparse_shadow_certified_v1 = True
    quantbt_requirements = StrategyContextRequirements(
        market=("close",), account=("equity",), positions=("qty",),
        fills="new_only", events="new_only", active_orders="none",
        context_mode="numeric",
    )

    def on_wake(self, ctx, out):
        if ctx.wake_reason_mask & int(WakeReasonV1.INITIAL):
            out.market(0, OrderSide.BUY, 0.25)
        return WakePlanV1(next_bar=ctx.bar_index + 24, on_fill=True)

bt = QuantBTEndpoint.native_event_strategy(
    native_backend="rust",
    reactive_runtime="numeric_sparse_wake_v1",
    reactive_kernel_mode="single_pass",
    audit_sink="memory",
    execution_contract="event_lifecycle_v2_next_bar_close",  # RETIRED reproduction only
)
result = bt.simulate(data=df, strategy=CertifiedSparseStrategy(), symbols=["BTCUSDT"])
```

Use `result.metadata["reactive_numeric_observability"]["wake_trace"]` for
bar/timestamp/reason-mask evidence. Run equivalent R1 and R2 strategies, then
use `certify_reactive_shadow_v1(...)` to compare actual decision-boundary
inputs, emitted commands, canonical execution/account trace, and optional
state fingerprint before declaring the capability marker.

R3 is suitable for periodic targets, DCA schedules, and grid plans. Commands
must have `effective_bar` inside `[start_bar, stop_bar)`. A declared fill,
reject, or margin invalidation marks only future unexecuted rows
`invalidated_before_execution`, preserves executed history, and requests the
next block. It is a cancellation, not a fabricated rejection.

R3B shares one immutable prepared market tape over `1..64` independent Rust
sessions. The batch context contains candidate IDs plus numeric
equity/position/fill/event/wake data; `out_batch.writer(candidate_id)` is
candidate-scoped and typed candidate errors isolate only that candidate. It is
currently an explicit prepared primitive:

```python
from quantbt.backends import RustReactiveCandidateBatchCoRuntime

payload = runner.run(my_batch_strategy)
candidate_outputs = payload["candidate_outputs"]
candidate_error_codes = payload["candidate_error_codes"]
```

R3B remains distinct from the generic target-series `walk_forward()` facade.
For stateful reactive WFO, use the explicit
`endpoint.prepare_reactive_walk_forward(...)` route, which keeps reset-flat
candidate/fold accounts rather than fabricating a signal or carry-equity
series. It supports sequential R1/R2/R3 and opt-in R3B throughput scheduling
under its own documented contract; see [Reactive Walk-Forward (W3)](reactive_wfo.md).
R2/R3/R3B are never selected by `backend="auto"` in this release.

### Native-event backend selector and promotion policy (Phase 54B.1)

Native-event endpoints accept the optional `native_backend` selector:

```python
bt = QuantBTEndpoint.orders(
    backend="native_event",
    native_backend="python",  # python | rust | auto | replay_certified
    backend_policy="certified_only",  # certified_only | prefer_native | prefer_compatibility
    initial_capital=20_000,
    leverage=5,
    maintenance_ratio=0.0,
    use_funding=False,
)
```

`python` is the full-featured canonical reactive backend. `rust` is explicit
and fail-fast: with the installed full-contract wheel, static command tapes use
typed ABI `0.5` by default and support
the same Native Event V2 lifecycle surface used by this endpoint, including
multi-symbol tapes, funding, maintenance/liquidation, quantity preflight,
MARKET/LIMIT/STOP orders, GTC/GTD/IOC/FOK, amend/replace/cancel-all, and
parent/group/OCO relationships. A wheel without the required capability keys
raises a capability error; it is never silently downgraded to Python.
`auto` is resolved by a generated, versioned promotion table rather than by
whether `_quantbt_native` happens to import. `certified_only` is the default;
`prefer_native` may choose Rust only after the exact workload row has been
promoted in that table; `prefer_compatibility` pins `auto` to Python. None of
these policies can bypass a missing capability, mismatched wheel, unsupported
contract/profile/account model, or an emergency rollback switch.

At the current Phase 78 gate, `auto` promotes only an exact one-symbol Native
Strategy IR v1 `score` request at 2,000 or more bars. The score route has
current paired evidence and a matching generated rule; it is not a promotion
of the generic `event_driven()` callback facade or public audit/report path.
Static command tapes remain Python-auto because their matched score benchmark
did not show a stable Rust advantage:

| Workload | Automatic Rust condition |
|---|---|
| Static V2 command tape | Python auto; explicit Rust remains available (`public_score_performance_not_stable_enough_for_auto`) |
| Native Strategy IR v1, one symbol, `score`, >= 2,000 bars | Rust auto with exact wheel/capability/contract; Python otherwise |
| Native Strategy IR v1 `minimal` / `standard` / `audit`, or < 2,000 bars | Python auto with a structured profile/threshold reason; explicit Rust remains available |
| Default Python callback/reactive strategy, generic portfolio, generic package/arbitrage | Python compatibility route |
| Explicit R1 numeric every-bar callback | Never auto-promoted; Rust-led co-runtime only when requested |
| Certified R2 sparse wake, R3 block intent, or R3B candidate batch | Never auto-promoted; explicit A3 contract only |

### Choosing a stable event route

Choose the route from the strategy's execution shape, not from a preference
for a particular implementation language:

| Need | Public route | Current execution authority |
|---|---|---|
| Default arbitrary per-bar Python logic or dynamic reactive state | `QuantBTEndpoint.event_driven_chronological(input_mode="strategy", chronology=clock)` | Python |
| Explicit numeric every-bar callback | `native_event_strategy(..., reactive_runtime="numeric_every_bar_v1")` | Rust simulation/accounting; Python strategy decision |
| Certified sparse numeric callback | `native_event_strategy(..., reactive_runtime="numeric_sparse_wake_v1", native_backend="rust")` | Rust simulation/accounting; Python decision only at declared wakes |
| Certified bounded block intents | `native_event_strategy(..., reactive_runtime="numeric_block_intent_v1", native_backend="rust")` | Rust simulation/accounting; Python supplies bounded future commands |
| Prepared candidate-batch reactive workload | `RustReactiveCandidateBatchCoRuntime` | Rust shared tape/session state; Python batch decision callback |
| Pre-built deterministic order timeline | `QuantBTEndpoint.event_driven_chronological(input_mode="orders", chronology=clock)` | Python default; explicit Rust remains capability-gated |
| Signal target, structural grid level, periodic DCA, or fixed bracket template | `NativeEventBackend.prepare_native_strategy_ir(...)` | Rust auto only for matching one-symbol `score` at >= 2,000 bars; otherwise Python |
| Generic portfolio, basket, or arbitrage plan | Existing portfolio/arbitrage endpoint | Python/native-portfolio contract |
| Legacy all-or-none `target_units` market target or one same-bar all-or-none package | `run_portfolio_target_market(...)` or `run_atomic_package_market(...)` | Explicit bounded Rust helper |
| Planned multi-symbol linear target matrix with declared shared-account admission | `run_shared_portfolio_target_market(...)` | Explicit Rust shared-account helper |

On supported Linux, the core PyPI package resolves its matching pre-built
native companion automatically. On every other platform, and when a governed
route is not eligible, it runs through Python. Inspect
`result.metadata["native_event_backend_resolved"]` rather than inferring the
backend from whether `_quantbt_native` imports. The adjacent
`native_event_promotion_v1` record contains the policy-table version, matched
rule, threshold, deterministic fingerprint, and fallback reason. Native IR
runs expose the authority under
`native_strategy_ir_execution_v1["backend"]`. These decisions change no fills,
fees, funding, margin, or accounting semantics.

Below a workload threshold, with an unsupported program/profile/contract, or
when the wheel/capabilities do not match, `auto` uses Python and records a
stable reason such as `below_promotion_min_bars`. `rust` remains an explicit,
fail-fast request and `python` remains the executable oracle.

For a local emergency rollback, set `QUANTBT_DISABLE_NATIVE=1`. To cap the
promotion table without changing source, set
`QUANTBT_NATIVE_PROMOTION_MAX=explicit_only|static_ir|portfolio|package`.
Every native-event result records `native_event_promotion_v1`, including the
policy/table version, matched rule, minimum bar threshold, contract, decision
reason, and deterministic fingerprint. These controls never alter fees, fills,
lifecycle timing, or accounting semantics.

`replay_certified` is the deterministic audit oracle. Rust audit results are
adapted to `BacktestResultV2`, so the normal `show_metrics()`, `full_report()`,
`quick_plot()`, and `tearsheet()` helpers remain available. The score path
crosses the PyO3 boundary with typed arrays and does not build pandas report
frames; rerun the selected tape at audit level when full evidence is required.

The complete Phase 47B contract and conformance evidence are documented in
[`native_event_rust_full_contract.md`](native_event_rust_full_contract.md).
The external Grid 2,000-bar parity, scalar-score retention contract, backend
policy, and isolated RSS benchmark are documented in
[`grid_native_event_phase47c.md`](grid_native_event_phase47c.md).

The Grid optimizer-safe Phase 47D policy is documented in the same guide. The
public/audit default keeps `collect_diagnostics=True`; the external Grid
`score_grid_params(...)` helper overrides only that artifact policy to
`False`, derives the minimal context contract from the strategy, and keeps
the prepared runner scalar-only. This does not alter order generation,
matching, fees, funding, margin, liquidation, or terminal accounting. A
diagnostics-off strategy cannot build the stakeholder audit frame; rerun the
candidate with the default audit policy for `build_output_frame()`, plots, and
full reports.

### Bounded native portfolio/package helpers

The normal `QuantBTEndpoint.portfolio()` and `QuantBTEndpoint.arbitrage()` APIs
retain their existing Python/native-portfolio contracts. For the separately
certified V2 execution rows, import the explicit helpers:

```python
from quantbt.backends import (
    run_atomic_package_market,
    run_portfolio_target_market,
    run_shared_portfolio_target_market,
)
```

They accept prepared-array-style OHLCV/funding data and return a
`RustNativeMarketExecution`. `report_level="score"` keeps only terminal
accounting; rerun a selected candidate with `report_level="audit"` and call
`.to_audit_result()` for the common report surface.

`run_shared_portfolio_target_market(...)` owns one linear quote-settled,
gross-cross Rust account for a bar-major `(bars, symbols)` planned matrix. Its
`target_kind` may be `units`, `notional`, `weight`, or `equity_fraction`; its
required `admission_policy` is one of `sequential_legacy`,
`reduce_first_then_increase`, `pro_rata_to_available_margin`, or
`all_or_none_rebalance`. The first certified capability is `target_units`.
Notional/weight/equity-fraction remain explicit experimental target resolvers
until each has its own broader corpus. Rust owns accepted target deltas,
quantization, fees, slippage, funding, shared margin, liquidation, and bounded
per-symbol attribution. Planner logic, risk-parity/covariance/beta estimation,
and generic endpoint routing remain Python-owned. The supplied targets are
effective on the close stamped by the caller. Provide an already causal target
tape. Trading, stale and funding masks accept booleans or numeric 0 and 1.
Missing values and strings in supplied masks raise an input error.

The legacy helper remains linear quote-settled gross-cross `target_units` with
all-or-none admission, and the package helper remains one ordered same-bar
`AtomicBarSimulation` market package only. Every other portfolio sizing,
allocator, package policy, cross-venue, and partial-fill case remains on the
existing Python route by design. Input package legs must already be in the
intended deterministic venue/leg order; the helper preserves that order rather
than inferring venue precedence. The full contract and example shape are in
[`native_event_rust_full_contract.md`](native_event_rust_full_contract.md#phase-54b3-bounded-portfoliopackage-market-routes).

For reactive strategies, `report_level="minimal"` intentionally omits
`emitted_command_tape` from metadata while preserving
`emitted_command_count`. Use `report_level="audit"` when a replayable command
tape is required for certification.

Prepared native-event scoring:

```python
bt = QuantBTEndpoint.native_event_strategy(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0005,
    report_level="audit",
    reactive_kernel_mode="replay_certified",
)

prepared = bt.prepare_native_event_strategy(
    data=df,
    symbols=["ETHUSDT"],
)

score = prepared.score(
    strategy=DynamicGridStrategy(params),
    trading_days=365,
)

audit = prepared.run(
    strategy=DynamicGridStrategy(params),
    report_level="audit",
)
```

`prepared.score(...)` returns `NativeEventScoreResult`: ndarray accounting
paths plus metrics, not a public `BacktestResultV2`. It does not update
`bt.result`, so Optuna/WFO loops do not retain the previous trial's full
artifact bundle. Phase 34C makes `prepared.score(...)` use the single-pass
reactive session accounting path and skip the final replay while maintaining
parity with `prepared.run(..., report_level="audit")`. `prepared.run(...)`
returns the normal public
`BacktestResultV2` and should be used for final audit/replay exports.

For high-volume prepared optimization, use the zero-retention score contract:

```python
from quantbt import NativeEventScoreRequirements

score = prepared.score(
    DynamicGridStrategy(params),
    trading_days=365,
    score_requirements=NativeEventScoreRequirements.scalar_score_contract(),
)
report = score.full_report()
```

This returns `NativeEventScalarScoreResult`. It keeps scalar online metrics,
live order state, counters, and final positions; it does not allocate full
equity/position/fee/funding/margin paths, pandas reports, or a command tape.
Its metrics are parity-locked to the same array-first report implementation.
The compatibility call without `score_requirements` keeps the ndarray
`NativeEventScoreResult` contract for existing callers that inspect paths.

Strategies may opt out of callback payload objects when they do not consume
them:

```python
class GridStrategy:
    native_context_requirements = {
        "fills": False,
        "events": False,
        "active_orders": False,
        "positions": False,
        "margin": False,
    }
```

The declaration only changes context materialization. It never changes order
timing, matching, fees, funding, margin, liquidation, or accounting formulas.
`PreparedNativeEventStrategyEvaluator` uses the scalar contract by default and
still accepts legacy list/tuple callback returns. Strategies that want an
explicit immutable callback batch may return
`NativeCommandBatch.from_commands(commands)`.

Scoped cancel-all:

```python
OrderCommand(
    timestamp=context.timestamp,
    action=OrderAction.CANCEL_ALL,
    symbol="ETHUSDT",
    tag_prefix="GRID-C12",
)
```

Static lifecycle replay supports scoped `CANCEL_ALL` by symbol, side,
order type, parent order id, group id and OCO group id. Reactive strategies can
also scope by exact tag, tag prefix, campaign id, cycle id and level id; the
runner expands those string scopes into target `CANCEL` commands before final
kernel replay.

Package execution-depth preflight:

```python
from quantbt import NautilusExecutionDepthConfig, simulate_nautilus_order_package_depth

preflight = simulate_nautilus_order_package_depth(
    orders=plan.orders,
    data={
        "BTCUSDT-PERP.BINANCE": btc_ohlcv,
        "ETHUSDT-PERP.BINANCE": eth_ohlcv,
    },
    config=NautilusExecutionDepthConfig(
        all_or_none_packages=True,
        allow_partial_fills=True,
        max_participation_rate=0.05,
        queue_ahead_qty=10.0,
        latency_bars=1,
    ),
)

accepted_orders = preflight.orders
order_audit = preflight.order_report
package_audit = preflight.package_report
```

This helper is opt-in and does not change default endpoint behavior. It checks
high/low touch eligibility, latency bars, queue-ahead, volume participation,
reduce-only capping, OCO sibling cancellation, and all-or-none package
rejection before accepted orders are submitted through Nautilus routes.

Synthetic book depth stress:

```python
from quantbt import NautilusExecutionDepthConfig, simulate_nautilus_order_package_depth

preflight = simulate_nautilus_order_package_depth(
    orders=plan.orders,
    data={"BTCUSDT-PERP.BINANCE": df},
    config=NautilusExecutionDepthConfig(
        depth_model="synthetic_book",
        allow_partial_fills=True,
        max_participation_rate=0.05,
        queue_ahead_qty=0.25,
        synthetic_spread_bps=2.0,
        synthetic_level_spacing_bps=2.0,
        synthetic_levels=8,
        synthetic_base_depth_notional=50_000,
        synthetic_depth_slope=0.05,
    ),
)

preflight.order_report
```

Use `ohlcv_volume_cap` for fast Level-1 package checks, `synthetic_book` for
deterministic Level-2 execution stress, and reserve `l2_replay` for future real
venue book replay. `l2_replay` intentionally refuses to run without a provider
containing snapshots, incremental book updates, and trade prints.

Depth helper surface:

```python
from quantbt import SUPPORTED_DEPTH_MODELS, l2_replay_available

SUPPORTED_DEPTH_MODELS
# ("ohlcv_volume_cap", "synthetic_book", "l2_replay")

if l2_replay_available(provider):
    ...
```

`l2_replay_available(...)` is a guardrail helper. It only returns true when a
provider exposes `snapshots`, `updates`, and `trades`; otherwise services should
use `ohlcv_volume_cap` or `synthetic_book` and label reports accordingly.

Structured bracket/OCO validation:

```python
from quantbt import BracketOrderSpec, OrderSide, QuantBTEndpoint

bt = QuantBTEndpoint.nautilus_bracket_orders(
    spec=BracketOrderSpec(
        symbol="ETHUSDT-PERP.BINANCE",
        entry_timestamp=df.index[10],
        exit_timestamp=df.index[11],
        side=OrderSide.BUY,
        qty=0.25,
        take_profit_price=2_100,
        stop_loss_price=1_950,
    ),
    initial_capital=20_000,
    use_funding=False,
)

result = bt.simulate(data=df)
result.metadata["package_order_map"]
result.metadata["oco_cancellations"]
```

Bracket/OCO exits preserve `oco_group_id`, `parent_tag`, `leg_role` and tags in
the package map. When an exit fills, the Nautilus package strategy cancels the
sibling exit order.

Native-vs-Nautilus parity audit:

```python
from quantbt import QuantBTEndpoint, build_native_nautilus_parity_report

native_bt = QuantBTEndpoint.orders(backend="native_event", initial_capital=100_000)
nautilus_bt = QuantBTEndpoint.orders(
    backend="nautilus",
    initial_capital=100_000,
    nautilus_config=NautilusBackendConfig(
        instrument_id="ETHUSDT-PERP.BINANCE",
        timeframe="1h",
        starting_balance=100_000,
    ),
)

native = native_bt.simulate(
    data=df,
    orders=orders,
    symbols=["ETHUSDT-PERP.BINANCE"],
)
nautilus = nautilus_bt.simulate(
    data=df,
    orders=orders,
    symbols=["ETHUSDT-PERP.BINANCE"],
)

parity = build_native_nautilus_parity_report(native, nautilus)
```

The parity table includes requested quantity/price, native and Nautilus fill
prices, fees, positions, equity, and diffs. It is designed as an audit artifact;
known intentional differences should be documented rather than hidden.

`summarize_native_nautilus_parity_report(parity)` returns a compact pass/fail
summary with max absolute fill-price, fee, position, and equity differences.

## Basket / Pair

Use this for pair trades or frozen hedge-ratio baskets. The basket signal is a
scalar series; the engine expands it to per-leg orders using `BasketSpec`.

Nautilus basket validation is available as an experimental package-order route:

```python
result = QuantBTEndpoint.basket(
    basket=basket,
    backend="nautilus",
    initial_capital=100_000,
).simulate(data=data_dict, signal=basket_signal)
```

The route compiles `BasketSpec` into explicit per-leg market `OrderIntent`
packages, preserving `basket_id`, target units, and package metadata for audit.
Market IOC targets apply the declared lot grid, minimum quantity and minimum
notional before submission, along with the instrument's native grid. The
close-bar Nautilus Basket and Basis/Stat-arb routes reject funding requests
that require postings. Their result metadata records the applied no-funding
policy. Use a funding-capable backend when the study requires funding.
Native basket remains the faster research path.

```python
from quantbt import BasketLegSpec, BasketSpec, QuantBTEndpoint

basket = BasketSpec(
    basket_id="PAIR-001",
    legs=(
        BasketLegSpec(symbol="BASE", ratio=1.0),
        BasketLegSpec(symbol="HEDGE", ratio=-0.5),
    ),
    gross_notional=100_000,
)

bt = QuantBTEndpoint.basket(
    basket=basket,
    initial_capital=1_000_000,
    leverage=5,
    fee_rate=0.0002,
    use_funding=False,
)

result = bt.simulate(
    data={"BASE": base_df, "HEDGE": hedge_df},
    signal=pair_signal,
)
```

Input requirement:

- `basket`: `BasketSpec` passed to the factory or to `simulate()`;
- `data`: `{symbol: DataFrame}` for all basket legs;
- `signal` or `signal_col`: scalar on/off or signed basket series;
- each leg DataFrame requires `close`; real `high/low` are recommended.

Diagnostics:

```python
result.metadata["basket_plan"]
result.metadata["basket_target_units"]
bt.fills
```

Routing:

- backend: `native_event`;
- engine: `BacktestEngineV2`.

## Arbitrage

Use [custom atomic linear packages](upgrades/p0/arbitrage.md) for signed multi-leg spreads with explicit sizing, timing and admission rules.
Choose `freeze_on_entry=False` for ratio-driven decisions. Use `min_free_equity`
to keep a quote buffer and `max_gross_notional` to cap the final gross book.
Only close-based MARKET IOC packages are supported by this profile.

Use this for package-style arbitrage where one scalar signal expands into
multiple legs that should be sized together.

```python
from quantbt import (
    ArbitrageLeg,
    ContractType,
    HedgePolicy,
    HedgePolicyKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    StatArbPairSpec,
)

spec = StatArbPairSpec(
    arb_id="ETH_SOL_STAT_ARB",
    legs=(
        ArbitrageLeg("ETHUSDT-PERP.BINANCE", ratio=1.0, role="base", contract_type=ContractType.LINEAR),
        ArbitrageLeg("SOLUSDT-PERP.BINANCE", ratio=-1.0, role="hedge", contract_type=ContractType.LINEAR),
    ),
    hedge_policy=HedgePolicy(HedgePolicyKind.DELTA_NEUTRAL, freeze_on_entry=True),
    sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=50_000),
)

bt = QuantBTEndpoint.arbitrage(
    arb_type="stat_arb_pair",
    spec=spec,
    backend="native_vectorized",
    initial_capital=100_000,
    leverage=5,
    fee_rate=0.0002,
    use_funding=False,
)

result = bt.backtest(
    data={
        "ETHUSDT-PERP.BINANCE": eth_df,
        "SOLUSDT-PERP.BINANCE": sol_df,
    },
    signal=entry_exit_signal,
    hedge_ratios={
        "ETHUSDT-PERP.BINANCE": eth_beta,
        "SOLUSDT-PERP.BINANCE": -sol_beta,
    },
)

bt.show_metrics()
result.metadata["package_target_units"]
result.metadata["leg_pnl_report"]
result.metadata["package_pnl_report"]
result.metadata["beta_drift_report"]
```

Legacy package support:

All executable rows require `ContractType.LINEAR` legs and
`carry_model.borrow_rate == 0`, `carry_model.cash_yield == 0`. Nautilus package
validation is controlled backtest validation, not live venue execution.

| Spec | Native event | Native vectorized | Nautilus | Notes |
|---|---:|---:|---:|---|
| `LinearPackageArbSpec` | yes | yes | no | atomic MARKET IOC, one quote, observed closes |
| `BasisArbitrageSpec` | yes | yes | package validation | linear USDM-style legs only today |
| `StatArbPairSpec` | yes | yes | package validation | frozen or rebalance-threshold hedge-ratio pair; dynamic `hedge_ratios` supported |
| `CalendarSpreadSpec` | yes | yes | no | package-style futures spread |
| `FundingArbitrageSpec` | yes | yes | no | funding-enabled leg required |
| `SpotPerpCashCarrySpec` | no | no | no | `schema_only`; real spot plus funding-enabled derivative; no generic legacy execution |
| `IndexBasketArbSpec` | yes | yes | no | requires `target_gross_notional` sizing |

Every valid `SpotPerpCashCarrySpec` requires a real spot leg, so legacy package
validation rejects it with `ARBITRAGE_NATIVE_CURRENCY_REQUIRED`. Real spot
execution requires a separate, explicit `FamilyExecutionSpec` with
`accounting_backend="native_currency_v1"` and `backend="rust"` through the
[existing native-currency family route](upgrades/q121-12/actual_route_examples/README.md#existing-facades-one-financial-owner)
with explicit profile capabilities. Migrate legacy spot specs to typed spot
legs with the correct currency and lot definitions.

Other specs excluded from generic legacy package execution:

| Spec | Required execution scope |
|---|---|
| `CrossExchangeArbSpec` | needs venue/account split, transfer state, borrow constraints, and venue-specific margin |
| `TriangularArbSpec` | needs sequenced path execution, latency, partial-fill propagation, and path PnL |
| `OptionsVolArbSpec` | `specialized_route`: use the [Options Endpoint](#options-endpoint) with `OptionPackageIntent`, not generic package execution |

### Native spot package migration

For `TriangularArbSpec` workflows, bind the three directed spot trades and
their currencies, instruments and account using `FamilyExecutionSpec` with
`family="triangular"`. Supply the typed package request through the existing
facade.

```python
endpoint = QuantBTEndpoint.arbitrage(
    "triangular", family_spec, backend="rust", accounting_backend="native_currency_v1"
)
result = endpoint.simulate(financial_request=financial_request)
```

Use `PackagePlan(policy="sequential", ...)` and `PackageResource` to size each
dependent trade from the prior leg's available net proceeds. An explicit
`CarryBundle` and package borrow and repay nodes model financed `stat_arb_pair`
and `triangular` spot packages in one native account. Borrowing draws the
specified currency on the package clock and uses that currency's principal
limit, effective terms and collateral rules. Closing trades and repaying their
loans are separate actions.

Select `PackagePlan(policy="sim_account_atomic_multi_currency", ...)` for a
modeled local commit of three independent fixed-lot spot trades forming a
directed cycle. The native owner reserves all three legs from the available
wallet before any fill. It commits the quantity, fee and depth changes together
and exposes the actual postings in each currency. A precommit rejection leaves
the prior balances and depth in place. Fees on a participating quote currency
must be fixed across volume tiers at the package's execution frontier. The
provider must advertise `order_package_atomic_multi_currency_v1` before the account opens. This policy
has a local simulation scope. The existing RFQ and modeled spread policies
retain their single-settlement quote contract.

For a modeled triangle funded by its own fills, select
`PackagePlan(policy="sim_account_atomic_net_output", ...)`. The legacy
`TriangularArbSpec` remains schema-only. Use the `FamilyExecutionSpec` route
above and supply one native attempt with three distinct spot limit trades on
one account. The first leg requests fixed lots. Each later leg links directly
to the preceding leg through `after` and a 1/1 `PackageResource` in the currency
actually received. The resource count, lot cap, price bounds and fee rules
bound the next fill. Any unspent amount stays in its physical currency.

Given a sequential plan with these currency links and a fixed-lot entry,
convert its two dependent commands to lot caps before passing it to the same
family endpoint.

```python
from dataclasses import replace

def atomic_net_output_plan(sequential_plan, middle_lot_cap, final_lot_cap):
    entry, middle, final = sequential_plan.nodes
    dependents = tuple(
        replace(node, command=replace(node.command, demand_unit="lots", demand_count=cap))
        for node, cap in zip((middle, final), (middle_lot_cap, final_lot_cap), strict=True)
    )
    return replace(
        sequential_plan, nodes=(entry, *dependents),
        policy="sim_account_atomic_net_output", locus="native",
        target_units=1, maximum_attempts=1, recovery_policy="abandon",
        sweep_currency=None,
    )
```

The native provider must advertise `order_package_atomic_net_output_v1`.
The three fills post at one economic boundary and use actual native fees in
the base or quote currency of each leg. The profile requires fees fixed
across volume tiers on participating quote currencies. If a dependent leg
cannot reserve its size from the preceding leg's net proceeds or cannot fill
that size, the staged fills, fees, balances and depth roll back. Independent
orders keep their fills. In audit, inspect `result.summary()["packages"]` for
`atomic_commits`, `legs` and the account balances. The quantity and fee
receipts come from `result.native.order_execution`. This local profile uses
the simulation clock and available book liquidity.
[Runnable synthetic triangle and rollback cases](../tests/families_q12112/test_triangle_venues.py)

The `1.3.0/0.4.5` release qualified the modeled financed sequential spot
pair, financed sequential spot triangle, and prefunded fixed-lot atomic
triangle. The `FamilyExecutionSpec` matrix row uses the historical
`opt_in_local_source_candidate` label for the shared opt-in facade.
Use the profile limits above and the installed native capability for
admission. [Production verification](../upgrade/implement.md#next-06-production-exit)

```python
matrix = QuantBTEndpoint.arbitrage_support_matrix()
matrix["FamilyExecutionSpec"]
```

Input requirement:

- `spec`: one supported arbitrage spec passed to `QuantBTEndpoint.arbitrage()`;
- `data`: `{symbol: DataFrame}` for all spec legs, or explicit `closes/highs/lows`;
- `signal`: scalar entry/exit series where `0` means flat and sign controls
  package direction;
- `hedge_ratios`: optional per-leg ratio series for dynamic beta/hedge models;
- a package transition requires a finite, positive observed close for every
  leg at the same UTC timestamp. Carry-forward marks can value existing
  positions. Missing rows and NaN closes defer new transitions until all legs
  have an observed close and the signal still calls for the change;
- Nautilus close-bar validation uses unit contract multipliers and preserves
  observed bar volume from OHLCV inputs. Explicit price maps use the
  zero-volume fallback. Market IOC package targets reconcile with actual
  filled inventory. Zero-signal runs produce a flat account on the reporting
  calendar.

Package execution policy:

- `PackageExecutionKind.ATOMIC_ALL_OR_NONE`: the package is preflighted as a
  whole. If margin is insufficient, no leg order is generated and
  `package_rejection_report` records `insufficient_margin_atomic`. Legacy
  routes submit individual leg orders after this check. The prefunded
  atomic triangle in the native-currency family specifies its own all-leg
  commit boundary using executable depth and each prior leg's net output;
- `PackageExecutionKind.BEST_EFFORT`: legs are preflighted sequentially. Legs
  with enough margin can open, rejected legs are recorded as
  `insufficient_margin_best_effort`, and only actual open legs are later closed.
  A refused leg leaves the filled legs unhedged. `arbitrage` tries the missing
  leg again on later bars while the signal holds and margin allows it. `basket`
  does not try again until the signal changes. Check the positions of each leg.

Stat-arb reporting:

- The legacy event and vectorized pair routes size gross notional from the
  specified leg multipliers, with explicit `contract_size` overrides.
  A signal transition waits for a current close in each leg.
- Package margin preflight includes carry posted before order matching on that
  bar. The event route resolves closing quantities against filled positions.
  With zero maintenance, an already negative NAV can still fund a reduction
  of existing positions through a signed debit for execution costs. Opening
  and reversing in deficit remain blocked. Return sampling ends at the first
  nonpositive valuation while the ledger retains the terminal signed NAV.
- `leg_pnl_report`: row-level per-symbol PnL with `role`, `price_pnl`,
  `fill_pnl`, `fee`, `funding_pnl`, `total_pnl`, and `cumulative_pnl`;
- `package_pnl_report`: timestamp-level reconciliation with `leg_pnl`,
  `hedge_pnl`, `spread_pnl`, `fees`, `funding_pnl`, `package_pnl`,
  `equity_delta`, and `pnl_residual`;
- `spread_report`: pair spread/residual computed from the frozen or current
  hedge ratio used by the package planner;
- `beta_drift_report`: hedge-ratio drift diagnostics and threshold breaches;
- funding is charged only to legs marked `funding_enabled=True`, matching the
  rest of the arbitrage package routes.

Current hard guards:

- legacy linear account validation rejects spot legs and nonzero
  `carry_model.borrow_rate` or `carry_model.cash_yield` with `ContractError`
  code `ARBITRAGE_NATIVE_CURRENCY_REQUIRED`;
- schema or sizing validation can reject earlier: inverse/quanto contract
  sizing remains unsupported and invalid model values are not accepted;
- missing, NaN, infinite, or non-positive close data raises `ValueError`.

Basis example:

```python
from quantbt import BasisArbitrageSpec

spec = BasisArbitrageSpec(
    arb_id="BTC_PERP_QUARTERLY_BASIS",
    legs=(
        ArbitrageLeg("BTCUSDT-PERP.BINANCE", ratio=-1.0, role="perp", contract_type=ContractType.LINEAR),
        ArbitrageLeg("BTCUSDT-QUARTERLY.BINANCE", ratio=1.0, role="quarterly", contract_type=ContractType.LINEAR),
    ),
    hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
    sizing_policy=SizingPolicy(
        SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY,
        notional=100_000,
        reference_symbol="BTCUSDT-PERP.BINANCE",
    ),
)

bt = QuantBTEndpoint.arbitrage(
    arb_type="basis",
    spec=spec,
    backend="native_event",
    initial_capital=50_000,
    leverage=5,
    fee_rate=0.0002,
)

result = bt.simulate(data=data_by_symbol, signal=basis_signal)
result.metadata["spread_report"]
result.metadata["package_rejection_report"]
```

Linear package orders and positions are in contracts. With `base_qty_equal`,
the leg weights apply to base exposure. A leg that represents two base units
per contract uses one contract for two base units. The effective multiplier
comes from the leg specification unless `contract_size` explicitly overrides
it. `target_notional_to_base_qty` sizes the reference leg at its observed close
and rounds down to a quantity all active legs can trade on their lot grids.
Gross notional uses `abs(contracts) * contract_size * close` for each leg.

Routing:

- `native_vectorized`: fastest path for supported package specs;
- `native_event`: fill/order diagnostics, package rejection reports, and
  native event margin/liquidation lifecycle;
- `nautilus`: validation adapter for `BasisArbitrageSpec` and
  `StatArbPairSpec` package orders only.

### Same-instrument hedge accounting

The `native_currency_v1` financial owner supports an explicit hedge profile
for a flat opening account with one positive-price linear instrument and one
settlement currency. Long and Short can coexist on the same instrument. Both
legs post to the same cash ledger and contribute their own exposure to gross
initial and maintenance margin.

Use `quantbt.core.financial_hedge.hedge_order_sides` in a root
`CarryBundle` and enable complete financial auditing. For recorded fills,
leave the bindings empty and use `position_fill_by_side`. For scheduled
native orders, bind each order ID to `"long"` or `"short"`. Trade direction
and position side are separate. For example, sell reduce-only on Long
decreases Long and buy reduce-only on Short decreases Short. An amendment
or cancellation keeps the original order's side. Both sides share the
instrument book, depth and physical-account buying power.

```python
from quantbt.core.financial_hedge import hedge_order_sides

hedge = hedge_order_sides(
    account=0, symbol=0, started_at=0,
    sides=((10, "long"), (11, "short"), (12, "long")),
)
```

Each fixing supplied through `funding_entitlement_by_side` refers to one leg.
A payment consumes that entitlement into the shared cash ledger. Payments
available at the same ledger clock must cite one source and its ordered
sequence. Each bill posts in that order. A debit that exceeds spendable cash
fails under the existing account policy.
`maintenance_by_side` binds a maintenance IOC to a declared leg. For
scheduled linear orders on one gross account, set `submit_latency_ns` on
the order profile to model time in flight. This applies to entry orders
too. Positive latency with a side mandate requires
`financial_physical_hedge_maintenance_latency_v1`. Rebuild the typed
financial envelope after changing the profile to refresh the handshake.
An older native wheel without this capability refuses the request.

The exchange rechecks the breach, working orders, direction and authorized
quantity at arrival. If the mandate has changed, expect
`MAINTENANCE_MANDATE_CHANGED`. For example, if an IOC was sent to buy
four lots against Short 6 and an earlier buy leaves Short 3, it cannot
close three under the stale mandate or consume Long inventory. A valid
four-lot mandate may still fill only one lot against one lot of current
depth. An expired dispatch quote cannot fund that fill. Receipt latency
affects when the client sees the result. With streamed mark revisions use
the committed risk report and append mark events under a fixed report policy.

Two scheduled linear traders can share one CrossGross pool with delayed
side-specific maintenance. Declare one hedge binding per account, each on
one instrument with at least one order ID bound to Long or Short. Require
`financial_cross_pool_hedge_maintenance_latency_v1`
in addition to the physical latency capability. An older native reader
will refuse this profile. A collateral-only second account does not qualify.

Give checks at the same availability time distinct positive `microstep`
values. The earliest eligible check submits one IOC. While that IOC is
pending, competing checks expire. Schedule another check to retry after
the IOC terminates, even if the client report is still in flight. Each
attempt revalues the pool and can use only eligible remaining depth.
Cash and fees stay in the executing owner's settlement wallet. A reduction
can be refused if fees make the pooled maintenance shortfall worse. For
example, paying 1 to release 0.60 of maintenance at the mark would increase
an existing shortfall by 0.40.

For two traders competing on one symbol, a GTC reduction can fill after
the IOC is accepted but before its turn to match. The engine checks the
mandate again against committed positions and collateral at that turn.
If the pool has recovered, the IOC ends with `MAINTENANCE_MANDATE_CHANGED`.
Only actual fills consume depth and incur fill fees. A voluntary IOC
does not inherit that cancellation rule. Cancel and amend change the
working order at their effective clock. An amendment specifies the new
total, including lots already filled.

For example, at NAV 10 and maintenance 13.20, one lot closed four ticks
better than mark with a fee of 1 brings NAV to 13 and maintenance to
12.60. A forced close must stop even if two lots of depth remain. With
one tick of improvement NAV stays at 10 and the IOC may consume residual
depth within its original authority.

For a repriced pending SELL in a deficient pool, an authorized delayed
liquidation IOC can coexist with a fixed-lot reduce-only GTC sale on
the same symbol in the other wallet. Multiple such GTCs from either
or both wallets can coexist, with or without that IOC, for two hedge traders
in a delayed linear CrossGross pool with one currency and a single
100% collateral tier. An ordinary IOC has no liquidation authority.
The engine checks every subset of up to eight commitments, including
the candidate. Each reduction must respect the position and wallet.
In each deficient projection it must preserve or improve eligible
collateral without increasing IM or MM. Other repriced pending sales
still require deficit-free baselines.

For a [two-wallet example](../tests/q12116/test_hedge_pool_arrival_fee_bound.py),
take a mark of 60 and a one-lot reduce-only SELL at 61. In this profile
the minimum price improvement of 1 and the maintenance release of 0.60
offset a projected fee of up to 1.60. At 1% of notional, a price band
ceiling of 160 permits that order. At 161 the fee bound rises to 1.61
and the order would deepen the pool deficit. If the accepted order
arrives against a bid at 62, the ledger charges 0.62 for the fill.
An earlier resting GTC on the same depth route needs an eligible trade
print. A new snapshot alone cannot fill it as a taker.

For this two-trader profile, each accepted reduce-only limit GTC
holds its unfilled lots on its own account, instrument and position side.
At dispatch, cap the IOC at the remaining free lots and the authored
limit. For example, Long 4 with three lots held can dispatch at most
one lot. If that GTC fills one lot, Long 3 with two held still has
one free. A later cancel cannot enlarge the dispatched IOC. An effective
increase leaving fewer lots than requested invalidates it. A fully
filled GTC holds zero even while a late edit awaits resolution.
If one wallet has no free lots, a separately authorized check may
still act on the other wallet.

On the quote route, an IOC without a full cash reserve can attempt
an executable slice. If the whole IOC is already unaffordable on
its own, that projection cannot displace a funded GTC. Every actual
fill still has to pay for its own realized loss and fees. At 61 with
a 100 entry and a fee of 1 per fill, closing one lot costs 40 and a
separate two-lot close costs 79. A wallet holding 118 can cover the
first fill and a one-lot IOC slice. It cannot cover the full second
fill using another trader's cash.
See [wallet and position examples](../tests/q12116/test_hedge_pool_close_rights.py).

On an explicit depth book in the same delayed two-trader profile, an
authorized side liquidation IOC can also proceed to matching if its
worst-case cash reserve would exceed the wallet. Recheck the mandate
and margin, then price the executable levels remaining after earlier
orders. The wallet must cover the entire resulting packet, including
each level's fee. Insufficient cash rejects the packet atomically and
preserves depth. A partial fill can result from limited eligible depth.
This exception grants no credit or reserve waiver to voluntary orders.

For example, two one-lot GTC sales from different wallets both execute
on arrival at 63. The second wallet pays 38 including its fee. Its
two-lot IOC at a limit of 61 may then execute at 62 for 77, or once
at 63 and once at 61 for 78. Both books trade four lots for 250. The
second wallet needs 115 or 116 respectively.

A GTC already resting on the book needs an eligible opposing trade
print to fill. A later bid update alone leaves its reserve intact.
With 40 reserved out of 115, the IOC can still close two at 63 for 75.
With only 114, it cannot spend the missing unit from the GTC reserve.
See the [depth and fee tests](../tests/q12116/test_hedge_pool_depth_cost.py).

For a fixed-lot reduce-only GTC in this hedge pool, charge a partial
sweep on arrival as taker. Once the taker pass finishes, a later fill
of that same resting revision requires an eligible opposing trade and
pays the maker fee. The reserve recalculated after a partial fill uses
the maker schedule for the resting lots. A size decrease at the same
price keeps that role. A reprice or size increase gets a new arrival
and can take liquidity again. The authorized liquidation IOC is a taker.
A quote without book state cannot establish this sequence.

For example, a wallet has 156.25 after accounting for funding. Selling
one lot at 61 against a basis of 100 costs 40 including a taker fee of 1.
One resting lot holds 39.25 with a maker fee of 0.25. That leaves exactly
77 to sell two other lots at 62 in one IOC fill. With 156.24 the IOC
cannot spend the resting order's reserve. A higher maker fee must still
pass the pool's deficit checks. Replay the original event tape to
recompute older runs that reported an ambiguous fee role or held a
taker fee for these resting lots.
See the [partial fill and print tests](../tests/q12116/test_hedge_pool_maker_transition.py).

When a price first appears in the book as another GTC arrives, the
older resting remainder has priority over that arrival at the same
price. For example, two sellers have two and three lots left at 61.
With one external lot ahead, a five-lot buy print grants two lots to
each seller. Only the second seller retains a one-lot reserve. Check
fills and cash per wallet because aggregate NAV can hide a priority
inversion. An increase effective on the print loses its old slot and
cannot use that already qualified print. Replay affected tapes from
before the level appeared. See the [shared print tests](../tests/q12116/test_hedge_pool_shared_print.py).

For a [synthetic execution opportunity](upgrades/q121-08/compatibility_notes.md),
`maximum_age_ns` starts at `available_at`. An opportunity observed at
8 and first eligible at 13 can supply a modeled match at 13 for an
order triggered at 9. Never backdate the fill to 8. Use the native
depth route for age limits on observed book levels.

For native depth, measure each price's age from its own `economic_at`.
A bid observed at 20 and available at 23 with `maximum_age_ns=3` is
eligible at 23 and expires at 24. A new ask or trade cannot renew
that bid. This also applies to the depth used for liquidation.
[Order examples and replay guidance](upgrades/q121-09/usage.md#depth-age).

For a BBO, chase or reference-priced slice on the native event-driven
route, set `BboReference.maximum_age_ns` to the longest observation
delay the policy accepts. A price can still be eligible for matching
while too old for a new chase decision. See
[reference age and cancel latency](upgrades/q121-10/policy_examples.md#reference-age-and-cancel-latency).

For client chase and TWAP, a partial fill can arrive before an amend
or cancel response. Keep the latest cumulative fill and wait for the
matching command response before reusing the outstanding quantity.
Check [feedback ordering](upgrades/q121-10/policy_examples.md#feedback-ordering)
and actual working orders even after the strategy deadline.

For quote-sized orders, `maximum_lots` caps cumulative gross lots per
order ID across fills and price amendments. A new TWAP child has its own
lot cap and shares the remaining parent budget. Use the [quote budget
example](upgrades/q121-10/policy_examples.md#quote-budgets-and-lot-caps)
to reconcile fee-inclusive and notional demand before reusing cash.

After a depth gap, keep the live orders and their holds. Supply an
explicit reset snapshot in a new epoch. A delayed trade whose
`economic_at` precedes the new queue estimate cannot consume even one
lot ahead of your orders. Within a price level, only orders already
queued when the trade occurred may participate. Execution still waits
for `available_at`, and a cancellation effective by execution can
remove a previously eligible order. See [recovery examples](upgrades/q121-09/queue_latency_limits.md#delayed-trades-after-a-depth-gap).

A size decrease keeps priority. Increasing the total or changing the
price gives the amendment new priority at its effective time. At mark
60, NAV 10 and maintenance 13.20, two resting one-lot sales at 61 each
pay a fee of 1. NAV stays at 10 and maintenance falls to 12. A two-lot
liquidation can use the remaining depth. A funding credit of 2 posted
before that match brings NAV to 12 and stops liquidation, even if the
client receives the credit later. See the [single GTC](../tests/q12116/test_hedge_pool_manual_frontier.py)
and [multiple GTC tests](../tests/q12116/test_hedge_pool_gtc_ladder.py).

BAR1M models its own linked detection and arrival clocks. Separate authored
business responses and portfolio stress are outside this delayed hedge
profile. See the [single-account cases](../tests/q12116/test_delayed_physical_maintenance.py)
and [two-trader examples](../tests/q12116/test_delayed_hedge_pool_race.py).

Read `position_side` in native position, posting and funding-entitlement audit
rows. Terminal native position arrays expose `position_sides` (1 for Long,
2 for Short) alongside the real account and instrument keys. Risk units include
side labels alongside their quantities. Use `position_side_lots` in the
typed hedge risk point and `known_position_count_by_side` on a received
order view. The two-key received quantity is the signed net.
`collect_bound_hedge_audit_pages` validates the retained journal and actual
dispatch clocks. APF order evidence keeps the committed side and the client
receipt cutoff. Episode reduction still requires a qualified side-aware
attribution contract.

Stream checkpoints use `QBTFC003` for hedge roots. One-way roots retain their
existing wire format. Hedge requests negotiate both
`financial_physical_hedge_v1` and `financial_physical_hedge_readback_v1`.
For a shared settlement pool, bind a `CrossMarginRiskProfileV1` to every
declared account with the same pool ID and select one hedge trader in the
order-side setup. This composition requires `financial_cross_pool_hedge_v1`.
Both legs contribute gross position requirements. Each fee, funding bill,
reserve and liquidation fill posts to the trading account. Collateral members
retain their physical cash. Read pooled requirements and shortfall in
`margin_pools` and physical amounts by account and side.

For an ordinary modeled or recorded pool with multiple traders or linear
settlements, supply one `hedge_order_sides` binding for every trading
account and symbol. Set `binding_index` to contiguous values starting at
zero, and keep order IDs unique across the root. Recorded trades use the
native instrument ordinal as the binding symbol. The roster negotiates
`financial_cross_pool_hedge_roster_v1`. Declare collateral schedules and
reporting FX for each currency. The pool adds eligible collateral and
margin in its reporting currency. Funding source sequence applies within
each physical settlement wallet. Fees and realized cash still post in
the currency and wallet of the order owner.
For modeled BAR1M, select an explicit OHLC or OLHC path and the active
maintenance inputs. Bind the native Long bracket order IDs and every callback
order to its physical leg with `hedge_order_sides`. An ordinary Short limit
can work while the Long bracket is active. Bind an immediate maintenance
check to its position with `maintenance_by_side`. Executable IOC depth must
come from the qualified quote source. A shared pool can add one collateral-only
member. Use `funding_entitlement_by_side` for each leg and retain the independent
trade, mark and FX sources. Each leg can fix once in a minute. Due bills from
the same funding source follow their native source sequence. The ledger books
at the sealed close and feedback remains private through its receipt frontier.
This profile requires `bar1m_physical_hedge_v1` and retains `QBTFC003`
checkpoints. BAR1M remains opt-in.

For two brackets, bind a native Long task and a native Short task, including
their disjoint parent, child and command namespaces. The two tasks share the
same modeled path and depth budget. Each protection fill retains its own
parent activation receipt. This requires `bar1m_physical_hedge_dual_bracket_v1`.
This binding covers opposite physical sides. Two strategies on the same
side cannot obtain independent protection rights by assigning distinct IDs.
When replaying a thin minute, count entries and exits against one volume
budget. A stop can trigger after the budget is exhausted. Its unfilled
limit can execute on a later eligible visit, at that visit's price. Check
the [two-minute examples](../tests/q12116/test_dual_bracket_rebound_capacity.py)
for a rebound with two outstanding exits. Reconcile the settlement wallet
first, then convert cash and unrealized PnL at the reporting FX rate.

For an isolated hedge delayed across closes, declare a quote-free
`bar1m_maintenance_detection` followed by a `maintenance_by_side` IOC in a
later covered minute. Bind both order IDs to the same physical side.
The engine latches the breach, then rechecks the latest mark, FX and
executable depth at arrival. The pair requires
`bar1m_physical_hedge_delayed_maintenance_v1`.

For two traders on one modeled BAR1M instrument, set
`Bar1MCloseInputsV1.cross_margin_pool_id` and give the second account its own
`hedge_order_sides` binding with `binding_index=1`. The primary account owns
the native bracket. Both traders share modeled minute volume, while the
ledger posts each fill and fee to its physical account. This profile needs
`bar1m_physical_hedge_pool_roster_v1`. Add a quote-free detection and linked
IOC on the same account and side for delayed pooled maintenance, which
requires `bar1m_physical_hedge_pool_delayed_maintenance_v1`.
[BAR1M profile](ohlcv_execution.md#physical-hedge-traders-and-delayed-maintenance-on-one-market)

Use the ordinary profile for one-way reversal. Recorded order reports, legacy
observation plans, packages and dated product lifecycle have separate hedge
capabilities and acceptance gates.
[Hedge guide and literal oracles](../upgrade/QUANTBT_HEDGE_MODE_SAME_INSTRUMENT_GUIDE_VI.md).


### Declared joint portfolio margin

Use a typed financial envelope and a `PortfolioMarginRiskProfileV1` for
each member of a declared pool. Provide the member's collateral tier
schedule and the same pool-level IM/MM parameters on every member. Supply
joint `RiskScenario` frames with explicit stressed marks and FX, timestamps,
age limits and collateral factors. The native owner aggregates members'
NAV and eligible collateral per scenario before selecting the worst loss.
Floors and add-ons apply once per pool. Cash, debt, fees and positions stay
with their physical account.

Read `risk.actual.margin_pools` from the result summary for pooled
requirements, shortfalls and scenario losses. Declared completion paths
carry the same pool view. For ordinary modeled orders, select
`OrderRiskObservationPlanV2`. Admission checks the working orders'
remaining exposure and each candidate on that same ledger. Actual risk
uses committed mark and FX. Stressed prices retain their declared source
times and age limits. An explicit immediate maintenance IOC is assessed
against pooled margin. An unwind that worsens the deficit is refused.
For dated venue formulas and policy, exact venue PM requires the
corresponding qualified authority. BAR1M, hedge PM and managed product
orders have separate profile requirements.

For readback using venue formulas, call
`portfolio_risk_snapshot(account=..., required_profile="venue_pm",
venue_evidence=...)` with a dated `OkxPortfolioMarginEvidenceV1` or
`BinancePortfolioMarginEvidenceV1`. Use `venue_portfolio_ledger_sha256` to
bind the capture to the executed net-mode valuation inputs, ledger and
working order snapshot at its cutoff. A cold restore of the same state
retains the binding.
The result reports adjusted equity, IM, MM, the ratio when MM is positive,
and the components used. Native trade admission still uses the configured
execution policy. The supplied venue components need their own provenance
for a venue-parity claim.
[Policy definitions and source dates](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#policy-venue-ghi-nhận-ngày-2026-12-06)
[Guide and literal oracles](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md)

### Modeled venue portfolio margin admission for one linear perpetual

Use `VenueLinearRiskProfileV1` on the ordinary Rust financial order
endpoint with `OrderRiskObservationPlanV2`. Set the same profile on
`order_bundle.initial_risk` and the terminal `risk_request`. Declare
one net account, one linear instrument, settlement cash, and a separate
USD risk numeraire. Supply authoritative modeled mark/settlement index
prices and their clocks through the existing committed price inputs.

- `BinanceLinearVenuePolicyV1` applies declared USD-M notional brackets
  and the configured initial rate. Marginal collateral tier bounds are
  in USD and apply to signed net cash plus UPL. Above the new-order
  threshold, the usual margin and spendable rules still apply. At or
  below uniMMR 1.2, new orders require reduce-only.
- `OkxLinearVenuePolicyV1` projects one risk unit using declared linear
  shocks and basis, depeg and minimum charges. The minimum charge is
  limited to the configured band. The profile reports MR1, MR4, MR6,
  MR7 and MR9, alongside initial and maintenance margin.

Both policies negotiate `financial_venue_linear_admission_v1` and
use the native working-order completion checks. Call
`portfolio_risk_snapshot(account=..., required_profile="venue_linear")`
for the typed retained risk point. The retained risk
unit reports committed mark and index, position notional, component
values, source hash and resolved policy hash. The account owner still
posts actual fills and fees. The qualification covers simulated
linear perpetual orders with explicit policy provenance.
[Profile scope and tests](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp8--admission-native-theo-profile-venue-tuyến-tính)

### Account-level modeled portfolio margin

Use audited financial execution with committed V2 price observations.
Supply immutable source and resolved-policy hashes and declare margin
currency, collateral schedules, mark age and asset index age. The
normal matching and account ledger own fills, premium, fees and cash.

- `BinanceAccountRiskProfileV1` covers a net account with USD-M linear
  derivatives, multiple collateral assets and Cross Margin spot orders.
  The risk point reports Open Loss on working spot orders and initial
  and maintenance margin for both derivatives and actual principal plus
  interest. Borrow must have native carry terms and pass account risk.
  At uniMMR ≤ 1.05, an explicit ordinary reduce-only maintenance IOC
  can use its own execution opportunity. Use
  `portfolio_risk_snapshot(account=..., required_profile="binance_account_margin")`.
- `OkxOptionsRiskProfileV1` covers a net derivatives account with
  linear and premium-settled contracts. Declare risk unit membership,
  a grid of scenario marks at the anchor cutoff and each first-band
  reduction cost. The engine computes MR1–MR7 and MR9 per unit on
  native positions and sums unit margin across the account. It rejects
  admission when a committed mark or index no longer matches the
  qualified grid, or the modeled reduction cost exceeds its band.
  An explicit ordinary reduce-only IOC can reduce a position at the
  100% maintenance threshold. Use
  `portfolio_risk_snapshot(account=..., required_profile="okx_options_margin")`.

These capabilities qualify modeled orders and declared IOC execution.
Venue parity requires matching account policy, valuation and execution
evidence. See [HP9 scope and tests](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp9--composition-bar1m-và-portfolio-margin-cấp-tài-khoản).

#### Dated stress, COIN-M holdings and staged closeout

- `OkxAccountRiskProfileV1` consumes a timeline of qualified stress
  frames. `okx_black76_stress_frame` prepares observed forward,
  volatility and rate inputs using the existing Black-76 calculators
  for quote and base premiums. Native valuation selects the dated frame only when its
  marks and asset indices match committed observations. The report
  includes the grid clock, held spot actually used and the initial
  and maintenance components of MR8. The account checks stress with
  and without spot offsets across reachable working-order completion
  states. A scoped native borrow quota can support fixed-lot resting
  spot sells with quote-currency fees. Their uncovered amount appears
  as `MR8_potential_usd`. Fill posts only the amount actually drawn,
  and effective cancel releases the unused quota.
- `quantbt.options.venue_iv.fit_okx_option_summary_iv` fits a dated
  surface from one OKX option family using mark volatility or
  synchronous bid and ask volatility. Pass the fitted input into
  `okx_black76_stress_frame`. Interpolation uses total variance within
  the supplied strike and expiry coverage.
  [OKX option market data](https://www.okx.com/docs-v5/en/#rest-api-market-data-get-option-market-data).
- `financial_binance_coin_m_account_margin_v1` includes existing net
  inverse positions in the same Binance account assessment. Use the
  `inverse_settlement_notional` schedule with cap and deduction in
  settlement coin. Native UPL, IM and MM use reciprocal mark
  arithmetic and the asset index. Ordinary spot and USD-M orders
  share the resulting admission budget. A COIN-M binding can execute
  fixed-lot IOC/FOK at one declared tick or on a declared band.
  A band with distinct positive bounds also supports fixed-lot GTC,
  partial fills, amend and cancel. Fees and realized PnL settle in coin.
  Reserve accounts for the price floor and partial-fill rounding.
- `bind_venue_liquidation_sequence` turns an ordered list of permitted
  quotes into modeled account closeout steps. The native owner
  applies its venue threshold, uses only the quote bound to that
  step, and rechecks account risk at each step. The Binance
  quote-bound route cancels working Cross Margin spot orders at the
  threshold, releases their reserves, and checks recovery before
  attempting the futures IOC. Quote replacement, unavailable
  observations, and recovery can leave a step unfilled.

[HP11 acceptance and scope](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp11--pending-risk-coin-m-resting-orders-và-dữ-liệu-venue).

#### Qualified borrowing and venue closeout

- `OkxAccountRiskProfileV1(derivative_mr8=True)` includes native
  settlement equity, marked derivative positions and estimated fees
  of uncompleted orders in the MR8 envelope. It exposes
  `MR8_derivative_deficit_usd`. Liquid cash and reserve checks
  continue using the native ledger at execution.
- `quantbt.core.okx_carry.okx_forced_repayment` binds authorized
  native conversion amounts and a loan clock. Above the declared
  interest-free limit, native repayment pays interest before
  principal. It commits the conversion and repayment together.
- `bind_okx_liquidation_phases` accepts declared DDH1, DDH2 and
  basis opportunities in venue stage order. DDH requires the
  corresponding risk component to dominate. DDH2 also needs an open
  option in the selected risk unit. Basis requires
  both expiry legs to qualify and complete in the same native
  transaction.
- `quantbt.core.binance_closeout.allocate_binance_post_ioc` uses
  named fund capacity before ADL. `bind_binance_closeout_receipts`
  joins the plan to independently supplied paired facts for
  canonical native replay. The caller supplies bankruptcy price,
  fund budget and the qualified counterparty snapshot.
- `quantbt.options.venue_iv` compares an existing calibration with
  disjoint, same-generation public OKX marks within the fitted
  coverage. The receipt carries per-node residuals and input hashes.

[HP12 qualification and scope](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp12--mr8-forced-repayment-và-các-bước-venue).

#### Credit at execution and closeout selection

- Use `OkxAccountAutoBorrowProfileV1` for qualified ordinary fixed-lot
  linear limit IOCs. Current settlement borrow terms
  authorize credit. The native fill creates only the principal needed
  by actual postings for loss and fees, up to the available quota.
  The order keeps its owned reserve and passes margin preflight.
- Set `include_unrealized_loss=True` in `okx_forced_repayment` with
  auto-borrow off. The conversion uses the native marked linear exposure
  and the interest-free quota. A conversion covering UPL adds real
  settlement cash and preserves the mark on the position. Existing
  interest and principal may be repaid from the converted proceeds.
- Use `OkxLiquidationSearchV1` with `bind_okx_liquidation_phases` to
  supply a finite roster of time-qualified quotes and size bounds.
  Native chooses the executable DDH or basis hedge by maintenance
  headroom and phase stress. A basis proposal must cover both matched
  underlying quantities and commit atomically.
- Use `binance_takeover_scope` and `binance_takeover_mandate` with
  maintenance IOC authority and an audited order session. Carry inputs
  supply the post-IOC identity, named settlement fund, bankruptcy price
  and candidate counterparties. Native checks positive-cap counterparties
  against the ledger before screening and ranking them. Inconsistent facts
  reject the whole takeover. Allocation uses shared fund coverage first.
  For a native-verified IOC digest, read
  `session.binance_ioc_receipt_sha256(maintenance_event_id)` after delivery
  from `NativeFinancialStreamSessionV2`, then build the mandate with
  `verify_native_ioc_receipt=True`. The native stream checks that digest
  before posting. The default mandate carries the caller's evidence digest.
- `quantbt.options.venue_iv_parity` compares disjoint holdouts with
  separately identified public mark price and Greeks. The strict default
  requires equal observation clocks. An explicit tolerance admits
  a sensitivity run and preserves discrepancies in the result.

[HP13 qualification and scope](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp13--credit-tại-fill-upl-và-chọn-closeout).

#### Working and depth-book credit

Use `OkxAccountWorkingCreditProfileV1` from `quantbt.core.risk`
for audited fixed-lot linear limit orders with same-settlement fees.
GTC reserves owned cash and uses the remaining completion bound against the
account's shared settlement credit. The completion envelope checks each
subset of working orders, using the same wallet and live borrowing terms.
Admission uses the conservative completion bound before matching. Actual
level prices and realized postings determine the credit drawn.
Acceptance, amendment and cancellation release or replace the reservation.
The native journal draws principal at execution. Admission also checks
the working credit needed at the projected position basis after the
candidate fill. Loss of credit authority blocks projections that need that
loan, and the risk report retains the rejected completion. Each actual fill
checks its own funding at execution. Book execution can use synthetic or observed
L1/L2 inputs. An eligible multi-level match retains each fill's price and
fee, and commits the posting and consumption together. Future fills for a
standing book order use the maker schedule. Ordinary non-post-only GTC
opportunities require identical maker and taker schedules for preflight.

[HP14 qualification and scope](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp14--credit-cho-gtc-và-depth-book).

#### COIN-M funding and OKX option expiry

- A `BinanceAccountRiskProfileV1` replay can post COIN-M funding using
  an explicit entitlement and fixing mark. The native ledger uses the
  signed position at the fixing, multiplies its contracts by their
  face value, and divides by the fixing mark before applying the
  rate and rounding in settlement coin. A later correction posts
  the difference once against the same entitlement. Discovery of a
  fixing after a trade retains the position at the fixing cutoff.
  [Binance funding rules](https://www.binance.com/en-AE/support/faq/detail/360033525031).
- For one inverse contract, one trader and distinct reporting and
  settlement currencies, use `hedge_order_sides` with scheduled
  ordinary orders and `funding_entitlement_by_side` for each open
  side. Initial and maintenance margin use the sum of absolute side
  sizes. Funding uses each side's signed size and shares the coin
  wallet. Supply bill order and source clocks in the carry tape.
  This profile covers ordinary fills, scoped reduce-only and
  checkpoint replay. Maintenance takeover and detached attribution
  keep their existing profile limits.
- With `OkxOptionsRiskProfileV1` and scheduled ordinary orders,
  use a `ProductBundle` to declare a cash-settled call or put, its
  final fixing, an expiry retirement with pending settlement, and
  the subsequent payment. The trade cutoff closes the option to
  new orders. Retirement releases working-order reserves and
  creates the payable or receivable, with its own report clock.
  Payment settles the claim and any explicit fee in the option's
  settlement currency. The original stress observation remains
  subject to its freshness policy. The expired option contributes
  zero position exposure after retirement.
  [OKX option exercise rules](https://www.okx.com/en-us/help/iv-introduction-to-delivery-exercise-rules-6-20-2022).


## Multi-Symbol Portfolio

Use this for a position matrix across many symbols.

See the [account correctness repair and metric migration](portfolio_review/REPAIR_REPORT.md)
for supported account/fill contracts, corrected contract multipliers, funding
interval aggregation, risk reductions and exact cost attribution. Generic
portfolio executes gross-cross netting targets at close; unsupported isolated,
hedging and alternate fill clocks raise explicitly. `native_portfolio` remains
Numba-owned; the Rust shared-account helper is a separate declared route.

```python
bt = QuantBTEndpoint.portfolio(
    portfolio_mode="longshort",
    initial_capital=1_000_000,
    leverage=1,
    alloc_per_trade=50_000,
    asset_type="crypto",
    use_funding=False,
    fee=0.001,
)

result = bt.backtest(
    positions=positions_df,       # columns are symbols
    data=data_dict,               # {symbol: OHLCV DataFrame}
)
```

Input requirement:

- `positions`: DataFrame with DatetimeIndex and symbol columns, or
  `{symbol: Series}` with unique symbol IDs;
- `data`: `{symbol: OHLCV DataFrame}`;
- The call's `symbols` or the endpoint's configured `symbols` sets the universe
  and its order. Positions must cover that exact universe. Without a declared
  universe, direct runs order the submitted position IDs lexically, while a
  prepared context fixes the universe from its market inputs in lexical order.
  Pass `symbols` when preparing only a subset of the supplied market data.
  Directional ties use the first eligible symbol in this order.

A prepared close-target portfolio owns its full calendar, prices, funding
and tradability for the declared policy. Reuse validates every timestamp.
When a backend caller supplies market inputs alongside prepared arrays,
those inputs must match the state being reused. Prepare again for a new
calendar or market inputs.

Supported portfolio modes:

- `longshort`: use positive and negative signals;
- `market_neutral`: balance long and short books where supported;
- `directional`: directional allocation workflow;
- `equal_weight`: equalize active symbols.

Alternative explicit price maps:

```python
result = bt.backtest(
    positions=positions_df,
    closes=closes,
    highs=highs,
    lows=lows,
    datetime_index=positions_df.index,
)
```

Routing:

- backend: `native_portfolio` by default;
- backend: `legacy_portfolio` for historical compatibility/reproduction;
- engine: `PortfolioBacktestEngine`.

Native portfolio route:

```python
result = QuantBTEndpoint.portfolio(
    portfolio_mode="market_neutral",
    backend="native_portfolio",
    hedge_type="signal_notional",
    alloc_per_trade={"BTC": 50_000, "ETH": 50_000},
    initial_capital=1_000_000,
    leverage=3,
    slippage_bps=2.0,
).backtest(
    positions=positions_df,
    data=data_dict,
)
```

Native portfolio supports modes `longshort`, `market_neutral`, `directional`,
`equal_weight`, `risk_parity`, and `beta_neutral`.

Supported sizing modes are `signal_notional`, `signal`, `notional`, `unit`,
`%_equity`, `target_weight`, `target_units`, `target_notional`,
`fixed_notional`, `gross_exposure`, and `net_exposure`.

Sizing semantics:

- `%_equity`: signal times `alloc_per_trade` fraction of live equity;
- `target_weight`: signal is direct portfolio weight per symbol;
- `gross_exposure`: raw signed signal is normalized to target gross exposure
  `equity * alloc_per_trade`;
- `net_exposure`: raw signed signal is normalized to target net exposure
  `equity * alloc_per_trade`. The net must exceed \`1e-12\` of the
  sum of absolute signals in magnitude. A more closely offset vector resolves
  to a flat target;
- `target_notional`: input matrix is signed notional;
- `target_units`: input matrix is explicit contracts/units.
- `unit`: per-symbol allocation is converted to contracts at the first
  eligible execution price and stays anchored there.

The default and legacy close-target backends use `InstrumentSpec.contract_size`
when the caller omits the multiplier. An explicit scalar or per-symbol
`contract_size` takes precedence for the symbols it covers. A symbol with
neither value retains the public portfolio default of one unit per contract.

`risk_parity` uses inverse rolling volatility from close returns
(`risk_lookback`, default `60`). `beta_neutral` uses optional
`betas={symbol: beta}`; if omitted, beta defaults to `1.0`, making it a basic
dollar-neutral beta constraint.

`dca_ladder` remains on the DCA/grid engine because it requires intrabar
grid-trigger fills.

Execution and accounting semantics:

- portfolio is a vectorized close-to-close engine; it does not claim intrabar
  portfolio fills;
- QuantBT does not shift the signal matrix. Strategies must pass already-causal
  targets;
- `fee_rate` is canonical one-way. Legacy `fee` is round-trip and is converted
  at the endpoint boundary only;
- metadata records `canonical_one_way_fee_rate`;
- `slippage_bps` is the source of truth for native portfolio slippage;
- legacy `slippage` is accepted for compatibility and converted to
  `slippage_bps`, but new code should prefer `slippage_bps`;
- turnover is based on accepted traded delta:

```text
delta_qty = accepted_target_qty - previous_qty
turnover_notional = abs(delta_qty) * execution_price * contract_size
```

- reversal `+1 -> -1` therefore records two units of traded turnover;
- fees, slippage, turnover, symbol PnL, and rebalance reports are all derived
  from the same accepted `delta_qty`;
- buying-power checks use post-fee/post-slippage equity, including gross-neutral
  reversals. A risk increase requires equity strictly above positive
  maintenance margin before any trade or fee posts.
- with zero maintenance margin, negative equity after marking and funding
  puts the portfolio in reduce-only mode for the rest of the run. Eligible
  reductions book at the declared close and the deficit remains in NAV.
  Result metadata records the first insolvency bar and ending deficit.
- the public portfolio result exposes posted `fees` and signed `funding`.
  Positive funding is a debit and negative funding is a credit.

Tradability and missing-data policy:

- leading missing prices are not tradable;
- non-tradable/stale symbols cannot be rebalanced on that bar;
- existing positions may still mark to the last valid close when available;
- for equity-sized targets, the carried mark can determine whether a target
  already matches the inventory. Only a fresh close can authorize a nonzero
  delta. A required stale trade still blocks the shared rebalance;
- the close-target portfolio routes retain the actual observation time of
  each quote and range. A missing bar can use a carried close for valuation.
  Its stress evaluation uses that mark for the missing range. The default and
  legacy close-target backends use the close for any nonfinite, nonpositive,
  or inverted range endpoint;
- `market_neutral` requires both long and short sides. If one side is missing,
  the target is zeroed instead of becoming accidental directional exposure;
- if lot rounding would leave only one side on a risk-increasing
  market-neutral rebalance, admission rejects the rebalance before posting.
  A rebalance that only reduces existing positions can leave residual
  exposure, which is reported from accepted quantities;
- each symbol must have unique target timestamps. A missing update carries
  the previous target input. An explicit `NaN` supplies a flat target.
- `risk_parity` is causal: rolling volatility uses only past/current close
  returns and warm-up bars with insufficient observations target zero exposure.

Native portfolio metadata includes:

```python
result.metadata["slippage_series"]
result.metadata["slippage_total"]
result.metadata["slippage_bps"]
result.metadata["canonical_one_way_fee_rate"]
result.metadata["rebalance_report"]
result.metadata["symbol_pnl_report"]
result.metadata["portfolio_reconciliation_report"]
result.metadata["run_config"]["fees"]["applied_fee_source"]
```

Native portfolio report levels:

```python
result = QuantBTEndpoint.portfolio(
    portfolio_mode="longshort",
    backend="native_portfolio",
    report_level="full",      # full | standard | minimal
).backtest(
    positions=positions_df,
    data=data_dict,
)
```

- `full`: default and backward compatible. Keeps all stakeholder/audit tables,
  including target/accepted notional, exposure, symbol PnL, risk reports, kernel
  symbol PnL, and rebalance report.
- `standard`: keeps core audit tables such as target/accepted notional,
  exposure, funding-rate report, and symbol PnL, but omits selected expansion
  tables.
- `minimal`: keeps accounting-critical result surfaces only: equity, returns,
  positions, closes, fees, funding, margin, diagnostics, target/accepted units,
  totals, and config metadata. Use it inside optimizers or service loops, then
  rerun the chosen portfolio with `report_level="full"` for final audit.

Core accounting is identical across report levels; only metadata artifact
construction changes.

Prepared service context for repeated portfolio replays:

```python
endpoint = QuantBTEndpoint.portfolio(
    portfolio_mode="market_neutral",
    backend="native_portfolio",
    hedge_type="signal_notional",
    report_level="minimal",
)

ctx = endpoint.prepare_service_context(data=data_dict, symbols=["BTC", "ETH"])

for positions in candidate_position_matrices:
    result = ctx.backtest(positions=positions)
```

This opt-in helper normalizes and packs the market tape once, then reuses
validated prepared arrays for repeated service/WFO-style runs. It does not alter
normal `.backtest(...)` behavior. Use it when the OHLC/funding tape is fixed
and many candidate position matrices are replayed. Rerun the selected candidate
with `report_level="full"` for stakeholder audit artifacts.

Experimental Nautilus portfolio validation:

```python
result = QuantBTEndpoint.portfolio(
    backend="nautilus",
    hedge_type="signal_notional",
    alloc_per_trade={"BTCUSDT-PERP.BINANCE": 50_000, "ETHUSDT-PERP.BINANCE": 50_000},
    initial_capital=1_000_000,
).simulate(
    positions=positions_df,
    data=data_dict,
    symbols=["BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"],
)
```

This route compiles position-matrix transitions into per-symbol market delta
orders and replays them in one Nautilus venue/account. Phase 11D compiles
Nautilus orders from the native portfolio `target_units_report`, so portfolio
mode transforms such as `market_neutral`, `directional`, and `equal_weight` are
included before validation. The run attaches
`result.metadata["portfolio_nautilus_validation_report"]`.

Supported sizing modes follow `native_portfolio`: `signal_notional`, `signal`,
`notional`, `unit`, `%_equity`, `target_weight`, `target_units`,
`target_notional`, `fixed_notional`, `gross_exposure`, and `net_exposure`.
`dca_ladder` remains on the DCA/grid endpoint.

## Nautilus Validation

Use this for smaller high-fidelity validation runs through the optional
NautilusTrader adapter. It is not the fast path for broad parameter sweeps.

```python
from quantbt import QuantBTEndpoint, export_nautilus_report_bundle
from quantbt.adapters.nautilus import NautilusBackendConfig

bt = QuantBTEndpoint.nautilus_validation(
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    hedge_type="signal_notional",
    use_pyramiding=True,
    fee_rate=0.0002,
    use_funding=False,
    nautilus_config=NautilusBackendConfig(
        timeframe="1h",
        starting_balance=20_000,
        trade_notional=10_000,
        close_positions_on_stop=False,
    ),
)

result = bt.simulate(
    data=df,
    signal_col="pos_weight",
    symbols=["ETHUSDT-PERP.BINANCE"],
    show_order_logs=True,
    order_log_mode="fills_only",
    order_log_limit=300,
)

fills = bt.fills_report
result.show_metrics()

report_dir = export_nautilus_report_bundle(
    result=result,
    output_dir="reports",
    strategy_id="eth_validation",
    make_quantstats=True,
    quantstats_periods_per_year=365,
    print_fills=False,
)
```

Requirements:

- `nautilus-trader` installed in the active Poetry environment;
- current adapter supports Binance USDT perpetual validation instruments:
  `BTCUSDT-PERP.BINANCE`, `ETHUSDT-PERP.BINANCE`, `BNBUSDT-PERP.BINANCE`,
  `SOLUSDT-PERP.BINANCE`, `DOGEUSDT-PERP.BINANCE`, `ARBUSDT-PERP.BINANCE`,
  and `LINKUSDT-PERP.BINANCE`;
- shorthand symbols such as `ETHUSDT`, `SOL`, and `ARP` are normalized where
  possible;
- single-symbol sizing modes supported today: `signal_notional`, `notional`,
  `unit`, and `%_equity`; pass either `hedge_type=` or `sizing=` to the
  endpoint factory;
- `use_pyramiding` is controlled at the endpoint level and forwarded into the
  Nautilus strategy adapter. `False` snaps raw signals to `-1/0/1`; `True`
  preserves fractional scales such as `1.4` in `%_equity` sizing;
- `%_equity` native-vs-Nautilus comparisons must align semantics before
  interpreting performance differences. Native legacy `fee=` is round-trip and
  is halved internally, while Nautilus `fee_rate=` is currently metadata for
  reporting and the signal adapter uses the Nautilus instrument fee model.
  Custom endpoint slippage and funding are also not applied by the current
  Nautilus signal-series adapter. For endpoint runs, Nautilus matcher prices
  own execution. `run_config.requested_execution` retains the requested
  external slippage. The effective execution config and bundle report show
  zero external slippage applied to fills.
- for crypto fractional trading, use the same shared venue quantity constraints
  as native backends: `qty_step`/`lot_size`/`slot_size`/`min_qty`/
  `min_notional`. `contract_size` is a PnL and notional multiplier, not the
  Binance lot size. Do not set `contract_size=0.001` just to allow fractional
  ETH/BTC orders.
- for DCA/grid, explicit orders, pair trading and multi-symbol portfolio
  validation, select the corresponding route and check its capability limits.
  [Nautilus support matrix](#nautilus-support-matrix)
- OHLCV data is converted to Nautilus external bars;
- signal is a single-symbol target series.
- `simulate(show_order_logs=True, order_log_mode="fills_only")` prints a
  bounded execution trace from Nautilus fills/orders. Supported modes are
  `fills_only`, `order_events`, and `bars_debug`; use `order_log_limit` to cap
  output for long multi-year intraday runs.
- `export_nautilus_report_bundle(...)` writes raw Nautilus account/order/fill/
  position reports, normalized trade logs, a run manifest, equity/returns CSVs,
  `config.json`, and optional QuantStats daily HTML. `config.json` is filled
  from endpoint/result metadata even when no explicit `config=` is passed. The
  report config uses grouped fields such as `effective_account`,
  `effective_sizing`, `effective_fees`, and `effective_execution` so there is
  one clear effective view; extra `config={...}` values are saved under
  `annotations` and do not override execution metadata. QuantStats uses daily
  equity returns by default with
  `quantstats_periods_per_year=365` for crypto.

Diagnostic helper for `%_equity` comparisons:

```python
diag = bt.nautilus_pct_equity_diagnostic(
    data=df_result,
    signal_col="pos_weight",
    native_fee_round_trip=0.0005,
    native_use_funding=True,
    native_slippage=0.0002,
)

display(diag["checks"])
display(diag["signal"]["transition_report"].head())
```

Use this before comparing `QuantBTEndpoint.pct_equity(...)` with
`QuantBTEndpoint.nautilus_validation(hedge_type="%_equity", ...)`; it reports
signal transition count, Nautilus order/fill count, fee/slippage/funding
semantic differences, and Binance quantity-step constraints.

Nautilus metadata:

```python
result.metadata["orders_report"]
result.metadata["fills_report"]
result.metadata["positions_report"]
result.metadata["use_pyramiding"]
result.metadata["orders_count"]
result.metadata["fills_count"]
result.metadata["positions_count"]
```

Routing:

- backend: `nautilus`;
- engine: `BacktestEngineV2` with Nautilus adapter.

## Walk-Forward

Feature-branch QMS-02: optional `optimization_config["sampler_config"]` accepts
the canonical `SamplerConfig` or a mapping for TPE legacy, multivariate/group
TPE, CMA-ES and Sobol. Omitted config preserves the existing trajectory.
See [WFO sampler syntax, constraints, warm-start and telemetry](meta_selection/SAMPLERS.md)
and the [complete runnable example](../examples/wfo_samplers.py). This addition
is not yet published in core 1.1.1; it does not enable meta-selection, change
the endpoint signature, objectives or financial execution contract.

Later feature-branch PRE-E06-04 adds opt-in `SamplerConfig.sobol_policy` and
`flat_selector="feasible_support_projection_v1"` through the same configuration.
Read [exact versioned geometry, route limits and continuation](meta_selection/CONDITIONAL_POLICIES.md).
Old defaults/guards remain; installed-final-source proof is tracked in
[PRE-E06-06](meta_selection/PRE_E06_06_REPORT.md), independently of publication.

Feature-branch QMS-03 adds an internal, opt-in original-result observer and
causal history foundation, **not** a public meta-selection parameter. Normal
endpoint calls retain their existing search, selection, financial execution
and result tables, with no new history/panel work. See
[history/descriptor/label contracts](meta_selection/HISTORY.md) and the
[phase report](meta_selection/QMS03_REPORT.md). QMS-04 now implements internal
[origin-sum Ridge, Q guard and model/decision bundles](meta_selection/MODEL.md),
with tested versioned native numeric candidate blocks and explicit baseline
NumPy fallback. It does not activate a public selector, alter financial backend
resolution or add an endpoint argument. Public active/shadow WFO integration
was separately gated QMS-05 work; see the [QMS-04 historical evidence](meta_selection/QMS04_REPORT.md).

Feature-branch QMS-05 now supports
`optimization_config["meta_selection"]={"mode": "shadow" | "active", ...}`
on `mode_4_is_only_robust + per_fold_causal`, with scalar endpoint original-result
or QMS-06 qualified original-pass prepared-witness scoring, isolated
strategy lifecycle and continuous carry-position accounting. Bind the caller-owned
typed context through keyword-only `backtest(..., meta_history=context)`.
Off/omitted follows the existing path with no archive/observer/RNG work.
Active selected params really generate the OOS signal; shadow keeps native.
Current outer OOS is excluded, but active learned selection uses past matured
forward labels and gets distinct information-policy claims. Unsupported routes
fail before search. Read [complete syntax, clocks, sidecar and account contract](meta_selection/INTEGRATION.md),
the [executed report](meta_selection/QMS05_REPORT.md), and
[runnable public example](../examples/wfo_meta_selection.py).

E03 adds bounded software research opt-ins for scalar `notional`, `unit` and
structural `dca_ladder`, plus canonical aliases. See the
[scalar domain contract](meta_selection/DOMAIN_ADAPTER_CONTRACT.md#e03-scalar-amendment)
and [runnable example](../examples/wfo_meta_scalar.py). Mode/schedule stay
Mode 4 / `per_fold_causal`; endpoint scoring is explicit. Original vectorized,
native-event rebalance or legacy high/low accounting remains authoritative.
Per-cell empirical/owner promotion is separate; no defaults or dynamic-order
capabilities are changed. The [completed E03 assessment](meta_selection/QMSE03_REPORT.md)
reports 0/8 economic gates passing and a real prepared-unit objective/selection
failure after liquidation. Use original prepared-off scoring for affected
contracts until the bounded repair is qualified; ordinary scalar software
admission does not certify all prepared liquidation paths.

E04 extends the same public WFO constructor to bounded portfolio meta research
opt-ins, preserving the original native shared account. See the exact
[market/position/account contract](meta_selection/DOMAIN_ADAPTER_CONTRACT.md#e04-portfolio-amendment),
[example](../examples/wfo_meta_portfolio.py) and [local software evidence](meta_selection/QMSE04_REPORT.md).
This does not qualify W3 multi-symbol carry, another financial backend or a
portfolio alpha's forward economic improvement.

E05 adds bounded basket/basis/statistical-pair meta software opt-ins on the
original package account with explicit endpoint scoring. See the
[package contract](meta_selection/DOMAIN_ADAPTER_CONTRACT.md#e05-package-amendment)
and [sanitized example](../examples/wfo_meta_package.py). Missing calendar,
delivery/roll, dynamic hedge and unbound quantity-policy requests fail closed;
existing meta-off proxy defaults are unchanged. This is not a real-alpha
economic or exchange-native atomicity certificate.

This is not yet in published core 1.1.1. QMS-06 qualifies prepared scalar W0/W1/W2
under the [exact capability/fallback matrix](meta_selection/INTEGRATION.md#prepared-capability-and-policy)
and adds [portable host handoff](meta_selection/HANDOFF.md).
Published native 0.4.2 lacks the witness: prepared `auto` falls back observably,
`require` fails. W3 reactive/reset-flat meta supports local sequential
inprocess and safe Linux fork/COW process original-result witnesses described in
[W3 sequential meta](meta_selection/INTEGRATION.md#w3-sequential-meta);
no automatic deployment or state reset is added.
The [C02 transport/account contract](meta_selection/W3_TRANSPORT_AND_ACCOUNT_CONTRACTS.md)
qualifies cooperative native witness deadlines and the private R3B witness
primitive. Public meta batches, account carry and multi-symbol W3 still reject
before execution. No endpoint is renamed or financial model replaced.

C03 locally qualifies the four shared sampler recipes on W3 sequential/safe
process and versioned global/inprocess R3B. Use the existing
`WalkForwardConfig.sampler_config`; read
[`sampler_studies` and proposal-order semantics](meta_selection/W3_SAMPLER_SCHEDULES.md).
Fixed matrices are replay, not samplers. This does not activate extra meta modes,
continuous carry, multi-symbol or public meta batching.

The owner-approved local execution amendment adds four explicit WFO target
routes: `intrabar`, `event_driven`, `order_commands`, `delivery_arbitrage`.
Pass `execution_endpoint=financial_endpoint` to the existing constructor;
the strategy returns `WfoExecutionWindow`, not an effective signal proxy.
Read [stable calls and fold-account semantics](meta_selection/EXECUTION_WFO.md).
The local Q121 candidate also accepts explicitly versioned multi-TP windows
on the Rust chronological intrabar route; see
[policy, plan schema and runnable example](meta_selection/EXECUTION_WFO.md#opt-in-multi-tp-windows).
This does not enable multi-TP on Python/Numba or certify mature meta models
for the new execution policy.
Optional [venue translation profiles](venue_execution_profiles.md) validate
versioned Binance/OKX payloads and can lower representable commands to the
original modeled event endpoint with explicit config/consent. This is not
venue-equivalent matching or attached-protection execution qualification.
Modeled lowering requires the exact `execution_index` as well as the unchanged
endpoint config: its close-label timestamp resolves to an actual opening, and
a decision after that opening is rejected rather than backdated.
Meta admission for these execution routes remains Mode 4/per-fold-causal, with synthetic software evidence
separate from economic promotion. Delivery uses explicit pre-expiry flatten/roll,
not cash settlement. Existing standalone endpoints/defaults are unchanged.

Intrabar accepted local software qualification is now complete in
[QMS-E06](meta_selection/QMSE06_REPORT.md): mature intent-only/session x explicit
Numba/Rust, original measurements, no-leakage controls, carried protection/
session/account parity and exact installed wheel/sdist proof. Public signatures
and financial defaults are unchanged. Real-market economic promotion, E08
qualification and publication remain separate gates.

Accepted local event qualification now completes
[QMS-E07](meta_selection/QMSE07_REPORT.md): generic callback/command Python/Rust
and numeric W3 have actual mature fit/rank, no-leakage, original measurement,
account/lifecycle and source-exact installed proof. Generic final accounts
continue across folds; W3 stays segmented reset-flat. The financial endpoint's
declared clock is authoritative; an effective command timestamp is not a
callback observation timestamp. No new engine, optimizer or default promotion.

The optional sidecar additionally returns original **current-run**
`observed_revisions`: candidate panels, raw forward observations, typed statuses,
labels and availability clocks, alongside existing tasks/models/snapshots/
records and actual applied parameters. For generic WFO use
`result.metadata["walk_forward"]["meta_selection"]`; for prepared W3 use
`result.metadata["meta_selection"]`. Meta off adds no sidecar. See the
[inspection/measurement recipe](meta_selection/EXECUTION_WFO.md#inspect-the-actual-meta-run).
Returning these immutable references does not replay execution or copy all
archive history; exports are caller-controlled and may reveal an alpha.

QMS-C04 adds a separate [owned persisted sampler journal](meta_selection/EXACT_CONTINUATION.md)
through `quantbt.optimization.continuation`; it adds no endpoint argument or
automatic study/fold resume. Existing WFO and generic storage semantics stay
unchanged, and finance/strategy/model state is not serialized by that utility.

For QMS-08 candidate users, start with the [complete user guide](meta_selection/USAGE.md)
and [installed-artifact qualification](meta_selection/QUALIFICATION.md). The
public signature remains the same; `meta_history` is the additive keyword-only
runtime binding. Core/native `1.1.1/0.4.2` are not overwritten. Private QMS
candidate success does not enable meta by default or certify arbitrary reactive
W3 process/batch/deadline contracts. W3 keeps segmented reset-flat accounts,
and `meta_history` is an additive typed `.backtest(...)` argument.
For the current prepared local 1.1.2/0.4.3 pair, the exact artifact gate is
[PRE-E06-06](meta_selection/PRE_E06_06_REPORT.md). It exercises existing routes
without adding an endpoint or changing execution, objective, fee or estimator
contracts. C02/C03's sequential safe-process and cooperative-deadline scope is
distinct from unsupported public meta batches, carry and shared multi-symbol.

Performance compatibility: `optimization_config={"use_numba": True}` also
accelerates stationary bootstrap index construction using the same NumPy RNG
and draw order. `False` keeps the reference loop; sample counts, objectives,
mode/schedule selection and final account behavior are unchanged. Generic
`ReportMetricObjective` extracts one report snapshot per invocation, with no
cross-evaluation result cache. No new endpoint or migration is required.
See [measured scope and parity](performance/followup_statistical_work.md).

Use this to generate OOS signals/positions fold by fold, stitch them into one
continuous timeline, and run one final QuantBT backtest. The final simulation
uses the same engines as normal research, so fold-boundary trades are charged
with normal fees/slippage/margin behavior.

For the schedule decision table, strictness claims, external-holdout workflow,
and metadata interpretation, read the [causal WFO guide](walkforward_causal.md)
before presenting WFO metrics.

For bounded single-symbol static StrategyIR candidate-by-fold scoring, see
[Native WFO Runtime V2](native_wfo_runtime.md). It is an explicit prepared
runtime and does not silently replace this generic callback endpoint.

For the current five-mode public workload matrix, prepared-native eligibility,
Mode 2 proxy boundary, and the transition-sized `%_equity` contract, see
[Public WFO Baseline V1](performance/public_wfo_baseline_v1.md).
`native_prepared_wfo="require"` remains deliberately narrow. For explicit Rust
`pct_equity`, it selects `pct_equity_transition_v1`, never a per-bar
`EquityFraction` reinterpretation; `"auto"` preserves the legacy route.

```python
from quantbt import QuantBTEndpoint

def strategy(data, params, train_index, test_index, fold):
    # Phase 1 contract: return OOS output only, indexed by test_index.
    return data["close"].reindex(test_index).gt(data["close"].rolling(params["window"]).mean()).astype(float)

wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="walk_forward_2022",
    split_frequency="quarterly",  # yearly | semi_yearly | quarterly | monthly | weekly
    target_mode="signal_notional",
    optimization_mode="mode_1_decay",
    optimization_schedule="global",  # existing one-study lifecycle
    optimization_config={
        "decay_lambda": 0.5,
        "decay_gamma": 0.5,
        # anti-leakage candidate selection after IS-only Optuna search
        "top_is_fraction": 0.10,
        "top_is_k": None,
        "candidate_selection_metric": "robust_decay",
        "candidate_decay_lambda": None,
        "candidate_decay_gamma": None,
        # mode_2_sbb:
        "sbb_samples": 256,
        "sbb_block_length": 20,
        "sbb_decay_lambda": 0.5,
        "sbb_std_penalty": 0.1,
        "sbb_simulation": "stationary",  # stationary | regime | stress | garch
        "regime_count": 3,
        "regime_lookback": 20,
        "regime_weights": None,          # e.g. {"high": 0.6, "low": 0.4}
        "stress_vol_multiplier": 1.0,
        "garch_p": 1,
        "garch_q": 1,
        "garch_dist": "t",
        "garch_vol_multiplier": 1.0,
        # mode_3_flat_minima: "flat_top_fraction", "flat_eps",
        #                     "flat_min_samples", "flat_selector"
        # train-only selector for strict train/test split:
        # "candidate_selection_metric": "is_plateau_robust",
        # "scoring_backend": "endpoint",   # endpoint | proxy
        # "use_prepared_scoring_cache": True,
        # "use_prepared_wfo_context": True,
        # "use_scalar_trial_scoring": True,
        # "compact_trial_ledger": True,
        # "profile_walkforward": False,
        # "perf_01_profile": False,  # exclusive public-WFO stage/counter audit
        # "prepared_scoring_report_level": "minimal",
        # "plateau_quantile": 0.25,
        # "plateau_median_weight": 0.25,
        # "plateau_std_penalty": 0.50,
        # "plateau_size_bonus": 0.01,
        # mode_4_is_only_robust:
        # "candidate_selection_metric": "is_only_robust",
        # "is_subperiods": 6,
        # "q25_weight": 0.30,
        # "dispersion_penalty": 0.50,
        # "temporal_weight": 0.65,
        # "plateau_weight": 0.35,
        # mode_5_full_robust:
        # "candidate_selection_metric": "full_robust",
        # alternatives: full_plateau_robust | full_temporal_robust | full_best
        # crypto default annualization: 365; equities often use 252
        "scoring_trading_days": 365,
        # optional under-trading penalty; None disables it
        "min_trades_per_year": None,
        "trade_penalty_factor": None,
        "use_numba": True,
    },
    optuna_trials=100,
    optuna_early_stopping=25,
    random_seed=42,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
    use_funding=False,
)

result = wfo.backtest(
    data=df,
    symbols=["BTCUSDT"],
    param_ranges={"window": (10, 100, 5)},
)

result.metadata["walk_forward"]["fold_table"]
result.metadata["walk_forward"]["trial_table"]
result.metadata["walk_forward"]["candidate_table"]
result.metadata["walk_forward"]["best_trial"]
```

### Optimization schedules

`optimization_mode` defines how candidates are scored. The optional
`optimization_schedule` defines when QuantBT creates a new Optuna study:

| Schedule | Certified mode | Study lifecycle | Selection claim |
|---|---|---|---|
| `global` | Existing modes | One study over all configured folds; one final params set | Retrospective global calibration |
| `per_fold_decay` | `mode_1_decay` | One independent study per outer fold | Same-fold OOS is used to select among frozen top-IS candidates; selection-adjusted OOS |
| `per_fold_causal` | `mode_4_is_only_robust` | One independent study per outer fold | Params are selected from that fold's IS only; outer OOS is evaluated after selection |
| `per_fold_causal` | `mode_1_decay` | One independent outer study with nested inner folds inside its IS | Mode 1 decay is selected from inner OOS only; outer OOS is evaluated after parameters freeze |

Mode 1 fold-local decay calibration:

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="walk_forward_2022",
    split_frequency="quarterly",
    window_mode="rolling",
    train_window="365D",
    target_mode="pct_equity",
    optimization_mode="mode_1_decay",
    optimization_schedule="per_fold_decay",
    fold_boundary_position_policy="carry",
    optimization_config={
        "candidate_selection_metric": "robust_decay",
        "top_is_fraction": 0.10,
        "scoring_backend": "endpoint",
    },
    optuna_trials=400,  # per fold for a per-fold schedule
    optuna_early_stopping=200,
    random_seed=42,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=0.5,
    fee_rate=0.0005,
)
```

Strict fold-local IS-only retraining:

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="walk_forward_2022",
    split_frequency="quarterly",
    window_mode="rolling",
    train_window="365D",
    target_mode="pct_equity",
    optimization_mode="mode_4_is_only_robust",
    optimization_schedule="per_fold_causal",
    optimization_config={
        "candidate_selection_metric": "is_only_robust",
        "top_is_fraction": 0.10,
        "scoring_backend": "endpoint",
    },
    optuna_trials=400,
    random_seed=42,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=0.5,
    fee_rate=0.0005,
)
```

Strict causal Mode 1 with nested validation:

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="walk_forward_2022",
    split_frequency="quarterly",
    window_mode="rolling",
    train_window="730D",
    target_mode="pct_equity",
    optimization_mode="mode_1_decay",
    optimization_schedule="per_fold_causal",
    optimization_config={
        "candidate_selection_metric": "robust_decay",
        # These folds are built only inside each outer IS window.
        "inner_split_frequency": "quarterly",
        "inner_window_mode": "rolling",
        "inner_train_window": "180D",
        "inner_min_folds": 2,
        "top_is_fraction": 0.10,
        "scoring_backend": "endpoint",
    },
    optuna_trials=400,  # per outer study
    random_seed=42,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=0.5,
    fee_rate=0.0005,
)
```

This is the strict causal Mode 1 route. Its existing `robust_decay` objective
still evaluates IS-to-OOS decay, but those OOS windows are nested inside the
outer IS history. The outer OOS segment is never passed to Optuna or candidate
selection and is scored once only after the outer parameters are frozen. If an
outer IS window cannot produce `inner_min_folds`, QuantBT raises rather than
falling back to selection-adjusted decay.

For both per-fold schedules, `optuna_trials`, early stopping, duplicate state,
and the deterministic seed belong to each fold's independent study. The fold
seed is derived from `random_seed` and `fold_id`. QuantBT returns the latest
completed fold's params through the backward-compatible `params` field and
stores the full parameter history in:

```python
wf = result.metadata["walk_forward"]
wf["params_by_fold"]
wf["fold_selection_table"]
wf["fold_boundary_table"]
wf["optimization_schedule"]
wf["causality_claim"]
wf["oos_used_for_selection"]
wf["chronological_validation_claim"]
wf["inner_validation"]
wf["inner_fold_table"]
```

### Phase 64 Causality And Lifecycle Contracts

Phase 64 makes the WFO clock, temporal exclusions, strategy state, intent
timing, and account-boundary behavior explicit. These declarations improve
auditability; they do not move alpha features into QuantBT or make an arbitrary
strategy implementation causal by assertion alone.

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="walk_forward_2022",
    split_frequency="quarterly",
    window_mode="rolling",
    train_window="365D",
    target_mode="signal_notional",
    optimization_mode="mode_4_is_only_robust",
    optimization_schedule="per_fold_causal",
    optimization_config={
        # CalendarPlanV2 is the fold clock. `legacy_v1` is reproduction-only.
        "calendar_contract": "exact_v2",  # exact_v2 | intersection_v2 | legacy_v1
        "calendar_missing_policy": "no_observation",
        # Remove observations near the train/test boundary explicitly.
        "label_horizon_bars": 1,
        "purge_bars": 2,
        "embargo_bars": 1,
        # Optional lifecycle warmup data; it never contributes fold PnL.
        "warmup_policy": "pre_test_from_train_tail",
        "warmup_bars": 64,
        # `carry_position` is the continuous-account default.
        "fold_account_policy": "carry_position",
        # Declare output meaning and timing rather than treating every Series
        # as an already-effective position.
        "intent_contract": {
            "kind": "target_position",
            "observation_phase": "bar_close",
            "effective_phase": "next_bar_open",
            "already_shifted": False,
            "route_id": "my-alpha-target-v1",
            "certified": True,
        },
        "strategy_lifecycle_policy": "isolated_v1",
        # Only when using scoring_backend="proxy": audit the bounded IS-only
        # proxy ranking against endpoint/native accounting scores.
        "proxy_validation_mode": "enforce",  # off | record | enforce
        "proxy_validation_top_fraction": 0.10,
        "proxy_min_spearman": 0.70,
        "proxy_min_top_k_overlap": 0.50,
        "proxy_max_winner_regret": 0.25,
        "proxy_max_false_positive_rate": 0.25,
    },
    initial_capital=20_000,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
)
```

`exact_v2` rejects even equal-length timestamp tapes when any timestamp
differs. `intersection_v2` accepts only the fully observed common clock. The
engine stores separate `label_horizon`, `purge`, `warmup`, `test`, and
`embargo` ranges in `fold_table`; the embargo is a non-trading gap before the
next eligible test window.

For a mutable strategy object, `isolated_v1` creates a class instance per call,
uses `spawn(...)/reset(...)` for a `StrategyLifecycleV1` object, or deep-copies
a callable instance. Stable seeds derive from the run contract, candidate,
fold, cutoff, and purpose. A `warmup(...)` method, when present, receives only
the declared warmup range before signal generation. Unsupported shared state
does not silently reuse an instance. Plain function strategies remain the
stateless compatibility route.

Account-policy capability is deliberately narrow on the stitched-target
endpoint:

| Policy | Final accounting behavior |
|---|---|
| `carry_position` | Supported: one continuous account and real target deltas only. |
| `close_at_boundary` | Supported only with at least one embargo/gap bar; the target is flat in that explicit gap. |
| `reset_flat` | Raises: a single `BacktestResult` cannot truthfully represent independent fold accounts. |
| `replay_prior_state` | Raises: it requires the explicit order/fill replay adapter and is never converted to carry. |

The legacy `fold_boundary_position_policy="carry"` alias remains valid. Equal
targets across a carry boundary do not create a synthetic close/reopen, reset
equity, or duplicate fees. Unsupported schedule/mode and account-policy
combinations raise; they never fall back to `global` or carry.

The required audit surface is:

```python
wf = result.metadata["walk_forward"]

wf["causality_schedule_v2"]
wf["signal_causality_scope"]
wf["intent_contract"]
wf["calendar_plan"]
wf["fold_table"]
wf["fold_boundary_table"]
wf["account_execution_plan"]
wf["strategy_lifecycle_table"]
wf["strategy_lifecycle_records_dropped"]
wf["proxy_validation"]
```

`signal_causality_scope="strategy_declared_timing_contract"` means the caller
provided an explicit timing declaration. QuantBT can enforce fold cutoffs and
execution routing, but an arbitrary batch Python strategy must still build its
own indicators without intra-fold look-ahead. The legacy Series adapter is
recorded as timing-unverified. Global schedules remain retrospective unless
explicitly marked as a trusted strategy-global workflow.

WFO binds every timestamped market frame or series to the calendar
before passing it to a strategy. This includes ISO labels and UTC
timestamps stored at a different resolution. A timestamp column and
a labeled index must agree per row. Frames with positional row IDs
need a timestamp column or an explicit `datetime_index` covering
every row. For a fold-local schedule, every market member must have a
row clock. QuantBT rejects bare arrays and slices timestamped features
at the callback cutoff. Put per-bar strategy features in a timestamped
Series or DataFrame, and keep static inputs in the strategy parameters. An
Intersection study uses the common clock for both scoring and final
account replay. With split price inputs, only observations on that
clock can contribute to marks or fills.

With `scoring_backend="endpoint"`, arbitrage scoring uses the same leg
universe, contract multipliers and as-of `hedge_ratios` as deployment.
Basket and arbitrage runs infer their instrument list from the declared
package when symbols are omitted. WFO accepts external `hedge_ratios`
for the arbitrage target.

### Prepared WFO performance lifecycle

Phase 49B enables three compatible defaults for endpoint-backed optimization:

- `use_prepared_wfo_context=True` aligns data, hashes all timestamped columns,
  and prepares integer fold cutoffs once per `.backtest()` call;
- `use_scalar_trial_scoring=True` runs the existing accounting kernel and the
  shared `compute_performance_metrics` contract without constructing public
  pandas reports for every trial;
- `compact_trial_ledger=True` retains complete fold metrics for the selected
  trial and compact rows for completed trial/candidate tables.

These options change retention and preparation only. They do not change the
Optuna seed, objective, candidate ordering, selected params, target stitching,
or final account run. Set all three to `False` when reproducing the Phase 49A
reference lifecycle. `profile_walkforward=True` adds the legacy aggregate
strategy/scorer timer. `perf_01_profile=True` adds the opt-in PERF-01 exclusive
stage profile and explicit boundary counters; neither changes selection,
checkpoint order, target stitching, or final-account accounting.

```python
wf = result.metadata["walk_forward"]
wf["prepared_wfo_context"]       # content/config signature and slice counts
wf["prepared_scoring_cache"]     # cache hits, scalar runs, kernel/report time
wf["trial_ledger_mode"]          # "compact" or "full"
wf["performance_profile"]        # strategy and scorer timing when enabled
wf["required_computation_plan"]   # retention/reducer/output requirements for this WFO run
wf["perf_01_profile"]             # exclusive stages and measured boundary counters
```

`perf_01_profile` has five non-overlapping timing buckets:
`prepare_validate_ingest`, `advance_match_account_wake`,
`projection_python_decision_command_write_ingest`,
`metrics_analysis_audit_encode_flush_public_adapt`, and
`reset_cache_lookup_queue_wait`. A `null` counter means that a route did not
measure that boundary; it is not a synthetic zero. Opaque undeclared custom
metric requirements conservatively retain the full input stream and disable a
scalar-only prepared-native score route instead of silently dropping inputs.
The static route/ownership map lives in
[PERF-01 traceability](performance/perf_01_traceability.md).

Prepared state is run-local. QuantBT never caches an arbitrary strategy's
indicator or signal output, and content signatures include all DataFrame
columns, including volume and funding columns supplied to the strategy.

### PERF-08 immutable WFO preparation

The prepared context also owns exact positional fold windows, temporal IS
shards, Mode 1 causal inner folds, and trade-frequency calendar constants. On
eligible single-symbol endpoint scores it prepares one immutable market tape
and passes read-only views for certified score windows. This reduces repeated
OHLC/funding packing without caching a strategy decision, an Optuna result, or
an account state.

The default remains compatible:

```python
optimization_config = {
    "use_prepared_wfo_context": True,  # default; set False only for baseline reproduction
    "use_prepared_scoring_cache": True,
    "use_scalar_trial_scoring": True,
}
```

Inspect `wf["prepared_wfo_context"]["window_preparation"]` and
`wf["prepared_scoring_cache"]` for run-local counters. An exact-index
certificate is internal; custom/legacy scorers retain their public callable
surface and fall back safely when they cannot consume batch tasks. Read
[PERF-08 WFO preparation](performance/perf_08_wfo_preparation.md) for the
mode matrix, parity contract, rollback and measured public workload.

### Public prepared-native WFO scorer

Compatible single-symbol target WFO runs can opt into the Phase 74 scorer
without changing the public strategy wrapper, WFO mode, parameter ranges, or
final report calls:

```python
bt = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    target_mode="signal_notional",
    optimization_mode="mode_4_is_only_robust",
    optimization_config={
        "scoring_backend": "endpoint",
        "native_prepared_wfo": "require",  # off | auto | require
        "native_prepared_wfo_workers": 1,
        "wfo_execution_reuse": "auto",    # off | auto | require
        "wfo_execution_reuse_max_entries": 4096,
        "wfo_execution_reuse_trace_limit": 2048,
        "scoring_trading_days": 365,
    },
    target_runtime="rust",
)
result = bt.backtest(data=data, param_ranges=param_ranges)
```

The certified public matrix is a finite UTC OHLCV `DataFrame`, one symbol,
`signal_notional`/`single_signal`/`notional`/`unit`, and explicit transition
`pct_equity`/`%_equity`, with `365` annualization and fresh-account
candidate/fold/shard scoring. The percent-equity exception requires
`target_runtime="rust"`, `native_prepared_wfo="require"`, and exact legacy/V2
fee/slippage equivalence; its final account is the Rust transition contract.
All other calls retain their historical final route. `mode_2_sbb` retains its
bounded proxy path; `native_prepared_wfo="require"` therefore raises for it.
`auto` records the unsupported reason and runs the historical scorer.

The [E03 liquidation assessment](meta_selection/QMSE03_REPORT.md#prepared-study-and-parity-blocker)
narrows this historical certificate: a full prepared-unit study changes metric
sample inclusion and Optuna selection after zero equity, despite exact financial
arrays. Other liquidation-capable prepared contracts may be affected. Current
auto/require does not detect this mismatch. Use `native_prepared_wfo="off"`
for the affected contract until the approved compatibility repair passes.

```python
pct_wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    target_mode="pct_equity",
    optimization_mode="mode_4_is_only_robust",
    optimization_config={
        "scoring_backend": "endpoint",
        "native_prepared_wfo": "require",
        "scoring_trading_days": 365,
    },
    target_runtime="rust",
    fee=0.0004,        # legacy round-trip compatibility input
    fee_rate=0.0002,   # canonical one-way rate, exactly fee / 2
    slippage=0.0001,
)
```

An optional W1/W2 strategy protocol can cache parameter-independent causal
features once through `prepare_wfo(...)`. It must be requested explicitly with
`prepared_wfo_strategy` and, on a per-fold schedule, declare
`causal_cache_contract="causal_parameter_independent_v1"`. W2 remains
sequential in this public facade to preserve the certified TPE ask/tell order;
the explicit `NativeWfoRuntimeV2` owns opt-in throughput candidate batches.

```python
wf = result.metadata["walk_forward"]
wf["native_prepared_wfo"]
wf["prepared_scoring_cache"]["native_prepared_wfo"]
wf["prepared_wfo_strategy"]
wf["wfo_evaluation_runtime"]
```

See [Public prepared-native WFO scoring](native_prepared_wfo_public.md) for
the full mode/schedule matrix, fallback rules, W0/W1/W2 contract, and
benchmark scope. See [PERF-05 WFO evaluation reuse](performance/perf_05_wfo_evaluation_reuse.md)
for the run-local terminal-metric reuse eligibility and audit metadata.

### Optional Columnar Research Audit

Walk-forward defaults retain the existing public trial/candidate tables and no
additional sidecar. An explicit research request separates full optimizer
provenance from selected-final financial retention:

```python
bt = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    target_mode="signal_notional",
    optimization_mode="mode_1_decay",
    optimization_config={
        "research_retention": "full_trial_ledger",  # none | selected_only | full_trial_ledger
        "financial_retention": "compact",           # score | compact | audit
        "financial_retention_scope": "selected_final_execution",
        "research_audit_chunk_rows": 256,
        "research_audit_max_chunks": 4096,
    },
)
result = bt.backtest(data=data, param_ranges=param_ranges)
audit = bt.research_audit
```

`audit` is a cold-path immutable artifact. `audit.to_pandas("trials")` and
`audit.legacy_exports()` materialize compatibility tables lazily; they do not
alter selection or execution. `financial_retention="audit"` is deliberately
strict: it retains original fill/order/trade evidence only when the chosen
route actually exposes it. A target/equity path is not reverse-engineered into
fills, so unsupported active routes raise rather than making an audit claim.
Reactive reset-flat WFO stores independent fold segments, not a synthetic
compounded curve. See [PERF-06 columnar research audit](performance/perf_06_research_audit.md)
for manifests, retention/durability semantics, and the five-mode parity benchmark.

### Native WFO Runtime V2 (explicit prepared StrategyIR)

`NativeWfoRuntimeV2` is a lower-level opt-in companion for a finite numeric
signal matrix and static `NativeStrategyIR` program. It creates a persistent
Rust worker pool for candidate x fold scoring with a fresh account per OOS
fold. Unlike the public prepared scorer above, it owns an explicit static-IR
candidate matrix and can expose an opt-in throughput sampling contract.

Use it only when the alpha can prepare W1/W2 numeric signals with the declared
market/fold cutoff and reset-flat OOS fold accounts are intended. The exact
supported workload is single-symbol `strategy_ir_signal_target_v1`. Targets,
orders, portfolio/package, and reactive workloads fail closed. See [Native WFO
Runtime V2](native_wfo_runtime.md) for construction, schedules, typed output,
audit replay, and benchmark evidence.

### Explicit Bounded Rust Package V2

The generic `basket()` and `arbitrage()` endpoints remain Python-authoritative.
For a deliberately narrow, fully typed same-account linear package, the native
companion is available explicitly:

```python
from quantbt.backends import run_bounded_package_market

result = run_bounded_package_market(
    timestamps_ns=timestamps_ns,
    opens=opens,
    highs=highs,
    lows=lows,
    closes=closes,
    volumes=volumes,
    funding=funding,
    funding_mask=funding_mask,
    symbols=("PERP", "FUT"),
    contract_sizes=contract_sizes,
    leverages=leverages,
    fee_rates=fee_rates,       # canonical one-way fee
    initial_capital=20_000.0,
    maintenance_ratio=0.005,
    slippage_rate=0.0002,
    use_funding=True,
    command_bars=command_bars,
    package_ids=package_ids,
    package_leg_offsets=package_leg_offsets,
    execution_policies=execution_policies,
    residual_policies=residual_policies,
    max_staleness_ns=max_staleness_ns,
    order_ids=order_ids,
    symbol_ids=symbol_ids,
    signed_qty=signed_qty,
    quantity_sources=quantity_sources,
    source_legs=source_legs,
    quantity_ratios=quantity_ratios,
    fill_fractions=fill_fractions,
    qty_step=qty_step,
    min_qty=min_qty,
    min_notional=min_notional,
    source_age_ns=source_age_ns,
    venue_codes=venue_codes,
    venue_sequence=venue_sequence,
    report_level="audit",
)

payload = result.payload
```

The route requires `event_lifecycle_v2_next_bar_close`, one linear
quote-settled gross-cross account, one package per declared bar, and a
following bar for reconciliation. Supported policies are
`atomic_bar_simulation`, `sequential`, `best_effort`, and
`hedge_after_primary`. A dependent hedge in the last policy uses actual primary
fill quantity before its own lot rounding; residual exposure and reservation
movements stay visible in the audit payload. `fill_fractions` are deterministic
scenario inputs, not an L2 or venue matching model.

For repeated pre-built scenarios, use
`run_bounded_package_market_scenarios(..., scenario_package_offsets=...)`.
It returns scalar columns only and reset-flats the account per scenario; rerun
the selected scenario using the single helper with `report_level="audit"`.
Selected basis, stat-pair, calendar, and index-basket plans can be lowered via
`compile_bounded_linear_arbitrage_package_tape(...)` when they are already
same-account and linear. Triangular, cross-exchange, funding/carry, and options
plans are intentionally not lowered by this helper and fail closed.

Prepared service context for repeated single-symbol runs:

```python
endpoint = QuantBTEndpoint.signal_notional(
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
    use_funding=False,
)

ctx = endpoint.prepare_service_context(data=df, symbols=["BTC"])

for signal in candidate_signals:
    result = ctx.backtest(signal=signal)
```

Supported prepared-context routes are intentionally narrow:

- `QuantBTEndpoint.signal_notional(..., backend="native_vectorized")`;
- `QuantBTEndpoint.portfolio(..., backend="native_portfolio")`.

Unsupported legacy/event/Nautilus modes raise `NotImplementedError` and should
continue using normal `.backtest(...)` or existing backend prepared APIs. The
context is caller-owned, run-local, and signature-validated by the backend; it
does not use a mutable global cache.

For single-symbol `signal_notional`, the prepared run uses the same
`target_runtime` as the direct endpoint and starts each run with a fresh
account. An explicit `NaN` signal requests flat exposure. Infinite signals
are rejected before sizing, including when pyramiding is disabled.
Intrabar marker columns produce the same capability warning on both
entry points.

The legacy scalar `pct_equity` result retains its historical
`Position_DEFAULT` column. Passing `symbols=["BTC"]` resolves keyed
contract size, sizing constraints and funding using BTC, with the existing
DEFAULT values as compatibility fallbacks.

Scalar legacy account execution and the corresponding WFO routes require
cross margin, netting and a zero margin buffer. An unsupported account
configuration is rejected before scoring or creating a strategy account.
Choose an explicit financial profile for other supported account modes.

Prepared endpoint scoring:

- `optimization_config["use_prepared_scoring_cache"]` defaults to `True`.
- Supported prepared scoring routes currently include single-symbol
  `target_mode="signal_notional"` with `backend="native_vectorized"` and
  portfolio `target_mode="portfolio"` with `backend="native_portfolio"`.
- The cache is run-local to one `.backtest(...)` call and is guarded by
  datetime/symbol signatures. It avoids repeated pandas OHLC/funding packing
  during Optuna/WFO scoring.
- `prepared_scoring_report_level` defaults to `"minimal"` for portfolio scoring
  so trial objective calculation does not build heavy stakeholder reports for
  every candidate. Final stitched backtests still use the endpoint
  `report_level`, which defaults to `"full"`.

Single train/test holdout:

```python
tts = QuantBTEndpoint.train_test_split(
    strategy_class=strategy,
    test_start="2024-01-01",
    target_mode="pct_equity",
    optimization_mode="mode_2_sbb",  # none | mode_1_decay | mode_2_sbb | mode_3_flat_minima | mode_4_is_only_robust
    optimization_config={
        "sbb_samples": 256,
        "sbb_block_length": 24,
        "scoring_trading_days": 365,
        "min_trades_per_year": 20,
        "trade_penalty_factor": 0.5,
    },
    optuna_trials=100,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=0.5,
    fee=0.0004,
)

result = tts.backtest(data=df, param_ranges=param_ranges)
result.metadata["walk_forward"]["split_frequency"]  # "single"
```

Preflight helpers:

```python
from quantbt import (
    benchmark_walkforward_kernels,
    validate_param_ranges,
    walkforward_support_matrix,
)

walkforward_support_matrix()
validate_param_ranges({"window": (10, 100, 5)})
benchmark_walkforward_kernels(n_obs=2_000, n_samples=128).to_dict()
```

Supported target routes:

- `signal_notional`, `notional`, and `unit`: strategy returns one scalar
  `pd.Series`; final run uses native vectorized/event according to backend.
- `pct_equity` / `%_equity`: strategy returns one scalar `pd.Series`; the
  default final run uses the legacy transition engine. Explicit
  `target_runtime="rust"` plus `native_prepared_wfo="require"` uses the
  parity-locked Rust `pct_equity_transition_v1` route for its compatible
  single-symbol WFO/direct-run scope.
- `dca_ladder`: strategy returns structural ladder levels; final run uses the
  legacy DCA engine and requires `high/low`.
- `portfolio`: strategy returns a `DataFrame` or `{symbol: Series}`; final run
  uses `PortfolioBacktestEngine`.
- `basket`: strategy returns one scalar basket signal; final run uses the
  configured `BasketSpec`.
- `arbitrage`: strategy returns one scalar package signal; final run uses the
  configured arbitrage spec. Supported arbitrage specs follow
  `QuantBTEndpoint.arbitrage_support_matrix()`.

Strategy adapter contract:

```python
def strategy(data, params, train_index, test_index, fold):
    return oos_signal_or_positions
```

Classes/objects can expose either `build_signal(...)` or `generate_signal(...)`
with the same arguments.

Important rules:

- train data is always strictly before the OOS test window;
- data passed into the strategy is aligned to the UTC fold index, so tz-naive
  research frames can safely use `series.reindex(test_index)`;
- under either per-fold schedule, strategy data is physically truncated at
  `train_end` for IS calls and at `test_end` for OOS calls; the default
  `global` schedule retains its historical data-passing behavior for exact
  compatibility;
- outputs are sliced to `test_index` before stitching;
- strategy outputs must be timestamp-indexed `pd.Series`, `pd.DataFrame`, or
  `{symbol: pd.Series}` and cover every timestamp in the requested fold;
  missing fold timestamps are rejected to avoid silent all-zero OOS stitching;
- values outside OOS windows are filled with `0.0`;
- fixed-parameter runs pass `params=...`;
- `split_frequency` supports `single`, `yearly`, `semi_yearly`, `quarterly`,
  `monthly`, and `weekly`; `single` is used by
  `QuantBTEndpoint.train_test_split(...)` for one holdout fold;
- optimization modes are `mode_1_decay`, `mode_2_sbb`,
  `mode_3_flat_minima`, `mode_4_is_only_robust`, and
  `mode_5_full_robust`;
- raw Optuna trials receive only in-sample or synthetic in-sample objectives;
  OOS scoring is delayed until the top IS candidate set is frozen. With
  `per_fold_decay`, that same-fold OOS score deliberately selects the final
  candidate and is reported as selection-adjusted OOS. With
  `per_fold_causal`, Mode 4 selection never receives outer OOS metrics; Mode 1
  measures decay only on nested inner OOS folds contained in outer IS, then
  freezes parameters before outer OOS is evaluated;
- candidate selection is controlled by `top_is_fraction` or `top_is_k`;
  `candidate_selection_metric` defaults to `robust_decay`. For strict
  train/test split validation, use `candidate_selection_metric="is_plateau_robust"`
  to select final params from the dense train-only plateau; OOS is then used
  only for final reporting/audit, not for parameter selection;
- endpoint-created WFO for single-symbol routes defaults to
  `scoring_backend="endpoint"` for `mode_1_decay` and `mode_3_flat_minima`.
  This means Optuna scores the train fold with the same selected QuantBT route
  (`pct_equity`, `signal_notional`, or `dca_ladder`) instead of the fast proxy.
  Set `scoring_backend="proxy"` when you explicitly want approximate scoring;
  `mode_2_sbb` always uses proxy return paths because it needs synthetic
  bootstrap/GARCH simulations. Proxy scoring uses the signal exactly as emitted
  by the strategy adapter; execution lag, if desired, belongs in the strategy
  layer;
- optimization-time scoring uses a transparent return proxy on strategy output;
  final accounting still comes from the stitched QuantBT backtest;
- optimization Sharpe annualization uses `scoring_trading_days` from
  `optimization_config` (`365` for always-on crypto by default, often `252` for
  equities);
- optional trade-frequency penalization can be enabled with
  `min_trades_per_year` and `trade_penalty_factor` to avoid low-trade Sharpe
  overfitting; leaving either unset keeps existing behavior unchanged;
- `mode_2_sbb` uses seeded train-fold synthetic simulation on strategy returns
  to estimate synthetic OOS robustness. Default `sbb_simulation="stationary"`
  preserves legacy stationary block bootstrap behavior;
- `mode_3_flat_minima` runs Optuna trials, clusters the top trial region, and
  selects the medoid or snapped centroid of the densest stable cluster instead
  of a sharp isolated peak;
- `mode_4_is_only_robust` is strict train-only selection. It optimizes IS,
  splits each IS fold into subperiod shards, scores temporal robustness from
  shard Sharpe stability, combines that with the existing plateau cluster
  score, and selects the medoid/centroid before any OOS scoring. OOS is only
  used afterward for reporting and final stitched validation;
- `mode_5_full_robust` is full-sample robust calibration, not WFO/OOS
  validation. QuantBT treats the whole supplied history as one calibration
  fold, uses Optuna plus robust selection across the full sample, and labels
  metadata with `validation_claim="none_full_sample_calibration"`. Use this
  after a strategy already passed separate validation, when the goal is to
  choose one production parameter set that survived all available regimes.
  Supported selectors are:
  `full_robust` (default temporal plus plateau),
  `full_plateau_robust` (dense parameter plateau only),
  `full_temporal_robust` (best subperiod stability among top trials), and
  `full_best` (best full-sample objective, highest overfit risk);
- opt-in diagnostics-first Mode 5 uses a typed
  `optimization_config.mode5_calibration` to bind verified dossier, sealed
  researcher recipe, data rights and original endpoint execution. Its four
  research selector slots do not replace the legacy selectors above. See
  [Public Diagnostics-First Mode 5](mode5/PUBLIC_CALIBRATION_V1.md) for exact
  sampler, prepared retention, failure, measurement and selected-audit rules;
- source-branch opt-in [winner qualification and archive donors](diagnostics/MODE5_WINNER_QUALIFICATION.md)
  add exact-candidate evidence and current-contract coordinate reevaluation on
  the existing endpoint/result interfaces. Researchers choose whether to use
  them; no automatic router, default replacement or new financial engine;
- numba accelerates repeated scoring/bootstrap loops when installed; Python /
  NumPy fallback remains available for debug and equivalence tests.

Mode 1 objective:

```text
Stage 1 Optuna objective = mean(IS_sharpe_after_penalties)

Stage 2 candidate objective = mean_oos_sharpe
                            - candidate_decay_lambda * std(IS - OOS)
                            - candidate_decay_gamma * max(0, mean(IS - OOS))
```

Mode 2 SBB objective:

```text
synthetic = mode_2_simulation(train_return_proxy)
objective = mean(synthetic_sharpe)
            - sbb_decay_lambda * max(0, IS_sharpe - mean(synthetic_sharpe))
            - sbb_std_penalty * std(synthetic_sharpe)
```

Mode 2 simulation choices:

- `stationary`: seeded stationary block bootstrap over IS strategy-return
  proxy. This is the default and fastest option.
- `regime`: trailing-volatility regimes are estimated on IS returns only, then
  blocks are sampled from selected regimes. Use `regime_weights` to stress the
  synthetic OOS mix, for example `{"high": 0.7, "low": 0.3}`.
- `stress`: demeaned IS returns are scaled by `stress_vol_multiplier` before
  SBB. This is useful for fast 1.5x/2x volatility stress tests.
- `garch`: fits `arch` GARCH(p, q) on IS returns only and simulates
  volatility-clustered paths. It is optional, slower than SBB, and should be
  used with enough train bars.

Regime-conditioned example:

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="2022-01-01",
    split_frequency="monthly",
    target_mode="signal_notional",
    optimization_mode="mode_2_sbb",
    optimization_config={
        "sbb_simulation": "regime",
        "sbb_samples": 512,
        "sbb_block_length": 24,
        "regime_count": 3,
        "regime_lookback": 48,
        "regime_weights": {"high": 0.6, "normal": 0.3, "low": 0.1},
        "scoring_trading_days": 365,
        "use_numba": True,
    },
    optuna_trials=150,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
)
```

GARCH stress example:

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode=2022,
    split_frequency="quarterly",
    target_mode="signal_notional",
    optimization_mode="mode_2_sbb",
    optimization_config={
        "sbb_simulation": "garch",
        "sbb_samples": 128,
        "garch_p": 1,
        "garch_q": 1,
        "garch_dist": "t",
        "garch_vol_multiplier": 1.5,
    },
    optuna_trials=80,
)
```

Mode 3 flat-minima selector:

```text
1. score trials with the same IS-only objective as mode_1_decay;
2. take the top flat_top_fraction trials;
3. normalize numeric/categorical params into [0, 1];
4. density-cluster the top region with flat_eps and flat_min_samples;
5. select `flat_selector="medoid"` or `flat_selector="centroid"`;
6. if centroid is selected, snap it back to the declared param grid and
   include it in the frozen OOS candidate set.
```

Mode 4 IS-only robust selector:

```text
1. Optuna objective = IS score only.
2. Freeze top candidates with top_is_fraction or top_is_k.
3. Split each train fold into is_subperiods shards.
4. For each candidate, compute shard Sharpe values on IS only.
5. Temporal score:
   temporal = median(shard_sharpe)
            + q25_weight * q25(shard_sharpe)
            - dispersion_penalty * MAD(shard_sharpe)
6. Cluster top candidates in parameter space using flat_eps/flat_min_samples.
7. Plateau score reuses the existing plateau lower-tail/median/std logic.
8. Final train-only score:
   final = temporal_weight * temporal
         + plateau_weight * plateau_score
         - optional_bootstrap_penalty
         - optional_complexity_penalty
9. Select flat_selector="medoid" or "centroid"; then evaluate OOS only for
   reporting/audit.
```

Example:

```python
wfo = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    split_mode="walk_forward_2022",
    split_frequency="quarterly",
    target_mode="pct_equity",
    optimization_mode="mode_4_is_only_robust",
    optimization_config={
        "top_is_fraction": 0.10,
        "is_subperiods": 6,
        "q25_weight": 0.30,
        "dispersion_penalty": 0.50,
        "temporal_weight": 0.65,
        "plateau_weight": 0.35,
        "flat_eps": 0.12,
        "flat_min_samples": 5,
        "flat_selector": "medoid",
        "scoring_backend": "endpoint",
        "scoring_trading_days": 365,
        "min_trades_per_year": 100,
        "trade_penalty_factor": 0.5,
        "use_numba": True,
    },
    optuna_trials=600,
    optuna_early_stopping=250,
    random_seed=42,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=0.5,
    fee=0.0005,
)
```

Full-sample robust calibration example:

```python
cal = QuantBTEndpoint.walk_forward(
    strategy_class=strategy,
    target_mode="pct_equity",
    optimization_mode="mode_5_full_robust",
    optimization_config={
        "candidate_selection_metric": "full_robust",
        "top_is_fraction": 0.10,
        "is_subperiods": 8,
        "flat_eps": 0.12,
        "flat_min_samples": 5,
        "temporal_weight": 0.65,
        "plateau_weight": 0.35,
        "scoring_backend": "endpoint",
        "scoring_trading_days": 365,
        "min_trades_per_year": 100,
        "trade_penalty_factor": 0.5,
    },
    optuna_trials=600,
    random_seed=42,
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=0.5,
    fee=0.0005,
)
result = cal.backtest(data=df, param_ranges=param_ranges)
production_params = result.metadata["walk_forward"]["best_trial"]["params"]
```

Optional trade-frequency penalty:

```text
required_trades = min_trades_per_year * fold_duration_days / 365
penalty = trade_penalty_factor * max(0, 1 - actual_trade_count / required_trades)
penalized_sharpe = raw_sharpe - penalty
```

`actual_trade_count` is the number of initial non-zero fold positions plus
timestamp-to-timestamp position changes, not the notional size of those changes.
This keeps the penalty focused on under-trading rather than allocation
magnitude.

## Domain-Agnostic Optimization Adapters

Use standalone optimization adapters when you want Optuna tuning without WFO
fold stitching:

```python
from quantbt import (
    OptimizationConfig,
    SamplerConfig,
    OptunaOptimizer,
    PreparedSignalEvaluator,
    SharpeObjective,
)

endpoint = QuantBTEndpoint.signal_notional(
    backend="native_vectorized",
    initial_capital=20_000,
    leverage=5,
    alloc_per_trade=10_000,
    fee_rate=0.0002,
    use_funding=False,
)

prepared = endpoint.prepare_service_context(
    data=df,
    symbols=["BTCUSDT"],
)

evaluator = PreparedSignalEvaluator(
    prepared_context=prepared,
    strategy_func=lambda params: build_signal(df, params),
    objective_builder=SharpeObjective(),
)

study = OptunaOptimizer(
    evaluator=evaluator,
    config=OptimizationConfig(
        study_name="signal_search",
        n_trials=200,
        show_progress_bar=False,
    ),
    sampler_config=SamplerConfig(name="tpe"),
)

result = study.optimize(param_ranges=param_ranges)
```

Routes:

- `PreparedSignalEvaluator`: repeated single-symbol native-vectorized signal
  replays.
- `PreparedIntrabarEvaluator`: compact entry/SL/TP/trailing frames through
  `QuantBTEndpoint.intrabar_bracket(...).prepare_intrabar(...)`.
- `PreparedPortfolioEvaluator`: repeated native-portfolio position matrices.
- `GenericEndpointEvaluator`: arbitrage, grid/DCA, options, or any endpoint
  where `build_run_inputs(params)` can call `run_func(**inputs)`.

The optimizer core does not shift signals and does not own look-ahead
prevention. Strategy/research code owns feature causality; QuantBT endpoints
own execution simulation, fills, PnL, fee, funding, margin, and liquidation.
See [Domain-agnostic optimization](optimization.md) for full examples.

## Service Integration Pattern

Recommended shape for alpha services:

```python
def run_alpha_backtest(df, cfg):
    bt = QuantBTEndpoint.signal_notional(
        backend=cfg.get("backend", "native_vectorized"),
        initial_capital=cfg["initial_capital"],
        leverage=cfg["leverage"],
        alloc_per_trade=cfg["alloc_per_trade"],
        fee_rate=cfg.get("fee_rate", 0.0002),
        slippage_bps=cfg.get("slippage_bps", 0.0),
        use_funding=cfg.get("use_funding", False),
    )
    result = bt.backtest(
        data=df,
        signal_col=cfg.get("signal_col", "position"),
        symbols=[cfg.get("symbol", "DEFAULT")],
    )
    return {
        "result": result,
        "metrics": bt.full_report(),
        "metadata": result.metadata,
    }
```

Rules for services:

- construct a new endpoint per run configuration;
- pass data and signal only to `backtest()` / `simulate()`;
- store `result.metadata` with run artifacts;
- use factory defaults unless the strategy requires a specific backend;
- use `native_vectorized` for broad sweeps and `native_event` or `nautilus` for
  fill-level validation.

## Options Endpoint

Supply one chain using `chain=` or the `data=` alias. Use `packages=` or
`strategy_run=` for option execution. Generic bar signals, prepared markets
and replay tapes are rejected on this route.

`QuantBTEndpoint.options(...)` is the Python-primary public route for native option
research. It is intentionally separate from `native_event` and generic
arbitrage because options require quote-side execution, premium-currency
cashflows, expiry/settlement, Greeks, and option margin.

Phase 70 correctness containment fails unsupported American, Quanto, and
physical-settlement requests before tape preparation. See
[Options P0 containment](options_p0_containment.md) for the exact capability,
financial-admission, margin, liquidation, and settlement contracts.

Minimal call:

```python
from quantbt import (
    OptionPackageIntent,
    OptionPackageLeg,
    OrderSide,
    QuantBTEndpoint,
)

bt = QuantBTEndpoint.options(
    initial_capital=20_000,
    reporting_currency="USD",
    initial_balances={"USD": 20_000},
    conversion_rates={"BTC": 100_000},
    fee_rate=0.0001,
)

package = OptionPackageIntent(
    timestamp_ns=int(chain["timestamp_ns"].min()),
    package_id="long-call",
    legs=(
        OptionPackageLeg(
            instrument_id="BTC-01FEB26-100000-C.DERIBIT",
            side=OrderSide.BUY,
            ratio=1.0,
        ),
    ),
    quantity=1.0,
)

result = bt.backtest(
    chain=chain,
    instruments=option_registry,
    packages=[package],
)

bt.show_metrics()
fills = result.fills_report
greeks = result.greeks_report
margin = result.margin_report
manifest = result.run_manifest
```

Required data:

- `chain`: canonical long-form option chain with `timestamp_ns`,
  `instrument_id`, venue/static fields, bid/ask/mark prices, bid/ask size,
  index/forward price, IV and Greeks columns where available.
- `instruments`: `OptionInstrumentRegistry`, list, or mapping of
  `OptionInstrumentSpec`.
- `packages`: optional sequence of `OptionPackageIntent`. Strategy/template
  code owns signal generation and package construction; the backend owns
  execution, ledger, margin, settlement, and reports.
- `strategy_run`: optional `OptionStrategyRun` produced by an adapter such as
  `build_gamma_scalping_strategy_run(...)`. When supplied, the endpoint reads
  `strategy_run.packages`, stores `selected_contracts`, and carries strategy
  metadata into the run manifest.
- `underlying`: optional underlying price tape as `Series` or `DataFrame`
  (`timestamp_ns`/`time` plus `close` or `price`). Required for first-class
  delta-hedged option results.

Useful config:

- `reporting_currency`: reporting/account currency, default `USD`.
- `initial_balances`: multi-currency starting balances. If omitted, QuantBT
  starts with `initial_capital` in the reporting currency.
- `conversion_rates`: required whenever premium/settlement currency differs
  from reporting currency, for example inverse BTC options reported in USD.
- `fee_schedule`: optional venue-like `OptionFeeSchedule`; otherwise the
  endpoint fee rate is applied as a simple execution fee.
- `option_execution`: optional `OptionExecutionConfig` for quote age, partial
  fill, limit fidelity, and depth fidelity settings.
- `option_margin`: optional `OptionMarginConfig`. Approximation models remain
  explicitly named; `require_venue_exact_margin=True` requires an
  `external_margin_validator` which returns `venue_exact=True`.
- `settlement_policy`: defaults to `explicit_events_only`. The legacy
  `settle_expired=True` alias is retained as a visibly non-certified
  last-tape-mark research fallback.
- `settlement_events`: expiry settlement events passed to `backtest(...)`.
  Official certification requires source, source timestamp, last-trading
  timestamp, expiry timestamp, and `source_is_official=True`.
- `liquidate_on_maintenance_breach`: defaults to `True`; maintenance is checked
  through the market/event timeline and liquidation uses adverse BBO prices.
- `prepared_cache`: optional `OptionPreparedRunCache` passed to `backtest(...)`
  when replaying many package sets over the same option chain. It checks
  chain content and the effective spread and source-latency limits. Reprepare
  when the market payload changes or a persisted tape lacks a chain fingerprint.
- `hedge_policy`: optional `OptionHedgeConfig`. If omitted, the endpoint uses
  `strategy_run.hedge_policy` when available.
- `net_option_delta`: optional externally supplied net-delta series. If omitted
  during a hedged run, QuantBT computes the path from executed option positions
  and observable chain Greeks.

The delta hedge represents one underlying across held positions. The implicit
price tape uses that underlying's own observations, and a held position with
an unavailable delta requires an explicit net-delta series. An explicit
underlying series must be denominated for the declared hedge instrument.

ACC-01 requires the converted opening wallet to match `initial_capital`
(`rel_tol=1e-10`, `abs_tol=1e-8` in reporting currency); `{}` follows the omitted
wallet default. Non-default generic account/execution settings that options do
not implement now raise `OptionCapabilityError`. Use option-specific controls.
Applied common fees are in reporting currency at effective execution time, with
original denomination and quote time retained separately. See the
[option migration details](portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md#option-wallet-and-financial-admission)
for config precedence, currency/basis examples and the limits of reconciliation.

Prepared cache pattern:

```python
from quantbt import OptionPreparedRunCache

cache = OptionPreparedRunCache.from_chain(chain, option_registry)

result = bt.backtest(
    chain=chain,
    instruments=option_registry,
    packages=packages,
    prepared_cache=cache,
)
```

Gamma-scalping adapter pattern:

```python
from quantbt import (
    GammaScalpingConfig,
    OptionHedgeConfig,
    OptionHedgePolicyType,
    QuantBTEndpoint,
    build_gamma_scalping_strategy_run,
)

strategy_run = build_gamma_scalping_strategy_run(
    chain,
    option_registry,
    GammaScalpingConfig(
        side="long",
        quantity=1.0,
        min_dte_days=10,
        max_dte_days=21,
        roll_dte_days=2,
        max_spread_bps=2_000,
        hedge_policy=OptionHedgeConfig(
            policy=OptionHedgePolicyType.FIXED_THRESHOLD,
            threshold=0.05,
        ),
    ),
)

bt = QuantBTEndpoint.options(
    initial_capital=100_000,
    reporting_currency="USD",
    initial_balances={"USD": 100_000},
    fee_rate=0.0002,
)

result = bt.backtest(
    chain=chain,
    instruments=option_registry,
    strategy_run=strategy_run,
    underlying=btc_spot_or_perp,
)

combined_equity = result.equity
option_only_equity = result.option_equity
hedge_log = result.hedge_report
selected = result.metadata["selected_contracts"]
```

For delta-hedged runs, `result.equity` is the combined option-plus-hedge
equity curve. The option-only curve remains available as `result.option_equity`.
The account path retains effective event snapshots, without a synthetic
`first_timestamp - 1ns` row. First-event returns include initial fill costs
relative to declared capital; hedge adaptation preserves the option ledger path.

Returned result:

- `OptionBacktestResult`, compatible with `BacktestResultV2`.
- Standard helpers: `.show_metrics()`, `.full_report()`, `.quick_plot()`,
  `.tearsheet()`.
- Option audit tables: `fills_report`, `packages_report`, `cash_report`,
  `marks_report`, `greeks_report`, `settlements_report`, `margin_report`,
  `margin_timeline_report`, `liquidation_report`, `accounting_reconciliation`,
  `attribution_report`, `hedge_report`, `option_equity`, `combined_equity`,
  `combined_returns`, and `run_manifest`.

Support discovery:

```python
QuantBTEndpoint.options_support_matrix()
QuantBTEndpoint.arbitrage_support_matrix()["OptionsVolArbSpec"]
```

`OptionsVolArbSpec` is routed to the specialized option route only. It should
not be executed through generic arbitrage package backends.

### Option Strategy Templates

Phase 8 adds package builders under `quantbt.options.templates` and re-exports
them from top-level `quantbt`:

```python
from quantbt import long_call, vertical, butterfly, calendar

pkg = vertical(
    timestamp_ns,
    long_option_id="BTC-C100",
    short_option_id="BTC-C110",
    quantity=1.0,
)
```

Supported V1 builders:

- `long_call`, `short_call`, `long_put`, `short_put`;
- `straddle`, `strangle`;
- `vertical`, `butterfly`, `condor`, `calendar`;
- `covered_call`, `collar`, `risk_reversal`.

The builders only emit `OptionPackageIntent`. They do not compute payoff, PnL,
margin, or Greeks. Covered-call and collar templates include an explicit
underlying leg for domain clarity; the Phase 7 native option endpoint executes
option-chain legs only, so mixed underlying+option execution remains a later
adapter/engine fidelity item.

## Common Errors

`single-symbol endpoint requires data DataFrame`

- Pass `data=df` to `%_equity`, `signal_notional`, `dca_ladder`, `orders`, or
  `nautilus_validation`.

`single-symbol endpoint requires signal or signal_col`

- Pass `signal=series` or `signal_col="column_name"`.

`signal_col='x' not found in data`

- Make sure the signal column is present after DataFrame construction.

`multi-symbol endpoint requires data dict or explicit closes`

- Portfolio and basket modes need `{symbol: DataFrame}` or explicit
  `closes/highs/lows`.

`orders endpoint requires orders=[OrderIntent(...), ...]`

- `QuantBTEndpoint.orders()` must be called with explicit orders in
  `simulate()`.

`basket endpoint requires a BasketSpec`

- Pass `basket=BasketSpec(...)` either to the factory or to `simulate()`.

`arbitrage endpoint requires an arbitrage spec`

- Build a spec such as `BasisArbitrageSpec` or `StatArbPairSpec`, then pass it
  to `QuantBTEndpoint.arbitrage(arb_type="...", spec=spec, ...)`.

`ARBITRAGE_NATIVE_CURRENCY_REQUIRED`

- Generic legacy arbitrage execution requires linear legs and zero borrow/yield.
  Use the explicit native-currency family request described under
  [Arbitrage](#arbitrage) for real spot; legacy specs are not translated and
  spot must not be marked as linear.

`is schema-validated but requires a specialized arbitrage engine`

- The spec exists, but should not be run through generic package execution.
  Check `QuantBTEndpoint.arbitrage_support_matrix()` for the supported route.
