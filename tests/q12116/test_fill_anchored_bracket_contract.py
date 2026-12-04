"""Source-only contract witnesses, authored NOT_RUN while writers are active.

The source harness supplies quantbt/core namespaces. No SDK initialization,
native/account execution, compilation or JIT is needed by these tests.
"""
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, asdict, dataclass, fields, replace
from enum import Enum
import inspect
import pickle
import sys
from types import ModuleType, SimpleNamespace
from typing import Literal, get_args, get_type_hints

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.contracts.contingent import (
    LevelSpecV1, QuantitySpecV1, TargetAllocationV1, allocate_targets_v1,
)
from quantbt.contracts.numeric import RoundingMode
from quantbt.core import financial_transport as transport, order_algorithms as algorithms
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialOperation, FinancialReplayRequest, native_financial_module,
)
from quantbt.core.order_contingent import (
    ActualFillBracket, CAPABILITY, FillProfitTarget, required_capabilities,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionProfile,
)
from quantbt.core.order_execution_rules import (
    OrderExecutionDefinition, OrderExecutionFeeProfile, OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)


def target(quantity=None, **changes):
    values = dict(trigger=LevelSpecV1("distance_ticks", 10),
                  limit=LevelSpecV1("distance_ticks", 9),
                  quantity=quantity if quantity is not None else QuantitySpecV1("share", 1, 5),
                  rounding=RoundingMode.EXACT)
    return FillProfitTarget(**(values | changes))


def policy(**changes):
    values = dict(activation="first_fill", anchor="activation_vwap", oco="fill", source="last",
                  stop=LevelSpecV1("fraction", 1, 10), stop_rounding=RoundingMode.FLOOR,
                  take_profits=(target(),) * 4)
    return ActualFillBracket(**(values | changes))


def template(**changes):
    values = dict(command_id=1, action="place", order_id=100, task_id=20, revision_id=0,
                  account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
                  demand_unit="lots", demand_count=10, reduce_only=False, post_only=False)
    return OrderExecutionCommand(**(values | changes))


def task(value=None, entry=None, **changes):
    values = dict(policy_id=7, profile_revision=1, locus="client", starts_at=0, submit_at=10,
                  deadline_at=100, maximum_actions=32, command_id_base=1000,
                  template=entry if entry is not None else template(),
                  policy=value if value is not None else policy())
    return algorithms.ExecutionAlgorithmTask(**(values | changes))


def binding(kind="position", **changes):
    values = dict(symbol=0, definition_revision=1, kind=kind, price_quantum="1",
                  quantity_quantum="1", minimum_lots=1, maximum_lots=1000,
                  minimum_quote_notional_count=0)
    values.update(dict(instrument=0) if kind == "position" else dict(base=0, quote=1))
    return OrderExecutionInstrument(**(values | changes))


def orders(value=None, **changes):
    profile = OrderExecutionProfile(revision=1, maximum_orders=128,
        maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0)
    values = dict(profile=profile, instruments=(binding(),),
                  algorithm_bundle=algorithms.ExecutionAlgorithmBundle(
                      tasks=(value if value is not None else task(),)))
    return OrderExecutionBundle(**(values | changes))


def request(value=None, **changes):
    values = dict(accounts=(0,), currencies=(FinancialCurrency("1"),), operations=(),
                  as_of=100, reporting_currency=0, fx=(None,),
                  order_bundle=value if value is not None else orders())
    return FinancialReplayRequest(**(values | changes))


def legacy_policy(**changes):
    values = dict(activation="incremental", oco="fill", source="last", stop_ticks=90,
                  take_profits=(algorithms.ProfitTarget(trigger_ticks=110, limit_ticks=109, lots=2),))
    return algorithms.AlgorithmBracket(**(values | changes))


def test_shared_types_reexports_and_complete_typed_fields():
    assert algorithms.FillProfitTarget is FillProfitTarget
    assert algorithms.ActualFillBracket is ActualFillBracket
    assert {"FillProfitTarget", "ActualFillBracket"} <= set(algorithms.__all__)
    assert get_type_hints(FillProfitTarget) == dict(
        trigger=LevelSpecV1, limit=LevelSpecV1, quantity=QuantitySpecV1, rounding=RoundingMode)
    assert get_type_hints(ActualFillBracket) == dict(
        activation=Literal["first_fill", "full_fill", "parent_terminal_with_fill"],
        anchor=Literal["first_fill", "activation_vwap"], oco=Literal["fill", "trigger"],
        source=Literal["last", "mark", "index"], stop=LevelSpecV1, stop_rounding=RoundingMode,
        take_profits=tuple[FillProfitTarget, ...], stop_limit=LevelSpecV1 | None,
        stop_expires_at=int | None, kind=Literal["bracket_actual_fill_v1"])
    assert ActualFillBracket in algorithms._POLICY_TYPES
    assert ActualFillBracket in get_args(get_type_hints(algorithms.ExecutionAlgorithmTask)["policy"])
    for cls in (FillProfitTarget, ActualFillBracket):
        assert cls.__dataclass_params__.frozen
        assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in inspect.signature(cls).parameters.values())
    record_fields = {f.name: f for f in fields(ActualFillBracket)}
    assert not record_fields["kind"].init
    assert record_fields["kind"].default == "bracket_actual_fill_v1"
    assert record_fields["stop_limit"].default is record_fields["stop_expires_at"].default is None
    with pytest.raises(TypeError):
        policy(kind="bracket")


@pytest.mark.parametrize("activation", ["first_fill", "full_fill", "parent_terminal_with_fill"])
@pytest.mark.parametrize("anchor", ["first_fill", "activation_vwap"])
@pytest.mark.parametrize("side", [-1, 1])
def test_explicit_activation_and_anchor_keep_the_registered_entry(activation, anchor, side):
    value = policy(activation=activation, anchor=anchor)
    entry = template(side=side)
    result = task(value, entry)
    assert result.policy is value and result.template is entry
    assert not hasattr(value, "anchor_numerator")
    assert not hasattr(value, "activation_lots")


@pytest.mark.parametrize("source", ["last", "mark", "index"])
@pytest.mark.parametrize("oco", ["fill", "trigger"])
@pytest.mark.parametrize("rounding", list(RoundingMode))
def test_all_shared_rounding_modes_and_trigger_sources_are_explicit(source, oco, rounding):
    value = policy(source=source, oco=oco, stop_rounding=rounding,
        stop_limit=LevelSpecV1("distance_ticks", 12), take_profits=(target(rounding=rounding),))
    task(value)
    transport.FinancialExecutionRequestV1(financial=request(orders(task(value)))).validate_components()


def test_records_are_slotted_frozen_hashable_and_copy_pickle_stable():
    value = policy(stop_limit=LevelSpecV1("absolute_ticks", 88), stop_expires_at=80)
    for record in (target(), value, task(value)):
        assert not hasattr(record, "__dict__")
        for clone in (copy(record), deepcopy(record), pickle.loads(pickle.dumps(record))):
            assert clone == record and type(clone) is type(record)
            assert hash(clone) == hash(record)
        with pytest.raises(FrozenInstanceError):
            setattr(record, fields(record)[0].name, None)
        with pytest.raises(FrozenInstanceError):
            delattr(record, fields(record)[0].name)
    with pytest.raises(FrozenInstanceError):
        value.take_profits[0].quantity.numerator = 2
    with pytest.raises(TypeError):
        value.take_profits[0] = target()
    assert replace(value, anchor="first_fill").anchor == "first_fill"
    assert value.anchor == "activation_vwap"


def test_activation_anchor_and_rounding_have_no_implicit_defaults():
    value = policy()
    values = {f.name: getattr(value, f.name) for f in fields(value) if f.init}
    for required in ("activation", "anchor", "oco", "source", "stop", "stop_rounding", "take_profits"):
        with pytest.raises(TypeError, match=required):
            ActualFillBracket(**{name: item for name, item in values.items() if name != required})
    with pytest.raises(TypeError, match="rounding"):
        FillProfitTarget(trigger=value.stop, limit=value.stop, quantity=QuantitySpecV1("share", 1, 5))


@pytest.mark.parametrize("field,bad", [
    ("activation", "incremental"), ("activation", "full_or_cancel"), ("activation", None),
    ("anchor", "requested_price"), ("anchor", 1), ("oco", "cancel"), ("source", "mid"),
    ("stop", {"kind": "distance_ticks", "numerator": 1}), ("stop", 90),
    ("stop", QuantitySpecV1("share", 1, 2)), ("stop_limit", 88),
    ("stop_rounding", "floor"), ("stop_rounding", None),
])
def test_policy_rejects_untyped_or_legacy_values(field, bad):
    with pytest.raises((TypeError, ValueError)):
        policy(**{field: bad})


@pytest.mark.parametrize("field,bad", [
    ("trigger", 110), ("trigger", {}), ("limit", None), ("limit", 109.0),
    ("quantity", 2), ("quantity", {"kind": "share", "numerator": 1, "denominator": 5}),
    ("quantity", LevelSpecV1("absolute_ticks", 2)), ("rounding", "exact"),
    ("rounding", 0), ("rounding", True),
])
def test_target_rejects_untyped_values_without_coercion(field, bad):
    with pytest.raises(TypeError):
        target(**{field: bad})


def test_exact_records_and_enum_cannot_be_impersonated_by_subclasses():
    class LevelChild(LevelSpecV1):
        pass

    class QuantityChild(QuantitySpecV1):
        pass

    class TargetChild(FillProfitTarget):
        pass

    class PolicyChild(ActualFillBracket):
        pass

    class OtherRounding(str, Enum):
        EXACT = "exact"

    for field in ("trigger", "limit"):
        with pytest.raises(TypeError, match="exact LevelSpecV1"):
            target(**{field: LevelChild("distance_ticks", 1)})
    for field in ("stop", "stop_limit"):
        with pytest.raises(TypeError, match="exact LevelSpecV1"):
            policy(**{field: LevelChild("distance_ticks", 1)})
    with pytest.raises(TypeError, match="exact QuantitySpecV1"):
        target(quantity=QuantityChild("share", 1, 5))
    with pytest.raises(TypeError, match="exact RoundingMode"):
        target(rounding=OtherRounding.EXACT)
    with pytest.raises(TypeError, match="exact RoundingMode"):
        policy(stop_rounding=OtherRounding.EXACT)
    original = target()
    child_target = TargetChild(**{f.name: getattr(original, f.name) for f in fields(original)})
    with pytest.raises(TypeError, match="exact FillProfitTarget"):
        policy(take_profits=(child_target,))
    child = PolicyChild(**{f.name: getattr(policy(), f.name) for f in fields(ActualFillBracket) if f.init})
    with pytest.raises(TypeError, match="policy must be"):
        task(child)


@pytest.mark.parametrize("bad", [[], [target()], {0: target()}, (target(), object()), (), (target(),) * 65])
def test_targets_are_an_exact_nonempty_bounded_tuple(bad):
    with pytest.raises((TypeError, ValueError)):
        policy(take_profits=bad)


def test_tuple_subclass_rejects_and_exact_64_target_boundary_is_valid():
    class Targets(tuple):
        pass

    with pytest.raises(TypeError, match="immutable tuple"):
        policy(take_profits=Targets((target(),)))
    value = policy(take_profits=(target(QuantitySpecV1("share", 1, 64)),) * 64)
    assert len(task(value, template(demand_count=128)).policy.take_profits) == 64


@pytest.mark.parametrize("activation", ["first_fill", "parent_terminal_with_fill"])
@pytest.mark.parametrize("quantities", [
    (QuantitySpecV1("fixed_lots", 1),),
    (QuantitySpecV1("share", 1, 5), QuantitySpecV1("fixed_lots", 1)),
])
def test_incremental_and_terminal_partial_reject_fixed_or_mixed_quotas(activation, quantities):
    with pytest.raises(ValueError, match="full_fill.*partial activation requires shares"):
        policy(activation=activation, take_profits=tuple(target(q) for q in quantities))


@pytest.mark.parametrize("quantities", [
    (QuantitySpecV1("fixed_lots", 2), QuantitySpecV1("fixed_lots", 8)),
    (QuantitySpecV1("fixed_lots", 2), QuantitySpecV1("share", 1, 2), QuantitySpecV1("share", 1, 4)),
    (QuantitySpecV1("share", 1),),
])
def test_strict_full_allows_fixed_mixed_and_share_targets(quantities):
    value = policy(activation="full_fill", take_profits=tuple(target(q) for q in quantities))
    assert task(value).policy is value


@pytest.mark.parametrize("demand,quantities", [
    (1, (QuantitySpecV1("share", 3, 5),) * 2),
    (10, (QuantitySpecV1("fixed_lots", 11),)),
    (10, (QuantitySpecV1("fixed_lots", 6), QuantitySpecV1("share", 1, 2))),
])
def test_shared_allocator_rejects_exact_share_fixed_and_mixed_oversubscription(demand, quantities):
    value = policy(activation="full_fill", take_profits=tuple(target(q) for q in quantities))
    with pytest.raises(ContractError) as caught:
        task(value, template(demand_count=demand))
    assert caught.value.code == "TARGET_OVERSUBSCRIPTION"


@pytest.mark.parametrize("activation", ["first_fill", "full_fill", "parent_terminal_with_fill"])
def test_task_validation_delegates_original_demand_to_shared_allocator(monkeypatch, activation):
    calls = []

    def observe(count, quantities):
        calls.append((count, quantities))
        return allocate_targets_v1(count, quantities)

    monkeypatch.setattr(algorithms, "allocate_targets_v1", observe)
    value = policy(activation=activation)
    task(value, template(demand_count=17))
    assert calls == [(17, tuple(t.quantity for t in value.take_profits))]


def test_shared_cumulative_basis_witness_does_not_mutate_or_resolve_the_policy():
    value = policy()
    original = deepcopy(value)
    task(value)
    quantities = tuple(t.quantity for t in value.take_profits)
    first = allocate_targets_v1(4, quantities)
    later = allocate_targets_v1(10, quantities)
    terminal = allocate_targets_v1(7, quantities)
    assert (first.target_lots, first.runner_lots) == ((0, 0, 0, 0), 4)
    assert (later.target_lots, later.runner_lots) == ((2, 2, 2, 2), 2)
    assert (terminal.target_lots, terminal.runner_lots) == ((1, 1, 1, 1), 3)
    assert value == original


@pytest.mark.parametrize("changes", [
    dict(demand_unit="quote_notional"), dict(demand_unit="quote_fee_inclusive"), dict(reduce_only=True),
])
def test_protection_requires_lot_entry_not_quote_budget_or_reduce_only(changes):
    with pytest.raises(ValueError, match="lots demand|entry template"):
        task(entry=template(**changes))


@pytest.mark.parametrize("bad", [True, 80.0, "80", -(2**63) - 1, 2**63])
def test_stop_expiry_requires_exact_signed_int64(bad):
    with pytest.raises((TypeError, ValueError)):
        policy(stop_expires_at=bad)


@pytest.mark.parametrize("expiry", [None, 11, 80, 100])
def test_stop_expiry_may_equal_deadline_but_not_submission(expiry):
    value = policy(stop_expires_at=expiry)
    assert task(value).policy.stop_expires_at == expiry


@pytest.mark.parametrize("expiry", [-(2**63), 0, 10, 101, 2**63 - 1])
def test_stop_expiry_is_bounded_by_task_clocks(expiry):
    with pytest.raises(ValueError, match="submit_at < expiry <= deadline_at"):
        task(policy(stop_expires_at=expiry))


def test_stop_expiry_respects_parent_gtd_and_replace_revalidates():
    entry = template(tif="gtd", expires_at=80)
    value = policy(stop_expires_at=80)
    assert task(value, entry).template.expires_at == 80
    with pytest.raises(ValueError, match="template.expires_at"):
        task(replace(value, stop_expires_at=81), entry)
    with pytest.raises(ValueError, match="submit_at < expiry"):
        replace(task(value), deadline_at=79)
    assert task(policy(), entry).policy.stop_expires_at is None


@pytest.mark.parametrize("side", [-1, 1])
def test_position_long_short_allowed_but_spot_short_protection_rejected(side):
    value = task(entry=template(side=side))
    assert orders(value).algorithm_bundle.tasks == (value,)
    if side == 1:
        assert orders(value, instruments=(binding("spot"),)).algorithm_bundle.tasks == (value,)
    else:
        with pytest.raises(ValueError, match="spot protection is long-only"):
            orders(value, instruments=(binding("spot"),))


@pytest.mark.parametrize("rate,minimum", [("0.001", 0), ("-0.001", 0), ("0", 1)])
@pytest.mark.parametrize("location", ["maker", "taker", "tier", "definition"])
def test_base_fee_protection_guard_covers_initial_future_and_tier_rules(rate, minimum, location):
    fee = OrderExecutionFee(currency=0, basis="base_quantity", rate=rate, minimum_count=minimum)
    spot = binding("spot")
    changes = dict(instruments=(spot,))
    if location in ("maker", "taker"):
        changes["instruments"] = (replace(spot, **{location + "_fees": (fee,)}),)
    elif location == "tier":
        tier = OrderExecutionFeeTier(minimum_committed_count=0, taker_fees=(fee,))
        schedule = OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0, tiers=(tier,))
        changes["fee_profiles"] = (OrderExecutionFeeProfile(account=0, currency=1,
            opening_volume_count=0, schedules=(schedule,)),)
    else:
        changes["definition_events"] = (OrderExecutionDefinition(event_id=1, source_id=1,
            source_sequence=1, economic_at=20, available_at=20, received_at=20,
            binding=replace(spot, maker_fees=(fee,)), display_alias="SPOT", price_tick_multiple=5),)
    with pytest.raises(ValueError, match="base-denominated fees"):
        orders(**changes)


def test_zero_base_fee_and_quote_fee_do_not_become_blanket_spot_rejections():
    zero = OrderExecutionFee(currency=0, basis="base_quantity", rate="0", minimum_count=0)
    quote = OrderExecutionFee(currency=1, basis="quote_notional", rate="0.001", minimum_count=0)
    assert orders(instruments=(binding("spot", maker_fees=(zero,), taker_fees=(quote,)),))


def test_split_protection_retains_command_batch_guard():
    value = orders()
    with pytest.raises(ValueError, match="split protection exceeds command batch capacity"):
        replace(value, profile=replace(value.profile, maximum_commands_per_callback=5))
    assert replace(value, profile=replace(value.profile, maximum_commands_per_callback=6))


def test_legacy_bracket_fields_defaults_and_capabilities_are_unchanged():
    assert [f.name for f in fields(algorithms.AlgorithmBracket)] == [
        "activation", "oco", "source", "stop_ticks", "take_profits", "stop_limit_ticks", "stop_expires_at", "kind"]
    old = legacy_policy()
    assert old.kind == "bracket" and old.stop_limit_ticks is old.stop_expires_at is None
    assert legacy_policy(take_profits=()).take_profits == ()
    bare = request(order_bundle=None)
    old_request = request(orders(task(old)))
    assert required_capabilities(bare) == required_capabilities(old_request) == ()
    assert transport._required_capabilities(bare) == ("financial_account_v1", "financial_envelope_v1")
    old_caps = set(transport._required_capabilities(old_request))
    assert old_caps == {"financial_account_v1", "financial_envelope_v1", "order_execution_v1", "order_algorithms_v1"}
    new_caps = set(transport._required_capabilities(request()))
    assert new_caps == old_caps | {CAPABILITY}
    assert "order_protective_expiry_v1" in transport._required_capabilities(
        request(orders(task(legacy_policy(stop_expires_at=80)))))


def test_discovery_requires_exact_task_and_policy_not_kind_lookalikes():
    real = task()

    def discover(item):
        return required_capabilities(SimpleNamespace(order_bundle=SimpleNamespace(
            algorithm_bundle=SimpleNamespace(tasks=(item,)))))

    assert discover(real) == (CAPABILITY,)
    assert discover(SimpleNamespace(policy=real.policy)) == ()
    class TaskChild(algorithms.ExecutionAlgorithmTask):
        pass

    child = TaskChild(**{f.name: getattr(real, f.name) for f in fields(real) if f.init})
    assert discover(child) == ()
    spoofed = deepcopy(real)
    object.__setattr__(spoofed, "policy", SimpleNamespace(kind="bracket_actual_fill_v1"))
    assert discover(spoofed) == ()
    assert required_capabilities(SimpleNamespace()) == ()
    assert set(required_capabilities(request(orders(task(policy(stop_expires_at=80)))))) == {
        CAPABILITY, "order_protective_expiry_v1"}


def test_envelope_requires_new_capability_and_refuses_explicit_downgrade():
    value = request()
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    assert envelope.financial is value
    assert CAPABILITY in envelope.handshake.required_capabilities
    envelope.validate_components()
    old = replace(envelope.handshake, required_capabilities=tuple(
        cap for cap in envelope.handshake.required_capabilities if cap != CAPABILITY))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        transport.FinancialExecutionRequestV1(financial=value, handshake=old)
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        transport.FinancialExecutionRequestV1.from_mapping(dict(
            schema_version=1, handshake=asdict(old), financial=value))


def test_transport_registers_only_the_two_shared_specs_and_exact_rounding_enum():
    contracts = transport._component_contracts()
    assert {LevelSpecV1, QuantitySpecV1, ActualFillBracket, FillProfitTarget} <= contracts.keys()
    assert TargetAllocationV1 not in contracts

    @dataclass(frozen=True)
    class ForeignRecord:
        value: int

    class ForeignEnum(str, Enum):
        EXACT = "exact"

    for value in (ForeignRecord(1), TargetAllocationV1((1,), 0), ForeignEnum.EXACT):
        with pytest.raises(ContractError, match="not an allowed financial component"):
            transport._validate_tree(value, type(value), "foreign", contracts, set(), set())
    for rounding in RoundingMode:
        transport._validate_tree(rounding, RoundingMode, "rounding", contracts, set(), set())
    for value in ("exact", ForeignEnum.EXACT):
        with pytest.raises(ContractError, match="immutable typed"):
            transport._validate_tree(value, RoundingMode, "rounding", contracts, set(), set())


@pytest.mark.parametrize("field,bad,suffix", [
    ("stop_rounding", "floor", ".stop_rounding"),
    ("stop", {"kind": "fraction", "numerator": 1, "denominator": 10}, ".stop"),
    ("take_profits", [target()], ".take_profits"),
    ("stop_expires_at", True, ".stop_expires_at"), ("kind", "bracket", ".kind"),
])
def test_strict_transport_rechecks_tampered_policy_fields(field, bad, suffix):
    value = request()
    object.__setattr__(value.order_bundle.algorithm_bundle.tasks[0].policy, field, bad)
    with pytest.raises(ContractError) as caught:
        transport.FinancialExecutionRequestV1(financial=value).validate_components()
    assert caught.value.code == "INVALID_FINANCIAL_COMPONENT"
    assert caught.value.field.endswith(suffix)


@pytest.mark.parametrize("record,field,bad,suffix", [
    ("stop", "numerator", 1.0, ".stop.numerator"),
    ("stop", "denominator", True, ".stop.denominator"),
    ("quantity", "numerator", "1", ".quantity.numerator"),
    ("target", "rounding", "exact", ".rounding"),
    ("target", "limit", 109, ".limit"),
])
def test_strict_transport_checks_nested_shared_spec_fields(record, field, bad, suffix):
    value = request()
    bracket = value.order_bundle.algorithm_bundle.tasks[0].policy
    leaf = bracket.stop if record == "stop" else bracket.take_profits[0]
    if record == "quantity":
        leaf = leaf.quantity
    object.__setattr__(leaf, field, bad)
    with pytest.raises(ContractError) as caught:
        transport.FinancialExecutionRequestV1(financial=value).validate_components()
    assert caught.value.code == "INVALID_FINANCIAL_COMPONENT"
    assert caught.value.field.endswith(suffix)


def test_existing_tuple_width_schema_and_cycle_guards_remain_strict():
    with pytest.raises(ContractError, match="tuple width"):
        transport.FinancialExecutionRequestV1(financial=request(
            opening_positions=((0, 0, 0, 0.0),))).validate_components()
    value = request()
    object.__setattr__(value.order_bundle, "schema_version", True)
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        transport.FinancialExecutionRequestV1(financial=value).validate_components()
    operation = FinancialOperation(operation_id=1, source_event_id=1, kind="deposit",
        payload=(0, 0, 1), economic_at=0, available_at=0)
    object.__setattr__(operation, "replacement", operation)
    with pytest.raises(ContractError, match="cyclic component"):
        transport.FinancialExecutionRequestV1(financial=request(operations=(operation,))).validate_components()
    envelope = transport.FinancialExecutionRequestV1(financial=request())
    object.__setattr__(envelope.handshake, "undeclared", 1)
    with pytest.raises(ContractError, match="only its declared fields"):
        envelope.validate_components()


def fake_native(monkeypatch, capabilities=None):
    """Only these boundary tests install a fake module; execution is forbidden."""
    module = ModuleType("_quantbt_native")
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("execute")
        raise AssertionError("no native/account execution is permitted")

    if capabilities is not None:
        def descriptor():
            calls.append("descriptor")
            return asdict(BoundaryHandshakeV1(required_capabilities=tuple(capabilities)))

        module.q121_boundary_descriptor = descriptor
    module.run_financial_account_v1 = forbidden
    module.ORDER_EXECUTION_SCHEMA_VERSION = 1
    module.ORDER_ALGORITHMS_SCHEMA_VERSION = 1
    monkeypatch.setitem(sys.modules, "_quantbt_native", module)
    return module, calls


@pytest.mark.parametrize("form", ["direct", "envelope", "mapping"])
@pytest.mark.parametrize("expiry", [None, 80])
def test_missing_native_capability_rejects_before_execution(monkeypatch, form, expiry):
    value = request(orders(task(policy(stop_expires_at=expiry))))
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    offered = set(envelope.handshake.required_capabilities) - {CAPABILITY}
    _, calls = fake_native(monkeypatch, offered)
    argument = dict(direct=value, envelope=envelope, mapping=dict(schema_version=1,
        handshake=envelope.handshake, financial=value))[form]
    with pytest.raises(ContractError) as caught:
        native_financial_module(argument)
    assert caught.value.code == "MISSING_NATIVE_CAPABILITY"
    assert CAPABILITY in str(caught.value)
    assert calls == ["descriptor"]


@pytest.mark.parametrize("enveloped", [False, True])
def test_missing_native_descriptor_cannot_grant_new_policy_by_version(monkeypatch, enveloped):
    module, calls = fake_native(monkeypatch)
    module.__version__ = "0.4.4"
    value = request()
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        native_financial_module(transport.FinancialExecutionRequestV1(financial=value) if enveloped else value)
    assert calls == []


@pytest.mark.parametrize("enveloped", [False, True])
def test_supported_native_descriptor_only_returns_module_without_execution(monkeypatch, enveloped):
    value = request()
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    module, calls = fake_native(monkeypatch, envelope.handshake.required_capabilities)
    assert native_financial_module(envelope if enveloped else value) is module
    assert calls == ["descriptor"]


def test_legacy_direct_request_gains_no_descriptor_requirement(monkeypatch):
    value = request(orders(task(legacy_policy())))
    module, calls = fake_native(monkeypatch)
    assert native_financial_module(value) is module
    assert calls == []
