"""Cold typed contracts only; these tests do not certify native execution."""
from dataclasses import FrozenInstanceError, replace
import copy
import pickle

import pytest

from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionOpportunity,
    OrderExecutionProfile, OrderExecutionScheduledCommand,
)


def profile():
    return OrderExecutionProfile(revision=1, maximum_orders=16,
        maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=4, amend_latency_ns=0,
        feedback_latency_ns=2)


def instrument():
    return OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot",
        base=1, quote=0, price_quantum="0.01", quantity_quantum="0.01",
        minimum_lots=1, maximum_lots=100000, minimum_quote_notional_count=0)


def place(**changes):
    fields = dict(command_id=1, action="place", order_id=7, task_id=9, revision_id=1,
        account=0, symbol=0, side=1, style="limit", price_ticks=10000,
        tif="gtc", demand_unit="lots", demand_count=10, reduce_only=False,
        post_only=False)
    fields.update(changes)
    return OrderExecutionCommand(**fields)


def scheduled():
    return OrderExecutionScheduledCommand(command=place(), event_id=1, source_id=1,
        source_sequence=0, economic_at=0, available_at=0, received_at=0)


@pytest.mark.parametrize("transform", [copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_frozen_request_remains_frozen_after_copy_and_pickle(transform):
    value = OrderExecutionBundle(profile=profile(), instruments=(instrument(),),
        scheduled_commands=(scheduled(),), decision_times=(0, 12, 20, 28))
    restored = transform(value)
    assert restored == value
    assert type(restored.instruments) is tuple
    assert type(restored.decision_times) is tuple
    with pytest.raises(FrozenInstanceError):
        restored.started_at = 5
    with pytest.raises(FrozenInstanceError):
        restored.instruments[0].minimum_lots = 3


@pytest.mark.parametrize("field,value", [
    ("command_id", True), ("order_id", 1.0), ("order_id", 1 << 63),
    ("demand_count", 0), ("demand_count", True), ("side", 0),
    ("style", "stop"), ("post_only", 1), ("reduce_only", None),
    ("price_ticks", None), ("tif", "gtd"), ("expires_at", 12),
])
def test_place_rejects_ambiguous_or_unrepresentable_structural_fields(field, value):
    with pytest.raises((ValueError, TypeError)):
        place(**{field: value})


@pytest.mark.parametrize("rate", ["NaN", "Infinity", "-Infinity", "0.0000000000000000001", "1e100", "170141183460469231731687303715884105728"])
def test_nonfinite_off_precision_or_overflow_fee_rate_is_not_lowered(rate):
    with pytest.raises(ValueError):
        OrderExecutionFee(currency=0, basis="quote_notional", rate=rate, minimum_count=0)


def test_exact_signed_fee_spelling_is_retained_without_float_conversion():
    value = OrderExecutionFee(currency=0, basis="quote_notional", rate=" -0.0_1e-2 ", minimum_count=0)
    assert value.rate == " -0.0_1e-2 "


@pytest.mark.parametrize("field,value", [
    ("event_id", 1 << 56), ("source_id", 1 << 63), ("source_id", 0),
    ("received_at", -1), ("economic_at", 1), ("microstep", -1),
])
def test_order_event_reserved_namespaces_and_knowledge_order_are_explicit(field, value):
    with pytest.raises((ValueError, TypeError)):
        replace(scheduled(), **{field: value})


def test_action_fields_do_not_silently_change_amend_or_cancel_meaning():
    cancel = OrderExecutionCommand(command_id=2, action="cancel", order_id=7)
    amend = OrderExecutionCommand(command_id=3, action="amend", order_id=7,
        revision_id=2, demand_unit="lots", demand_count=8)
    assert cancel.action == "cancel"
    assert amend.demand_count == 8
    with pytest.raises(ValueError):
        replace(cancel, demand_count=8)
    with pytest.raises(ValueError):
        replace(amend, side=-1)


def test_mutable_collections_and_excessive_joint_capacity_are_rejected():
    with pytest.raises(TypeError):
        OrderExecutionBundle(profile=profile(), instruments=[instrument()])
    with pytest.raises(ValueError):
        replace(profile(), maximum_orders=4096, maximum_reports_per_order=4096)
    with pytest.raises(TypeError):
        OrderExecutionBundle(profile=profile(), instruments=(instrument(),), decision_times=(True,))


def test_synthetic_opportunity_is_not_a_prescribed_fill_and_retains_clocks():
    opportunity = OrderExecutionOpportunity(event_id=2, source_id=2, source_sequence=0,
        economic_at=10, available_at=10, received_at=12, liquidity_id=1,
        symbol=0, side=1, price_ticks=10000, lots=300, role="taker", maximum_age_ns=0)
    bundle = OrderExecutionBundle(profile=profile(), instruments=(instrument(),),
        opportunities=(opportunity,))
    assert not bundle.scheduled_commands
    assert bundle.opportunities[0].received_at == 12


@pytest.mark.parametrize("field,value", [
    ("maximum_events", 0), ("maximum_events", True), ("maximum_events", 1_000_001),
    ("max_events_per_timestamp", 0), ("max_events_per_timestamp", 1.0),
    ("max_microstep", -1), ("max_microstep", 1 << 32),
])
def test_clock_capacity_is_exact_bounded_and_not_automatically_grown(field, value):
    with pytest.raises((TypeError, ValueError)):
        OrderExecutionBundle(profile=profile(), instruments=(instrument(),), **{field: value})


def test_input_capacity_counts_setup_before_any_generated_execution():
    with pytest.raises(ValueError, match="maximum_events"):
        OrderExecutionBundle(profile=profile(), instruments=(instrument(),), maximum_events=1,
            scheduled_commands=(scheduled(),))


@pytest.mark.parametrize("mode", ["unknown", None, 0])
def test_report_mode_is_explicit_and_never_inferred_from_source_field_names(mode):
    with pytest.raises(ValueError):
        replace(profile(), report_mode=mode)


def test_cumulative_mode_is_an_explicit_frozen_contract():
    value = replace(profile(), report_mode="cumulative")
    assert pickle.loads(pickle.dumps(value)).report_mode == "cumulative"


def test_old_wheel_cannot_silently_ignore_an_opted_in_order_bundle(monkeypatch):
    import sys
    from types import SimpleNamespace
    from quantbt.core.financial_replay import FinancialReplayRequest, FinancialCurrency, run_financial_replay

    calls = []
    monkeypatch.setitem(sys.modules, "_quantbt_native",
        SimpleNamespace(run_financial_account_v1=lambda request: calls.append(request)))
    request = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        operations=(), as_of=12, reporting_currency=0, fx=(),
        order_bundle=OrderExecutionBundle(profile=profile(), instruments=(instrument(),)))
    with pytest.raises(RuntimeError, match="order-execution schema"):
        run_financial_replay(request)
    assert calls == []
