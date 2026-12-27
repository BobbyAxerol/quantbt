"""Independent arithmetic at the boundary between fixed revaluation and active orders."""

from dataclasses import replace

import pytest

from tests.risk_q12107.test_joint_portfolio_margin import (
    fixed_root,
    pool,
    public,
    scenario,
)

from .test_bar1m_joint_margin import (
    C3,
    END,
    FEEDBACK_POLICIES,
    LATER,
    PoolActor,
    case,
    endpoint,
    fills,
    prepare_bar1m_close,
)
from .test_bar1m_pooled_composition import cold_result
from .test_hedge_bar1m_pool_roster import facts


def revise(request, change):
    f = request.financial
    b = f.order_bundle
    return type(request)(
        financial=replace(
            f,
            order_bundle=replace(b, initial_risk=change(b.initial_risk)),
            risk_request=change(f.risk_request),
        )
    )


@pytest.mark.parametrize("who", [0, 1])
def test_joint_bar_cannot_lose_a_settlement_schedule_before_admission(who):
    r, _ = case(40)

    def remove(risk):
        members = list(risk.profiles)
        member = members[who]
        members[who] = replace(
            member, collateral=tuple(c for c in member.collateral if c.currency != 1)
        )
        return replace(risk, profiles=tuple(members))

    with pytest.raises(ValueError, match="settlement collateral"):
        revise(r, remove)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("reverse", [False, True])
def test_two_stresses_are_revalued_after_delayed_ioc_not_by_grid_priority(
    feedback, reverse
):
    r, m = case(40)

    def second(risk):
        (down,) = risk.scenarios
        up = replace(
            down,
            scenario_id=2,
            frame=replace(
                down.frame, marks=(replace(down.frame.marks[0], value=130.0),)
            ),
        )
        return replace(risk, scenarios=(up, down) if reverse else (down, up))

    req = revise(r, second)
    p = prepare_bar1m_close(req, m, feedback_policy=feedback)
    out = endpoint().simulate(
        financial_request=req,
        market_inputs=m,
        strategy=PoolActor(),
        feedback_policy=feedback,
    )
    cold = cold_result(p, PoolActor, C3 + 19, END)
    assert facts(out) == facts(cold)
    assert out.native.risk_summary() == cold.native.risk_summary()
    (close,) = [row for row in fills(cold) if row["order_id"] == LATER]
    assert (close["fill_delta_lots"], close["fill_price_ticks"]) == (2, 83)
    actual = pool(cold.native.risk_summary()["actual"])
    assert {s["scenario_id"]: (s["nav"], s["loss"]) for s in actual["scenarios"]} == {
        1: (-106, 150),
        2: (434, 0),
    }
    assert (actual["nav"], actual["initial_margin"], actual["maintenance_margin"]) == (
        44,
        18,
        15,
    )


@pytest.mark.parametrize(
    "fx,haircut", [(1.0, 0.5), (1.5, 1.0), (3.0, 0.25), (4.0, 0.5)]
)
@pytest.mark.parametrize("p,q", [(88, 90), (112, 117), (100, 100)])
def test_fixed_joint_pnl_revalues_foreign_collateral_before_taking_worst_loss(
    fx, haircut, p, q
):
    root = fixed_root()
    shock = scenario(1, (p, q), fx=(1.0, fx), factors=(1.0, haircut))
    risk = replace(root.risk_request, scenarios=(shock,), commitments=())
    out, report = public(replace(root, risk_request=risk))
    actual = pool(report["actual"])
    pnl = 10 * (p - 100) - 8 * (q - 100)
    nav_loss = max(0, 340 - (300 + 20 * fx + pnl))
    collateral_loss = max(0, 330 - (300 + 20 * 0.75 * haircut * fx + pnl))
    worst = max(nav_loss, collateral_loss)
    (row,) = actual["scenarios"]
    assert (row["nav_loss"], row["collateral_loss"], row["loss"]) == pytest.approx(
        (nav_loss, collateral_loss, worst)
    )
    assert (actual["initial_margin"], actual["maintenance_margin"]) == pytest.approx(
        (1.5 * worst + 7, worst + 3)
    )
    assert out.native.posting_count == 0
