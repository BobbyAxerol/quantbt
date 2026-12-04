"""Synthetic transport boundaries only; not a real native execution certificate."""
import copy
import pickle

import numpy as np
import pytest

from quantbt.backends.native_order_ambiguity import NativeOrderAmbiguityV1, native_history_from_snapshot


LARGE = 2**53 + 17


def packet():
    return {"header": dict(schema="quantbt.native_event.order_ambiguity.v1", version=1,
        population="ACCEPTED_NATIVE_ORDER_CREATIONS", identity_kind="native_creation_sequence",
        source_start_bar=100, source_end_bar=105, executed_end_bar=3, complete=False,
        capture_limit=8, record_count=4),
        "integers": np.array([[0, 20, LARGE, 1, 1, 2], [1, 20, LARGE, 1, -1, 0],
            [2, -1, -1, 0, -1, 0], [3, 25, 19, 1, 2, 1]], dtype=np.int64)}


def parse(value=None, **kwargs):
    options = dict(order_ids={LARGE: "entry", 19: "other"}, capability=True)
    options.update(kwargs)
    return native_history_from_snapshot(packet() if value is None else value, **options)


def test_native_sequence_not_external_id_or_static_slot_and_window_offset_once():
    result = parse()
    assert type(result) is NativeOrderAmbiguityV1
    assert result.command_indices == (20, 20, -1, 25)
    assert result.native_order_ids == (LARGE, LARGE, -1, 19)
    assert result.history.start_bar == 100 and result.history.end_bar == 103
    assert [r.order_instance for r in result.history.records] == [0, 1, 2, 3]
    assert [r.first_bar for r in result.history.records] == [101, None, None, 102]
    assert [r.first_code for r in result.history.records] == [2, 0, None, 1]
    assert result.history.records[2].order_id is None
    assert result.metadata()["population"] == "ACCEPTED_NATIVE_ORDER_CREATIONS"
    assert result.metadata()["native_order_ids"][0] == LARGE


def test_input_mutation_and_metadata_copy_pickle_do_not_mutate_retained_state():
    value = packet(); result = parse(value); original = copy.deepcopy(result.metadata())
    value["integers"][:] = -1; value["header"]["source_start_bar"] = 999
    detached = result.metadata(); detached["records"][0]["first_code"] = 0
    assert result.metadata() == original
    assert pickle.loads(pickle.dumps(result)) == result
    assert copy.deepcopy(result) == result
    with pytest.raises((AttributeError, TypeError)):
        result.complete = True


@pytest.mark.parametrize("capability", [True, False])
def test_disabled_is_none_not_known_zero(capability):
    assert native_history_from_snapshot(None, order_ids={}, capability=capability) is None


def test_old_capability_cannot_inject_available_history():
    with pytest.raises(ValueError, match="supported capability"):
        parse(capability=False)


@pytest.mark.parametrize("value", [0, 1, None, "true", np.bool_(True)])
def test_capability_requires_exact_boolean(value):
    with pytest.raises(ValueError, match="capability flag"):
        parse(capability=value)


@pytest.mark.parametrize("key", ["header", "integers"])
def test_missing_required_top_level_field_rejected(key):
    value = packet(); del value[key]
    with pytest.raises(ValueError, match="header/integers"):
        parse(value)


def test_unknown_top_level_field_rejected():
    value = packet(); value["audit"] = ()
    with pytest.raises(ValueError, match="header/integers"):
        parse(value)


@pytest.mark.parametrize("key", list(packet()["header"]))
def test_missing_header_member_rejected(key):
    value = packet(); del value["header"][key]
    with pytest.raises(ValueError, match="header schema"):
        parse(value)


@pytest.mark.parametrize("field,changed", [("schema", "other"), ("version", True), ("version", 2),
    ("version", "1"), ("population", "ALL_SUBMITTED_COMMANDS"), ("identity_kind", "static_command_slot")])
def test_unknown_schema_and_population_not_silently_coerced(field, changed):
    value = packet(); value["header"][field] = changed
    with pytest.raises(ValueError, match="unsupported"):
        parse(value)


@pytest.mark.parametrize("field", ["source_start_bar", "source_end_bar", "executed_end_bar", "capture_limit", "record_count"])
@pytest.mark.parametrize("changed", [True, 2.0, "2", -1, 2**64, np.int64(2)])
def test_numeric_header_units_types_and_bounds_are_strict(field, changed):
    value = packet(); value["header"][field] = changed
    with pytest.raises(ValueError):
        parse(value)


@pytest.mark.parametrize("change", ["extra", "source_reversed", "past_source", "cap_zero", "cap_large", "count_past_cap", "complete_prefix", "complete_integer"])
def test_window_limit_and_completion_fail_closed(change):
    value = packet(); h = value["header"]
    if change == "extra": h["unknown"] = 1
    elif change == "source_reversed": h["source_end_bar"] = 99
    elif change == "past_source": h["executed_end_bar"] = 6
    elif change == "cap_zero": h["capture_limit"] = 0
    elif change == "cap_large": h["capture_limit"] = 65_537
    elif change == "count_past_cap": h["capture_limit"] = 3
    elif change == "complete_prefix": h["complete"] = True
    else: h["complete"] = 1
    with pytest.raises(ValueError):
        parse(value)


@pytest.mark.parametrize("dtype", [np.float64, np.float32, np.int32, np.uint64, object, bool])
def test_integer_matrix_no_lossy_cast(dtype):
    value = packet()
    if dtype is np.uint64:
        value["integers"] = np.zeros((4, 6), dtype=dtype)
    else:
        value["integers"] = value["integers"].astype(dtype)
    with pytest.raises(ValueError, match="int64"):
        parse(value)


@pytest.mark.parametrize("change", ["row_count", "width", "flat", "fortran", "list"])
def test_matrix_shape_and_layout_are_exact(change):
    value = packet(); matrix = value["integers"]
    value["integers"] = {"row_count": matrix[:3], "width": matrix[:, :5].copy(),
        "flat": matrix.reshape(-1), "fortran": np.asfortranarray(matrix), "list": matrix.tolist()}[change]
    with pytest.raises(ValueError, match="matrix shape"):
        parse(value)


@pytest.mark.parametrize("column,changed", [(0, 5), (1, -2), (2, 999), (3, -1), (3, 2),
    (4, -1), (4, 3), (5, -1), (5, 3)])
def test_primary_row_sentinels_support_and_identity_rejected(column, changed):
    value = packet(); value["integers"][0, column] = changed
    with pytest.raises(ValueError):
        parse(value)


@pytest.mark.parametrize("observed,bar,code", [(0, 0, 0), (0, -1, 2), (0, 1, 2), (1, 0, 0)])
def test_unobserved_and_known_zero_have_distinct_valid_sentinels(observed, bar, code):
    value = packet(); value["integers"][2, 3:] = observed, bar, code
    with pytest.raises(ValueError, match="sentinels"):
        parse(value)


@pytest.mark.parametrize("mapping", [None, (), {LARGE: ""}, {LARGE: 3}, {True: "bad"}, {1.0: "bad"}, {LARGE: "entry"}])
def test_explicit_source_mapping_is_complete_and_strict(mapping):
    with pytest.raises(ValueError):
        parse(order_ids=mapping)


def test_complete_empty_known_population_is_available_without_phantom_record():
    value = packet(); value["integers"] = np.empty((0, 6), dtype=np.int64)
    value["header"].update(record_count=0, executed_end_bar=5, complete=True)
    result = parse(value, order_ids={})
    assert result.complete and result.history.records == () and result.history.status == "AVAILABLE"


def test_accepted_creations_before_committed_execution_are_rejected():
    value = packet(); value["header"]["executed_end_bar"] = 0
    with pytest.raises(ValueError, match="precede"):
        parse(value)


def test_complete_horizon_validity_and_zero_start_have_no_extra_offset():
    value = packet(); value["header"].update(source_start_bar=0, source_end_bar=3, complete=True)
    result = parse(value)
    assert result.complete and result.history.records[0].first_bar == 1


def test_maximum_declared_capacity_is_exact_and_preserves_all_instances():
    value = packet(); count = 65_536
    matrix = np.zeros((count, 6), dtype=np.int64)
    matrix[:, 0] = np.arange(count, dtype=np.int64)
    matrix[:, 1:3] = -1
    matrix[:, 4] = -1
    value["integers"] = matrix
    value["header"].update(capture_limit=count, record_count=count, executed_end_bar=5, complete=True)
    result = parse(value, order_ids={})
    assert len(result.history.records) == count
    assert result.history.records[-1].order_instance == count-1
    assert all(not row.evaluated and row.first_code is None for row in result.history.records)


@pytest.mark.parametrize("field,changed", [("command_indices", []), ("command_indices", (1,)),
    ("command_indices", (-2, 0, 0, 0)), ("command_indices", (True, 0, 0, 0)),
    ("native_order_ids", []), ("native_order_ids", (1,)), ("native_order_ids", (-(2**63)-1, 0, 0, 0)),
    ("capture_limit", True), ("capture_limit", 0), ("capture_limit", 3), ("capture_limit", 65_537),
    ("source_end_bar", 102), ("source_end_bar", 105.0), ("complete", 1), ("complete", True)])
def test_direct_immutable_value_rejects_inconsistent_columns_support_and_limits(field, changed):
    from dataclasses import replace
    with pytest.raises(ValueError):
        replace(parse(), **{field: changed})


@pytest.mark.parametrize("change", ["source", "coordinate", "sequence", "unavailable"])
def test_direct_immutable_value_cannot_claim_other_population_or_producer(change):
    from dataclasses import replace
    result = parse(); history = result.history
    if change == "source": history = replace(history, source="other")
    elif change == "coordinate": history = replace(history, identity_kind="static_command_slot")
    elif change == "sequence":
        rows = (replace(history.records[0], order_instance=9), *history.records[1:])
        history = replace(history, records=rows)
    else: history = replace(history, status="UNAVAILABLE", records=())
    with pytest.raises(ValueError):
        replace(result, history=history)


@pytest.mark.parametrize("identity", [-1, -2, -(2**63)])
def test_native_negative_external_ids_keep_exact_raw_values_without_invented_alias(identity):
    value = packet(); value["integers"][0, 2] = identity
    result = parse(value)
    assert result.native_order_ids[0] == identity
    assert result.history.records[0].order_id is None


def test_direct_value_rejects_negative_resolved_alias_and_inconsistent_duplicate_alias():
    from dataclasses import replace
    result = parse()
    with pytest.raises(ValueError, match="negative"):
        replace(result, native_order_ids=(-2, LARGE, -1, 19))
    rows = (result.history.records[0], replace(result.history.records[1], order_id="foreign"),
        *result.history.records[2:])
    with pytest.raises(ValueError, match="conflicting"):
        replace(result, history=replace(result.history, records=rows))
