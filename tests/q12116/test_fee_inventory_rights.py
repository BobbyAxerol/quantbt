"""Rebuild the spendable spot inventory from fills, never from target lots."""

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
from .test_fee_tier_working_cash import crossing
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import fee
from .test_order_funding_collisions import compound, restart


def sale(i, t, lots, *, tif="gtc", reduce=True, price=101):
    row = place(i, t, lots=lots, price=price, side=-1, tif=tif, post_only=price == 101)
    return replace(row, command=replace(row.command, reduce_only=reduce))


def charged(raw, currency, charge, *, opening=0, next_charge=None, fixed_price=False):
    b = raw.order_bundle
    extra = ()
    if opening:
        extra = ((0, 1, (opening, 0, 0, 0, 0, 0, 0)),)
    if currency == 2:
        raw = replace(
            raw,
            currencies=(*raw.currencies, raw.currencies[0]),
            fx=(*raw.fx, raw.fx[0]),
        )
        extra += ((0, 2, (100, 0, 0, 0, 0, 0, 0)),)

    def fees(n):
        if n < 0:
            return (replace(fee(currency, 0), basis="native_per_lot", rate=str(n)),)
        return (fee(currency, n),)

    rule = replace(
        b.instruments[0],
        maker_fees=fees(charge),
        taker_fees=fees(max(charge, 0)),
        upper_price_ticks=101 if fixed_price else 1000,
    )
    if next_charge is not None:
        (profile,) = crossing("depth", 0, 0).order_bundle.fee_profiles
        (schedule,) = profile.schedules
        tiers = tuple(
            replace(t, maker_fees=fees(n), taker_fees=fees(n))
            for t, n in zip(schedule.tiers, (charge, next_charge), strict=True)
        )
        b = replace(
            b,
            fee_profiles=(
                replace(profile, schedules=(replace(schedule, tiers=tiers),)),
            ),
        )
    return replace(
        raw,
        opening_balances=raw.opening_balances + extra,
        order_bundle=replace(b, instruments=(rule,)),
    )


def check(out, expected, currency, charges, opening=0):
    assert fills(out) == expected
    assert out.native.order_execution.report_fee_counts.tolist() == charges
    ledger = [20000, opening, 100 if currency == 2 else 0]
    for (order_id, px, lots), cost in zip(expected, charges, strict=True):
        signed = lots if order_id == 11 else -lots
        ledger[0] -= px * signed
        ledger[1] += signed
        ledger[currency] -= cost
        assert min(ledger) >= 0
    book = balances(out)
    for idx, units in enumerate(ledger):
        row = book.get((0, idx), (0,) * 7)
        assert sum(row[:2]) == units and not any(row[2:])
        assert min(row) >= 0
    assert out.nav == ledger[0] + 100 * ledger[1] + ledger[2]


@pytest.mark.parametrize("minimum", [1, 2, 3])
@pytest.mark.parametrize("size", [1, 2, 3, 4, 5, 8])
@pytest.mark.parametrize("tif", ["ioc", "gtc", "fok"])
@pytest.mark.parametrize("reduce", [True, False])
def test_sell_principal_and_minimum_debit_share_one_inventory(
    minimum, size, tif, reduce
):
    # When a one-lot buy cannot cover the fee, seed settled inventory
    # directly. Do not assume proceeds will fund a split-fill reserve.
    opening = 7 - minimum if minimum > 1 else 0
    raw = request(
        [book_event(1, 1, levels=((1, 99, 10), (-1, 100, 10)))],
        [
            *([place(11, 2, lots=7, tif="ioc")] if not opening else []),
            sale(12, 3, size, tif=tif, reduce=reduce, price=99),
        ],
    )
    out = run(charged(raw, 1, minimum, opening=opening))
    actual = min(size, 7 - 2 * minimum)
    # A fixed sale must also be able to reserve one minimum per lot.
    if (not reduce and size * (1 + minimum) > 7 - minimum) or (
        actual < size and tif == "fok"
    ):
        actual = 0
    expected = ([] if opening else [(11, 100, 7)]) + (
        [(12, 99, actual)] if actual else []
    )
    check(out, expected, 1, [minimum] * len(expected), opening)
    assert not any(row[1] for row in balances(out).values())


def trade(seq, at, side, lots):
    return book_event(
        seq,
        at,
        kind="trade",
        trade_id=seq,
        previous=seq - 1,
        aggressor_side=side,
        price_ticks=101 if side == 1 else 99,
        lots=lots,
    )


def makers(
    currency,
    charge,
    *,
    pulse=False,
    split=False,
    latency=0,
    tier=None,
    fixed=False,
    ask=16,
    opening=5,
):
    levels = ((1, 99, 1), (-1, 101, 1))
    events = [book_event(1, 1, levels=levels), trade(2, 4, -1, 3 if split else 5)]
    if split:
        events.append(trade(3, 5, -1, 2))
    if pulse:
        events.append(
            book_event(len(events) + 1, 6, levels=levels, previous=len(events))
        )
    events.append(trade(len(events) + 1, 7, 1, 24))
    raw = request(
        events,
        [sale(10, 2, ask), place(11, 3, lots=4, price=99, post_only=True)],
        feedback_latency=latency,
    )
    return charged(
        raw, currency, charge, opening=opening, next_charge=tier, fixed_price=fixed
    )


@pytest.mark.parametrize("currency", [0, 1, 2])
@pytest.mark.parametrize("charge", [0, 1, -1])
@pytest.mark.parametrize("pulse", [False, True])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("cut", [3, 4, 5])
def test_net_buy_updates_standing_sale_without_a_book_reset(
    currency, charge, pulse, split, cut
):
    raw = makers(currency, charge, pulse=pulse, split=split, latency=5)
    buys = [2, 2] if split else [4]
    costs = [charge if charge >= 0 else -n for n in buys]
    net = 5 + sum(buys) - (sum(costs) + max(charge, 0) if currency == 1 else 0)
    expected = [(11, 99, n) for n in buys] + [(10, 101, net)]
    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    for out in (warm, cold):
        check(out, expected, currency, costs + [charge if charge >= 0 else -net], 5)
    assert reports(warm) == reports(cold)
    assert balances(warm) == balances(cold)


@pytest.mark.parametrize("before,after", [(0, 1), (1, 0), (0, 2), (1, 2)])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("pulse", [False, True])
def test_paid_base_and_next_tier_use_different_volume_frontiers(
    before, after, split, pulse
):
    # The first 2 @99 contribute 198, below the threshold of 200.
    raw = makers(1, before, pulse=pulse, split=split, tier=after, fixed=True)
    out = run(raw)
    buys = [2, 2] if split else [4]
    lots = 5 + 4 - len(buys) * before - after
    check(
        out,
        [(11, 99, n) for n in buys] + [(10, 101, lots)],
        1,
        [before] * len(buys) + [after],
        5,
    )
    assert out.native.order_execution.fee_volume_counts.tolist() == [396 + 101 * lots]


def test_repricing_cannot_assume_a_single_tier():
    out = run(makers(1, 0, tier=1))
    assert fills(out) == [(11, 99, 4)]
    assert "SELL risk repricing with dynamic fee tiers unsupported" in [
        r["reason"] for r in reports(out)
    ]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cut", [14, 15, 18, 19, 22, 24, 27, 30])
@pytest.mark.parametrize("correct", [False, True])
def test_fee_funding_balance_at_every_receipt(side, cut, correct):
    def tape(end):
        return compound(side, fix=16, at=18, cut=end, rate="-0.01", correction=correct)

    full = tape(60)
    out = restart(tape(cut), full)
    assert reports(out) == reports(_simulate(full))
    assert balances(out)[0, 1][:2] == (
        20000 + 11 + (1 if correct else -1) * 7 * side,
        0,
    )


@pytest.mark.parametrize("minimum", [1, 2, 3])
@pytest.mark.parametrize("tif", ["gtc", "ioc", "fok"])
def test_no_base_for_one_lot_plus_the_minimum(minimum, tif):
    raw = request(
        [book_event(1, 1, levels=((1, 99, 10),))], [sale(10, 2, 5, tif=tif, price=99)]
    )
    out = run(charged(raw, 1, minimum, opening=minimum))
    check(out, [], 1, [], minimum)
    assert balances(out)[0, 1][:2] == (minimum, 0)
    assert "INSUFFICIENT_NATIVE_CURRENCY" in [r["reason"] for r in reports(out)]


@pytest.mark.parametrize("cut", [2, 3, 4, 5])
@pytest.mark.parametrize("cross_symbol", [False, True])
@pytest.mark.parametrize("success", [False, True])
def test_taker_on_shared_base_refreshes_only_committed_inventory(
    cut, cross_symbol, success
):
    # Keep the bid below our own sale to isolate inventory from STP.
    events = [
        book_event(1, 1, levels=((1, 99, 1), (-1, 100, 1), (-1, 101, 1))),
        trade(2, 6, 1, 10),
    ]
    buy = place(11, 4, lots=1 if success else 2, price=100, tif="fok")
    raw = charged(request(events, [sale(10, 2, 5), buy]), 0, 1, opening=2)
    if cross_symbol:
        b = raw.order_bundle
        events.insert(
            1,
            replace(
                book_event(5, 1, levels=((-1, 100, 1),)),
                source_id=72,
                source_sequence=1,
                sequence=1,
                symbol=1,
            ),
        )
        buy = replace(buy, command=replace(buy.command, symbol=1))
        raw = replace(
            raw,
            order_bundle=replace(
                b,
                instruments=(*b.instruments, replace(b.instruments[0], symbol=1)),
                scheduled_commands=(b.scheduled_commands[0], buy),
                liquidity_bundle=replace(b.liquidity_bundle, events=tuple(events)),
            ),
        )
    full = _audited(raw, 20)
    expected = ([(11, 100, 1)] if success else []) + [(10, 101, 2 + int(success))]
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        check(out, expected, 0, [1] * len(expected), 2)


@pytest.mark.parametrize("growth", [True, False])
@pytest.mark.parametrize("cut", [3, 5, 6])
def test_only_a_growing_sale_loses_priority_to_other_account(growth, cut):
    peer = sale(12, 3, 2)
    peer = replace(peer, command=replace(peer.command, account=1))
    raw = request(
        [
            book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1))),
            trade(2, 5, -1, 5),
            trade(3, 7, 1, 3),
        ],
        [
            sale(10, 2, 6 if growth else 2),
            peer,
            place(11, 4, lots=4, price=99, post_only=True),
        ],
    )
    raw = replace(
        raw,
        accounts=(0, 1),
        opening_balances=(
            *raw.opening_balances,
            *((a, 1, (2, 0, 0, 0, 0, 0, 0)) for a in (0, 1)),
        ),
    )
    full = _audited(raw, 20)
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        assert fills(out) == [(11, 99, 4), (12 if growth else 10, 101, 2)]
        book = balances(out)
        assert sum(sum(b[:2]) for (_, c), b in book.items() if c == 1) == 6
        assert (
            sum(sum(b[:2]) for (_, c), b in book.items() if c == 0) == 20000 - 396 + 202
        )
        assert out.nav == 20406


@pytest.mark.parametrize("size", [3, 4, 5, 6, 8])
@pytest.mark.parametrize("tif", ["ioc", "fok", "gtc"])
@pytest.mark.parametrize("cut", [1, 2])
def test_each_consumed_bid_charges_its_own_base_minimum(size, tif, cut):
    raw = charged(
        request(
            [book_event(1, 1, levels=((1, 99, 2), (1, 98, 6)))],
            [sale(10, 2, size, tif=tif, price=98)],
        ),
        1,
        1,
        opening=6,
    )
    full = _audited(raw, 20)
    expected = (
        [] if tif == "fok" and size > 4 else [(10, 99, 2), (10, 98, min(2, size - 2))]
    )
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        check(out, expected, 1, [1] * len(expected), 6)
        assert not any(row[1] for row in balances(out).values())


@pytest.mark.parametrize("cut", [2, 3, 4, 5])
def test_already_qualified_print_cannot_consume_new_sale_quantity(cut):
    raw = charged(
        request(
            [
                book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1))),
                trade(2, 4, -1, 5),
                trade(3, 4, 1, 12),
                trade(4, 6, 1, 12),
            ],
            [sale(10, 2, 6), place(11, 3, lots=4, price=99, post_only=True)],
        ),
        0,
        1,
        opening=2,
    )
    full = _audited(raw, 20)
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        check(out, [(11, 99, 4), (10, 101, 6)], 0, [1, 1], 2)
        assert [
            r["economic_at"]
            for r in reports(out)
            if r["order_id"] == 10 and r["report_kind"] == 3
        ] == [6]


@pytest.mark.parametrize("pulse", [False, True])
@pytest.mark.parametrize("split", [False, True])
def test_unfunded_purchase_cannot_change_a_fee_tier(pulse, split):
    # Five settled, three held for one lot and its minimum. Four possible
    # one-lot buys at a two-unit minimum need four more base, not two.
    raw = makers(1, 2, pulse=pulse, split=split, tier=1, fixed=True)
    out = run(raw)
    assert any(
        r["order_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        for r in reports(out)
    )
    check(out, [(10, 101, 3)], 1, [2], 5)
    assert out.native.order_execution.fee_volume_counts.tolist() == [303]


@pytest.mark.parametrize("buy_size", [1, 2, 3, 4])
@pytest.mark.parametrize("cut", [3, 4, 5, 6])
def test_two_reductions_cannot_spend_the_same_base(buy_size, cut):
    raw = charged(
        request(
            [
                book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1))),
                trade(2, 5, -1, 1 + buy_size),
                trade(3, 7, 1, 14),
            ],
            [
                sale(10, 2, 2),
                sale(12, 3, 9),
                place(11, 4, lots=buy_size, price=99, post_only=True),
            ],
        ),
        0,
        1,
        opening=4,
    )
    full = _audited(raw, 20)
    for out in (_simulate(full), restart(_audited(raw, cut), full)):
        check(
            out,
            [(11, 99, buy_size), (10, 101, 2), (12, 101, 2 + buy_size)],
            0,
            [1, 1, 1],
            4,
        )
        assert balances(out).get((0, 1), (0, 0))[:2] == (0, 0)
