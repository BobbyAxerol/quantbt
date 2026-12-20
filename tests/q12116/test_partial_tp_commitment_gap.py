"""A triggered stop can consume only inventory not already committed to a TP."""

from dataclasses import replace

import pytest

from quantbt.core.order_algorithms import (
    AlgorithmBracket,
    ExecutionAlgorithmBundle,
    ProfitTarget,
)
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    fills,
    observation,
    opportunity,
    orders,
    reports,
    run,
    task,
    template,
)
from tests.q12116.test_oma_ordinary_margin import gross


def _case(side, oco, target, late, extra, delay):
    parent = template(
        order_id=100,
        task_id=1,
        command_id=100,
        demand_count=5,
        price_ticks=100,
        side=side,
    )
    profit = 100 + side * 10
    fall = 100 - side * 15
    policy = AlgorithmBracket(
        activation="incremental",
        oco=oco,
        source="last",
        stop_ticks=100 - side * 10,
        take_profits=(
            ProfitTarget(trigger_ticks=profit, limit_ticks=profit, lots=target),
        ),
    )
    alg = ExecutionAlgorithmBundle(
        tasks=(task(policy, place=parent),),
        observations=(observation(1, 12, profit), observation(2, 21, fall)),
    )
    quotes = [
        opportunity(1, 6, 3, side=side),
        opportunity(2, 16, 1, side=-side, price=profit),
        opportunity(3, 26, 2, side=-side, price=fall),
    ]
    if late:
        quotes.append(opportunity(4, 36, 2, side=-side, price=fall - side))
    if extra:
        quotes.append(opportunity(5, 46, 2, side=-side, price=profit + side))
    f = gross((), tuple(quotes)).financial
    b = f.order_bundle
    return replace(
        f,
        order_bundle=replace(
            b,
            algorithm_bundle=alg,
            profile=replace(b.profile, feedback_latency_ns=delay),
        ),
    )


@pytest.mark.parametrize("delay", [0, 1, 2, 3])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("target", [1, 2, 3])
@pytest.mark.parametrize("late,extra", [(False, False), (True, False), (False, True)])
def test_partial_profit_gap_releases_only_uncommitted_inventory(
    side, oco, target, late, extra, delay
):
    result = run(_case(side, oco, target, late, extra, delay))
    # Parent filled three of five. One TP lot has already closed.
    expected = [(100, 6, 3, 100), (101, 16, 1, 100 + 10 * side)]
    first = 3 - target
    if first:
        expected.append((102, 26, first, 100 - 15 * side))
    if target > 1:
        if oco == "trigger":
            # Reuse after t21 + cancel latency 2 + feedback + submission 2.
            if 25 + delay <= 26 or late or extra:
                at, move = (
                    (26, -15) if 25 + delay <= 26 else ((36, -16) if late else (46, 11))
                )
                expected.append(
                    (102 + int(first > 0), at, target - 1, 100 + move * side)
                )
        elif target == 2 and (late or extra):
            # After the first stop fill the TP is canceled. The released
            # lot needs fresh liquidity, even on a recovery above the TP.
            expected.append(
                (103, 36 if late else 46, 1, 100 + (-16 if late else 11) * side)
            )
        elif target == 3 and extra:
            expected.append((101, 46, 2, 100 + 11 * side))
    actual = [
        (r["order_id"], r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(result)
    ]
    assert actual == expected
    assert [r["side"] for r in fills(result)] == [side] + [-side] * (len(expected) - 1)
    assert [
        (r["order_id"], r["economic_at"])
        for r in reports(result)
        if r["report_kind"] == 7
    ] == (
        [(100, 23)]
        + (
            [(101, 23 if oco == "trigger" else 28 + delay)]
            if target > 1 and (oco == "trigger" or first)
            else []
        )
    )
    held = 3 - sum(q for _, _, q, _ in expected[1:])
    assert result.native.position_lots.tolist() == [side * held]
    realized = sum(side * q * (px - 100) for _, _, q, px in expected[1:])
    assert sum(balances(result)[0, 1][:2]) == result.nav == 20000 + realized
    working = [(r["order_id"], r["working"]) for r in orders(result) if r["working"]]
    waiting = (
        (102 + int(first > 0)) if oco == "trigger" else (101 if target == 3 else 103)
    )
    assert working == ([(waiting, held)] if held else [])
    if target == 3 and oco == "fill":
        assert all(r["order_id"] in (100, 101) for r in commands(result))
