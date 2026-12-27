"""Cross-symbol fee changes while a resting spot bid is between revisions."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place
from tests.q12116.test_fee_tier_working_cash import crossing
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_sibling_fee_priority import ladder, passive, trade
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_working_spot_transfers import transfer


def scenario(
    *,
    budget=204,
    cash=600,
    threshold=201,
    peer=True,
    action=None,
    effect=10,
    events=(),
    prints=((9, 9, 3),),
    failed=False,
):
    raw = crossing("depth", 3, 1, threshold=threshold, delay=4, cash=cash)
    b = raw.order_bundle
    rows = [
        book_event(1, 1, levels=ladder()),
        replace(
            book_event(51, 1, levels=ladder()),
            symbol=1,
            source_id=72,
            source_sequence=1,
            sequence=1,
        ),
        trade(2, 5, 2),
    ]
    for seq, (economic, known, size) in enumerate(prints, 3):
        rows.append(replace(trade(seq, known, size), economic_at=economic))
    cmds = [passive(2, budget)]
    if peer:
        cmds.append(place(11, 3, price=100, lots=1, post_only=True))
    if action == "cancel":
        cmds.append(place(13, 6, action="cancel", order_id=10))
    elif action is not None:
        cmds.append(
            place(
                13,
                6,
                action="amend",
                order_id=10,
                revision_id=2,
                demand_unit="quote_fee_inclusive",
                demand_count=action,
                price_ticks=100,
            )
        )
    other = place(12, 8, price=101, lots=3 if failed else 1, tif="fok")
    cmds.append(replace(other, command=replace(other.command, symbol=1)))
    return replace(
        raw,
        accounts=(0, 1),
        currencies=(*raw.currencies, raw.currencies[-1]),
        fx=(*raw.fx, raw.fx[-1]),
        opening_balances=(*raw.opening_balances, (1, 0, (1000, 0, 0, 0, 0, 0, 0))),
        carry_bundle=CarryBundle(tuple(events)),
        order_bundle=replace(
            b,
            profile=replace(
                b.profile, cancel_latency_ns=effect - 6, amend_latency_ns=effect - 6
            ),
            instruments=(*b.instruments, replace(b.instruments[0], symbol=1, base=2)),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(rows)),
        ),
    )


def ledger(out, executions, *, cash=600, held=None, sent=0, incoming=0, credited=0):
    """Expected (order, fill time, lots, fee) from the tape, in execution order."""
    prices = {10: 100, 11: 100, 12: 101, 14: 100}
    assert fills(out) == [(i, prices[i], n) for i, _, n, _ in executions]
    matched = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(r["order_id"], r["economic_at"], r["received_at"]) for r in matched] == [
        (i, at, at + 4) for i, at, _, _ in executions
    ]
    paid = sum(n * prices[i] for i, _, n, _ in executions)
    fees = [cost for _, _, _, cost in executions]
    native = out.native.order_execution
    assert native.report_fee_counts.tolist() == fees
    assert native.fee_volume_counts.tolist() == [paid]
    held = held or {}
    reserved = sum(held.values())
    free = cash + credited - sent - paid - sum(fees) - reserved
    assert free >= 0
    wallets = balances(out)
    assert wallets[0, 0] == (free, reserved, 0, 0, 0, sent, 0)
    assert wallets[1, 0] == (1000 - incoming, 0, 0, 0, 0, incoming - credited, 0)
    total = 0
    for base in (1, 2):
        count = sum(n for i, _, n, _ in executions if (i == 12) == (base == 2))
        total += count
        assert wallets.get((0, base), (0,) * 7) == (count, 0, 0, 0, 0, 0, 0)
    assert out.nav == cash + 1000 - paid - sum(fees) + 100 * total
    by_token = {
        r["reservation_id"]: r["order_id"]
        for r in orders(out)
        if r["reservation_id"] is not None
    }
    rows = out.native.reservation_resources.reshape(-1, 3).tolist()
    assert len(rows) == len(by_token) == len(held)
    assert {(by_token[token], currency): n for token, currency, n in rows} == {
        (i, 0): n for i, n in held.items()
    }


OPEN = (10, 5, 1, 3)
CROSS = (12, 8, 1, 3)
PEER = (11, 9, 1, 1)
EDIT_PRINTS = ((9, 9, 1), (12, 12, 4))
NO_CASH = "INSUFFICIENT_NATIVE_CURRENCY"


def assert_edit(out, at, reason):
    (ack,) = [
        r for r in reports(out) if r["command_id"] == 13 and not r["fill_delta_lots"]
    ]
    assert (ack["economic_at"], ack["available_at"], ack["received_at"]) == (
        at,
        at,
        at + 4,
    )
    assert ack["reason"] == reason
    return ack


@pytest.mark.parametrize("cut", [5, 7, 8, 9, 12])
@pytest.mark.parametrize("threshold", [200, 201, 202, 301, 302])
@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("budget", [203, 204, 205])
def test_only_committed_volume_can_reactivate_the_partial_bid(
    cut, threshold, failed, budget
):
    # First fill cost 103. A sibling FOK either contributes exactly 101
    # or nothing. The peer itself can trigger the tier, but only after
    # its print closes, never by recycling the unused lots of that print.
    raw = scenario(
        budget=budget,
        threshold=threshold,
        failed=failed,
        prints=((9, 9, 5), (13, 13, 5)),
    )
    out = replay(raw, cut)
    seq = [OPEN] if failed else [OPEN, CROSS]
    before_peer = 100 if failed else 201
    low = before_peer >= threshold
    seq.append((11, 9, 1, 1 if low else 3))
    tradable = budget >= 204 and before_peer + 100 >= threshold
    if tradable:
        seq.append((10, 9 if low else 13, 1, 1))
    ledger(out, seq)
    assert orders(out)[0]["working"] == budget - 103 - 101 * tradable
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert reasons == (["FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"] if failed else [])


@pytest.mark.parametrize("cut", [7, 8, 9, 10, 13, 14])
@pytest.mark.parametrize("action", ["cancel", 204, 305, 505])
@pytest.mark.parametrize("economic,known", [(7, 9), (8, 8), (8, 9), (9, 9), (10, 10)])
def test_delayed_print_does_not_backdate_a_new_slot(cut, action, economic, known):
    raw = scenario(action=action, prints=((economic, known, 5), (13, 13, 5)))
    out = replay(raw, cut)
    # At t8 the print precedes the other symbol's taker sweep. A trade
    # qualified later must still respect the source clock of the print.
    if known == 8:
        seq = [OPEN, (11, 8, 1, 3), CROSS]
    else:
        seq = [OPEN, CROSS, (11, known, 1, 1)]
    completed = known == 9 and economic >= 8
    grew = action == 305 and not completed
    if completed:
        seq.append((10, 9, 1, 1))
    elif action != "cancel":
        seq.append((10, 10 if known == 10 and not grew else 13, 2 if grew else 1, 1))
    ledger(out, seq)
    reason = None
    if action != "cancel":
        if completed:
            reason = "ORDER_ALREADY_TERMINAL"
        elif action == 505:
            reason = NO_CASH
    ack = assert_edit(out, 10, reason)
    assert ack["terminal_unfilled_count"] == 101 * int(
        action == "cancel" and not completed
    )
    row = orders(out)[0]
    assert row["working"] == int(grew)
    assert row["revision_id"] == (2 if reason is None and action != "cancel" else 1)


@pytest.mark.parametrize("cut", [8, 9, 10, 11, 12])
@pytest.mark.parametrize("at", [9, 10, 11, 12, 13])
@pytest.mark.parametrize("amount", [191, 192])
@pytest.mark.parametrize("action", ["cancel", 204, 305, 505])
def test_transfer_and_amend_cannot_spend_the_same_cash(cut, at, amount, action):
    raw = scenario(
        action=action,
        events=(transfer(71, at, "request", (0, 1, 0, amount)),),
        prints=EDIT_PRINTS,
    )
    out = replay(raw, cut)
    # The peer's original hold of 103 is released for a cost of 101,
    # leaving 292. A transfer at the same tick as an edit goes first.
    required = {204: 101, 305: 202, 505: 402, "cancel": 0}[action]
    accepted = required <= 292 - amount * int(at <= 10)
    hold = required if accepted else 0
    sent = amount if at <= 10 or amount <= 292 - hold else 0
    if at == 13 and action != "cancel":
        sent = amount if amount <= 292 - (201 if hold == 202 else 101) else 0
    seq = [OPEN, CROSS, PEER]
    if cut == 10:
        early = amount if at <= 10 else 0
        ledger(
            _simulate(view(raw, 10)), seq, held={10: hold} if hold else {}, sent=early
        )
    can_buy = action != "cancel" and (at > 12 or 292 - sent >= 101)
    if can_buy:
        seq.append((10, 12, 2 if hold == 202 else 1, 1))
    ledger(out, seq, sent=sent)
    assert out.native.carry_rejected == int(not sent)
    assert_edit(out, 10, None if accepted else NO_CASH)
    row = orders(out)[0]
    assert row["working"] == int(hold == 202)
    assert row["terminal_remainder"] == (0 if can_buy else 101)


@pytest.mark.parametrize("cut", [7, 8, 10, 12, 14])
@pytest.mark.parametrize("at", [9, 10, 11, 12, 13])
@pytest.mark.parametrize("credit", [1, 101, 102])
def test_credit_has_separate_amend_and_execution_cutoffs(cut, at, credit):
    events = (
        transfer(71, 1, "request", (1, 0, 0, 102)),
        transfer(72, at, "credit", (71, credit)),
    )
    raw = scenario(cash=408, action=305, events=events, prints=EDIT_PRINTS)
    out = replay(raw, cut)
    # 100 free at t9. Buying two lots under a fresh revision requires
    # 202 held for separate fills. A single two-lot print costs 201.
    accepted = credit == 102 and at <= 10
    seq = [OPEN, CROSS, PEER]
    if at <= 12:
        seq.append((10, 12, 2 if accepted else 1, 1))
    ledger(out, seq, cash=408, incoming=102, credited=credit)
    assert_edit(out, 10, None if accepted else NO_CASH)
    assert orders(out)[0]["terminal_remainder"] == 101 * int(at > 12)


@pytest.mark.parametrize("cash", [509, 510, 511])
@pytest.mark.parametrize("cut", [5, 8, 9, 11, 15])
def test_rejected_grant_leaves_volume_for_the_next_funded_bid(cash, cut):
    raw = scenario(cash=cash, prints=((11, 11, 3),))
    b = raw.order_bundle
    late = place(14, 9, price=100, lots=1, post_only=True)
    raw = replace(
        raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, late))
    )
    out = replay(raw, cut)
    # Bid 11, one displayed lot and one more grant. Bid 14 has its
    # own locked 101. Bid 10 needs 101 free, even though it ranks first.
    funded = cash >= 510
    ledger(
        out,
        [OPEN, CROSS, (11, 11, 1, 1), (10 if funded else 14, 11, 1, 1)],
        cash=cash,
        held={14: 101} if funded else {},
    )
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert reasons == ([] if funded else [NO_CASH])


@pytest.mark.parametrize("cut", [6, 7, 8, 9, 10, 14])
@pytest.mark.parametrize("effect", [7, 8, 9, 10])
@pytest.mark.parametrize("action", ["cancel", 204, 305])
def test_amend_before_or_after_tier_change_without_a_peer(cut, effect, action):
    # At t8 the edit takes effect before the other market's sweep.
    # A new total of 204 leaves 101. It cannot buy one lot for 103.
    # A new total of 305 leaves 202, buying one lot before and two
    # after the switch. Rejoining still puts displayed size first.
    raw = scenario(
        peer=False,
        effect=effect,
        action=action,
        prints=((11, 11, 1), (12, 12, 2)),
    )
    out = replay(raw, cut)
    refused = action == 204 and effect <= 8
    assert_edit(out, effect, "QUANTITY_MINIMUM" if refused else None)
    seq = [OPEN, CROSS]
    if action != "cancel":
        seq.append((10, 12, 2 if action == 305 else 1, 1))
    ledger(out, seq)
    bid = orders(out)[0]
    assert bid["revision_id"] == (1 if refused or action == "cancel" else 2)
    assert bid["working"] == int(action == 305)
    assert bid["terminal_remainder"] == 101 * int(action == "cancel")
