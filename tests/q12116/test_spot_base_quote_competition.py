"""One wallet supplies a spot sale and pays the quote leg of another market."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialInstrument, FinancialOperation
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_fee_inventory_rights import sale, trade
from .test_modeled_immediate_match_frontier import _event
from .test_modeled_opportunity_eligibility import _quote
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import fee
from .test_spot_liability_frontier import fact, replay, view


def market(
    route="depth",
    credit="none",
    edit="keep",
    *,
    charge=0,
    loan=0,
    late=None,
    at=7,
    opening=12,
    sell=18,
    partial=1,
    sold_first=False,
):
    # USDT, BTC, ETH. The ETH bid reserves BTC before the BTC ask rests.
    bid = place(10, 2, lots=3, price=2, post_only=True)
    ask = sale(11, 3, sell)
    commands = [replace(bid, command=replace(bid.command, symbol=1)), ask]
    if edit == "cancel":
        commands.append(place(12, 7, action="cancel", order_id=10))
    if edit == "shrink":
        commands.append(
            place(
                12,
                7,
                action="amend",
                order_id=10,
                revision_id=2,
                demand_unit="lots",
                demand_count=2,
                price_ticks=2,
            )
        )
    books = [
        book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1))),
        replace(
            book_event(2, 1, levels=((1, 2, 1), (-1, 3, 1))),
            symbol=1,
            sequence=1,
            source_sequence=1,
            source_id=72,
        ),
    ]
    signals = []
    sequence = [1, 1]
    steps = [(1, 5, partial), (0, 9, 30), (1, 11, 3)]
    if sold_first:
        steps = [(0, 5, 1), (1, 6, partial), (0, 9, 30), (1, 11, 3)]
    for i, (symbol, time, size) in enumerate(steps, 3):
        side = 1 if symbol else -1
        price = 2 if symbol else 101
        sequence[symbol] += 1
        seq = sequence[symbol]
        message = trade(seq, time, -side, size + int(seq == 2))
        books.append(
            replace(
                message,
                event_id=i,
                trade_id=i,
                source_id=71 + symbol,
                symbol=symbol,
                price_ticks=price,
                economic_at=late if late and time == 9 else time,
            )
        )
        signals.append(
            replace(
                _quote(30 + i, time, age=0, role="maker", lots=size),
                side=side,
                price_ticks=price,
                symbol=symbol,
            )
        )
    raw = request(books[:1], (ask,), feedback_latency=4)
    b = raw.order_bundle
    ask_rule = b.instruments[0]
    cost = (fee(1, charge),) if charge else ()
    bid_rule = replace(
        ask_rule, symbol=1, base=2, quote=1, maker_fees=cost, taker_fees=cost
    )
    ops = [fact(70, "borrow", loan, 0)] if loan else []
    if credit in ("claim", "paid"):
        ops.append(fact(71, "accrue_receivable", 3, 4))
        if credit == "paid":
            ops.append(fact(72, "settle_receivable", 3, at))
    raw = replace(
        raw,
        currencies=(
            raw.currencies[0],
            replace(raw.currencies[1], principal_limit=50),
            raw.currencies[0],
        ),
        fx=(*raw.fx, replace(raw.fx[1], value=200.0)),
        opening_balances=(
            *raw.opening_balances,
            (0, 1, (opening, 0, 0, 0, 0, 0, 0)),
            (0, 2, (10, 0, 0, 0, 0, 0, 0)),
        ),
        operations=tuple(ops),
        order_bundle=replace(
            b,
            instruments=(ask_rule, bid_rule),
            scheduled_commands=tuple(commands),
            opportunities=tuple(signals) if route == "quote" else (),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(books))
            if route == "depth"
            else None,
        ),
    )
    if credit in ("fund", "debit", "correct"):
        events = [
            _event(501, 4, "funding_entitlement", (0, 0, 1), reference="100"),
            _event(
                502,
                at,
                "funding_payment",
                (501,),
                rate="0.03" if credit == "debit" else "-0.03",
                received=at + 5,
                causes=(501,),
            ),
        ]
        if credit == "correct":
            events.append(
                replace(
                    _event(
                        503,
                        8,
                        "funding_correction",
                        (502,),
                        rate="-0.04",
                        received=14,
                        causes=(502,),
                    ),
                    revision=1,
                )
            )
        raw = replace(
            raw,
            carry_bundle=CarryBundle(tuple(events)),
            instruments=(FinancialInstrument(1, "1"),),
            marks=(raw.fx[1],),
            opening_positions=((0, 0, 1, 100.0, 0),),
        )
    return raw


def check_wallet(
    out,
    *,
    edit,
    charge,
    credit,
    loan,
    delta,
    sale_count,
    pre_sale=False,
    payment_time=7,
    opening=12,
):
    remaining = {"keep": 2, "shrink": 1, "cancel": 0}[edit]
    sales = [(11, 101, 1)] if pre_sale else []
    expected = sales + [(10, 2, 1)]
    if sale_count:
        expected.append((11, 101, sale_count))
    if remaining:
        expected.append((10, 2, remaining))
    assert fills(out) == expected
    # One fee for the partial, one for any later fill. Reserve used the
    # stricter per-lot bound and the remainder is released at execution.
    fees = [charge] * (1 + int(bool(remaining))) if charge else []
    sold = sale_count + int(pre_sale)
    bought = 1 + remaining
    pending = 3 if credit == "claim" else 0
    cash = 20000 + sold * 101
    btc = opening + loan + delta - sold - 2 * bought - sum(fees)
    eth = 10 + bought
    rows = balances(out)
    assert rows[0, 0] == (cash, 0, 0, 0, 0, 0, 0)
    assert rows[0, 2] == (eth, 0, 0, 0, 0, 0, 0)
    available, held, *rest = rows[0, 1]
    assert available + held == btc
    assert 0 <= held <= btc - loan
    assert rest == [0, loan, 0, pending, 0]
    assert out.nav == cash + 100 * (btc - loan + pending) + 200 * eth
    native = out.native.order_execution
    assert native.report_fee_counts.tolist() == fees
    assert all(row["received_at"] == row["available_at"] + 4 for row in reports(out))
    if credit in ("fund", "correct", "debit"):
        posts = out.native.financial_audit_page_v1("account.operations", 0, 64, 4096)[
            "rows"
        ]
        booked = [
            (op["economic_at"], op["available_at"], op["count"])
            for op in posts
            if op.get("channel") == "Funding"
        ]
        bills = [(payment_time, payment_time, -3 if credit == "debit" else 3)]
        if credit == "correct":
            bills.append((8, 8, 1))
        assert booked == bills
        times = native.account_report_times.reshape(-1, 3).tolist()
        assert times.count([payment_time, payment_time, payment_time + 5]) == 1
        if credit == "correct":
            assert times.count([8, 8, 14]) == 1


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize(
    "credit,delta",
    [
        ("none", 0),
        ("claim", 0),
        ("paid", 3),
        ("fund", 3),
        ("correct", 4),
        ("debit", -3),
    ],
)
@pytest.mark.parametrize("edit,leaves", [("keep", 2), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("charge", [0, 1])
@pytest.mark.parametrize("cut", [4, 6, 8, 10])
def test_two_sides_of_the_wallet(route, credit, delta, edit, leaves, charge, cut):
    raw = market(route, credit, edit, charge=charge)
    seller = 12 + delta - (1 + leaves) * (2 + charge)
    check_wallet(
        replay(raw, cut),
        edit=edit,
        charge=charge,
        credit=credit,
        loan=0,
        delta=delta,
        sale_count=seller,
    )


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("loan", [0, 1, 4])
@pytest.mark.parametrize("charge", [0, 1])
@pytest.mark.parametrize("cut", [5, 7, 8, 11])
def test_funding_debit_trims_only_the_reduction(route, loan, charge, cut):
    raw = market(route, "debit", charge=charge, loan=loan)
    prefix = _simulate(view(raw, 7))
    # The remaining ETH order owns two lots, plus a fee per lot.
    assert balances(prefix)[0, 1][:2] == (loan, 12 - (2 + charge) - 3)
    check_wallet(
        replay(raw, cut),
        edit="keep",
        charge=charge,
        credit="debit",
        loan=loan,
        delta=-3,
        sale_count=3 - 3 * charge,
    )


@pytest.mark.parametrize("credit", ["fund", "paid"])
@pytest.mark.parametrize("late", [6, 8])
@pytest.mark.parametrize("sold_first", [False, True])
@pytest.mark.parametrize("cut", [5, 7, 9, 12])
def test_newly_funded_slot_needs_a_fresh_print(credit, late, sold_first, cut):
    raw = market(credit=credit, late=late, sold_first=sold_first)
    # A larger slot rejoins at t7. No part of a print from t6 is available.
    check_wallet(
        replay(raw, cut),
        edit="keep",
        charge=0,
        credit=credit,
        loan=0,
        delta=3,
        pre_sale=sold_first,
        sale_count=9 - int(sold_first) if late == 8 else 0,
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("credit", ["paid", "fund"])
@pytest.mark.parametrize("cut", [5, 7, 9, 11])
def test_later_cash_does_not_fund_an_earlier_match(route, credit, cut):
    raw = market(route, credit, at=13)
    check_wallet(
        replay(raw, cut),
        edit="keep",
        charge=0,
        credit=credit,
        loan=0,
        delta=3,
        sale_count=6,
        payment_time=13,
    )


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("credit,sign", [("fund", 3), ("debit", -3)])
@pytest.mark.parametrize("cost", [1, 3])
@pytest.mark.parametrize("cut", [6, 7, 10])
def test_funding_and_its_fee_move_only_net_capacity(route, credit, sign, cost, cut):
    raw = market(route, credit)
    fixing, pay = raw.carry_bundle.events
    raw = replace(
        raw, carry_bundle=CarryBundle((fixing, replace(pay, fees=((1, cost, 1001),))))
    )
    check_wallet(
        replay(raw, cut),
        edit="keep",
        charge=0,
        credit=credit,
        loan=0,
        delta=sign - cost,
        sale_count=6 + sign - cost,
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
def test_funding_cannot_take_an_ordinary_bids_principal(route):
    raw = market(route, "debit", opening=8)
    before = _simulate(view(raw, 6)).native
    with pytest.raises(ValueError, match="InsufficientSpendable") as error:
        _simulate(view(raw, 20))
    partial = error.value.quantbt_financial_partial
    assert partial.balance_keys.tolist() == before.balance_keys.tolist()
    assert partial.balance_counts.tolist() == before.balance_counts.tolist()
    assert partial.order_execution.original_fill_count == 1
    assert (
        partial.financial_audit_page_v1("account.terminal_reservations", 0, 32, 4096)[
            "rows"
        ]
        == before.financial_audit_page_v1("account.terminal_reservations", 0, 32, 4096)[
            "rows"
        ]
    )


@pytest.mark.parametrize("route,volume", [("quote", 3), ("depth", 3), ("depth", 4)])
@pytest.mark.parametrize("credit", ["claim", "paid", "fund"])
@pytest.mark.parametrize("arrival", [6, 8])
def test_bid_cannot_spend_future_settlement(route, volume, credit, arrival):
    raw = market(route, credit, opening=8, sell=4)
    bundle = raw.order_bundle
    if route == "depth":
        book = bundle.liquidity_bundle
        last = replace(book.events[-1], lots=volume)
        bundle = replace(
            bundle, liquidity_bundle=replace(book, events=(*book.events[:-1], last))
        )
    bid, ask = bundle.scheduled_commands
    bid = replace(bid, economic_at=arrival, available_at=arrival, received_at=arrival)
    raw = replace(raw, order_bundle=replace(bundle, scheduled_commands=(ask, bid)))
    out = replay(raw, 7)
    # A new arrival joins behind the displayed lot. Earlier prints
    # cannot clear its queue ahead. A maker opportunity is already net.
    admitted = arrival == 8 and credit != "claim"
    bought = volume - int(route == "depth") if admitted else 0
    held = (3 - bought) * 2 if admitted else 0
    assert fills(out) == [(11, 101, 4)] + ([(10, 2, bought)] if bought else [])
    wallet = balances(out)
    pending = 3 if credit == "claim" else 0
    assert wallet[0, 1] == (7 - pending - 2 * bought - held, held, 0, 0, 0, pending, 0)
    assert wallet[0, 2][0] == 10 + bought
    assert out.nav == 23104


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("cut", [6, 7, 10])
@pytest.mark.parametrize("fees", [((1, 2, 1001),), ((1, 1, 1001), (1, 1, 1002))])
def test_zero_payment_with_fee_still_displaces_sale(route, cut, fees):
    raw = market(route, "fund")
    fixing, pay = raw.carry_bundle.events
    pay = replace(pay, rate="0", fees=fees)
    raw = replace(raw, carry_bundle=CarryBundle((fixing, pay)))
    out = replay(raw, cut)
    assert fills(out) == [(10, 2, 1), (11, 101, 4), (10, 2, 2)]
    assert balances(out)[0, 1] == (0,) * 7
    assert out.nav == 23004


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("at", [6, 8])
def test_correlation_alone_cannot_reclassify_an_external_fee(route, at):
    # A caller's grouping ID can coincide with a past or future bill.
    # It never grants the right to displace another order's hold.
    raw = market(route, "fund")
    for correlation in (0, 502):
        op = FinancialOperation(
            90, 90, "fee", (0,), at, at, fees=((1, 4, 990),), correlation_id=correlation
        )
        with pytest.raises(ValueError, match="InsufficientSpendable"):
            _simulate(view(replace(raw, operations=(op,)), 20))
