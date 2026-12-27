"""A maker sale funds a different symbol in one native spot account."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import charged, sale, trade
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_order_funding_collisions import restart


def _other(row):
    return replace(row, command=replace(row.command, symbol=1))


def _rotation(at, style, split, depth, extra, maker_fee, *, decisions=()):
    # Wallet starts with five A. One displayed ask is ahead of us at 101.
    first = book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1)))
    other = replace(
        book_event(51, 1, levels=((1, 98, 1), (-1, 100, depth))),
        symbol=1,
        source_id=72,
        source_sequence=1,
        sequence=1,
    )
    prints = (trade(2, 5, 1, 2), trade(3, 5, 1, 1)) if split else (trade(2, 5, 1, 3),)
    raw = charged(
        request(
            [first],
            [sale(10, 2, 5, reduce=False)],
            balances=99 + extra,
            feedback_latency=4,
            decisions=decisions,
        ),
        0,
        maker_fee,
        opening=5,
    )
    b = raw.order_bundle
    charge = (fee(0, 1),)
    alt = replace(
        b.instruments[0], symbol=1, base=2, maker_fees=charge, taker_fees=charge
    )
    commands = (
        *b.scheduled_commands,
        _other(place(11, 3, price=98, post_only=True, lots=1)),
        _other(place(20, at, price=100, tif=style, lots=2)),
        place(21, 8, action="cancel", order_id=11),
        _other(place(30, 10, price=100, tif="ioc", lots=1)),
    )
    return replace(
        raw,
        currencies=(*raw.currencies, raw.currencies[-1]),
        fx=(*raw.fx, raw.fx[-1]),
        order_bundle=replace(
            b,
            instruments=(*b.instruments, alt),
            scheduled_commands=commands,
            liquidity_bundle=replace(
                b.liquidity_bundle, events=(first, other, *prints)
            ),
        ),
    )


class _Observed:
    def __init__(self):
        self.wallet = {}

    def on_order_event(self, context):
        self.wallet[context.received_at] = tuple(
            context.known_balance_count(0, ccy, bucket)
            for ccy in range(3)
            for bucket in (0, 1)
        )


def _check(out, observed, at, style, split, depth, extra, maker_fee):
    sizes = (1, 1) if split else (2,)
    fees = [1 if maker_fee == 1 else -n for n in sizes]
    proceeds = 202 - sum(fees)
    # At t5 admission precedes matching of the resting offer. A standing
    # bid also owns 99 quote until its cancellation at t8. Each B lot may
    # trade separately, so admission needs 202 even for a single-level fill.
    admitted = at > 5 and extra + proceeds >= 202
    take = min(depth, 2) if admitted and (style != "fok" or depth >= 2) else 0
    rest = 2 - take if admitted and style == "gtc" else 0
    debit = 100 * take + int(take > 0)
    free = 99 + extra + proceeds - debit - 101 * rest
    peer = int(free >= 101 and depth > take)
    expected = [(10, 101, n) for n in sizes]
    if take:
        expected.append((20, 100, take))
        fees.append(1)
    if peer:
        expected.append((30, 100, 1))
        fees.append(1)
    assert fills(out) == expected
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    rows = reports(out)
    assert all(r["received_at"] == r["economic_at"] + 4 for r in rows)
    assert [
        (r["order_id"], r["economic_at"]) for r in rows if r["fill_delta_lots"]
    ] == [(oid, {10: 5, 20: at, 30: 10}[oid]) for oid, _, _ in expected]
    reasons = []
    if not admitted:
        reasons.append((20, "INSUFFICIENT_NATIVE_CURRENCY"))
    elif take == 0:
        reasons.append((20, "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"))
    elif take == 1 and style == "ioc":
        reasons.append((20, "IMMEDIATE_REMAINDER_CANCELED"))
    if not peer:
        reasons.append(
            (
                30,
                "INSUFFICIENT_NATIVE_CURRENCY"
                if free < 101
                else "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY",
            )
        )
    assert [(r["order_id"], r["reason"]) for r in rows if r["reason"]] == reasons
    assert {o["order_id"]: o["working"] for o in orders(out)} == {
        10: 3,
        11: 0,
        20: rest,
        30: 0,
    }
    wallet = balances(out)
    assert wallet[0, 0] == (free - 101 * peer, 101 * rest, 0, 0, 0, 0, 0)
    assert wallet[0, 1] == (0, 3, 0, 0, 0, 0, 0)
    assert wallet[0, 2] == (take + peer, 0, 0, 0, 0, 0, 0)
    # Both bases mark at 100. The sale realizes two units above mark.
    assert out.nav == 599 + extra + 2 - sum(fees)
    if observed is None:
        return
    assert sorted(observed) == list(range(4, 16))
    for now, snapshot in observed.items():
        t = now - 4
        locked = 99 * int(3 <= t < 8) + 101 * rest * int(t >= at)
        cash = (
            99
            + extra
            + proceeds * int(t >= 5)
            - debit * int(t >= at)
            - 101 * peer * int(t >= 10)
        )
        assert snapshot == (
            cash - locked,
            locked,
            5 * int(t < 2),
            5 * int(t >= 2) - 2 * int(t >= 5),
            take * int(t >= at) + peer * int(t >= 10),
            0,
        ), now


@pytest.mark.parametrize("style", ["fok", "ioc", "gtc"])
@pytest.mark.parametrize("depth", [1, 2, 3])
@pytest.mark.parametrize("at", [4, 5, 6])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("maker_fee,extra", [(1, 0), (1, 1), (1, 2), (-1, 0)])
def test_sale_cash_is_not_free_twice(at, style, split, depth, extra, maker_fee):
    args = (at, style, split, depth, extra, maker_fee)
    observed = _Observed()
    out = run(_rotation(*args, decisions=tuple(range(4, 16))), observed)
    _check(out, observed.wallet, *args)


@pytest.mark.parametrize("cut", [3, 5, 6, 8, 9, 10, 12])
@pytest.mark.parametrize("style", ["fok", "ioc", "gtc"])
@pytest.mark.parametrize("split", [False, True])
def test_restore_after_sale_with_unreceived_reports(style, split, cut):
    # Splitting the maker print costs one extra unit. With only one free
    # unit at the start, this toggles the outcome of admission on symbol B.
    args = (6, style, split, 1, 1, 1)
    raw = _rotation(*args)
    cold = restart(_audited(raw, cut), _audited(raw, 20))
    _check(cold, None, *args)
    assert reports(cold) == reports(run(raw))


@pytest.mark.parametrize("cancel", [6, 7, 8])
@pytest.mark.parametrize("at", [6, 7, 8])
@pytest.mark.parametrize("cut", [5, 7, 8, 11])
def test_late_print_vs_cancel_cannot_backdate_cash(cancel, at, cut):
    # A public print from t5 arrives at t7. The modeled fill can occur at
    # t7 only if the sale survives through the cancel phase. Unlike a venue
    # fill report, a print is evidence of liquidity, not our own trade.
    raw = _rotation(at, "fok", False, 2, 1, 1)
    b = raw.order_bundle
    a, other, print_a = b.liquidity_bundle.events
    late = replace(print_a, available_at=7, received_at=7)
    commands = (*b.scheduled_commands, place(31, cancel, action="cancel", order_id=10))
    tape = replace(
        b,
        scheduled_commands=tuple(sorted(commands, key=lambda r: r.available_at)),
        liquidity_bundle=replace(b.liquidity_bundle, events=(a, other, late)),
    )
    raw = replace(raw, order_bundle=tape)
    cold = restart(_audited(raw, cut), _audited(raw, 20))
    observer = _Observed()
    warm = run(
        replace(raw, order_bundle=replace(tape, decision_times=(9, 10, 11, 12, 14))),
        observer,
    )
    assert reports(cold) == reports(warm)
    assert balances(cold) == balances(warm)
    assert cold.nav == warm.nav
    sold = cancel > 7
    both = sold and at > 7
    quantity = int(sold) + int(both)
    expected = []
    if sold:
        expected = [(10, 101, 2), (20 if both else 30, 100, quantity)]
    assert fills(cold) == expected
    assert [
        (r["economic_at"], r["received_at"])
        for r in reports(cold)
        if r["fill_delta_lots"]
    ] == ([(7, 11), (8, 12) if both else (10, 14)] if sold else [])
    assert cold.native.order_execution.report_fee_counts.tolist() == (
        [1, 1] if sold else []
    )
    # A wallet without opening units or any posting has no terminal row.
    expected_cash = 100 + 201 * int(sold) - 100 * quantity - int(quantity > 0)
    coins = {
        (0, 0): (expected_cash,) + (0,) * 6,
        (0, 1): (5 - 2 * int(sold),) + (0,) * 6,
    }
    if quantity:
        coins[0, 2] = (quantity,) + (0,) * 6
    assert balances(cold) == coins
    assert cold.nav == 600
    # All three outcomes have identical terminal NAV. Check the full
    # inventory and receipt frontier, even for the no-trade outcome.
    for now in (9, 10, 11, 12, 14):
        known_sale = sold and now >= 11
        known_buy = quantity if sold and now >= (12 if both else 14) else 0
        held_cash = 99 * int(now < 12)
        base = 5 - 2 * int(known_sale)
        held_base = base * int(now < cancel + 4)
        assert observer.wallet[now] == (
            100
            - held_cash
            + 201 * int(known_sale)
            - 100 * known_buy
            - int(known_buy > 0),
            held_cash,
            base - held_base,
            held_base,
            known_buy,
            0,
        )


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("extra", [1, 2, 3])
@pytest.mark.parametrize("when", [8, 9, 11, 12, 14])
@pytest.mark.parametrize("depth", [1, 2, 3])
def test_client_buy_competes_with_a_precommitted_sweep(split, extra, when, depth):
    # The signal needs two B lots. Another order buys one at t10 even if
    # the strategy has yet to see a receipt. Recheck funds and book at arrival.
    raw = _rotation(6, "fok", split, depth, extra, 1, decisions=(when,))
    b = raw.order_bundle
    commands = tuple(r for r in b.scheduled_commands if r.command.order_id != 20)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=commands))
    sent = []

    class Buyer(_Observed):
        def on_order_event(self, context):
            super().on_order_event(context)
            if (
                not sent
                and context.received_at == when
                and context.known_balance_count(0, 0) >= 202
            ):
                context.submit(
                    _other(place(20, when, price=100, tif="fok", lots=2)).command
                )
                sent.append(when)

    buyer = Buyer()
    out = run(raw, buyer)
    amounts = [1, 1] if split else [2]
    proceeds = 202 - len(amounts)
    # Observations are four ticks behind. If no decision has been made
    # by t10, the one-lot sweep must execute against the untouched offer.
    known = (
        extra + proceeds * int(when >= 9) + 99 * int(when >= 12) - 101 * int(when >= 14)
    )
    assert buyer.wallet[when][0] == known
    signal = known >= 202
    assert sent == ([when] if signal else [])
    liquid = 99 + extra + proceeds
    before = when < 10
    at_arrival = liquid if before else liquid - 101
    room = depth if before else depth - 1
    bought = signal and at_arrival >= 202 and room >= 2
    peer = not (before and bought) or (depth >= 3 and liquid - 201 >= 101)
    expected = [(10, 101, n) for n in amounts]
    if bought and before:
        expected.append((20, 100, 2))
    if peer:
        expected.append((30, 100, 1))
    if bought and not before:
        expected.append((20, 100, 2))
    assert fills(out) == expected
    assert out.native.order_execution.report_fee_counts.tolist() == [1] * len(expected)
    reasons = [r["reason"] for r in reports(out) if r["order_id"] == 20 and r["reason"]]
    if signal and not bought:
        assert reasons == [
            "INSUFFICIENT_NATIVE_CURRENCY"
            if at_arrival < 202
            else (
                "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"
                if room == 0
                else "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
            )
        ]
    else:
        assert reasons == []
    wallet = balances(out)
    assert wallet[0, 0] == (liquid - 201 * int(bought) - 101 * int(peer),) + (0,) * 6
    assert wallet[0, 1] == (0, 3, 0, 0, 0, 0, 0)
    assert wallet[0, 2] == (2 * int(bought) + int(peer),) + (0,) * 6
    assert out.nav == 599 + extra + 2 - len(expected)
