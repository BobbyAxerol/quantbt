"""Cold Q121-10 contracts only; no execution or venue-support certification."""
import copy
from dataclasses import FrozenInstanceError, fields, replace
import pickle

import numpy as np
import pytest

from quantbt.core.order_algorithms import (
    AlgorithmBbo, AlgorithmBracket, AlgorithmChase, AlgorithmSlicing, AlgorithmTrailing,
    BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmObservation,
    ExecutionAlgorithmTask, ProfitTarget, TrailingDistance,
)
from quantbt.core.order_execution import OrderExecutionCommand


I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
U64_MAX = (1 << 64) - 1


class IntSubclass(int):
    pass


class TupleSubclass(tuple):
    pass


def reference(**changes):
    values = dict(same_side=True, level=5, offset_ticks=-2,
                  maximum_age_ns=10, resolve="decision")
    values.update(changes)
    return BboReference(**values)


def profit(**changes):
    values = dict(trigger_ticks=110, limit_ticks=109, lots=3)
    values.update(changes)
    return ProfitTarget(**values)


def distance(**changes):
    values = dict(kind="ticks", value=4)
    values.update(changes)
    return TrailingDistance(**values)


def bbo(**changes):
    values = dict(reference=reference())
    values.update(changes)
    return AlgorithmBbo(**values)


def chase(**changes):
    values = dict(reference=reference(), cadence_ns=2, max_attempts=3, max_distance_ticks=5)
    values.update(changes)
    return AlgorithmChase(**values)


def slicing(**changes):
    values = dict(child_count=4, minimum_child_count=1, cadence_ns=2, twap=False)
    values.update(changes)
    return AlgorithmSlicing(**values)


def bracket(**changes):
    values = dict(activation="incremental", oco="fill", source="last", stop_ticks=90,
                  take_profits=(profit(),), stop_limit_ticks=89)
    values.update(changes)
    return AlgorithmBracket(**values)


def trailing(**changes):
    values = dict(source="last", distance=distance())
    values.update(changes)
    return AlgorithmTrailing(**values)


def place(**changes):
    values = dict(command_id=9, action="place", order_id=10, task_id=7, revision_id=1,
                  account=0, symbol=0, side=1, style="limit", price_ticks=100,
                  tif="gtc", demand_unit="lots", demand_count=10,
                  reduce_only=False, post_only=False)
    values.update(changes)
    return OrderExecutionCommand(**values)


def task(**changes):
    values = dict(policy_id=99, profile_revision=1, locus="client", starts_at=0,
                  submit_at=1, deadline_at=20, maximum_actions=8, command_id_base=100,
                  template=place(), policy=bbo())
    values.update(changes)
    return ExecutionAlgorithmTask(**values)


def observation(**changes):
    values = dict(event_id=1, source_id=2, source_sequence=3, economic_at=10,
                  available_at=11, received_at=12, symbol=0, source="last", price_ticks=101)
    values.update(changes)
    return ExecutionAlgorithmObservation(**values)


def bundle(**changes):
    values = dict(tasks=(task(policy=bracket()),), observations=(observation(),))
    values.update(changes)
    return ExecutionAlgorithmBundle(**values)


@pytest.mark.parametrize("factory", [
    reference, profit, distance, bbo, chase, slicing, bracket, trailing, task, observation, bundle,
])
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


@pytest.mark.parametrize("factory", [bbo, chase, slicing, bracket, trailing])
@pytest.mark.parametrize("transform", [copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))],
                         ids=["deepcopy", "pickle"])
def test_nested_policy_composition_stays_frozen_after_roundtrip(factory, transform):
    value = ExecutionAlgorithmBundle(tasks=(task(policy=factory()),),
                                    observations=(observation(),))
    restored = transform(value)
    assert restored == value
    assert hash(restored) == hash(value)
    assert type(restored.tasks) is type(restored.observations) is tuple
    assert restored.schema_version == 1
    with pytest.raises(FrozenInstanceError):
        restored.schema_version = 2
    with pytest.raises(FrozenInstanceError):
        restored.tasks[0].template.task_id = 8
    with pytest.raises(FrozenInstanceError):
        restored.tasks[0].policy.kind = "other"
    with pytest.raises(FrozenInstanceError):
        restored.observations[0].price_ticks = 1
    if type(restored.tasks[0].policy) is AlgorithmBracket:
        with pytest.raises(FrozenInstanceError):
            restored.tasks[0].policy.take_profits[0].lots = 1
    with pytest.raises(TypeError):
        restored.tasks[0] = task()


def test_schema_and_policy_discriminators_are_fixed_not_constructor_inputs():
    with pytest.raises(TypeError, match="schema_version"):
        ExecutionAlgorithmBundle(tasks=(), schema_version=1)
    for factory, kind in ((bbo, "bbo"), (chase, "chase"), (slicing, "slicing"),
                          (bracket, "bracket"), (trailing, "trailing")):
        assert factory().kind == kind
        with pytest.raises(TypeError, match="kind"):
            factory(kind=kind)


@pytest.mark.parametrize("factory,name", [
    (reference, "level"), (reference, "offset_ticks"), (reference, "maximum_age_ns"),
    (profit, "trigger_ticks"), (profit, "limit_ticks"), (profit, "lots"),
    (distance, "value"), (chase, "cadence_ns"), (chase, "max_attempts"),
    (chase, "max_distance_ticks"), (slicing, "child_count"),
    (slicing, "minimum_child_count"), (slicing, "cadence_ns"), (slicing, "random_seed"),
    (bracket, "stop_ticks"), (bracket, "stop_limit_ticks"),
    (trailing, "activation_ticks"), (trailing, "stop_limit_offset_ticks"),
    (task, "policy_id"), (task, "profile_revision"), (task, "starts_at"),
    (task, "submit_at"), (task, "deadline_at"), (task, "maximum_actions"),
    (task, "command_id_base"), (observation, "event_id"), (observation, "source_id"),
    (observation, "source_sequence"), (observation, "economic_at"),
    (observation, "available_at"), (observation, "received_at"),
    (observation, "microstep"), (observation, "symbol"), (observation, "price_ticks"),
])
@pytest.mark.parametrize("value", [True, False, 1.0, "1", IntSubclass(1), np.int64(1)])
def test_numeric_scalars_require_actual_python_ints(factory, name, value):
    with pytest.raises(TypeError, match=name):
        factory(**{name: value})


@pytest.mark.parametrize("factory,name", [(reference, "same_side"), (slicing, "twap")])
@pytest.mark.parametrize("value", [None, 0, 1, "False", np.bool_(True)])
def test_flags_require_actual_bools(factory, name, value):
    with pytest.raises(TypeError, match=name):
        factory(**{name: value})


@pytest.mark.parametrize("factory,name,value", [
    (reference, "level", 0), (reference, "level", 1001),
    (reference, "offset_ticks", I64_MIN - 1), (reference, "offset_ticks", 1 << 63),
    (reference, "maximum_age_ns", -1), (reference, "maximum_age_ns", 1 << 63),
    (profit, "trigger_ticks", 0), (profit, "limit_ticks", 0), (profit, "lots", 0),
    (profit, "lots", 1 << 63), (distance, "value", 0), (distance, "value", 1 << 63),
    (chase, "cadence_ns", 0), (chase, "cadence_ns", 1 << 63),
    (chase, "max_attempts", 0), (chase, "max_attempts", 4097),
    (chase, "max_distance_ticks", -1), (chase, "max_distance_ticks", 1 << 63),
    (slicing, "child_count", 0), (slicing, "child_count", 1 << 63),
    (slicing, "minimum_child_count", 0), (slicing, "minimum_child_count", 5),
    (slicing, "cadence_ns", 0), (slicing, "random_seed", -1),
    (slicing, "random_seed", 1 << 64), (bracket, "stop_ticks", 0),
    (bracket, "stop_limit_ticks", 0), (trailing, "activation_ticks", 0),
    (trailing, "stop_limit_offset_ticks", -1),
    (task, "policy_id", -1), (task, "policy_id", 1 << 64),
    (task, "profile_revision", -1), (task, "profile_revision", 1 << 64),
    (task, "starts_at", I64_MIN - 1), (task, "deadline_at", 1 << 63),
    (task, "maximum_actions", 0), (task, "maximum_actions", 1),
    (task, "maximum_actions", 4097),
    (task, "command_id_base", -1), (task, "command_id_base", 1 << 63),
    (observation, "event_id", -1), (observation, "event_id", 1 << 56),
    (observation, "source_id", 0), (observation, "source_id", 1 << 63),
    (observation, "source_sequence", -1), (observation, "source_sequence", 1 << 64),
    (observation, "microstep", -1), (observation, "microstep", 1 << 32),
    (observation, "symbol", -1), (observation, "symbol", 256),
    (observation, "price_ticks", 0), (observation, "price_ticks", 1 << 63),
])
def test_scalar_bounds_are_explicit(factory, name, value):
    with pytest.raises(ValueError, match=name):
        factory(**{name: value})


@pytest.mark.parametrize("factory,name", [
    (reference, "resolve"), (distance, "kind"), (bracket, "activation"),
    (bracket, "oco"), (bracket, "source"), (trailing, "source"),
    (task, "locus"), (observation, "source"),
])
@pytest.mark.parametrize("value", [None, True, 1, "unknown", "LAST"])
def test_choices_are_explicit_and_not_coerced(factory, name, value):
    with pytest.raises(ValueError, match=name):
        factory(**{name: value})


@pytest.mark.parametrize("value", [0, 1_000_000, 1_000_001])
def test_percentage_distance_is_positive_and_strictly_below_one_hundred_percent(value):
    with pytest.raises(ValueError, match="value"):
        distance(kind="ppm", value=value)


def test_exact_policy_boundaries_and_optional_values_are_retained():
    assert reference(level=1000, offset_ticks=I64_MIN, maximum_age_ns=0).offset_ticks == I64_MIN
    assert reference(level=1, offset_ticks=I64_MAX, maximum_age_ns=I64_MAX).level == 1
    assert profit(trigger_ticks=I64_MAX, limit_ticks=1, lots=I64_MAX).lots == I64_MAX
    assert distance(kind="ppm", value=999_999).value == 999_999
    assert chase(max_attempts=4096, max_distance_ticks=0).max_distance_ticks == 0
    value = slicing(child_count=I64_MAX, minimum_child_count=I64_MAX, random_seed=U64_MAX)
    assert value.reference is None and value.random_seed == U64_MAX and value.twap is False
    assert slicing(random_seed=0, twap=True).random_seed == 0
    assert bracket(take_profits=(), stop_limit_ticks=None).take_profits == ()
    assert trailing(activation_ticks=None, stop_limit_offset_ticks=0).stop_limit_offset_ticks == 0


@pytest.mark.parametrize("source", ["last", "mark", "index"])
def test_trigger_sources_are_retained_without_inventing_a_feed(source):
    assert bracket(source=source).source == source
    assert trailing(source=source).source == source
    assert observation(source=source).source == source


@pytest.mark.parametrize("factory,name", [
    (bbo, "reference"), (chase, "reference"), (slicing, "reference"),
    (trailing, "distance"), (task, "template"), (task, "policy"),
])
@pytest.mark.parametrize("value", [1, {}, object()])
def test_nested_records_cannot_be_duck_typed(factory, name, value):
    with pytest.raises(TypeError, match=name):
        factory(**{name: value})


@pytest.mark.parametrize("value", [None, [], [profit()], TupleSubclass((profit(),)), (object(),)])
def test_profit_targets_require_an_exact_tuple_of_records(value):
    with pytest.raises(TypeError, match="take_profits"):
        bracket(take_profits=value)


def test_profit_target_capacity_matches_the_native_spec_without_reordering():
    targets = tuple(profit(trigger_ticks=110 + index) for index in range(64))
    assert bracket(take_profits=targets).take_profits is targets
    with pytest.raises(ValueError, match="64"):
        bracket(take_profits=targets + (profit(),))


def test_nested_record_subclasses_are_not_silently_accepted():
    class ReferenceSubclass(BboReference):
        pass

    class TargetSubclass(ProfitTarget):
        pass

    class PolicySubclass(AlgorithmBbo):
        pass

    with pytest.raises(TypeError, match="reference"):
        bbo(reference=ReferenceSubclass(same_side=True, level=1, offset_ticks=0,
                                       maximum_age_ns=0, resolve="decision"))
    with pytest.raises(TypeError, match="take_profits"):
        bracket(take_profits=(TargetSubclass(trigger_ticks=110, limit_ticks=110, lots=1),))
    with pytest.raises(TypeError, match="policy"):
        task(policy=PolicySubclass(reference=reference()))


@pytest.mark.parametrize("starts,submit,deadline", [(1, 0, 20), (0, 1, 1), (0, 2, 1)])
def test_task_timing_requires_start_then_submit_strictly_before_deadline(starts, submit, deadline):
    with pytest.raises(ValueError, match="task times"):
        task(starts_at=starts, submit_at=submit, deadline_at=deadline)


def test_lifetime_is_bounded_using_integer_subtraction_at_signed_clock_boundaries():
    assert task(starts_at=I64_MIN, submit_at=I64_MIN,
                deadline_at=I64_MIN + 10**18).starts_at == I64_MIN
    assert task(starts_at=I64_MAX - 1, submit_at=I64_MAX - 1,
                deadline_at=I64_MAX).deadline_at == I64_MAX
    with pytest.raises(ValueError, match="lifetime"):
        task(deadline_at=10**18 + 1)


@pytest.mark.parametrize("factory", [bbo, chase, slicing])
def test_arrival_reference_is_native_only_while_other_resolve_modes_keep_explicit_locus(factory):
    policy = factory(reference=reference(resolve="arrival"))
    with pytest.raises(ValueError, match="arrival reference"):
        task(policy=policy)
    assert task(policy=policy, locus="native").policy is policy
    for resolve in ("decision", "refresh"):
        for locus in ("client", "native"):
            assert task(policy=factory(reference=reference(resolve=resolve)), locus=locus).locus == locus


@pytest.mark.parametrize("factory", [bracket, trailing])
@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
def test_protection_policies_reject_quote_demand(factory, unit):
    with pytest.raises(ValueError, match="lots demand"):
        task(template=place(demand_unit=unit), policy=factory())


@pytest.mark.parametrize("factory", [bbo, chase, slicing])
@pytest.mark.parametrize("unit", ["lots", "quote_notional", "quote_fee_inclusive"])
def test_nonprotection_policies_preserve_the_template_demand_unit(factory, unit):
    template = place(demand_unit=unit)
    assert task(template=template, policy=factory()).template is template


def test_template_requires_place_and_policy_identity_does_not_replace_task_identity():
    with pytest.raises(ValueError, match="place command"):
        task(template=OrderExecutionCommand(command_id=1, action="cancel", order_id=10))
    value = task(policy_id=U64_MAX, profile_revision=U64_MAX)
    assert value.template.task_id == 7
    assert value.policy_id != value.template.task_id
    assert value.command_id_base != value.template.command_id


def test_reserved_range_endpoints_must_stay_below_signed_id_limit():
    value = task(maximum_actions=2, command_id_base=I64_MAX - 2,
                 template=place(order_id=I64_MAX - 2))
    assert value.template.order_id + value.maximum_actions == I64_MAX
    with pytest.raises(ValueError, match="order_id"):
        replace(value, template=place(order_id=I64_MAX - 1))
    with pytest.raises(ValueError, match="command_id_base"):
        replace(value, command_id_base=I64_MAX - 1)


@pytest.mark.parametrize("maximum_actions", [2, 4096])
def test_action_bounds_reserve_terminal_cancel_capacity(maximum_actions):
    policy = chase(max_attempts=maximum_actions - 1)
    value = task(maximum_actions=maximum_actions, policy=policy)
    assert value.policy.max_attempts == value.maximum_actions - 1
    with pytest.raises(ValueError, match="max_attempts"):
        replace(value, policy=replace(policy, max_attempts=maximum_actions))


@pytest.mark.parametrize("factory", [chase, slicing])
def test_cadence_plus_deadline_accepts_int64_max_and_rejects_one_beyond(factory):
    value = task(policy=factory(cadence_ns=2), starts_at=I64_MAX - 3,
                 submit_at=I64_MAX - 3, deadline_at=I64_MAX - 2)
    assert value.deadline_at + value.policy.cadence_ns == I64_MAX
    with pytest.raises(ValueError, match="cadence_ns.*deadline_at"):
        replace(value, deadline_at=I64_MAX - 1)


@pytest.mark.parametrize("factory", [chase, slicing])
def test_cadence_validation_preserves_signed_clocks_and_wide_integer_arithmetic(factory):
    value = task(policy=factory(cadence_ns=I64_MAX), starts_at=I64_MIN,
                 submit_at=I64_MIN, deadline_at=I64_MIN + 1)
    assert value.deadline_at + value.policy.cadence_ns == 0
    assert value.deadline_at - value.starts_at == 1
    with pytest.raises(ValueError, match="lifetime"):
        replace(value, deadline_at=I64_MIN + 10**18 + 1)


@pytest.mark.parametrize("factory", [bracket, trailing])
def test_protective_policies_require_non_reduce_only_entry_templates(factory):
    with pytest.raises(ValueError, match="reduce_only"):
        task(policy=factory(), template=place(reduce_only=True))
    assert task(policy=factory()).template.reduce_only is False


@pytest.mark.parametrize("factory", [bbo, chase, slicing])
def test_nonprotective_policies_keep_explicit_reduce_only_templates(factory):
    value = task(policy=factory(), template=place(reduce_only=True))
    assert value.template.reduce_only is True


@pytest.mark.parametrize("side,stop,triggers", [(1, 90, (110, 120)), (-1, 120, (110, 90))])
def test_profit_targets_are_directional_and_may_allocate_exact_original_demand(side, stop, triggers):
    targets = tuple(profit(trigger_ticks=trigger, lots=5) for trigger in triggers)
    policy = bracket(stop_ticks=stop, take_profits=targets)
    value = task(policy=policy, template=place(side=side))
    assert value.policy.take_profits is targets
    assert sum(target.lots for target in targets) == value.template.demand_count


@pytest.mark.parametrize("side,stop,triggers", [
    (1, 90, (90,)), (1, 90, (89,)), (1, 90, (110, 110)), (1, 90, (120, 110)),
    (-1, 120, (120,)), (-1, 120, (121,)), (-1, 120, (110, 110)), (-1, 120, (100, 110)),
])
def test_profit_targets_reject_tied_wrong_direction_or_reversed_trigger_order(side, stop, triggers):
    targets = tuple(profit(trigger_ticks=trigger, lots=1) for trigger in triggers)
    with pytest.raises(ValueError, match="trigger_ticks.*directional"):
        task(policy=bracket(stop_ticks=stop, take_profits=targets), template=place(side=side))


@pytest.mark.parametrize("lots,demand", [((6, 5), 10), ((I64_MAX, 1), I64_MAX)])
def test_total_profit_allocation_cannot_exceed_original_lots_even_across_int64_sum(lots, demand):
    targets = tuple(profit(trigger_ticks=110 + index, lots=count)
                    for index, count in enumerate(lots))
    with pytest.raises(ValueError, match="take_profits.*template.demand_count"):
        task(policy=bracket(take_profits=targets), template=place(demand_count=demand))


def test_empty_and_partial_profit_allocations_remain_valid_without_automatic_resizing():
    assert task(policy=bracket(take_profits=())).policy.take_profits == ()
    targets = (profit(lots=1), profit(trigger_ticks=120, lots=2))
    assert task(policy=bracket(take_profits=targets)).policy.take_profits is targets


@pytest.mark.parametrize("factory", [slicing, bracket, trailing])
def test_post_only_market_template_requires_a_price_resolving_reference(factory):
    with pytest.raises(ValueError, match="post_only.*BBO reference"):
        task(policy=factory(), template=place(style="market", price_ticks=None, post_only=True))


@pytest.mark.parametrize("factory", [bbo, chase, slicing])
def test_post_only_market_template_is_valid_when_a_bbo_reference_supplies_the_limit(factory):
    policy = factory(reference=reference())
    value = task(policy=policy, template=place(style="market", price_ticks=None, post_only=True))
    assert value.template.style == "market" and value.policy.reference == reference()


@pytest.mark.parametrize("expires_at", [0, 1])
def test_gtd_template_cannot_expire_at_or_before_submission(expires_at):
    with pytest.raises(ValueError, match="expires_at.*submit_at"):
        task(template=place(tif="gtd", expires_at=expires_at))
    assert task(template=place(tif="gtd", expires_at=2)).template.expires_at == 2


def test_revision_identity_reserves_uint64_headroom_for_all_actions():
    value = task(template=place(revision_id=U64_MAX - 8))
    assert value.template.revision_id + value.maximum_actions == U64_MAX
    with pytest.raises(ValueError, match="revision_id"):
        replace(value, template=place(revision_id=U64_MAX - 7))


@pytest.mark.parametrize("times", [(12, 11, 12), (10, 12, 11)])
def test_observation_reuses_external_event_knowledge_order(times):
    with pytest.raises(ValueError, match="event times"):
        observation(economic_at=times[0], available_at=times[1], received_at=times[2])


def test_observation_external_namespace_and_signed_time_boundaries_are_retained():
    value = observation(event_id=(1 << 56) - 1, source_id=I64_MAX,
                        source_sequence=U64_MAX, economic_at=I64_MIN,
                        available_at=-1, received_at=I64_MAX, symbol=255,
                        microstep=(1 << 32) - 1, price_ticks=I64_MAX)
    assert value.source_sequence == U64_MAX
    assert value.economic_at == I64_MIN


@pytest.mark.parametrize("name", ["tasks", "observations"])
@pytest.mark.parametrize("value", [None, [], TupleSubclass(()), (object(),)])
def test_bundle_collections_are_exact_tuples_of_typed_records(name, value):
    values = dict(tasks=(), observations=())
    values[name] = value
    with pytest.raises(TypeError, match=name):
        ExecutionAlgorithmBundle(**values)


def test_bundle_rejects_duplicate_task_ids_even_across_separate_lifetimes():
    first = task()
    second = task(policy_id=100, starts_at=30, submit_at=31, deadline_at=40, command_id_base=200,
                  template=place(order_id=30))
    with pytest.raises(ValueError, match="task_id"):
        ExecutionAlgorithmBundle(tasks=(first, second))


@pytest.mark.parametrize("order_id,command_base,reason", [
    (10, 200, "order_id"), (18, 200, "order_id"),
    (30, 100, "command_id_base"), (30, 108, "command_id_base"),
])
def test_closed_ranges_cannot_overlap_or_touch_even_for_different_tasks(order_id, command_base, reason):
    second = task(policy_id=100, command_id_base=command_base,
                  template=place(order_id=order_id, task_id=8),
                  starts_at=30, submit_at=31, deadline_at=40)
    with pytest.raises(ValueError, match=reason):
        ExecutionAlgorithmBundle(tasks=(task(), second))


def test_adjacent_exclusive_ranges_and_distinct_policy_identities_are_valid():
    first = task()
    second = task(policy_id=100, command_id_base=109, template=place(order_id=19, task_id=8))
    value = ExecutionAlgorithmBundle(tasks=(second, first))
    assert value.tasks == (second, first)
    assert second.policy_id != first.policy_id


def test_bundle_requires_at_least_one_task():
    with pytest.raises(ValueError, match="nonempty"):
        ExecutionAlgorithmBundle(tasks=())


def test_bundle_rejects_duplicate_policy_identity_with_distinct_task_ids_and_ranges():
    second = task(command_id_base=200, template=place(order_id=200, task_id=8))
    with pytest.raises(ValueError, match="policy_id"):
        ExecutionAlgorithmBundle(tasks=(task(), second))


def test_task_and_observation_capacities_are_inclusive_and_preserve_input_order_and_retries():
    tasks = tuple(task(policy_id=index, template=place(order_id=index * 10, task_id=index),
                       command_id_base=index * 10) for index in range(64))
    fact = observation()
    observations = (fact,) * 100_000
    value = ExecutionAlgorithmBundle(tasks=tasks, observations=observations)
    assert value.tasks is tasks and value.observations is observations
    extra = task(policy_id=64, template=place(order_id=640, task_id=64), command_id_base=640)
    with pytest.raises(ValueError, match="64"):
        ExecutionAlgorithmBundle(tasks=tasks + (extra,))
    with pytest.raises(ValueError, match="100000"):
        ExecutionAlgorithmBundle(tasks=(task(),), observations=observations + (fact,))
    assert len(observations) == 100_000
