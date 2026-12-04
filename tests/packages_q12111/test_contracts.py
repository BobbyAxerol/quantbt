"""Cold Q121-11 inputs only; execution and public-route evidence belong to MAIN."""
import copy
from dataclasses import FrozenInstanceError, fields, replace
import pickle

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.package_execution import (
    PackageExecutionBundle, PackageFinancial, PackageHedge, PackagePlan,
    PackageResource, PackageTrade,
)
from quantbt.core.product_lifecycle import ProductFactor


I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
U16_MAX, U32_MAX, U64_MAX = (1 << 16) - 1, (1 << 32) - 1, (1 << 64) - 1
FIXTURE_ID_STRIDE = 10_000


class IntSubclass(int):
    pass


class FloatSubclass(float):
    pass


class TupleSubclass(tuple):
    pass


def command(index=1, **changes):
    values = dict(command_id=FIXTURE_ID_STRIDE * index, action="place",
                  order_id=FIXTURE_ID_STRIDE * index,
                  task_id=1000 + index, revision_id=1, account=3, symbol=0,
                  side=1, style="limit", price_ticks=100, tif="gtc", demand_unit="lots",
                  demand_count=10, reduce_only=False, post_only=False)
    values.update(changes)
    return OrderExecutionCommand(**values)


def resource(**changes):
    values = dict(from_node=1, account=3, currency=2, maximum_count=100)
    values.update(changes)
    return PackageResource(**values)


def trade(index=1, **changes):
    values = dict(node_id=index, command=command(index))
    values.update(changes)
    return PackageTrade(**values)


def event(**changes):
    values = dict(event_id=900, kind="borrow", payload=(3, 2, 10), economic_at=0,
                  available_at=1, received_at=2, source_id=7, source_sequence=1)
    values.update(changes)
    return CarryEvent(**values)


def financial(**changes):
    values = dict(node_id=4, event=event())
    values.update(changes)
    return PackageFinancial(**values)


def factor(**changes):
    values = dict(factor_id=1, unit="price", economic_at=0, available_at=1,
                  maximum_age_ns=100, fx_d1=(1.0, None), fx_d2=(0.0, None),
                  mark_d1=(-1.0,), mark_d2=(0.0,))
    values.update(changes)
    return ProductFactor(**values)


def hedge(**changes):
    values = dict(node_id=2, factor=factor(), risk_currency=2, target=0.0,
                  tolerance=0.0, exposure_per_lot=-0.5, maximum_lots=100)
    values.update(changes)
    return PackageHedge(**values)


def plan(**changes):
    values = dict(package_id=10, profile_revision=1, account=3, starts_at=0,
                  deadline_at=100, policy="sequential",
                  nodes=(trade(), trade(2, after=(1,))))
    values.update(changes)
    return PackagePlan(**values)


def bundle(**changes):
    values = dict(plans=(plan(),))
    values.update(changes)
    return PackageExecutionBundle(**values)


@pytest.mark.parametrize("factory", [resource, trade, financial, hedge, plan, bundle])
def test_records_are_frozen_slotted_keyword_only_and_reject_unknown_fields(factory):
    value = factory()
    assert not hasattr(value, "__dict__")
    assert all(item.kw_only for item in fields(value) if item.init)
    with pytest.raises(TypeError):
        type(value)(value)
    with pytest.raises(TypeError, match="unknown_field"):
        factory(unknown_field=1)
    with pytest.raises(FrozenInstanceError):
        setattr(value, fields(value)[0].name, None)


@pytest.mark.parametrize("factory", [resource, trade, financial, hedge, plan, bundle])
@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy,
                         lambda value: pickle.loads(pickle.dumps(value))],
                         ids=["copy", "deepcopy", "pickle"])
def test_copy_and_pickle_preserve_record_identity_and_hash(factory, transform):
    original = factory()
    restored = transform(original)
    assert restored == original
    assert type(restored) is type(original)
    assert hash(restored) == hash(original)
    assert not hasattr(restored, "__dict__")
    with pytest.raises(FrozenInstanceError):
        setattr(restored, fields(restored)[0].name, None)


def test_nested_bundle_roundtrip_preserves_templates_and_immutable_collections():
    value = bundle(plans=(plan(policy="hedge_after_primary", hedge=hedge(), nodes=(
        trade(), financial(after=(1,)), trade(2, after=(4,), resource=resource()),
    )),))
    for restored in (copy.deepcopy(value), pickle.loads(pickle.dumps(value))):
        assert restored == value
        assert hash(restored) == hash(value)
        assert type(restored.plans) is type(restored.plans[0].nodes) is tuple
        assert type(restored.plans[0].nodes[1].event.payload) is tuple
        assert type(restored.plans[0].hedge.factor.fx_d1) is tuple
        with pytest.raises(FrozenInstanceError):
            restored.plans[0].nodes[0].command.task_id = 0
        with pytest.raises(FrozenInstanceError):
            restored.plans[0].hedge.factor.smooth = False


def test_bundle_schema_is_fixed_and_not_a_constructor_argument():
    assert bundle().schema_version == 1
    schema = next(item for item in fields(PackageExecutionBundle) if item.name == "schema_version")
    assert schema.init is False
    with pytest.raises(TypeError, match="schema_version"):
        bundle(schema_version=2)
    with pytest.raises(FrozenInstanceError):
        bundle().schema_version = 2


@pytest.mark.parametrize("factory,name", [
    (resource, name) for name in ("from_node", "account", "currency", "maximum_count",
                                 "numerator", "denominator")
] + [(trade, "node_id"), (trade, "not_before"), (financial, "node_id"),
     (financial, "not_before"), (financial, "reference_node"), (hedge, "node_id"),
     (hedge, "risk_currency"), (hedge, "maximum_lots")] + [
    (plan, name) for name in ("package_id", "profile_revision", "account", "starts_at",
                             "deadline_at", "maximum_steps", "maximum_attempts",
                             "retry_delay_ns", "target_units", "net_limit_count",
                             "net_currency", "sweep_currency")
])
@pytest.mark.parametrize("bad", [True, 1.0, IntSubclass(1)])
def test_integer_fields_reject_bool_float_and_integer_subclasses(factory, name, bad):
    with pytest.raises(TypeError, match=name):
        factory(**{name: bad})


@pytest.mark.parametrize("factory,name", [
    (trade, "recovery"), (financial, "recovery"),
    (plan, "fees_included"), (plan, "risk_recovery"),
])
@pytest.mark.parametrize("bad", [0, 1, None, "false"])
def test_flags_require_real_bools(factory, name, bad):
    with pytest.raises(TypeError, match=name):
        factory(**{name: bad})


@pytest.mark.parametrize("factory,name,items", [
    (trade, "after", (9,)), (financial, "after", (9,)),
    (plan, "nodes", (trade(),)), (bundle, "plans", (plan(),)),
])
@pytest.mark.parametrize("convert", [list, iter, TupleSubclass])
def test_collections_require_exact_tuples(factory, name, items, convert):
    with pytest.raises(TypeError, match=name):
        factory(**{name: convert(items)})


@pytest.mark.parametrize("bad", [True, 1.0, IntSubclass(9)])
def test_dependency_ids_are_strict_integers(bad):
    with pytest.raises(TypeError, match="after"):
        trade(after=(bad,))


@pytest.mark.parametrize("factory,name,bad", [
    (resource, "from_node", -1), (resource, "from_node", U64_MAX + 1),
    (resource, "account", U32_MAX + 1), (resource, "currency", U16_MAX + 1),
    (resource, "maximum_count", 0), (resource, "maximum_count", I64_MAX + 1),
    (resource, "numerator", 0), (resource, "denominator", 0),
    (resource, "numerator", U32_MAX + 1), (resource, "denominator", U32_MAX + 1),
    (plan, "maximum_steps", 0), (plan, "maximum_steps", 4097),
    (plan, "maximum_attempts", 0), (plan, "maximum_attempts", 33),
    (plan, "retry_delay_ns", 0), (plan, "retry_delay_ns", I64_MAX + 1),
    (plan, "target_units", 0), (plan, "target_units", I64_MAX + 1),
    (plan, "net_limit_count", I64_MIN - 1), (plan, "net_limit_count", I64_MAX + 1),
    (plan, "starts_at", I64_MIN - 1), (plan, "deadline_at", I64_MAX + 1),
    (plan, "net_currency", U16_MAX + 1), (plan, "sweep_currency", U16_MAX + 1),
    (hedge, "maximum_lots", 0), (hedge, "risk_currency", U16_MAX + 1),
])
def test_native_bounds_reject_out_of_range_values(factory, name, bad):
    with pytest.raises(ValueError, match=name):
        factory(**{name: bad})


def test_inclusive_bounds_and_resource_defaults():
    value = resource(from_node=U64_MAX, account=U32_MAX, currency=U16_MAX,
                     maximum_count=I64_MAX, numerator=U32_MAX, denominator=U32_MAX)
    assert value.numerator == value.denominator
    assert resource().numerator == resource().denominator == 1
    assert plan(maximum_steps=4096, maximum_attempts=32, target_units=I64_MAX).target_units == I64_MAX
    with pytest.raises(ValueError, match="fraction"):
        resource(numerator=2, denominator=1)


def test_plan_clocks_and_retry_addition_are_checked_with_signed_integers():
    assert plan(starts_at=I64_MIN, deadline_at=I64_MAX - 1).deadline_at == I64_MAX - 1
    value = plan(starts_at=I64_MIN, deadline_at=I64_MIN + 1,
                 retry_delay_ns=I64_MAX, nodes=(trade(not_before=I64_MIN),))
    assert value.deadline_at + value.retry_delay_ns == 0
    with pytest.raises(ValueError, match="starts_at"):
        plan(starts_at=100)
    with pytest.raises(ValueError, match="retry_delay_ns"):
        plan(deadline_at=I64_MAX)
    with pytest.raises(ValueError, match="not_before"):
        plan(nodes=(trade(not_before=100),))


@pytest.mark.parametrize("action", ["cancel", "amend"])
def test_trade_templates_are_place_only(action):
    fields_ = dict(command_id=1, order_id=1, action=action)
    if action == "amend":
        fields_.update(revision_id=1, demand_unit="lots", demand_count=1)
    with pytest.raises(ValueError, match="place"):
        trade(command=OrderExecutionCommand(**fields_))


@pytest.mark.parametrize("factory,changes", [
    (trade, {"command": object()}), (trade, {"resource": object()}),
    (financial, {"event": object()}), (financial, {"resource": object()}),
    (hedge, {"factor": object()}), (plan, {"nodes": (object(),)}),
    (bundle, {"plans": (object(),)}),
])
def test_nested_records_are_typed(factory, changes):
    with pytest.raises(TypeError):
        factory(**changes)


def test_record_subclasses_are_not_accepted_as_templates_or_nodes():
    class TradeSubclass(PackageTrade):
        pass

    class CommandSubclass(OrderExecutionCommand):
        pass

    child = TradeSubclass(node_id=1, command=command())
    with pytest.raises(TypeError, match="nodes"):
        plan(nodes=(child,))
    inherited = CommandSubclass(**{item.name: getattr(command(), item.name)
                                  for item in fields(OrderExecutionCommand)})
    with pytest.raises(TypeError, match="command"):
        trade(command=inherited)


def test_dependencies_require_nonempty_bounded_dag_with_unique_ids():
    with pytest.raises(ValueError, match="nonempty"):
        plan(nodes=())
    with pytest.raises(ValueError, match="unique node_id"):
        plan(nodes=(trade(), trade()))
    with pytest.raises(ValueError, match="exist"):
        plan(nodes=(trade(after=(99,)),))
    with pytest.raises(ValueError, match="itself"):
        trade(after=(1,))
    with pytest.raises(ValueError, match="distinct"):
        trade(after=(2, 2))
    with pytest.raises(ValueError, match="cycle"):
        plan(nodes=(trade(after=(2,)), trade(2, after=(1,))))
    with pytest.raises(ValueError, match="cycle"):
        plan(nodes=(trade(), trade(2, after=(3,)), trade(3, after=(2,))))
    nodes = tuple(trade(index, after=((index - 1,) if index > 1 else ()))
                  for index in range(1, 65))
    assert len(plan(nodes=nodes).nodes) == 64
    with pytest.raises(ValueError, match="64"):
        plan(nodes=nodes + (trade(65),))


def test_out_of_order_dag_is_valid_and_preserves_input_order():
    nodes = (trade(3, after=(2,)), trade(2, after=(1,)), trade())
    assert plan(nodes=nodes).nodes == nodes


@pytest.mark.parametrize("source", [1, 2, 99])
def test_resources_require_explicit_ancestor_not_tuple_or_sequential_order(source):
    with pytest.raises(ValueError, match="ancestor"):
        plan(nodes=(trade(), trade(2, resource=resource(from_node=source))))


def test_resource_can_follow_a_transitive_dependency_path():
    nodes = (trade(), financial(after=(1,)), trade(2, after=(4,), resource=resource()))
    assert plan(nodes=nodes).nodes[2].resource.from_node == 1


def test_fractional_children_exactly_share_one_output_and_cannot_oversubscribe():
    nodes = (trade(), trade(2, after=(1,), resource=resource(numerator=1, denominator=3)),
             trade(3, after=(1,), resource=resource(numerator=2, denominator=3)))
    assert plan(nodes=nodes).nodes == nodes
    with pytest.raises(ValueError, match="oversubscribe"):
        plan(nodes=nodes + (trade(4, after=(1,), resource=resource(maximum_count=1)),))
    with pytest.raises(ValueError, match="oversubscribe"):
        plan(nodes=(nodes[0], replace(nodes[1], resource=resource()),
                    replace(nodes[2], resource=resource(), recovery=True)))


def test_fraction_checks_do_not_round_near_one_to_float():
    denominator = U32_MAX - 1
    first = resource(numerator=denominator - 1, denominator=denominator)
    second = resource(numerator=1, denominator=denominator + 1)
    nodes = (trade(), trade(2, after=(1,), resource=first),
             trade(3, after=(1,), resource=second))
    assert plan(nodes=nodes).nodes == nodes
    with pytest.raises(ValueError, match="oversubscribe"):
        plan(nodes=nodes[:2] + (replace(nodes[2], resource=replace(
            second, denominator=denominator - 1)),))


def test_allocation_budgets_are_separate_for_each_source_and_currency():
    nodes = (trade(), trade(2), trade(3, after=(1,), resource=resource()),
             trade(4, after=(1,), resource=resource(currency=1)),
             trade(5, after=(2,), resource=resource(from_node=2)))
    assert plan(nodes=nodes).nodes == nodes


@pytest.mark.parametrize("node", [trade(command=command(account=4)),
    financial(event=event(payload=(4, 2, 10))),
    trade(2, after=(1,), resource=resource(account=4))])
def test_node_accounts_must_match_the_plan(node):
    nodes = (trade(), node) if node.node_id != 1 else (node,)
    with pytest.raises(ValueError, match="account.*match"):
        plan(nodes=nodes)


@pytest.mark.parametrize("name", ["command_id", "order_id"])
@pytest.mark.parametrize("steps,attempts,command_span,order_span", [
    (1, 1, 34, 3), (256, 4, 292, 6), (4096, 32, 4160, 34),
])
def test_reserved_ranges_include_margin_and_guard_signed_overflow(
    name, steps, attempts, command_span, order_span,
):
    span = command_span if name == "command_id" else order_span
    value = plan(maximum_steps=steps, maximum_attempts=attempts,
                 nodes=(trade(command=command(**{name: I64_MAX - span})),))
    assert getattr(value.nodes[0].command, name) + span == I64_MAX
    with pytest.raises(ValueError, match=name):
        plan(maximum_steps=steps, maximum_attempts=attempts,
             nodes=(trade(command=command(**{name: I64_MAX - span + 1})),))


@pytest.mark.parametrize("name,span", [("command_id", 292), ("order_id", 6)])
def test_closed_reserved_intervals_must_not_touch_but_adjacent_ones_are_valid(name, span):
    first = trade()
    endpoint = getattr(first.command, name) + span
    touching = trade(2, command=command(2, **{name: endpoint}))
    with pytest.raises(ValueError, match=name):
        plan(nodes=(first, touching))
    next_free = replace(touching, command=replace(touching.command, **{name: endpoint + 1}))
    assert len(plan(nodes=(first, next_free)).nodes) == 2
    with pytest.raises(ValueError, match=name):
        plan(nodes=(touching, first))


def test_step_budget_expands_command_namespace_but_not_order_namespace():
    first = trade()
    second = trade(2, command=command(2, command_id=FIXTURE_ID_STRIDE + 38,
                                    order_id=FIXTURE_ID_STRIDE + 7))
    value = plan(maximum_steps=1, nodes=(first, second))
    assert len(value.nodes) == 2
    with pytest.raises(ValueError, match="command_id"):
        replace(value, maximum_steps=2)
    second = replace(second, command=replace(second.command, command_id=2 * FIXTURE_ID_STRIDE))
    assert len(plan(maximum_steps=4096, nodes=(first, second)).nodes) == 2


def test_cancel_control_namespace_collisions_beyond_order_margin_are_rejected():
    second = trade(2, command=command(2, command_id=FIXTURE_ID_STRIDE + 128))
    with pytest.raises(ValueError, match="command_id"):
        plan(nodes=(trade(), second))


def test_task_ids_and_bundle_package_ids_are_unique():
    with pytest.raises(ValueError, match="task_id"):
        plan(nodes=(trade(), trade(2, command=command(2, task_id=1001))))
    with pytest.raises(ValueError, match="package_id"):
        bundle(plans=(plan(), plan()))
    with pytest.raises(ValueError, match="nonempty"):
        bundle(plans=())


@pytest.mark.parametrize("name", ["command_id", "order_id", "task_id"])
def test_bundle_reservations_are_global_even_with_disjoint_plan_times(name):
    first = plan(nodes=(trade(),), maximum_attempts=32)
    conflicting_id = getattr(first.nodes[0].command, name)
    second = plan(package_id=11, starts_at=200, deadline_at=300,
                  nodes=(trade(2, command=command(2, **{name: conflicting_id})),))
    with pytest.raises(ValueError, match=name):
        bundle(plans=(first, second))


def test_bundle_ranges_use_each_plans_own_step_and_attempt_budgets():
    first = plan(nodes=(trade(),), maximum_steps=1, maximum_attempts=32)
    second = plan(package_id=11, maximum_steps=4096, maximum_attempts=1,
                  nodes=(trade(2, command=command(2, command_id=FIXTURE_ID_STRIDE + 66,
                                                 order_id=FIXTURE_ID_STRIDE + 35)),))
    assert len(bundle(plans=(second, first)).plans) == 2
    with pytest.raises(ValueError, match="command_id"):
        bundle(plans=(second, replace(first, maximum_steps=2)))
    touching_order = replace(second.nodes[0], command=replace(
        second.nodes[0].command, order_id=FIXTURE_ID_STRIDE + 34))
    with pytest.raises(ValueError, match="order_id"):
        bundle(plans=(first, replace(second, nodes=(touching_order,))))


def test_bundle_plan_capacity_and_distinct_account_namespaces():
    plans = tuple(plan(package_id=index, account=index, nodes=(
        trade(index + 1, command=command(index + 1, account=index)),
    )) for index in range(64))
    assert len(bundle(plans=plans).plans) == 64
    with pytest.raises(ValueError, match="64"):
        bundle(plans=plans + (plan(package_id=65, nodes=(trade(65),)),))


@pytest.mark.parametrize("policy", ["sequential", "concurrent", "sim_account_atomic",
                                   "modeled_native_spread", "modeled_rfq"])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_policy_and_locus_are_explicit_and_not_inferred_from_fok(policy, locus):
    value = plan(policy=policy, locus=locus, nodes=(trade(command=command(tif="fok")),),
                 net_limit_count=-5, net_currency=2, fees_included=True)
    assert value.policy == policy
    assert value.locus == locus
    assert value.net_limit_count == -5


@pytest.mark.parametrize("name,bad", [("policy", "atomic"), ("policy", "best_effort"),
    ("locus", "venue"), ("recovery_policy", "market"), ("policy", True)])
def test_unknown_policy_names_do_not_silently_fallback(name, bad):
    with pytest.raises(ValueError, match=name):
        plan(**{name: bad})


@pytest.mark.parametrize("policy", ["abandon", "retry", "unwind", "hedge"])
def test_recovery_choices_are_explicit(policy):
    value = plan(recovery_policy=policy, policy="hedge_after_primary", hedge=hedge())
    assert value.recovery_policy == policy


@pytest.mark.parametrize("policy", ["modeled_native_spread", "modeled_rfq"])
def test_modeled_quotes_require_signed_net_limit_and_explicit_currency(policy):
    with pytest.raises(ValueError, match="net_limit_count"):
        plan(policy=policy)
    for count in (I64_MIN, -1, 0, I64_MAX):
        assert plan(policy=policy, net_limit_count=count, net_currency=0).net_limit_count == count
    with pytest.raises(ValueError, match="together"):
        plan(policy=policy, net_limit_count=0)
    with pytest.raises(ValueError, match="together"):
        plan(policy=policy, net_currency=0)


@pytest.mark.parametrize("policy", ["sim_account_atomic", "modeled_native_spread", "modeled_rfq"])
@pytest.mark.parametrize("kind", ["financial", "resource", "quote_budget", "hedge", "foreign_account"])
def test_atomic_profiles_are_fixed_lot_single_account_trade_only(policy, kind):
    nodes, mandate = (trade(),), None
    if kind == "financial":
        nodes = (financial(),)
    elif kind == "resource":
        nodes += (trade(2, after=(1,), resource=resource()),)
    elif kind == "quote_budget":
        nodes = (trade(command=command(demand_unit="quote_fee_inclusive")),)
    elif kind == "hedge":
        mandate = hedge(node_id=1)
    else:
        nodes = (trade(command=command(account=4)),)
    with pytest.raises(ValueError):
        plan(policy=policy, nodes=nodes, hedge=mandate, net_limit_count=0, net_currency=2)


@pytest.mark.parametrize("name", ["target", "tolerance", "exposure_per_lot"])
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), 10**1000])
def test_hedge_scalars_must_be_finite(name, bad):
    with pytest.raises(ValueError, match="finite"):
        hedge(**{name: bad})


@pytest.mark.parametrize("name", ["target", "tolerance", "exposure_per_lot"])
@pytest.mark.parametrize("bad", [True, "1.0", FloatSubclass(1.0), IntSubclass(1)])
def test_hedge_scalars_do_not_coerce_bool_strings_or_subclasses(name, bad):
    with pytest.raises(TypeError, match=name):
        hedge(**{name: bad})


def test_hedge_sign_zero_tolerance_and_trade_binding():
    assert hedge(target=-1.0, tolerance=0.0).target == -1.0
    with pytest.raises(ValueError, match="tolerance"):
        hedge(tolerance=-0.1)
    for zero in (0.0, -0.0):
        with pytest.raises(ValueError, match="nonzero"):
            hedge(exposure_per_lot=zero)
    assert plan(policy="hedge_after_primary", hedge=hedge()).hedge.node_id == 2
    with pytest.raises(ValueError, match="policy"):
        plan(hedge=hedge())
    with pytest.raises(ValueError, match="mandate"):
        plan(policy="hedge_after_primary")
    with pytest.raises(ValueError, match="trade"):
        plan(policy="hedge_after_primary", hedge=hedge(node_id=4), nodes=(financial(),))
    with pytest.raises(ValueError, match="trade"):
        plan(policy="hedge_after_primary", hedge=hedge(node_id=99))


@pytest.mark.parametrize("changes,error", [
    ({"smooth": 1}, TypeError), ({"fx_d1": [1.0, None]}, TypeError),
    ({"mark_d1": TupleSubclass((-1.0,))}, TypeError), ({"mark_d1": (True,)}, TypeError),
    ({"mark_d1": ("1",)}, TypeError), ({"mark_d1": (float("nan"),)}, ValueError),
    ({"fx_d2": ()}, ValueError), ({"economic_at": 2}, ValueError),
    ({"maximum_age_ns": -1}, ValueError), ({"unit": "beta"}, ValueError),
])
def test_supplied_factor_is_cold_validated_without_estimating_exposure(changes, error):
    with pytest.raises(error):
        hedge(factor=factor(**changes))


@pytest.mark.parametrize("kind,payload,rate", [
    ("borrow", (3, 2, 10), "0"), ("accrue", (3, 2, 1), "0"),
    ("repay", (3, 2, 10, 1, 0), "0"), ("recall", (3, 2), "0"),
    ("transfer_request", (3, 4, 2, 10), "0"), ("transfer_credit", (90, 10), "0"),
    ("transfer_return", (90, 10), "0"),
    ("redeem_request", (3, 2, 1, 10, 50, 100, 1), "1.0200"),
    ("redeem_accept", (90, 10), "0"), ("redeem_payment", (90, 10), "0"),
    ("redeem_cancel", (90,), "0"), ("claim_payment", (90, 10), "0"),
])
def test_financial_kind_names_and_shapes_match_the_existing_carry_parser(kind, payload, rate):
    template = event(kind=kind, payload=payload, rate=rate, received_at=None)
    value = financial(event=template)
    assert value.event is template
    assert value.event.payload == payload
    assert value.event.rate == rate
    assert value.event.received_at is None


@pytest.mark.parametrize("kind", ["borrow_terms", "funding_estimate", "funding_payment",
    "yield_accrual", "rebase", "share_ratio", "fx", "mark", "transfer_accept",
    "borrow_accrual", "redeem_settle"])
def test_exogenous_and_invented_financial_kinds_are_rejected(kind):
    with pytest.raises(ValueError, match="event.kind"):
        financial(event=event(kind=kind))


@pytest.mark.parametrize("changes,error", [
    ({"payload": [3, 2, 10]}, TypeError), ({"payload": (3, 2)}, ValueError),
    ({"payload": (3, 2, 10, 1)}, ValueError), ({"payload": (True, 2, 10)}, TypeError),
    ({"payload": (3, U16_MAX + 1, 10)}, ValueError),
    ({"kind": "accrue", "payload": (3, 2, 2)}, ValueError),
    ({"causes": [1]}, TypeError), ({"causes": (True,)}, TypeError),
    ({"fees": [(2, 1, 7)]}, TypeError), ({"fees": ([2, 1, 7],)}, TypeError),
    ({"fees": ((2, True, 7),)}, TypeError), ({"fees": ((2, 1),)}, ValueError),
    ({"economic_at": 2}, ValueError), ({"received_at": 0}, ValueError),
    ({"event_id": True}, TypeError), ({"event_id": 1 << 56}, ValueError),
    ({"source_id": 0}, ValueError), ({"source_sequence": I64_MAX + 1}, ValueError),
    ({"revision": True}, TypeError), ({"microstep": True}, TypeError),
    ({"rate": "0.1"}, ValueError), ({"rate": 0.0}, TypeError),
    ({"reference": "1"}, ValueError), ({"law": "nominal_apr"}, ValueError),
])
def test_financial_templates_reject_malformed_envelopes_payloads_and_unused_fields(changes, error):
    with pytest.raises(error):
        financial(event=event(**changes))


def test_financial_reference_nodes_require_an_explicit_ancestor():
    request = financial(node_id=1, event=event(kind="transfer_request", payload=(3, 4, 2, 10)))
    credit = financial(node_id=2, after=(1,), reference_node=1,
                       event=event(event_id=901, kind="transfer_credit", payload=(0, 10)))
    assert plan(nodes=(request, credit)).nodes[1].reference_node == 1
    with pytest.raises(ValueError, match="ancestor"):
        plan(nodes=(request, replace(credit, after=())))
    with pytest.raises(ValueError, match="ancestor"):
        plan(nodes=(request, replace(credit, reference_node=99)))
    with pytest.raises(ValueError, match="itself"):
        replace(credit, reference_node=2)
    with pytest.raises(ValueError, match="reference carry kind"):
        financial(reference_node=1)


def test_gtd_template_cannot_expire_before_earliest_submission():
    with pytest.raises(ValueError, match="expires_at"):
        plan(nodes=(trade(not_before=10, command=command(tif="gtd", expires_at=10)),))
    template = command(tif="gtd", expires_at=11)
    assert plan(nodes=(trade(not_before=10, command=template),)).nodes[0].command is template
