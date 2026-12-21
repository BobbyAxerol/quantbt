# Portfolio Engine V3 Methodology

The [current workload inventory and general upgrade contract](portfolio_execution_upgrade.md)
separates allocation, target timing, shared-capital admission, conditional
matching and multi-alpha inventory. Roadmap sections below do not certify
`portfolio()` as a TP/limit matcher or a general rebalance scheduler.

## Conditional Execution Boundary (2026-11-25 candidate)

See the [current execution guide](conditional_execution.md) for the audited
contracts. Portfolio targets execute at close; TP/SL/limit/stop inputs do not
create orders and unsupported common-endpoint arguments now reject. The
`native_vectorized` portfolio alias supports `longshort` only; use
`native_portfolio` for the other allocation transforms. `unit` uses the declared
allocation/first-price scale, while `target_units` is literal units where
supported. Carried-position risk uses simultaneous adverse symbol extrema as a
conservative stress convention, not observed joint chronology. Missing ranges
and ignored conditional feature columns now warn before an account runs.

## Close-target portfolio input and return contracts

On the default backend, direct, prepared and WFO paths resolve the same
configuration. Omitting `contract_size` uses 1. Explicit `None` selects 1
for crypto or 100 for stock. With funding enabled, omitting `funding_rate`
uses 0 and explicit `None` uses 0.0001 per UTC 8-hour event. A supplied
scalar or per-symbol rate overrides the default. Disable funding explicitly
when the profile has no funding.

### Close targets on different calendars

For the standalone `QuantBTEndpoint.portfolio(backend="native_portfolio")`
close-target route, supply `datetime_index` to set the execution clock
explicitly. Without it, direct and prepared runs use the sorted union
of the selected symbols' timestamped closes. Use labeled series or
frames for asynchronous inputs. The order of symbols does not choose
the clock. A target timestamp alone cannot create an execution bar.

For example, A has no row at 12:00 and B has a close of 100. If A
needs no trade, B can exit at 100 at 12:00. If the same rebalance
requires a trade in A, the joint update still needs an executable
price for A. See the [two-market test](../tests/q12116/test_portfolio_missing_clock.py)
and [staggered calendar test](../tests/q12116/test_portfolio_sparse_union.py).

**Migration.** Earlier runs could inherit only the first symbol's
calendar. To reproduce that clock, pass that symbol's index as
`datetime_index` to `backtest` or `prepare_service_context`. Recreate
prepared contexts when the calendar changes. This rule is local to
close targets. Conditional execution, WFO and explicit calendar
contracts keep their own clock rules.

For `hedge_type="unit"`, each instrument's first eligible close on
the chosen calendar fixes its scale, even if that quote precedes the
first nonzero target. With a budget of 100 and a multiplier of 2, a
first eligible close of 80 anchors 0.625 units. If an explicit calendar
starts later and the first eligible close is 100, the same signal
anchors 0.5 units. An earlier quote may still appear as a valuation
mark. Check the [calendar and sizing examples](../tests/test_phase16_prepared_service_context.py)
before comparing runs on different calendars.

The portfolio calendar can include bars without a quote for a symbol.
Carried prices remain available to value positions. With the default
zero-staleness policy, an order needs an observed close for its symbol.
`signal_notional` fixes the units for each signal at its first eligible
execution price after the portfolio's initialization bar. An earlier
valuation mark can represent the pending target.

For the default native long/short portfolio with pyramiding enabled,
`signal_notional` scales each signal by `alloc_per_trade` (default 100,000).
Setting `initial_capital` changes the wallet. Set the allocation explicitly
to size from a different budget. At an entry price of 100 with a multiplier
of 3 and a whole-lot step, a signal of 0.003 requests 300 of notional on
the default budget, enough for one lot. With an allocation of 10,000 the
same signal requests 30 and rounds to zero lots. See the [long and short
funding examples](../tests/q12116/test_signal_budget_vs_equity.py).

`target_units` preserves the submitted units where supported. Nautilus
package orders use the matching instrument's observed OHLCV. The portfolio
report uses the declared calendar in chronological UTC order for valuation.
Price-series-only input uses zero bar volume, recorded in
`nautilus_bar_volume_source`. The Nautilus portfolio adapter supports unit
contract multipliers, as defined by its validation instruments.

`return_contract="positive_capital_prefix_v1"` includes the return into
zero or negative equity. Subsequent bar returns are unavailable (`NaN`),
and periodic statistics and CAGR use only the valid prefix. WFO meta
observations record the sample size and mark capital exhaustion as censored. The full equity,
PnL, position and turnover paths remain available. Gross leverage and net
exposure ratios are unavailable at valuations with zero or negative equity.

## Account Correctness Repair (2026-10-21)

The [account repair and migration report](portfolio_review/REPAIR_REPORT.md)
supersedes historical claims below where they concern ignored account options,
contract multipliers, funding gaps, delta-order minimums, accepted legacy units
or liquidation attribution. Generic portfolio execution is gross-cross netting
at close. Unsupported account/fill modes now fail explicitly. Quantity minima
apply to actual increasing delta orders, with reduction/close exemptions.
Default8h funding sums all events in a carried interval; coarse bars use the
closing-price valuation proxy and do not reconstruct intrabar collateral paths.
Trade/action metrics require their declared ledgers; default compatibility
statistics are labelled with their actual populations.

Portfolio Engine V3 is the roadmap for replacing the current compatibility
portfolio path with a native, array-first, institutional-grade engine.

The key rule is simple: legacy behavior is an oracle, not a permanent design.
We keep it until the new engine proves that it preserves existing alpha meaning
or intentionally improves a documented flaw.

## Phase 11A - Domain Contract

Implemented in `quantbt.core.portfolio`.

Public helpers:

```python
from quantbt import (
    PortfolioDomainSpec,
    portfolio_capability_matrix,
    validate_portfolio_result_contract,
)
```

Current native portfolio modes:

- `longshort`
- `market_neutral`
- `directional`
- `equal_weight`
- `risk_parity`
- `beta_neutral`

Current legacy-compatible sizing modes:

- `signal_notional`
- `signal`
- `notional`
- `unit`

Native portfolio roadmap sizing modes:

- `signal_notional`
- `signal`
- `notional`
- `unit`
- `%_equity`
- `target_weight`
- `target_notional`
- `target_units`
- `fixed_notional`
- `gross_exposure`
- `net_exposure`
- `dca_ladder`

Example validation:

```python
spec = PortfolioDomainSpec(
    mode="market_neutral",
    sizing_mode="signal_notional",
)

report = validate_portfolio_result_contract(result, spec, raise_on_fail=True)
```

The validator checks accounting reconciliation, required reports, margin
columns, exposure identities, and mode-specific invariants.

## Phase 11B - Native Core

Implemented as an explicit backend:


```python
endpoint = QuantBTEndpoint.portfolio(backend="native_portfolio")
```

The default is now `native_portfolio`. Use `backend="legacy_portfolio"` when a
run must reproduce historical legacy behavior.

Current Phase 11C behavior:

- array-first market and signal packing;
- NumPy portfolio-mode transforms;
- `_engine_portfolio` kernel execution for exact legacy parity;
- V2 result reports for target units, accepted units, exposure, margin,
  per-symbol PnL, fees, funding, turnover, and contract validation;
- explicit support for:
  - `signal_notional`;
  - `signal`;
  - `notional`;
  - `unit`;
  - `%_equity`;
  - `target_weight`;
  - `target_units`;
  - `target_notional`;
  - `fixed_notional`;
  - `gross_exposure`;
  - `net_exposure`.

Equity-dependent sizing modes use the native equity-aware portfolio kernel and
size from live equity at the execution bar. `dca_ladder` remains on the
DCA/grid engine because it requires intrabar high/low grid-trigger semantics,
not simple target-matrix sizing.

## Phase 11C - Institutional Validation

Phase 11C adds mock-domain institutional validation:

- mock scenario tests;
- legacy parity tests;
- benchmark runs;
- migration documentation.

Covered mock scenarios:

- flat book;
- long-only;
- short-only;
- long/short;
- long-to-short and short-to-long reversal turnover;
- market-neutral rebalance;
- market-neutral missing-side rejection/zero exposure;
- equal-weight rebalance;
- causal inverse-volatility risk-parity allocation without backward-filled
  warm-up;
- beta-neutral allocation;
- price drift without signal change;
- missing data;
- leading missing/non-tradable price;
- fee and funding reconciliation;
- slippage reconciliation;
- leverage and buying-power gate;
- post-cost reversal margin rejection;
- margin rejection;
- liquidation audit without fake force-flat fees.

Any intentional difference from legacy behavior must be explicitly named,
tested, and documented.

Default-readiness status:

- `QuantBTEndpoint.portfolio(...)` defaults to `native_portfolio`;
- `PortfolioBacktestEngine(...)` defaults to `native_portfolio`;
- `backend="legacy_portfolio"` remains available;
- deterministic parity audit lives in
  `benchmarks/portfolio_real_parity_report.md`;
- `dca_ladder` is intentionally rejected by native portfolio and remains on the
  DCA/grid endpoint.

## Phase 41 - Corrected Close-To-Close Portfolio Accounting

Phase 41 fixes the production accounting contract for native portfolio
long/short and risk-parity research while keeping the endpoint stable.

The engine remains a close-to-close vectorized portfolio simulator. It does not
shift signals and does not claim intrabar portfolio fills. Strategies must pass
causal target positions at the intended execution timestamp.

Canonical rebalance delta:

```text
delta_qty = accepted_target_qty - previous_qty
```

All rebalance accounting now derives from this one delta:

```text
traded_notional = abs(delta_qty) * execution_price * contract_size
fee_cost        = traded_notional * one_way_fee_rate
slippage_cost   = abs(delta_qty) * close * contract_size * slippage_rate
```

This matters most for reversals. A move from `+1` to `-1` is a trade of
`2 units`, not zero turnover from unchanged absolute exposure.

Slippage uses `ExecutionConfig.slippage_bps`:

```python
from quantbt import ExecutionConfig, QuantBTEndpoint

bt = QuantBTEndpoint.portfolio(
    portfolio_mode="longshort",
    hedge_type="target_units",
    execution=ExecutionConfig(slippage_bps=2.0),
    fee_rate=0.0002,  # canonical one-way fee
)
```

QuantBT uses one fee contract across native backends:

```text
fee_rate = one-way fee charged on each accepted fill side
```

Legacy `fee` remains accepted for old notebooks and means round-trip fee. The
compatibility layer converts `fee` to canonical one-way fee before native
portfolio sees it. Explicit `fee_rate` has priority over `fee`.

The historical `MultiSymbolPortfolio` class follows the same rule after Phase
41: `fee_rate` is one-way; `fee` is the optional round-trip compatibility alias.

Native portfolio metadata exposes:

```python
result.metadata["fee_rate_oneway"]
result.metadata["canonical_one_way_fee_rate"]
result.metadata["slippage_bps"]
result.metadata["fee_total"]
result.metadata["slippage_total"]
result.metadata["turnover_total"]
result.metadata["slippage_series"]
result.metadata["portfolio_reconciliation_report"]
```

The reconciliation report checks portfolio totals against symbol-level
attribution for fee, slippage, PnL, and accepted positions. Full reports also
assign specific rebalance rejection reasons such as `NON_TRADABLE`,
`STALE_PRICE`, `POST_COST_MARGIN`, `INVALID_TARGET`, `MIN_QTY`, and
`MIN_NOTIONAL` where the available arrays can identify the cause.

Buying-power validation is post-cost:

```text
post_trade_equity = equity - fee_cost - slippage_cost

post_trade_equity >= target_initial_margin
post_trade_equity >= target_maintenance_margin
```

This prevents a same-gross reversal such as `+1 -> -1` from being accepted when
fees/slippage would push equity below margin requirement.

Risk parity is causal. Rolling volatility no longer uses backward-fill. Warm-up
bars without enough observations produce zero risk-parity exposure. This avoids
using future volatility information to size early bars.

Missing-price handling is explicit for native portfolio:

- leading missing price is not tradable;
- rebalance on a non-tradable symbol is rejected atomically;
- held positions can still mark on the last valid price;
- future work may expose structured rejection reason codes and stricter stale
  policies.

## Phase 11D - Nautilus Validation

Implemented for portfolio package validation. Nautilus validates representative
portfolio packages as a third-party event-driven trustee. The native portfolio
engine remains the optimizer and research hot path; Nautilus validates
execution/accounting behavior for selected runs.

The endpoint route:

```python
result = QuantBTEndpoint.portfolio(
    backend="nautilus",
    portfolio_mode="market_neutral",
    hedge_type="signal_notional",
    alloc_per_trade={"BTCUSDT-PERP.BINANCE": 50_000, "ETHUSDT-PERP.BINANCE": 50_000},
    initial_capital=1_000_000,
).simulate(
    positions=positions_df,
    data=data_dict,
    symbols=["BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"],
)

validation = result.metadata["portfolio_nautilus_validation_report"]
```

Important implementation rule: Nautilus package orders are compiled from the
native portfolio `target_units_report`, not directly from raw signals. This
means `market_neutral`, `directional`, and `equal_weight` transforms are applied
before the third-party validation run. The target planner uses a zero-cost
native close reference. Equity-dependent target sizes refer to that path.
Actual Nautilus fees, fills and equity belong to the matching account. The
result records the planner as `portfolio_target_source`.

On the close-bar profile, observed closes drive target IOC attempts. Each
active target is compared with actual Nautilus positions at the next observed
close, so a rejected or partial attempt can be retried while the target still
applies. Targets backed by an explicit depth forecast and Candle V1/V2 use
target transitions. The close-bar growth check uses gross notional, declared
account leverage, maintenance and taker fees. Completed reductions release
margin before this check.

For `market_neutral`, a growth batch must retain both position signs after
lot quantization and minimum-size checks. Native IOC matching can still
produce unequal fills. The result's `portfolio_net_notional` series gives
the actual residual exposure at each close. The validation report counts
executions from retained receipts and compares the valuation calendar, close
marks, and full NAV path. It reports the maximum absolute NAV difference and
the first bar outside tolerance. Evidence is unavailable when required
retained observations or the fill count cannot be established.

Validation targets:

- order and fill count;
- fill price policy;
- fee convention;
- gross/net exposure path;
- final equity;
- drawdown and account timeline.

Public helpers:

```python
from quantbt import (
    build_portfolio_nautilus_position_report,
    build_portfolio_nautilus_validation_report,
)
```

## Phase 12B - Prepared Cache And Report Optimization

The native portfolio backend now exposes prepared-array APIs for services and
WFO loops that replay many parameter sets over the same market tape.

```python
from quantbt.backends import NativePortfolioBackend, NativePortfolioConfig
from quantbt import AccountConfig

backend = NativePortfolioBackend(
    NativePortfolioConfig(
        account=AccountConfig(initial_capital=250_000, leverage=5),
        fee_rate=0.0002,
        use_funding=False,
    )
)

market = backend.prepare_market_arrays(
    datetime_index=idx,
    closes=closes,
    highs=highs,
    lows=lows,
    funding_rate=0.0,
    symbols=symbols,
)

signals = backend.prepare_signal_matrix(positions, idx, symbols)

result = backend.run_signals(
    positions=None,
    closes=closes,
    datetime_index=idx,
    symbols=symbols,
    mode="longshort",
    hedge_type="signal_notional",
    alloc_per_trade=10_000,
    market_arrays=market,
    raw_signal_matrix=signals,
)
```

Safety rule: prepared arrays are validated by datetime/symbol signature before
execution. A stale index, different symbol order, or wrong signal shape raises
instead of silently reusing incompatible cache.

Prepared arrays are copied market snapshots, not mutable global caches. If the
underlying OHLC/funding values change, rebuild `market = backend.prepare_market_arrays(...)`.
The signature guard protects layout compatibility; it intentionally does not
hide data mutation behind object-identity cache magic.

## Phase 14C - Report Levels

Native portfolio now supports opt-in report artifact controls:

```python
result = QuantBTEndpoint.portfolio(
    backend="native_portfolio",
    portfolio_mode="market_neutral",
    report_level="minimal",  # full | standard | minimal
).backtest(
    positions=positions_df,
    data=data_dict,
)
```

Use `report_level="full"` for final research artifacts and stakeholder review.
This is the default and keeps the complete audit surface:

- target and accepted units;
- target and accepted notional;
- exposure and margin reports;
- risk volatility and risk contribution;
- symbol PnL and kernel symbol PnL;
- rebalance rejection report;
- portfolio contract validation.

Use `report_level="standard"` for lighter service reports that still need
portfolio contract validation and leg-level PnL explainability. It keeps
target/accepted notional, exposure, funding rates, and symbol PnL, but omits
selected expansion tables.

Use `report_level="minimal"` only for optimizer/service loops where the
objective needs accounting outputs but not full audit artifacts. It preserves
equity, returns, positions, closes, fees, funding, margin, diagnostics,
target/accepted units, totals, config metadata, and quantity constraints.
Contract validation is marked as skipped because the heavy reports it needs are
intentionally omitted.

Parity contract: core accounting must be identical across `full`, `standard`,
and `minimal`. Tests lock equality for equity, returns, positions, fees,
funding, margin, and diagnostics before any report-level speed claim is used.

Optimization scope completed:

- `notional` and `unit` sizing use ndarray vector paths;
- market normalization can be reused through `PreparedMarketArrays`;
- symbol PnL report construction is vectorized into one DataFrame build;
- pure kernel benchmark and full facade benchmark are reported separately.
- WFO endpoint scoring can reuse prepared market arrays for portfolio scoring
  and for single-symbol `signal_notional` native-vectorized scoring.

Remaining optimization target: report construction is still a residual bucket
for full stakeholder artifacts, so Cython/C++ is not justified before larger
real service-loop profiling.

## Causal WFO Meta Research

E04 reuses this original shared account in Mode 4 / `per_fold_causal` portfolio
WFO. There is no new portfolio endpoint or accounting engine. Financial arrays
remain NumPy/Numba-owned; the existing meta fit/rank can resolve Rust separately.
Read the [exact domain contract](meta_selection/DOMAIN_ADAPTER_CONTRACT.md#e04-portfolio-amendment),
[runnable example](../examples/wfo_meta_portfolio.py) and
[software/empirical qualification](meta_selection/QMSE04_REPORT.md).
The opt-in preserves meta-off behavior; real portfolio-alpha decay improvement
and owner promotion are not certified by synthetic software tests.
