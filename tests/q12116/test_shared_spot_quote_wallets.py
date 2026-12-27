"""Spot reductions sharing one base inventory across independent quote books."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_fee_inventory_rights import sale, trade
from .test_modeled_opportunity_eligibility import _quote
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import fee
from .test_spot_liability_frontier import fact, replay, view


def wallet(
    route="depth",
    edit="keep",
    debt=1,
    charge=0,
    *,
    loan=2,
    late=None,
    reverse=False,
    kind="accrue_payable",
    senior=6,
    junior=8,
    step=1,
    edit_at=7,
    debit_at=7,
):
    cmds = []
    for n, lots in enumerate((senior, junior)):
        row = sale(12 + n, 3 + n, lots, price=101 + 2 * n)
        cmds.append(
            replace(row, command=replace(row.command, symbol=n, post_only=True))
        )
    if edit == "cancel":
        cmds.append(place(14, edit_at, action="cancel", order_id=12))
    elif edit == "shrink":
        cmds.append(
            place(
                14,
                edit_at,
                action="amend",
                order_id=12,
                revision_id=2,
                demand_unit="lots",
                demand_count=3,
                price_ticks=101,
            )
        )
    schedule = [(0, 5, 2), (int(not reverse), 9, 10), (int(reverse), 11, 10)]
    events = []
    for n in (0, 1):
        e = book_event(n + 1, 1, levels=((1, 99, 1), (-1, 101 + n * 2, 1)))
        events.append(
            replace(e, source_id=71 + n, source_sequence=1, sequence=1, symbol=n)
        )
    seq = [1, 1]
    quotes = []
    for j, (n, at, size) in enumerate(schedule, 3):
        seq[n] += 1
        e = trade(seq[n], at, 1, size + int(seq[n] == 2))
        events.append(
            replace(
                e,
                event_id=j,
                source_id=71 + n,
                symbol=n,
                trade_id=j,
                price_ticks=101 + 2 * n,
                economic_at=late if at == 9 and late else at,
            )
        )
        quotes.append(
            replace(
                _quote(j + 30, at, age=0, role="maker", lots=size),
                side=-1,
                symbol=n,
                price_ticks=101 + 2 * n,
            )
        )
    raw = request(events[:1], cmds[:1], feedback_latency=4)
    b = raw.order_bundle
    instruments = []
    for n in (0, 1):
        charges = (fee(2 * n, charge * (n + 1)),) if charge else ()
        instruments.append(
            replace(
                b.instruments[0],
                symbol=n,
                quote=2 * n,
                maker_fees=charges,
                taker_fees=charges,
                quantity_quantum=str(step if n else 1),
            )
        )
    ops = ([fact(70, "borrow", loan, 0)] if loan else []) + (
        [fact(71, kind, debt, debit_at)] if debt else []
    )
    return replace(
        raw,
        currencies=(
            raw.currencies[0],
            replace(raw.currencies[1], principal_limit=50),
            raw.currencies[0],
        ),
        fx=(*raw.fx, raw.fx[0]),
        operations=tuple(ops),
        opening_balances=(
            *raw.opening_balances,
            (0, 1, (8, 0, 0, 0, 0, 0, 0)),
            (0, 2, (1000, 0, 0, 0, 0, 0, 0)),
        ),
        order_bundle=replace(
            b,
            instruments=tuple(instruments),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(events))
            if route == "depth"
            else None,
            opportunities=tuple(quotes) if route == "quote" else (),
        ),
    )


def assert_book(
    out, expected, loan, debt, charge, *, step=1, kind="accrue_payable", base_fee=0
):
    assert fills(out) == expected
    paid = debt if kind == "settled" else 0
    cash = [20000, 8 + loan - paid, 1000]
    fees = []
    for order, px, lots in expected:
        symbol = order - 12
        amount = lots * (step if symbol else 1)
        cash[1] -= amount
        cash[2 * symbol] += amount * px
        if base_fee and symbol:
            cash[1] -= base_fee
            fees.append(base_fee)
        elif charge:
            debit = charge * (symbol + 1)
            cash[2 * symbol] -= debit
            fees.append(debit)
    wallet_rows = balances(out)
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    assert wallet_rows[0, 0] == (cash[0], 0, 0, 0, 0, 0, 0)
    assert wallet_rows[0, 2] == (cash[2], 0, 0, 0, 0, 0, 0)
    available, reserved, locked, principal, interest, receivable, payable = wallet_rows[
        0, 1
    ]
    assert (available + reserved, locked, principal, interest, receivable, payable) == (
        cash[1],
        0,
        loan,
        debt * int(kind == "accrue_interest"),
        0,
        debt * int(kind == "accrue_payable"),
    )
    assert 0 <= reserved <= cash[1] - loan - debt + paid
    assert out.nav == cash[0] + cash[2] + 100 * (cash[1] - loan - debt + paid)
    assert all(r["received_at"] == r["economic_at"] + 4 for r in reports(out))


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("loan,debt", [(0, 0), (0, 1), (2, 0), (2, 1), (5, 1)])
@pytest.mark.parametrize("at", [4, 5, 7, 9])
def test_spendable_units_exclude_both_debt_and_other_book_holds(route, loan, debt, at):
    # Eight owned units. The first order pledges six, regardless of borrowed cash.
    raw = wallet(route, debt=debt, loan=loan, charge=1)
    now = _simulate(view(raw, at))
    first = [(12, 101, 2)] if at >= 5 else []
    second = [(13, 103, 2 - debt)] if at >= 9 else []
    due = debt if at >= 7 else 0
    assert_book(now, first + second, loan, due, 1)
    assert balances(now)[0, 1][0] == loan + due


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("edit,left", [("keep", 4), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("kind", ["accrue_payable", "accrue_interest"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [4, 5, 6, 7, 9, 11])
def test_effective_edit_meets_liability_at_one_clock(
    route, edit, left, kind, reverse, cut
):
    # A sells two. Its remaining claim survives until its effective revision.
    # With one unit due, exactly five more can sell across both markets.
    out = replay(wallet(route, edit, kind=kind, charge=1, reverse=reverse), cut)
    first = [(12, 101, left)] if left else []
    second = [(13, 103, 5 - left)]
    expected = [(12, 101, 2)] + (first + second if reverse else second + first)
    assert_book(out, expected, 2, 1, 1, kind=kind)
    assert balances(out)[0, 1][:2] == (3, 0)


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("step", [1, 2, 3])
@pytest.mark.parametrize("loan", [0, 2, 7])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_sibling_lot_grid_cannot_round_into_pledged_inventory(
    route, step, loan, reverse, cut
):
    # Keep two on A after its partial. The remaining three on B
    # are rounded down to B's own lot size, leaving any odd unit idle.
    out = replay(
        wallet(route, senior=4, step=step, loan=loan, charge=1, reverse=reverse), cut
    )
    last = [(13, 103, 3 // step), (12, 101, 2)]
    assert_book(
        out, [(12, 101, 2)] + (last[::-1] if reverse else last), loan, 1, 1, step=step
    )


@pytest.mark.parametrize("edit", ["cancel", "shrink"])
@pytest.mark.parametrize("loan", [0, 2, 7])
@pytest.mark.parametrize("late", [6, 8])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_old_print_cannot_spend_a_new_release_across_books(edit, loan, late, cut):
    left = int(edit == "shrink")
    out = replay(wallet(edit=edit, loan=loan, late=late), cut)
    expected = [(12, 101, 2)]
    if late == 8:
        expected.append((13, 103, 5 - left))
    if left:
        expected.append((12, 101, 1))
    assert_book(out, expected, loan, 1, 0)


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("edit,senior", [("keep", 2), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("when", [6, 7, 8])
@pytest.mark.parametrize("cut", [5, 7, 8, 9])
def test_base_fee_has_to_fit_beside_prior_hold(route, edit, senior, when, cut):
    # B is charged one unit of base once for the aggregate fill.
    # At the grant it can spend five units minus A's protected remainder.
    raw = wallet(route, edit, senior=4, edit_at=when)
    b = raw.order_bundle
    a, second = b.instruments
    charges = (fee(1, 1),)
    second = replace(second, maker_fees=charges, taker_fees=charges)
    raw = replace(raw, order_bundle=replace(b, instruments=(a, second)))
    out = replay(raw, cut)
    expected = [(12, 101, 2), (13, 103, 4 - senior)]
    if senior:
        expected.append((12, 101, senior))
    assert_book(out, expected, 2, 1, 0, base_fee=1)


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("loan", [1, 2, 7])
@pytest.mark.parametrize("cut", [4, 6, 7, 8, 10])
def test_payment_between_partial_and_next_book_cannot_spend_peer_hold(route, loan, cut):
    raw = wallet(route, loan=loan)
    raw = replace(raw, operations=(*raw.operations, fact(72, "settle_payable", 1, 8)))
    out = replay(raw, cut)
    assert_book(
        out, [(12, 101, 2), (13, 103, 1), (12, 101, 4)], loan, 1, 0, kind="settled"
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("cut", [5, 7, 9, 11])
@pytest.mark.parametrize("rate", [0.5, 1.0, 2.0])
def test_fixed_seller_and_reduction_keep_separate_quote_assets(route, cut, rate):
    # One explicit fixed sale, one reduce-only. At t7, four units
    # still belong to the fixed sale and one unit backs the reduction.
    raw = wallet(route, charge=1)
    b = raw.order_bundle
    fixed, reduced = b.scheduled_commands
    first = replace(fixed, command=replace(fixed.command, reduce_only=False))
    raw = replace(
        raw,
        fx=(*raw.fx[:2], replace(raw.fx[2], value=rate)),
        order_bundle=replace(b, scheduled_commands=(first, reduced)),
    )
    snapshot = _simulate(view(raw, 7))
    assert balances(snapshot)[0, 1][:2] == (3, 5)
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (13, 103, 1), (12, 101, 4)]
    assert out.native.order_execution.report_fee_counts.tolist() == [1, 2, 1]
    rows = balances(out)
    assert rows[0, 0] == (20604, 0, 0, 0, 0, 0, 0)
    assert rows[0, 2] == (1101, 0, 0, 0, 0, 0, 0)
    assert rows[0, 1] == (3, 0, 0, 2, 0, 0, 1)
    assert out.nav == 20604 + 1101 * rate
