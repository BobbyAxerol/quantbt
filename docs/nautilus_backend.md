# Nautilus Backend

**Current installed successor:** [report](upgrades/q121-16/GENERAL_INSTALLED_QUALIFICATION_REPORT.md)
qualifies core4782d5cd/sdistef725956/native9e29b7ef for the explicit partial
profile below.198pure per target, actual short partial TP/SL six-fill controls
and original/current cold checks pass. This supersedes the source-only artifact
gap below, not the persistent-stop/async/general margin limits.

**26November partial-liquidity source candidate:**
[report](upgrades/q121-16/NAUTILUS_PARTIAL_EXECUTION_REPORT.md) qualifies13named
native cases and two explicit refusal prefixes. `NautilusCandleExecutionV2`
uses one declared L2capacity snapshot per vertex; repeated quote pulses cannot
refill it. Native wallet/fills/positions remain authoritative. This new source
has not yet received wheel/sdist/installed-core qualification.

```python
from quantbt import (
    QuantBTEndpoint, NautilusCandleExecutionV2, NautilusVertexLiquidityV1,
)
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1

# Three UTC close-labelled candles, one symbol: initial close + 8vertices.
# Each pair is (bid quantity, ask quantity), in the planned feed order.
profile = NautilusCandleExecutionV2(
    ChronologicalOHLCV1(tuple(opening_ns), "OHLC"),
    price_ceiling=1300.,
    liquidity=NautilusVertexLiquidityV1(sizes=((.1, .1),) * 9),
)
endpoint = QuantBTEndpoint.orders(
    backend="nautilus", execution_contract=profile,
    initial_capital=10000., leverage=10., use_funding=False,
    slippage_bps=0., report_level="audit",
)
# endpoint.simulate(data=three_candles, symbols=["BTCUSDT"],
#                   order_commands=commands)
```

Use `plan_liquid_vertices` from `quantbt.core.nautilus_liquidity` to inspect
the exact book/quote clocks and symbol/vertex order before execution. Supply
exactly one capacity pair per planned book, on the native instrument lot
lattice. This is exogenous scenario liquidity, not inferred bar-volume capacity
or observed venue depth. MARKET entries require explicit IOC/FOK. V2 refuses
partially executed stop residuals after price recovery and empty first stop
crossings without persistent native trigger authority. Generic async, dynamic
margin/liquidation and independent strategy hedge accounts remain OPEN.

**26November source:** the [owned candle profile](upgrades/q121-16/OWNED_NAUTILUS_SOURCE_REPORT.md)
uses Nautilus1.230.0 for owned TP/SL/cycles with discrete quote vertices,
settlement pulses, native fees/currency/lot rounding and a financed envelope.
1176 pure controls and named actual native accounts are source-qualified;
new wheel/sdist/installed proof is pending. Generic bar routes below retain
their historical timing and do not silently select this profile.

The Nautilus adapter is an optional validation backend for smaller, high-fidelity
single-symbol runs. Native QuantBT engines remain the fast research path.

```python
from quantbt import AccountConfig, BacktestEngineV2, export_nautilus_report_bundle

engine = BacktestEngineV2(
    data=df,
    signals=signal,
    symbols=["ETHUSDT-PERP.BINANCE"],
    backend="nautilus",
    hedge_type="signal_notional",
    account=AccountConfig(initial_capital=20_000, leverage=5),
    alloc_per_trade=10_000,
    use_pyramiding=True,
    use_funding=False,
)

result = engine.result
result.show_metrics()

report_dir = export_nautilus_report_bundle(
    result=result,
    output_dir="reports",
    strategy_id="eth_nautilus_validation",
    make_quantstats=True,
    quantstats_periods_per_year=365,
    print_fills=True,
    fill_log_limit=300,
)
```

Supported Binance USDT perpetual validation instruments:

- `BTCUSDT-PERP.BINANCE`
- `ETHUSDT-PERP.BINANCE`
- `BNBUSDT-PERP.BINANCE`
- `SOLUSDT-PERP.BINANCE`
- `DOGEUSDT-PERP.BINANCE`
- `ARBUSDT-PERP.BINANCE`
- `LINKUSDT-PERP.BINANCE`

The adapter also accepts shorthand such as `ETHUSDT`, `SOL`, or `LINK`.
`ARP` is treated as an alias for `ARB`.

Scope:

- single-symbol signal series;
- sizing modes: `signal_notional`, `notional`, `unit`, and `%_equity`;
- endpoint/engine-level `use_pyramiding`, where `False` snaps raw signals to
  direction only and `True` preserves fractional signal scale;
- `%_equity` signal-series validation currently uses Nautilus instrument
  maker/taker fees and bar market execution. Endpoint `fee_rate` and
  `slippage` are preserved in metadata/report bundles, but custom fee/slippage
  are not injected into Nautilus' signal adapter yet. Funding/carry is also not
  applied in the current Nautilus signal-series path.
- Binance-style fractional crypto constraints are represented by
  `qty_step`/`lot_size`/`min_qty`/`min_notional`. `contract_size` remains a
  notional/PnL multiplier; it should not be changed to `0.001` just to allow
  fractional crypto lots.
- explicit single-symbol `OrderIntent` replay through
  `QuantBTEndpoint.orders(backend="nautilus", ...)`;
- explicit order types mapped to Nautilus order factory: market, limit,
  stop-market, and stop-limit where the Nautilus route is available;
- explicit order fields preserved where supported: TIF, reduce-only, and tags;
- experimental DCA/grid structured package validation through
  `QuantBTEndpoint.nautilus_dca_grid(...)`;
- experimental bracket/OCO validation through
  `QuantBTEndpoint.nautilus_bracket_orders(...)`, with sibling cancellation
  when a TP/SL exit fills;
- experimental basket/pair package validation through
  `QuantBTEndpoint.basket(backend="nautilus", ...)`;
- experimental multi-symbol portfolio matrix validation through
  `QuantBTEndpoint.portfolio(backend="nautilus", ...)` for pre-scalable modes
  (`signal_notional`, `notional`, `unit`);
- external OHLCV bars through Nautilus `BarDataWrangler`;
- market delta orders to target signal notional for signal-series validation;
- account, orders, fills, and positions reports converted to
  `BacktestResultV2`.

Package and portfolio inputs use one market tape per canonical Binance
perpetual. A single alias such as `BTC` is supported. Supplying both
`BTC` and `BTCUSDT-PERP.BINANCE` in the same universe raises at
admission. Structured brackets and DCA plans scope their OCO group to the
instrument and package. Distinct instruments can therefore reuse a plan's
default ID and retain independent entry and exit receipts.

For a bracket with a resting limit or triggered entry, select
`NautilusCandleExecutionV1` or `NautilusCandleExecutionV2` with explicit
opening clocks and an OHLC or OLHC path. The vertex owner activates
protection from actual parent fills. The legacy package adapter rejects this
bracket before starting Nautilus, including requests with legacy depth
preflight. The native fee, quote and fill clocks remain visible in the typed
profile's reports.

With the default `price_grid_policy="strict"`, the candle adapter checks
executable vertices against each instrument's tick before opening the
native account. A supplied limit or trigger off that grid is rejected at
command processing. An invalid amend or replace leaves the working order
in force.

Choose `price_grid_policy="round_to_tick"` for an explicit modeled
projection. On a 0.1 grid, High 104.99 becomes 105.0 and can fill a TP
at 105.0. The quote, book and closing mark use the same encoded price.
The price-grid receipt records projected vertices and their source and
effective prices in audit and standard results. Lifecycle events show
the requested and effective limit or trigger on projected commands.
Score results keep projection counts. Generated protection uses the
native tick on the actual owned VWAP and records both prices on submit.
[Execution validation](execution_validation.md#check-the-clocks-and-path).

Legacy MARKET brackets activate each exit after a committed fill of its
declared parent, including legs admitted by depth preflight. At submission,
an exit is bounded by its parent's remaining actual fill even when
`reduce_only_exits=False`. Immediate exits also respect the current opposite
position. IOC can submit the smaller eligible quantity. FOK requires its
whole requested quantity. Refusal receipts identify the submission clock
and the quantity where applicable. The package order map links submitted
legs to native client order IDs and records `native_submitted_quantity`
alongside the prepared `native_lot_quantity`.

Report bundle:

- `export_nautilus_report_bundle(...)` writes a self-contained evidence folder
  containing raw Nautilus `account_report.csv`, `orders_report.csv`,
  `fills_report.csv`, `positions_report.csv`, normalized `trade_log.csv`,
  `fill_log.txt`, `run_manifest.json`, `metrics_summary.json`,
  `config.json`, equity/returns CSVs, and optional `quantstats_daily.html`.
  `config.json` is auto-filled from endpoint/result run metadata using grouped
  `effective_*` sections for capital, leverage, fees, slippage, sizing,
  funding, instrument, and timeframe. Extra `config={...}` values are saved
  under `annotations`, not mixed into the effective execution settings.
- QuantStats input is daily-resampled from the equity curve by default, which
  is safer for multi-year intraday runs than treating raw 15m returns as daily
  returns. The default annualization is `quantstats_periods_per_year=365` for
  crypto; override it for stocks/futures if needed.
- `fill_log_mode` supports `fills_only`, `order_events`, and `bars_debug`; all
  modes are bounded by `fill_log_limit`.
- Explicit-order runs add `input_mode`, `order_count_input`,
  `cancelled_count`, and `rejected_count` to `run_manifest.json` and
  `metrics_summary.json`.

Certification bundles:

```bash
PYTHONPATH=/root/bobby/pool_alpha poetry run python3 \
  quantbt/benchmarks/run_phase15a_nautilus_certification.py \
  --include-nautilus \
  --rows 96
```

Close-bar basis and stat-arb validation require an explicit
`ArbExecutionPolicy(kind="best_effort")`. The adapter submits each leg
independently. Atomic package requests return
`NAUTILUS_PACKAGE_EXECUTION_UNSUPPORTED` before execution. Use the native
package owner for an all-or-none simulation.

Close-bar portfolio validation applies requested quantity grids and minimum
opening order sizes at the observed close. The lot grid must be compatible
with the native instrument. Nonzero or explicitly scheduled funding on this
route returns `NAUTILUS_PORTFOLIO_FUNDING_UNSUPPORTED`. Native portfolio
routes support their documented funding profiles. The report records the
applied instrument maker/taker fees and preserves requested generic fees
separately, including on the V1 and V2 candle routes.

Phase 15A exports representative stakeholder bundles for:

- single-symbol `%_equity` signal validation;
- explicit `OrderIntent` replay;
- basket package replay;
- portfolio matrix package replay;
- basis-arbitrage package replay when the required instrument route is
  available.

Each successful workflow writes the normal Nautilus report bundle plus:

- `native_vs_nautilus_parity.csv`;
- `tolerance_profile.json`;
- `known_differences.md`;
- `certification_summary.json`.

If `nautilus-trader` or a required instrument route is missing, the runner
marks the workflow as `skipped`. A skipped row is not a pass claim; it is an
honest dependency/instrument availability statement.

`%_equity` diagnostic:

```python
diag = bt.nautilus_pct_equity_diagnostic(
    data=df_result,
    signal_col="pos_weight",
    native_fee_round_trip=0.0005,
    native_use_funding=True,
    native_slippage=0.0002,
)
```

The diagnostic reports signal transitions vs Nautilus orders/fills, fee
convention differences, unsupported custom slippage/funding, and lot-size
constraints.

Parity audit:

- `build_native_nautilus_parity_report(native_result, nautilus_result)` builds
  an order/fill/equity comparison table for explicit-order runs.
- `summarize_native_nautilus_parity_report(...)` returns compact max-diff and
  pass/fail diagnostics for stakeholder review.
- `build_nautilus_depth_parity_summary(result)` summarizes optional preflight
  depth diagnostics versus submitted Nautilus orders and committed executions.
- `build_nautilus_depth_execution_report(result)` returns row-level depth
  fill-price / quantity versus Nautilus fill-price / quantity comparison for
  package workflows. It links the preflight row to the native client order ID
  and aggregates partial receipts by that ID. Missing and extra executions,
  wrong instruments or sides, and clock mismatches fail the comparison.
  Archives require a unique symbol, side and clock when native IDs are absent.
  Ambiguous or incomplete receipts report `insufficient_evidence`.
  A fill above the recorded native submission or a partial FOK receipt reports
  `quantity_diff` when the requested quantity is available.
  Deferred orders with no preflight fill projection report
  `native_lifecycle_unmodeled`; the row still carries its actual receipts.
- The table includes requested quantity/price, fill price, fee, position after
  fill, equity and diffs.
- Use this report to make native-vs-Nautilus differences visible during
  validation instead of relying only on final equity.

Execution-depth preflight:

- `simulate_nautilus_order_package_depth(...)` is an opt-in deterministic
  preflight layer for package orders before deeper Nautilus simulation.
- It does not replace Nautilus. It validates package-level assumptions that are
  easy to inspect quickly:
  - high/low touch eligibility for limit and stop orders;
  - latency-bar shifting;
  - queue-ahead and volume participation caps;
  - optional partial fills;
  - reduce-only caps to current simulated position;
  - OCO sibling cancellation after the first TP/SL exit fill;
  - all-or-none package rejection for basket/arbitrage groups.
- Existing endpoints do not enable this policy by default.
- Phase 15B adds explicit depth tiers:
  - `depth_model="ohlcv_volume_cap"` is the default Level-1 model. It uses
    OHLCV touch/volume assumptions and preserves all legacy behavior.
  - `depth_model="synthetic_book"` is a Level-2 stress model. It builds a
    deterministic book from spread, level spacing, level depth, slope,
    participation and queue-ahead assumptions. It is useful for conservative
    execution stress tests, but it is not venue L2 replay.
  - `depth_model="l2_replay"` is provider-gated and raises until real snapshots,
    incremental updates and trade prints are wired. Only this future route can
    make true order-book / queue-priority claims.

```python
from quantbt import NautilusExecutionDepthConfig, simulate_nautilus_order_package_depth

preflight = simulate_nautilus_order_package_depth(
    orders=plan.orders,
    data={"BTCUSDT-PERP.BINANCE": df_btc, "ETHUSDT-PERP.BINANCE": df_eth},
    config=NautilusExecutionDepthConfig(
        all_or_none_packages=True,
        allow_partial_fills=True,
        max_participation_rate=0.05,
        queue_ahead_qty=10.0,
        latency_bars=1,
    ),
)

preflight.order_report
preflight.package_report
preflight.orders  # accepted / adjusted orders
```

Participation is a gross quantity budget shared by orders for the same
symbol and effective bar, including opposite sides. The preflight compares
declared decimal quantities and tracks their consumption across each
transaction. FOK requires the full requested quantity through conversion to
the public float quantity. A request that loses quantity at conversion is
rejected. Rejected orders and rolled-back groups leave the budget available
to subsequent orders.

The standalone preflight projects the effective bar. In the legacy Nautilus
package endpoints, conditional GTC orders are submitted at their effective
time and kept by Nautilus through later bars. The first scheduled IOC/FOK
bracket exit starts native-time capacity checks for immediate orders on that
instrument, including unrelated orders at the same clock. The depth report
marks delegated rows `native_lifecycle`. At the effective bar, modeled
volume, queue and synthetic book limits bound submission on the native lot
lattice. Actual fills consume gross participation across both directions and
synthetic depth on the executed side. An unfilled or denied IOC/FOK leaves
capacity available at that clock. The first actual exit fill cancels its
sibling. Nautilus supplies the execution price, fill quantity, fee and time.
Orders that share an active native-time depth budget must go through a common
package preflight. The adapter verifies the admitted roster and observed
OHLCV at the shared clocks before starting Nautilus. Re-run preflight from
the original intents when composing the roster or changing one of those bars.
A projected conditional IOC/FOK must terminate at its
effective bar, including a stop whose prior wick gave it modeled eligibility.
Direct standalone stops use the native trigger and TIF contract.

Legacy resting orders require OHLCV depth with zero queue ahead. With a
participation rate, a gross bound of eligible requests must fit every bar
where the resting orders can execute. The bound uses requested quantity and
observed bar volume. The adapter repeats the bound with the native lot
quantities before creating the engine, including both sides. A projected
effective-bar fill is floored to a whole lot within its approved quantity.
The gross participation check compares the declared decimal quantities
and volume limit, including equality at the cap.
Requests that require binding capacity, a synthetic book or queue ahead for
resting orders raise before the legacy engine starts. Use the explicit
`NautilusCandleExecutionV2` profile with vertex liquidity for supported
resting depth and partial fills. IOC/FOK and the standalone stress helper
keep their existing effective-bar scope.

Legacy reduce-only MARKET and LIMIT FOK orders require the full original
lot quantity in the actual native position at submission. An earlier fill
at the same clock updates the available position. An adapter refusal records
the requested and eligible quantities and the submission clock in
`nautilus_order_refusals`. Conditional reduce-only FOK on this legacy path
requires trigger-time authority and raises before the engine starts.

Candle V1/V2 check the complete reduce-only MARKET or LIMIT FOK quantity
on the native lot lattice against actual strategy inventory at submission.
An insufficient request produces a lifecycle refusal with both quantities.
Conditional reduce-only FOK requires trigger-time inventory authority and
is refused at admission. A replacement with invalid parent ownership, a
cycle through waiting children, an elapsed GTD deadline, insufficient
actual quantity for an immediately eligible reduce-only FOK, or a known
owned-cycle refusal is rejected before requesting cancellation of the working
order. Canceling the last entry of an unentered cycle can release its
policy for a valid replacement. If a replacement waits for an independent
parent, its reduce-only quantity is checked at actual activation. Valid
revisions use the native cancel acknowledgment before submission of the
replacement.

The all-or-none preflight keeps a package together across latency. Every
leg must have the same effective timestamp and full modeled capacity
before the package is submitted to Nautilus. At the same effective time,
all-or-none groups are evaluated before standalone orders. When a group
shares a native-time depth clock with a bracket, committed group fills
consume the same capacity. The initial synthetic book for an admitted group
comes from its preflight, including when the first projected candidate is
denied by native risk. Projected all-or-none reduce-only sizing requires
inventory independent of that native-time route.

The preflight requires a positive finite price for each observation it
uses. When partial fills are disabled, a reduce-only order must have
liquidity for the entire executable quantity after applying its position cap.

The synthetic book shares each price level across orders on the same
symbol, side and effective bar. Queue ahead consumes the initial book
once. With no explicit base depth, the first accepted order supplies the
base quantity for that side. A rejected FOK or rolled-back group leaves
the book available at its prior quantities. Each new bar starts with a
fresh modeled book.

Synthetic book stress:

```python
preflight = simulate_nautilus_order_package_depth(
    orders=plan.orders,
    data={"BTCUSDT-PERP.BINANCE": df_btc},
    config=NautilusExecutionDepthConfig(
        depth_model="synthetic_book",
        allow_partial_fills=True,
        max_participation_rate=0.05,
        queue_ahead_qty=0.25,
        synthetic_spread_bps=2.0,
        synthetic_level_spacing_bps=2.0,
        synthetic_levels=10,
        synthetic_base_depth_notional=25_000,
        synthetic_depth_slope=0.10,
    ),
)

preflight.order_report[
    [
        "status",
        "filled_qty",
        "fill_price",
        "levels_consumed",
        "requested_notional",
        "filled_notional",
    ]
]
```

Interpretation:

- market buys consume synthetic ask levels and market sells consume synthetic
  bid levels;
- limit and stop-limit orders still need high/low touch first, then consume
  only synthetic levels that respect the limit price;
- `max_participation_rate` caps execution by bar volume;
- `queue_ahead_qty` removes available quantity before the strategy gets filled;
- `allow_partial_fills=False` rejects orders that cannot be fully filled.

## Options Validation

Phase 9 adds an optional options validation helper:

```python
from quantbt.adapters.nautilus.options import (
    inspect_nautilus_option_support,
    validate_option_packages_with_nautilus,
)

support = inspect_nautilus_option_support()

validation = validate_option_packages_with_nautilus(
    chain=option_chain,
    instruments=option_registry,
    packages=[package],
    conversion_rates={"BTC": 100_000},
)

validation.support_report
validation.instrument_report
validation.quote_report
validation.component_parity_report
validation.native_result.fills_report
```

Current Phase 9 validation level:

- pins installed Nautilus version and option constructor availability;
- maps QuantBT `OptionInstrumentSpec` to Nautilus `CryptoOption` or
  `OptionContract` where constructor compatibility is available;
- builds a QuoteTick-equivalent table from option BBO rows;
- validates quote-driven semantics:
  - market buy at ask;
  - market sell at bid;
  - limit fill only when the BBO crosses the limit policy;
- labels component parity for quantity, fill timestamp, fill price, fee,
  settlement, realized cashflow and final equity.

Important interpretation:

- `validation_level="constructor_pinned_quote_surrogate"` means Nautilus
  option constructors and BBO matching semantics are pinned, while the final
  accounting run still uses the native QuantBT option backend.
- This is not yet a full Nautilus option backtest-engine replay.
- Reports intentionally do not collapse differences into one final-equity
  tolerance. Components are labelled separately so venue/constructor/execution
  gaps stay visible.
- Missing Nautilus or incompatible constructors return a skipped validation
  result with an explicit reason.

Not yet in the Nautilus adapter:

- initial margin and maintenance liquidation on the signal, explicit order,
  bracket and DCA routes. Nautilus 1.230 skips these checks for margin accounts,
  so an oversized order fills and equity can go below zero. Those routes also
  use the native Binance perpetual multiplier (`1.0`) and ignore a non-unit
  `contract_size` (reported in `ignored_contract_size` with a `UserWarning`).
  Portfolio, basket and market-IOC arbitrage targets reject non-unit
  `contract_size` and run `portfolio_close_admission` for initial margin at
  observed closes, but have no maintenance liquidation.
  `metadata["nautilus_margin_observation_v1"]` lists the bar closes at which the
  requested leverage or maintenance ratio was broken (with
  `intrabar_breaches_observed: False`), plus `unobserved_mark_at` /
  `unobserved_equity_at` whenever a held position lacks a finite mark or equity;
  a `UserWarning` names the first close and notes that bar-close observation
  does not prove admission rejection and cannot see intrabar breaches;
- full dynamic DCA ladder state management inside Nautilus is still future
  work; current package routes are preflight-mediated;
- exchange-native contingent order-list semantics are still represented by
  deterministic package cancellation unless Nautilus exposes stable native
  order-list routes for the target venue;
- real L2 replay requires external venue depth data and a provider adapter;
- portfolio-margin replication beyond diagnostics remains venue-specific
  future work.
- full Nautilus option engine replay with quote ticks, option instruments,
  spread instruments, account reports and venue-exact settlement is future
  work beyond the Phase 9 constructor-pinned validation helper.

DCA/grid, OCO/bracket, basket, and portfolio Nautilus routes are experimental
validation paths, not the fast research path. Broad research and optimization
should still use native QuantBT engines first, then Nautilus for trustee
execution validation.

Why optional:

- Nautilus provides exchange-like callbacks and an optimized core;
- dependency size and event overhead are not ideal for large optimizer grids;
- native QuantBT remains the default for broad alpha sweeps.

If Nautilus is not installed, `NautilusBacktestEngine.check_available()` raises
a clear `ImportError`.
