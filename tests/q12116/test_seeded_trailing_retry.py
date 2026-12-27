"""A reversal after the trailing trigger must not revoke the remaining close."""

from dataclasses import replace
from random import Random

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import observation, reports
from .test_modeled_immediate_match_frontier import _event, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart, trial


@pytest.mark.parametrize("seed", range(16))
@pytest.mark.parametrize("side", [-1, 1])
def test_trailing_drawdown_first_passage_and_recovery_before_final_fill(seed, side):
    rng = Random(9137 + seed)
    path = [100]
    for _ in range(rng.randint(3, 8)):
        path.append(max(path) + rng.randint(-4, 4))
    path.extend((115, 111, 110 - rng.randrange(4), 119, 120))
    step = next(i for i, x in enumerate(path) if max(path[: i + 1]) - x >= 5)
    trigger = 5 + step * 2
    first = trigger + 1
    partial = rng.randint(1, 4)
    fix = first + seed % 2
    final = trigger + 7

    def price(value):
        return 100 + side * (value - 100)

    first_px = price(path[step] - 1)
    last_px = price(117)

    def tape(end):
        f = trial().financial
        b = f.order_bundle
        alg = b.algorithm_bundle
        (spec,) = alg.tasks
        spec = replace(spec, template=replace(spec.template, side=side))
        observations = tuple(
            observation(i + 1, 5 + i * 2, price(v))
            for i, v in enumerate(path)
            if 5 + i * 2 <= end
        )
        # Earlier executable quotes would expose a trigger on a four-tick dip.
        liquidity = [_quote(19, 4, side, 5, 100)]
        liquidity.extend(
            _quote(20 + i, 6 + 2 * i, -side, 5, price(105)) for i in range(step)
        )
        liquidity.extend(
            (
                _quote(50, first, -side, partial, first_px),
                _quote(51, final, -side, 5, last_px),
            )
        )
        events = (
            _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
            _event(
                502,
                first + 3,
                "funding_payment",
                (501,),
                rate="0.01",
                received=final + 5,
                causes=(501,),
            ),
        )
        return FinancialExecutionRequestV1(
            financial=replace(
                f,
                as_of=end,
                risk_request=replace(
                    f.risk_request, frame=replace(f.risk_request.frame, as_of=end)
                ),
                order_bundle=replace(
                    b,
                    algorithm_bundle=replace(
                        alg, tasks=(spec,), observations=observations
                    ),
                    opportunities=tuple(q for q in liquidity if q.available_at <= end),
                ),
                carry_bundle=CarryBundle(
                    tuple(e for e in events if e.available_at <= end)
                ),
            )
        )

    full = tape(100)
    direct = _simulate(full)
    cut = (
        trigger - 1,
        trigger,
        first,
        first + 1,
        first + 3,
        final - 1,
        final,
        final + 4,
    )[seed // 2]
    cold = restart(tape(cut), full)
    assert reports(cold) == reports(direct)
    eligible = 5 if fix == first else 5 - partial
    nav = 20000 + side * (
        (first_px - 100) * partial + (last_px - 100) * (5 - partial) - eligible
    )
    for out in (direct, cold):
        assert [
            (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in reports(out)
            if r["fill_delta_lots"]
        ] == [(4, 5, 100), (first, partial, first_px), (final, 5 - partial, last_px)]
        (bill,) = out.financial_audit_page("carry.funding_payments", 0)["rows"]
        assert bill["amount"] == -side * eligible
        assert out.nav == nav
