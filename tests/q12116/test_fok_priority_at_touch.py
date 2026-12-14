"""Capacity is debited once when a FOK races a prior touch or another taker."""

from dataclasses import replace
from itertools import groupby

import pytest
from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.orders import OrderAction
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from tests.liquidity_q12109.test_public_depth import book_event, request

from .test_chronological_input_funding_replacement import (
    IDX,
    SYMBOL,
    endpoint,
    frame,
    place,
)
from .test_manual_exit_before_maintenance import compare_restart, rows
from .test_modeled_immediate_match_frontier import _command, _fills
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_order_depth_cash_path import fee


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("size", [2, 3, 5])
@pytest.mark.parametrize("shortage", [0, 1])
def test_replacement_competes_with_original_wick(runtime, clock, sign, size, shortage):
    data = frame([100.0] * 5)
    target = 100 + sign * 10
    data.loc[IDX[2:4], "high" if sign > 0 else "low"] = target
    entry, exit_side = (
        (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    held = place(1, "entry", entry, size)
    old = place(
        1,
        "rest",
        exit_side,
        size,
        order_type=OrderType.LIMIT,
        price=target,
        reduce_only=True,
    )
    new = place(
        2,
        "change",
        exit_side,
        size,
        action=OrderAction.REPLACE,
        target_order_id="rest",
        reduce_only=True,
        tif=TimeInForce.FOK,
    )
    cap = CandleFillCapacityV1(
        tuple((float(q),) for q in (0, size, size - shortage, size, size))
    )
    result = endpoint(runtime, clock, capacity=cap, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=(held, old, new)
    )
    expected = [("entry", size, 100.0)]
    if clock is ChronologicalOHLCV1 and not shortage:
        expected.append(("change", size, 100.0))
    else:
        expected.append(("rest", size - shortage, target))
        if shortage:
            expected.append(("rest", 1, target))
    assert [(f.order_id, f.qty, f.price) for f in result.fills] == expected
    pnl = sum(sign * (px - 100) * qty for _, qty, px in expected[1:])
    fees = sum(qty * px for _, qty, px in expected) * 0.001
    assert result.equity.iloc[-1] == pytest.approx(10000 + pnl - fees)
    assert result.positions.iloc[-1, 0] == 0


def depth(sign, first_fok, reverse, demand, cut=30):
    # Four lots inside limit, two beyond it. The first two submissions
    # reach the exchange together, only their source priorities differ.
    fok, competitor = (10, 11) if first_fok else (11, 10)
    cmds = [
        _command(fok, 1, 0, -sign, demand, 100, tif="fok", reduce_only=True),
        _command(competitor, 1, 0, -sign, 1, 100, tif="ioc", reduce_only=True),
        _command(12, 2, 0, -sign, 6, 100 - sign, tif="ioc", reduce_only=True),
    ]
    levels = ((sign, 100 + sign, 2), (sign, 100, 2), (sign, 100 - sign, 2))
    book = request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    body = gross(
        tuple(reversed(cmds) if reverse else cmds),
        opening_lots=6 * sign,
        fees=(fee(1, 1),),
        horizon=cut,
    ).financial
    return FinancialExecutionRequestV1(
        financial=replace(
            body, order_bundle=replace(body.order_bundle, liquidity_bundle=book)
        )
    )


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("first_fok", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("demand", [3, 4, 5])
@pytest.mark.parametrize("cut", [2, 3, 4])
def test_same_arrival_fok_spends_no_depth_on_shortfall(
    sign, first_fok, reverse, demand, cut
):
    args = (sign, first_fok, reverse, demand)
    full = depth(*args)
    out = _simulate(full)
    ladder = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 2
    expected = []
    for order in (10, 11, 12):
        inside = sum(sign * (px - 100) >= 0 for px in ladder)
        if order == 12:
            lots = len(ladder)
        elif (order == 10) == first_fok:
            lots = demand if demand <= inside else 0
        else:
            lots = min(1, inside)
        for px, group in groupby(ladder[:lots]):
            expected.append(
                (order, 0, 4 if order == 12 else 3, -sign * len(list(group)), str(px))
            )
        ladder = ladder[lots:]
    assert _fills(out) == expected
    assert out.native.order_execution.liquidity.counters[3] == 6
    assert [r["count"] for r in rows(out, "account.fees")] == [1] * len(expected)
    (wallet,) = rows(out, "account.terminal_balances")
    assert (wallet["available"], wallet["reserved"]) == (20000 - len(expected), 0)
    assert out.nav == 20000 - len(expected)
    compare_restart(depth(*args, cut), full, out)
