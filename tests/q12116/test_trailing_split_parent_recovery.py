"""Native trailing lifetime with two actual entry prices and two exit prices."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import observation, reports

from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import _quote, restart, trial


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("clip", (1, 4))
@pytest.mark.parametrize("cut", (4, 5, 7, 8, 9, 10, 11, 12, 13))
def test_split_trailing_parent_keeps_one_exit_after_price_recovery(side, clip, cut):
    def px(offset):
        return 100 + side * offset

    def fixture(end):
        f = trial().financial
        b = f.order_bundle
        bundle = b.algorithm_bundle
        (spec,) = bundle.tasks
        spec = replace(spec, template=replace(spec.template, side=side))
        points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, 20))
        obs = tuple(
            observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end
        )
        quotes = (
            _quote(11, 4, side, clip, 100),
            _quote(12, 5, side, 5 - clip, px(2)),
            _quote(13, 9, -side, 5, px(10)),
            _quote(14, 11, -side, 5 - clip, px(8)),
            _quote(15, 13, -side, 5, px(19)),
        )
        orders = replace(
            b,
            algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
            opportunities=tuple(q for q in quotes if q.available_at <= end),
        )
        risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end))
        return FinancialExecutionRequestV1(
            financial=replace(
                f,
                order_bundle=orders,
                as_of=end,
                risk_request=risk,
                carry_bundle=CarryBundle(()),
            )
        )

    full = fixture(100)
    direct = _simulate(full)
    cold = restart(fixture(cut), full)
    assert reports(cold) == reports(direct)
    for result in (direct, cold):
        assert [
            (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in reports(result)
            if r["fill_delta_lots"]
        ] == [
            (4, clip, 100),
            (5, 5 - clip, px(2)),
            (11, 5 - clip, px(8)),
            (13, clip, px(19)),
        ]
        assert result.nav == 20000 + 6 * (5 - clip) + 19 * clip
