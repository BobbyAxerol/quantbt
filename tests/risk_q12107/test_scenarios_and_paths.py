"""Joint synthetic shocks, fixed actual Greeks and exact completion forks."""

from dataclasses import replace
from fractions import Fraction

from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.product_lifecycle import (
    ProductBundle, ProductEvent, ProductFactor, ProductProfile, ProductRiskRequest,
)
from quantbt.core.risk import MarginParameters, RiskCommitment, RiskPlanner

from .goldens import requirement, scenario_loss
from .support import (
    AT, action, action_result, actual, balance, balances, fill,
    number, operation, profile, public, request, scenario, schedule, unit, values,
)


def test_joint_opposites_cancel_common_path_but_not_independent_basis_shock():
    shocks = (scenario(11, (80, 80)), scenario(12, (80, 100)))
    params = MarginParameters(1.5, 1, initial_floor=5, maintenance_floor=2,
                              initial_addon=2, maintenance_addon=1)
    req = request(instruments=(FinancialInstrument(0, "1"),) * 2, marks=(100, 100),
        opening_balances=(balance(available=1000),),
        opening_positions=((0, 0, 1, 100.0, 0), (0, 1, -1, 100.0, 0)),
        profiles=(profile(method="scenario", margin=params),), scenarios=shocks)
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=1000, eligible_collateral=1000, gross_exposure=200,
           initial_margin=requirement(20, "1.5", 5, 2),
           maintenance_margin=requirement(20, 1, 2, 1))
    observed = {item["scenario_id"]: item for item in row["scenarios"]}
    for identifier, expected_nav in ((11, 1000), (12, 980)):
        nav_loss, collateral_loss, loss = scenario_loss(1000, 1000, expected_nav, expected_nav)
        values(observed[identifier], nav=expected_nav, eligible_collateral=expected_nav,
               nav_loss=nav_loss, collateral_loss=collateral_loss, loss=loss)
    assert result.native.position_lots.tolist() == [1, -1]
    assert result.native.position_basis.tolist() == [100.0, 100.0]


def test_one_joint_mark_fx_and_collateral_shock_not_sum_of_standalone_losses():
    # Base: wallet 100*2 + long UPL 0 = 200. Shock: (100-10)*1.5=135 NAV;
    # collateral: 100*.8*.5*1.5 - 10*1.5 = 45. Loss=max(65,115)=115.
    req = request(fx=(1, 2), instruments=(FinancialInstrument(1, "1"),), marks=(100,),
        opening_balances=(balance(available=0), balance(currency=1, available=100)),
        opening_positions=((0, 0, 1, 100.0, 0),),
        profiles=(profile(currencies=2, method="scenario", collateral=(schedule(0), schedule(1, 0.8)),
                          margin=MarginParameters(1.2, 1)),),
        scenarios=(scenario(21, (90,), (1, 1.5), factors=(1, 0.5)),))
    _, risk = public(req)
    row = actual(risk)
    values(row, nav=200, eligible_collateral=160, initial_margin=138, maintenance_margin=115)
    values(row["scenarios"][0], nav=135, eligible_collateral=45, nav_loss=65, collateral_loss=115, loss=115)


def test_collateral_only_depeg_loss_can_dominate_zero_economic_loss():
    req = request(opening_balances=(balance(available=100),),
        profiles=(profile(method="scenario", margin=MarginParameters(1, 0.5)),),
        scenarios=(scenario(22, factors=(0.25,)),))
    _, risk = public(req)
    row = actual(risk)
    values(row, nav=100, eligible_collateral=100, initial_margin=75, maintenance_margin=Fraction(75, 2))
    values(row["scenarios"][0], nav=100, eligible_collateral=25, nav_loss=0, collateral_loss=75, loss=75)


def test_short_premium_option_shock_preserves_signed_value_and_actual_cash():
    definition = ProductEvent(2000, "definition", (), 0, 0, 1, 0,
        profile=ProductProfile(0, "premium_call", 0, 0, 90, 100, 100, 100, 110, strike="100"))
    req = request(instruments=(FinancialInstrument(0, "1", product="premium", price_domain="nonnegative"),),
        marks=(5,), opening_balances=(balance(available=100),),
        opening_positions=((0, 0, -2, 5.0, 0),), product_bundle=ProductBundle((definition,)),
        profiles=(profile(method="scenario", margin=MarginParameters(1, 0.5)),),
        scenarios=(scenario(31, (15,)), scenario(32, (0,))))
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=90, eligible_collateral=90, gross_exposure=10, initial_margin=20, maintenance_margin=10)
    shock, favorable = row["scenarios"]
    values(shock, nav=70, eligible_collateral=70, nav_loss=20, collateral_loss=20, loss=20)
    values(favorable, nav=100, eligible_collateral=100, nav_loss=0, collateral_loss=0, loss=0)
    assert balances(result.native)[(0, 0)][0] == 10000
    assert result.native.position_lots.tolist() == [-2]


def test_closing_an_offset_hedge_can_increase_risk_despite_reduce_label():
    close_hedge = action(41, (fill(401, 1, 1),), kind="reduce")
    req = request(instruments=(FinancialInstrument(0, "1"),) * 2, marks=(100, 100),
        opening_balances=(balance(available=5),),
        opening_positions=((0, 0, 1, 100.0, 0), (0, 1, -1, 100.0, 0)),
        profiles=(profile(method="scenario", margin=MarginParameters(1, 1, 10, 10)),),
        scenarios=(scenario(42, (80, 80)),), planner=RiskPlanner(1, (close_hedge,)))
    result, risk = public(req)
    values(actual(risk), maintenance_margin=10, maintenance_shortfall=5)
    candidate = action_result(risk, 41)
    assert candidate["disposition"] == "RejectedWorsensMaintenance"
    assert risk["planner"]["status"] == "Stalled" and risk["planner"]["ranked_action_ids"] == []
    # The independent accounted close leaves the unhedged long, loss20 and gap15.
    _, closed = public(replace(req, operations=close_hedge.operations,
        risk_request=replace(req.risk_request, planner=None)))
    values(actual(closed), nav=5, maintenance_margin=20, maintenance_shortfall=15)
    assert result.native.position_lots.tolist() == [1, -1]


def test_actual_plus_two_pending_minus_one_does_not_rewrite_actual_greeks():
    definition = ProductEvent(2100, "definition", (), 0, 0, 1, 0,
        profile=ProductProfile(0, "linear_future", 0, 0, 90, 100, 100, 100, 110))
    factor = ProductFactor(17, "price", AT, AT, 100, (0.0,), (0.0,), (1.0,), (0.0,))
    greek_event = ProductEvent(2101, "risk", (), AT, AT, 1, 1, risk=ProductRiskRequest((factor,)))
    pending = RiskCommitment(51, 0, (fill(501, 0, -1),), initial_charge=3, maintenance_charge=1)
    req = request(instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=1000),), opening_positions=((0, 0, 2, 100.0, 0),),
        product_bundle=ProductBundle((definition, greek_event)), commitments=(pending,),
        profiles=(profile(method="scenario", margin=MarginParameters(1, 0.5)),),
        scenarios=(scenario(52, (80,)),))
    result, risk = public(req)
    values(actual(risk), nav=1000, gross_exposure=200, initial_margin=43, maintenance_margin=21)
    assert actual(risk)["position_lots"] == [[0, 2]]
    projected = risk["projected"]
    assert projected["completed_mask"] == 1 and projected["completed_commitments"] == [51]
    assert projected["rejection"] is None
    values(unit(projected["snapshot"]), nav=1000, gross_exposure=100, initial_margin=20, maintenance_margin=10)
    assert unit(projected["snapshot"])["position_lots"] == [[0, 1]]
    assert actual(risk)["currency_exposures"] == [[0, 1000.0]]
    assert [row["completed_mask"] for row in risk["completion_paths"]] == [0, 1]
    assert result.native.position_lots.tolist() == [2]
    assert result.summary()["product_risk_metadata"] == [[17, 0, 0]]
    derivative = result.summary()["product_risk_values"][0]
    number(derivative[0], 2)
    number(derivative[1], 0)
    adverse = risk["adverse"][0]
    values(adverse, minimum_nav=1000, minimum_collateral=1000,
           maximum_initial_shortfall=0, maximum_maintenance_shortfall=0)


def test_unfundable_joint_completion_is_rejected_not_a_fictional_fill():
    commitments = tuple(RiskCommitment(identifier, 0,
        (operation(identifier + 1000, "spot_fill", (0, 1, 0, 6000), price_value=1),))
        for identifier in (61, 62))
    req = request(fx=(1, 1), opening_balances=(balance(), balance(currency=1, available=0)),
                  commitments=commitments)
    result, risk = public(req)
    paths = risk["completion_paths"]
    assert [path["completed_mask"] for path in paths] == [0, 1, 2, 3]
    for mask, identifiers in ((0, []), (1, [61]), (2, [62])):
        assert paths[mask]["completed_commitments"] == identifiers
        assert paths[mask]["rejection"] is None
        values(unit(paths[mask]["snapshot"]), nav=100, eligible_collateral=100)
    assert risk["projected"] == paths[3]
    assert paths[3]["completed_commitments"] == [61, 62]
    assert paths[3]["snapshot"] is None and paths[3]["rejection"] is not None
    values(risk["adverse"][0], minimum_nav=100, minimum_collateral=100)
    assert balances(result.native)[(0, 0)][0] == 10000
    assert balances(result.native)[(0, 1)][0] == 0


def test_adverse_envelope_includes_loss_on_partial_completion_not_just_all_done():
    # Two same-account contracts offset only after both packets complete.
    commitments = (RiskCommitment(71, 0, (fill(701, 0, 1),)),
                   RiskCommitment(72, 0, (fill(702, 1, -1),)))
    req = request(instruments=(FinancialInstrument(0, "1"),) * 2, marks=(100, 100),
        opening_balances=(balance(available=5),), commitments=commitments,
        profiles=(profile(method="scenario", margin=MarginParameters(1, 0.5)),),
        scenarios=(scenario(73, (80, 80)), scenario(74, (120, 120))))
    result, risk = public(req)
    paths = {row["completed_mask"]: row for row in risk["completion_paths"]}
    for mask in (0, 3):
        values(unit(paths[mask]["snapshot"]), initial_margin=0, maintenance_margin=0,
               initial_shortfall=0, maintenance_shortfall=0)
    for mask in (1, 2):
        values(unit(paths[mask]["snapshot"]), initial_margin=20, maintenance_margin=10,
               initial_shortfall=15, maintenance_shortfall=5)
    values(risk["adverse"][0], minimum_nav=5, minimum_collateral=5,
           maximum_initial_shortfall=15, maximum_maintenance_shortfall=5)
    assert all(lots == 0 for lots in result.native.position_lots.tolist())


def test_eight_packets_enumerate_all_256_independent_subsets():
    commitments = tuple(RiskCommitment(80 + index, 0,
        (operation(800 + index, "fee", (0,), fees=((0, 1, 900 + index),)),)) for index in range(8))
    result, risk = public(request(commitments=commitments))
    paths = risk["completion_paths"]
    assert [path["completed_mask"] for path in paths] == list(range(256))
    for mask, path in enumerate(paths):
        assert path["completed_commitments"] == [80 + index for index in range(8) if mask & (1 << index)]
        assert path["rejection"] is None
        values(unit(path["snapshot"]), nav=Fraction(10000 - mask.bit_count(), 100))
    assert risk["projected"] == paths[-1]
    values(risk["adverse"][0], minimum_nav=Fraction(9992, 100), minimum_collateral=Fraction(9992, 100))
    assert balances(result.native)[(0, 0)][0] == 10000
