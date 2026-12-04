"""Literal native NAV witnesses; no private alpha, metric fitting or replay loop."""
from copy import deepcopy
from dataclasses import replace
import pickle
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, native_financial_module, run_financial_replay,
)


def request(retention="audit", *, events=True):
    prices = lambda value, at=0: FinancialPrice(value, at, at, maximum_age_ns=100)
    flow = FinancialOperation(1, 1, "capital", (-1, 0, 0, 200), 20, 20)
    interest = FinancialOperation(2, 2, "accrue_interest", (0, 0, 3), 25, 25)
    claim = FinancialOperation(3, 3, "accrue_receivable", (0, 0, 5), 28, 28)
    carry = CarryBundle(tuple(CarryEvent(i, "mark", (0, 100), at, at, 7, i,
        reference=value) for i, at, value in ((100, 10, "110"), (101, 20, "90"))))
    return FinancialReplayRequest((0,), (FinancialCurrency("1"),),
        (flow, interest, claim), 30, 0, (prices(1),),
        instruments=(FinancialInstrument(0, "1"),), marks=(prices(100),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),), retention=retention,
        carry_bundle=carry, observation_plan=FinancialObservationPlan(
            opening_at=0, grid_times=(0, 10, 15, 20, 30), capture_events=events))


def endpoint(level):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",
        report_level=level)


@pytest.mark.parametrize("level", ["score", "compact", "audit"])
def test_public_open_mtm_flow_and_obligation_history_matches_native_legacy(level):
    value = request(level)
    baseline = endpoint(level).simulate(financial_request=replace(value, observation_plan=None))
    result = endpoint(level).simulate(financial_request=value)
    assert result.nav == baseline.nav == 1192
    for name in ("balance_counts", "position_lots", "position_basis"):
        np.testing.assert_array_equal(getattr(result.native, name), getattr(baseline.native, name))
    assert result.native.posting_count == baseline.native.posting_count
    history = result.observation_history
    assert history.complete and history.schema_version == 1
    b = history.buffers
    np.testing.assert_array_equal(b["nav"][b["kinds"] == 4], [1000, 1010, 1010, 1190, 1192])
    np.testing.assert_array_equal(b["nav"][np.isin(b["kinds"], [2, 3])], [990, 1190])
    np.testing.assert_array_equal(b["flow_counts"][np.isin(b["kinds"], [2, 3])], [0, 1])
    np.testing.assert_array_equal(b["wallet_counts"][-1], [1200, 0, 0, 0, 3, 5, 0])
    assert history.issues == ((),) * len(b["nav"])
    assert result.summary()["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"
    assert result.summary()["financial_observations"]["snapshot_count"] == len(b["nav"])
    assert baseline.observation_history is None and baseline.native.observation_history is None


def test_copy_pickle_input_mutation_and_future_prefix_are_sealed():
    r = request()
    first = endpoint("audit").simulate(financial_request=r).observation_history
    last = r.carry_bundle.events[-1]
    mutation = replace(r, carry_bundle=replace(r.carry_bundle,
        events=r.carry_bundle.events[:-1] + (replace(last, reference="130"),)))
    other = endpoint("audit").simulate(financial_request=mutation).observation_history
    prefix = first.buffers["clocks"][:, 0] < 20
    np.testing.assert_array_equal(first.buffers["nav"][prefix], other.buffers["nav"][prefix])
    assert first.buffers["nav"][-1] != other.buffers["nav"][-1]
    for snapshot in (first, deepcopy(first), pickle.loads(pickle.dumps(first))):
        for name, array in snapshot.buffers.items():
            np.testing.assert_array_equal(array, first.buffers[name])
            with pytest.raises(ValueError):
                array.setflags(write=True)


def test_unavailable_stale_negative_and_delayed_flow_are_explicit():
    r = replace(request(), operations=(), carry_bundle=None)
    future = replace(r, marks=(FinancialPrice(110, 10, 10, maximum_age_ns=100),))
    h = endpoint("audit").simulate(financial_request=future).observation_history
    assert not h.buffers["valid"][0] and np.isnan(h.buffers["nav"][0])
    assert "UnavailableMark" in h.issues[0][0]
    assert h.buffers["nav"][-1] == 1010
    stale = replace(r, marks=(FinancialPrice(100, 0, 0, maximum_age_ns=5),))
    h = endpoint("audit").simulate(financial_request=stale).observation_history
    assert not h.buffers["valid"][-1] and "StaleMark" in h.issues[-1][0]
    negative = replace(r, opening_balances=((0, 0, (-200, 0, 0, 0, 0, 0, 0)),))
    h = endpoint("audit").simulate(financial_request=negative).observation_history
    assert h.buffers["valid"].all() and h.buffers["nav"][-1] == -200
    flow = replace(request().operations[0], economic_at=10, available_at=15)
    h = endpoint("audit").simulate(financial_request=replace(r, operations=(flow, flow))).observation_history
    mask = np.isin(h.buffers["kinds"], [2, 3])
    np.testing.assert_array_equal(h.buffers["clocks"][mask], [[15, 10, 15, 15]] * 2)
    np.testing.assert_array_equal(h.buffers["nav"][mask], [1000, 1200])


def test_old_wheel_rejects_opt_in_before_executing(monkeypatch):
    called = []
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        run_financial_account_v1=lambda request: called.append(request)))
    with pytest.raises(RuntimeError, match="observations v1"):
        native_financial_module(request())
    assert not called


def test_static_public_nav_collection_crosses_native_boundary_once(monkeypatch):
    import _quantbt_native as native
    original = native.run_financial_account_v1
    calls = []
    def execute(value):
        calls.append(value)
        return original(value)
    monkeypatch.setattr(native, "run_financial_account_v1", execute)
    result = endpoint("score").simulate(financial_request=request("score"))
    assert len(calls) == 1 and result.observation_history.complete
    assert result.native.audit_posting_rows == 0
    assert result.native.carry_trace.size == 0


def test_output_capacity_preserves_partial_committed_account():
    r = replace(request(), carry_bundle=None,
        observation_plan=FinancialObservationPlan(opening_at=0, maximum_snapshots=2))
    with pytest.raises(ValueError, match="CommittedOutputIncomplete") as caught:
        run_financial_replay(r)
    partial = caught.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    assert not partial.observation_history.complete
    assert partial.last_committed_operation == 1
    np.testing.assert_array_equal(partial.balance_counts, [1200, 0, 0, 0, 0, 0, 0])


def test_flow_with_fee_is_a_financial_boundary_not_an_automatic_twr_factor():
    r = request()
    flow = replace(r.operations[0], fees=((0, 2, 1000),))
    result = endpoint("audit").simulate(financial_request=replace(r,
        operations=(flow,), carry_bundle=None))
    h = result.observation_history
    np.testing.assert_array_equal(h.buffers["nav"][np.isin(h.buffers["kinds"], [2, 3])], [1000, 1198])
    assert result.summary()["financial_observations"]["flow_return_status"] == "FACTS_ONLY_REQUIRES_FLOW_AND_COST_RECONCILIATION"


@pytest.mark.parametrize("plan_type", [FinancialObservationPlan, FinancialObservationPlanV2])
def test_same_clock_callback_grid_waits_for_committed_actions_without_leaking_audit(plan_type):
    from quantbt.core.order_execution import (
        OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
        OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
    )
    from quantbt.core.risk import (
        CollateralSchedule, CollateralTier, MarginParameters,
        RiskFrame, RiskProfile, RiskRequest,
    )
    base = request()
    initial = RiskRequest(frame=RiskFrame(0, 0, base.fx, base.marks),
        profiles=(RiskProfile(account=0, profile_id=1, revision=1, effective_at=0,
            available_at=0, maximum_age_ns=100, method="gross",
            collateral=(CollateralSchedule(0, (CollateralTier(None, 1.0),)),),
            margin=MarginParameters(0.1, 0.005)),))
    command = OrderExecutionCommand(command_id=10, order_id=10, action="place", task_id=10,
        revision_id=1, account=0, symbol=0, side=1, style="limit", price_ticks=100,
        tif="gtc", demand_unit="lots", demand_count=1, reduce_only=False, post_only=False)
    instrument = OrderExecutionInstrument(symbol=0, definition_revision=1, kind="position",
        instrument=0, price_quantum="1", quantity_quantum="1", minimum_lots=1,
        maximum_lots=100, minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000)
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=4,
        maximum_reports_per_order=16, maximum_commands_per_callback=2,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(instrument,), opportunities=(OrderExecutionOpportunity(event_id=1,
            source_id=1, source_sequence=1, economic_at=10, available_at=10, received_at=10,
            liquidity_id=1, symbol=0, side=1, price_ticks=100, lots=1, role="taker", maximum_age_ns=0),),
        decision_times=(0, 10, 11), maximum_events=256, initial_risk=initial)
    r = replace(request(), operations=(), carry_bundle=None, opening_positions=(),
        order_bundle=bundle, observation_plan=plan_type(
            opening_at=0, grid_times=(0, 10, 11, 30), maximum_snapshots=100))

    class Strategy:
        def __init__(self):
            self.called = 0
        def on_order_event(self, context):
            assert not hasattr(context, "observation_history")
            assert not hasattr(context, "nav_history")
            if self.called == 0:
                context.submit(command)
            self.called += 1

    strategy = Strategy()
    e = QuantBTEndpoint.event_driven(accounting_backend="native_currency_v1",
        backend="rust", profile="audit", input_mode="strategy")
    result = e.simulate(financial_request=r, strategy=strategy)
    assert strategy.called >= 3 and result.native.order_execution.original_fill_count == 1
    h = result.observation_history
    grid = np.flatnonzero((h.buffers["kinds"] == 4) & (h.buffers["clocks"][:, 0] == 10))
    assert len(grid) == 1
    row = grid[0]
    lo, hi = h.buffers["position_offsets"][row:row + 2]
    np.testing.assert_array_equal(h.buffers["position_lots"][lo:hi], [1])
    static = replace(r, order_bundle=replace(bundle, decision_times=(), scheduled_commands=(
        OrderExecutionScheduledCommand(command=command, event_id=10, source_id=10,
            source_sequence=1, economic_at=0, available_at=0, received_at=0),)))
    direct = QuantBTEndpoint.event_driven(accounting_backend="native_currency_v1",
        backend="rust", profile="audit", input_mode="orders").simulate(financial_request=static)
    assert direct.nav == result.nav == 1000
    np.testing.assert_array_equal(direct.native.position_lots, result.native.position_lots)
    assert h.complete
