"""A pooled sale can invert the binding stress with both position sides still open."""

from dataclasses import replace

import pytest

from .test_bar1m_joint_margin import (
    C3,
    END,
    FEEDBACK_POLICIES,
    LATER,
    MINUTE,
    PoolActor,
    _clock,
    _rows,
    case,
    endpoint,
    facts,
    fills,
    prepare_bar1m_close,
)
from .test_bar1m_pooled_composition import cold_result
from .test_joint_stress_frontiers import pool, revise


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("lots", [4, 5, 6])
@pytest.mark.parametrize("upper", [89, 90, 91])
def test_closeout_revalues_each_wallet_and_both_shocks(feedback, reverse, lots, upper):
    root, market = case(40, future="65")

    def add_up(risk):
        (down,) = risk.scenarios
        up = replace(
            down,
            scenario_id=2,
            frame=replace(
                down.frame, marks=(replace(down.frame.marks[0], value=float(upper)),)
            ),
        )
        return replace(risk, scenarios=(up, down) if reverse else (down, up))

    root = revise(root, add_up)
    active = market.active_maintenance
    (quote,) = active.executable_quotes
    (arrival,) = active.additional_checks
    quote = replace(
        quote,
        event=replace(quote.event, lots=lots, price_ticks=90),
        source_record_id=f"pool-close-{lots}-at-90",
    )
    arrival = replace(
        arrival, payload=(*arrival.payload[:5], 6, 90, *arrival.payload[7:])
    )
    market = replace(
        market,
        active_maintenance=replace(
            active,
            executable_quotes=(quote,),
            additional_checks=(arrival,),
        ),
    )
    prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
    out = endpoint().simulate(
        financial_request=root,
        market_inputs=market,
        strategy=PoolActor(),
        feedback_policy=feedback,
    )
    restored = cold_result(prepared, PoolActor, C3 + 10, END)
    assert facts(out) == facts(restored)
    assert out.native.risk_summary() == restored.native.risk_summary()
    (sale,) = [row for row in fills(out) if row["order_id"] == LATER]
    assert (sale["fill_delta_lots"], sale["fill_price_ticks"]) == (lots, 90)
    seal = C3 + MINUTE
    assert _clock(sale) == (seal, seal, seal + 20)
    assert [x["count"] for x in _rows(out, "account.fees")] == [2] * 4
    wallets = {
        (x["account"], x["currency"]): (x["available"], x["reserved"])
        for x in _rows(out, "account.terminal_balances")
    }
    # Only account zero pays the closeout fee and realizes 90 - 100 per lot.
    assert wallets == {(0, 1): (85 - 4 - 2 - 10 * lots, 0), (1, 1): (24 - 2, 0)}
    positions = {
        (x["account"], x["position_side"]): x["lots"]
        for x in _rows(out, "account.terminal_positions")
    }
    assert positions == {(0, "long"): 10 - lots, (0, "short"): -6, (1, "long"): 1}
    # Before the sale, 11 long and 6 short give a 250 loss at 40.
    # After selling 4/5/6, exposure becomes +1/0/-1. FX stays at 2.
    base = 2 * (85 + 24 - 8 - 10 * lots + (11 - lots) * (65 - 100) + 6 * (110 - 65))
    shocks = {}
    for key, mark in ((1, 40), (2, upper)):
        delta = 2 * (5 - lots) * (mark - 65)
        shocks[key] = (base + delta, max(0, -delta))
    risk = pool(out.native.risk_summary()["actual"])
    assert risk["nav"] == base
    assert {
        s["scenario_id"]: (s["nav"], s["loss"]) for s in risk["scenarios"]
    } == shocks
    worst = max(loss for _, loss in shocks.values())
    assert risk["maintenance_margin"] == pytest.approx(0.1 * worst)
    assert risk["initial_margin"] == pytest.approx(0.12 * worst)
