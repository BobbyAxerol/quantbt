"""Malformed bundles fail explicitly before any fictitious financial result."""

from dataclasses import replace

import pytest

from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskActionCapacity,
    RiskCommitment, RiskObligation, RiskPlanner,
)

from .support import AT, action, endpoint, fill, linear_request, operation, profile, public, request, scenario, values, with_risk


@pytest.mark.parametrize("tiers,mode", [
    ((), "marginal"),
    ((CollateralTier(100, 1),), "marginal"),
    ((CollateralTier(None, 1), CollateralTier(100, 0.5)), "marginal"),
    ((CollateralTier(100, 1), CollateralTier(100, 0.5), CollateralTier(None, 0.25)), "marginal"),
    ((CollateralTier(200, 1), CollateralTier(100, 0.5), CollateralTier(None, 0.25)), "marginal"),
    ((CollateralTier(0, 1), CollateralTier(None, 0.5)), "marginal"),
    ((CollateralTier(float("inf"), 1), CollateralTier(None, 0.5)), "marginal"),
    ((CollateralTier(float("nan"), 1), CollateralTier(None, 0.5)), "marginal"),
    ((CollateralTier(None, -0.01),), "marginal"),
    ((CollateralTier(None, 1.01),), "marginal"),
    ((CollateralTier(None, float("nan")),), "marginal"),
    ((CollateralTier(None, 1),), "invented_mode"),
])
def test_invalid_collateral_schedule_is_not_sanitized(tiers, mode):
    policy = profile(collateral=(CollateralSchedule(0, tiers, mode),))
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=request(profiles=(policy,)))


@pytest.mark.parametrize("margin", [
    MarginParameters(-0.01, 0),
    MarginParameters(0.1, 0.2),
    MarginParameters(0.2, -0.01),
    MarginParameters(0.2, 0.1, initial_floor=-1),
    MarginParameters(0.2, 0.1, initial_floor=1, maintenance_floor=2),
    MarginParameters(0.2, 0.1, initial_addon=-1),
    MarginParameters(0.2, 0.1, initial_addon=1, maintenance_addon=2),
    MarginParameters(float("nan"), 0.1),
    MarginParameters(0.2, float("inf")),
])
@pytest.mark.parametrize("method", ["gross", "scenario"])
def test_invalid_rates_scales_floors_and_addons_are_not_clamped(margin, method):
    policy = profile(method=method, margin=margin)
    req = request(profiles=(policy,), scenarios=(scenario(1),))
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=req)


@pytest.mark.parametrize("change", ["currency", "frontier", "fx_width", "mark_width", "negative_factor", "nan_factor", "factor_width", "duplicate_id"])
def test_scenario_must_share_frontier_currency_and_dense_instrument_map(change):
    shock = scenario(1)
    if change == "currency":
        shock = replace(shock, frame=replace(shock.frame, risk_currency=1))
    elif change == "frontier":
        shock = replace(shock, frame=replace(shock.frame, as_of=AT + 1))
    elif change == "fx_width":
        shock = replace(shock, frame=replace(shock.frame, fx=()))
    elif change == "mark_width":
        shock = replace(shock, frame=replace(shock.frame, marks=(shock.frame.fx[0],)))
    elif change == "negative_factor":
        shock = replace(shock, collateral_factors=(-0.01,))
    elif change == "nan_factor":
        shock = replace(shock, collateral_factors=(float("nan"),))
    elif change == "factor_width":
        shock = replace(shock, collateral_factors=())
    rows = (shock, shock) if change == "duplicate_id" else (shock,)
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=request(scenarios=rows))


@pytest.mark.parametrize("horizons", [(AT - 1,), (AT, AT), (AT + 1, AT)])
def test_horizons_are_strictly_increasing_absolute_frontiers(horizons):
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=request(horizons=horizons))


@pytest.mark.parametrize("condition", ["duplicate_profile", "negative_age", "duplicate_commitment", "negative_due", "duplicate_obligation", "negative_budget", "negative_capacity", "duplicate_action"])
def test_invalid_identity_and_capacity_inputs_are_errors(condition):
    req = request()
    if condition == "duplicate_profile":
        req = with_risk(request(accounts=(0, 1)), profiles=(profile(), profile()))
    elif condition == "negative_age":
        req = with_risk(req, profiles=(profile(maximum_age_ns=-1),))
    elif condition == "duplicate_commitment":
        packet = RiskCommitment(1, 0, (operation(2001, "fee", (0,), fees=((0, 1, 3001),)),))
        req = with_risk(req, commitments=(packet, packet))
    elif condition == "negative_due":
        req = with_risk(req, obligations=(RiskObligation(1, 0, 0, -1, AT, AT),))
    elif condition == "duplicate_obligation":
        due = RiskObligation(1, 0, 0, 1, AT, AT)
        req = with_risk(req, obligations=(due, due))
    elif condition == "negative_budget":
        req = with_risk(req, planner=RiskPlanner(-1))
    elif condition == "negative_capacity":
        candidate = action(1, (fill(1, 0, -1),), capacities=(RiskActionCapacity(1, -1),))
        req = with_risk(linear_request(), planner=RiskPlanner(1, (candidate,)))
    elif condition == "duplicate_action":
        candidate = action(1, (fill(1, 0, -1),))
        req = with_risk(linear_request(), planner=RiskPlanner(1, (candidate, candidate)))
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=req)


def test_ninth_commitment_is_rejected_before_subset_enumeration():
    packets = tuple(RiskCommitment(index, 0,
        (operation(1000 + index, "fee", (0,), fees=((0, 1, 2000 + index),)),)) for index in range(9))
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=request(commitments=packets))


def test_257th_scenario_is_rejected_not_truncated():
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=request(scenarios=tuple(scenario(index) for index in range(257))))


def test_65th_planner_action_is_rejected_not_silently_ignored_by_zero_budget():
    candidates = tuple(action(index, (fill(1000 + index, 0, -1),)) for index in range(65))
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=with_risk(linear_request(), planner=RiskPlanner(0, candidates)))


@pytest.mark.parametrize("owner", ["commitment", "action"])
def test_packet_operation_capacity_is_64_not_an_unbounded_financial_tape(owner):
    if owner == "commitment":
        operations = tuple(operation(1000 + index, "fee", (0,), fees=((0, 1, 2000 + index),)) for index in range(65))
        req = request()
        req = with_risk(req, commitments=(RiskCommitment(1, 0, operations),))
    else:
        operations = tuple(fill(1000 + index, 0, 1 if index % 2 else -1) for index in range(65))
        capacities = tuple(RiskActionCapacity(row.operation_id, 1) for row in operations[:64])
        candidate = action(1, operations, capacities=capacities)
        req = with_risk(linear_request(), planner=RiskPlanner(0, (candidate,)))
    with pytest.raises(ValueError):
        endpoint().simulate(financial_request=req)


def test_256_scenarios_are_retained_at_the_declared_capacity():
    rows = tuple(scenario(index) for index in range(256))
    _, risk = public(request(profiles=(profile(method="scenario"),), scenarios=rows))
    observed = risk["actual"]["units"][0]["scenarios"]
    assert [row["scenario_id"] for row in observed] == list(range(256))
    for row in observed:
        values(row, nav=100, eligible_collateral=100, loss=0)


def test_64_actions_are_retained_at_zero_retry_budget():
    candidates = tuple(action(index, (fill(1000 + index, 0, -1),)) for index in range(64))
    _, risk = public(with_risk(linear_request(), planner=RiskPlanner(0, candidates)))
    assert risk["planner"]["attempted"] == 0
    assert [row["action_id"] for row in risk["planner"]["actions"]] == list(range(64))
    assert all(row["disposition"] == "RetryBudgetExhausted" for row in risk["planner"]["actions"])


def test_64_operation_commitment_uses_each_fee_once_at_capacity():
    operations = tuple(operation(1000 + index, "fee", (0,), fees=((0, 1, 2000 + index),)) for index in range(64))
    _, risk = public(request(commitments=(RiskCommitment(1, 0, operations),)))
    values(risk["actual"]["units"][0], nav=100, eligible_collateral=100)
    values(risk["projected"]["snapshot"]["units"][0], nav=99.36, eligible_collateral=99.36)
