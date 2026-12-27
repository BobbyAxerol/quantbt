"""An expired opportunity cannot pass to a stop after a delayed TP cancel."""

from dataclasses import replace
from itertools import product

import pytest

from tests.algorithms_q12110.test_q12110_public import (
    balances,
    fills,
    observation,
    opportunity,
    orders,
    run,
)
from .test_oma_actual_fill_bracket import bracket_request
from .test_order_depth_cash_path import charged

# Three lots at 110, then an opportunity at 120 for both ten-lot TPs.
TOTALS = (9, 10, 11, 19, 20, 21)


def execute(activation, offered, depth, delay, cutoff):
    root = bracket_request(activation)
    book = root.order_bundle
    signals = [(8, 110), (11, 120), (14, 90), (17, 140)]
    observations = tuple(
        observation(i, t, p) for i, (t, p) in enumerate(signals, 1) if t <= cutoff
    )
    offers = [(9, 110, 3), (12, 120, offered - 3), (15, 90, depth), (18, 140, 40)]
    quotes = tuple(
        opportunity(i, t, n, side=-1, price=p)
        for i, (t, p, n) in enumerate(offers, 2)
        if t <= cutoff
    )
    assert all(q.maximum_age_ns == 0 for q in quotes)
    book = replace(
        book,
        profile=replace(book.profile, cancel_latency_ns=delay),
        opportunities=(book.opportunities[0], *quotes),
        algorithm_bundle=replace(book.algorithm_bundle, observations=observations),
    )
    return run(charged(replace(root, order_bundle=book, as_of=cutoff), 1))


def reconcile(out, offered, depth, delay, cutoff):
    tp1 = min(offered, 10)
    tp2 = min(offered - tp1, 10)
    locked = 20 - tp1 - tp2
    # At first stop contact only the unassigned half of 40 is free.
    # For an immediate cancel the released quota can use unspent depth.
    first = min(20, depth)
    released = min(locked, depth - first) if delay == 0 else 0
    plan = [
        (3, 100, 100, 40),
        (9, 101, 110, 3),
        (12, 101, 120, tp1 - 3),
        (12, 102, 120, tp2),
        (15, 103, 90, first),
        (15, 104, 90, released),
        (18, 103, 140, 20 - first),
        (18, 104, 140, locked - released),
    ]
    due = [(t, oid, p, n) for t, oid, p, n in plan if t <= cutoff and n]
    actual = fills(out)
    assert [
        (r["economic_at"], r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"])
        for r in actual
    ] == due
    assert [r["side"] for r in actual] == [1] + [-1] * (len(due) - 1)
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(due)
    cash = 20000 - 4000 + sum(p * n for _, _, p, n in due[1:]) - len(due)
    held = 40 - sum(n for _, _, _, n in due[1:])
    if cutoff < 11:
        leaves = {101: 7}
    elif cutoff < 15 + delay:
        leaves = {101: 10 - tp1, 102: 10 - tp2}
        if cutoff >= 14:
            leaves[103] = 20 if cutoff < 15 else 20 - first
    elif cutoff < 18:
        leaves = {103: 20 - first, 104: locked - released}
    else:
        leaves = {}
    reserved = sum(leaves.values())
    assert {r["order_id"]: r["working"] for r in orders(out) if r["working"]} == {
        oid: q for oid, q in leaves.items() if q
    }
    actual_balances = balances(out)
    assert actual_balances[0, 0] == (cash, 0, 0, 0, 0, 0, 0)
    assert actual_balances[0, 1] == (held - reserved, reserved, 0, 0, 0, 0, 0)
    assert out.nav == cash + held * 100


@pytest.mark.parametrize("activation", ["first_fill", "parent_terminal_with_fill"])
@pytest.mark.parametrize("offered", TOTALS)
@pytest.mark.parametrize("depth", [19, 20, 21])
@pytest.mark.parametrize("delay", [0, 1])
def test_stop_handoff_obeys_the_same_depth_budget(activation, offered, depth, delay):
    out = execute(activation, offered, depth, delay, 100)
    reconcile(out, offered, depth, delay, 100)


# Distinguish release from transfer to another order even when the total
# reserved quantity on the account is unchanged. No future tape rows.
@pytest.mark.parametrize(
    "offered,delay,cutoff",
    [
        (19, 0, 9),
        *product(TOTALS, [0], [12, 14]),
        *product(TOTALS, [0, 1], [15]),
        *product(TOTALS, [1], [16]),
    ],
)
def test_tp_stop_ownership_at_each_cut(offered, delay, cutoff):
    out = execute("first_fill", offered, 21, delay, cutoff)
    reconcile(out, offered, 21, delay, cutoff)
