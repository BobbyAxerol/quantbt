"""Reconstruct physical cash and the print budget after each effective event."""

from dataclasses import replace
import pytest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    place,
    request,
    run,
    fills,
)
from .test_modeled_immediate_match_frontier import _command
from .test_oma_ordinary_margin import gross
from .test_shared_owned_orders import plan, fills as allocations, wallets
from .test_same_tick_feedback import reconcile
from .test_shared_capital_pressure import rows


def fee(currency, minimum):
    return OrderExecutionFee(
        currency=currency, basis="quote_notional", rate="0", minimum_count=minimum
    )


def charged(raw, minimum):
    b = raw.order_bundle
    charge = (fee(0, minimum),)
    binding = replace(b.instruments[0], maker_fees=charge, taker_fees=charge)
    return replace(raw, order_bundle=replace(b, instruments=(binding,)))


def check_cash(out, expected, initial, held, unit_fee):
    assert fills(out) == expected
    assert list(out.native.order_execution.report_fee_counts) == [unit_fee] * len(
        expected
    )
    paid = sum(px * q + unit_fee for _, px, q in expected)
    bought = sum(q for _, _, q in expected)
    money = balances(out)
    assert money.get((0, 0), (0,) * 7) == (initial - paid - held, held, 0, 0, 0, 0, 0)
    assert money.get((0, 1), (0,) * 7) == (bought, 0, 0, 0, 0, 0, 0)
    assert out.nav == initial - paid + 100 * bought


@pytest.mark.parametrize("change", ["shrink", "grow", "reject_cross", "reject_cash"])
@pytest.mark.parametrize("unit_fee", [1, 3])
@pytest.mark.parametrize("latency", [0, 4])
def test_print_amend_and_cancel_cash_at_every_cut(change, unit_fee, latency):
    # The first trade clears two displayed lots and hits A twice.
    # Increasing loses FIFO and queues behind a fresh displayed estimate.
    growing = change == "grow"
    total = dict(shrink=4, grow=6, reject_cross=7, reject_cash=20)[change]
    price = 101 if change == "reject_cross" else 100
    cmds = [
        place(10, 2, lots=5, price=100, post_only=True),
        place(11, 3, lots=3, price=100, post_only=True),
        place(
            12,
            5,
            action="amend",
            order_id=10,
            revision_id=2,
            demand_unit="lots",
            demand_count=total,
            price_ticks=price,
        ),
        place(13, 8, action="cancel", order_id=10),
        place(14, 9, action="cancel", order_id=11),
    ]
    events = [book_event(1, 1, levels=((1, 100, 2), (-1, 101, 10)))]
    for i, (t, q) in enumerate(((4, 4), (6, 1), (7, 3), (10, 30)), 2):
        events.append(
            book_event(
                i,
                t,
                kind="trade",
                trade_id=900 + i,
                aggressor_side=-1,
                price_ticks=100,
                lots=q,
                previous=i - 1,
            )
        )
    prefix = []
    leaves = {10: 0, 11: 0}
    ahead = 2
    accepted = change in ("shrink", "grow")
    initial = 1000
    for t in range(2, 11):
        raw = request(
            [e for e in events if e.available_at <= t],
            [c for c in cmds if c.available_at <= t],
            balances=initial,
            feedback_latency=latency,
        )
        out = run(charged(raw, unit_fee))
        if t == 2:
            leaves[10] = 5
        if t == 3:
            leaves[11] = 3
        if t == 5 and accepted:
            leaves[10] = total - 2
        if t in (8, 9):
            leaves[10 + t - 8] = 0
        if t in (4, 6, 7, 10):
            budget = {4: 4, 6: 1, 7: 3, 10: 30}[t]
            if t == 4:
                budget -= ahead
                ahead = 0
            if growing and t == 6:
                ahead = 2
            for order in [11, 10] if growing and t > 5 else [10, 11]:
                if order == 10:
                    external = min(ahead, budget)
                    budget -= external
                    ahead -= external
                n = min(budget, leaves[order])
                if n:
                    prefix.append((order, 100, n))
                    leaves[order] -= n
                    budget -= n
        check_cash(
            out, prefix, initial, sum(leaves.values()) * (100 + unit_fee), unit_fee
        )
        for row in orders(out):
            oid = row["order_id"]
            assert row["working"] == leaves[oid]
            assert row["filled"] == sum(q for k, _, q in prefix if k == oid)
            assert row["revision_id"] == 1 + int(t >= 5 and oid == 10 and accepted)
        if t >= 5 and not accepted:
            assert any(
                row["command_id"] == 12 and row["reason"] for row in reports(out)
            )
        assert out.native.order_execution.liquidity.queue_counters[2] == sum(
            q for _, _, q in prefix
        )


@pytest.mark.parametrize("tif", ["gtc", "ioc", "fok", "post"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("want", [4, 5, 6])
@pytest.mark.parametrize("reverse", [False, True])
def test_two_owners_walk_once_and_reconcile_partial_reservation(
    side, tif, want, reverse
):
    prices = [100 - side * 2, 100 - side, 100]
    levels = tuple((-side, p, q) for p, q in zip(prices, [2, 3, 2], strict=True))
    book = request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    a = _command(10, 1, 0, side, want, prices[1], tif="gtc" if tif == "post" else tif)
    if tif == "post":
        a = replace(a, command=replace(a.command, post_only=True))
    b = _command(11, 2, 0, side, 8, prices[2], tif="ioc")
    f = gross((a, b), fees=(fee(1, 2),)).financial
    req = FinancialExecutionRequestV1(
        financial=replace(
            f, order_bundle=replace(f.order_bundle, liquidity_bundle=book)
        )
    )
    owners = ((10, "A"), (11, "B"))
    value = plan(req, owners[::-1] if reverse else owners)
    out = reconcile(value) if reverse else value.simulate()
    a_lots = 0 if tif == "post" or (tif == "fok" and want > 5) else min(want, 5)
    # One unit of depth can appear in exactly one execution.
    ladder = [prices[0]] * 2 + [prices[1]] * 3 + [prices[2]] * 2
    expected = []
    for index, px in enumerate(ladder):
        oid = 10 if index < a_lots else 11
        if expected and expected[-1][:2] == (oid, px):
            expected[-1] = (oid, px, expected[-1][2] + 1)
        else:
            expected.append((oid, px, 1))
    assert fills(out.physical) == expected
    assert [(r.owner, r.signed_lots, r.report.fees) for r in allocations(out)] == [
        (dict(owners)[oid], side * n, ((1, 2),)) for oid, _, n in expected
    ]
    held = 2 * (want - a_lots) if tif == "gtc" else 0
    assert wallets(out) == {(0, 1): (20000 - 2 * len(expected) - held, held)}
    assert out.physical.nav == 20000 + 7 - 2 * len(expected)
    cash = {"Available": 20000, "Reserved": 0}
    postings = rows(out, "account.cash_postings")
    assert all(p["economic_at"] in (3, 4) for p in postings)
    for now in (3, 4):
        for p in postings:
            if p["economic_at"] != now:
                continue
            assert (p["account"], p["currency"]) == (0, 1)
            assert cash[p["bucket"]] == p["before_count"]
            assert p["after_count"] >= 0
            cash[p["bucket"]] = p["after_count"]
        booked = sum(1 for k, _, _ in expected if k == 10 or now == 4)
        assert cash == {"Available": 20000 - 2 * booked - held, "Reserved": held}
    position = 0
    for post, (oid, _, q) in zip(
        rows(out, "account.position_postings"), expected, strict=True
    ):
        assert post["economic_at"] == {10: 3, 11: 4}[oid]
        assert post["before_lots"] == position
        position += side * q
        assert post["after_lots"] == position
    assert out.physical.native.order_execution.liquidity.counters[3] == 7
    assert [row["working"] for row in orders(out.physical)] == [held // 2, 0]


@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("unit_fee", [1, 3])
@pytest.mark.parametrize("delay", [0, 3])
def test_partial_maker_to_taker_reprice_then_cancel(gap, unit_fee, delay):
    # The first two lots cost a single fee, the new four leaves may need four.
    # The active GTC reprice consumes two asks and must return the improvement.
    initial = 200 + unit_fee + 4 * (104 + unit_fee) + gap
    commands = [
        place(10, 2, lots=5, price=100),
        place(
            11,
            4,
            action="amend",
            order_id=10,
            revision_id=2,
            demand_unit="lots",
            demand_count=6,
            price_ticks=104,
        ),
        place(12, 5, action="cancel", order_id=10),
        place(13, 6, tif="fok", price=106, lots=2),
        place(14, 7, tif="ioc", price=106, lots=1),
    ]
    events = [
        book_event(
            1, 1, levels=((1, 100, 1), (-1, 103, 1), (-1, 104, 2), (-1, 106, 1))
        ),
        book_event(
            2,
            3,
            kind="trade",
            trade_id=90,
            aggressor_side=-1,
            price_ticks=100,
            lots=3,
            previous=1,
        ),
    ]
    for cut in range(2, 8):
        raw = request(
            [row for row in events if row.available_at <= cut],
            [row for row in commands if row.available_at <= cut],
            balances=initial,
            feedback_latency=delay,
        )
        out = run(charged(raw, unit_fee))
        expected = [] if cut == 2 else [(10, 100, 2)]
        reserve = (5 if cut == 2 else 3) * (100 + unit_fee)
        if cut >= 4 and gap >= 0:
            expected.extend([(10, 103, 1), (10, 104, 2)])
            reserve = 104 + unit_fee
        if cut >= 5:
            reserve = 0
        if gap < 0 and cut >= 6:
            expected.extend([(13, 103, 1), (13, 104, 1)])
        if cut >= 7 and gap < 0:
            expected.append((14, 104, 1))
        if (
            cut == 7
            and gap >= 0
            and initial - sum(p * n + unit_fee for _, p, n in expected)
            >= 106 + unit_fee
        ):
            expected.append((14, 106, 1))
        check_cash(out, expected, initial, reserve, unit_fee)
        assert orders(out)[0]["revision_id"] == 1 + int(gap >= 0 and cut >= 4)
        assert out.native.order_execution.liquidity.counters[3] == sum(
            n for _, p, n in expected if p != 100
        )
