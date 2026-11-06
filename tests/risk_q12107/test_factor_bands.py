"""Account-scoped residual bands use supplied whole-value chain derivatives."""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.product_lifecycle import ProductFactor
from quantbt.core.risk import RiskCommitment, RiskFactorBand

from .support import AT, actual, balance, fill, linear_request, public, request, unit, values, with_risk


def factor(identifier=17):
    return ProductFactor(identifier, "price", AT, AT, 100, (0.0,), (0.0,), (1.0,), (0.0,))


def residual(row, identifier=17):
    rows = [item for item in row["factors"] if item["factor_id"] == identifier]
    assert len(rows) == 1
    return rows[0]


@pytest.mark.parametrize("target,projected_above", [(0, True), (1, False)])
def test_actual_two_projected_one_keep_distinct_point_one_bands(target, projected_above):
    pending = RiskCommitment(401, 0, (fill(2401, 0, -1),))
    req = with_risk(linear_request(cash=1000), commitments=(pending,),
                    factor_bands=(RiskFactorBand(0, factor(), target, 0.1),))
    result, risk = public(req)
    current = residual(actual(risk))
    projected = residual(unit(risk["projected"]["snapshot"]))
    values(current, delta=2, gamma=0, target=target, tolerance=Fraction(1, 10))
    values(projected, delta=1, gamma=0, target=target, tolerance=Fraction(1, 10))
    assert current["above_band"] is True and projected["above_band"] is projected_above
    assert current["unit"] == projected["unit"] == 0
    assert current["status"] == projected["status"] == 0
    assert actual(risk)["position_lots"] == [[0, 2]]
    assert unit(risk["projected"]["snapshot"])["position_lots"] == [[0, 1]]
    assert result.native.position_lots.tolist() == [2]


@pytest.mark.parametrize("condition,status", [("missing", 1), ("future", 2), ("stale", 3)])
def test_unavailable_factor_has_null_derivatives_and_null_band_decision(condition, status):
    source = factor()
    if condition == "missing":
        source = replace(source, mark_d1=(None,))
    elif condition == "future":
        source = replace(source, economic_at=AT + 1, available_at=AT + 1)
    else:
        source = replace(source, economic_at=0, available_at=0, maximum_age_ns=AT - 1)
    req = with_risk(linear_request(cash=1000), factor_bands=(RiskFactorBand(0, source, 0, 0.1),))
    result, risk = public(req)
    observed = residual(actual(risk))
    assert observed["status"] == status
    assert observed["delta"] is None and observed["gamma"] is None
    assert observed["above_band"] is None
    values(observed, target=0, tolerance=Fraction(1, 10))
    values(actual(risk), nav=1000, gross_exposure=200)
    assert result.native.position_lots.tolist() == [2]


def test_same_factor_id_evaluates_each_physical_partition_independently():
    source = factor()
    req = request(accounts=(0, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=1000), balance(account=1, available=1000)),
        opening_positions=((0, 0, 2, 100.0, 0), (1, 0, -1, 100.0, 0)))
    req = with_risk(req, factor_bands=tuple(RiskFactorBand(account, source, 0, 0.1) for account in (0, 1)))
    _, risk = public(req)
    for account, delta in ((0, 2), (1, -1)):
        row = residual(actual(risk, account))
        values(row, delta=delta, gamma=0)
        assert row["above_band"] is True and row["status"] == 0
    assert actual(risk, 0)["position_lots"] == [[0, 2]]
    assert actual(risk, 1)["position_lots"] == [[0, -1]]


def test_scoped_debt_claim_fx_and_mark_cross_term_use_whole_value_chain_rule():
    # Native currency1 E0=(10-3-1+2-1)+2*(100-90)=27.
    # E1=(4-10-2+1-3)-1*(100-80)=-30. Currency0 cash is independent.
    # Joint factor: FX=2, FX'=.25, FX''=.02, mark'=1, mark''=0.
    # delta=q*2 + E*.25; gamma=2*q*.25 + E*.02.
    pure_fx = ProductFactor(18, "fx", AT, AT, 100, (0.0, 1.0), (0.0, 0.0), (0.0,), (0.0,))
    joint = ProductFactor(19, "price", AT, AT, 100, (0.0, 0.25), (0.0, 0.02), (1.0,), (0.0,))
    req = request(accounts=(0, 1), fx=(1, 2), instruments=(FinancialInstrument(1, "1"),), marks=(100,),
        opening_balances=(balance(available=100),
            balance(currency=1, available=10, principal=3, interest=1, receivable=2, payable=1),
            balance(account=1, available=100),
            balance(account=1, currency=1, available=4, principal=10, interest=2, receivable=1, payable=3)),
        opening_positions=((0, 0, 2, 90.0, 0), (1, 0, -1, 80.0, 0)))
    req = with_risk(req, factor_bands=tuple(RiskFactorBand(account, source, 0, 0.1)
                                          for account in (0, 1) for source in (pure_fx, joint)))
    _, risk = public(req)
    values(actual(risk, 0), nav=154, eligible_collateral=150)
    values(actual(risk, 1), nav=40, eligible_collateral=38)
    for account, exposure, delta, gamma in ((0, 27, Fraction(43, 4), Fraction(77, 50)),
                                           (1, -30, Fraction(-19, 2), Fraction(-11, 10))):
        fx_row = residual(actual(risk, account), 18)
        joint_row = residual(actual(risk, account), 19)
        values(fx_row, delta=exposure, gamma=0)
        values(joint_row, delta=delta, gamma=gamma)
        assert fx_row["unit"] == 3 and joint_row["unit"] == 0
        assert fx_row["status"] == joint_row["status"] == 0
        assert fx_row["above_band"] is True and joint_row["above_band"] is True
