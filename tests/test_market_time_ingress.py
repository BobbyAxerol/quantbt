"""Executable clock and observation controls across public market entry points."""
from decimal import Decimal

import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    BacktestEngineV2,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    PortfolioBacktestEngine,
    QuantBTEndpoint,
)
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.orders import OrderCommand, OrderSide, OrderType


CLOCK = pd.date_range("2026-11-01T04:00:00Z", periods=6, freq="h")
MARKET = "ETHUSDT"


def market():
    prices = [100., 103., 120., 120., 137., 138.]
    return pd.DataFrame(dict.fromkeys(("open", "high", "low", "close"), prices), index=CLOCK).assign(volume=1000.)


def text_axis(index):
    zones = ("America/New_York", "Asia/Singapore")
    return [value.tz_convert(zones[i % len(zones)]).isoformat() for i, value in enumerate(index)]


@pytest.mark.parametrize("alias", ("Date", "Datetime", "Timestamp"))
def test_v2_market_uses_alias_and_cutoff_before_materializing(alias):
    data = market().reset_index(drop=True).assign(**{alias: text_axis(CLOCK)})
    handle = QuantBTEndpoint.prepare_market(data, symbols=[MARKET], cutoff_timestamp=CLOCK[2])
    assert handle.execution_view().timestamps_ns.tolist() == CLOCK[:3].asi8.tolist()
    assert handle.execution_view().closes[:, 0].tolist() == [100., 103., 120.]


@pytest.mark.parametrize("route", ("v4", "v5", "prepared", "strict", "nautilus"))
def test_conflicting_clock_alias_cannot_pass_admission(route):
    feed = market().assign(timestamp=CLOCK, Date=CLOCK[[0, 2, 1, 3, 4, 5]])
    signal = pd.Series([0., 0., 1., 1., 0., 0.], index=CLOCK)
    with pytest.raises(ValueError, match="multiple timestamp columns"):
        if route in ("v4", "v5"):
            clock = ChronologicalOHLCV1 if route == "v4" else CloseIngressOHLCV1
            endpoint = QuantBTEndpoint.event_driven_chronological(
                chronology=clock(tuple((CLOCK - pd.Timedelta("40min")).asi8), "OHLC"),
                input_mode="orders", backend="python", use_funding=False,
            )
            buy = OrderCommand(timestamp=CLOCK[2], order_id="entry", symbol=MARKET,
                               side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.)
            endpoint.simulate(data=feed, symbols=[MARKET], order_commands=[buy])
        elif route == "prepared":
            QuantBTEndpoint.prepare_market(feed, symbols=[MARKET])
        elif route == "strict":
            prepare_market_tape(data=feed, symbols=[MARKET], use_funding=False)
        else:
            pytest.importorskip("nautilus_trader")
            BacktestEngineV2(data=feed, signals=signal, backend="nautilus",
                             symbols=[MARKET], use_funding=False)


@pytest.mark.parametrize("representation", ("index", "column"))
def test_strict_market_accepts_aware_offsets_across_dst(representation):
    data = market()
    labels = text_axis(CLOCK)
    if representation == "index":
        data.index = labels
    else:
        data = data.reset_index(drop=True).assign(timestamp=labels)
    tape = prepare_market_tape(data=data, symbols=[MARKET], use_funding=False)
    expected = prepare_market_tape(data=market(), symbols=[MARKET], use_funding=False)
    assert tape.signature == expected.signature
    assert tape.timestamps_ns.tolist() == CLOCK.asi8.tolist()


@pytest.mark.parametrize("flag,invalid", (("synthetic", True), ("is_final", False)))
def test_direct_nautilus_cannot_trade_an_ineligible_candle(flag, invalid):
    pytest.importorskip("nautilus_trader")
    signal = pd.Series([0., 0., 1., 1., 0., 0.], index=CLOCK)
    inputs = dict(signals=signal, backend="nautilus", alloc_per_trade=120., symbols=[MARKET],
                  account=AccountConfig(initial_capital=1000., leverage=2.), use_funding=False)
    clean = BacktestEngineV2(data=market(), **inputs).result
    assert [fill.price for fill in clean.fills][:2] == [120., 137.]
    values = pd.Series(not invalid, index=CLOCK)
    values.iloc[2] = invalid
    with pytest.raises(ValueError, match=rf"{flag}.*observed FINAL"):
        BacktestEngineV2(data=market().assign(**{flag: values}), **inputs)


@pytest.mark.parametrize("route", ("direct", "prepared"))
@pytest.mark.parametrize("text", ("prices", "targets", "both"))
def test_explicit_price_and_target_clocks_are_representation_invariant(route, text):
    bars = market()
    signal = pd.Series([0., 1., 0.], index=CLOCK[[0, 2, 4]])
    options = dict(initial_capital=1000., leverage=2., fee_rate=0., use_funding=False, alloc_per_trade=120.)
    if text in ("prices", "both"):
        bars.index = text_axis(bars.index)
    if text in ("targets", "both"):
        signal.index = text_axis(signal.index)
    prices = {f"{column}s": {MARKET: bars[column].iloc[::-1]} for column in ("close", "high", "low")}
    endpoint = QuantBTEndpoint.portfolio(**options)
    targets = {"positions": {MARKET: signal.iloc[::-1]}}
    if route == "direct":
        result = endpoint.simulate(**prices, symbols=[MARKET], datetime_index=CLOCK, **targets)
    else:
        runner = endpoint.prepare_service_context(**prices, symbols=[MARKET], datetime_index=CLOCK)
        result = runner.simulate(**targets)
    assert result.equity.index.equals(CLOCK)
    # The last observed sparse target carries forward only after its own timestamp.
    assert result.positions.iloc[:, 0].tolist() == [0., 0., 1., 1., 0., 0.]
    assert Decimal(str(result.equity.iloc[-1])) == Decimal("1017")


def test_scalar_uses_text_signal_availability_instead_of_relabeling_rows():
    tick = pd.Series([0., 1., 0.], index=CLOCK[[0, 2, 4]])
    endpoint = QuantBTEndpoint.signal_notional(initial_capital=1000., alloc_per_trade=120.,
                                               leverage=2., fee_rate=0., use_funding=False)
    expected = endpoint.simulate(data=market(), symbols=[MARKET], signal=tick)
    actual = endpoint.simulate(data=market(), symbols=[MARKET], signal=tick.set_axis(text_axis(tick.index)).iloc[::-1])
    pd.testing.assert_frame_equal(actual.positions, expected.positions)
    pd.testing.assert_series_equal(actual.equity, expected.equity)
    assert actual.positions.iloc[:2, 0].tolist() == [0., 0.]


def test_duplicate_target_instants_are_refused_after_normalization():
    times = [CLOCK[2].isoformat(), CLOCK[2].tz_convert("Asia/Singapore").isoformat()]
    conflicting = pd.Series([1., -1.], index=times)
    endpoint = QuantBTEndpoint.portfolio(use_funding=False)
    with pytest.raises(ValueError, match="portfolio target timestamps must be unique"):
        endpoint.simulate(data={MARKET: market()}, positions={MARKET: conflicting})


def test_strict_mixed_naive_and_aware_clock_cannot_silently_default_to_utc():
    labels = text_axis(CLOCK)
    labels[1] = CLOCK[1].tz_localize(None).isoformat()
    with pytest.raises(ValueError, match="mixes timezone-aware and timezone-naive"):
        prepare_market_tape(data=market().set_axis(labels), symbols=[MARKET], use_funding=False)


@pytest.mark.parametrize("backend", ("native_portfolio", "legacy"))
def test_portfolio_engine_normalizes_its_explicit_calendar_before_sizing(backend):
    bars = market()
    index = CLOCK + pd.to_timedelta([0, 0, 1, 0, 0, 0], unit="ns")
    bars.index = index
    price = bars.close
    holdings = pd.Series([0., 0., 1., 1., 0., 0.], index=index)
    labels = pd.Series(text_axis(index))
    expected = PortfolioBacktestEngine(
        {MARKET: holdings}, {MARKET: price}, index, backend=backend,
        account=AccountConfig(initial_capital=1000., leverage=2.), fee_rate=0.,
        alloc_per_trade=120., hedge_type="signal_notional", use_funding=False,
        highs={MARKET: price}, lows={MARKET: price},
    ).result
    actual = PortfolioBacktestEngine(
        {MARKET: holdings}, {MARKET: price}, labels, backend=backend,
        account=AccountConfig(initial_capital=1000., leverage=2.), fee_rate=0.,
        alloc_per_trade=120., hedge_type="signal_notional", use_funding=False,
        highs={MARKET: price}, lows={MARKET: price},
    ).result
    pd.testing.assert_series_equal(actual.equity, expected.equity, check_names=False)
    assert actual.equity.iloc[-1] == 1017.
