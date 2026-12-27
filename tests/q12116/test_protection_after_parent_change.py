"""Actual-fill protection, cancel latency, and the recorded V2 refusal boundary."""

from dataclasses import replace

import pytest

from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.core.financial_replay import FinancialOperation
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    fills,
    observation,
    opportunity,
    request,
    run,
    task,
    template,
)
from tests.q12116.test_oma_actual_fill_bracket import bracket_request
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_recorded_algorithm_contract import bundle, report


def bracket(
    oco="fill", locus="native", feedback=0, late=0, partial=4, as_of=55, split=False
):
    base = bracket_request("first_fill").order_bundle.algorithm_bundle.tasks[0].policy
    tp = replace(base.take_profits[0], quantity=QuantitySpecV1("share", 3, 5))
    policy = replace(base, take_profits=(tp,), oco=oco)
    spec = task(policy, place=template(demand_count=12), locus=locus)
    obs = (observation(1, 10, 110), observation(2, 20, 90))
    ops = [opportunity(1, 3, 10), opportunity(2, 12, partial, side=-1, price=110)]
    if late:
        ops.append(opportunity(3, 21, late))
    ops.append(opportunity(4, 22, 1 if split else 20, side=-1, price=90))
    ops.extend(
        opportunity(i, at, 20, side=-1, price=90)
        for i, at in enumerate([32, 43, 51], start=5)
    )
    return replace(
        request(
            spec,
            observations=obs,
            opportunities=tuple(ops),
            cancel_latency=4,
            feedback_latency=feedback,
        ),
        as_of=as_of,
    )


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("locus", ["native", "client"])
@pytest.mark.parametrize("late", [0, 1, 2])
@pytest.mark.parametrize("partial", [1, 4, 6])
@pytest.mark.parametrize("feedback", [0, 2])
@pytest.mark.parametrize("split", [True, False])
def test_partial_profit_and_parent_fill_in_stop_cancel_window(
    oco, locus, late, partial, feedback, split
):
    out = run(charged(bracket(oco, locus, feedback, late, partial, split=split), 1))
    entry = 10 + (late if locus == "client" else 0)
    rows = fills(out)
    inventory = 0
    for row in rows:
        inventory += row["side"] * row["fill_delta_lots"]
        assert 0 <= inventory <= entry
    assert sum(r["fill_delta_lots"] for r in rows if r["side"] == 1) == entry
    profits = sum(r["fill_delta_lots"] for r in rows if r["fill_price_ticks"] == 110)
    assert profits == partial
    stops = [r for r in rows if r["fill_price_ticks"] == 90]
    assert sum(r["fill_delta_lots"] for r in stops) == entry - partial
    assert all(r["economic_at"] >= 20 for r in stops)
    assert all(
        r["reduce_only"]
        for r in commands(out)
        if r["command_kind"] == 0 and r["side"] == -1
    )
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(rows)
    assert inventory == 0
    assert balances(out)[0, 1][:2] == (0, 0)
    expected = 20000 + 10 * (2 * partial - entry) - len(rows)
    assert balances(out)[0, 0][:2] == (expected, 0)
    assert out.nav == expected


@pytest.mark.parametrize("order", [100, 101, 102])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("lots", [0, 2, 4])
def test_actual_fill_recorded_profile_rejects_revision_before_any_posting(
    order, mode, lots
):
    original = report(order_id=order)
    if mode == "cumulative":
        original = replace(
            original, mode=mode, fill_id=None, price_ticks=None, cumulative_sequence=1
        )
    op = original.operation
    new = replace(op, revision=1, available_at=30, payload=(0, 0, lots))
    corr = FinancialOperation(
        31,
        op.source_event_id,
        "correction",
        (op.operation_id,),
        op.economic_at,
        30,
        revision=1,
        replacement=new,
    )
    revised = replace(
        original,
        report_id=18,
        report_revision=1,
        previous_report_id=17,
        quantity_lots=lots,
        event_id=32,
        source_id=32,
        available_at=30,
        received_at=35,
        operation=corr,
    )
    with pytest.raises(ValueError, match="does not support report corrections"):
        bundle(
            profile=replace(bundle().profile, report_mode=mode),
            recorded_reports=(original, revised),
        )


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("late", [0, 1])
@pytest.mark.parametrize("cut", [20, 21, 22, 23, 24, 32])
def test_stp_cancellation_cannot_exhaust_actions_before_entry_ack(oco, late, cut):
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from tests.algorithms_q12110.test_q12110_public import reports
    from tests.q12116.test_order_funding_collisions import restart

    f = charged(bracket(oco, "client", 0, late), 1)
    from quantbt.core.carry import CarryBundle
    from quantbt.core.financial_audit import (
        FinancialAuditedReplayRequestV2,
        FinancialAuditPlanV1,
    )

    f = FinancialAuditedReplayRequestV2.from_financial(
        replace(f, carry_bundle=CarryBundle(())),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0,
            maximum_operations=256,
            maximum_cash_postings=1024,
            maximum_position_postings=64,
            maximum_state_cells=256,
            maximum_auxiliary_rows=4096,
        ),
    )

    def req(at):
        b = f.order_bundle
        return FinancialExecutionRequestV1(
            financial=replace(
                f,
                as_of=at,
                order_bundle=replace(
                    b,
                    opportunities=tuple(
                        op for op in b.opportunities if op.available_at <= at
                    ),
                ),
            )
        )

    out = restart(req(cut), req(f.as_of))
    rows = reports(out)
    assert any(
        r["reason"] == "STP_CANCEL_TAKER" and r["economic_at"] == 22 for r in rows
    )
    assert any(
        r["order_id"] == 100 and r["report_kind"] == 7 and r["received_at"] == 24
        for r in rows
    )
    assert not any(
        22 <= r["requested_at"] < 24 and r["command_kind"] == 0 for r in commands(out)
    )
    assert sum(x["fill_delta_lots"] for x in fills(out, side=-1)) == 10 + late
    assert balances(out)[0, 1][:2] == (0, 0)
    assert balances(out)[0, 0][:2] == (19980 - 10 * late - len(fills(out)), 0)
    assert rows == reports(run(f))
