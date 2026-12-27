"""A two-price manual reduction reaches pooled MM between trigger and IOC."""

from dataclasses import replace
from decimal import Decimal

import pytest

from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_cross_pool import _pool
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_pool_manual_frontier import contest
from .test_hedge_pool_roster import cash, positions
from .test_oma_joint_funding_risk import _rows


def _request(first, side, cent, horizon):
    req = contest(first=first, side=side, lots=2, depth=3, touch=True, horizon=horizon)
    body = req.financial
    book = body.order_bundle
    price = 63 if side == "long" else 57
    quotes = tuple(
        replace(q, price_ticks=price) if q.event_id == 30091 else q
        for q in book.opportunities
    )
    a, b = body.opening_balances
    opening = ((0, 0, (9000 + cent, *a[2][1:])), b)
    return replace(
        req,
        financial=replace(
            body,
            opening_balances=opening,
            order_bundle=replace(book, opportunities=quotes),
        ),
    )


def _verify(out, first, side, cent):
    # At the mark, 22 lots leave NAV of 1000 cents plus the perturbation.
    # Closing two removes 120 cents of MM. Execution gains 100 + 300 cents
    # relative to mark, less two distinct fill fees. Only a deficit authorizes IOC.
    short = side == "short"
    sign = 1 if short else -1
    mandate = 301 if first == 0 else 302
    expected = [
        (401, 7 - first, 23, 27, sign, 1, 60 - sign),
        (401, 7 - first, 24, 28, sign, 1, 60 - 3 * sign),
    ]
    if cent < 0:
        expected.append((mandate, first, 24, 28, sign, 2, 60 - 3 * sign))
    # Fill reports do not carry account. Require one matching ledger operation
    # for every report, including both legs on the same economic timestamp.
    ops = [
        r for r in _rows(out, "account.operations") if r["kind"] == "PositionFillBySide"
    ]
    postings = {r["operation_id"]: r for r in _rows(out, "account.position_postings")}
    trades = []
    for r in fills(out):
        oid, at = r["order_id"], r["economic_at"]
        direction, lots, price = r["side"], r["fill_delta_lots"], r["fill_price_ticks"]
        (op,) = (
            o
            for o in ops
            if (o["correlation_id"], o["economic_at"], o["lots"], Decimal(o["price"]))
            == (oid, at, direction * lots, price)
        )
        ops.remove(op)
        post = postings.pop(op["operation_id"])
        assert (
            post["account"],
            post["position_side"],
            post["after_lots"] - post["before_lots"],
        ) == (op["account"], op["position_side"], direction * lots)
        if at >= 23:
            assert post["position_side"] == side
        trades.append(
            (oid, op["account"], at, r["received_at"], direction, lots, price)
        )
    assert not ops and not postings
    assert len(trades) == 4 + len(expected)
    assert trades[4:] == expected
    terminal = [r for r in reports(out) if r["order_id"] == mandate][-1]
    assert (terminal["economic_at"], terminal["received_at"]) == (24, 28)
    assert terminal["reason"] == (None if cent < 0 else "MAINTENANCE_MANDATE_CHANGED")

    money = {(0, 0): 8800 + cent, (7, 0): 8200}
    inventory = {0: {"long": 10, "short": -6}, 7: {"long": 4, "short": -2}}
    realized = {(a, leg): 0 for a in inventory for leg in inventory[a]}
    for _, account, _, _, direction, lots, px in expected:
        gain = direction * ((110 if short else 100) - px) * lots * 100
        realized[account, side] += gain
        money[account, 0] += gain - 100
        inventory[account][side] += direction * lots
    assert cash(out) == money
    assert positions(out) == [
        (a, 0, leg, qty) for a, legs in inventory.items() for leg, qty in legs.items()
    ]
    assert [
        r["realized_native_count"] for r in _rows(out, "account.terminal_positions")
    ] == list(realized.values())
    assert [r["reserved"] for r in _rows(out, "account.terminal_balances")] == [0, 0]
    assert [r["count"] for r in _rows(out, "account.fees")] == [100] * len(trades)
    pool = _pool(out)
    nav = 1200 + cent + (500 if cent < 0 else 0)
    mm = 1080 if cent < 0 else 1200
    for key, cents in (
        ("nav", nav),
        ("maintenance_margin", mm),
        ("maintenance_shortfall", 0),
    ):
        assert abs(Decimal(str(pool[key])) * 100 - cents) < Decimal("1e-8")
    assert pool["gross_exposure"] == mm
    return trades[4:], money, nav, mm, terminal["reason"]


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("cent", [-1, 0, 1])
def test_reassess_after_both_partial_fees(first, side, cent):
    full = _request(first, side, cent, 40)
    out = run_hedge(full)
    _verify(out, first, side, cent)
    # The first fill is committed at 23. Its report is still in flight.
    check_restore(out, full, _request(first, side, cent, 23))
