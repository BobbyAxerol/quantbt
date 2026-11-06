"""Tier edges, debt weight one, physical custody and explicit gross margin."""

from fractions import Fraction

import pytest

from quantbt.core.financial_replay import FinancialInstrument, FinancialOpeningReservation
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskObligation

from .goldens import TIERS, counts, requirement, tier_value, wallet_collateral, wallet_nav
from .support import AT, actual, balance, balances, liquidity, profile, public, request, schedule, values


@pytest.mark.parametrize("mode", ["marginal", "whole_balance"])
@pytest.mark.parametrize("amount", ["0", "99.99", "100", "100.01", "199.99", "200", "200.01"])
def test_native_unit_tier_edges_not_risk_currency_edges(mode, amount):
    tiers = tuple(CollateralTier(None if upper is None else float(upper), float(factor)) for upper, factor in TIERS)
    policy = profile(currencies=2, collateral=(schedule(0), CollateralSchedule(1, tiers, mode)))
    req = request(fx=(1, 2), opening_balances=(balance(currency=1, available=amount),), profiles=(policy,))
    result, risk = public(req)
    row = actual(risk)
    expected = tier_value(amount, mode=mode) * 2
    values(row, nav=Fraction(amount) * 2, eligible_collateral=expected, gross_exposure=0,
           initial_margin=0, maintenance_margin=0, initial_shortfall=0, maintenance_shortfall=0)
    assert row["status"] == "SolventAndLiquid" and row["issues"] == []
    assert balances(result.native)[(0, 1)][0] == counts(amount)


@pytest.mark.parametrize("locked_eligible", [False, True])
def test_assets_count_once_receivable_excluded_and_debt_unhaircut(locked_eligible):
    opening = balance(available=100, reserved=20, locked=30, principal=80, interest=5, receivable=20, payable=10)
    req = request(opening_balances=(opening,),
        opening_reservations=(FinancialOpeningReservation(700, 0, 10, 20, ((0, counts(20)),)),),
        profiles=(profile(collateral=(schedule(factor=0.5, locked=locked_eligible),)),))
    result, risk = public(req)
    row = actual(risk)
    # NAV=100+20+30-80-5+20-10=75; collateral=60(+15)-95=-35(-20).
    expected = wallet_collateral(opening[2], factor=Fraction(1, 2), locked_eligible=locked_eligible)
    values(row, nav=wallet_nav(opening[2]), eligible_collateral=expected,
           initial_shortfall=-expected, maintenance_shortfall=-expected)
    assert row["status"] == "MarginBreach"
    assert balances(result.native)[(0, 0)] == list(opening[2])


@pytest.mark.parametrize("liability", ["principal", "interest", "payable"])
def test_every_liability_has_weight_one_even_when_positive_factor_zero(liability):
    opening = balance(available=100, **{liability: 7})
    _, risk = public(request(opening_balances=(opening,), profiles=(profile(collateral=(schedule(factor=0),)),)))
    values(actual(risk), nav=93, eligible_collateral=-7, initial_shortfall=7, maintenance_shortfall=7)


def test_negative_available_asset_is_not_discounted_by_positive_haircut():
    opening = balance(available=-10, principal=20)
    _, risk = public(request(opening_balances=(opening,), profiles=(profile(collateral=(schedule(factor=0.5),)),)))
    row = actual(risk)
    values(row, nav=-30, eligible_collateral=-30, maintenance_shortfall=30)
    assert row["status"] == "BankruptOrUnresolvedDeficit"
    assert row["flags"]["negative_nav"] and row["flags"]["margin_breach"]


def test_two_parent_reserves_share_one_wallet_without_second_debit():
    reservations = tuple(FinancialOpeningReservation(identifier, 0, parent, 9, ((0, 3000),))
                         for identifier, parent in ((701, 11), (702, 12)))
    req = request(opening_balances=(balance(available=40, reserved=60),), opening_reservations=reservations,
                  obligations=(RiskObligation(1, 0, 0, counts(50), AT, AT),))
    result, risk = public(req)
    row = actual(risk)
    values(row, nav=100, eligible_collateral=100, currency_shortfall_risk_value=10)
    liquid = liquidity(row)
    assert {key: liquid[key] for key in ("available_count", "reserved_count", "locked_count", "due_outflow_count", "liquidity_count", "shortfall_count")} == {
        "available_count": 4000, "reserved_count": 6000, "locked_count": 0,
        "due_outflow_count": 5000, "liquidity_count": -1000, "shortfall_count": 1000}
    assert row["status"] == "SolventButCurrencyShortfall"
    assert balances(result.native)[(0, 0)] == [4000, 6000, 0, 0, 0, 0, 0]


@pytest.mark.parametrize("mode,expected", [("marginal", 110), ("whole_balance", 60)])
def test_tiers_apply_to_combined_available_and_reserved_not_each_bucket(mode, expected):
    tiers = tuple(CollateralTier(None if upper is None else float(upper), float(factor)) for upper, factor in TIERS)
    req = request(opening_balances=(balance(available=60, reserved=60),),
        opening_reservations=(FinancialOpeningReservation(703, 0, 11, 9, ((0, 6000),)),),
        profiles=(profile(collateral=(CollateralSchedule(0, tiers, mode),)),))
    _, risk = public(req)
    values(actual(risk), nav=120, eligible_collateral=expected)
    assert liquidity(actual(risk))["available_count"] == 6000


def test_tier_bands_restart_at_each_physical_account_not_aggregate_wallet():
    tiers = tuple(CollateralTier(None if upper is None else float(upper), float(factor)) for upper, factor in TIERS)
    policies = tuple(profile(account, collateral=(CollateralSchedule(0, tiers),)) for account in (0, 1))
    req = request(accounts=(0, 1), opening_balances=(balance(available=60), balance(account=1, available=60)),
                  profiles=policies)
    _, risk = public(req)
    for account in (0, 1):
        values(actual(risk, account), nav=60, eligible_collateral=60)


def test_two_physical_accounts_cannot_net_opposite_contracts_or_share_collateral():
    req = request(accounts=(0, 1), instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=5), balance(account=1, available=100)),
        opening_positions=((0, 0, 1, 100.0, 0), (1, 0, -1, 100.0, 0)))
    result, risk = public(req)
    values(actual(risk, 0), nav=5, eligible_collateral=5, gross_exposure=100,
           initial_margin=20, maintenance_margin=10, initial_shortfall=15, maintenance_shortfall=5)
    values(actual(risk, 1), nav=100, eligible_collateral=100, gross_exposure=100,
           initial_margin=20, maintenance_margin=10, initial_shortfall=0, maintenance_shortfall=0)
    assert risk["actual"]["status"] == "MarginBreach"
    assert actual(risk, 1)["status"] == "SolventAndLiquid"
    assert result.native.position_lots.tolist() == [1, -1]


@pytest.mark.parametrize("product,quantity_quantum,multiplier,mark,basis,lots,gross", [
    ("linear", "0.5", "3", 20, 20, -4, Fraction(120)),
    ("premium", "0.5", "3", 20, 0, -4, Fraction(120)),
    ("inverse", "0.5", "100", 20, 20, -4, Fraction(10)),
])
def test_gross_proxy_declares_linear_premium_and_inverse_units(product, quantity_quantum, multiplier, mark, basis, lots, gross):
    params = MarginParameters(0.2, 0.1, initial_floor=7, maintenance_floor=3,
                              initial_addon=2, maintenance_addon=1)
    req = request(fx=(1, 2), instruments=(FinancialInstrument(1, quantity_quantum, multiplier, product,
        price_domain="nonnegative" if product == "premium" else "positive"),),
        marks=(mark,), opening_balances=(balance(available=1000),),
        opening_positions=((0, 0, lots, float(basis), 0),), profiles=(profile(currencies=2, margin=params),))
    _, risk = public(req)
    exposure = gross * 2
    values(actual(risk), gross_exposure=exposure,
           initial_margin=requirement(exposure, "0.2", 7, 2),
           maintenance_margin=requirement(exposure, "0.1", 3, 1))


@pytest.mark.parametrize("cash,status,initial_gap,maintenance_gap", [
    ("9.99", "MarginBreach", "10.01", "0.01"),
    ("10", "MarginBreach", "10", "0"),
    ("19.99", "MarginBreach", "0.01", "0"),
    ("20", "SolventAndLiquid", "0", "0"),
])
def test_initial_and_maintenance_boundaries_are_separate(cash, status, initial_gap, maintenance_gap):
    req = request(instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=cash),), opening_positions=((0, 0, 1, 100.0, 0),))
    _, risk = public(req)
    row = actual(risk)
    values(row, initial_margin=20, maintenance_margin=10,
           initial_shortfall=Fraction(initial_gap), maintenance_shortfall=Fraction(maintenance_gap))
    assert row["status"] == status
