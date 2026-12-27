"""Quantity-free immutable contract and old-wheel fail-closed cold witnesses."""
from copy import deepcopy
from dataclasses import asdict, fields, FrozenInstanceError, replace
import pickle
import sys
from types import ModuleType

import pytest

from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.contracts._shared import ContractError
from quantbt.core.order_close_all import (CAPABILITY, AccountPositionCloseAllMandateV1 as Mandate,
    AccountPositionCloseAllTaskV1 as Task, ExecutionAlgorithmBundleV2 as Bundle, required_capabilities)
from quantbt.core.order_algorithms import ExecutionAlgorithmBundle
from quantbt.core.order_execution import (OrderExecutionBundle, OrderExecutionCommand,
    OrderExecutionScheduledCommand, OrderExecutionInstrument, OrderExecutionProfile)
from quantbt.core.financial_replay import (FinancialCurrency, FinancialInstrument, FinancialPrice,
    FinancialReplayRequest, native_financial_module)
from quantbt.core.financial_transport import FinancialExecutionRequestV1


def mandate(**changes):
    values = dict(mandate_id=1, revision=2, account=0, symbol=0, instrument=0,
        profile_revision=1, definition_revision=1, known_at=1, effective_from=0, effective_to=100,
        profile_fingerprint="a"*64, definition_fingerprint="b"*64, whole_position_authorized=True)
    values.update(changes); return Mandate(**values)


def task(**changes):
    values = dict(policy_id=7, profile_revision=1, task_id=8, order_id=100,
        command_id_base=1000, account=0, symbol=0, instrument=0, side=-1,
        source="last", trigger_kind="stop_market", trigger_ticks=90,
        starts_at=2, submit_at=3, deadline_at=90, mandate=mandate())
    values.update(changes); return Task(**values)


def request(*, close=True, **changes):
    profile = OrderExecutionProfile(revision=1, maximum_orders=64, maximum_reports_per_order=16,
        maximum_commands_per_callback=8, submit_latency_ns=1, cancel_latency_ns=1,
        amend_latency_ns=1, feedback_latency_ns=1)
    orders = OrderExecutionBundle(profile=profile, instruments=(OrderExecutionInstrument(symbol=0,
        definition_revision=1, kind="position", instrument=0, price_quantum="1", quantity_quantum="1",
        minimum_lots=1, maximum_lots=100, minimum_quote_notional_count=0),),
        algorithm_bundle=Bundle(tasks=(), close_all_tasks=(task(),)) if close else None)
    values = dict(accounts=(0,), currencies=(FinancialCurrency("1"),), operations=(), as_of=100,
        admission="model_proposal",
        reporting_currency=0, fx=(FinancialPrice(1., 0, 0),), instruments=(FinancialInstrument(0, "1"),),
        opening_positions=((0, 0, 2, 100., 0),), order_bundle=orders)
    values.update(changes); return FinancialReplayRequest(**values)


def test_no_quantity_template_or_client_position_and_immutable_roundtrip():
    item = task()
    assert not {"quantity", "lots", "template", "demand_count", "reduce_only", "post_only"} & {f.name for f in fields(item)}
    assert not hasattr(item, "__dict__")
    with pytest.raises(FrozenInstanceError): item.side = 1
    for copied in (deepcopy(item), pickle.loads(pickle.dumps(item))): assert copied == item
    assert len(item.mandate.profile_fingerprint) == 64


@pytest.mark.parametrize("field,value", [("whole_position_authorized", False), ("whole_position_authorized", 1),
    ("scope", "campaign"), ("position_mode", "hedge"), ("margin_mode", "isolated"),
    ("venue", "okx_swap"), ("profile_fingerprint", "A"*64), ("definition_fingerprint", "a"*63),
    ("effective_to", 0), ("account", True), ("mandate_id", -1)])
def test_mandate_cannot_infer_authority_or_coerce_units(field, value):
    with pytest.raises((TypeError, ValueError)): mandate(**{field: value})


@pytest.mark.parametrize("field,value", [("source", "index"), ("side", 0), ("side", True),
    ("trigger_kind", "stop_limit"), ("trigger_ticks", 0), ("starts_at", 4),
    ("deadline_at", 3), ("command_id_base", 2**63-1), ("order_id", 2**63), ("mandate", None)])
def test_task_rejects_unsupported_and_overflow_before_runtime(field, value):
    with pytest.raises((ValueError, TypeError)): task(**{field: value})


@pytest.mark.parametrize("name", ["quantity", "lots", "template", "demand_count", "reduce_only", "post_only"])
def test_no_supplied_quantity_or_forbidden_flags(name):
    with pytest.raises(TypeError): task(**{name: 1})


@pytest.mark.parametrize("changes", [dict(account=1), dict(symbol=1), dict(instrument=1),
    dict(profile_revision=2), dict(known_at=3), dict(effective_from=3), dict(effective_to=89)])
def test_mandate_binds_account_position_profile_and_whole_lifetime(changes):
    with pytest.raises(ValueError): task(mandate=mandate(**changes))


@pytest.mark.parametrize("kind", ["stop_market", "take_profit_market"])
@pytest.mark.parametrize("source", ["last", "mark"])
@pytest.mark.parametrize("side", [-1, 1])
def test_cold_validity_does_not_compute_a_quantity(kind, source, side):
    item = task(trigger_kind=kind, source=source, side=side)
    assert "latched_lots" not in asdict(item) and item.side == side


def test_v1_layout_does_not_gain_fields_or_schema2():
    assert [f.name for f in fields(ExecutionAlgorithmBundle)] == ["tasks", "observations", "schema_version"]
    assert Bundle(tasks=(), close_all_tasks=(task(),)).schema_version == 2
    assert required_capabilities(request(close=False)) == ()


def test_duplicate_physical_position_alias_and_command_ranges_reject():
    base = task()
    for changed in (replace(base, policy_id=8, task_id=9, order_id=101, command_id_base=1002),
        replace(base, policy_id=8, task_id=9, order_id=101, command_id_base=1001)):
        with pytest.raises(ValueError): Bundle(tasks=(), close_all_tasks=(base, changed))
    other = replace(base, symbol=1, policy_id=8, task_id=9, order_id=101, command_id_base=1002,
        mandate=replace(base.mandate, symbol=1))
    with pytest.raises(ValueError): Bundle(tasks=(), close_all_tasks=(base, other))


def test_opening_inventory_is_valid_but_not_used_to_freeze_task_size():
    a = request(); b = replace(a, opening_positions=((0, 0, 5, 110., 0),))
    assert required_capabilities(a) == required_capabilities(b) == (CAPABILITY,)
    assert a.order_bundle.algorithm_bundle == b.order_bundle.algorithm_bundle
    envelope = FinancialExecutionRequestV1(financial=a); envelope.validate_components()
    assert CAPABILITY in envelope.handshake.required_capabilities


@pytest.mark.parametrize("transport", ["component", "envelope", "mapping"])
def test_old_descriptor_refused_before_account_or_bridge_call(transport, monkeypatch):
    component = request(); envelope = FinancialExecutionRequestV1(financial=component)
    caps = tuple(c for c in envelope.handshake.required_capabilities if c != CAPABILITY)
    native = ModuleType("_quantbt_native")
    native.q121_boundary_descriptor = lambda: asdict(BoundaryHandshakeV1(required_capabilities=caps))
    native.run_financial_account_v1 = lambda _: pytest.fail("no native financial execution")
    monkeypatch.setitem(sys.modules, "_quantbt_native", native)
    value = component if transport == "component" else envelope if transport == "envelope" else dict(
        schema_version=1, financial=component, handshake=asdict(envelope.handshake))
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"): native_financial_module(value)


def test_frozen_mandate_tampering_is_revalidated():
    value = request(); mandate = value.order_bundle.algorithm_bundle.close_all_tasks[0].mandate
    object.__setattr__(mandate, "whole_position_authorized", False)
    with pytest.raises(ValueError): required_capabilities(value)


@pytest.mark.parametrize("field,value", [("product_bundle", object()), ("carry_bundle", object()),
    ("operations", (object(),)), ("accounts", (1,)), ("as_of", 1), ("admission", "recorded_fact")])
def test_unknown_external_or_foreign_request_rejects(field, value):
    with pytest.raises((ValueError, TypeError, NotImplementedError)):
        required_capabilities(request(**{field: value}))


def test_ids_above_float_precision_survive_metadata_and_pickle():
    item = task(policy_id=2**64-1, task_id=2**53+1,
        mandate=mandate(mandate_id=2**63+1, revision=2**64-1))
    copied = pickle.loads(pickle.dumps(item))
    assert copied.policy_id == 2**64-1 and copied.task_id == 2**53+1
    assert copied.mandate.mandate_id == 2**63+1


def test_zero_ids_are_not_a_new_implicit_positive_id_convention():
    item = task(policy_id=0, task_id=0, order_id=0, command_id_base=0, profile_revision=0,
        mandate=mandate(mandate_id=0, revision=0, profile_revision=0, definition_revision=0))
    assert item.policy_id == item.order_id == item.mandate.mandate_id == 0


def test_differing_quantity_grids_fail_before_native_access():
    value = request(); changed = replace(value.instruments[0], quantity_quantum="0.1")
    with pytest.raises(ValueError, match="quantity grids"):
        required_capabilities(replace(value, instruments=(changed,)))


def test_reserved_order_or_command_cannot_be_submitted_externally():
    r = request(); bundle = r.order_bundle
    for cid, oid in ((1000, 900), (1001, 900), (9000, 100)):
        scheduled = OrderExecutionScheduledCommand(event_id=10, source_id=2, source_sequence=1,
            economic_at=10, available_at=10, received_at=10,
            command=OrderExecutionCommand(command_id=cid, action="cancel", order_id=oid))
        with pytest.raises(ValueError): replace(bundle, scheduled_commands=(scheduled,))


def test_unknown_bundle_subclass_is_not_promoted():
    class Other(Bundle): pass
    original = request(); bundle = original.order_bundle.algorithm_bundle
    changed = object.__new__(Other)
    for item in fields(bundle): object.__setattr__(changed, item.name, getattr(bundle, item.name))
    object.__setattr__(original.order_bundle, "algorithm_bundle", changed)
    with pytest.raises(TypeError): required_capabilities(original)


def test_feedback_public_adapter_rejects_before_registered_execution_stub():
    from types import SimpleNamespace
    from tests.q12116.test_venue_attached_route import adapter
    log = []
    with pytest.raises(NotImplementedError, match="static native-currency orders"):
        adapter(log)(request(), strategy=SimpleNamespace(on_order_event=lambda c: None),
            input_mode="strategy", report_level="score")
    assert not log


def test_public_adapter_uses_native_snapshot_not_python_opening_quantity():
    from types import SimpleNamespace
    from unittest.mock import patch
    from quantbt.backends import financial_order_adapter as module
    log = []
    recorded = dict(schema="registered-source-stub-not-account", tasks=[dict(latched_lots=5)])
    raw = SimpleNamespace(order_execution=SimpleNamespace(close_all_states=lambda: recorded))

    def execute_stub(r):
        log.append(r)
        return raw

    def adapt_stub(request, native, *, extra_metadata, execution_binding):
        return dict(raw=native, metadata=extra_metadata, execution_binding=execution_binding)

    r = request()  # Opening inventory2 is not an authority for trigger quantity5.
    with patch.object(module, "run_financial_replay", execute_stub), patch.object(
        module, "adapt_native_financial_result", adapt_stub
    ):
        result = module.run_native_financial_orders(r, strategy=None, input_mode="orders", report_level="score")
    assert log == [r] and result["raw"] is raw
    assert result["metadata"]["account_position_close_all_v1"] is recorded
    assert result["metadata"]["close_all_quantity_authority"] == "COMMITTED_NATIVE_POSITION_AT_TRIGGER"
    assert result["metadata"]["close_all_venue_equivalence"] is False
