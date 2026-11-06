"""Cold Q121-09 input contracts, not native matching or financial evidence."""
import copy
from dataclasses import FrozenInstanceError, fields, replace
import pickle

import pytest

from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent,
    LiquidityExecutionLevel, LiquidityExecutionProfile,
)


I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
U64_MAX = (1 << 64) - 1


class IntSubclass(int):
    pass


class TupleSubclass(tuple):
    pass


def level(**changes):
    values = dict(side=1, price_ticks=100, lots=10)
    values.update(changes)
    return LiquidityExecutionLevel(**values)


def profile(**changes):
    values = dict(revision=1, model_id=2, fidelity="synthetic", maximum_age_ns=10)
    values.update(changes)
    return LiquidityExecutionProfile(**values)


def event(kind="snapshot", **changes):
    values = dict(event_id=1, source_id=2, source_sequence=3,
                  economic_at=10, available_at=11, received_at=12,
                  kind=kind, symbol=0, epoch=1, sequence=100)
    if kind in ("snapshot", "absolute", "delta"):
        values["levels"] = (level(),)
    elif kind == "trade":
        values.update(trade_id=0, aggressor_side=1, price_ticks=100, lots=10)
    elif kind == "bar":
        values.update(price_ticks=100, lots=10, bar_open_at=0)
    values.update(changes)
    return LiquidityExecutionEvent(**values)


def bundle():
    tape = tuple(event(kind, event_id=index) for index, kind in enumerate(
        ("snapshot", "absolute", "delta", "trade", "gap", "bar")))
    return LiquidityExecutionBundle(
        profile=profile(fidelity="bar_conditional", participation_ppm=250_000),
        events=tape)


@pytest.mark.parametrize("factory", [level, profile, event, bundle])
def test_records_are_frozen_slotted_and_keyword_only(factory):
    value = factory()
    assert not hasattr(value, "__dict__")
    assert all(item.kw_only for item in fields(value))
    with pytest.raises(TypeError):
        type(value)(value)
    with pytest.raises(FrozenInstanceError):
        setattr(value, fields(value)[0].name, None)


@pytest.mark.parametrize("transform", [
    copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value)),
], ids=["copy", "deepcopy", "pickle"])
def test_nested_request_immutability_survives_copy_and_pickle(transform):
    value = bundle()
    restored = transform(value)
    assert restored == value
    assert hash(restored) == hash(value)
    assert restored.schema_version == 1
    assert type(restored.events) is tuple
    assert type(restored.events[0].levels) is tuple
    assert restored.events[3].trade_id == 0
    assert restored.events[-1].bar_open_at == 0
    with pytest.raises(FrozenInstanceError):
        restored.schema_version = 2
    with pytest.raises(FrozenInstanceError):
        restored.profile.participation_ppm = 1
    with pytest.raises(FrozenInstanceError):
        restored.events[0].sequence = 2
    with pytest.raises(FrozenInstanceError):
        restored.events[0].levels[0].lots = 1
    with pytest.raises(TypeError):
        restored.events[0] = event("gap")
    with pytest.raises(TypeError):
        restored.events[0].levels[0] = level(lots=1)


def test_schema_version_is_fixed_and_cannot_be_supplied():
    with pytest.raises(TypeError, match="schema_version"):
        LiquidityExecutionBundle(profile=profile(), events=(), schema_version=1)


@pytest.mark.parametrize("name", ["side", "price_ticks", "lots"])
@pytest.mark.parametrize("value", [True, False, 1.0, "1", IntSubclass(1)])
def test_level_numeric_fields_require_exact_python_ints(name, value):
    with pytest.raises(TypeError, match=name):
        level(**{name: value})


@pytest.mark.parametrize("name,value", [
    ("side", -2), ("side", 0), ("side", 2),
    ("price_ticks", 0), ("price_ticks", -1), ("price_ticks", 1 << 63),
    ("lots", I64_MIN - 1), ("lots", 1 << 63),
])
def test_level_numeric_bounds_are_signed_i64_and_explicit_sides(name, value):
    with pytest.raises(ValueError, match=name):
        level(**{name: value})


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("lots", [I64_MIN, -1, 0, I64_MAX])
def test_level_retains_exact_signed_lots_until_event_interpretation(side, lots):
    value = level(side=side, price_ticks=I64_MAX, lots=lots)
    assert (value.side, value.price_ticks, value.lots) == (side, I64_MAX, lots)
    assert event("delta", levels=(value,)).levels[0] is value


@pytest.mark.parametrize("name", [
    "revision", "model_id", "maximum_levels", "maximum_age_ns", "participation_ppm",
])
@pytest.mark.parametrize("value", [True, False, 1.0, "1", IntSubclass(1)])
def test_profile_numbers_are_exact_without_coercion(name, value):
    with pytest.raises(TypeError, match=name):
        profile(fidelity="bar_conditional", **{name: value})


@pytest.mark.parametrize("name,value", [
    ("revision", -1), ("revision", 1 << 64),
    ("model_id", -1), ("model_id", 1 << 64),
    ("maximum_levels", 0), ("maximum_levels", 1001),
    ("maximum_age_ns", -1), ("maximum_age_ns", 1 << 63),
    ("participation_ppm", -1), ("participation_ppm", 1_000_001),
])
def test_profile_numeric_bounds(name, value):
    with pytest.raises(ValueError, match=name):
        profile(fidelity="bar_conditional", **{name: value})


@pytest.mark.parametrize("fidelity", ["synthetic", "observed_l1", "observed_l2", "bar_conditional"])
def test_profile_has_no_implied_participation_or_calibration(fidelity):
    value = profile(fidelity=fidelity)
    assert value.maximum_levels == 100
    assert value.participation_ppm is None
    assert value.model_id == 2
    assert LiquidityExecutionBundle(profile=value, events=()).profile is value


@pytest.mark.parametrize("fidelity", [None, 1, True, "observed", "OBSERVED_L2"])
def test_unknown_fidelity_is_not_inferred(fidelity):
    with pytest.raises(ValueError, match="fidelity"):
        profile(fidelity=fidelity)


def test_maximum_age_is_required_and_profile_boundaries_are_inclusive():
    with pytest.raises(TypeError, match="maximum_age_ns"):
        LiquidityExecutionProfile(revision=1, model_id=2, fidelity="synthetic")
    low = profile(revision=0, model_id=0, maximum_levels=1, maximum_age_ns=0)
    high = profile(revision=U64_MAX, model_id=U64_MAX,
                   maximum_levels=1000, maximum_age_ns=I64_MAX)
    assert low.maximum_age_ns == 0
    assert high.maximum_age_ns == I64_MAX


@pytest.mark.parametrize("fidelity", ["synthetic", "observed_l1", "observed_l2"])
@pytest.mark.parametrize("participation", [0, 1, 1_000_000])
def test_participation_is_rejected_on_nonbar_profiles_even_when_zero(fidelity, participation):
    with pytest.raises(ValueError, match="participation_ppm"):
        profile(fidelity=fidelity, participation_ppm=participation)


@pytest.mark.parametrize("name", [
    "event_id", "source_id", "source_sequence", "economic_at", "available_at",
    "received_at", "microstep", "symbol", "epoch", "sequence", "previous_sequence",
])
@pytest.mark.parametrize("value", [True, False, 1.0, "1", IntSubclass(1)])
def test_common_event_numbers_require_exact_python_ints(name, value):
    with pytest.raises(TypeError, match=name):
        event(**{name: value})


@pytest.mark.parametrize("name,value", [
    ("event_id", -1), ("event_id", 1 << 56),
    ("source_id", 0), ("source_id", -1), ("source_id", 1 << 63),
    ("source_sequence", -1), ("source_sequence", 1 << 64),
    ("economic_at", I64_MIN - 1), ("economic_at", 1 << 63),
    ("available_at", I64_MIN - 1), ("available_at", 1 << 63),
    ("received_at", I64_MIN - 1), ("received_at", 1 << 63),
    ("microstep", -1), ("microstep", 1 << 32),
    ("symbol", -1), ("symbol", 256), ("symbol", 1 << 32),
    ("epoch", -1), ("epoch", 1 << 64),
    ("sequence", -1), ("sequence", 1 << 64),
    ("previous_sequence", -1), ("previous_sequence", 1 << 64),
])
def test_event_namespaces_and_integer_widths_match_existing_order_events(name, value):
    with pytest.raises(ValueError, match=name):
        event(**{name: value})


@pytest.mark.parametrize("instant", [I64_MIN, -1, 0, I64_MAX])
def test_signed_clock_and_external_namespace_boundaries_are_retained(instant):
    value = event(event_id=(1 << 56) - 1, source_id=I64_MAX,
                  source_sequence=U64_MAX, economic_at=instant,
                  available_at=instant, received_at=instant,
                  symbol=255, epoch=U64_MAX, sequence=U64_MAX,
                  previous_sequence=U64_MAX - 1, microstep=(1 << 32) - 1)
    assert value.economic_at == value.available_at == value.received_at == instant
    assert value.epoch == value.sequence == value.source_sequence == U64_MAX
    zero = event(event_id=0, source_id=1, source_sequence=0, symbol=0,
                 epoch=0, sequence=0, microstep=0)
    assert zero.previous_sequence is None


@pytest.mark.parametrize("times", [(12, 11, 12), (10, 12, 11), (12, 11, 10)])
def test_event_knowledge_clocks_cannot_be_retrograde(times):
    with pytest.raises(ValueError, match="event times"):
        event(economic_at=times[0], available_at=times[1], received_at=times[2])


@pytest.mark.parametrize("kind", [None, True, 1, "Snapshot", "heartbeat"])
def test_kind_must_be_an_explicit_supported_string(kind):
    with pytest.raises(ValueError, match="kind"):
        event(kind)


@pytest.mark.parametrize("reset", [None, 0, 1, "False"])
def test_reset_requires_a_real_bool(reset):
    with pytest.raises(TypeError, match="reset"):
        event(reset=reset)


@pytest.mark.parametrize("kind", ["absolute", "delta", "trade", "gap", "bar"])
def test_reset_is_only_valid_on_snapshots(kind):
    with pytest.raises(ValueError, match="reset"):
        event(kind, reset=True)


def test_snapshot_reset_and_sequence_metadata_are_not_inferred():
    value = event(reset=True, epoch=7, sequence=900,
                  previous_sequence=100, source_sequence=42)
    assert value.reset is True
    assert value.previous_sequence == 100
    assert value.source_sequence == 42
    ordinary = replace(value, reset=False)
    assert ordinary.epoch == 7
    assert ordinary.sequence == 900


def test_sequence_shape_preserves_optional_predecessors_skips_and_source_order():
    first = event(epoch=1, sequence=100, source_sequence=5)
    update = event("delta", event_id=2, epoch=1, sequence=900,
                   previous_sequence=100, source_sequence=6)
    gap = event("gap", event_id=3, epoch=1, sequence=901,
                previous_sequence=900, source_sequence=7)
    reset = event(event_id=4, reset=True, epoch=2, sequence=0, source_sequence=8)
    tape = (first, update, gap, reset, update)
    value = LiquidityExecutionBundle(profile=profile(), events=tape)
    assert value.events is tape
    assert value.events[0].previous_sequence is None
    assert value.events[1].sequence != value.events[1].previous_sequence + 1
    assert value.events[3].sequence == 0
    assert value.events[-1] is update


@pytest.mark.parametrize("kind", ["snapshot", "absolute"])
@pytest.mark.parametrize("lots", [-1, I64_MIN])
def test_only_delta_events_can_contain_negative_level_lots(kind, lots):
    with pytest.raises(ValueError, match="nonnegative"):
        event(kind, levels=(level(lots=lots),))


@pytest.mark.parametrize("kind", ["snapshot", "absolute", "delta"])
def test_empty_book_updates_and_explicit_zero_quantity_are_retained(kind):
    assert event(kind, levels=()).levels == ()
    assert event(kind, levels=(level(lots=0),)).levels[0].lots == 0


@pytest.mark.parametrize("lots", [10, 0, 1])
def test_snapshot_cannot_repeat_a_side_price_key_even_with_changed_quantity(lots):
    with pytest.raises(ValueError, match="distinct"):
        event(levels=(level(), level(lots=lots)))


def test_snapshot_uniqueness_uses_side_and_price_not_price_alone():
    levels = (level(), level(side=-1), level(price_ticks=101))
    assert event(levels=levels).levels is levels


@pytest.mark.parametrize("kind", ["absolute", "delta"])
def test_ordered_duplicate_updates_are_not_sorted_deduplicated_or_counted_as_depth(kind):
    levels = (level(price_ticks=102, lots=8), level(lots=4), level(lots=0),
              level(lots=3))
    value = event(kind, levels=levels)
    request = LiquidityExecutionBundle(profile=profile(maximum_levels=1), events=(value,))
    assert request.events[0].levels is levels
    assert tuple(item.lots for item in value.levels) == (8, 4, 0, 3)
    assert tuple(item.price_ticks for item in value.levels) == (102, 100, 100, 100)


@pytest.mark.parametrize("kind", ["snapshot", "absolute", "delta", "gap"])
@pytest.mark.parametrize("name,value", [
    ("trade_id", 0), ("aggressor_side", 1), ("price_ticks", 100),
    ("lots", 0), ("bar_open_at", 0),
])
def test_book_and_gap_events_reject_every_irrelevant_scalar_even_when_zero(kind, name, value):
    with pytest.raises(ValueError, match=name):
        event(kind, **{name: value})


@pytest.mark.parametrize("kind", ["trade", "bar", "gap"])
def test_nonbook_events_reject_levels(kind):
    with pytest.raises(ValueError, match="levels"):
        event(kind, levels=(level(),))


@pytest.mark.parametrize("name", ["trade_id", "aggressor_side", "price_ticks", "lots"])
@pytest.mark.parametrize("value", [None, True, False, 1.0, "1", IntSubclass(1)])
def test_trade_requires_all_exact_integer_payload_fields(name, value):
    with pytest.raises(TypeError, match=name):
        event("trade", **{name: value})


@pytest.mark.parametrize("name,value", [
    ("trade_id", -1), ("trade_id", 1 << 64),
    ("aggressor_side", -2), ("aggressor_side", 0), ("aggressor_side", 2),
    ("price_ticks", 0), ("price_ticks", -1), ("price_ticks", 1 << 63),
    ("lots", 0), ("lots", -1), ("lots", 1 << 63),
])
def test_trade_payload_bounds(name, value):
    with pytest.raises(ValueError, match=name):
        event("trade", **{name: value})


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("trade_id", [0, U64_MAX])
def test_trade_identity_and_aggressor_direction_are_explicit(side, trade_id):
    value = event("trade", trade_id=trade_id, aggressor_side=side,
                  price_ticks=I64_MAX, lots=I64_MAX)
    assert value.trade_id == trade_id
    assert value.aggressor_side == side
    assert value.price_ticks == value.lots == I64_MAX
    with pytest.raises(ValueError, match="bar_open_at"):
        replace(value, bar_open_at=0)


@pytest.mark.parametrize("name", ["price_ticks", "lots", "bar_open_at"])
@pytest.mark.parametrize("value", [None, True, False, 1.0, "1", IntSubclass(1)])
def test_bar_requires_all_exact_integer_payload_fields(name, value):
    with pytest.raises(TypeError, match=name):
        event("bar", **{name: value})


@pytest.mark.parametrize("name,value", [
    ("price_ticks", 0), ("price_ticks", -1), ("price_ticks", 1 << 63),
    ("lots", -1), ("lots", 1 << 63),
    ("bar_open_at", I64_MIN - 1), ("bar_open_at", 1 << 63),
    ("bar_open_at", 10), ("bar_open_at", 11),
])
def test_bar_volume_price_and_open_time_bounds(name, value):
    with pytest.raises(ValueError, match=name):
        event("bar", **{name: value})


@pytest.mark.parametrize("name,value", [("trade_id", 0), ("aggressor_side", 1)])
def test_bar_cannot_silently_accept_trade_fields(name, value):
    with pytest.raises(ValueError, match=name):
        event("bar", **{name: value})


def test_bar_zero_volume_and_signed_time_are_exact_not_replaced_with_epsilon():
    value = event("bar", price_ticks=I64_MAX, lots=0, bar_open_at=I64_MIN,
                  economic_at=-1, available_at=0, received_at=1)
    assert value.lots == 0
    assert value.bar_open_at == I64_MIN


@pytest.mark.parametrize("participation", [0, 1, 1_000_000])
def test_bar_bundle_requires_explicit_participation_and_conditional_fidelity(participation):
    tape = (event("bar"),)
    with pytest.raises(ValueError, match="bar_conditional"):
        LiquidityExecutionBundle(profile=profile(), events=tape)
    with pytest.raises(ValueError, match="participation_ppm"):
        LiquidityExecutionBundle(profile=profile(fidelity="bar_conditional"), events=tape)
    value = LiquidityExecutionBundle(
        profile=profile(fidelity="bar_conditional", participation_ppm=participation), events=tape)
    assert value.profile.participation_ppm == participation
    assert value.events is tape


@pytest.mark.parametrize("levels", [None, [], [level()], TupleSubclass((level(),)), (object(),), (1,)])
def test_levels_require_an_exact_tuple_of_typed_records(levels):
    with pytest.raises(TypeError, match="levels"):
        event(levels=levels)


@pytest.mark.parametrize("events", [None, [], [event()], TupleSubclass((event(),)), (object(),), (level(),)])
def test_bundle_events_require_an_exact_tuple_of_typed_records(events):
    with pytest.raises(TypeError, match="events"):
        LiquidityExecutionBundle(profile=profile(), events=events)


@pytest.mark.parametrize("value", [None, 1, {}, event()])
def test_bundle_profile_must_be_a_profile_record(value):
    with pytest.raises(TypeError, match="profile"):
        LiquidityExecutionBundle(profile=value, events=())


def test_event_capacity_is_inclusive_without_filtering_retries_or_mutating_input():
    fact = event("gap")
    tape = (fact,) * 100_000
    value = LiquidityExecutionBundle(profile=profile(), events=tape)
    assert value.events is tape
    assert len(value.events) == 100_000
    with pytest.raises(ValueError, match="100000"):
        LiquidityExecutionBundle(profile=profile(), events=tape + (fact,))
    assert len(tape) == 100_000


@pytest.mark.parametrize("factory", [level, profile, event])
def test_unknown_fields_are_not_accepted_or_coerced(factory):
    with pytest.raises(TypeError, match="unknown_field"):
        factory(unknown_field=1)
