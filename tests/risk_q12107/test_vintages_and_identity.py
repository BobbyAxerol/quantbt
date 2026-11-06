"""Input qualification and recomputation, independent of display numeraire."""

from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialInstrument, FinancialOpeningReservation
from quantbt.core.risk import MarginParameters, RiskCommitment, RiskObligation, RiskPlanner

from .support import (
    AT, action, actual, balance, endpoint, fill, linear_request, liquidity, operation,
    price, profile, public, request, scenario, schedule, values, with_risk,
)


@pytest.mark.parametrize("condition", ["missing", "future_effective", "future_known", "stale", "venue_exact", "missing_schedule", "missing_scenarios"])
def test_unqualified_profile_never_becomes_zero_margin_or_gross_fallback(condition):
    policy = profile()
    profiles = (policy,)
    if condition == "missing":
        profiles = ()
    elif condition == "future_effective":
        profiles = (replace(policy, effective_at=AT + 1),)
    elif condition == "future_known":
        profiles = (replace(policy, available_at=AT + 1),)
    elif condition == "stale":
        profiles = (replace(policy, effective_at=0, available_at=0, maximum_age_ns=AT - 1),)
    elif condition == "venue_exact":
        profiles = (replace(policy, method="venue_exact"),)
    elif condition == "missing_schedule":
        profiles = (replace(policy, collateral=()),)
    elif condition == "missing_scenarios":
        profiles = (replace(policy, method="scenario"),)
    req = with_risk(linear_request(cash=1000), profiles=profiles)
    result, risk = public(req)
    row = actual(risk)
    assert row["status"] == risk["actual"]["status"] == "Unavailable"
    assert row["flags"]["unavailable"] is True and row["issues"]
    if condition == "missing_schedule":
        assert row["eligible_collateral"] is None
    else:
        assert row["initial_margin"] is None and row["maintenance_margin"] is None
    assert row["initial_shortfall"] is None and row["maintenance_shortfall"] is None
    assert result.native.position_lots.tolist() == [2]


def test_exact_profile_age_and_effective_known_frontier_are_eligible():
    policy = profile(effective_at=0, available_at=AT, maximum_age_ns=AT)
    _, risk = public(with_risk(linear_request(cash=1000), profiles=(policy,)))
    assert actual(risk)["status"] == "SolventAndLiquid"
    values(actual(risk), initial_margin=40, maintenance_margin=20)


@pytest.mark.parametrize("slot", ["mark", "fx"])
@pytest.mark.parametrize("condition", ["missing", "future_economic", "future_known", "stale"])
def test_base_frame_unavailable_inputs_are_null_not_fabricated_risk(slot, condition):
    req = request(fx=(1, 2), instruments=(FinancialInstrument(1, "1"),), marks=(100,),
        opening_balances=(balance(available=0), balance(currency=1, available=1000)),
        opening_positions=((0, 0, 2, 100.0, 0),))
    valid = req.risk_request.frame.marks[0] if slot == "mark" else req.risk_request.frame.fx[1]
    invalid = None
    if condition == "future_economic":
        invalid = replace(valid, economic_at=AT + 1, available_at=AT + 1)
    elif condition == "future_known":
        invalid = replace(valid, available_at=AT + 1)
    elif condition == "stale":
        invalid = replace(valid, economic_at=0, available_at=0, maximum_age_ns=AT - 1)
    frame = replace(req.risk_request.frame,
        **({"marks": (invalid,)} if slot == "mark" else {"fx": (price(1), invalid)}))
    _, risk = public(with_risk(req, frame=frame))
    row = actual(risk)
    assert row["status"] == "Unavailable" and row["issues"]
    assert row["initial_margin"] is None and row["maintenance_margin"] is None
    assert row["initial_shortfall"] is None and row["maintenance_shortfall"] is None


@pytest.mark.parametrize("slot", ["mark", "fx"])
@pytest.mark.parametrize("condition", ["missing", "future", "stale"])
def test_unavailable_scenario_invalidates_scenario_margin_without_hiding_good_path(slot, condition):
    good = scenario(201, (80,), fx=(1, 2))
    source = good.frame.marks[0] if slot == "mark" else good.frame.fx[1]
    bad_price = None if condition == "missing" else replace(source,
        economic_at=AT + 1 if condition == "future" else 0,
        available_at=AT + 1 if condition == "future" else 0,
        maximum_age_ns=100 if condition == "future" else AT - 1)
    bad = replace(good, scenario_id=202, frame=replace(good.frame,
        **({"marks": (bad_price,)} if slot == "mark" else {"fx": (price(1), bad_price)})))
    req = request(fx=(1, 2), instruments=(FinancialInstrument(1, "1"),), marks=(100,),
        opening_balances=(balance(available=0), balance(currency=1, available=1000)),
        opening_positions=((0, 0, 2, 100.0, 0),),
        profiles=(profile(currencies=2, method="scenario", margin=MarginParameters(1, 0.5)),), scenarios=(bad, good))
    _, risk = public(req)
    row = actual(risk)
    assert row["status"] == "Unavailable" and row["initial_margin"] is None
    assert row["maintenance_margin"] is None
    assert [item["scenario_id"] for item in row["scenarios"]] == [202, 201]
    for key in ("nav", "eligible_collateral", "nav_loss", "collateral_loss", "loss"):
        assert row["scenarios"][0][key] is None
    values(row["scenarios"][1], nav=1920, eligible_collateral=1920, nav_loss=80, collateral_loss=80, loss=80)


def test_unavailable_priority_retains_negative_nav_and_currency_shortfall_flags():
    req = request(opening_balances=(balance(available=-20),),
        profiles=(profile(effective_at=AT + 1),), obligations=(RiskObligation(203, 0, 0, 100, AT, AT),))
    _, risk = public(req)
    row = actual(risk)
    assert row["status"] == "Unavailable"
    values(row, nav=-20, currency_shortfall_risk_value=21)
    assert row["flags"]["unavailable"] is True
    assert row["flags"]["negative_nav"] is True and row["flags"]["currency_shortfall"] is True


def test_display_numeraire_invariance_and_true_fx_change_are_different_controls():
    req = request(fx=(1, 2), opening_balances=(balance(available=100), balance(currency=1, available=50)))
    owner = endpoint()
    original, original_risk = public(req, owner)
    # Reporting currency1: display FX(.5,1), but risk currency0 and frame(1,2).
    display = replace(req, reporting_currency=1, fx=(price(0.5), price(1)))
    translated, translated_risk = public(display, owner)
    assert translated_risk == original_risk
    values(actual(original_risk), nav=200, eligible_collateral=200)
    assert original.nav == 200 and translated.nav == 100
    economic = with_risk(replace(req, fx=(price(1), price(3))),
        frame=replace(req.risk_request.frame, fx=(price(1), price(3))))
    _, changed_risk = public(economic, owner)
    values(actual(changed_risk), nav=250, eligible_collateral=250)
    assert changed_risk != original_risk


@pytest.mark.parametrize("change", ["profile_revision", "profile_content", "mark", "fx", "interest", "reservation", "due", "commitment"])
def test_single_input_mutation_matches_fresh_full_recomputation(change):
    req = request()
    changed = req
    expected_nav, expected_collateral, expected_available = 100, 100, 10000
    if change.startswith("profile"):
        revision = 2 if change == "profile_revision" else 1
        changed = with_risk(req, profiles=(profile(revision=revision, collateral=(schedule(factor=0.5),)),))
        expected_collateral = 50
    elif change == "mark":
        req = linear_request(cash=100, lots=1)
        changed = with_risk(replace(req, marks=(price(110),)), frame=replace(req.risk_request.frame, marks=(price(110),)))
        expected_nav = expected_collateral = 110
    elif change == "fx":
        req = request(fx=(1, 1), opening_balances=(balance(available=0), balance(currency=1, available=100)))
        changed = with_risk(replace(req, fx=(price(1), price(2))), frame=replace(req.risk_request.frame, fx=(price(1), price(2))))
        expected_nav = expected_collateral = 200
        expected_available = 0
    elif change == "interest":
        changed = replace(req, opening_balances=(balance(interest=1),))
        expected_nav = expected_collateral = 99
    elif change == "reservation":
        changed = replace(req, opening_balances=(balance(available=40, reserved=60),),
            opening_reservations=(FinancialOpeningReservation(301, 0, 11, 12, ((0, 6000),)),))
        expected_available = 4000
    elif change == "due":
        changed = with_risk(req, obligations=(RiskObligation(302, 0, 0, 10100, AT, AT),))
    elif change == "commitment":
        pending = RiskCommitment(303, 0, (operation(1303, "fee", (0,), fees=((0, 100, 2303),)),))
        changed = with_risk(req, commitments=(pending,))
    owner = endpoint()
    _, before = public(req, owner)
    _, reused = public(changed, owner)
    _, fresh = public(changed)
    assert reused == fresh
    values(actual(reused), nav=expected_nav, eligible_collateral=expected_collateral)
    assert liquidity(actual(reused))["available_count"] == expected_available
    if change == "due":
        values(actual(reused), currency_shortfall_risk_value=1)
        values(actual(before), currency_shortfall_risk_value=0)
    elif change == "commitment":
        values(reused["projected"]["snapshot"]["units"][0], nav=99, eligible_collateral=99)
        values(before["projected"]["snapshot"]["units"][0], nav=100)
    else:
        assert reused != before


def test_same_scenario_id_with_changed_content_recomputes_loss():
    req = with_risk(linear_request(cash=1000),
        profiles=(profile(method="scenario", margin=MarginParameters(1, 0.5)),), scenarios=(scenario(401, (80,)),))
    changed = with_risk(req, scenarios=(scenario(401, (90,)),))
    owner = endpoint()
    _, before = public(req, owner)
    _, after = public(changed, owner)
    _, fresh = public(changed)
    assert after == fresh
    values(actual(before), initial_margin=40, maintenance_margin=20)
    values(actual(after), initial_margin=20, maintenance_margin=10)
    values(actual(after)["scenarios"][0], nav=980, loss=20)


def test_changed_planner_budget_does_not_reuse_exhausted_candidate_report():
    candidate = action(402, (fill(2402, 0, -1),))
    req = with_risk(linear_request(), planner=RiskPlanner(0, (candidate,)))
    changed = with_risk(req, planner=RiskPlanner(1, (candidate,)))
    owner = endpoint()
    _, before = public(req, owner)
    _, after = public(changed, owner)
    _, fresh = public(changed)
    assert after == fresh
    assert before["planner"]["attempted"] == 0 and before["planner"]["ranked_action_ids"] == []
    assert after["planner"]["attempted"] == 1 and after["planner"]["ranked_action_ids"] == [402]
