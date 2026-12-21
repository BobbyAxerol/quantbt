"""Retain the original clock vectors from AG476 and AG482 with arrival-based oracles."""

from dataclasses import replace

import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.orders import OrderAction
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from tests.algorithms_q12110.test_q12110_public import reports

from .test_chronological_input_funding_replacement import (
    IDX,
    SYMBOL,
    endpoint,
    frame,
    place,
)
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_order_funding_collisions import trial


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("replace_fok", [False, True])
@pytest.mark.parametrize("later_budget", [2, 3, 4])
def test_ioc_and_fok_on_first_wick(runtime, clock, sign, replace_fok, later_budget):
    data = frame([100.0] * 5)
    wick = 100 + 10 * sign
    data.loc[IDX[2:5], "high" if sign > 0 else "low"] = wick
    buy, sell = OrderSide.BUY, OrderSide.SELL
    entry, exit_side = (buy, sell) if sign > 0 else (sell, buy)
    cmds = [
        place(1, "entry", entry, 4),
        place(
            1,
            "rest",
            exit_side,
            4,
            order_type=OrderType.LIMIT,
            price=wick,
            reduce_only=True,
        ),
    ]
    if replace_fok:
        cmds.append(
            place(
                2,
                "change",
                exit_side,
                3,
                action=OrderAction.REPLACE,
                target_order_id="rest",
                reduce_only=True,
                tif=TimeInForce.FOK,
            )
        )
    cmds.append(
        place(
            2,
            "peer",
            exit_side,
            1,
            order_type=OrderType.MARKET,
            reduce_only=True,
            tif=TimeInForce.IOC,
        )
    )
    capacity = CandleFillCapacityV1(
        tuple((float(q),) for q in (0, 4, 1, later_budget, 4))
    )
    out = endpoint(runtime, clock, capacity=capacity, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=tuple(cmds)
    )
    # Only one lot is available on the disputed bar. A three-lot FOK can never win.
    first = ("peer", 1, 100) if clock is ChronologicalOHLCV1 else ("rest", 1, wick)
    expected = [("entry", 4, 100), first, ("rest", min(3, later_budget), wick)]
    if later_budget < 3:
        expected.append(("rest", 1, wick))
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == expected
    fee = sum(q * px for _, q, px in expected) / 1000
    assert out.fees.sum() == pytest.approx(fee)
    assert out.positions.iloc[-1, 0] == 0
    assert out.equity.iloc[-1] == pytest.approx(
        10000 + 30 + sign * (first[2] - 100) - fee
    )


@pytest.mark.parametrize("fix", [8, 9])
@pytest.mark.parametrize("lead", [0, 1, 2])
def test_split_at_quote_is_late(fix, lead):
    legs = [(4, 1, 5, 100), (8, -1, 2, 104), (12, -1, 3, 101)]
    quotes = tuple(_quote(i, t, d, n, px) for i, (t, d, n, px) in enumerate(legs, 11))
    commands = tuple(
        _command(i, t - lead, 0, d, n, px, tif="ioc", reduce_only=t != 4)
        for i, (t, d, n, px) in zip((10, 20, 21), legs)
    )
    original = gross(commands, quotes, horizon=100)
    req = replace(
        original,
        financial=replace(
            original.financial, carry_bundle=trial(fix=fix).financial.carry_bundle
        ),
    )
    out = _simulate(req)
    actual = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(out)
        if r["fill_delta_lots"]
    ]
    assert actual == ([(4, 5, 100), (8, 2, 104), (12, 3, 101)] if lead == 2 else [])
    bill = -(5 if fix == 8 else 3) if lead == 2 else 0
    assert (
        sum(
            r["amount"]
            for r in out.financial_audit_page("carry.funding_payments", 0)["rows"]
        )
        == bill
    )
    assert out.nav == 20000 + 11 * (lead == 2) + bill
