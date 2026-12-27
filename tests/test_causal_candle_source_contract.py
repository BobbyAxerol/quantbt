"""A source's padded candle and a relabeled clock must not become market facts."""

import pandas as pd
import pytest

from quantbt import AccountConfig, BacktestEngineV2, ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.orders import OrderCommand, OrderSide, OrderType


INDEX = pd.date_range("2026-01-01T01:00:00Z", periods=4, freq="min").as_unit("ns")
SYMBOL = "DOGE"


def market():
    return pd.DataFrame(
        {"open": 100., "high": 104., "low": [99., 99., 90., 99.], "close": 100., "volume": 0.},
        index=INDEX,
    )


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_padded_wick_cannot_execute_a_resting_order(clock, backend):
    if backend == "rust":
        pytest.importorskip("_quantbt_native")
    chronology = clock(tuple((INDEX - pd.Timedelta(minutes=1)).asi8), "OLHC")
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=chronology, input_mode="orders", backend=backend, use_funding=False,
    )
    command = OrderCommand(timestamp=INDEX[1], order_id="waiting", symbol=SYMBOL,
                           side=OrderSide.BUY, order_type=OrderType.LIMIT, qty=2., price=95.)
    raw = market().assign(tradable=[True, True, False, True])
    with pytest.raises(ValueError, match="tradable.*observed FINAL"):
        endpoint.simulate(data=raw, symbols=[SYMBOL], order_commands=[command])
    assert endpoint.engine is None and endpoint.result is None

    observed = endpoint.simulate(data=raw.assign(tradable=True), symbols=[SYMBOL], order_commands=[command])
    assert [(fill.order_id, fill.price, fill.qty) for fill in observed.fills] == [("waiting", 95., 2.)]


@pytest.mark.parametrize(("column", "bad"), [
    ("observed", False), ("tradable", False), ("listed_mask", False),
    ("listed_mask", pd.NA), ("listed_mask", 2), ("is_final", False), ("synthetic", True),
    ("observed", pd.NA), ("is_final", "0"), ("tradable", 2),
])
@pytest.mark.parametrize("prepared", [False, True])
def test_strict_preparation_checks_observation_flags(column, bad, prepared):
    good = column != "synthetic"
    raw = market().assign(**{column: [good, good, bad, good]})
    with pytest.raises(ValueError, match=column):
        if prepared:
            QuantBTEndpoint.prepare_market(raw, symbols=[SYMBOL])
        else:
            prepare_market_tape(data=raw, symbols=[SYMBOL], use_funding=False)


@pytest.mark.parametrize("layout", ["frame", "mapping", "timestamp", "prepared"])
def test_explicit_calendar_cannot_relabel_source_observations(layout):
    raw = market()
    if layout == "mapping":
        raw = {SYMBOL: raw}
    elif layout == "timestamp":
        raw = raw.assign(timestamp=INDEX).reset_index(drop=True)
    elif layout == "prepared":
        raw = prepare_market_tape(data=raw, symbols=[SYMBOL], use_funding=False)
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        prepare_market_tape(data=raw, datetime_index=INDEX - pd.Timedelta(minutes=1),
                            symbols=[SYMBOL], use_funding=False)


def test_positional_frame_can_bind_an_explicit_calendar():
    raw = market().reset_index(drop=True)
    tape = prepare_market_tape(data=raw, datetime_index=INDEX, symbols=[SYMBOL], use_funding=False)
    assert list(tape.timestamps_ns) == list(INDEX.asi8)
    assert tape.lows[:, 0].tolist() == [99., 99., 90., 99.]


def test_timestamp_column_cannot_hide_a_conflicting_market_index():
    raw = market().assign(timestamp=INDEX - pd.Timedelta(minutes=1))
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        prepare_market_tape(data=raw, symbols=[SYMBOL], use_funding=False)


@pytest.mark.parametrize("column,bad", [("synthetic", True), ("listed_mask", False)])
def test_close_target_does_not_trade_an_ineligible_candle(column, bad):
    raw = market().assign(**{column: [not bad, not bad, bad, not bad]})
    endpoint = QuantBTEndpoint.portfolio(initial_capital=1000., use_funding=False)
    targets = pd.DataFrame({SYMBOL: [0., 0., 1., 1.]}, index=INDEX)
    with pytest.raises(ValueError, match=column + ".*observed FINAL"):
        endpoint.backtest(data={SYMBOL: raw}, positions=targets)
    assert endpoint.engine is None and endpoint.result is None


def test_prepared_funding_cannot_shadow_a_different_explicit_schedule():
    kwargs = {"funding_event_timestamps": INDEX[2:3], "funding_event_rates": [.01]}
    tape = prepare_market_tape(data=market(), symbols=[SYMBOL], **kwargs)
    assert prepare_market_tape(data=tape, symbols=[SYMBOL], **kwargs) is tape
    with pytest.raises(ValueError, match="conflict with prepared funding"):
        prepare_market_tape(data=tape, symbols=[SYMBOL],
                            funding_event_timestamps=INDEX[2:3], funding_event_rates=[.02])


@pytest.mark.parametrize("route", ("legacy-orders", "event-v2", "signal", "dca", "nautilus"))
def test_compatibility_routes_do_not_consume_flagged_market_rows(route):
    raw = market().assign(synthetic=[False, False, True, False], signal=[0., 0., 1., 0.])
    if route in ("legacy-orders", "event-v2"):
        endpoint = (QuantBTEndpoint.orders() if route == "legacy-orders"
                    else QuantBTEndpoint.event_driven(input_mode="orders", backend="python"))
        fields = {"order_commands": [OrderCommand(timestamp=INDEX[1], order_id="waiting", symbol=SYMBOL,
                                                  side=OrderSide.BUY, order_type=OrderType.LIMIT, qty=1., price=95.)]}
    else:
        factory = {"signal": QuantBTEndpoint.signal_notional, "dca": QuantBTEndpoint.dca_ladder,
                   "nautilus": QuantBTEndpoint.nautilus_validation}[route]
        endpoint = factory()
        fields = {"signal_col": "signal"}
    with pytest.raises(ValueError, match="synthetic.*observed FINAL"):
        endpoint.simulate(data=raw, symbols=[SYMBOL], **fields)
    assert endpoint.engine is None and endpoint.result is None


def test_compatibility_market_calendar_cannot_be_relabelled_by_an_explicit_date_index():
    endpoint = QuantBTEndpoint.signal_notional()
    raw = market().assign(signal=[0., 0., 1., 0.])
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        endpoint.simulate(data=raw, signal_col="signal", datetime_index=INDEX - pd.Timedelta("1min"))


@pytest.mark.parametrize("direct_engine", (False, True))
@pytest.mark.parametrize("clock_source", ("argument", "column"))
def test_compatibility_market_preserves_iso_string_clock_labels(direct_engine, clock_source):
    raw = market().set_axis([ts.isoformat() for ts in INDEX], axis="index")
    signal = pd.Series([0., 0., 1., 0.], index=INDEX)

    def run(data, clock):
        if direct_engine:
            return BacktestEngineV2(data=data, signals=signal, use_funding=False,
                                    datetime_index=clock).result
        return QuantBTEndpoint.signal_notional(use_funding=False).simulate(
            data=data, signal=signal, datetime_index=clock,
        )

    def bind(data, clock):
        if clock_source == "column":
            return run(data.assign(timestamp=clock), None)
        return run(data, clock)

    shifted = INDEX - pd.Timedelta("1min")
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        bind(raw, shifted)
    pd.testing.assert_index_equal(bind(raw, INDEX).equity.index, INDEX, check_names=False)
    # Numeric and opaque row IDs can receive their event times from the caller.
    for index in (pd.RangeIndex(len(raw)), [f"row-{i}" for i in range(len(raw))]):
        pd.testing.assert_index_equal(
            bind(raw.set_axis(index), shifted).equity.index, shifted, check_names=False,
        )


@pytest.mark.parametrize("backend", ("reference", "numba", "rust"))
def test_disabling_funding_on_a_prepared_tape_does_not_post_its_sealed_bill(backend):
    from quantbt import IntrabarIntentTape

    raw = market()
    prepared = prepare_market_tape(data=raw, symbols=[SYMBOL], funding_event_timestamps=INDEX[2:3],
                                   funding_event_rates=[.01])
    intent = IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0, 0], entry_size=[1., 0., 0., 0.])
    settings = dict(path="OHLC", backend=backend, initial_capital=1000., fee_rate=0., slippage_bps=0.)
    disabled = QuantBTEndpoint.intrabar_bracket_chronological(**settings, use_funding=False)
    funded = QuantBTEndpoint.intrabar_bracket_chronological(**settings, use_funding=True)
    actual = disabled.simulate(data=prepared, symbols=[SYMBOL], intent=intent)
    observed = funded.simulate(data=prepared, symbols=[SYMBOL], intent=intent)
    assert actual.funding.sum() == 0. and actual.equity.iloc[-1] == 1000.
    assert observed.funding.sum() == 1. and observed.equity.iloc[-1] == 999.
    assert prepared.funding_event_mask.tolist() == [False, False, True, False]


def _clock_price_fixture():
    base = pd.date_range("2026-03-08", periods=5, freq="h", tz="UTC")
    clock = base + pd.to_timedelta([0, 0, 1, 0, 0], unit="ns")
    prices = [100., 100., 120., 130., 130.]
    frame = pd.DataFrame(
        {**dict.fromkeys(("open", "high", "low", "close"), prices), "volume": 10000.},
        index=clock,
    )
    return frame, base


@pytest.mark.parametrize("kind", ("scalar", "portfolio", "engine"))
@pytest.mark.parametrize("layout", ("iso_index", "iso_column", "explicit_dates", "integer_ids"))
def test_mixed_market_clock_representation_preserves_entry_price(kind, layout):
    frame, _ = _clock_price_fixture()
    clock = frame.index
    labels = [
        clock[0].isoformat(),
        clock[1].tz_convert("Asia/Singapore").isoformat(),
        f"{clock[2]:%Y-%m-%d %H:%M:%S}.000000001Z",
        clock[3].isoformat(),
        clock[4].isoformat(),
    ]
    settings = dict(initial_capital=1000., leverage=2., fee_rate=0., use_funding=False)
    options = {"symbols": ["ETHUSDT"]}
    if layout == "iso_index":
        frame.index = labels
    elif layout == "iso_column":
        frame = frame.reset_index(drop=True).assign(timestamp=labels)
    elif layout == "explicit_dates":
        if kind == "portfolio":
            frame.index = labels
        else:
            frame = frame.reset_index(drop=True)
        options["datetime_index"] = labels
    elif kind == "portfolio":
        frame = frame.set_axis(pd.Index([41, 12, 73, 4, 95], dtype=object)).assign(timestamp=clock)
    else:
        frame.index = pd.Index([41, 12, 73, 4, 95], dtype=object)
        options["datetime_index"] = clock

    signal = pd.Series([0., 1., 0.], index=clock[[4, 2, 0]].tz_convert("Asia/Singapore"))
    if kind == "engine":
        actual = BacktestEngineV2(
            data=frame, signals=signal, backend="native_vectorized", alloc_per_trade=120.,
            account=AccountConfig(initial_capital=1000., leverage=2.), use_funding=False, fee_rate=0.,
            **options,
        ).result
        results = [actual]
    else:
        if kind == "scalar":
            endpoint = QuantBTEndpoint.signal_notional(alloc_per_trade=120., **settings)
            data, targets = frame, {"signal": signal}
        else:
            endpoint = QuantBTEndpoint.portfolio(alloc_per_trade=120., **settings)
            data, targets = {"ETHUSDT": frame}, {"positions": {"ETHUSDT": signal}}
        results = [
            endpoint.simulate(data=data, **options, **targets),
            endpoint.prepare_service_context(data=data, **options).simulate(**targets),
        ]
    for result in results:
        pd.testing.assert_index_equal(result.equity.index, clock, check_names=False)
        assert result.positions.iloc[:, 0].tolist() == [0., 0., 1., 1., 0.]
        assert result.equity.iloc[-1] == 1010.


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
def test_chronology_rejects_row_relabeling_even_with_the_same_calendar(backend, contract):
    if backend == "rust":
        pytest.importorskip("_quantbt_native")
    frame, base = _clock_price_fixture()
    clock = frame.index
    opening = tuple((base - pd.Timedelta("45min")).asi8)
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(opening, "OLHC"), input_mode="orders", backend=backend,
        initial_capital=1000., leverage=2., fee_rate=0., slippage_bps=0., use_funding=False,
    )
    command = OrderCommand(
        timestamp=clock[2], order_id="buy", symbol="ETHUSDT",
        side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.,
    )
    settings = dict(datetime_index=clock, symbols=["ETHUSDT"], order_commands=[command])
    altered = frame.assign(timestamp=clock[[0, 2, 1, 3, 4]])
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        endpoint.simulate(data=altered, **settings)
    assert endpoint.result is None
    agreeing = frame.assign(timestamp=clock.tz_convert("Asia/Singapore").map(lambda dt: dt.isoformat()))
    result = endpoint.simulate(data=agreeing.iloc[::-1], **settings)
    assert [(fill.timestamp, fill.price, fill.qty) for fill in result.fills] == [(clock[2], 120., 1.)]
    assert result.equity.iloc[-1] == 1010.


def test_canonical_market_binds_timestamp_rows_before_freezing_tape():
    frame, _ = _clock_price_fixture()
    clock = frame.index
    expected = QuantBTEndpoint.prepare_market(frame, symbols=["ETHUSDT"]).execution_view()
    timestamp_only = frame.reset_index(drop=True).assign(Timestamp=clock)
    actual = QuantBTEndpoint.prepare_market(timestamp_only, symbols=["ETHUSDT"]).execution_view()
    assert actual.timestamps_ns.tolist() == expected.timestamps_ns.tolist() == clock.asi8.tolist()
    assert actual.closes.tolist() == expected.closes.tolist()
    altered = frame.assign(timestamp=clock[[0, 2, 1, 3, 4]])
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        QuantBTEndpoint.prepare_market(altered, symbols=["ETHUSDT"])


def test_direct_nautilus_rejects_timestamp_column_that_relabels_bars():
    pytest.importorskip("nautilus_trader")
    frame, _ = _clock_price_fixture()
    clock = frame.index
    signal = pd.Series([0., 0., 1., 1., 0.], index=clock)
    settings = dict(
        symbols=["ETHUSDT"], signals=signal, backend="nautilus", alloc_per_trade=120.,
        account=AccountConfig(initial_capital=1000., leverage=2.), use_funding=False,
    )
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        BacktestEngineV2(data=frame.assign(timestamp=clock[[0, 2, 1, 3, 4]]), **settings)
    result = BacktestEngineV2(data=frame.assign(timestamp=clock), **settings).result
    assert [(fill.timestamp, fill.price, fill.qty) for fill in result.fills] == [
        (clock[2], 120., 1.), (clock[4], 130., 1.),
    ]
    assert result.equity.iloc[-1] == pytest.approx(1009.9)
