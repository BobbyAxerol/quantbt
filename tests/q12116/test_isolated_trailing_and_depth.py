"""Vary just one of entry priority, available exit depth or execution depth."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import observation, reports

from .test_hedge_pool_depth_cost import verify_sweep
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import _quote, restart, trial


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("cut", [4, 5, 8, 10, 11, 12])
def test_entry_permutation_keeps_exit_capacity_fixed(side, clip, cut):
    def px(offset):
        return 100 + side * offset

    def fixture(entries, end):
        body = trial().financial
        book = body.order_bundle
        algorithms = book.algorithm_bundle
        (task,) = algorithms.tasks
        task = replace(task, template=replace(task.template, side=side))
        points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, 20))
        observations = tuple(
            observation(i, at, px(offset))
            for i, (at, offset) in enumerate(points, 1) if at <= end
        )
        quotes = (
            _quote(11, 4, side, *entries[0]),
            _quote(12, 5, side, *entries[1]),
            _quote(13, 9, -side, 5, px(10)),
            _quote(14, 11, -side, clip, px(8)),
            _quote(15, 13, -side, 5, px(19)),
        )
        orders = replace(
            book,
            algorithm_bundle=replace(algorithms, tasks=(task,), observations=observations),
            opportunities=tuple(q for q in quotes if q.available_at <= end),
        )
        risk = replace(body.risk_request, frame=replace(body.risk_request.frame, as_of=end))
        return FinancialExecutionRequestV1(
            financial=replace(
                body, order_bundle=orders, as_of=end, risk_request=risk, carry_bundle=CarryBundle(())
            )
        )

    legs = ((1, 100), (4, px(2)))
    for entries in (legs, legs[::-1]):
        full = fixture(entries, 100)
        direct = _simulate(full)
        cold = restart(fixture(entries, cut), full)
        assert reports(cold) == reports(direct)
        for result in (direct, cold):
            assert [
                (row["economic_at"], row["fill_delta_lots"], row["fill_price_ticks"])
                for row in reports(result) if row["fill_delta_lots"]
            ] == [
                (4, *entries[0]), (5, *entries[1]),
                (11, clip, px(8)), (13, 5 - clip, px(19)),
            ]
            assert result.nav == 20000 + clip * 8 + (5 - clip) * 19 - 4 * 2


@pytest.mark.parametrize("cut", [22, 23, 24, 25, 28])
@pytest.mark.parametrize("wallet", [115, 116, 117])
@pytest.mark.parametrize("reverse", [False, True])
def test_move_one_lot_at_constant_wallet(cut, wallet, reverse):
    # Trader 7 spends 38 on 481. Two separate IOC fills cost 38+40,
    # one two-lot fill costs 2*39+1. A wallet of 116 distinguishes them.
    for levels, required, clips in (
        (((3, 3), (1, 1)), 116, ((1, 3), (1, 1))),
        (((3, 2), (1, 2)), 117, ((2, 1),)),
    ):
        expected = [(401, 24, 1, 3), (481, 24, 1, 3)]
        if wallet >= required:
            expected.extend((302, 24, n, gain) for n, gain in clips)
        rows = verify_sweep(
            cut, expected, wallet=wallet, levels=levels, replay=True, reverse=reverse
        )
        if wallet < required:
            assert rows[-1]["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"


@pytest.mark.parametrize("live", [0, 1])
@pytest.mark.parametrize("epoch", [4, 7])
@pytest.mark.parametrize("cancel_at", [8, 11])
@pytest.mark.parametrize("cut", [5, 7, 9, 11])
def test_shift_the_actual_recovered_book(live, epoch, cancel_at, cut):
    from tests.algorithms_q12110.test_q12110_public import balances
    from tests.liquidity_q12109.test_public_depth import fills, place, run
    from .test_reconnect_receipt_depth import Watch, buy, pair, two_books
    from .test_spot_liability_frontier import replay

    initial = pair("gap", live)
    events = tuple(
        replace(row, epoch=epoch) if row.symbol == live and row.epoch == 3 else row
        for row in initial
    )
    assert [(e.symbol, e.epoch) for e, old in zip(events, initial, strict=True) if e != old] == [
        (live, epoch)
    ]
    watch = Watch()
    run(two_books(events, [], decisions=(5, 6, 7, 9)), watch)
    assert watch.snapshots[5][live][0] == (1, 1)
    for at in (6, 7, 9):
        assert watch.snapshots[at][live] == ((epoch, 3), (100, 3, 5), True)
        assert watch.snapshots[at][1 - live][-1] == (at < 7)
    orders = [
        buy(10, 2, 1 - live, tif="gtc", price=99),
        buy(11, 10, live),
        place(12, cancel_at, action="cancel", order_id=10),
        buy(13, 12, live),
    ]
    result = replay(two_books(events, orders, balances=200, feedback_latency=2), cut)
    assert fills(result) == [(11 if cancel_at == 8 else 13, 100, 1)]
    assert balances(result)[0, 0][:2] == (99, 0)
    assert result.nav == 199
