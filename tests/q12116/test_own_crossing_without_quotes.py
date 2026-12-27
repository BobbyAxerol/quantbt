"""An arriving order never rests across the same account's own resting order.

The own maker holds ten lots at 110 from t2. A taker of five lots from the same
account arrives at t10. Outside quotes decide what a taker could trade with
others; they do not decide whether it meets its own order.
"""

from dataclasses import fields, replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports, run
from tests.liquidity_q12109.test_public_depth import book_event, place, request

ZERO = (0,) * 7
SIDES = pytest.mark.parametrize("side", [-1, 1], ids=["taker-sells", "taker-buys"])


def build(side, outside, style, owner=0, *, price=110, age=100, post_only=False):
    """outside: ticks past 110 in the taker's favour, None for no level, "none" for no book at all."""
    levels = [(side, 110 - side * 100, 1)]
    if isinstance(outside, int):
        levels.append((-side, 110 - side * outside, 10))
    events = () if outside == "none" else (book_event(1, 1, levels=tuple(levels)),)
    maker = place(10, 2, lots=10, side=-side, price=110)
    maker = replace(maker, command=replace(maker.command, account=owner))
    taker = place(11, 10, lots=5, side=side, price=None if style == "market" else price, tif="gtc" if style == "market" else style)
    if post_only:
        taker = replace(taker, command=replace(taker.command, post_only=True))
    raw = request(events, (maker, taker), age=age)
    kept = {field.name: getattr(raw, field.name) for field in fields(raw) if field.init}
    kept.update(carry_bundle=CarryBundle(()), accounts=(0, 1), as_of=20,
                opening_balances=tuple((a, c, (20_000 if c == 0 else 30, *ZERO[1:])) for a in (0, 1) for c in (0, 1)))
    return FinancialAuditedReplayRequestV2(audit_plan=FinancialAuditPlanV1(
        opening_at=0, maximum_operations=128, maximum_cash_postings=128, maximum_position_postings=128,
        maximum_state_cells=1024, maximum_auxiliary_rows=512), **kept)


def seen(result):
    mine = [row for row in reports(result) if int(row["order_id"]) == 11]
    working = {int(row["order_id"]) for row in orders(result) if row["working"]}
    cash = balances(result)
    return {"filled": sum(row["fill_delta_lots"] for row in mine),
            "reason": next((str(row["reason"]) for row in mine if row["reason"]), None),
            "taker": 11 in working, "maker": 10 in working,
            "cash": int(sum(cash[0, 0][:3])), "lots": int(sum(cash[0, 1][:3]))}


UNTOUCHED = {"filled": 0, "maker": True, "cash": 20_000, "lots": 30}


@pytest.mark.parametrize("style", ["gtc", "ioc", "fok", "market"])
@pytest.mark.parametrize("outside,age", [(0, 100), (2, 100), (-17, 100), (None, 100), ("none", 100), (0, 5)],
                         ids=["touch", "through", "far", "empty", "no-book", "expired"])
@SIDES
def test_the_taker_is_cancelled_whatever_others_quote(side, outside, age, style):
    result = run(build(side, outside, style, age=age))
    assert seen(result) == {**UNTOUCHED, "reason": "STP_CANCEL_TAKER", "taker": False}


@pytest.mark.parametrize("style,reason,rests", [("gtc", None, True), ("ioc", "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY", False)])
@pytest.mark.parametrize("outside", [-17, None, "none"], ids=["far", "empty", "no-book"])
@SIDES
def test_another_account_is_not_the_same_owner(side, outside, style, reason, rests):
    assert seen(run(build(side, outside, style, owner=1))) == {**UNTOUCHED, "reason": reason, "taker": rests}


@SIDES
def test_a_price_that_does_not_cross_rests_beside_the_own_order(side):
    """A sell at 111 above the own bid at 110, or a buy at 109 below the own offer."""
    assert seen(run(build(side, None, "gtc", price=110 - side))) == {**UNTOUCHED, "reason": None, "taker": True}


@SIDES
def test_another_account_with_a_quote_still_trades(side):
    result = run(build(side, 0, "gtc", owner=1))
    assert seen(result) == {"filled": 5, "reason": None, "taker": False, "maker": True,
                            "cash": 20_000 - side * 550, "lots": 30 + side * 5}
