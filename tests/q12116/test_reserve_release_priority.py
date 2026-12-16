"""Native spot maker eligibility when a sibling returns reserved inventory."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)
from .test_depth_definition_epoch import _audited
from .test_fee_inventory_rights import charged, sale, trade
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart


LEVELS = ((1, 99, 1), (-1, 101, 1), (-1, 102, 1))
ACTIONS = ("cancel", "expire", "shrink", "reject")


def scenario(
    action,
    *,
    other=False,
    partial=False,
    pulse=False,
    fee=0,
    peer=False,
    demand=16,
    volume=25,
    late=None,
    delay=5,
):
    """One fixed seller holds four lots. Only the second seller can trade at 101."""
    holder = place(10, 2, lots=4, side=-1, price=102, post_only=True)
    if action == "expire":
        holder = replace(
            holder, command=replace(holder.command, tif="gtd", expires_at=7)
        )
    cmds = [holder, sale(12, 3, demand)]
    if peer:
        second = sale(14, 4, 2)
        cmds.append(replace(second, command=replace(second.command, account=1)))
    if action == "cancel":
        cmds.append(place(13, 5, action="cancel", order_id=10))
    elif action in ("shrink", "reject"):
        cmds.append(
            place(
                13,
                5,
                action="amend",
                order_id=10,
                revision_id=2,
                demand_unit="lots",
                demand_count=2 if action == "shrink" else 25,
                price_ticks=102,
            )
        )
    else:
        assert action == "expire"
    events = [book_event(1, 1, levels=LEVELS)]
    if partial:
        events.append(trade(2, 4, 1, 2))
    if pulse:
        events.append(
            book_event(len(events) + 1, 8, levels=LEVELS, previous=len(events))
        )
    match = trade(len(events) + 1, 9, 1, volume)
    if late is not None:
        match = replace(match, economic_at=late)
    events.append(match)
    # Each lot can require one minimum at execution. Four unreserved
    # units remain available to the reduce-only maker at admission.
    raw = charged(
        request(events, cmds, feedback_latency=delay), 1, fee, opening=4 * (1 + fee) + 4
    )
    b = raw.order_bundle
    b = replace(b, profile=replace(b.profile, cancel_latency_ns=2, amend_latency_ns=2))
    if other:
        second_book = replace(
            book_event(51, 1, levels=LEVELS),
            source_id=72,
            source_sequence=1,
            sequence=1,
            symbol=1,
        )
        cmds[0] = replace(holder, command=replace(holder.command, symbol=1))
        b = replace(
            b,
            instruments=(*b.instruments, replace(b.instruments[0], symbol=1)),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(
                b.liquidity_bundle, events=(events[0], second_book, *events[1:])
            ),
        )
    if peer:
        raw = replace(
            raw,
            accounts=(0, 1),
            opening_balances=(*raw.opening_balances, (1, 1, (2, 0, 0, 0, 0, 0, 0))),
        )
    return replace(raw, order_bundle=b)


def wallet(out, account, currency):
    row = balances(out).get((account, currency), (0,) * 7)
    assert min(row) >= 0 and not any(row[2:])
    return row[:2]


def settled(out, action, fee, partial):
    opening = 4 * (1 + fee) + 4
    retained = {"cancel": 0, "expire": 0, "shrink": 2, "reject": 4}[action] * (1 + fee)
    available = opening - retained - int(partial) * (1 + fee)
    expected = ([(12, 101, 1)] if partial else []) + [(12, 101, available - fee)]
    assert fills(out) == expected
    assert out.native.order_execution.report_fee_counts.tolist() == [fee] * len(
        expected
    )
    assert wallet(out, 0, 1) == (0, retained)
    cash = 20000 + 101 * sum(n for _, _, n in expected)
    assert wallet(out, 0, 0) == (cash, 0)
    assert out.nav == cash + retained * 100
    change = [r for r in reports(out) if r["order_id"] == 10 and r["report_kind"] != 1]
    assert len(change) == 1
    r = change[0]
    assert (
        r["report_kind"]
        == {"cancel": 7, "expire": 10, "shrink": 9, "reject": 2}[action]
    )
    assert (r["economic_at"], r["received_at"]) == (7, 12)
    if action == "reject":
        assert r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("partial", [False, True])
@pytest.mark.parametrize("pulse", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("cut", [4, 6, 7, 10])
def test_shared_base_is_spendable_on_effect_before_receipt(
    action, other, partial, pulse, fee, cut
):
    raw = scenario(action, other=other, partial=partial, pulse=pulse, fee=fee)
    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    for out in (warm, cold):
        settled(out, action, fee, partial)
    assert reports(warm) == reports(cold)
    assert balances(warm) == balances(cold)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("cut", [5, 6, 7, 8])
def test_reserve_release_does_not_post_a_fill_or_rewrite_the_sibling_hold(
    action, other, fee, cut
):
    out = _simulate(_audited(scenario(action, other=other, fee=fee), cut))
    held = 4 * (1 + fee)
    released = (
        0
        if cut < 7
        else {"cancel": held, "expire": held, "shrink": held // 2, "reject": 0}[action]
    )
    assert fills(out) == []
    assert wallet(out, 0, 1) == (released, held + 4 - released)
    assert wallet(out, 0, 0) == (20000, 0)
    assert out.nav == 20000 + 100 * (held + 4)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("demand", [3, 4, 5, 8])
def test_growth_alone_moves_a_sale_behind_an_independent_account(action, other, demand):
    out = run(scenario(action, other=other, peer=True, demand=demand, volume=3))
    winner = 14 if demand > 4 and action != "reject" else 12
    assert fills(out) == [(winner, 101, 2)]
    assert sum(sum(wallet(out, a, 1)) for a in (0, 1)) == 8
    assert sum(sum(wallet(out, a, 0)) for a in (0, 1)) == 20202
    assert out.nav == 21002


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("economic", [6, 7, 8])
def test_late_trade_uses_the_queue_revision_at_its_own_cutoff(action, other, economic):
    raw = scenario(action, other=other, late=economic)
    full = _audited(raw, 20)
    for out in (_simulate(full), restart(_audited(raw, 7), full)):
        # Growth replaces the entire slot. An earlier trade cannot reach
        # that revision. A failed amendment leaves the original slot live.
        if economic < 7 and action != "reject":
            assert fills(out) == []
            assert sum(wallet(out, 0, 1)) == 8
        else:
            settled(out, action, 0, False)


@pytest.mark.parametrize("temporary", ["fok", "ioc", "gtc", "none"])
@pytest.mark.parametrize("cut", [5, 7, 8, 9])
def test_persistent_and_instantaneous_holds_have_different_queue_effects(
    temporary, cut
):
    # First give 12 four additional lots, then queue peer 14 behind it.
    # A second working hold shrinks 12 until cancel. In contrast a failed
    # all-or-none attempt must leave the order of the two makers unchanged.
    peer = sale(14, 7, 2)
    cmds = [
        place(10, 2, lots=4, side=-1, price=102, post_only=True),
        sale(12, 3, 8),
        place(11, 5, action="cancel", order_id=10),
        replace(peer, command=replace(peer.command, account=1)),
    ]
    if temporary != "none":
        cmds.append(
            place(
                15,
                8,
                lots=4,
                side=-1,
                price={"fok": 99, "ioc": 100, "gtc": 102}[temporary],
                tif=temporary,
            )
        )
    if temporary == "gtc":
        cmds.append(place(16, 9, action="cancel", order_id=15))
    raw = charged(
        request(
            [
                book_event(1, 1, levels=LEVELS),
                book_event(2, 6, levels=LEVELS, previous=1),
                trade(3, 10, 1, 3),
            ],
            cmds,
        ),
        0,
        0,
        opening=8,
    )
    raw = replace(
        raw,
        accounts=(0, 1),
        opening_balances=(*raw.opening_balances, (1, 1, (2, 0, 0, 0, 0, 0, 0))),
    )
    full = _audited(raw, 20)
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        assert fills(out) == [(14 if temporary == "gtc" else 12, 101, 2)]
        assert out.nav == 21002


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("cut", [4, 6, 7, 9])
def test_only_the_unfilled_part_of_the_other_symbol_returns_to_the_wallet(
    action, fee, cut
):
    # The holder sells one of four lots first. A total amendment to two
    # now retains just one, while cancel or expiry releases all three.
    raw = scenario(action, other=True, fee=fee)
    b = raw.order_bundle
    depth = b.liquidity_bundle
    e1, e2, last = depth.events
    first = replace(
        trade(2, 4, 1, 2),
        event_id=52,
        source_id=72,
        trade_id=52,
        symbol=1,
        price_ticks=102,
    )
    raw = replace(
        raw,
        order_bundle=replace(
            b, liquidity_bundle=replace(depth, events=(e1, e2, first, last))
        ),
    )
    full = _audited(raw, 20)
    unit = 1 + fee
    reserved = {"cancel": 0, "expire": 0, "reject": 3, "shrink": 1}[action] * unit
    net = 4 + 3 * unit - reserved - fee
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        assert fills(out) == [(10, 102, 1), (12, 101, net)]
        assert wallet(out, 0, 1) == (0, reserved)
        assert wallet(out, 0, 0) == (20102 + 101 * net, 0)
        assert out.nav == 20102 + 101 * net + 100 * reserved
        assert out.native.order_execution.report_fee_counts.tolist() == [fee, fee]


@pytest.mark.parametrize("action", ["cancel", "expire", "shrink"])
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("cut", [6, 7, 9])
def test_same_tick_print_qualified_before_release_cannot_pay_for_the_new_slot(
    action, other, cut
):
    raw = scenario(action, other=other)
    b = raw.order_bundle
    depth = b.liquidity_bundle
    events = (*depth.events[:-1], trade(2, 7, 1, 16), trade(3, 9, 1, 16))
    raw = replace(
        raw, order_bundle=replace(b, liquidity_bundle=replace(depth, events=events))
    )
    full = _audited(raw, 20)
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        settled(out, action, 0, False)
        assert [r["economic_at"] for r in reports(out) if r["report_kind"] == 3] == [9]
