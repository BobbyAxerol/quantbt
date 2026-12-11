"""A finite tick-walk oracle for one prior limit and its fill-activated bracket."""

from collections import deque
from decimal import Decimal
from itertools import pairwise
import json

import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec, ChronologicalOHLCV1, CloseIngressOHLCV1,
    OrderSide, OrderType, QuantBTEndpoint, TimeInForce,
)


def reachable_paths(*, high_first):
    """Explore every one-tick move inside the bar, deduplicating equivalent states."""
    low, high, closing = 97, 106, 101
    initial = (100, False, False, "waiting")
    pending = deque([initial])
    prior = {initial: None}
    terminal = {}
    while pending:
        tick, seen_high, seen_low, order_state = cursor = pending.popleft()
        if tick == closing and seen_high and seen_low:
            terminal.setdefault(order_state, cursor)
        for move in (-1, 1):
            price = tick + move
            if price < low or price > high or (high_first and price == low and not seen_high):
                continue
            after = order_state
            if order_state == "waiting" and price == 99:
                after = "entered"
            elif order_state == "entered" and price in (98, 105):
                after = "stop" if price == 98 else "take"
            state = (price, seen_high or price == high, seen_low or price == low, after)
            if state not in prior:
                prior[state] = cursor
                pending.append(state)

    witnesses = {}
    for outcome, cursor in terminal.items():
        ordered = []
        while cursor is not None:
            ordered.append(cursor[0])
            cursor = prior[cursor]
        witnesses[outcome] = ordered[::-1]
    return witnesses, len(prior)


@pytest.mark.parametrize("high_first", (False, True))
def test_both_exits_remain_reachable_even_after_observing_extrema_order(tmp_path, high_first):
    witnesses, state_count = reachable_paths(high_first=high_first)
    assert set(witnesses) == {"stop", "take"}
    for path in witnesses.values():
        assert (path[0], max(path), min(path), path[-1]) == (100, 106, 97, 101)
        assert all(abs(a - b) == 1 for a, b in pairwise(path))
        if high_first:
            assert path.index(106) < path.index(97)
    winning = witnesses["take"]
    assert winning.index(99) < winning.index(105) < winning.index(97)
    payout = {"stop": "998.803", "take": "1005.796"}
    for outcome, price in (("stop", 98), ("take", 105)):
        assert Decimal(payout[outcome]) == 1000 + (price - 99) - Decimal(".001") * (99 + price)
    (tmp_path / "bracket-tick-walk.json").write_text(json.dumps({
        "contract": "one resting limit, one-tick changes, immediate protection, full eligibility",
        "high_first": high_first, "visited_states": state_count, "witnesses": witnesses,
        "nav_in_this_fixture": payout,
    }, indent=2) + "\n")


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_matching_canonical_paths_still_disclose_unbounded_path_risk(clock, backend, side):
    index = pd.date_range("2026-02-01T06:00Z", freq="min", periods=4).as_unit("ns")
    opens = tuple(int(value) for value in (index - pd.Timedelta(minutes=1)).asi8)
    bar = (100., 106., 97., 101.) if side is OrderSide.BUY else (100., 103., 94., 99.)
    data = pd.DataFrame(
        [(100.,) * 4, (100.,) * 4, bar, (bar[-1],) * 4], index=index, columns=["open", "high", "low", "close"],
    ).assign(volume=100.)
    direction = side.sign
    entry, stop, take = (100. - direction, 100. - 2 * direction, 100. + 5 * direction)
    spec = BracketOrderSpec(
        "asset", index[1], side, 1., entry_order_type=OrderType.LIMIT, entry_price=entry,
        entry_tif=TimeInForce.GTC, stop_loss_price=stop, take_profit_price=take,
    )
    results = {}
    for path in ("OHLC", "OLHC"):
        result = QuantBTEndpoint.native_event_bracket_orders(
            spec=spec, execution_contract=clock(opens, path), native_backend=backend, report_level="audit",
            initial_capital=1000., fee_rate=.001, use_funding=False,
        ).simulate(data=data)
        assert [fill.price for fill in result.fills] == [entry, stop]
        assert result.positions.iloc[-1, 0] == 0
        assumptions = result.metadata["ohlcv_execution_assumptions_v1"]
        assert assumptions["path"] == path and not assumptions["pnl_bounds_established"]
        assert not assumptions["observed_intrabar_order"]
        results[path] = result.equity.iloc[-1]
    assert results["OHLC"] == results["OLHC"]
