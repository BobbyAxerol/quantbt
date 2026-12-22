"""Vary one short basis at constant pool NAV, independent of long close rights."""

from dataclasses import replace

import pytest

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_cross_pool import _pool
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_pool_close_rights import pair
from .test_oma_joint_funding_risk import _rows


def compensated(price, horizon):
    req = pair(held=3, edit="cancel", prior=True, bill=-4, horizon=horizon)
    body = req.financial
    book = body.order_bundle
    orders = tuple(
        replace(item, command=replace(item.command, price_ticks=price))
        if item.command.order_id == 202
        else item
        for item in book.scheduled_commands
    )
    quotes = tuple(
        replace(q, price_ticks=price) if q.liquidity_id == 12 else q
        for q in book.opportunities
    )
    # Two short lots. Offset their mark-to-market change in the same
    # wallet, leaving enough spendable cash for three manual close lots.
    balances = tuple(
        (owner, currency, (b[0] - (price - 70) * 200, *b[1:]))
        if owner == 7
        else (owner, currency, b)
        for owner, currency, b in body.opening_balances
    )
    return replace(
        req,
        financial=replace(
            body,
            opening_balances=balances,
            order_bundle=replace(book, scheduled_commands=orders, opportunities=quotes),
        ),
    )


@pytest.mark.parametrize("price", (65, 75))
@pytest.mark.parametrize("cut", (21, 22, 23, 24))
def test_compensated_short_basis_keeps_long_close_rights(price, cut):
    prefix = compensated(price, cut)
    out = run_hedge(prefix)
    shift = 200 * (70 - price)
    cash = {21: (5200, 12000), 22: (5200, 8000), 23: (12800, 0), 24: (8800, 0)}
    expected = {
        0: (3800, 4000 if cut < 24 else 0),
        7: (cash[cut][0] + shift, cash[cut][1]),
    }
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == expected
    assert _pool(out)["nav"] == pytest.approx(10 if cut < 23 else 6)
    req = compensated(price, 40)
    final = run_hedge(req)
    assert {
        (r["account"], r["position_side"]): r["lots"]
        for r in _rows(final, "account.terminal_positions")
    } == {
        (0, "long"): 9,
        (0, "short"): -6,
        (7, "long"): 2,
        (7, "short"): -2,
    }
    assert _pool(final)["nav"] == pytest.approx(6)
    check_restore(final, req, prefix)
