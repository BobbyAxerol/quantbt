"""Financial planning/callback source witnesses; zero native/account execution."""
from copy import deepcopy
from dataclasses import fields, replace
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.backends._financial_callback import FinancialCallbackPolicy, dispatch_callback
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_wfo_runtime import _PermittedFinancialCallbacks
from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.event_chronology_contract import EVENT_LIFECYCLE_V4_CHRONOLOGICAL
from quantbt.core.event_contracts import get_event_clock_contract
from quantbt.core.execution_contract import (
    EXECUTION_CONTRACT_REGISTRY, EntryMarginPolicy, ExecutionContract, IntrabarSameBarPolicy,
)
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_wfo import FinancialWfoExecutionV1, FinancialWfoPeriodV1, FinancialWfoProviderV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.product_contracts import (
    NativePackageCompatibilityError, native_runtime_product_descriptor, require_native_package_pair,
    validate_native_runtime_product_descriptor,
)
from quantbt.financial_wfo import FinancialWfoWindowV1, stitch_financial_windows
from quantbt.optimization.work_capture import capture_actual_work

HOUR, DAY = 3_600_000_000_000, 86_400_000_000_000


def build(value):
    return FinancialWfoExecutionV1(request=FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"),), operations=(), as_of=value.period.closing_at_ns,
        reporting_currency=0, fx=(FinancialPrice(1., value.period.opening_at_ns,
            value.period.opening_at_ns, maximum_age_ns=value.period.closing_at_ns-value.period.opening_at_ns),),
        opening_balances=((0, 0, (20000, 0, 0, 0, 0, 0, 0)),), retention=value.retention,
        observation_plan=FinancialObservationPlan(opening_at=value.period.opening_at_ns,
            grid_times=value.period.daily_grid)))


@pytest.fixture
def provider():
    p = FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=2*DAY,
                            first_action_at_ns=HOUR, interval_ns=HOUR)
    request = build(NS(period=p, retention="score")).request
    return FinancialWfoProviderV1(provider_id="boundary-no-account-v1",
        economics_id=financial_wfo_economics_identity(request), build=build)


def window(provider, start="2022-01-01T01:00Z", end="2022-01-03T00:00Z", **kwargs):
    return FinancialWfoWindowV1(route="event_driven", index=pd.date_range(start, end, freq="h"),
        provider=provider, params={"lookback": 24}, source_signature="b" * 64,
        interval_ns=HOUR, **kwargs)


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_default_none_survives_replace_slice_prepare_and_continuous_stitch(provider, retention):
    first = window(provider)
    assert first.multi_tp is None
    assert next(f for f in fields(type(first)) if f.name == "multi_tp").default is None
    changed = replace(first, params={"lookback": 48})
    sliced = changed.slice(changed.index[:24])
    assert sliced.multi_tp is None and sliced.params == {"lookback": 48}
    prepared = sliced.prepare(retention)
    assert prepared.request.retention == retention
    second = window(provider, "2022-01-03T01:00Z", "2022-01-05T00:00Z")
    full = stitch_financial_windows((first, second), pd.date_range(first.index[0], second.index[-1], freq="h"))
    assert full.multi_tp is None and all(p.multi_tp is None for p in full.parts)
    request = full.prepare(retention).request
    assert request.observation_plan.opening_at == first.period.opening_at_ns
    assert request.as_of == second.period.closing_at_ns
    assert request.opening_balances == prepared.request.opening_balances
    assert financial_wfo_economics_identity(request) == provider.economics_id


@pytest.mark.parametrize("value", [False, 0, "", (), {}, object()])
def test_financial_window_rejects_every_non_none_multi_tp_before_builder(provider, value):
    calls = []
    provider = replace(provider, build=lambda request: calls.append(request))
    with pytest.raises(ValueError, match="financial WFO cannot consume an intrabar multi_tp plan"):
        window(provider, multi_tp=value)
    with pytest.raises(ValueError, match="financial WFO cannot consume an intrabar multi_tp plan"):
        replace(window(provider), multi_tp=value)
    assert calls == []


def test_even_valid_intrabar_plan_cannot_silently_enter_financial_route(provider):
    target = MultiTpTargetV1(LevelSpecV1("distance_ticks", 2), QuantitySpecV1("share", 1, 2),
                             RoundingMode.TOWARD_ZERO)
    plan = IntrabarMultiTpPlanV1.for_bars((target,), 48)
    before = plan.as_native().copy()
    with pytest.raises(ValueError, match="financial WFO cannot consume"):
        window(provider, multi_tp=plan)
    np.testing.assert_array_equal(plan.as_native(), before)


@pytest.mark.parametrize("name", tuple(EXECUTION_CONTRACT_REGISTRY))
def test_legacy_registry_margin_contract_round_trips_without_post_fee(name):
    contract = EXECUTION_CONTRACT_REGISTRY[name]
    assert contract.entry_margin_policy is EntryMarginPolicy.LEGACY_PRE_FEE_V1
    metadata = contract.to_metadata()
    assert "entry_margin_policy" not in metadata
    assert ExecutionContract.from_metadata(metadata) == contract
    assert ExecutionContract.from_metadata(contract) is contract


def test_chronology_post_fee_is_explicit_only_and_separate_from_legacy():
    explicit = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH)
    assert explicit.entry_margin_policy is EntryMarginPolicy.POST_ENTRY_FEE_V1
    assert ExecutionContract.from_metadata(explicit.to_metadata()) == explicit
    assert explicit.engine_id not in EXECUTION_CONTRACT_REGISTRY
    clock = get_event_clock_contract(EVENT_LIFECYCLE_V4_CHRONOLOGICAL)
    assert get_event_clock_contract(clock) is clock
    assert get_event_clock_contract(clock.contract_code) == clock
    assert clock.contract_id == EVENT_LIFECYCLE_V4_CHRONOLOGICAL


@pytest.mark.parametrize("field", [f.name for f in fields(BoundaryHandshakeV1) if f.name != "required_capabilities"])
def test_each_handshake_schema_or_version_mismatch_rejects_without_execution(field):
    request = BoundaryHandshakeV1(required_capabilities=("financial_transport_v1",))
    values = {f.name: getattr(request, f.name) for f in fields(request)}
    values[field] = "unsupported-v999"
    calls = []
    reader = NS(q121_boundary_descriptor=lambda: calls.append("descriptor") or values)
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        require_native_boundary(request, reader)
    assert calls == ["descriptor"]


def test_missing_capability_or_descriptor_is_not_granted_by_version():
    request = BoundaryHandshakeV1(required_capabilities=("financial_transport_v1",))
    plain = {f.name: getattr(BoundaryHandshakeV1(), f.name) for f in fields(request)}
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        require_native_boundary(request, NS(__version__="0.4.4", q121_boundary_descriptor=lambda: plain))
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        require_native_boundary(request, NS(__version__="0.4.4"))
    plain["required_capabilities"] = ("financial_transport_v1",)
    assert require_native_boundary(request, NS(q121_boundary_descriptor=lambda: plain)) == request.fingerprint


@pytest.mark.parametrize("field", ["product_registry_fingerprint", "lifecycle_registry_fingerprint",
                                   "core_package_version", "native_package_version", "command_abi", "result_abi"])
def test_product_descriptor_cannot_be_reused_with_changed_identity(field):
    value = native_runtime_product_descriptor()
    pair = require_native_package_pair("1.4.0", "0.4.6")
    validate_native_runtime_product_descriptor(value, pair=pair)
    changed = deepcopy(value)
    changed[field] = "unsupported-v999"
    with pytest.raises(NativePackageCompatibilityError, match="descriptor mismatch"):
        validate_native_runtime_product_descriptor(changed, pair=pair)
    assert value == native_runtime_product_descriptor()


def periods():
    return (FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=2*DAY,
                first_action_at_ns=HOUR, interval_ns=HOUR),
            FinancialWfoPeriodV1(opening_at_ns=2*DAY, closing_at_ns=4*DAY,
                first_action_at_ns=2*DAY+HOUR, interval_ns=HOUR))


@pytest.mark.parametrize("capturing", [False, True])
def test_real_permitted_wrapper_protocol_gates_adjacent_policy_boundaries_once(capturing):
    times, counts = [], []
    policy = _PermittedFinancialCallbacks(NS(on_order_event=lambda context:
        times.append(context.received_at) or (context.received_at,)), periods())
    assert isinstance(policy, FinancialCallbackPolicy)
    work = NS(callback=lambda: counts.append("callback")) if capturing else None
    for at in (0, HOUR-1, HOUR, 2*DAY-1, 2*DAY, 2*DAY+HOUR-1, 2*DAY+HOUR, 4*DAY-1, 4*DAY):
        permitted = at in {HOUR, 2*DAY-1, 2*DAY+HOUR, 4*DAY-1}
        assert dispatch_callback(policy, policy.on_order_event, NS(received_at=at), work) == (
            (at,) if permitted else ())
    assert times == [HOUR, 2*DAY-1, 2*DAY+HOUR, 4*DAY-1]
    assert counts == ["callback"] * (4 if capturing else 0)


@pytest.mark.parametrize("failure", [ValueError("original-user-error"), KeyboardInterrupt("original-cancel")])
def test_permitted_wrapper_keeps_original_failure_and_staged_prefix(failure):
    command = OrderExecutionCommand(command_id=1, action="cancel", order_id=1)
    context = FinancialOrderContext(observations=NS(received_at=HOUR), _maximum=4)
    counts = []
    def callback(current):
        current.submit(command)
        raise failure
    wrapped = _PermittedFinancialCallbacks(NS(on_order_event=callback), periods())
    with pytest.raises(type(failure)) as caught:
        dispatch_callback(wrapped, wrapped.on_order_event, context, NS(callback=lambda: counts.append(1)))
    assert caught.value is failure and counts == [1]
    assert context._commands == [command]


def test_actual_source_capture_counts_only_permitted_user_and_keeps_error_type():
    failure = LookupError("source callback failure")
    calls = []
    def callback(context):
        calls.append(context.received_at)
        raise failure
    policy = _PermittedFinancialCallbacks(NS(on_order_event=callback), periods())
    with capture_actual_work(run_id="carry-wrapper-source", producer_revision="c" * 64) as capture:
        assert dispatch_callback(policy, policy.on_order_event, NS(received_at=0), None) == ()
        with pytest.raises(LookupError) as caught:
            dispatch_callback(policy, policy.on_order_event, NS(received_at=HOUR), None)
        assert dispatch_callback(policy, policy.on_order_event, NS(received_at=2*DAY), None) == ()
    row, = capture.snapshot().records
    assert caught.value is failure and calls == [HOUR]
    assert row.kind == "user_callback" and row.outcome == "FAILED"
    assert row.exception_type == "builtins.LookupError"
