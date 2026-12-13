"""No future recovery can rescue a gap breach or erase an activated trail."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import observation, reports

from .test_intrabar_held_risk import ROUTES, market_frame, replay
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import _quote, restart, trial


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("long", [False, True])
@pytest.mark.parametrize("extra", [0, 1])
def test_one_lot_changes_maintenance_ahead_of_the_gap_stop(route, path, long, extra):
    data = market_frame()
    gap = 60 if long else 140
    # Loss is 40 per lot. At the first price with liquidity, each
    # held lot also requires 3 long or 7 short in maintenance.
    qty = 20000 // (40 + gap // 20) + extra
    data.iloc[2, :4] = (gap, 160, 55, 100)
    out, _ = replay(data, route, long=long, path=path, qty=qty)
    assert bool(out.liquidated) == bool(extra)
    assert out.equity.iloc[-1] == (0 if extra else 20000 - 40 * qty)
    assert out.positions.iloc[-1, 0] == 0
    if not extra:
        assert [(f.qty, f.price) for f in out.fills] == [(qty, 100), (qty, gap)]


def trailing(side, clip, trigger, cut):
    original = trial()
    f = original.financial
    book = f.order_bundle
    alg = book.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    # A jump past the five-tick trail at t7, or a one-tick miss.
    # Neither the t6 book nor the rebound at t8 can supply liquidity.
    points = [(5, 0), (6, 13), (7, -9 if trigger else 9), (8, 17), (11, 16)]
    obs = tuple(
        observation(i, t, 100 + side * d)
        for i, (t, d) in enumerate(points, 1)
        if t <= cut
    )
    quotes = (
        _quote(11, 4, side, 5, 100),
        _quote(12, 6, -side, 5, 100 + side * 12),
        _quote(13, 9, -side, clip, 100 + side * 15),
        _quote(14, 12, -side, 5, 100 + side * 14),
    )
    book = replace(
        book,
        algorithm_bundle=replace(alg, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=cut))
    return replace(
        original,
        financial=replace(
            f,
            as_of=cut,
            risk_request=risk,
            order_bundle=book,
            carry_bundle=CarryBundle(()),
        ),
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("trigger", [True, False])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("cut", [6, 7, 8, 9, 11, 12])
def test_gap_trigger_uses_only_later_book_through_restore(side, trigger, clip, cut):
    full = trailing(side, clip, trigger, 100)
    direct = _simulate(full)
    cold = restart(trailing(side, clip, trigger, cut), full)
    assert reports(cold) == reports(direct)
    expected = [(4, 5, 100)]
    if trigger:
        expected.extend([(9, clip, 100 + side * 15), (12, 5 - clip, 100 + side * 14)])
    for result in (direct, cold):
        assert [
            (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in reports(result)
            if r["fill_delta_lots"]
        ] == expected
        if trigger:
            assert result.nav == 20000 + 70 + clip
