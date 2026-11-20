"""Pure primary-matcher history contracts; no execution or financial replay."""
import copy
from dataclasses import FrozenInstanceError, fields
import pickle

import numpy as np
import pytest

from quantbt.backends.order_ambiguity_projection import unavailable_history
from quantbt.core.order_ambiguity import (
    OrderAmbiguityHistoryV1,
    OrderAmbiguityObservationV1,
    history_from_buffers,
)


class Integer(int):
    pass


class String(str):
    pass


class Tuple(tuple):
    pass


class Array(np.ndarray):
    pass


class DerivedObservation(OrderAmbiguityObservationV1):
    pass


def observation(**changes):
    values = dict(order_instance=0, order_id="source", evaluated=True, first_bar=3, first_code=1)
    values.update(changes)
    return OrderAmbiguityObservationV1(**values)


def history(**changes):
    values = dict(
        status="AVAILABLE", source="test_primary_matcher", identity_kind="static_command_slot",
        start_bar=3, end_bar=6, records=(observation(),),
    )
    values.update(changes)
    return OrderAmbiguityHistoryV1(**values)


def buffers(**changes):
    values = dict(
        order_ids=("source",), actions=(0,), evaluated=np.array([True], dtype=bool),
        first_bar=np.array([3], dtype=np.int64), first_code=np.array([1], dtype=np.int64),
        start_bar=3, end_bar=6,
    )
    values.update(changes)
    return values


@pytest.mark.parametrize("evaluated,bar,code", [
    (False, None, None), (True, None, 0), (True, 0, 1), (True, 3, 2),
])
@pytest.mark.parametrize("identity", [None, "source"])
def test_observation_valid_states_preserve_exact_values(evaluated, bar, code, identity):
    value = observation(evaluated=evaluated, first_bar=bar, first_code=code, order_id=identity)
    assert value.order_instance == 0 and type(value.order_instance) is int
    assert value.order_id == identity
    assert value.evaluated is evaluated
    assert value.first_bar == bar and value.first_code == code


@pytest.mark.parametrize("value", [-1, True, False, 0.0, np.int64(0), Integer(0), "0", None])
def test_order_instance_requires_nonnegative_exact_int(value):
    with pytest.raises(ValueError):
        observation(order_instance=value)


@pytest.mark.parametrize("value", ["", 0, False, np.str_("source"), String("source"), []])
def test_order_identity_requires_none_or_nonempty_exact_string(value):
    with pytest.raises(ValueError):
        observation(order_id=value)


@pytest.mark.parametrize("value", [0, 1, None, "True", np.bool_(True)])
def test_evaluated_requires_exact_bool(value):
    with pytest.raises(ValueError):
        observation(evaluated=value)


@pytest.mark.parametrize("value", [-1, 3, True, False, 1.0, np.int64(1), Integer(1), "1", None])
def test_observed_code_requires_known_exact_int(value):
    with pytest.raises(ValueError):
        observation(first_code=value)


@pytest.mark.parametrize("value", [-1, True, False, 3.0, np.int64(3), Integer(3), "3", None])
def test_positive_code_requires_nonnegative_exact_bar(value):
    with pytest.raises(ValueError):
        observation(first_bar=value)


@pytest.mark.parametrize("bar,code", [(None, 0), (None, 1), (3, None), (-1, None), (3, 2)])
def test_unobserved_cannot_claim_any_measurement(bar, code):
    with pytest.raises(ValueError):
        observation(evaluated=False, first_bar=bar, first_code=code)


@pytest.mark.parametrize("bar", [-1, 0, 3, False, np.int64(3)])
def test_observed_zero_cannot_claim_first_ambiguity_bar(bar):
    with pytest.raises(ValueError):
        observation(first_code=0, first_bar=bar)


@pytest.mark.parametrize("name,value", [
    ("status", "available"), ("status", ""), ("status", None),
    ("source", ""), ("source", None), ("source", String("producer")),
    ("identity_kind", "order_id"), ("identity_kind", None),
    ("identity_kind", "unavailable"),
])
def test_history_requires_explicit_support_provenance_and_coordinate(name, value):
    with pytest.raises(ValueError):
        history(**{name: value})


@pytest.mark.parametrize("name", ["start_bar", "end_bar"])
@pytest.mark.parametrize("value", [True, False, 3.0, np.int64(3), Integer(3), "3", None, -1])
def test_history_window_requires_nonnegative_exact_ints(name, value):
    with pytest.raises(ValueError):
        history(**{name: value})


def test_history_rejects_reversed_window():
    with pytest.raises(ValueError):
        history(start_bar=6, end_bar=3, records=())


@pytest.mark.parametrize("value", [
    [], [observation()], Tuple((observation(),)), (None,), ({"order_instance": 0},),
    (DerivedObservation(0, "source", True, 3, 1),),
])
def test_history_requires_exact_tuple_of_exact_observation_records(value):
    with pytest.raises(TypeError):
        history(records=value)


@pytest.mark.parametrize("identity", ["source", "different", None])
def test_duplicate_instance_is_rejected_even_when_source_identity_differs(identity):
    with pytest.raises(ValueError, match="duplicate"):
        history(records=(observation(), observation(order_id=identity)))


@pytest.mark.parametrize("kind", ["static_command_slot", "reactive_creation_sequence"])
def test_repeated_source_ids_are_distinct_instances_without_reordering(kind):
    records = (observation(order_instance=9), observation(order_instance=2),
               observation(order_instance=5, order_id=None))
    value = history(identity_kind=kind, records=records)
    assert value.records == records
    assert tuple(row.order_instance for row in value.records) == (9, 2, 5)


@pytest.mark.parametrize("bar", [3, 5])
def test_first_ambiguity_accepts_both_executed_window_edges(bar):
    assert history(records=(observation(first_bar=bar),)).records[0].first_bar == bar


@pytest.mark.parametrize("bar", [2, 6])
def test_first_ambiguity_cannot_escape_half_open_executed_window(bar):
    with pytest.raises(ValueError, match="window"):
        history(records=(observation(first_bar=bar),))


def test_empty_window_allows_unobserved_but_no_matching_decision_claim():
    records = (observation(evaluated=False, first_bar=None, first_code=None),
               observation(order_instance=1,evaluated=False,first_bar=None,first_code=None))
    assert history(start_bar=3, end_bar=3, records=records).records == records
    assert history(start_bar=0, end_bar=0, records=()).records == ()
    with pytest.raises(ValueError, match="window"):
        history(start_bar=3, end_bar=3)
    with pytest.raises(ValueError, match="window"):
        history(start_bar=3,end_bar=3,records=(observation(first_bar=None,first_code=0),))


@pytest.mark.parametrize("status", ["OMITTED_BY_RETENTION", "UNAVAILABLE"])
@pytest.mark.parametrize("record", [
    observation(), observation(first_bar=None, first_code=0),
    observation(evaluated=False, first_bar=None, first_code=None),
])
def test_missing_or_omitted_history_cannot_contain_even_unobserved_records(status, record):
    with pytest.raises(ValueError):
        history(status=status, identity_kind="unavailable", records=(record,))


@pytest.mark.parametrize("omitted,status,source", [
    (False, "UNAVAILABLE", "native_primary_history_transport_not_qualified"),
    (True, "OMITTED_BY_RETENTION", "history_not_retained"),
])
def test_unavailable_projection_reports_missing_support_not_observed_zero(omitted, status, source):
    value = unavailable_history(3, 6, omitted=omitted)
    assert value == history(status=status, source=source, identity_kind="unavailable", records=())
    assert value.metadata()["records"] == ()
    assert value != history(records=())


def test_buffers_keep_command_slots_and_missing_distinct_from_observed_zero():
    value = history_from_buffers(**buffers(
        order_ids=("same", "cancel", "same", "amend", "other", None),
        actions=(0, 1, 2, 3, 4, 0),
        evaluated=np.array([True, False, False, False, False, True], dtype=bool),
        first_bar=np.array([-1, -1, -1, -1, -1, 5], dtype=np.int64),
        first_code=np.array([0, 0, 0, 0, 0, 2], dtype=np.int64),
    ))
    assert value.source == "python_static_primary_matcher_v1"
    assert value.identity_kind == "static_command_slot"
    assert (value.start_bar, value.end_bar) == (3, 6)
    assert value.records == (
        observation(order_id="same", first_bar=None, first_code=0),
        observation(order_instance=2, order_id="same", evaluated=False, first_bar=None, first_code=None),
        observation(order_instance=5, order_id=None, first_bar=5, first_code=2),
    )
    assert tuple(row["observation_status"] for row in value.metadata()["records"]) == (
        "OBSERVED_NO_AMBIGUITY", "NOT_OBSERVED", "FIRST_AMBIGUITY_RETAINED",
    )
    assert all(type(row.evaluated) is bool for row in value.records)
    assert all(type(row.order_instance) is int for row in value.records)
    assert type(value.records[2].first_bar) is int and type(value.records[2].first_code) is int


@pytest.mark.parametrize("name,value", [
    ("order_ids", ["source"]), ("order_ids", Tuple(("source",))),
    ("actions", [0]), ("actions", Tuple((0,))),
    ("order_ids", ()), ("actions", (0, 2)),
])
def test_buffers_require_exact_equal_length_immutable_rosters(name, value):
    with pytest.raises(ValueError):
        history_from_buffers(**buffers(**{name: value}))


@pytest.mark.parametrize("action", [-1, 5, True, False, 0.0, np.int64(0), Integer(0), "0", None])
def test_buffer_action_codes_cannot_be_coerced(action):
    with pytest.raises(ValueError):
        history_from_buffers(**buffers(actions=(action,)))


@pytest.mark.parametrize("name,dtype", [
    ("evaluated", "int8"), ("evaluated", "uint8"), ("evaluated", "int64"),
    ("evaluated", "float64"), ("evaluated", "object"),
    ("first_bar", "int32"), ("first_bar", "uint64"), ("first_bar", "float64"),
    ("first_bar", "bool"), ("first_bar", "object"),
    ("first_code", "int32"), ("first_code", "uint64"), ("first_code", "float64"),
    ("first_code", "bool"), ("first_code", "object"),
])
def test_buffers_reject_wrong_numpy_dtype_without_casting(name, dtype):
    values = buffers()
    values[name] = values[name].astype(dtype)
    with pytest.raises(ValueError):
        history_from_buffers(**values)


@pytest.mark.parametrize("name", ["first_bar", "first_code"])
def test_buffers_reject_non_native_endian_int64(name):
    values = buffers()
    values[name] = values[name].astype(np.dtype("int64").newbyteorder("S"))
    with pytest.raises(ValueError):
        history_from_buffers(**values)


@pytest.mark.parametrize("name", ["evaluated", "first_bar", "first_code"])
@pytest.mark.parametrize("form", ["list", "tuple", "scalar", "matrix", "empty", "long", "subclass"])
def test_buffers_require_exact_one_dimensional_arrays_matching_roster(name, form):
    values = buffers()
    array = values[name]
    replacements = {
        "list": array.tolist(), "tuple": tuple(array.tolist()), "scalar": array.reshape(()),
        "matrix": array.reshape(1, 1), "empty": array[:0], "long": np.repeat(array, 2),
        "subclass": array.view(Array),
    }
    values[name] = replacements[form]
    with pytest.raises(ValueError):
        history_from_buffers(**values)


@pytest.mark.parametrize("name", ["evaluated", "first_bar", "first_code"])
def test_array_like_conversion_hooks_are_never_invoked(name):
    class NoCasting:
        def __array__(self, *args, **kwargs):
            raise AssertionError("history must reject rather than cast array-like input")

    with pytest.raises(ValueError):
        history_from_buffers(**buffers(**{name: NoCasting()}))


@pytest.mark.parametrize("evaluated,bar,code", [
    (False, -1, 0), (True, -1, 0), (True, 3, 1), (True, 5, 2),
])
def test_valid_producer_sentinels_are_translated_not_exposed(evaluated, bar, code):
    value = history_from_buffers(**buffers(
        evaluated=np.array([evaluated], dtype=bool), first_bar=np.array([bar], dtype=np.int64),
        first_code=np.array([code], dtype=np.int64),
    ))
    assert value.records == (observation(
        evaluated=evaluated, first_bar=None if bar == -1 else bar,
        first_code=code if evaluated else None,
    ),)


@pytest.mark.parametrize("evaluated,bar,code", [
    (False, 0, 0), (False, -2, 0), (False, -1, 1), (False, 3, 2),
    (True, 3, 0), (True, -1, 1), (True, -2, 2), (True, 3, -1), (True, 3, 3),
    (True, 2, 1), (True, 6, 2),
])
def test_invalid_producer_sentinels_codes_and_window_support_are_rejected(evaluated, bar, code):
    with pytest.raises(ValueError):
        history_from_buffers(**buffers(
            evaluated=np.array([evaluated], dtype=bool), first_bar=np.array([bar], dtype=np.int64),
            first_code=np.array([code], dtype=np.int64),
        ))


@pytest.mark.parametrize("action", [1, 3, 4])
@pytest.mark.parametrize("evaluated,bar,code", [
    (True, -1, 0), (True, 3, 1), (False, 3, 0), (False, -1, 1),
])
def test_non_place_commands_cannot_claim_matching_or_ambiguity(action, evaluated, bar, code):
    with pytest.raises(ValueError):
        history_from_buffers(**buffers(
            actions=(action,), evaluated=np.array([evaluated], dtype=bool),
            first_bar=np.array([bar], dtype=np.int64), first_code=np.array([code], dtype=np.int64),
        ))


def test_empty_roster_and_only_non_place_roster_produce_available_empty_history():
    for actions in ((), (1, 3, 4)):
        count = len(actions)
        value = history_from_buffers(**buffers(
            order_ids=(None,) * count, actions=actions, evaluated=np.zeros(count, dtype=bool),
            first_bar=np.full(count, -1, dtype=np.int64), first_code=np.zeros(count, dtype=np.int64),
            start_bar=0, end_bar=0,
        ))
        assert value.status == "AVAILABLE" and value.records == ()


def test_history_is_frozen_slotted_and_detached_from_buffers_and_metadata():
    values = buffers()
    original_buffers = {name: values[name].copy() for name in ("evaluated", "first_bar", "first_code")}
    value = history_from_buffers(**values)
    expected = {
        "status": "AVAILABLE", "source": "python_static_primary_matcher_v1",
        "identity_kind": "static_command_slot", "start_bar": 3, "end_bar": 6,
        "records": ({
            "order_instance": 0, "order_id": "source", "evaluated": True,
            "first_bar": 3, "first_code": 1, "observation_status": "FIRST_AMBIGUITY_RETAINED",
        },),
        "schema": "quantbt.order_ambiguity_history.v1",
        "scope": "PRIMARY_MATCHER_ORDER_INSTANCES_IN_EXECUTED_WINDOW",
        "fill_ambiguity_replaced": False,
    }
    assert value.metadata() == expected
    assert value.metadata()["fill_ambiguity_replaced"] is False
    for name, original in original_buffers.items():
        np.testing.assert_array_equal(values[name], original)
    values["evaluated"][:] = False
    values["first_bar"][:] = -1
    values["first_code"][:] = 0
    assert value.metadata() == expected

    metadata = value.metadata()
    metadata["records"][0]["first_code"] = 2
    metadata["records"][0]["order_id"] = "mutated"
    metadata["records"][0]["observation_status"] = "NOT_OBSERVED"
    metadata["status"] = "UNAVAILABLE"
    metadata["records"] = ()
    assert value.metadata() == expected
    for item in (value, value.records[0]):
        assert not hasattr(item, "__dict__")
        for field in fields(item):
            with pytest.raises(FrozenInstanceError):
                setattr(item, field.name, None)
    with pytest.raises(TypeError):
        value.records[0] = observation()


@pytest.mark.parametrize("transport", ["deepcopy", "pickle"])
def test_copy_and_pickle_preserve_immutable_values_and_missing_semantics(transport):
    records = (
        observation(evaluated=False, first_bar=None, first_code=None),
        observation(order_instance=1, first_bar=None, first_code=0),
        observation(order_instance=2), observation(order_instance=3, first_bar=5, first_code=2),
    )
    values = (*records, history(records=records), unavailable_history(3, 6),
              unavailable_history(3, 6, omitted=True))
    for value in values:
        restored = copy.deepcopy(value) if transport == "deepcopy" else pickle.loads(pickle.dumps(value))
        assert restored == value and restored is not value
        assert type(restored) is type(value) and not hasattr(restored, "__dict__")
        with pytest.raises(FrozenInstanceError):
            setattr(restored, fields(restored)[0].name, None)
        if type(value) is OrderAmbiguityHistoryV1:
            assert restored.metadata() == value.metadata()
            for original, copied in zip(value.records, restored.records, strict=True):
                assert copied == original and copied is not original
