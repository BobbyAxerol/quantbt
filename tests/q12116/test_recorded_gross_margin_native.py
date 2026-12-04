"""Check committed gross risk of native recorded corrections on two owners."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_risk_observations import RecordedOrderRiskObservationPlanV1
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, CrossMarginRiskProfileV1, MarginParameters,
    RiskFrame, RiskProfile, RiskRequest,
)

from .test_recorded_working_no_hold_native import no_hold_request
from .test_recorded_working_quantity_native import simulate


def request(law, lots, *, stale):
    financial = no_hold_request("long", lots).financial
    fx = tuple(FinancialPrice(value, 0, 0, maximum_age_ns=100) for value in (1., 2.))
    marks = (FinancialPrice(100., 0, 0, maximum_age_ns=100),)
    collateral = tuple(CollateralSchedule(currency, (CollateralTier(None, 1.),)) for currency in (0, 1))
    profiles = []
    for account in (0, 1):
        policy = dict(account=account, profile_id=1, revision=1, effective_at=0, available_at=0,
            maximum_age_ns=100, collateral=collateral, margin=MarginParameters(.10, .05))
        profiles.append(CrossMarginRiskProfileV1(pool_id=77, **policy) if law == "cross"
                        else RiskProfile(method="gross", **policy))
    bundle = replace(financial.order_bundle,
        initial_risk=RiskRequest(RiskFrame(0, 0, fx, marks), tuple(profiles)),
        risk_observation_plan=RecordedOrderRiskObservationPlanV1())
    observations = (CarryEvent(500, "mark", (0, 100), 6, 6, 500, 0, reference="30", received_at=13),
        CarryEvent(501, "fx", (1, 2 if stale else 100), 7, 7, 501, 0,
            reference="3", received_at=12, revision=2))
    component = replace(financial, accounts=(0, 1), as_of=17, fx=fx, marks=marks,
        opening_balances=(*financial.opening_balances, (1, 1, (100, 0, 0, 0, 0, 0, 0))),
        opening_positions=(*financial.opening_positions, (1, 0, -1, 100., 0)),
        haircuts=(1., 1.), locked_collateral=(False, False), order_bundle=bundle,
        carry_bundle=replace(financial.carry_bundle, events=observations))
    return FinancialExecutionRequestV1(financial=component)


@pytest.mark.parametrize("law", ["isolated", "cross"])
@pytest.mark.parametrize("lots,stale,cash,maintenance", [(2, False, 128, 9), (0, False, 100, 18), (2, True, 128, None)])
def test_recorded_correction_reports_actual_margin_with_original_money(law, lots, stale, cash, maintenance):
    result = simulate(request(law, lots, stale=stale))
    native = result.native
    assert native.order_execution.original_fill_count == native.order_execution.correction_count == 1
    balances = native.financial_audit_page_v1("account.terminal_balances", 0, 8, 128)["rows"]
    assert [(row["account"], row["currency"], row["available"], row["reserved"]) for row in balances] == [
        (0, 1, cash, 0), (1, 1, 100, 0)]
    risk = native.risk_summary()
    actual = risk["actual"]
    assert risk["as_of"] == 17 and risk["actual_price_basis"] == "committed_carry_prices_v2"
    assert actual["flags"]["unavailable"] is stale
    assert [row["position_lots"] for row in actual["units"]] == [[[0, 4 - lots]], [[0, -1]]]
    assert actual["units"][0]["maintenance_margin"] == maintenance
    if law == "cross":
        pool, = actual["margin_pools"]
        assert pool["physical_accounts"] == [0, 1]
        assert pool["maintenance_shortfall"] == (None if stale else 0 if lots else 52.5)
    else:
        assert "margin_pools" not in actual
        assert actual["units"][0]["maintenance_shortfall"] == (None if stale else 45 if lots else 558)
