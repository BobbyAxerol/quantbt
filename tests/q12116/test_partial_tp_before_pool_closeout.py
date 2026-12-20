"""A partial protective sale can clear an earlier pool breach before liquidation."""

from dataclasses import replace

import pytest

from quantbt.contracts.contingent import LevelSpecV1
from tests.q12116 import test_bar1m_pooled_composition as pool


def _case(volume, capital):
    req, m = pool.two_settlements_two_latches()
    f = req.financial
    b = f.order_bundle
    (task,) = b.algorithm_bundle.tasks
    (tp,) = task.policy.take_profits
    policy = replace(
        task.policy,
        take_profits=(replace(tp, limit=LevelSpecV1("distance_ticks", 51)),),
    )
    b = replace(
        b,
        algorithm_bundle=replace(
            b.algorithm_bundle, tasks=(replace(task, policy=policy),)
        ),
    )
    rows = [r.to_dict() for r in m.execution_minutes.rows]
    rows[1]["payload"]["volume"] = str(volume)
    rows[2]["payload"]["high"] = "120"
    market = replace(
        m, execution_minutes=pool.derivative_bundle("primary-gated-tp", (rows,))
    )
    return replace(
        req,
        financial=replace(
            f,
            order_bundle=b,
            opening_balances=(
                (0, 1, (capital, 0, 0, 0, 0, 0, 0)),
                *f.opening_balances[1:],
            ),
        ),
    ), market


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "volume,capital", [(1, 170), (1, 173), (1, 174), (2, 170), (3, 170)]
)
def test_partial_sale_changes_pool_need_before_ioc(feedback, volume, capital):
    req, m = _case(volume, capital)
    plan = pool.prepare_bar1m_close(req, m, feedback_policy=feedback)
    live = pool.endpoint().simulate(
        financial_request=req,
        market_inputs=m,
        strategy=pool.CrossActor(),
        feedback_policy=feedback,
    )
    cold = pool.cold_result(plan, pool.CrossActor, pool.C4 + 19, pool.CROSS_END)
    assert pool.facts(live) == pool.facts(cold)
    # Two settlement wallets convert at 2 and 3. Before each IOC
    # revalue the remaining long at 90 and the ten-lot short at 110.
    cash = capital - 2 + 51 * volume - 2
    lots = 10 - volume
    exits = [(101, volume, 151, pool.C4)]
    for order, depth in ((301, 4), (302, 3)):
        nav = 2 * (cash + 10 - 10 * lots) + 3 * (23 - 100)
        gross = 180 * lots + 3300
        if 100 * nav > gross:
            break
        exits.append((order, depth, 95, pool.C5))
        cash -= 5 * depth + 2
        lots -= depth
    for out in (live, cold):
        assert [
            (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"], pool._clock(r))
            for r in pool.fills(out)
            if r["side"] == -1 and r["order_id"] != 80
        ] == [(i, q, p, (t, t, t + 20)) for i, q, p, t in exits]
        assert {
            (r["account"], r["currency"]): r["available"]
            for r in pool._rows(out, "account.terminal_balances")
        } == {(0, 1): cash, (1, 1): 10, (0, 2): 23}
        assert {
            (r["instrument"], r["lots"])
            for r in pool._rows(out, "account.terminal_positions")
        } == {(0, lots), (1, -10)}
        assert sum(r["count"] for r in pool._rows(out, "account.fees")) == 2 * (
            2 + len(exits)
        )
        (risk,) = out.native.risk_summary()["actual"]["margin_pools"]
        assert risk["nav"] == 2 * (cash + 10 - 10 * lots) - 231
        assert risk["maintenance_margin"] == pytest.approx((180 * lots + 3300) / 100)
        assert risk["maintenance_shortfall"] == 0
