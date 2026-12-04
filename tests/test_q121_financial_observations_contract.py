"""Cold observation contracts only; no native execution or economic goldens."""
import copy
from dataclasses import FrozenInstanceError
import pickle
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.backends.financial_observations import (
    FinancialObservationHistory,
    lower_financial_observation_plan,
)
from quantbt.core.financial_observations import FinancialObservationPlan


def plan(**changes):
    fields = dict(opening_at=0, grid_times=(0, 5, 10))
    fields.update(changes)
    return FinancialObservationPlan(**fields)


def assert_sealed(array):
    assert not array.flags.writeable
    with pytest.raises(ValueError):
        array.setflags(write=True)
    with pytest.raises(ValueError):
        array.flat[0] = 0


def test_plan_defaults_are_frozen_slotted_and_keyword_only():
    value = FinancialObservationPlan(opening_at=0)
    assert value.grid_times == ()
    assert value.capture_events is True
    assert value.maximum_snapshots == 100_000
    assert value.schema_version == 1
    assert not hasattr(value, "__dict__")
    with pytest.raises(TypeError):
        FinancialObservationPlan(0)
    with pytest.raises(TypeError):
        FinancialObservationPlan(opening_at=0, schema_version=1)
    with pytest.raises(FrozenInstanceError):
        value.opening_at = 1


@pytest.mark.parametrize("field,value", [
    ("opening_at", True), ("opening_at", 0.0), ("opening_at", np.int64(0)),
    ("opening_at", -(1 << 63) - 1), ("opening_at", 1 << 63),
    ("grid_times", [1, 2]), ("grid_times", None),
    ("grid_times", (False,)), ("grid_times", (1.0,)),
    ("grid_times", (np.int64(1),)), ("grid_times", (1 << 63,)),
    ("grid_times", (-(1 << 63) - 1,)),
    ("capture_events", 1), ("capture_events", None),
    ("capture_events", np.bool_(True)),
    ("maximum_snapshots", True), ("maximum_snapshots", 1.0),
    ("maximum_snapshots", np.int64(1)), ("maximum_snapshots", 0),
    ("maximum_snapshots", -1), ("maximum_snapshots", 1),
    ("maximum_snapshots", 100_001), ("maximum_snapshots", 1 << 63),
])
def test_plan_rejects_mutable_ambiguous_or_out_of_range_fields(field, value):
    with pytest.raises((TypeError, ValueError)):
        plan(**{field: value})


@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_plan_copy_and_pickle_preserve_contract(transform):
    original = plan(capture_events=False, maximum_snapshots=12)
    restored = transform(original)
    assert restored == original
    assert type(restored.grid_times) is tuple
    with pytest.raises(FrozenInstanceError):
        restored.capture_events = True


def test_disabled_collection_does_not_validate_unrelated_legacy_fields():
    assert lower_financial_observation_plan(None, as_of=object()) is None


def test_lowering_preserves_fields_without_a_transport_envelope():
    value = plan(capture_events=False, maximum_snapshots=12)
    lowered = lower_financial_observation_plan(value, as_of=10)
    assert dict(lowered) == {
        "schema_version": 1,
        "opening_at": 0, "grid_times": (0, 5, 10),
        "capture_events": False, "maximum_snapshots": 12,
    }
    with pytest.raises(TypeError):
        lowered["opening_at"] = 1


@pytest.mark.parametrize("as_of", [True, 10.0, np.int64(10), -(1 << 63) - 1, 1 << 63])
def test_lowering_requires_exact_i64_request_horizon(as_of):
    with pytest.raises((TypeError, ValueError)):
        lower_financial_observation_plan(plan(), as_of=as_of)


@pytest.mark.parametrize("changes,as_of,reason", [
    ({"grid_times": (0, 0)}, 10, "strictly increasing"),
    ({"grid_times": (5, 0)}, 10, "strictly increasing"),
    ({"grid_times": (-1, 5)}, 10, "opening_at"),
    ({"grid_times": (0, 11)}, 10, "within"),
    ({"opening_at": 11}, 10, "opening_at"),
    ({"maximum_snapshots": 2}, 10, "maximum_snapshots"),
])
def test_lowering_checks_grid_order_bounds_and_capacity(changes, as_of, reason):
    with pytest.raises(ValueError, match=reason):
        lower_financial_observation_plan(plan(**changes), as_of=as_of)


def test_empty_grid_and_exact_opening_closing_capacity_match_native_contract():
    value = FinancialObservationPlan(opening_at=0, maximum_snapshots=2)
    assert value.validate_horizon(0) is None
    assert lower_financial_observation_plan(value, as_of=0)["grid_times"] == ()
    plan(maximum_snapshots=5).validate_horizon(10)
    with pytest.raises(ValueError, match="maximum_snapshots"):
        plan(maximum_snapshots=4)


@pytest.mark.parametrize("as_of", [True, np.int64(10), 10.0, -1, 9, 1 << 63])
def test_plan_prevalidates_horizon_without_a_backend_call(as_of):
    with pytest.raises((TypeError, ValueError)):
        plan().validate_horizon(as_of)


def test_lowering_uses_integer_comparisons_at_both_i64_extremes():
    value = plan(opening_at=-(1 << 63), grid_times=(-(1 << 63), (1 << 63) - 1))
    lowered = lower_financial_observation_plan(value, as_of=(1 << 63) - 1)
    assert lowered["grid_times"] == value.grid_times


@pytest.mark.parametrize("value", [{}, (), False, object()])
def test_lowering_rejects_untyped_opt_in(value):
    with pytest.raises(TypeError, match="FinancialObservationPlan"):
        lower_financial_observation_plan(value, as_of=10)


def history_inputs():
    return ({
        "clock": np.array([0, 10], dtype=np.int64),
        "identity": np.array([1 << 63, (1 << 64) - 1], dtype=np.uint64),
        "value": np.array([-194.0, np.nan], dtype=np.float64),
        "valid": np.array([True, False], dtype=np.bool_),
        "issue": np.array([0, 3], dtype=np.uint8),
    }, {
        "counts": np.array([[1, 2]], dtype=np.uint64),
        "nested": {"flags": [np.array([True], dtype=np.bool_)]},
    })


def test_history_seals_all_buffers_and_nested_header_arrays_without_aliases():
    buffers, header = history_inputs()
    original = FinancialObservationHistory(buffers=buffers, header=header)
    for name, source in buffers.items():
        result = original.buffers[name]
        np.testing.assert_array_equal(result, source)
        assert result.dtype == source.dtype and result.shape == source.shape
        assert not np.shares_memory(result, source)
        assert_sealed(result)
    assert original.buffers["identity"].tolist() == [1 << 63, (1 << 64) - 1]
    assert original.buffers["value"][0] == -194.0
    assert np.isnan(original.buffers["value"][1])
    assert_sealed(original.header["counts"])
    assert_sealed(original.header["nested"]["flags"][0])
    buffers["clock"][:] = 99
    header["counts"][:] = 99
    header["nested"]["flags"][0][:] = False
    assert original.buffers["clock"].tolist() == [0, 10]
    assert original.header["counts"].tolist() == [[1, 2]]
    assert original.header["nested"]["flags"][0].tolist() == [True]
    buffers.clear()
    header.clear()
    assert len(original.buffers) == 5 and len(original.header) == 2


@pytest.mark.parametrize("transform", [
    copy.copy, copy.deepcopy,
    lambda value: pickle.loads(pickle.dumps(value, protocol=0)),
    lambda value: pickle.loads(pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)),
])
def test_history_copy_and_pickle_reseal_payload_and_header_arrays(transform):
    buffers, header = history_inputs()
    original = FinancialObservationHistory(buffers=buffers, header=header)
    restored = transform(original)
    for name, value in restored.buffers.items():
        np.testing.assert_array_equal(value, original.buffers[name])
        assert value.dtype == original.buffers[name].dtype
        assert_sealed(value)
    assert_sealed(restored.header["counts"])
    assert_sealed(restored.header["nested"]["flags"][0])
    with pytest.raises(TypeError):
        restored.buffers["new"] = np.array([0])
    with pytest.raises(TypeError):
        restored.header["nested"]["new"] = 0
    with pytest.raises(FrozenInstanceError):
        restored.header = {}
    assert not hasattr(restored, "__dict__")


def test_history_preserves_noncontiguous_empty_and_scalar_numeric_shapes():
    sources = {
        "strided": np.arange(12, dtype=np.int64).reshape(3, 4)[:, ::2],
        "empty": np.empty((0, 2), dtype=np.float64),
        "scalar": np.array(7, dtype=np.uint64),
    }
    value = FinancialObservationHistory(buffers=sources)
    for name, source in sources.items():
        result = value.buffers[name]
        np.testing.assert_array_equal(result, source)
        assert result.shape == source.shape and result.dtype == source.dtype
        assert not result.flags.writeable
        with pytest.raises(ValueError):
            result.setflags(write=True)


@pytest.mark.parametrize("value", [
    [1, 2], np.array([object()], dtype=object), np.array(["x"]),
    np.array([1j]), np.array([(1,)], dtype=[("field", "i8")]),
    np.ma.array([1], mask=[True]),
])
def test_history_rejects_untyped_or_nonprimitive_buffers(value):
    with pytest.raises(TypeError):
        FinancialObservationHistory(buffers={"bad": value})


@pytest.mark.parametrize("buffers,header", [
    ([], {}), ({1: np.array([1])}, {}), ({"": np.array([1])}, {}),
    ({}, []), ({}, {"bad": object()}), ({}, {"bad": bytearray(b"x")}),
    ({}, {"bad": {1: 2}}), ({}, {"bad": np.array([object()], dtype=object)}),
])
def test_history_rejects_mutable_or_unsupported_header_values(buffers, header):
    with pytest.raises(TypeError):
        FinancialObservationHistory(buffers=buffers, header=header)


def test_generic_history_does_not_bind_columns_or_calculate_metrics():
    value = FinancialObservationHistory(buffers={})
    assert not value.buffers and not value.header
    assert not hasattr(value, "nav")
    assert not hasattr(value, "sharpe")


def native_history():
    return SimpleNamespace(
        schema_version=1, complete=False, issues=[[], ["MissingMark(0)"]],
        clocks=np.array([0, 0, 0, 0, 10, 8, 10, 12], dtype=np.int64),
        identities=np.array([0, 0, 0, 1 << 63, 9, (1 << 64) - 1], dtype=np.uint64),
        kinds=np.array([0, 1], dtype=np.uint8),
        nav=np.array([100.0, np.nan], dtype=np.float64),
        valid=np.array([True, False], dtype=np.bool_),
        account_offsets=np.array([0, 1, 3], dtype=np.int64),
        account_ids=np.array([7, 7, 9], dtype=np.uint32),
        account_nav=np.array([100.0, np.nan, -194.0], dtype=np.float64),
        account_valid=np.array([True, False, True], dtype=np.bool_),
        wallet_offsets=np.array([0, 1, 3], dtype=np.int64),
        wallet_keys=np.array([7, 0, 7, 0, 9, 1], dtype=np.uint32),
        wallet_counts=np.array([
            100, 0, 0, 0, 0, 0, 0,
            6, 0, 0, 0, 0, 0, 0,
            0, 0, 0, 200, 0, 0, 0,
        ], dtype=np.int64),
        position_offsets=np.array([0, 1, 2], dtype=np.int64),
        position_keys=np.array([7, 0, 7, 0], dtype=np.uint32),
        position_lots=np.array([1, 2], dtype=np.int64),
        position_basis=np.array([100.0, 100.0], dtype=np.float64),
        position_value=np.array([0.0, np.nan], dtype=np.float64),
        position_valid=np.array([True, False], dtype=np.bool_),
        price_offsets=np.array([0, 1, 3], dtype=np.int64),
        price_keys=np.array([0, 0, 0, 0, 1, 1], dtype=np.uint32),
        price_clocks=np.array([0, 0, 100, 0, 0, 100, 8, 10, 100], dtype=np.int64),
        price_revisions=np.array([0, 0, (1 << 63) + 9], dtype=np.uint64),
        price_values=np.array([1.0, 1.0, 110.0], dtype=np.float64),
        flow_counts=np.array([0, 1], dtype=np.uint64),
    )


NATIVE_SHAPES = {
    "clocks": (2, 4), "identities": (2, 3), "kinds": (2,),
    "nav": (2,), "valid": (2,), "account_offsets": (3,),
    "account_ids": (3,), "account_nav": (3,), "account_valid": (3,),
    "wallet_offsets": (3,), "wallet_keys": (3, 2), "wallet_counts": (3, 7),
    "position_offsets": (3,), "position_keys": (2, 2), "position_lots": (2,),
    "position_basis": (2,), "position_value": (2,), "position_valid": (2,),
    "price_offsets": (3,), "price_keys": (3, 2), "price_clocks": (3, 3),
    "price_revisions": (3,), "price_values": (3,),
    "flow_counts": (2,),
}


def test_from_native_reshapes_exact_fields_without_coercion_or_derived_metrics():
    native = native_history()
    history = FinancialObservationHistory.from_native(native)
    assert history.schema_version == 1 and history.complete is False
    assert history.issues == ((), ("MissingMark(0)",))
    assert set(history.buffers) == set(NATIVE_SHAPES)
    for name, shape in NATIVE_SHAPES.items():
        source, result = getattr(native, name), history.buffers[name]
        np.testing.assert_array_equal(result.reshape(-1), source)
        assert result.shape == shape and result.dtype == source.dtype
        assert not np.shares_memory(source, result)
        assert_sealed(result)
    assert history.buffers["identities"][1].tolist() == [1 << 63, 9, (1 << 64) - 1]
    assert history.buffers["account_nav"][2] == -194.0
    assert history.buffers["price_revisions"][2] == (1 << 63) + 9
    native.clocks[:] = 99
    native.wallet_counts[:] = 99
    native.issues[1].append("future issue")
    assert history.buffers["clocks"][0].tolist() == [0, 0, 0, 0]
    assert history.buffers["wallet_counts"][0, 0] == 100
    assert history.issues == ((), ("MissingMark(0)",))
    assert not hasattr(history, "sharpe") and not hasattr(history, "twr")


@pytest.mark.parametrize("name", tuple(NATIVE_SHAPES))
def test_from_native_rejects_wrong_dtype_for_every_column(name):
    native = native_history()
    setattr(native, name, getattr(native, name).astype(np.float32))
    with pytest.raises(TypeError, match=name):
        FinancialObservationHistory.from_native(native)


@pytest.mark.parametrize("name", tuple(NATIVE_SHAPES))
def test_from_native_rejects_nonflat_and_wrong_length_getters(name):
    native = native_history()
    source = getattr(native, name)
    setattr(native, name, source.reshape(1, -1))
    with pytest.raises(ValueError, match=name):
        FinancialObservationHistory.from_native(native)
    setattr(native, name, source[:-1])
    with pytest.raises(ValueError):
        FinancialObservationHistory.from_native(native)


@pytest.mark.parametrize("name", [
    "account_offsets", "wallet_offsets", "position_offsets", "price_offsets",
])
@pytest.mark.parametrize("offsets", [(1, 1, 3), (0, -1, 3), (0, 4, 3), (0, 3, 2)])
def test_from_native_rejects_offsets_that_cannot_group_child_rows(name, offsets):
    native = native_history()
    setattr(native, name, np.array(offsets, dtype=np.int64))
    with pytest.raises(ValueError, match=name):
        FinancialObservationHistory.from_native(native)


@pytest.mark.parametrize("name,values", [
    ("nav", [np.nan, np.nan]), ("nav", [100.0, 0.0]),
    ("nav", [np.inf, np.nan]),
    ("account_nav", [100.0, 0.0, -194.0]),
    ("account_nav", [100.0, np.nan, -np.inf]),
    ("position_value", [0.0, 0.0]), ("position_value", [np.nan, np.nan]),
    ("position_basis", [100.0, np.nan]), ("position_basis", [100.0, np.inf]),
    ("price_values", [np.nan, 1.0, 110.0]),
    ("price_values", [1.0, np.inf, 110.0]),
])
def test_from_native_requires_nan_invalidity_and_finite_known_values(name, values):
    native = native_history()
    setattr(native, name, np.array(values, dtype=np.float64))
    with pytest.raises(ValueError, match=name):
        FinancialObservationHistory.from_native(native)


@pytest.mark.parametrize("name,value", [
    ("schema_version", True), ("schema_version", np.int64(1)), ("schema_version", 2),
    ("complete", 1), ("complete", np.bool_(False)),
    ("issues", "missing"), ("issues", [[], [1]]), ("issues", [[], "missing"]),
    ("issues", [()]), ("kinds", np.array([0, 6], dtype=np.uint8)),
    ("nav", [100.0, np.nan]),
])
def test_from_native_rejects_malformed_metadata_or_codes(name, value):
    native = native_history()
    setattr(native, name, value)
    with pytest.raises((TypeError, ValueError)):
        FinancialObservationHistory.from_native(native)


def test_from_native_rejects_missing_fields_without_fabricating_empty_data():
    native = native_history()
    del native.wallet_counts
    with pytest.raises(ValueError, match="wallet_counts"):
        FinancialObservationHistory.from_native(native)


def test_from_native_accepts_empty_partial_history_with_zero_offsets():
    native = native_history()
    native.issues = ()
    for name in NATIVE_SHAPES:
        source = getattr(native, name)
        setattr(native, name, np.zeros(1 if name.endswith("_offsets") else 0, dtype=source.dtype))
    history = FinancialObservationHistory.from_native(native)
    assert history.issues == () and history.complete is False
    assert history.buffers["clocks"].shape == (0, 4)
    assert history.buffers["wallet_counts"].shape == (0, 7)
    assert history.buffers["account_offsets"].tolist() == [0]


@pytest.mark.parametrize("transform", [
    copy.copy, copy.deepcopy,
    lambda value: pickle.loads(pickle.dumps(value, protocol=0)),
    lambda value: pickle.loads(pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)),
])
def test_from_native_history_copy_and_pickle_preserve_typed_sealed_storage(transform):
    history = FinancialObservationHistory.from_native(native_history())
    restored = transform(history)
    assert restored.schema_version == 1 and restored.complete is False
    assert restored.issues == history.issues
    for name, value in restored.buffers.items():
        np.testing.assert_array_equal(value, history.buffers[name])
        assert value.shape == NATIVE_SHAPES[name]
        assert value.dtype == history.buffers[name].dtype
        assert_sealed(value)
    with pytest.raises((AttributeError, TypeError)):
        restored.complete = True


def test_from_native_reads_each_getter_once_and_keeps_no_native_owner():
    source, reads = native_history(), {}

    class NativeGetters:
        def __getattr__(self, name):
            reads[name] = reads.get(name, 0) + 1
            return getattr(source, name)

    history = FinancialObservationHistory.from_native(NativeGetters())
    assert reads == {name: 1 for name in vars(source)}
    source.nav[:] = 999.0
    assert history.buffers["nav"][0] == 100.0


@pytest.mark.parametrize("clocks,reason", [
    ([11, 11, 11, 11, 10, 8, 10, 12], "nondecreasing"),
    ([0, 0, 0, 0, 10, 11, 10, 12], "economic_at"),
    ([0, 0, 0, 0, 10, 8, 12, 11], "received_at"),
    ([0, 0, 0, 0, 9, 8, 10, 12], "sampled_at"),
])
def test_from_native_rejects_retrograde_or_ineligible_clocks(clocks, reason):
    native = native_history()
    native.clocks = np.array(clocks, dtype=np.int64)
    with pytest.raises(ValueError, match=reason):
        FinancialObservationHistory.from_native(native)


@pytest.mark.parametrize("kind", [0, 4, 5])
def test_from_native_requires_exact_boundary_clocks_and_no_source_identity(kind):
    native = native_history()
    native.kinds[0] = kind
    native.clocks[1] = -1
    with pytest.raises(ValueError, match="must equal sampled_at"):
        FinancialObservationHistory.from_native(native)
    native.clocks[1] = 0
    native.identities[0] = 1
    with pytest.raises(ValueError, match="identities"):
        FinancialObservationHistory.from_native(native)


def test_from_native_keeps_negative_nav_and_does_not_require_client_receipt():
    native = native_history()
    native.nav[0] = -194.0
    native.account_nav[0] = -194.0
    history = FinancialObservationHistory.from_native(native)
    assert history.buffers["nav"][0] == -194.0
    assert history.buffers["clocks"][1].tolist() == [10, 8, 10, 12]


def test_from_native_allows_same_sample_clock_and_delayed_economic_facts():
    native = native_history()
    native.clocks = np.array([0, 0, 0, 0, 0, -2, -1, 5], dtype=np.int64)
    history = FinancialObservationHistory.from_native(native)
    assert history.buffers["clocks"][:, 0].tolist() == [0, 0]


def test_from_native_clock_comparisons_do_not_overflow_i64():
    native = native_history()
    native.clocks = np.array([-(1 << 63)] * 4 + [(1 << 63) - 1] * 4, dtype=np.int64)
    history = FinancialObservationHistory.from_native(native)
    assert history.buffers["clocks"][1, 0] == (1 << 63) - 1


@pytest.mark.parametrize("name,values,dtype,reason", [
    ("price_keys", [0, 0, 0, 0, 2, 1], np.uint32, "price_keys"),
    ("price_clocks", [0, 0, -1, 0, 0, 100, 8, 10, 100], np.int64, "maximum_age_ns"),
])
def test_from_native_rejects_unknown_price_kinds_and_negative_age(name, values, dtype, reason):
    native = native_history()
    setattr(native, name, np.array(values, dtype=dtype))
    with pytest.raises(ValueError, match=reason):
        FinancialObservationHistory.from_native(native)


def test_from_native_keeps_price_witness_clocks_revisions_and_issues_without_revaluation():
    native = native_history()
    native.price_clocks = np.array([20, 21, 5, 0, 0, 0, 12, 10, 50], dtype=np.int64)
    native.issues = [["UnavailableFx(0)"], ["StaleFx(0)", "UnavailableMark(1)"]]
    native.nav[0] = np.nan
    native.valid[0] = False
    native.account_nav[0] = np.nan
    native.account_valid[0] = False
    history = FinancialObservationHistory.from_native(native)
    assert history.buffers["price_offsets"].tolist() == [0, 1, 3]
    assert history.buffers["price_keys"].tolist() == [[0, 0], [0, 0], [1, 1]]
    assert history.buffers["price_clocks"].tolist() == [[20, 21, 5], [0, 0, 0], [12, 10, 50]]
    assert history.issues == (("UnavailableFx(0)",), ("StaleFx(0)", "UnavailableMark(1)"))
    native.price_clocks[:] = 99
    native.price_revisions[:] = 99
    native.price_values[:] = 99
    assert history.buffers["price_clocks"][0].tolist() == [20, 21, 5]
    assert history.buffers["price_revisions"][2] == (1 << 63) + 9
    assert history.buffers["price_values"].tolist() == [1.0, 1.0, 110.0]


def test_from_native_does_not_invent_witnesses_for_missing_prices():
    native = native_history()
    native.price_offsets = np.zeros(3, dtype=np.int64)
    native.price_keys = np.empty(0, dtype=np.uint32)
    native.price_clocks = np.empty(0, dtype=np.int64)
    native.price_revisions = np.empty(0, dtype=np.uint64)
    native.price_values = np.empty(0, dtype=np.float64)
    history = FinancialObservationHistory.from_native(native)
    assert history.buffers["price_offsets"].tolist() == [0, 0, 0]
    assert history.buffers["price_keys"].shape == (0, 2)
    assert history.buffers["price_clocks"].shape == (0, 3)
    assert history.buffers["price_values"].size == 0
    assert history.issues == ((), ("MissingMark(0)",))
