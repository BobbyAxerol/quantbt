"""Financial and clock oracles for public DCA, Options, and Nautilus orders."""
from dataclasses import replace

import pandas as pd
import pytest

from quantbt import (
    AccountConfig, BracketOrderSpec, ChronologicalOHLCV1, CloseIngressOHLCV1, DcaGridSpec,
    NativeOptionConfig, OptionInstrumentRegistry, OrderCommand, OrderIntent, OrderSide, OrderType,
    QuantBTEndpoint, TimeInForce,
)
from quantbt.adapters.nautilus import NautilusBacktestEngine
from quantbt.backends.native_option import NativeOptionBackend
from quantbt.contracts._shared import ContractError
from quantbt.options.cache import OptionPreparedRunCache
from quantbt.options.hedging import OptionHedgeConfig
from quantbt.options.packages import OptionPackageExecutionPolicy
from tests.q12116.test_nautilus_package_authority import _vertex_profile
from tests.q12116.test_option_lifecycle_target_audit_closure import END, OPTION, START, _engine, _package, _quote


SYMBOL = "BTCUSDT-PERP.BINANCE"
INDEX = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
OPENING = tuple(map(int, (INDEX - pd.Timedelta(hours=1)).as_unit("ns").asi8))


def _bars(close=100.):
    return pd.DataFrame(
        {"open": 100., "high": [100., 100., 126., 100., 100.], "low": [100., 100., 95., 100., 100.],
         "close": [100., 100., close, 100., 100.], "volume": 1000.},
        index=INDEX,
    )


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("runtime", ("python", "rust", "candle1", "candle2"))
def test_dca_next_open_is_invariant_to_the_later_close(path, runtime):
    spec = DcaGridSpec(SYMBOL, INDEX[2], OrderSide.BUY, base_notional=100., safety_order_count=1,
                      safety_notional=90., step_pct=.1, take_profit_pct=.4, stop_loss_pct=.2,
                      exit_timestamp=INDEX[3])
    clock = ChronologicalOHLCV1(OPENING, path)
    settings = dict(spec=spec, initial_capital=10_000., report_level="audit", use_funding=False)
    if runtime.startswith("candle"):
        pytest.importorskip("nautilus_trader")
        profile = replace(_vertex_profile(INDEX, int(runtime[-1])), chronology=clock)
        endpoint = QuantBTEndpoint.nautilus_dca_grid(execution_contract=profile, **settings)
    else:
        endpoint = QuantBTEndpoint.native_event_dca_grid(
            execution_contract=clock, native_backend=runtime, fee_rate=0., **settings,
        )
    runs = [endpoint.simulate(data=_bars(close)) for close in (100., 125.)]
    for run in runs:
        entry, = run.fills
        assert (entry.qty, entry.price) == (1., 100.)
        if not runtime.startswith("candle"):
            assert entry.metadata["phase"] == "OPEN"
        plan = run.metadata["structured_order_plan"]
        assert plan.metadata["reference_price_source"] == "execution_bar_open"
        assert plan.metadata["entry_price_reference"] == 100.
        base, safety, take, stop = plan.orders
        assert base.qty == safety.qty == 1.
        assert (safety.price, take.price, stop.trigger_price) == pytest.approx((90., 133., 80.))
    assert runs[0].fees.equals(runs[1].fees)


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_dca_close_ingress_retains_the_close_reference(runtime):
    spec = DcaGridSpec(SYMBOL, INDEX[2], OrderSide.BUY, base_notional=100., take_profit_price=160.,
                      exit_timestamp=INDEX[3])
    endpoint = QuantBTEndpoint.native_event_dca_grid(
        spec=spec, execution_contract=CloseIngressOHLCV1(OPENING, "OHLC"),
        native_backend=runtime, initial_capital=1000., use_funding=False, fee_rate=0.,
    )
    result = endpoint.simulate(data=_bars(125.))
    entry, = result.fills
    assert (entry.qty, entry.price, entry.metadata["phase"]) == (.8, 125., "CLOSE")
    assert result.metadata["package_metadata"]["reference_price_source"] == "entry_bar_close"


@pytest.mark.parametrize("route", ("orders", "bracket", "dca", "candle1", "candle2"))
@pytest.mark.parametrize("constraint", ({"qty_step": 2.}, {"min_qty": 2.}, {"min_notional": 150.}))
def test_nautilus_explicit_order_quantity_cannot_be_silently_ignored(route, constraint, monkeypatch):
    monkeypatch.setattr(NautilusBacktestEngine, "run_order_packages", lambda *a, **kw: pytest.fail("matched"))
    base = dict(initial_capital=1000., use_funding=False, **constraint)
    data = _bars()
    if route == "bracket":
        spec = BracketOrderSpec(SYMBOL, INDEX[1], OrderSide.BUY, 1., take_profit_price=160.)
        endpoint = QuantBTEndpoint.nautilus_bracket_orders(spec, **base)
        args = {}
    elif route == "dca":
        spec = DcaGridSpec(SYMBOL, INDEX[1], OrderSide.BUY, base_qty=1., take_profit_price=160.)
        endpoint = QuantBTEndpoint.nautilus_dca_grid(spec, **base)
        args = {}
    elif route.startswith("candle"):
        endpoint = QuantBTEndpoint.orders(backend="nautilus", execution_contract=_vertex_profile(INDEX, int(route[-1])), **base)
        args = {"order_commands": [OrderCommand(INDEX[1], symbol=SYMBOL, side=OrderSide.BUY,
                                              order_type=OrderType.MARKET, qty=1.)]}
    else:
        endpoint = QuantBTEndpoint.orders(backend="nautilus", **base)
        args = {"orders": [OrderIntent(INDEX[1], SYMBOL, OrderSide.BUY, OrderType.MARKET, 1.)]}
    with pytest.raises(ContractError, match="NAUTILUS_EXPLICIT_QUANTITY_CONSTRAINTS_UNSUPPORTED"):
        endpoint.simulate(data=data, symbols=[SYMBOL], **args)


@pytest.mark.parametrize("route", ("orders", "bracket", "dca"))
@pytest.mark.parametrize("funding", ("scalar", "map", "embedded", "zero", "off"))
def test_nautilus_explicit_orders_disclose_or_reject_funding(route, funding, monkeypatch):
    data = _bars()
    if funding == "embedded":
        data["funding_event_mask"] = [False, False, True, False, False]
    rate = {"scalar": .01, "map": {SYMBOL: .01}, "off": .01}.get(funding, 0.)
    base = dict(initial_capital=1000., use_funding=funding != "off", funding_rate=rate)
    if route == "bracket":
        endpoint = QuantBTEndpoint.nautilus_bracket_orders(
            BracketOrderSpec(SYMBOL, INDEX[1], OrderSide.BUY, 1., take_profit_price=160.), **base,
        )
        args = {}
    elif route == "dca":
        endpoint = QuantBTEndpoint.nautilus_dca_grid(
            DcaGridSpec(SYMBOL, INDEX[1], OrderSide.BUY, base_qty=1., take_profit_price=160.), **base,
        )
        args = {}
    else:
        endpoint = QuantBTEndpoint.orders(backend="nautilus", **base)
        args = {"orders": [OrderIntent(INDEX[1], SYMBOL, OrderSide.BUY, OrderType.MARKET, 1., tif=TimeInForce.IOC)]}
    if funding in ("zero", "off"):
        pytest.importorskip("nautilus_trader")
        result = endpoint.simulate(data=data, symbols=[SYMBOL], **args)
        assert len(result.fills) == 1 and result.funding.empty
        assert result.metadata["run_config"]["funding"] == {
            "use_funding": False, "funding_rate": None, "policy": "no_funding_postings",
        }
    else:
        monkeypatch.setattr(NautilusBacktestEngine, "run_order_packages", lambda *a, **kw: pytest.fail("matched"))
        with pytest.raises(ContractError, match="NAUTILUS_ORDERS_FUNDING_UNSUPPORTED"):
            endpoint.simulate(data=data, symbols=[SYMBOL], **args)


@pytest.mark.parametrize("source", ("direct", "cache", "prepared_tape"))
@pytest.mark.parametrize("policy", ("stale", "missing_latency", "spread"))
def test_options_prepared_market_respects_effective_quote_policy(source, policy):
    quotes = [_quote(START), _quote(END)]
    settings = {"max_source_latency_ns": 100}
    expect = "stale source latency"
    if policy == "missing_latency":
        for quote in quotes:
            del quote["source_latency_ns"]
        expect = "source_latency_ns is required"
    elif policy == "spread":
        for quote in quotes:
            quote.update(bid_price=98., ask_price=102.)
        settings = {"max_spread_bps": 100.}
        expect = "quotes wider"
    registry = OptionInstrumentRegistry.from_iterable((OPTION,))
    chain = pd.DataFrame(quotes)
    cache = OptionPreparedRunCache.from_chain(chain, registry)
    kwargs = {"cache": {"prepared_cache": cache}, "prepared_tape": {"prepared_tape": cache.tape}}.get(source, {})
    backend = NativeOptionBackend(NativeOptionConfig(**settings))
    with pytest.raises(ValueError, match=expect):
        backend.run(chain=chain, instruments=registry, packages=[_package(START, "entry")], **kwargs)


def test_options_cache_is_bound_to_prices_and_reuses_the_same_quotes():
    quotes = [_quote(START), _quote(END)]
    market = [_quote(START, price=120.), quotes[1]]
    registry = OptionInstrumentRegistry.from_iterable((OPTION,))
    cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), registry)
    with pytest.raises(ValueError, match="chain identity mismatch"):
        _engine(market, [_package(START, "entry")], prepared_cache=cache)
    with pytest.raises(ValueError):
        cache.tape.ask_price[0] = 120.
    direct = _engine(quotes, [_package(START, "entry")])
    cached = _engine(quotes[::-1], [_package(START, "entry")], prepared_cache=cache)
    fresh = _engine(market, [_package(START, "entry")])
    assert cached.fills[0].price == direct.fills[0].price == 100.
    assert cached.run_manifest["chain_fingerprint"] == direct.run_manifest["chain_fingerprint"]
    assert fresh.run_manifest["chain_fingerprint"] != direct.run_manifest["chain_fingerprint"]
    assert fresh.equity.iloc[-1] == 980.


@pytest.mark.parametrize("missing", (False, True))
@pytest.mark.parametrize("other_first", (False, True))
def test_option_hedge_binds_the_exposed_underlying_and_requires_known_delta(other_first, missing):
    other = replace(OPTION, symbol="A-ETH", strike=2000., underlying_id="ETH")
    quotes = []
    for i, timestamp in enumerate((START, END)):
        a, b = _quote(timestamp, other), _quote(timestamp)
        a.update(sequence_id=1 if other_first else 2, index_price=2000.+400.*i)
        b.update(sequence_id=2 if other_first else 1, index_price=100_000.+100.*i, delta=.5)
        if missing and timestamp == END:
            del b["delta"]
        quotes.extend((a, b))
    cfg = NativeOptionConfig(account=AccountConfig(initial_capital=1000.))
    endpoint = QuantBTEndpoint.options(option_config=cfg)
    args = dict(chain=pd.DataFrame(quotes), instruments=OptionInstrumentRegistry.from_iterable((OPTION, other)),
                packages=[_package(START, "entry")], hedge_policy=OptionHedgeConfig())
    if missing:
        with pytest.raises(ValueError, match="OPTION_HEDGE_MISSING_DELTA"):
            endpoint.backtest(**args)
    else:
        result = endpoint.backtest(**args)
        assert result.option_equity.tolist() == [1000., 1000.]
        assert result.hedge_report["underlying_price"].tolist() == [100_000., 100_100.]
        assert result.hedge_report["hedge_qty_after"].tolist() == [-.5, -.5]
        assert result.equity.iloc[-1] == 950.
        assert result.metadata["delta_hedge_contract"]["underlying_id"] == OPTION.underlying_id


@pytest.mark.parametrize(
    ("tif", "status", "reason", "filled"),
    ((TimeInForce.IOC, "partial", "ioc_residual_canceled", 1.),
     (TimeInForce.GTC, "partial", "gtc_residual_canceled_at_snapshot", 1.),
     (TimeInForce.FOK, "rejected", "fok_insufficient_size", 0.)),
)
def test_snapshot_options_report_terminal_leaves_even_when_later_depth_is_available(tif, status, reason, filled):
    base = _package(START, "entry")
    package = replace(base, quantity=2., legs=(replace(base.legs[0], tif=tif),),
                      execution_policy=OptionPackageExecutionPolicy.BEST_EFFORT)
    result = _engine([_quote(START, ask_size=1.), _quote(END, ask_size=10.)], [package])
    order = result.metadata["order_report"].iloc[0]
    assert (order["status"], order["reject_reason"], order["filled_qty"], order["residual_qty"]) == (
        status, reason, filled, 2.-filled,
    )
    assert sum(fill.qty for fill in result.fills) == filled
    assert all(fill.timestamp == START for fill in result.fills)


def test_snapshot_options_reject_gtd_at_request_construction():
    leg, = _package(START, "entry").legs
    with pytest.raises(ValueError, match="OPTION_TIF_UNSUPPORTED"):
        replace(leg, tif=TimeInForce.GTD)


def test_single_instrument_option_hedge_rejects_two_exposed_underlyings():
    other = replace(OPTION, symbol="ALT-C", strike=2000., underlying_id="ETH")
    chain = pd.DataFrame([_quote(START), {**_quote(START, other), "sequence_id": 2}])
    endpoint = QuantBTEndpoint.options(initial_capital=1000.)
    with pytest.raises(ValueError, match="OPTION_HEDGE_MULTIPLE_UNDERLYINGS"):
        endpoint.backtest(
            chain=chain, instruments=OptionInstrumentRegistry.from_iterable((OPTION, other)),
            packages=[_package(START, "btc"), _package(START, "eth", other)],
            hedge_policy=OptionHedgeConfig(),
        )
