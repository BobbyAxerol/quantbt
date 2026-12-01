"""Literal four-target protection and alternate-stop outcomes."""
from dataclasses import replace

import pytest

from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.order_algorithms import ActualFillBracket, FillProfitTarget
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import (
    assert_finances, balances, commands, fills, observation, opportunity,
    reports, request, run, scheduled, task, template,
)

from .test_physical_action_partial_cancel import _order_state


def bracket_request(activation, *, parent_fills=40, fire_stop=False):
    targets = tuple(
        FillProfitTarget(trigger=LevelSpecV1("distance_ticks", distance),
                         limit=LevelSpecV1("distance_ticks", distance),
                         quantity=QuantitySpecV1("share", 1, 4), rounding=RoundingMode.EXACT)
        for distance in (10, 20, 30, 40)
    )
    bracket = ActualFillBracket(
        activation=activation, anchor="activation_vwap", oco="fill", source="last",
        stop=LevelSpecV1("distance_ticks", 10), stop_rounding=RoundingMode.EXACT,
        take_profits=targets,
    )
    spec = task(bracket, place=template(demand_count=100))
    entries = (opportunity(1, 3, parent_fills),) if parent_fills else ()
    exits = (opportunity(2, 6, 10, side=-1, price=110),
             opportunity(3, 10, 10, side=-1, price=110))
    observations = (observation(1, 5, 110), observation(2, 9, 110))
    if fire_stop:
        exits += (opportunity(4, 13, 40, side=-1, price=90),)
        observations += (observation(3, 12, 90),)
    cancel = OrderExecutionCommand(command_id=9000, action="cancel", order_id=100)
    return request(spec, commands=(scheduled(cancel, 7),),
                   opportunities=entries + exits, observations=observations)


@pytest.mark.parametrize("activation,expected_clock", [
    ("first_fill", 6), ("parent_terminal_with_fill", 10),
])
def test_four_profit_quotas_use_40_actual_lots_and_close_only_the_due_target(activation, expected_clock):
    result = run(bracket_request(activation))
    parent = result.summary()["algorithms"]["tasks"][0]
    state = parent["contingent_bracket"]
    assert (state["requested_lots"], state["activation_lots"], state["quota_basis_lots"]) == (100, 40, 40)
    assert state["anchor_numerator"] == 4000 and state["anchor_denominator"] == 40
    assert state["resolved"]["stop_ticks"] == 90
    assert [(row["trigger_ticks"], row["lots"]) for row in state["resolved"]["take_profits"]] == [
        (110, 10), (120, 10), (130, 10), (140, 10),
    ]
    assert [(row["economic_at"], row["fill_price_ticks"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(expected_clock, 110, 10)]
    assert parent["counts"]["actual_exit_fill_lots"] == 10
    assert_finances(result, quote=17100, base=30)


def test_alternate_stop_closes_only_30_lots_after_the_first_actual_profit_fill():
    result = run(bracket_request("first_fill", fire_stop=True))
    assert [(row["economic_at"], row["fill_price_ticks"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(6, 110, 10), (13, 90, 30)]
    stop = next(row for row in commands(result)
                if row["command_kind"] == 0 and row["side"] == -1 and row["requested_at"] == 12)
    assert stop["demand_count"] == 30 and stop["reduce_only"]
    assert_finances(result, quote=19800, base=0)


@pytest.mark.parametrize("activation,parent_fills", [
    ("full_fill", 40), ("first_fill", 0), ("parent_terminal_with_fill", 0),
])
def test_canceled_parent_without_the_required_fills_has_no_protection(activation, parent_fills):
    result = run(bracket_request(activation, parent_fills=parent_fills, fire_stop=True))
    state = result.summary()["algorithms"]["tasks"][0]["contingent_bracket"]
    assert state["activated_at"] is None and state["resolved"] is None
    assert fills(result, side=-1) == []
    assert_finances(result, quote=20000 - parent_fills * 100, base=parent_fills)


def test_full_fill_profile_waits_for_all_100_actual_entry_lots():
    value = bracket_request("full_fill")
    bundle = value.order_bundle
    fill40, *other = bundle.opportunities
    final_entry = opportunity(5, 7, 60)
    value = replace(value, order_bundle=replace(
        bundle, opportunities=(fill40, other[0], final_entry, other[1]), scheduled_commands=()))
    result = run(value)
    state = result.summary()["algorithms"]["tasks"][0]["contingent_bracket"]
    assert (state["activated_at"], state["activation_lots"]) == (7, 100)
    assert [row["lots"] for row in state["resolved"]["take_profits"]] == [25] * 4
    assert [(row["economic_at"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(10, 10)]
    assert_finances(result, quote=11100, base=90)


def test_rejected_stop_preserves_the_live_profit_order_and_unprotected_lots():
    value = bracket_request("first_fill", fire_stop=True)
    bundle = value.order_bundle
    first, second, stop_trigger = bundle.algorithm_bundle.observations
    observations = (first, replace(second, price_ticks=120), stop_trigger)
    stop_rejection = OrderBusinessResponse(
        event_id=60, source_id=60, source_sequence=0, economic_at=13, effective_at=14,
        available_at=14, received_at=16, command_id=1003, order_id=103, revision_id=1,
        outcome="place_rejected",
    )
    value = replace(value, as_of=16, order_bundle=replace(
        bundle, algorithm_bundle=replace(bundle.algorithm_bundle, observations=observations),
        business_response_plan=OrderBusinessResponsePlan(responses=(stop_rejection,))))
    result = run(value)
    assert [(row["economic_at"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(6, 10)]
    reject, = [row for row in reports(result) if row["reason"] == "DECLARED_MODELED_PLACE_REJECTED"]
    assert (reject["order_id"], reject["economic_at"], reject["received_at"]) == (103, 14, 16)
    stop, = [row for row in commands(result) if row["command_id"] == 1003]
    assert stop["demand_count"] == 20 and stop["reduce_only"]
    assert _order_state(result, 102)[:2] == (0, 10)

    native_reject, = [
        row for row in result.native.order_execution.report_frontiers
        if row.phase == "native_report_applied" and row.report_id == reject["report_id"]
    ]
    assert native_reject.clocks == [14, 14, 16]
    assert {(account, currency): counts[:2] for account, currency, counts in native_reject.balances}[(0, 1)] == [20, 10]
    retry, = [row for row in commands(result)
              if row["command_kind"] == 0 and row["requested_at"] == 16]
    assert retry["order_id"] == 104 and retry["demand_count"] == 20 and retry["reduce_only"]
    assert _order_state(result, 104)[:2] == (0, 20)
    assert balances(result)[(0, 1)][:2] == (0, 30)
    assert_finances(result, quote=17100, base=30)


def test_late_entry_during_cancel_keeps_actual_lots_and_updates_remaining_protection_basis():
    value = bracket_request("first_fill")
    bundle = value.order_bundle
    first_entry, first_exit, _ = bundle.opportunities
    late_entry = opportunity(5, 9, 20)
    value = replace(value, as_of=13, order_bundle=replace(
        bundle, profile=replace(bundle.profile, cancel_latency_ns=5),
        opportunities=(first_entry, first_exit, late_entry),
    ))
    result = run(value)
    assert [(row["economic_at"], row["fill_delta_lots"])
            for row in fills(result, side=1)] == [(3, 40), (9, 20)]
    assert [(row["economic_at"], row["fill_delta_lots"])
            for row in fills(result, side=-1)] == [(6, 10)]
    cancellation, = [row for row in reports(result)
                     if row["order_id"] == 100 and row["report_kind"] == 7]
    assert cancellation["economic_at"] == 12
    parent = result.summary()["algorithms"]["tasks"][0]
    state = parent["contingent_bracket"]
    assert (state["activation_lots"], state["quota_basis_lots"]) == (40, 60)
    assert [row["lots"] for row in state["resolved"]["take_profits"]] == [15] * 4
    assert parent["counts"]["actual_entry_fill_lots"] - parent["counts"]["actual_exit_fill_lots"] == 50
    assert_finances(result, quote=15100, base=50)
