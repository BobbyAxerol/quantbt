"""Reconstruct maker backing before and after liabilities change on the same wallet."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills

from .test_depth_definition_epoch import _audited
from .test_fee_inventory_rights import sale
from .test_modeled_opportunity_eligibility import _audited as audit_quote
from .test_native_maintenance_price_grid import _simulate
from .test_physical_action_durable_receipts import _advance
from .test_spot_fee_debt_frontier import maker


def fact(i, kind, n, at, *, known=None):
    return FinancialOperation(
        i, i, kind, (0, 1, n), at, known if known is not None else at
    )


def tape(*ops, route="depth", step=1, fee=0, owned=8, following=12, peer=None):
    raw = maker(
        owned,
        12,
        [(5, 2), (10, following)],
        route=route,
        step=step,
        charge=fee,
        liability=None,
    )
    if peer is not None:
        b = raw.order_bundle
        other = sale(14, 4, 2)
        other = replace(other, command=replace(other.command, account=peer))
        raw = replace(
            raw,
            order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, other)),
        )
        if peer == 1:
            raw = replace(
                raw,
                accounts=(0, 1),
                opening_balances=(*raw.opening_balances, (1, 1, (2, 0, 0, 0, 0, 0, 0))),
            )
    return replace(
        raw,
        currencies=(raw.currencies[0], replace(raw.currencies[1], principal_limit=50)),
        operations=(fact(70, "borrow", 2, 0), *ops),
    )


def view(raw, at):
    audit = _audited if raw.order_bundle.liquidity_bundle else audit_quote
    request = audit(
        replace(
            raw, operations=tuple(o for o in raw.operations if o.available_at <= at)
        ),
        at,
    )

    if raw.carry_bundle:
        events = tuple(row for row in raw.carry_bundle.events if row.available_at <= at)
        return replace(
            request,
            financial=replace(request.financial, carry_bundle=CarryBundle(events)),
        )
    return request


def replay(raw, cut):
    full = view(raw, 20)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as session:
        _advance(session)
        warm = session.result(finalize=True)
    prefix = view(raw, cut)
    clocks = tuple(
        FinancialInputClockV2(
            operation_id=o.operation_id,
            source_id=9000 + o.operation_id,
            source_sequence=0,
        )
        for o in raw.operations
        if o.available_at > cut
    )
    schema = "qbt.spot.liabilities.v1"
    with NativeFinancialStreamSessionV2(prefix) as stream:
        _advance(stream)
        packet = stream.checkpoint(caller_schema=schema, caller_state=b"spot")
    restored, marker = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    assert marker == b"spot"
    with restored:
        restored.append(full, expected_generation=0, financial_clocks=clocks)
        _advance(restored)
        cold = restored.result(finalize=True)
    assert balances(batch) == balances(warm) == balances(cold)
    assert reports(batch) == reports(warm) == reports(cold)
    assert orders(warm) == orders(cold)
    assert batch.nav == warm.nav == cold.nav
    for key in ("report_fee_counts", "order_times", "order_times_valid"):
        assert (
            getattr(batch.native.order_execution, key).tolist()
            == getattr(cold.native.order_execution, key).tolist()
        )
    return cold


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize(
    "liability,payment",
    [("accrue_interest", "pay_interest"), ("accrue_payable", "settle_payable")],
)
@pytest.mark.parametrize("paid", [0, 1, 3])
@pytest.mark.parametrize("known", [6, 7])
@pytest.mark.parametrize("cut", [5, 6, 7, 8, 10])
def test_partial_sale_leaves_room_to_service_debt(
    route, liability, payment, paid, known, cut
):
    ops = [fact(71, liability, 3, known)]
    if paid:
        ops.append(fact(72, payment, paid, 8))
    raw = tape(*ops, route=route)
    # This snapshot is independent of the later print and its grant.
    mid = _simulate(view(raw, cut))
    due = 3 * int(cut >= known)
    spent = paid * int(cut >= 8)
    sold = 2 + 3 * int(cut >= 10)
    hold = 8 - sold - due
    assert fills(mid) == [(12, 101, 2)] + [(12, 101, 3)] * (cut >= 10)
    assert balances(mid)[0, 1][:2] == (10 - sold - spent - hold, hold)
    assert mid.nav == 20000 + 101 * sold + 100 * hold
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 3)]
    assert balances(out)[0, 1] == (
        5 - paid,
        0,
        0,
        2,
        (3 - paid) * int(payment == "pay_interest"),
        0,
        (3 - paid) * int(payment == "settle_payable"),
    )
    assert balances(out)[0, 0][0] == 20505
    assert out.nav == 20505


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("n", [1, 2, 3, 6, 7, 11, 12, 13])
@pytest.mark.parametrize("cut", [5, 6, 8, 10])
def test_split_fee_reserve_and_actual_fee_use_distinct_lot_bounds(route, n, cut):
    raw = tape(
        fact(71, "accrue_interest", n, 6),
        fact(72, "pay_interest", n, 8),
        route=route,
        step=10,
        fee=1,
        owned=88,
    )
    # Two sold lots cost 20 + 1. Each reserved lot may incur a separate fee.
    free = 67 - n
    hold = free // 11 * 11
    assert balances(_simulate(view(raw, 6)))[0, 1][:2] == (69 - hold, hold)
    out = replay(raw, cut)
    grant = (free - 1) // 10
    assert fills(out) == [(12, 101, 2), (12, 101, grant)]
    assert out.native.order_execution.report_fee_counts.tolist() == [1, 1]
    assert balances(out)[0, 1] == (2 + free - 10 * grant - 1, 0, 0, 2, 0, 0, 0)
    assert out.nav == 20000 + 1010 * (2 + grant) + 100 * (free - 10 * grant - 1)


@pytest.mark.parametrize("kind", ["repay", "pay_interest", "settle_payable"])
@pytest.mark.parametrize("quantity", [1, 2])
@pytest.mark.parametrize("cut", [5, 6, 8, 10])
def test_payment_reduces_cash_and_debt_together_without_losing_priority(
    kind, quantity, cut
):
    ops = (
        []
        if kind == "repay"
        else [
            fact(
                71,
                "accrue_interest" if kind == "pay_interest" else "accrue_payable",
                2,
                6,
            )
        ]
    )
    raw = tape(*ops, fact(72, kind, quantity, 8), peer=1, following=1)
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 1)]
    assert balances(out)[0, 1][:2] == (
        2 + 2 * int(kind != "repay") - quantity,
        5 - 2 * int(kind != "repay"),
    )
    assert out.nav == 21003 - 200 * int(kind != "repay")


def adjustment(original, new, known=8):
    return FinancialOperation(
        72,
        original.source_event_id,
        "correction",
        (original.operation_id,),
        known,
        known,
        revision=1,
        replacement=replace(
            original, revision=1, payload=(0, 1, new), available_at=known
        ),
    )


@pytest.mark.parametrize("original,revised", [(3, 1), (1, 3), (2, 2)])
@pytest.mark.parametrize("vol", [1, 2, 3, 4, 12])
@pytest.mark.parametrize("cut", [5, 6, 7, 8, 10])
def test_revised_payable_resizes_only_at_publication(original, revised, vol, cut):
    debt = fact(71, "accrue_payable", original, 6)
    raw = tape(debt, adjustment(debt, revised), peer=1, following=vol)
    out = replay(raw, cut)
    # A growth goes behind account 1 and one externally displayed lot.
    # A shrink or unchanged size keeps the slot already at the front.
    if revised < original:
        b = min(vol, 2)
        a = min(6 - revised, max(0, vol - 3))
        tail = [(14, 101, b)] + [(12, 101, a)] * bool(a)
    else:
        a = min(vol, 6 - revised)
        b = min(vol - a, 2)
        tail = [(12, 101, a)] + [(14, 101, b)] * bool(b)
    assert fills(out) == [(12, 101, 2), *tail]
    assert sum(balances(out)[0, 1][:2]) == 8 - a
    assert balances(out)[0, 1][-1] == revised
    assert balances(out)[0, 0][0] == 20000 + 101 * (2 + a)
    assert sum(balances(out).get((1, 1), (0, 0))[:2]) == 2 - b
    assert out.nav == 21002 - 100 * revised + a + b


@pytest.mark.parametrize(
    "change", ["currency", "source", "revision", "overpaid", "history"]
)
def test_invalid_payable_revision_never_changes_the_posted_sale(change):
    debt = fact(71, "accrue_payable", 1, 1 if change == "history" else 6)
    adj = adjustment(debt, 7 if change == "history" else 1)
    if change == "currency":
        adj = replace(adj, replacement=replace(adj.replacement, payload=(0, 0, 1)))
    elif change == "source":
        adj = replace(adj, replacement=replace(adj.replacement, source_event_id=77))
    elif change == "revision":
        adj = replace(adj, replacement=replace(adj.replacement, revision=2))
    ops = [debt]
    if change == "overpaid":
        debt = replace(debt, payload=(0, 1, 2))
        ops = [debt, fact(74, "settle_payable", 2, 7)]
    with pytest.raises(ValueError) as error:
        _simulate(view(tape(*ops, adj), 20))
    partial = error.value.quantbt_financial_partial
    prefix = _simulate(view(tape(*ops), 7)).native
    assert partial.balance_keys.tolist() == prefix.balance_keys.tolist()
    assert partial.balance_counts.tolist() == prefix.balance_counts.tolist()
    assert partial.order_execution.original_fill_count == 1
    assert partial.last_committed_operation == prefix.last_committed_operation


@pytest.mark.parametrize("account", [0, 1])
@pytest.mark.parametrize("amount", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("cut", [5, 6, 8, 10])
def test_senior_order_keeps_backing_without_pledging_it_twice(account, amount, cut):
    raw = tape(
        fact(71, "accrue_payable", amount, 6),
        fact(72, "settle_payable", amount, 8),
        peer=account,
    )
    b = raw.order_bundle
    first, second = b.scheduled_commands
    first = replace(first, command=replace(first.command, demand_count=4))
    if account == 0:
        second = replace(second, command=replace(second.command, demand_count=4))
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, second)))
    mid = _simulate(view(raw, 8))
    senior = min(2, 6 - amount)
    junior = 2 if account == 1 else 6 - amount - senior
    assert balances(mid)[0, 1][1] == senior + (junior if account == 0 else 0)
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, senior)] + [(14, 101, junior)] * bool(
        junior
    )
    assert sum(balances(out)[0, 1][:2]) == 8 - amount - senior - junior * int(
        account == 0
    )
    assert out.nav == 20802 + 200 * account - amount * 100 + senior + junior


@pytest.mark.parametrize("partial", [0, 1])
@pytest.mark.parametrize("interest_first", [0, 1])
@pytest.mark.parametrize("cut", [5, 7, 8, 10])
def test_derived_accrual_and_repayment_share_one_event(partial, interest_first, cut):
    # One exact synthetic period from t1 to t8 accrues 2 * 1.5 = 3.
    terms = CarryEvent(
        1001,
        "borrow_terms",
        (0, 1, 7, 0, 50, 0, 100),
        1,
        1,
        9,
        1,
        rate="1.5",
        received_at=5,
    )
    payment = CarryEvent(
        1002, "repay", (0, 1, 5, interest_first, partial), 8, 8, 9, 2, received_at=12
    )
    raw = replace(tape(), carry_bundle=CarryBundle((terms, payment)))
    mid = _simulate(view(raw, 8))
    assert balances(mid)[0, 1] == (0, 3, 0, 0, 0, 0, 0)
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 3)]
    assert out.nav == 20505


@pytest.mark.parametrize("economic", [6, 7, 9])
@pytest.mark.parametrize("cut", [6, 7, 8, 10])
def test_newly_available_inventory_cannot_reuse_older_print(economic, cut):
    debt = fact(71, "accrue_payable", 3, 6)
    raw = tape(debt, adjustment(debt, 1), peer=1)
    b = raw.order_bundle
    book = b.liquidity_bundle
    last = replace(book.events[-1], economic_at=economic)
    raw = replace(
        raw,
        order_bundle=replace(
            b, liquidity_bundle=replace(book, events=(*book.events[:-1], last))
        ),
    )
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (14, 101, 2)] + [(12, 101, 5)] * (economic > 8)


def test_raw_accrual_cannot_backdate_the_order_clock():
    raw = tape(fact(71, "accrue_interest", 3, 6, known=7))
    with pytest.raises(ValueError, match="local economic clock"):
        _simulate(view(raw, 20))


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("cut", [5, 6, 8, 9, 10])
@pytest.mark.parametrize("amount", [1, 3, 6])
def test_expiry_releases_only_the_remaining_token(route, cut, amount):
    raw = tape(
        fact(71, "accrue_payable", amount, 6),
        fact(72, "settle_payable", amount, 8),
        route=route,
    )
    b = raw.order_bundle
    (cmd,) = b.scheduled_commands
    cmd = replace(cmd, command=replace(cmd.command, tif="gtd", expires_at=9))
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(cmd,)))
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2)]
    assert orders(out)[0]["working"] == 0
    assert balances(out)[0, 1] == (8 - amount, 0, 0, 2, 0, 0, 0)
    assert out.nav == 20802 - 100 * amount


@pytest.mark.parametrize("cut", [5, 6, 7, 8, 9, 10])
@pytest.mark.parametrize("vol", [1, 12])
def test_second_revision_reduces_the_rejoined_slot_without_restoring_old_rank(cut, vol):
    debt = fact(71, "accrue_payable", 3, 6)
    grow = adjustment(debt, 1)
    shrink = replace(
        grow,
        operation_id=73,
        revision=2,
        economic_at=9,
        available_at=9,
        replacement=replace(debt, payload=(0, 1, 2), revision=2, available_at=9),
    )
    out = replay(tape(debt, grow, shrink, peer=1, following=vol), cut)
    assert fills(out) == [(12, 101, 2), (14, 101, min(2, vol))] + [(12, 101, 4)] * (
        vol == 12
    )
    assert balances(out)[0, 1][-1] == 2
    assert out.nav == 20802 + min(2, vol) + 4 * (vol == 12)
