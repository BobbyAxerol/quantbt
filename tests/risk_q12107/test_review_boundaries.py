"""Physical ownership and collateral admission found during integration review."""
from dataclasses import replace
import pytest

from quantbt.core.financial_replay import FinancialInstrument, FinancialOpeningReservation
from quantbt.core.risk import RiskBorrowTerms, RiskCommitment, RiskCredit, RiskObligation, RiskPlanner

from .support import AT, action, action_result, actual, balance, balances, endpoint, fill, operation, profile, public, request, schedule


def test_commitment_cannot_charge_one_physical_account_for_another_accounts_fill():
    packet = RiskCommitment(1, 0, (fill(1801, 0, -1, account=1),), initial_charge=3, maintenance_charge=1)
    req = request(accounts=(0, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(), balance(account=1)), opening_positions=((1, 0, 1, 100.0, 0),), commitments=(packet,))
    with pytest.raises(ValueError, match="commitment physical account") as failure:
        endpoint().simulate(financial_request=req)
    partial = failure.value.quantbt_financial_partial
    assert partial.position_lots.tolist() == [1]


def test_borrow_repairing_cash_shortfall_cannot_create_initial_collateral_deficit():
    candidate = action(2, (operation(1802, "borrow", (0, 0, 1000)),), kind="borrow")
    terms = RiskBorrowTerms("0", "per_period", 10, 0, 1000, 0, AT, 100)
    req = request(fx=(1, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=0), balance(currency=1, available=20)),
        opening_positions=((0, 0, 1, 100.0, 0),),
        profiles=(profile(currencies=2, collateral=(schedule(0, 0), schedule(1, 1))),),
        obligations=(RiskObligation(2, 0, 0, 1000, AT, AT),),
        planner=RiskPlanner(1, (candidate,), (RiskCredit(0, 0, terms),)))
    result, risk = public(req)
    proposed = action_result(risk, 2)
    assert proposed["disposition"] == "RejectedCredit"
    assert risk["planner"]["ranked_action_ids"] == []
    assert result.native.position_lots.tolist() == [1]


@pytest.mark.parametrize("kind,payload", [("capital", (-1, 0, 0, 10000)), ("income_cashflow", (0, 0, 10000))])
def test_lifecycle_or_capital_is_not_an_order_commitment_cash_source(kind, payload):
    packet = RiskCommitment(3, 0, (operation(1803, kind, payload),))
    req = request(commitments=(packet,))
    with pytest.raises(ValueError, match="lifecycle authority") as failure:
        endpoint().simulate(financial_request=req)
    assert failure.value.quantbt_financial_partial.nav == 100


def test_fee_only_rebate_is_not_an_executable_hedge_action():
    refund = operation(1804, "fee", (0,), fees=((0, -1000, 2804),))
    candidate = action(4, (refund,), kind="hedge")
    req = request(opening_balances=(balance(available=0),),
        obligations=(RiskObligation(4, 0, 0, 1000, AT, AT),), planner=RiskPlanner(1, (candidate,)))
    result, risk = public(req)
    assert action_result(risk, 4)["disposition"] == "RejectedOperation"
    assert risk["planner"]["ranked_action_ids"] == []
    assert risk["planner"]["status"] == "Stalled"
    assert balances(result.native)[(0, 0)][0] == 0


def foreign_reservation_request():
    reservation = FinancialOpeningReservation(700, 1, 70, 7, ((0, 1000),))
    order = fill(1805, 0, 1, account=0, reservation_id=700)
    req = request(accounts=(0, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=100), balance(account=1, available=0, reserved=10)),
        opening_reservations=(reservation,), obligations=(RiskObligation(5, 1, 0, 1000, AT, AT),),
        commitments=(RiskCommitment(5, 0, (order,)),))
    return req, order


def test_auxiliary_reservation_of_other_account_cannot_fund_completion():
    req, _ = foreign_reservation_request()
    result, risk = public(req)
    assert risk["projected"]["snapshot"] is None
    assert risk["projected"]["rejection"] == "InvalidReservation"
    assert actual(risk, 1)["currency_shortfall_risk_value"] == 10
    assert balances(result.native)[(1, 0)][:2] == [0, 1000]


@pytest.mark.parametrize("admission", ["model_proposal", "recorded_fact"])
def test_financial_authority_rejects_foreign_reservation_even_for_zero_cash_fill(admission):
    req, order = foreign_reservation_request()
    req = replace(req, operations=(order,), risk_request=None, admission=admission)
    with pytest.raises(ValueError, match="InvalidReservation") as failure:
        endpoint().simulate(financial_request=req)
    partial = failure.value.quantbt_financial_partial
    assert partial.accepted_operations == 0 and partial.position_lots.size == 0
    assert balances(partial)[(1, 0)][:2] == [0, 1000]


def test_report_captures_priority_profile_and_units_without_mutable_input_aliases():
    candidate = action(6, (fill(1806, 0, -1),), priority=7)
    req = request(instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=5),), opening_positions=((0, 0, 1, 100.0, 0),),
        planner=RiskPlanner(1, (candidate,)))
    profiles = list(req.risk_request.profiles)
    req = replace(req, risk_request=replace(req.risk_request, profiles=profiles))
    result, _ = public(req)
    config = result.summary()["risk_configuration"]
    assert config["currency_quantum"] == ["0.01"]
    assert config["action_definitions"][0]["priority"] == 7
    assert config["action_definitions"][0]["kind"] == "reduce"
    assert config["profiles"][0]["margin"]["initial_rate"] == .2
    assert config["source_role"] == "SUPPLIED_MODEL_NOT_VENUE_CERTIFICATE"
    profiles.clear()
    config["profiles"][0]["margin"]["initial_rate"] = 999
    assert result.summary()["risk_configuration"]["profiles"][0]["margin"]["initial_rate"] == .2
