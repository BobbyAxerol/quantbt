"""Check scoped portfolio-risk projections on the public native result."""
from dataclasses import replace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.risk import CrossMarginRiskProfileV1, MarginParameters, RiskCommitment
from tests.accounting_q12104.test_oma_fixed_valuation import BASIS, MINUTE, audited, execute

from .support import balance, endpoint, fill, operation, price, profile, public, request, scenario, schedule


def test_declared_scenario_loss_and_explicit_borrowing_charges_reconcile():
    req = request(instruments=(FinancialInstrument(0, "1"),), marks=(100.,),
        opening_balances=(balance(available=1000, principal=100),), opening_positions=((0, 0, 4, 100., 0),),
        profiles=(profile(method="scenario", margin=MarginParameters(1.3, 1., initial_addon=60., maintenance_addon=30.)),),
        scenarios=(scenario(5, (50.,)),))
    result, _ = public(req)
    sample = result.portfolio_risk_snapshot(account=0, required_profile="scenario")
    assert sample.as_of_ns == req.as_of and sample.risk_currency == 0
    assert sample.actual.scenario_losses == ((5, 200.),)
    assert (sample.actual.initial_margin, sample.actual.maintenance_margin) == (320., 230.)
    assert sample.actual.economic_nav == 900. and sample.actual.liquidation_headroom == 670.
    assert result.native.balance_counts.reshape(-1, 7)[0].tolist() == [100000, 0, 0, 10000, 0, 0, 0]
    assert result.native.posting_count == 0


def test_executed_partial_and_remaining_completion_subsets_are_separate(monkeypatch):
    req = request(instruments=(FinancialInstrument(0, "1"),), marks=(1000.,),
        opening_balances=(balance(available=100000),), opening_positions=((0, 0, 100, 1000., 0),),
        operations=(fill(41, 0, -40, at_price=1000),),
        commitments=(RiskCommitment(100, 0, (fill(42, 0, -20, at_price=1000),)),
                     RiskCommitment(101, 0, (fill(43, 0, -40, at_price=1000),))))
    result, _ = public(req)
    import quantbt.backends.financial_replay_adapter as adapter
    monkeypatch.setattr(adapter, "run_financial_replay", lambda *args: pytest.fail("risk views consume the retained owner"))
    sample = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    assert sample.actual.position_lots == ((0, 60),)
    assert sample.declared_all_completed.commitment_ids == (100, 101)
    assert sample.declared_all_completed.values.position_lots == ((0, 0),)
    assert [path.values.position_lots for path in sample.declared_completion_paths] == [
        ((0, 60),), ((0, 40),), ((0, 20),), ((0, 0),)]
    assert sample.completion_coverage == "EXACT_DECLARED_COMPLETION_SUBSETS"
    assert sample.venue_order_inclusive_status == "UNAVAILABLE_WITHOUT_QUALIFIED_VENUE_RULE"
    assert sample.target_projected_status == "UNAVAILABLE_WITHOUT_EXECUTABLE_TARGET_EVIDENCE"
    assert sample.fingerprint == result.portfolio_risk_snapshot(account=0).fingerprint
    assert result.native.position_lots.tolist() == [60]


def test_signed_headroom_and_typed_venue_scope_guard():
    req = request(opening_balances=(balance(available=1000),),
        profiles=(profile(collateral=(schedule(factor=.4),),
                          margin=MarginParameters(.2, .1, initial_floor=500., maintenance_floor=500.)),))
    result, _ = public(req)
    sample = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    assert sample.actual.economic_nav == 1000.
    assert sample.actual.eligible_collateral == 400. and sample.actual.maintenance_margin == 500.
    assert sample.actual.liquidation_headroom == -100.
    with pytest.raises(ContractError, match="PORTFOLIO_VENUE_PROFILE_REQUIRED"):
        result.portfolio_risk_snapshot(account=0, required_profile="venue_pm")
    with pytest.raises(ContractError, match="PORTFOLIO_RISK_PROFILE_MISMATCH"):
        result.portfolio_risk_snapshot(account=0, required_profile="scenario")
    with pytest.raises(ContractError, match="PORTFOLIO_RISK_SCOPE_MISSING"):
        result.portfolio_risk_snapshot(account=7)


def test_stale_mark_keeps_unavailable_risk_and_prices_at_the_original_frontier():
    req = request(instruments=(FinancialInstrument(0, "1"),),
        marks=(FinancialPrice(100., 0, 0, maximum_age_ns=2),), opening_positions=((0, 0, 1, 100., 0),))
    result, _ = public(req)
    sample = result.portfolio_risk_snapshot(account=0)
    assert sample.as_of_ns == req.as_of
    assert sample.actual.liquidation_headroom is None and sample.actual.economic_nav is None
    assert sample.completion_coverage == "UNAVAILABLE_OBSERVATIONS"
    assert any("StaleMark" in issue for issue in sample.actual.issues)
    no_risk = endpoint().simulate(financial_request=replace(req, risk_request=None))
    with pytest.raises(ContractError, match="PORTFOLIO_RISK_REPORT_REQUIRED"):
        no_risk.portfolio_risk_snapshot(account=0)


@pytest.mark.parametrize("late", [False, True])
def test_coherent_minute_spot_and_perpetual_use_one_fixed_fact_owner(late):
    price_age = MINUTE - 1
    events = []
    for index, price in enumerate((110, 90, 100), start=1):
        at = index * MINUTE
        mark_available_at = at + 1 if late and index == 2 else at
        events.extend((
            CarryEvent(index * 2, "mark", (0, price_age), at, mark_available_at, 100, index, reference=str(price)),
            CarryEvent(index * 2 + 1, "fx", (1, price_age), at, at, 101, index, reference=str(price), revision=index),
        ))
    interval = (MINUTE, 2 * MINUTE)
    native_request = audited(FinancialReplayRequest((0,), (FinancialCurrency("1"), FinancialCurrency("1")), (),
        3 * MINUTE, 0, (FinancialPrice(1., 0, 0, maximum_age_ns=4 * MINUTE),
                       FinancialPrice(100., 0, 0, maximum_age_ns=price_age)),
        instruments=(FinancialInstrument(0, "1"),), opening_balances=((0, 1, (1, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, -1, 100., 0),), marks=(FinancialPrice(100., 0, 0, maximum_age_ns=price_age),),
        carry_bundle=CarryBundle(tuple(events)), retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=interval, capture_events=False)))
    result = execute(native_request)
    value = result.fixed_fact_valuation(native_request, sample_times_ns=interval, reporting=BASIS)
    assert value.sampled_at_ns == (0, MINUTE, 2 * MINUTE, 3 * MINUTE)
    assert value.economic_nav == (100., 100., None if late else 100., 100.)
    assert value.drawdown_depth == (None if late else 0.)
    assert result.native.posting_count == 0 and result.native.position_lots.tolist() == [-1]


@pytest.mark.parametrize("mark,headroom", [(81., 1.9), (8000 / 99, 0.), (80., -8.)])
def test_declared_risk_marks_produce_signed_headroom_without_changing_held_facts(mark, headroom):
    req = request(instruments=(FinancialInstrument(0, "1"),), marks=(100.,),
        opening_balances=(balance(available=200),), opening_positions=((0, 0, 10, 100., 0),),
        profiles=(profile(margin=MarginParameters(.05, .01)),))
    risk = replace(req.risk_request, frame=replace(req.risk_request.frame,
        marks=(FinancialPrice(mark, req.as_of, req.as_of, maximum_age_ns=1),)))
    result, _ = public(replace(req, risk_request=risk))
    view = result.portfolio_risk_snapshot(account=0)
    assert view.actual_price_basis == "declared_risk_frame_v1"
    assert view.actual.liquidation_headroom == pytest.approx(headroom, abs=1e-10)
    assert result.nav == 200. and result.native.position_lots.tolist() == [10]
    assert result.native.posting_count == 0


@pytest.mark.parametrize("side,cash", [(1, 89800), (-1, 109800)])
def test_premium_accounting_is_separate_from_option_side_margin_eligibility(side, cash):
    req = request(instruments=(FinancialInstrument(0, "1", product="premium", price_domain="nonnegative"),),
        marks=(100.,), opening_balances=(balance(available=1000),),
        operations=(fill(41, 0, side, at_price=100, fees=((0, 200, 7),)),))
    result, _ = public(req)
    view = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    assert result.native.balance_counts.reshape(-1, 7)[0, 0] == cash
    assert view.actual.economic_nav == 998.
    assert view.actual.position_lots == ((0, side),)
    assert view.actual.initial_margin == 20.
    with pytest.raises(ContractError, match="PORTFOLIO_VENUE_PROFILE_REQUIRED"):
        result.portfolio_risk_snapshot(account=0, required_profile="venue_pm")


def test_adverse_component_envelope_preserves_an_unfundable_joint_branch_and_the_actual_wallet():
    req = request(fx=(1., 1.), opening_balances=(balance(available=100), balance(currency=1, available=0)),
        commitments=tuple(RiskCommitment(i, 0, (operation(i + 100, "spot_fill", (0, 1, 0, 6000), price_value=1),))
                          for i in (11, 12)))
    result, raw = public(req)
    view = result.portfolio_risk_snapshot(account=0)
    assert [(p.mask, p.commitment_ids) for p in view.declared_completion_paths] == [
        (0, ()), (1, (11,)), (2, (12,)), (3, (11, 12))]
    rejected = view.declared_all_completed
    assert rejected.mask == 3 and "InsufficientSpendable" in rejected.rejection and rejected.values is None
    assert view.completion_coverage == "EXACT_DECLARED_COMPLETION_SUBSETS"
    assert view.adverse_components.status == raw["adverse"][0]["status"]
    assert view.adverse_components.minimum_nav == 100.
    assert view.actual.economic_nav == 100. and view.actual.position_lots == ()
    assert result.native.posting_count == 0


def test_physical_risk_identity_changes_with_owned_currency_mark_fx_and_policy():
    instrument = FinancialInstrument(1, "1")
    policy = profile(collateral=(schedule(0), schedule(1, factor=.8)))
    base = request(fx=(1., 2.), marks=(100.,), instruments=(instrument,), profiles=(policy,),
        opening_balances=(balance(currency=1, available=100),), opening_positions=((0, 0, 1, 100., 0),))
    result, _ = public(base)
    original = result.portfolio_risk_snapshot(account=0)
    risk = base.risk_request
    revisions = (
        replace(base, opening_balances=(balance(currency=1, available=101),)),
        replace(base, risk_request=replace(risk, frame=replace(risk.frame, marks=(price(110),)))),
        replace(base, risk_request=replace(risk, frame=replace(risk.frame, fx=(price(1), price(3))))),
        replace(base, risk_request=replace(risk, profiles=(replace(policy, revision=2,
            collateral=(schedule(0), schedule(1, factor=.5))),))),
    )
    changed = tuple(public(req)[0].portfolio_risk_snapshot(account=0) for req in revisions)
    assert len({view.fingerprint for view in (original, *changed)}) == 5
    assert [view.actual.economic_nav for view in (original, *changed)] == [200., 202., 220., 300., 200.]
    assert original.actual.currency_exposures == changed[-1].actual.currency_exposures
    assert original.actual.eligible_collateral == 160. and changed[-1].actual.eligible_collateral == 100.
    assert changed[-1].model_configuration_fingerprint != original.model_configuration_fingerprint
    assert result.portfolio_risk_snapshot(account=0).fingerprint == original.fingerprint


def test_joint_scenario_retains_basis_loss_when_its_coherent_price_shock_is_neutral():
    req = request(fx=(1., 100.), marks=(100.,), instruments=(FinancialInstrument(0, "1"),),
        opening_balances=(balance(currency=1, available=1),), opening_positions=((0, 0, -1, 100., 0),),
        profiles=(profile(currencies=2, method="scenario", margin=MarginParameters(1.3, 1.)),),
        scenarios=(scenario(1, (110.,), fx=(1., 110.)), scenario(2, (115.,), fx=(1., 110.))))
    result, _ = public(req)
    risk = result.portfolio_risk_snapshot(account=0)
    assert risk.actual.economic_nav == 100.
    assert risk.actual.scenario_losses == ((1, 0.), (2, 5.))
    assert risk.actual.maintenance_margin == 5.
    assert result.native.position_lots.tolist() == [-1] and result.native.posting_count == 0


def test_gross_pool_scope_keeps_each_members_currency_and_no_physical_pool_headroom():
    profiles = tuple(CrossMarginRiskProfileV1(account=account, profile_id=41, revision=1,
        effective_at=0, available_at=0, maximum_age_ns=100, collateral=(schedule(),),
        margin=MarginParameters(.2, .1), pool_id=77) for account in (0, 1))
    req = request(accounts=(0, 1), opening_balances=(balance(0, available=100), balance(1, available=50)),
        instruments=(FinancialInstrument(0, "1"),), marks=(100.,), opening_positions=((1, 0, 1, 100., 0),),
        profiles=profiles)
    result, _ = public(req)
    views = [result.portfolio_risk_snapshot(account=account, required_profile="gross") for account in (0, 1)]
    assert [view.actual.economic_nav for view in views] == [100., 50.]
    assert [view.actual.position_lots for view in views] == [(), ((0, 1),)]
    assert all(view.actual.margin_pool_id == 77 and view.actual.liquidation_headroom is None for view in views)
