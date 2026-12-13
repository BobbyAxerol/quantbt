"""A stop remains triggered across a funding payment and two empty books."""

from dataclasses import replace
import pytest
from tests.algorithms_q12110.test_q12110_public import observation, reports
from .test_order_funding_collisions import trial, restart, _quote
from .test_native_maintenance_price_grid import _simulate


def tape(side, clip, move, cut=100):
    req = trial(cut)
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (task,) = alg.tasks
    task = replace(task, template=replace(task.template, side=side))
    # Distance five. A jump to +18 misses by one. A later +23
    # would raise the trail, but must never untrigger the exit.
    ticks = ((5, 0), (6, 10), (7, 22), (8, 18), (9, move), (11, 23), (13, 19), (17, 20))
    seen = tuple(
        observation(i, t, 100 + side * d)
        for i, (t, d) in enumerate(ticks, 1)
        if t <= cut
    )
    quotes = (
        _quote(11, 4, side, 5, 100),
        _quote(12, 7, -side, 5, 100 + side * 21),
        _quote(13, 14, -side, clip, 100 + side * 12),
        _quote(14, 20, -side, 5, 100 - side * 7),
    )
    book = replace(
        b,
        algorithm_bundle=replace(alg, tasks=(task,), observations=seen),
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    return replace(req, financial=replace(f, order_bundle=book))


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move", [-9, 17, 18])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("cut", [8, 9, 10, 13, 14, 16, 17, 20, 22])
def test_trigger_without_depth_funding_before_execution(side, move, clip, cut):
    full = tape(side, clip, move)
    direct = _simulate(full)
    cold = restart(tape(side, clip, move, cut), full)
    assert reports(direct) == reports(cold)
    for page in (
        "account.cash_postings",
        "account.position_postings",
        "carry.funding_payments",
        "carry.entitlements",
    ):
        assert (
            direct.financial_audit_page(page, 0)["rows"]
            == cold.financial_audit_page(page, 0)["rows"]
        )
    assert (
        cold.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"]
        == -side * 5
    )
    expected = [(4, 7, 5, 100)]
    if move <= 17:
        expected.extend(
            [(14, 17, clip, 100 + side * 12), (20, 23, 5 - clip, 100 - side * 7)]
        )
        assert cold.nav == 20000 + 12 * clip - 7 * (5 - clip) - side * 5
    assert [
        (
            r["economic_at"],
            r["received_at"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
        )
        for r in reports(cold)
        if r["fill_delta_lots"]
    ] == expected
