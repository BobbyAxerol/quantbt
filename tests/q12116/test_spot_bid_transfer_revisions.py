"""Spot bid priority and shared quote after fills, transfers and revisions."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_fee_inventory_rights import trade
from tests.q12116.test_modeled_opportunity_eligibility import _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_working_spot_transfers import transfer


def edit(total, *, i=12, t=6, rev=2, price=99):
    if total is None:
        return place(i, t, action="cancel", order_id=10)
    return place(
        i,
        t,
        action="amend",
        order_id=10,
        revision_id=rev,
        demand_unit="lots",
        demand_count=total,
        price_ticks=price,
    )


def bids(
    route,
    total,
    *,
    cash=600,
    events=(),
    more=(),
    prints=((5, 2), (8, 1), (11, 20)),
    cost=1,
):
    rows = [book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1)))]
    opp = []
    for i, (at, n) in enumerate(prints):
        rows.append(trade(2 + i, at, -1, n + int(i == 0)))
        opp.append(
            replace(_quote(40 + i, at, age=0, lots=n, role="maker"), price_ticks=99)
        )
    cmds = [
        place(10, 2, lots=4, price=99, post_only=True),
        place(11, 3, lots=2, price=99, post_only=True),
        edit(total),
        *more,
    ]
    raw = request(rows, cmds, balances=cash, feedback_latency=4)
    b = raw.order_bundle
    fs = (fee(0, cost),)
    b = replace(
        b,
        profile=replace(b.profile, amend_latency_ns=2, cancel_latency_ns=2),
        instruments=(replace(b.instruments[0], maker_fees=fs, taker_fees=fs),),
    )
    if route == "quote":
        b = replace(b, liquidity_bundle=None, opportunities=tuple(opp))
    return replace(
        raw,
        accounts=(0, 1),
        opening_balances=(*raw.opening_balances, (1, 0, (1000, 0, 0, 0, 0, 0, 0))),
        order_bundle=b,
        carry_bundle=CarryBundle(tuple(events)),
    )


def reconcile(
    out, cash, executions, holds, *, cost=1, sent=0, granted=0, inbound=0, charge=0
):
    """At mark 100 and trade price 99, every lot contributes one before fees."""
    assert fills(out) == [(i, 99, lots) for i, lots in executions]
    assert list(out.native.order_execution.report_fee_counts) == [cost] * len(
        executions
    )
    lots = sum(n for _, n in executions)
    paid = 99 * lots + cost * len(executions)
    expected = sum(holds.values())
    money = balances(out)
    free = cash + granted - sent - paid - expected - charge
    assert free >= 0
    assert money[0, 0] == (free, expected, 0, 0, 0, sent, 0)
    assert money[1, 0] == (1000 - inbound, 0, 0, 0, 0, inbound - granted, 0)
    assert money[0, 1] == (lots, 0, 0, 0, 0, 0, 0)
    assert out.nav == cash + 1000 + lots - cost * len(executions) - charge
    tokens = {
        row["reservation_id"]: row["order_id"]
        for row in orders(out)
        if row["reservation_id"] is not None
    }
    resources = out.native.reservation_resources.reshape(-1, 3).tolist()
    assert len(resources) == len(tokens) == len(holds)
    assert all(currency == 0 for _, currency, _ in resources)
    assert {tokens[token]: amount for token, _, amount in resources} == holds


def command_report(result):
    (row,) = [
        r for r in reports(result) if r["command_id"] == 12 and not r["fill_delta_lots"]
    ]
    return row


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize(
    "credit,at", [(198, 7), (199, 7), (198, 8), (199, 8), (200, 8), (200, 9)]
)
@pytest.mark.parametrize("cut", [5, 7, 8, 9, 12])
def test_pending_credit_only_funds_an_increase_when_available(route, credit, at, cut):
    events = (
        transfer(71, 1, "request", (1, 0, 0, 200)),
        transfer(72, at, "credit", (71, credit)),
    )
    raw = bids(route, 6, events=events)
    # Two lots bought for 198 with a single fee of one. Two reserves
    # of 200 leave one unit free. A total of six needs another 200.
    out = replay(raw, cut)
    grow = credit >= 199 and at <= 8
    sequence = [(10, 2), (11, 1)] if grow else [(10, 2), (10, 1)]
    holds = {10: 400, 11: 100} if grow else {10: 100, 11: 200}
    reconcile(
        _simulate(view(raw, 8)),
        600,
        sequence,
        holds,
        inbound=200,
        granted=credit if at <= 8 else 0,
    )
    sequence += [(11, 1), (10, 4)] if grow else [(10, 1), (11, 2)]
    reconcile(out, 600, sequence, {}, inbound=200, granted=credit)
    row = command_report(out)
    assert (row["revision_id"], row["working_count"]) == ((2, 4) if grow else (1, 2))
    assert row["reason"] == (None if grow else "INSUFFICIENT_NATIVE_CURRENCY")
    assert (row["economic_at"], row["available_at"], row["received_at"]) == (8, 8, 12)


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("total", [None, 2, 3])
@pytest.mark.parametrize("at", [7, 8, 9])
@pytest.mark.parametrize("cut", [7, 8, 10, 12])
def test_refund_is_not_spendable_before_effective_cancel_or_shrink(
    route, total, at, cut
):
    # The scheduled transfer precedes the effective edit at the same tick.
    # Only the following tick can use the released money, before client ACK.
    released = 100 if total == 3 else 200
    raw = bids(
        route, total, events=(transfer(71, at, "request", (0, 1, 0, released), cost=1),)
    )
    mid = _simulate(view(raw, 8))
    sequence = [(10, 2), (10 if total == 3 else 11, 1)]
    reconcile(mid, 600, sequence, {11: 200 if total == 3 else 100}, charge=int(at <= 8))
    out = replay(raw, cut)
    sequence.append((11, 2 if total == 3 else 1))
    sent = released if at > 8 else 0
    reconcile(out, 600, sequence, {}, sent=sent, charge=1)
    assert out.native.transfer_claims.tolist() == ([71, 0, 1, 0, sent] if sent else [])
    assert out.native.carry_rejected == int(not sent)
    assert command_report(out)["received_at"] == 12


def delayed(raw, outcome):
    ack = OrderBusinessResponse(
        event_id=611,
        source_id=60611,
        source_sequence=0,
        economic_at=8,
        effective_at=10,
        available_at=10,
        received_at=16,
        microstep=1,
        command_id=12,
        order_id=10,
        revision_id=2,
        outcome=outcome,
    )
    plan = OrderBusinessResponsePlan(responses=(ack,))
    return replace(
        raw, order_bundle=replace(raw.order_bundle, business_response_plan=plan)
    )


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("outcome", ["amend_accepted", "amend_rejected"])
@pytest.mark.parametrize("at", [9, 10, 11])
@pytest.mark.parametrize("partial", [1, 2])
@pytest.mark.parametrize("cut", [9, 10, 15, 16])
def test_amend_effect_rechecks_cash_and_actual_leaves(route, outcome, at, partial, cut):
    raw = bids(
        route,
        6,
        cash=800,
        events=(transfer(71, at, "request", (0, 1, 0, 2)),),
        prints=((5, 2), (9, partial), (14, 20)),
    )
    raw = delayed(raw, outcome)
    # First admission at 8 passed. The bid is still on revision one at 9.
    out = replay(raw, cut)
    reason = None
    if outcome == "amend_rejected":
        reason = "DECLARED_MODELED_AMEND_REJECTED"
    elif partial == 2:
        reason = "ORDER_ALREADY_TERMINAL"
    elif at <= 10:
        reason = "INSUFFICIENT_NATIVE_CURRENCY"
    row = command_report(out)
    assert row["reason"] == reason
    assert (row["revision_id"], row["received_at"]) == (2 if reason is None else 1, 16)
    sequence = [(10, 2), (10, partial)]
    holds = {11: 200}
    if partial == 1:
        holds[10] = 300 if reason is None else 100
    sent = 2 if reason is not None else 0
    # Stream prefixes can retain a declared ACK beyond their horizon.
    with NativeFinancialStreamSessionV2(view(raw, 11)) as stream:
        _advance(stream)
        reconcile(stream.result(), 800, sequence, holds, sent=sent)
    if reason is None:
        sequence.extend([(11, 2), (10, 3)])
    elif partial == 2:
        sequence.append((11, 2))
    else:
        sequence.extend([(10, 1), (11, 2)])
    reconcile(out, 800, sequence, {}, sent=sent)


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize(
    "unit,total",
    [
        ("quote_fee_inclusive", 397),
        ("quote_fee_inclusive", 398),
        ("quote_fee_inclusive", 399),
        ("quote_notional", 396),
    ],
)
@pytest.mark.parametrize("split", [True, False])
@pytest.mark.parametrize("cut", [7, 8, 9, 10, 12])
def test_quote_amend_reserves_only_remaining_affordable_lots(
    route, unit, total, split, cut
):
    # Initial two lots consume 198 of notional or 199 including fees.
    # With 398 inclusive, two more lots fit as ONE fill costing 199.
    # Splitting it leaves 99, which cannot fund another lot plus its fee.
    raw = bids(
        route,
        4,
        events=(transfer(71, 9, "request", (0, 1, 0, 2)),),
        prints=((5, 2), (10, 1 if split else 2), (12, 20)),
    )
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    for idx, amount in [(0, 400), (2, total)]:
        cmds[idx] = replace(
            cmds[idx],
            command=replace(cmds[idx].command, demand_unit=unit, demand_count=amount),
        )
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=tuple(cmds)))
    hold = {397: 100, 398: 199, 399: 200, 396: 200}[total]
    pending = 2 if hold <= 199 else 0
    reconcile(
        _simulate(view(raw, 9)), 600, [(10, 2)], {10: hold, 11: 200}, sent=pending
    )
    two = total in (396, 399) or (total == 398 and not split)
    expected = [(10, 2)]
    if two:
        expected.extend([(10, 1), (10, 1)] if split else [(10, 2)])
        expected.append((11, 2))
    else:
        expected.append((10, 1))
        expected.extend([(11, 2)] if split else [(11, 1), (11, 1)])
    out = replay(raw, cut)
    reconcile(out, 600, expected, {}, sent=pending)
    qty = next(r for r in orders(out) if r["order_id"] == 10)
    spent = sum(
        99 * n + int(unit == "quote_fee_inclusive") for i, n in expected if i == 10
    )
    assert qty["working"] == total - spent
    assert qty["revision_id"] == 2


@pytest.mark.parametrize("cut", [6, 7, 8, 10, 12])
@pytest.mark.parametrize(
    "price,reason", [(101, "POST_ONLY_WOULD_TAKE"), (1001, "PRICE_BAND")]
)
def test_refused_reprice_keeps_original_queue_and_cash(cut, price, reason):
    raw = bids(
        "depth", 6, cash=800, events=(transfer(71, 8, "request", (0, 1, 0, 201)),)
    )
    b = raw.order_bundle
    raw = replace(
        raw,
        order_bundle=replace(
            b, scheduled_commands=(*b.scheduled_commands[:-1], edit(6, price=price))
        ),
    )
    mid = _simulate(view(raw, 8))
    reconcile(mid, 800, [(10, 2), (10, 1)], {10: 100, 11: 200}, sent=201)
    out = replay(raw, cut)
    assert command_report(out)["reason"] == reason
    assert command_report(out)["revision_id"] == 1
    reconcile(out, 800, [(10, 2), (10, 1), (10, 1), (11, 2)], {}, sent=201)


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("rev", [2, 3])
@pytest.mark.parametrize("cut", [7, 8, 9, 10, 11, 12, 15])
def test_retry_after_refusal_needs_a_fresh_revision_even_before_ack(route, rev, cut):
    # This is a predeclared second command, not a decision based on a
    # rejection that the client cannot yet have received at t9.
    raw = bids(
        route,
        6,
        events=(
            transfer(71, 1, "request", (1, 0, 0, 201)),
            transfer(72, 10, "credit", (71, 200)),
        ),
        more=(edit(6, i=13, t=9, rev=rev),),
        prints=((5, 2), (9, 1), (17, 20)),
    )
    out = replay(raw, cut)
    assert command_report(out)["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    (retry,) = [
        r for r in reports(out) if r["command_id"] == 13 and not r["fill_delta_lots"]
    ]
    assert retry["received_at"] == 15
    assert retry["reason"] == ("ORDER_REVISION_ALREADY_USED" if rev == 2 else None)
    sequence = [(10, 2), (10, 1)]
    holds = {10: 100 if rev == 2 else 300, 11: 200}
    reconcile(_simulate(view(raw, 11)), 600, sequence, holds, inbound=201, granted=200)
    sequence.extend([(10, 1), (11, 2)] if rev == 2 else [(11, 2), (10, 3)])
    reconcile(out, 600, sequence, {}, inbound=201, granted=200)


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("cut", [8, 10, 12, 14, 15, 16])
@pytest.mark.parametrize("action", ["cancel", "grow", "refuse"])
def test_sub_lot_budget_stays_editable_after_another_print(route, cut, action):
    # Reserve the remaining 199 at 8. A split fill at 10 spends 100,
    # leaving only 99. A print at 12 belongs entirely to the sibling.
    # After paying for it, exactly 100 is free for a fresh revision.
    follow = edit(None if action == "cancel" else 4, i=13, t=13, rev=3)
    raw = bids(
        route,
        4,
        events=(transfer(71, 9, "request", (0, 1, 0, 2)),),
        prints=((5, 2), (10, 1), (12, 2), (17, 2)),
        more=(follow,),
    )
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    budgets = [(0, 400), (2, 398)]
    if action != "cancel":
        budgets.append((3, 399 if action == "grow" else 498))
    for idx, amount in budgets:
        cmds[idx] = replace(
            cmds[idx],
            command=replace(
                cmds[idx].command,
                demand_unit="quote_fee_inclusive",
                demand_count=amount,
            ),
        )
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=tuple(cmds)))
    expected = [(10, 2), (10, 1), (11, 2)]
    mid = _simulate(view(raw, 12))
    reconcile(mid, 600, expected, {}, sent=2)
    assert orders(mid)[0]["working"] == 99
    assert not any(r["reason"] for r in reports(mid))
    out = replay(raw, cut)
    if action == "grow":
        expected.append((10, 1))
    reconcile(out, 600, expected, {}, sent=2)
    first = orders(out)[0]
    assert first["working"] == (99 if action == "refuse" else 0)
    assert first["terminal_remainder"] == (99 if action == "cancel" else 0)
    (ack,) = [
        r for r in reports(out) if r["command_id"] == 13 and not r["fill_delta_lots"]
    ]
    assert (ack["economic_at"], ack["received_at"]) == (15, 19)
    assert ack["reason"] == (
        "INSUFFICIENT_NATIVE_CURRENCY" if action == "refuse" else None
    )


@pytest.mark.parametrize("total", [None, 1, 2, 3, 4, 5, 6])
@pytest.mark.parametrize("prior", [0, 1, 2])
@pytest.mark.parametrize("at", [7, 8, 9])
@pytest.mark.parametrize("drain", [100, 203])
@pytest.mark.parametrize("cost", [1, 3])
def test_transfer_and_edit_between_partial_fills(total, prior, at, drain, cost):
    # Model money as independent one-lot envelopes. A multi-lot fill
    # releases all but one minimum fee. Transfers use only free cash.
    step = 99 + cost
    opening = 8 * step
    available = 2 * step
    pending = 0
    remaining = {10: 4, 11: 2}
    expected = []

    def hit(qty, *, skip_first=False):
        nonlocal available
        for key in (10, 11):
            if key == 10 and skip_first:
                continue
            n = min(qty, remaining[key])
            if n:
                remaining[key] -= n
                qty -= n
                available += cost * (n - 1)
                expected.append((key, n))

    hit(2)
    hit(prior)
    if at <= 8 and available >= drain:
        available -= drain
        pending = drain
    grew = False
    if remaining[10]:
        change = total - 4 if total is not None else -remaining[10]
        if -remaining[10] <= change and available >= change * step:
            available -= change * step
            remaining[10] += change
            grew = change > 0
    # At t8 the increase cannot use an already qualified print. At t12
    # the print covers all remaining demand plus the displayed queue.
    hit(3, skip_first=grew)
    if at > 8 and available >= drain:
        available -= drain
        pending = drain
    hit(10)
    prints = [(5, 2)] + ([(7, prior)] if prior else []) + [(8, 3), (12, 10)]
    raw = bids(
        "depth",
        total,
        cash=opening,
        events=(transfer(71, at, "request", (0, 1, 0, drain)),),
        prints=prints,
        cost=cost,
    )
    out = _simulate(view(raw, 20))
    reconcile(out, opening, expected, {}, cost=cost, sent=pending)
    assert balances(out)[0, 0][0] == available
