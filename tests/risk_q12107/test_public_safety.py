"""Capability, immutable storage, detached reports and committed-fact safety."""

from copy import deepcopy
from dataclasses import replace
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.core.product_lifecycle import ProductFactor
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskCommitment, RiskFactorBand, RiskPlanner

from .support import (
    AT, action, actual, balance, balances, endpoint, fill, linear_request, number,
    operation, profile, public, request, scenario, values, with_risk,
)


VALUE_FIELDS = ("nav", "eligible_collateral", "gross_exposure", "initial_margin",
                "maintenance_margin", "initial_shortfall", "maintenance_shortfall",
                "currency_shortfall_risk_value")


@pytest.mark.parametrize("advertised", [None, 0, 2])
def test_old_wheel_capability_rejected_before_native_execution(monkeypatch, advertised):
    calls = []
    fake = SimpleNamespace(run_financial_account_v1=lambda req: calls.append(req))
    if advertised is not None:
        fake.FINANCIAL_RISK_SCHEMA_VERSION = advertised
    monkeypatch.setitem(sys.modules, "_quantbt_native", fake)
    with pytest.raises(RuntimeError, match="financial-risk schema"):
        endpoint().simulate(financial_request=request())
    assert calls == [], "a wheel without risk v1 must not execute/drop the request"


@pytest.mark.parametrize("qualified", [False, True])
def test_native_soa_matches_human_json_with_per_cell_validity(qualified):
    req = request(accounts=(0, 1), opening_balances=(balance(), balance(account=1, available=50)))
    if not qualified:
        req = with_risk(req, profiles=(profile(),))
    result, risk = public(req)
    keys = result.native.risk_unit_keys
    raw = result.native.risk_unit_values
    valid = result.native.risk_unit_valid
    assert keys.dtype == np.dtype("uint32") and keys.shape == (2,)
    assert raw.dtype == np.dtype("float64") and raw.shape == (16,)
    assert valid.dtype == np.dtype("bool") and valid.shape == (16,)
    assert keys.tolist() == [0, 1]
    for index, row in enumerate(risk["actual"]["units"]):
        for offset, name in enumerate(VALUE_FIELDS):
            cell = index * 8 + offset
            assert bool(valid[cell]) is (row[name] is not None)
            if valid[cell]:
                number(raw[cell].item(), row[name])
            else:
                assert raw[cell] == 0.0 and row[name] is None
    # A real zero is distinguishable from zero-filled invalid storage.
    assert bool(valid[2]) and raw[2] == 0.0
    if not qualified:
        assert not bool(valid[8 + 3]) and raw[8 + 3] == 0.0
        assert actual(risk, 1)["status"] == "Unavailable"


@pytest.mark.parametrize("name", ["risk_unit_keys", "risk_unit_values", "risk_unit_valid"])
@pytest.mark.parametrize("qualified", [False, True])
def test_native_soa_refuses_assignment_and_write_flag_escalation(name, qualified):
    req = linear_request(cash=100)
    if not qualified:
        req = with_risk(req, profiles=())
    result, risk = public(req)
    array = getattr(result.native, name)
    before = array.copy()
    assert array.size and array.flags.writeable is False
    with pytest.raises(ValueError):
        array[0] = array[0]
    with pytest.raises(ValueError):
        array.setflags(write=True)
    view = array.reshape(-1)
    with pytest.raises(ValueError):
        view[0] = view[0]
    with pytest.raises(ValueError):
        view.setflags(write=True)
    np.testing.assert_array_equal(array, before)
    np.testing.assert_array_equal(getattr(result.native, name), before)
    assert result.summary()["risk"] == risk


def test_mutating_returned_report_or_array_copy_cannot_mutate_result_or_raw_storage():
    pending = RiskCommitment(51, 0, (fill(1501, 0, -1),), initial_charge=3, maintenance_charge=1)
    candidate = action(52, (fill(1502, 0, -1),))
    factor = ProductFactor(17, "price", AT, AT, 100, (0.0,), (0.0,), (1.0,), (0.0,))
    req = with_risk(linear_request(), commitments=(pending,), planner=RiskPlanner(1, (candidate,)),
                    factor_bands=(RiskFactorBand(0, factor, 0, 0.1),))
    owner = endpoint()
    result, _ = public(req, owner)
    report = result.summary()
    baseline = deepcopy(report)
    arrays = {name: getattr(result.native, name).copy() for name in
              ("risk_unit_keys", "risk_unit_values", "risk_unit_valid", "balance_counts", "position_lots")}
    row = report["risk"]["actual"]["units"][0]
    row["nav"] = -999999
    row["position_lots"][0][1] = 999
    row["currency_exposures"][0][1] = 999999
    row["factors"][0]["delta"] = 999999
    row["factors"][0]["above_band"] = False
    row["flags"]["unavailable"] = True
    row["liquidity"][0]["available_count"] = 999999
    report["risk"]["projected"]["snapshot"]["units"][0]["nav"] = -888888
    report["risk"]["completion_paths"].clear()
    report["risk"]["planner"]["ranked_action_ids"].append(999)
    report["risk"]["planner"]["actions"][0]["preview"]["units"][0]["nav"] = -777777
    assert result.summary() == baseline and owner.full_report() == baseline
    assert result.native.risk_summary() == baseline["risk"]
    detached_native_report = result.native.risk_summary()
    detached_native_report["actual"]["units"][0]["position_lots"][0][1] = -999
    assert result.native.risk_summary() == baseline["risk"]
    for name, expected in arrays.items():
        np.testing.assert_array_equal(getattr(result.native, name), expected)
        mutable_copy = getattr(result.native, name).copy()
        mutable_copy[0] = 0
        np.testing.assert_array_equal(getattr(result.native, name), expected)


@pytest.mark.parametrize("invalid", ["negative_margin", "invalid_tier_factor"])
def test_invalid_risk_after_financial_execution_keeps_exact_committed_partial(invalid):
    operations = (operation(1601, "income_cashflow", (0, 0, 700)),
                  fill(1602, 0, -1, at_price=110, fees=((0, 100, 2602),)))
    good = linear_request(cash=1000, lots=1, operations=operations)
    reference, _ = public(good)
    if invalid == "negative_margin":
        policy = profile(margin=MarginParameters(-0.01, 0))
    else:
        policy = profile(collateral=(CollateralSchedule(0, (CollateralTier(None, -0.01),)),))
    invalid_request = with_risk(good, profiles=(policy,))
    with pytest.raises(ValueError, match="risk assessment failed after financial replay") as failure:
        endpoint().simulate(financial_request=invalid_request)
    assert hasattr(failure.value, "quantbt_financial_partial"), "committed financial facts must survive a risk error"
    partial = failure.value.quantbt_financial_partial
    # Cash1000 + income7 + realized close10 - actual fee1 = 1016.
    assert balances(partial)[(0, 0)] == [101600, 0, 0, 0, 0, 0, 0]
    number(partial.nav, 1016)
    assert partial.position_lots.tolist() == [0]
    for name in ("balance_keys", "balance_counts", "position_keys", "position_lots",
                 "position_basis", "posting_metadata", "posting_counts"):
        np.testing.assert_array_equal(getattr(partial, name), getattr(reference.native, name))
    assert partial.risk_summary() is None
    assert partial.risk_unit_keys.size == partial.risk_unit_values.size == partial.risk_unit_valid.size == 0


@pytest.mark.parametrize("lots,shock_mark", [(2, 80), (-2, 120)])
def test_active_adverse_recorded_fill_is_assessed_not_rejected_or_deleted(lots, shock_mark):
    recorded = fill(1701, 0, lots)
    req = linear_request(cash=5, lots=0, opening_positions=(), operations=(recorded,))
    req = with_risk(req, profiles=(profile(method="scenario", margin=MarginParameters(1, 1)),),
                    scenarios=(scenario(61, (shock_mark,)),))
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=5, eligible_collateral=5, gross_exposure=200,
           initial_margin=40, maintenance_margin=40, initial_shortfall=35, maintenance_shortfall=35)
    values(row["scenarios"][0], nav=-35, eligible_collateral=-35, loss=40)
    assert row["status"] == "MarginBreach" and row["flags"]["margin_breach"] is True
    assert row["position_lots"] == [[0, lots]]
    assert result.native.position_lots.tolist() == [lots]
    assert balances(result.native)[(0, 0)] == [500, 0, 0, 0, 0, 0, 0]
    control = endpoint().simulate(financial_request=replace(req, risk_request=None))
    for name in ("balance_counts", "position_lots", "position_basis", "posting_metadata", "posting_counts"):
        np.testing.assert_array_equal(getattr(result.native, name), getattr(control.native, name))
