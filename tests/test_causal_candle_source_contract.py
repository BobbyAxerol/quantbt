"""A source's padded candle and a relabeled clock must not become market facts."""

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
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
    ("observed", False), ("tradable", False), ("is_final", False), ("synthetic", True),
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


def test_close_target_does_not_trade_a_declared_synthetic_candle():
    raw = market().assign(synthetic=[False, False, True, False])
    endpoint = QuantBTEndpoint.portfolio(initial_capital=1000., use_funding=False)
    targets = pd.DataFrame({SYMBOL: [0., 0., 1., 1.]}, index=INDEX)
    with pytest.raises(ValueError, match="synthetic.*observed FINAL"):
        endpoint.backtest(data={SYMBOL: raw}, positions=targets)
    assert endpoint.engine is None and endpoint.result is None


def test_prepared_funding_cannot_shadow_a_different_explicit_schedule():
    kwargs = {"funding_event_timestamps": INDEX[2:3], "funding_event_rates": [.01]}
    tape = prepare_market_tape(data=market(), symbols=[SYMBOL], **kwargs)
    assert prepare_market_tape(data=tape, symbols=[SYMBOL], **kwargs) is tape
    with pytest.raises(ValueError, match="conflict with prepared funding"):
        prepare_market_tape(data=tape, symbols=[SYMBOL],
                            funding_event_timestamps=INDEX[2:3], funding_event_rates=[.02])
