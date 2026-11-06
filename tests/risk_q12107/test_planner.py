"""Bounded candidate ordering, true fee currencies and no execution side effects."""

from dataclasses import replace
import pytest

from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument
from quantbt.core.risk import (
    RiskActionCapacity, RiskBorrowTerms, RiskCommitment, RiskCredit,
    RiskObligation, RiskPlanner,
)

from .support import (
    AT, accounted_preview, action, action_result, actual, balance, balances,
    fill, linear_request, operation, public, request, values,
    with_risk,
)


def test_rank_maintenance_reduction_then_actual_fee_cost_then_stable_id():
    # Actual C10/MM20 gives deficit10. Closing one costs fee f, so preview
    # C=10-f, MM10 and deficit=f: improvement=10-f, not gross MM reduction10.
    candidates = tuple(action(identifier,
        (fill(1000 + identifier, 0, -1, fees=((0, fee_count, 2000 + identifier),)),))
        for identifier, fee_count in ((13, 100), (12, 200), (11, 100)))
    req = with_risk(linear_request(), planner=RiskPlanner(3, candidates))
    result, risk = public(req)
    planner = risk["planner"]
    assert planner["status"] == "Planned"
    assert planner["ranked_action_ids"] == [11, 13, 12]
    assert planner["restrict_new_risk"] == [0]
    assert planner["attempted"] == planner["retry_budget"] == 3
    for candidate, fee in zip(candidates, (1, 2, 1), strict=True):
        observed = action_result(risk, candidate.action_id)
        assert observed["disposition"] == "Ranked"
        values(observed, maintenance_deficit_reduction=10 - fee,
               currency_shortfall_reduction=0, actual_fee_cost=fee)
        values(observed["preview"]["units"][0], nav=10 - fee, eligible_collateral=10 - fee,
               maintenance_margin=10, maintenance_shortfall=fee)
        accounted_preview(req, candidate, observed["preview"])
    assert result.native.position_lots.tolist() == [2]
    assert balances(result.native)[(0, 0)][0] == 1000


def test_fee_cost_breaks_tie_after_deficit_has_been_fully_eliminated():
    # Closing both eliminates MM. Both feasible candidates remove deficit10,
    # so actual fee cost, not input order or larger action ID, breaks the tie.
    expensive = action(21, (fill(1021, 0, -2, fees=((0, 200, 2021),)),))
    cheap = action(22, (fill(1022, 0, -2, fees=((0, 100, 2022),)),))
    req = with_risk(linear_request(), planner=RiskPlanner(2, (expensive, cheap)))
    _, risk = public(req)
    assert risk["planner"]["ranked_action_ids"] == [22, 21]
    for identifier, fee in ((21, 2), (22, 1)):
        values(action_result(risk, identifier), maintenance_deficit_reduction=10, actual_fee_cost=fee)


def test_explicit_priority_precedes_greater_maintenance_reduction():
    first = action(31, (fill(1031, 0, -1, fees=((0, 200, 2031),)),), priority=0)
    better = action(32, (fill(1032, 0, -2),), priority=1)
    req = with_risk(linear_request(), planner=RiskPlanner(2, (better, first)))
    _, risk = public(req)
    assert risk["planner"]["ranked_action_ids"] == [31, 32]
    values(action_result(risk, 31), maintenance_deficit_reduction=8)
    values(action_result(risk, 32), maintenance_deficit_reduction=10)


def test_currency_shortfall_reduction_precedes_fee_cost_when_maintenance_ties():
    # Currency1 FX2: buy10 currency0 with5 currency1, fee1 currency1 costs2
    # risk units. Buy5 with2.5 currency1 has no fee but repairs only half the gap.
    full = action(41, (operation(1041, "spot_fill", (0, 0, 1, 1000), price_value="0.5",
                                fees=((1, 100, 2041),)),), kind="hedge")
    half = action(42, (operation(1042, "spot_fill", (0, 0, 1, 500), price_value="0.5"),), kind="hedge")
    req = request(fx=(1, 2), opening_balances=(balance(available=0), balance(currency=1, available=20)),
        obligations=(RiskObligation(1, 0, 0, 1000, AT, AT),), planner=RiskPlanner(2, (half, full)))
    result, risk = public(req)
    assert risk["planner"]["ranked_action_ids"] == [41, 42]
    for candidate, reduction, fee in ((full, 10, 2), (half, 5, 0)):
        row = action_result(risk, candidate.action_id)
        values(row, maintenance_deficit_reduction=0, currency_shortfall_reduction=reduction, actual_fee_cost=fee)
        accounted_preview(req, candidate, row["preview"])
    assert balances(result.native)[(0, 0)][0] == 0
    assert balances(result.native)[(0, 1)][0] == 2000


@pytest.mark.parametrize("capacity", [0, 1])
def test_capacity_is_exact_absolute_lots_not_reduce_only_permission(capacity):
    candidate = action(51, (fill(1051, 0, -2),), capacities=(RiskActionCapacity(1051, capacity),))
    req = with_risk(linear_request(), planner=RiskPlanner(1, (candidate,)))
    result, risk = public(req)
    assert action_result(risk, 51)["disposition"] == "RejectedCapacity"
    assert risk["planner"]["status"] == "Stalled"
    assert result.native.position_lots.tolist() == [2]


def test_exact_capacity_boundary_accepts_without_executing():
    candidate = action(52, (fill(1052, 0, -2),), capacities=(RiskActionCapacity(1052, 2),))
    req = with_risk(linear_request(), planner=RiskPlanner(1, (candidate,)))
    result, risk = public(req)
    row = action_result(risk, 52)
    assert row["disposition"] == "Ranked"
    values(row, maintenance_deficit_reduction=10, actual_fee_cost=0)
    accounted_preview(req, candidate, row["preview"])
    assert result.native.position_lots.tolist() == [2]


def test_cannot_improve_one_partition_by_worsening_another():
    candidate = action(61, (fill(1061, 0, -4), fill(1062, 0, 2, account=1)), kind="hedge")
    req = request(accounts=(0, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=10), balance(account=1, available=10)),
        opening_positions=((0, 0, 4, 100.0, 0),), planner=RiskPlanner(1, (candidate,)))
    _, risk = public(req)
    values(actual(risk, 0), maintenance_shortfall=30)
    values(actual(risk, 1), maintenance_shortfall=0)
    assert action_result(risk, 61)["disposition"] == "RejectedWorsensMaintenance"
    assert risk["planner"]["ranked_action_ids"] == []
    # Aggregate deficit would improve30 -> 10; that does not authorize account1.
    _, accounted = public(with_risk(replace(req, operations=candidate.operations), planner=None))
    values(actual(accounted, 0), maintenance_shortfall=0)
    values(actual(accounted, 1), maintenance_shortfall=10)


def test_new_fee_currency_shortfall_rejects_otherwise_improving_action():
    candidate = action(71, (fill(1071, 0, -1, fees=((1, 100, 2071),)),))
    req = request(fx=(1, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=10), balance(currency=1, available=2)),
        opening_positions=((0, 0, 2, 100.0, 0),),
        obligations=(RiskObligation(2, 0, 1, 200, AT, AT),), planner=RiskPlanner(1, (candidate,)))
    result, risk = public(req)
    values(actual(risk), maintenance_shortfall=8, currency_shortfall_risk_value=0)
    assert action_result(risk, 71)["disposition"] == "RejectedNewCurrencyShortfall"
    assert balances(result.native)[(0, 1)][0] == 200


def test_quote_rich_but_actual_third_fee_currency_empty_fails_financial_preview():
    candidate = action(72, (fill(1072, 0, -1, fees=((1, 1, 2072),)),))
    req = request(fx=(1, 2), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=10), balance(currency=1, available=0)),
        opening_positions=((0, 0, 2, 100.0, 0),), planner=RiskPlanner(1, (candidate,)))
    result, risk = public(req)
    assert action_result(risk, 72)["disposition"] == "RejectedFinancialApply"
    assert risk["planner"]["status"] == "Stalled"
    assert result.native.position_lots.tolist() == [2]
    assert balances(result.native)[(0, 1)][0] == 0


@pytest.mark.parametrize("budget", [0, 1, 2])
def test_retry_budget_bounds_attempts_and_never_recursively_executes(budget):
    candidates = (action(81, (fill(1081, 0, -1),)), action(82, (fill(1082, 0, -2),)))
    req = with_risk(linear_request(), planner=RiskPlanner(budget, candidates))
    result, risk = public(req)
    planner = risk["planner"]
    assert planner["retry_budget"] == budget and planner["attempted"] == budget
    dispositions = [row["disposition"] for row in planner["actions"]]
    assert dispositions.count("RetryBudgetExhausted") == 2 - budget
    assert len(planner["ranked_action_ids"]) == budget
    assert result.native.position_lots.tolist() == [2]
    assert balances(result.native)[(0, 0)][0] == 1000


def test_restrict_and_cancel_are_instructions_not_fills_or_reservation_releases():
    pending = RiskCommitment(91, 0, (fill(1091, 0, 1),), initial_charge=2, maintenance_charge=1)
    req = with_risk(linear_request(), commitments=(pending,), planner=RiskPlanner(3))
    result, risk = public(req)
    planner = risk["planner"]
    assert planner["status"] == "Stalled"
    assert planner["restrict_new_risk"] == [0] and planner["cancel_commitments"] == [91]
    assert planner["ranked_action_ids"] == [] and planner["attempted"] == 0
    values(actual(risk), initial_margin=42, maintenance_margin=21, maintenance_shortfall=11)
    assert result.native.position_lots.tolist() == [2]
    assert balances(result.native)[(0, 0)][0] == 1000


@pytest.mark.parametrize("condition", ["bounded", "capacity", "missing", "future", "stale"])
def test_borrow_requires_qualified_explicit_bounded_credit(condition):
    candidate = action(101, (operation(1101, "borrow", (0, 0, 1000)),), kind="borrow")
    terms = RiskBorrowTerms("0.01", "per_period", 10, 0, 1000, 0, AT, 100)
    if condition == "capacity":
        terms = replace(terms, capacity=999)
    elif condition == "future":
        terms = replace(terms, available_at=AT + 1)
    elif condition == "stale":
        terms = replace(terms, available_at=0, maximum_age_ns=AT - 1)
    credits = () if condition == "missing" else (RiskCredit(0, 0, terms),)
    req = request(fx=(1, 1), opening_balances=(balance(available=0), balance(currency=1, available=100)),
        obligations=(RiskObligation(3, 0, 0, 1000, AT, AT),), planner=RiskPlanner(1, (candidate,), credits))
    result, risk = public(req)
    row = action_result(risk, 101)
    if condition == "bounded":
        assert row["disposition"] == "Ranked"
        values(row, maintenance_deficit_reduction=0, currency_shortfall_reduction=10, actual_fee_cost=0)
        values(row["preview"]["units"][0], nav=100, eligible_collateral=100, currency_shortfall_risk_value=0)
        accounted_preview(req, candidate, row["preview"])
    else:
        assert row["disposition"] == "RejectedCredit"
        assert risk["planner"]["ranked_action_ids"] == []
    assert balances(result.native)[(0, 0)] == [0, 0, 0, 0, 0, 0, 0]


def test_credit_never_overrides_native_static_principal_capacity():
    candidate = action(102, (operation(1102, "borrow", (0, 0, 1000)),), kind="borrow")
    terms = RiskBorrowTerms("0", "per_period", 10, 0, 1000, 0, AT, 100)
    req = request(fx=(1, 1), currencies=(FinancialCurrency("0.01", principal_limit=999), FinancialCurrency("0.01")),
        opening_balances=(balance(available=0), balance(currency=1, available=100)),
        obligations=(RiskObligation(4, 0, 0, 1000, AT, AT),),
        planner=RiskPlanner(1, (candidate,), (RiskCredit(0, 0, terms),)))
    result, risk = public(req)
    assert action_result(risk, 102)["disposition"] != "Ranked"
    assert risk["planner"]["status"] == "Stalled" and risk["planner"]["ranked_action_ids"] == []
    assert balances(result.native)[(0, 0)][3] == 0


def test_no_improvement_is_stalled_not_a_successful_policy_run():
    candidate = action(111, (fill(1111, 0, -1, fees=((0, 1000, 2111),)),))
    req = with_risk(linear_request(), planner=RiskPlanner(1, (candidate,)))
    _, risk = public(req)
    # Fee10 removes all collateral; MM falls20 -> 10, deficit stays10.
    assert action_result(risk, 111)["disposition"] == "RejectedNotImproving"
    assert risk["planner"]["status"] == "Stalled" and risk["planner"]["ranked_action_ids"] == []


def test_recorded_loss_and_negative_nav_survive_empty_planner_unchanged():
    req = linear_request(cash=10, lots=1, operations=(fill(1201, 0, -1, at_price=70),))
    req = with_risk(req, planner=RiskPlanner(3))
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=-20, eligible_collateral=-20, gross_exposure=0,
           initial_margin=0, maintenance_margin=0, initial_shortfall=20, maintenance_shortfall=20)
    assert row["status"] == risk["actual"]["status"] == "BankruptOrUnresolvedDeficit"
    assert row["flags"]["negative_nav"] and row["flags"]["margin_breach"]
    assert risk["planner"]["status"] == "Stalled"
    assert risk["planner"]["attempted"] == 0 and risk["planner"]["ranked_action_ids"] == []
    assert result.native.position_lots.tolist() == [0]
    assert balances(result.native)[(0, 0)] == [-2000, 0, 0, 0, 0, 0, 0]
