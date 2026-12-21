"""A real change after the first partial must not move its trigger or ACK."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import observation, reports

from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import _quote, restart, trial


def _trail(side, clip, end, recovery, final):
    setup = trial(cut=end)
    f = setup.financial
    book = f.order_bundle
    algo = book.algorithm_bundle
    (task,) = algo.tasks
    task = replace(task, template=replace(task.template, side=side))
    points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, recovery), (13, 9))
    seen = tuple(
        observation(n, at, 100 + side * offset)
        for n, (at, offset) in enumerate(points, 1)
        if at <= end
    )
    # Separate the last quote from the ACK at 13 so we can cut on either side.
    quotes = (
        _quote(11, 4, side, clip, 100),
        _quote(12, 5, side, 5 - clip, 100 + 2 * side),
        _quote(13, 9, -side, 5, 100 + 10 * side),
        _quote(14, 11, -side, 5 - clip, 100 + 8 * side),
        _quote(15, 15, -side, 5, 100 + final * side),
    )
    book = replace(
        book,
        algorithm_bundle=replace(algo, tasks=(task,), observations=seen),
        opportunities=tuple(q for q in quotes if q.available_at <= end),
    )
    return replace(
        setup, financial=replace(f, order_bundle=book, carry_bundle=CarryBundle(()))
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 2, 4])
@pytest.mark.parametrize("cut", [11, 12, 13, 14])
def test_trailing_exit_keeps_one_child_across_ack(side, clip, cut):
    prefix = None
    baseline = _trail(side, clip, 100, 20, 10)
    for recovery, final in [(20, 10), (25, 10), (20, 17)]:
        full = _trail(side, clip, 100, recovery, final)
        original = baseline.financial.order_bundle
        changed = full.financial.order_bundle
        assert (
            changed.algorithm_bundle.observations
            != original.algorithm_bundle.observations
        ) == (recovery != 20)
        assert (changed.opportunities != original.opportunities) == (final != 10)
        direct = _simulate(full)
        restored = restart(_trail(side, clip, cut, recovery, final), full)
        rows = reports(direct)
        assert reports(restored) == rows
        before = [r for r in rows if r["economic_at"] < 15]
        if prefix is not None:
            assert before == prefix
        prefix = before
        assert [
            (r["order_id"], r["economic_at"], r["received_at"])
            for r in rows
            if r["report_kind"] == 1
        ] == [(100, 2, 5), (101, 10, 13)]
        fills = [
            (
                r["order_id"],
                r["economic_at"],
                r["fill_delta_lots"],
                r["fill_price_ticks"],
            )
            for r in rows
            if r["fill_delta_lots"]
        ]
        assert fills == [
            (100, 4, clip, 100),
            (100, 5, 5 - clip, 100 + 2 * side),
            (101, 11, 5 - clip, 100 + 8 * side),
            (101, 15, clip, 100 + final * side),
        ]
        assert direct.nav == restored.nav == 20000 + 6 * (5 - clip) + final * clip
