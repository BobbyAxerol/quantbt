"""An already scheduled amend and a fresh IOC can arrive on one exchange tick."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_order_depth_cash_path import fee
from .test_spot_liability_frontier import replay, view
from .test_native_maintenance_price_grid import _simulate


def _tape(latency, feedback, competing_id):
    raw = request(
        [
            book_event(1, 1, levels=((1, 100, 1), (-1, 104, 3))),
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
        ],
        [
            place(10, 2, lots=5, price=100),
            place(
                12,
                4,
                action="amend",
                order_id=10,
                revision_id=2,
                demand_unit="lots",
                demand_count=6,
                price_ticks=104,
            ),
            place(competing_id, 6, tif="ioc", price=104, lots=2),
            place(13, 12, action="cancel", order_id=10),
        ],
        balances=1000,
        feedback_latency=feedback,
    )
    book = raw.order_bundle
    profile = replace(book.profile, amend_latency_ns=latency)
    instrument = replace(
        book.instruments[0], maker_fees=(fee(0, 1),), taker_fees=(fee(0, 3),)
    )
    return replace(
        raw, order_bundle=replace(book, profile=profile, instruments=(instrument,))
    )


@pytest.mark.parametrize("latency", [1, 2, 3])
@pytest.mark.parametrize("feedback", [0, 3])
@pytest.mark.parametrize("competing_id", [9, 11])
@pytest.mark.parametrize("cut", [4, 6, 8])
def test_pending_amend_vs_fresh_ioc(latency, feedback, competing_id, cut):
    raw = _tape(latency, feedback, competing_id)
    # The edit was sent at 4. At t6 it is already in the agenda at
    # microstep 0, whereas the freshly submitted IOC must take another step.
    late = latency > 2
    expected = [(10, 100, 2, 3)]
    if late:
        expected.extend([(competing_id, 104, 2, 6), (10, 104, 1, 7)])
    else:
        expected.append((10, 104, 3, 4 + latency))
    charges = [1] + [3] * (len(expected) - 1)
    cash = 1000 - 2 * 100 - 3 * 104 - sum(charges)
    before_cancel = _simulate(view(raw, 8))
    after_cancel = replay(raw, cut)
    for out, hold in [(before_cancel, (3 if late else 1) * 107), (after_cancel, 0)]:
        assert fills(out) == [row[:3] for row in expected]
        assert [
            (r["order_id"], r["economic_at"], r["received_at"])
            for r in reports(out)
            if r["report_kind"] == 3
        ] == [(oid, at, at + feedback) for oid, _, _, at in expected]
        owner = out.native.order_execution
        assert list(owner.report_fee_counts) == charges
        assert balances(out)[0, 0][:2] == (cash - hold, hold)
        assert balances(out)[0, 1][:2] == (5, 0)
        assert out.nav == cash + 500
        depth = owner.liquidity
        assert (
            dict(zip(depth.counter_names, depth.counters, strict=True))["lots_consumed"]
            == 3
        )
