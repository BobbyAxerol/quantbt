"""Walk each integer tick, independently of the segment matching implementation."""
from dataclasses import replace

import pytest

from tests.q12116.test_same_bar_bracket_ownership import (
    ChronologicalOHLCV1, CloseIngressOHLCV1, FEE, INDEX, OPENING, OrderSide, OrderType,
    QuantBTEndpoint, SYMBOL, _commands, _frame, _spec,
)


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("high,low,close", [
    (106, 97, 101), (105, 98, 105), (105, 99, 101), (104, 98, 104),
    (105, 100, 100), (104, 99, 104), (106, 99, 105), (100, 98, 98),
])
def test_limit_at_99_with_asymmetric_exit_levels(runtime, contract, side, path, high, low, close):
    # Mirror prices around 100 for a short. The underlying tick walk starts flat.
    sign = int(side.sign)
    def price(level):
        return 100 + sign * (level - 100)

    frame = _frame(side, OrderType.LIMIT)
    h, l = sorted((price(high), price(low)), reverse=True)
    frame.iloc[2, :4] = [100, h, l, price(close)]
    frame.iloc[3, :4] = price(close)
    placed = INDEX[1] if contract is CloseIngressOHLCV1 else INDEX[2]
    spec = replace(_spec(side, OrderType.LIMIT, timestamp=placed), entry_price=price(99),
                   take_profit_price=price(105), stop_loss_price=price(98))
    entry, tp, sl = _commands(spec)
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, path), input_mode="orders", backend=runtime, initial_capital=1000.,
        leverage=10., fee_rate=FEE, use_funding=False)
    result = endpoint.simulate(data={SYMBOL: frame}, order_commands=(entry, sl, tp))
    route = dict(O=100, H=h, L=l, C=price(close))
    expected = []
    for start, end in zip(path, path[1:]):
        a, b = route[start], route[end]
        step = 1 if a < b else -1
        for tick in range(a + step, b + step, step):
            if not expected and tick == price(99):
                expected.append((entry.order_id, tick))
            elif len(expected) == 1 and tick in (price(105), price(98)):
                expected.append(((tp if tick == price(105) else sl).order_id, tick))
    assert [(fill.order_id, fill.price) for fill in result.fills] == expected
    assert all(fill.timestamp == INDEX[2] and fill.qty == 1 for fill in result.fills)
    assert result.positions.iloc[-1, 0] == (sign if len(expected) == 1 else 0)
    pnl = 0 if not expected else sign * ((expected[1][1] if len(expected) == 2 else price(close)) - price(99))
    fees = FEE * sum(px for _, px in expected)
    assert result.fees.sum() == pytest.approx(fees, abs=1e-12)
    assert result.equity.iloc[-1] == pytest.approx(1000 + pnl - fees, abs=1e-10)


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("gap", [False, True])
def test_a03_gap_oco_priority_is_a_scenario_and_not_a_continuous_move(runtime, contract, path, gap):
    from quantbt.core.orders import OrderCommand

    frame = _frame(OrderSide.BUY, OrderType.MARKET)
    frame.iloc[2, :4] = [92 if gap else 100, 100, 91, 93]
    frame.iloc[3, :4] = 93
    orders = tuple(OrderCommand(timestamp=INDEX[1], order_id=name, symbol=SYMBOL, side=OrderSide.BUY,
                               order_type=OrderType.LIMIT, price=level, qty=qty, oco_group_id="entries")
                   for name, level, qty in (("deep", 95., 2.), ("near", 98., 1.)))
    for tape in (orders, orders[::-1]):
        result = QuantBTEndpoint.event_driven_chronological(
            chronology=contract(OPENING, path), input_mode="orders", backend=runtime,
            initial_capital=1000., leverage=10., fee_rate=FEE, use_funding=False,
        ).simulate(data={SYMBOL: frame}, order_commands=tape)
        winner, = result.fills
        expected = tape[0] if gap else orders[1]
        assert (winner.order_id, winner.qty, winner.price) == (expected.order_id, expected.qty, 92 if gap else 98)
        assert result.equity.iloc[-1] == pytest.approx(
            1000 + expected.qty * (93 - winner.price - FEE * winner.price), abs=1e-10)
        notice = result.metadata["ohlcv_execution_assumptions_v1"]
        assert notice["open_gap_priority"] == "MODELED_SAME_POINT_PRIORITY"
        assert not notice["observed_intrabar_order"]
