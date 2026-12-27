"""A later addition must leave an accepted close able to pay for itself.

Long view, Short mirrored around 100. Six lots are open at 100, fee 3 per fill.
A reduce-only close of four at 103 earns 3 a lot, which pays its fee, so it holds
nothing. An addition of six at 102 moves the average to 101. The close then earns
2 a lot and four one-lot fills cost 4. The addition itself needs 6 x 3 = 18.
"""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee

SIDES = pytest.mark.parametrize("side", [1, -1])
CASH = "INSUFFICIENT_NATIVE_CURRENCY"


def build(side, cash, *, split=(1, 1, 1, 1), addition=102, close=True, fills=6, horizon=60):
    at = lambda distance: 100 + side * (distance - 100)
    orders, quotes = [], []
    if close:
        orders.append(_command(10, 2, 0, -side, 4, at(103), reduce_only=True))
    orders.append(_command(11, 8, 0, side, 6, at(addition)))
    quotes += [_quote(1 + i, 20 + 2 * i, side, 1, at(addition)) for i in range(fills)]
    quotes += [_quote(20 + i, 40 + 2 * i, -side, lots, at(103)) for i, lots in enumerate(split)]
    raw = gross(tuple(orders), tuple(quotes), opening_lots=6 * side, mark=200.0 if side == 1 else 10.0, horizon=horizon, fees=(fee(1, 3),))
    return replace(raw, financial=replace(raw.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),)))


def seen(result):
    rows = reports(result)
    filled = lambda order: [row["fill_delta_lots"] for row in rows if row["order_id"] == order and row["fill_delta_lots"]]
    refused = next((row["reason"] for row in rows if row["order_id"] == 11 and row["reason"]), None)
    return {"refused": refused, "added": sum(filled(11)), "closed": filled(10), "cash": sum(balances(result)[0, 1][:2])}


@pytest.mark.parametrize("split", [(4,), (2, 2), (1, 1, 1, 1)], ids=str)
@pytest.mark.parametrize("cash", [18, 19, 21, 22, 23, 30])
@SIDES
def test_the_accepted_close_always_fills(side, cash, split):
    result = seen(run_hedge(build(side, cash, split=split)))
    funded = cash >= 18 + 4
    gain = 2 if funded else 3
    assert result == {"refused": None if funded else CASH, "added": 6 if funded else 0, "closed": list(split),
                      "cash": cash - 18 * funded + sum(gain * lots - 3 for lots in split)}


@pytest.mark.parametrize("cash", [17, 18])
@SIDES
def test_without_a_close_the_addition_needs_only_its_own_fees(side, cash):
    result = seen(run_hedge(build(side, cash, close=False)))
    assert result["added"] == (6 if cash == 18 else 0) and result["refused"] == (None if cash == 18 else CASH)


@SIDES
def test_an_addition_that_improves_the_average_asks_for_nothing_more(side):
    """Six at 98 bring the average to 99, so the close earns more than before."""
    result = seen(run_hedge(build(side, 18, addition=98)))
    assert result == {"refused": None, "added": 6, "closed": [1, 1, 1, 1], "cash": 4 * (4 - 3)}


@SIDES
def test_an_addition_that_never_fills_does_not_hurt_the_close(side):
    result = seen(run_hedge(build(side, 22, fills=0)))
    assert result == {"refused": None, "added": 0, "closed": [1, 1, 1, 1], "cash": 22}
