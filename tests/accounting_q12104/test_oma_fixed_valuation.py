from dataclasses import replace
from types import MappingProxyType

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_observations import financial_observation_identity
from quantbt.backends.financial_replay_adapter import OBSERVATION_IDENTITY_KEY
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_execution_binding import executed_financial_binding
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
                                          FinancialReplayRequest)
from quantbt.core.outcome_source import OutcomeInvalid
from quantbt.metrics.reporting.flow_units import FlowAwareReportingContractV1


MINUTE = 60_000_000_000
BASIS = FlowAwareReportingContractV1("currency:0", "currency:0")


def audited(request):
    return FinancialAuditedReplayRequestV2.from_financial(request, audit_plan=FinancialAuditPlanV1(opening_at=0,
        maximum_operations=128, maximum_cash_postings=256, maximum_position_postings=256,
        maximum_state_cells=2048, maximum_auxiliary_rows=2048))


def execute(request):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=request)


def marks_request(maximum_age_ns=10 * MINUTE):
    changes = CarryBundle(tuple(CarryEvent(i, "mark", (0, maximum_age_ns), at, at, 9, i, reference=str(mark))
                               for i, at, mark in ((11, MINUTE, 10400), (12, 2 * MINUTE, 8200), (13, 3 * MINUTE, 9800))))
    return FinancialReplayRequest((0,), (FinancialCurrency("1"),), (), 3 * MINUTE, 0,
        (FinancialPrice(1., 0, 0, maximum_age_ns=10 * MINUTE),),
        instruments=(FinancialInstrument(0, "1"),), marks=(FinancialPrice(10000., 0, 0, maximum_age_ns=maximum_age_ns),),
        opening_balances=((0, 0, (10000, 0, 0, 0, 0, 0, 0)),), opening_positions=((0, 0, 1, 10000., 0),),
        carry_bundle=changes, retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(MINUTE, 2 * MINUTE), capture_events=False))


def test_fixed_fact_nested_grid_reuses_the_same_executed_owner(monkeypatch):
    request = audited(marks_request())
    result = execute(request)
    import quantbt.backends.financial_replay_adapter as adapter
    monkeypatch.setattr(adapter, "run_financial_replay", lambda *a: pytest.fail("fixed-fact projection must not replay"))
    coarse = result.fixed_fact_valuation(request, sample_times_ns=(), reporting=BASIS)
    fine = result.fixed_fact_valuation(request, sample_times_ns=(MINUTE, 2 * MINUTE), reporting=BASIS)
    assert coarse.status == fine.status == "VALID"
    assert coarse.economic_nav == (10000., 9800.)
    assert fine.economic_nav == fine.unit_nav == (10000., 10400., 8200., 9800.)
    assert coarse.drawdown_depth == pytest.approx(0.02)
    assert fine.drawdown_depth == fine.unit_drawdown_depth == pytest.approx(11 / 52)
    assert coarse.execution_identity == fine.execution_identity and coarse.fingerprint != fine.fingerprint
    assert result.native.posting_count == 0 and result.nav == 9800
    with pytest.raises(ContractError, match="VALUATION_GRID_MISSING"):
        result.fixed_fact_valuation(request, sample_times_ns=(MINUTE + 1,), reporting=BASIS)
    with pytest.raises(OutcomeInvalid, match="request"):
        result.fixed_fact_valuation(audited(marks_request(MINUTE)), sample_times_ns=(), reporting=BASIS)


def test_fixed_fact_binds_retained_history_for_current_and_legacy_execution(monkeypatch):
    raw = marks_request()
    request = audited(raw)
    result = execute(request)
    first, middle, last = raw.carry_bundle.events
    foreign_request = audited(replace(raw, carry_bundle=CarryBundle((first, replace(middle, reference="9500"), last))))
    foreign = execute(foreign_request)
    history = result.observation_history
    other = foreign.observation_history
    assert history.buffers["nav"].shape == other.buffers["nav"].shape
    assert (result.nav, foreign.nav) == (9800, 9800)
    assert foreign.fixed_fact_valuation(foreign_request, sample_times_ns=(MINUTE, 2 * MINUTE),
                                        reporting=BASIS).economic_nav[2] == 9500

    copied = type(history)(buffers=dict(history.buffers), header=dict(history.header))
    execution_id = executed_financial_binding(result.metadata).result_identity
    legacy_metadata = MappingProxyType({
        **result.metadata,
        OBSERVATION_IDENTITY_KEY: financial_observation_identity(history, execution_id),
    })
    legacy = replace(result, metadata=legacy_metadata)
    args = dict(sample_times_ns=(MINUTE, 2 * MINUTE), reporting=BASIS)
    expected_nav = (10000., 10400., 8200., 9800.)

    def deny_native_history_read(cls, native_history):
        pytest.fail("original retained result must not re-adapt native observations")

    with monkeypatch.context() as patch:
        patch.setattr(type(history), "from_native", classmethod(deny_native_history_read))
        assert result.fixed_fact_valuation(request, **args).economic_nav == expected_nav

    for current in (result, legacy):
        valuation = replace(current, observation_history=copied).fixed_fact_valuation(request, **args)
        assert valuation.economic_nav == expected_nav
        with pytest.raises(ContractError, match="VALUATION_OBSERVATION_SOURCE_MISMATCH"):
            replace(current, observation_history=other).fixed_fact_valuation(request, **args)

    foreign_metadata = MappingProxyType({
        **result.metadata,
        OBSERVATION_IDENTITY_KEY: financial_observation_identity(other, execution_id),
    })
    with pytest.raises(ContractError, match="VALUATION_OBSERVATION_SOURCE_MISMATCH"):
        replace(result, metadata=foreign_metadata, observation_history=other).fixed_fact_valuation(request, **args)

    class NativeWithoutObservationHistory:
        observation_history = None

        def __getattr__(self, name):
            return getattr(result.native, name)

    without_history = NativeWithoutObservationHistory()
    for current in (result, legacy):
        with pytest.raises(ContractError, match="VALUATION_OBSERVATION_SOURCE_REQUIRED"):
            replace(current, native=without_history).fixed_fact_valuation(request, **args)


def test_withdrawal_and_atomic_fee_use_native_flow_reconciliation_once():
    flow = FinancialOperation(1, 1, "capital", (0, -1, 0, 40), MINUTE, MINUTE, fees=((0, 6, 801),))
    request = FinancialReplayRequest((0,), (FinancialCurrency("1"),), (flow,), 2 * MINUTE, 0,
        (FinancialPrice(1., 0, 0, maximum_age_ns=3 * MINUTE),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),), retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(MINUTE,)))
    bound = audited(request)
    result = execute(bound)
    valued = result.fixed_fact_valuation(bound, sample_times_ns=(), reporting=BASIS)
    assert valued.status == "VALID" and valued.capital_operation_count == 1
    assert valued.economic_nav == (100., 100., 54., 54.)
    assert valued.unit_nav == (100., 100., 90., 90.)
    assert valued.drawdown_depth == pytest.approx(0.46)
    assert valued.unit_drawdown_depth == pytest.approx(0.10)
    no_events = audited(replace(request, observation_plan=replace(request.observation_plan, capture_events=False)))
    with pytest.raises(ContractError, match="VALUATION_POSTING_MARKS_REQUIRED"):
        execute(no_events).fixed_fact_valuation(no_events, sample_times_ns=(), reporting=BASIS)


def test_fixed_fact_gaps_retain_the_requested_clock_and_missing_value():
    request = audited(replace(marks_request(), carry_bundle=None,
        marks=(FinancialPrice(10000., 0, 0, maximum_age_ns=MINUTE),)))
    result = execute(request)
    valued = result.fixed_fact_valuation(request, sample_times_ns=(MINUTE, 2 * MINUTE), reporting=BASIS)
    assert valued.sampled_at_ns == (0, MINUTE, 2 * MINUTE, 3 * MINUTE)
    assert valued.economic_nav == (10000., 10000., None, None)
    assert valued.status == "UNAVAILABLE" and "StaleMark" in valued.reason
    assert valued.drawdown_depth is None and valued.unit_drawdown_depth is None


@pytest.mark.parametrize("side,expected", [(1, 600.), (-1, 1000.)])
def test_inverse_fixed_fact_marks_keep_coin_pnl_and_reporting_fx_distinct(side, expected):
    max_age = 5 * MINUTE
    changes = CarryBundle((
        CarryEvent(1, "mark", (0, max_age), MINUTE, MINUTE, 1, 1, reference="8000"),
        CarryEvent(2, "fx", (1, max_age), MINUTE, MINUTE, 1, 2, reference="8000", revision=2),
    ))
    request = audited(FinancialReplayRequest((0,), (FinancialCurrency("0.01"), FinancialCurrency("0.001")),
        (), 2 * MINUTE, 0, (FinancialPrice(1., 0, 0, maximum_age_ns=max_age),
                             FinancialPrice(10000., 0, 0, maximum_age_ns=max_age)),
        instruments=(FinancialInstrument(1, "1", multiplier="1000", product="inverse"),),
        opening_balances=((0, 1, (100, 0, 0, 0, 0, 0, 0)),), opening_positions=((0, 0, side, 10000., 0),),
        marks=(FinancialPrice(10000., 0, 0, maximum_age_ns=max_age),), carry_bundle=changes, retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(MINUTE,), capture_events=False)))
    result = execute(request)
    valuable = result.fixed_fact_valuation(request, sample_times_ns=(MINUTE,), reporting=BASIS)
    assert valuable.status == "VALID" and valuable.economic_nav == pytest.approx((1000., expected, expected))
    assert valuable.capital_operation_count == result.native.posting_count == 0
    assert result.resource_snapshot(account=0).wallets[0].available == 100


@pytest.mark.parametrize("fx_source_first", [False, True])
def test_same_factor_hedge_marks_a_single_account_on_its_union_grid(fx_source_first):
    max_age = 5 * MINUTE
    horizon = 4 * MINUTE
    grid = (MINUTE, 2 * MINUTE, 3 * MINUTE)
    fx_source, mark_source = (1, 2) if fx_source_first else (2, 1)
    events = []
    for sequence, (at, price) in enumerate(zip(grid, (110, 90, 100), strict=True), 1):
        events.extend((
            CarryEvent(2 * sequence, "mark", (0, max_age), at, at,
                       mark_source, sequence, reference=str(price), revision=sequence + 1),
            CarryEvent(2 * sequence + 1, "fx", (1, max_age), at, at,
                       fx_source, sequence, reference=str(price), revision=sequence + 1),
        ))
    request = audited(FinancialReplayRequest(
        (0,), (FinancialCurrency("1"), FinancialCurrency("1")), (), horizon, 0,
        (FinancialPrice(1., 0, 0, maximum_age_ns=max_age),
         FinancialPrice(100., 0, 0, maximum_age_ns=max_age)),
        instruments=(FinancialInstrument(0, "1"),),
        marks=(FinancialPrice(100., 0, 0, maximum_age_ns=max_age),),
        opening_balances=((0, 1, (1, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, -1, 100., 0),),
        carry_bundle=CarryBundle(tuple(events)), retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=grid, capture_events=False),
    ))
    result = execute(request)
    valued = result.fixed_fact_valuation(request, sample_times_ns=grid, reporting=BASIS)
    assert valued.status == "VALID"
    assert valued.sampled_at_ns == (0, *grid, horizon)
    assert valued.unit_nav == valued.economic_nav == (100.,) * 5
    assert valued.drawdown_depth == valued.unit_drawdown_depth == 0.
    assert valued.capital_operation_count == result.native.posting_count == 0
