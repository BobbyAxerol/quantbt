"""Contract/capability guards only: no native account or financial execution."""
from dataclasses import asdict, replace
from types import SimpleNamespace as NS
import sys

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest, native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile
from quantbt.core.order_risk_observations import OrderRiskObservationPlan, OrderRiskObservationPlanV2
from quantbt.core.risk import (RiskFrame, RiskProfile, CollateralSchedule, CollateralTier,
                              MarginParameters, RiskRequest, RiskObligation, RiskPlanner)


def risk():
    prices = (FinancialPrice(1., 0, 0, maximum_age_ns=100), FinancialPrice(2., 0, 0, maximum_age_ns=100))
    return RiskRequest(RiskFrame(0, 0, prices),
        (RiskProfile(0, 1, 1, 0, 0, 100, 'gross',
            tuple(CollateralSchedule(i, (CollateralTier(None, 1.),)) for i in (0, 1)), MarginParameters(.1, .05)),),
        obligations=(RiskObligation(17, 0, 0, 10, 50, 0),), horizons=(10, 50))


def request():
    prices = risk().frame.fx
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=16, maximum_reports_per_order=32,
        maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind='spot', base=1, quote=0,
            price_quantum='1', quantity_quantum='1', minimum_lots=1, maximum_lots=100,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000),),
        initial_risk=risk(), risk_observation_plan=OrderRiskObservationPlanV2())
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency('1'), FinancialCurrency('1')),
        operations=(), as_of=100, reporting_currency=0, fx=prices, order_bundle=orders,
        admission='model_proposal', retention='audit')


def test_v2_binds_typed_horizons_and_obligations_to_distinct_capability():
    req = request(); envelope = FinancialExecutionRequestV1(financial=req)
    assert 'order_risk_observations_v2' in envelope.handshake.required_capabilities
    assert 'order_risk_observations_v1' not in envelope.handshake.required_capabilities
    assert envelope.financial.order_bundle.initial_risk.obligations == risk().obligations
    assert envelope.financial.order_bundle.initial_risk.horizons == (10, 50)


def test_v1_keeps_its_rejection_and_root_identity_separate():
    req = request(); orders = req.order_bundle
    with pytest.raises(ValueError, match='bounded gross'):
        replace(orders, risk_observation_plan=OrderRiskObservationPlan())
    ordinary = replace(orders, initial_risk=replace(orders.initial_risk, obligations=(), horizons=()))
    v1 = replace(req, order_bundle=replace(ordinary, risk_observation_plan=OrderRiskObservationPlan()))
    v2 = replace(req, order_bundle=ordinary)
    assert financial_wfo_economics_identity(v1) != financial_wfo_economics_identity(v2)
    assert 'order_risk_observations_v1' in FinancialExecutionRequestV1(financial=v1).handshake.required_capabilities


@pytest.mark.parametrize('source', ['', 'committed_carry_prices_v1', 'latest', 1, True, None])
def test_v2_never_selects_an_implicit_or_v1_source(source):
    with pytest.raises(ValueError, match='source'): OrderRiskObservationPlanV2(source)


@pytest.mark.parametrize('schema', [1, 3, True])
def test_tampered_v2_schema_is_refused_before_native(schema):
    req = request(); object.__setattr__(req.order_bundle.risk_observation_plan, 'schema_version', schema)
    with pytest.raises(ContractError, match='SCHEMA_VERSION_MISMATCH'):
        FinancialExecutionRequestV1(financial=req)


@pytest.mark.parametrize('field,value', [('scenarios', (NS(),)), ('commitments', (NS(),)),
    ('factor_bands', (NS(),)), ('planner', RiskPlanner(0))])
def test_live_price_selection_does_not_reinterpret_advanced_risk(field, value):
    orders = request().order_bundle
    with pytest.raises(ValueError, match='without scenario/factor/planner'):
        replace(orders, initial_risk=replace(orders.initial_risk, **{field: value}))


def test_v2_rejects_missing_risk_and_recorded_facts():
    plan = OrderRiskObservationPlanV2()
    with pytest.raises(ValueError, match='require initial_risk'):
        plan.validate_bundle(NS(initial_risk=None))
    with pytest.raises(ValueError, match='recorded facts'):
        plan.validate_bundle(NS(initial_risk=risk(), recorded_reports=(NS(),)))


@pytest.mark.parametrize('route', ['component', 'envelope'])
def test_old_native_cannot_fall_back_or_construct_owner(route, monkeypatch):
    req = request(); envelope = FinancialExecutionRequestV1(financial=req); calls = []
    fake = NS(q121_boundary_descriptor=lambda: asdict(replace(envelope.handshake,
        required_capabilities=tuple(c for c in envelope.handshake.required_capabilities if c != 'order_risk_observations_v2'))),
        run_financial_account_v1=lambda *a: calls.append(a), ORDER_RISK_OBSERVATION_V2_SCHEMA_VERSION=2)
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(ContractError, match='MISSING_NATIVE_CAPABILITY.*order_risk_observations_v2'):
        native_financial_module(req if route=='component' else envelope)
    assert calls == []


@pytest.mark.parametrize('flag', [None, 0, 1, True])
def test_v2_capability_also_needs_exact_compiled_source_version(flag, monkeypatch):
    req = request(); envelope = FinancialExecutionRequestV1(financial=req); calls = []
    fake = NS(q121_boundary_descriptor=lambda: asdict(envelope.handshake), ORDER_EXECUTION_SCHEMA_VERSION=1,
        FINANCIAL_RISK_SCHEMA_VERSION=1, ORDER_RISK_OBSERVATION_V2_SCHEMA_VERSION=flag,
        run_financial_account_v1=lambda *a: calls.append(a))
    monkeypatch.setitem(sys.modules, '_quantbt_native', fake)
    with pytest.raises(RuntimeError, match='order-risk observations v2'):
        native_financial_module(envelope)
    assert calls == []


def test_v2_package_policy_update_cannot_switch_to_scenario_risk():
    policy = risk()
    update = NS(request=replace(policy, profiles=(replace(policy.profiles[0], method='scenario'),)))
    with pytest.raises(ValueError, match='without scenario/factor/planner'):
        OrderRiskObservationPlanV2().validate_bundle(NS(initial_risk=policy, recorded_reports=(),
            package_bundle=NS(risk_updates=(update,))))


def test_v2_package_policy_update_keeps_original_currency_identity():
    policy = risk()
    update = NS(request=replace(policy, frame=replace(policy.frame, risk_currency=1)))
    with pytest.raises(ValueError, match='identity/dimensions'):
        OrderRiskObservationPlanV2().validate_bundle(NS(initial_risk=policy, recorded_reports=(),
            package_bundle=NS(risk_updates=(update,))))
