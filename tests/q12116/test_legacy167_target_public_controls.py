"""Cold target/public controls only; execution recipes are inspected as ASTs."""
import ast
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field, fields
from fractions import Fraction
import hashlib
from pathlib import Path
from types import MappingProxyType, SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from tools.q121_runtime import legacy167_target_public_controls as controls
from tools.q121_runtime import legacy167_target_public_worker as worker
from tests.q12116.carry_imports import carry_imports, carry_import_scope as carry_import_scope

ROOT = Path(__file__).resolve().parents[2]
CONTROL_SOURCE = ROOT / "tools/q121_runtime/legacy167_target_public_controls.py"
WORKER_SOURCE = ROOT / "tools/q121_runtime/legacy167_target_public_worker.py"
PUBLIC_CAP = 2 * 1024**2
COUNTERS = ("account_starts", "entered_scoring_bars", "scored_bars",
    "opening_baseline_observations", "commands", "fills")
FRONTIERS = ("last_entered_bar", "last_completed_bar")

# Use the established source-only namespace, never the public/native facade.
with carry_imports():
    from quantbt.optimization import legacy_work_capture as legacy
    from quantbt.optimization.work_capture import capture_actual_work
    from tools.q121_runtime import carry167_public_projection as projection
    from tools.q121_runtime import carry167_score_supplement as supplement


def independent_expected(*, active=True, shared=False):
    prices = tuple(map(Fraction, (100, 110, 90, 100)))
    positions = (0, 1, -1, 0) if active else (0, 0, 0, 0)
    changes = (positions[0],) + tuple(b - a for a, b in zip(positions, positions[1:]))
    trades = tuple(change * price * 10 for change, price in zip(changes, prices, strict=True))
    fees = tuple(abs(trade) * Fraction(1, 100) for trade in trades)
    cash = [Fraction(1000) - sum(trades[:i + 1]) - sum(fees[:i + 1]) for i in range(4)]
    equity = [amount + position * price * 10 for amount, position, price in zip(cash, positions, prices, strict=True)]
    return dict(equity=list(map(float, equity)), fees=list(map(float, fees)),
        positions=list(positions),
        final_equity=float(equity[-1]), total_fee=float(sum(fees)), total_funding=0.,
        turnover=float(sum(map(abs, trades))), commands=3 if active else 0,
        fills=(4 if shared else 3) if active else 0, account_starts=1,
        scored_bars=4, entered_scoring_bars=4, opening_baseline_observations=1)


def test_fixture_is_exact_four_daily_one_symbol_ohlc_and_detached_arrays():
    inputs = controls.fixture()
    assert set(inputs) == {"timestamps_ns", "opens", "highs", "lows", "closes", "volumes",
        "funding", "funding_mask", "symbols", "targets", "initial_capital", "multiplier",
        "leverage", "fee_rate", "maintenance_ratio"}
    np.testing.assert_array_equal(inputs["timestamps_ns"], np.array([
        1704067200000000000, 1704153600000000000,
        1704240000000000000, 1704326400000000000], dtype=np.int64))
    assert inputs["timestamps_ns"].dtype == np.dtype("int64")
    for name in ("opens", "highs", "lows", "closes"):
        array = inputs[name]
        assert array.shape == (4, 1) and array.dtype == np.dtype("float64")
        np.testing.assert_array_equal(array, [[100.], [110.], [90.], [100.]])
        for other in ("opens", "highs", "lows", "closes"):
            if name != other:
                assert not np.shares_memory(array, inputs[other])
    for name in ("volumes", "funding"):
        assert inputs[name].shape == (4, 1) and inputs[name].dtype == np.dtype("float64")
        assert not inputs[name].any()
    assert inputs["funding_mask"].shape == (4,) and inputs["funding_mask"].dtype == np.dtype("bool")
    assert not inputs["funding_mask"].any()
    assert inputs["targets"].shape == (4, 1) and inputs["targets"].dtype == np.dtype("float64")
    np.testing.assert_array_equal(inputs["targets"], [[0.], [1.], [-1.], [0.]])
    assert inputs["symbols"] == ["CONTROL"]
    assert {name: inputs[name] for name in ("initial_capital", "multiplier", "leverage",
        "fee_rate", "maintenance_ratio")} == dict(initial_capital=1000., multiplier=10.,
            leverage=10., fee_rate=.01, maintenance_ratio=.005)
    second = controls.fixture()
    for name, value in inputs.items():
        if isinstance(value, np.ndarray):
            assert not np.shares_memory(value, second[name])
    inputs["closes"][0, 0] = -1
    inputs["targets"][1, 0] = 99
    inputs["symbols"].append("changed")
    assert second["closes"][0, 0] == 100 and second["targets"][1, 0] == 1
    assert second["symbols"] == ["CONTROL"]


@pytest.mark.parametrize("active", [True, False])
@pytest.mark.parametrize("shared", [False, True])
def test_fraction_oracle_has_exact_economics_and_route_specific_fill_population(active, shared):
    expected = independent_expected(active=active, shared=shared)
    assert controls.oracle(active=active, shared=shared) == expected
    if active:
        assert expected["equity"] == [1000., 989., 771., 661.]
        assert expected["fees"] == [0., 11., 18., 10.]
        assert expected["total_fee"] == 39. and expected["turnover"] == 3900.
    else:
        assert expected["equity"] == [1000.] * 4 and expected["positions"] == [0] * 4
        assert expected["fees"] == [0.] * 4 and expected["fills"] == expected["commands"] == 0


def native_owner(*, active=True, shared=False, arrays=True):
    expected = independent_expected(active=active, shared=shared)
    result = NS(final_equity=expected["final_equity"], total_fee=expected["total_fee"],
        total_funding=0., total_turnover=expected["turnover"], fill_count=expected["fills"])
    if arrays:
        result.equity = np.array(expected["equity"])
        result.fees = np.array(expected["fees"])
        result.positions = np.array(expected["positions"], dtype=np.float64).reshape(4, 1)
    return result


@pytest.mark.parametrize("active,shared", [(True, False), (True, True), (False, False)])
@pytest.mark.parametrize("arrays", [False, True])
def test_check_native_accepts_only_authored_summary_or_full_array_owner(active, shared, arrays):
    owner = native_owner(active=active, shared=shared, arrays=arrays)
    before = deepcopy(owner)
    wanted = independent_expected(active=active, shared=shared)
    assert controls.check_native(owner, wanted) is None
    assert worker.same_tree(owner, before)
    assert wanted == independent_expected(active=active, shared=shared)


@pytest.mark.parametrize("name,value", [("final_equity", 662.), ("total_fee", 38.),
    ("total_funding", 1.), ("total_turnover", 3901.), ("fill_count", 4),
    ("final_equity", float("nan")), ("total_fee", float("inf"))])
def test_check_native_rejects_wrong_scalar_accounting(name, value):
    owner = native_owner()
    setattr(owner, name, value)
    with pytest.raises(ValueError):
        controls.check_native(owner, independent_expected())


@pytest.mark.parametrize("name", ["equity", "fees", "positions"])
@pytest.mark.parametrize("mutation", ["value", "shape"])
def test_check_native_rejects_wrong_full_accounting_arrays(name, mutation):
    owner = native_owner()
    if mutation == "value":
        getattr(owner, name).flat[1] += 1
    else:
        setattr(owner, name, getattr(owner, name)[:3])
    with pytest.raises(AssertionError):
        controls.check_native(owner, independent_expected())


def literal_matrix():
    return dict(candidate_id=np.array([10, 20, 30], dtype=np.int64),
        final_equity=np.array([661., 1000., 661.]), total_fee=np.array([39., 0., 39.]),
        total_funding=np.zeros(3), turnover=np.array([3900., 0., 3900.]),
        fill_count=np.array([4, 0, 3], dtype=np.int64), status=np.zeros(3, dtype=np.int64))


def test_same_pass_matrix_checks_all_three_economics_before_and_after_declared_roundtrip(tmp_path):
    payload = literal_matrix()
    before = deepcopy(payload)
    assert controls.check_matrix(payload) is None
    reference, decoded = controls.save_declared(tmp_path / "native-matrix.json", payload)
    assert controls.check_matrix(decoded) is None
    assert reference["bytes"] <= PUBLIC_CAP
    assert worker.same_tree(payload, before) and worker.same_tree(payload, decoded)
    for i, candidate in enumerate((10, 20, 30)):
        expected = independent_expected(active=candidate != 20, shared=candidate == 10)
        for name in ("final_equity", "total_fee", "total_funding", "turnover"):
            assert decoded[name][i] == expected[name]
        assert decoded["fill_count"][i] == expected["fills"]


@pytest.mark.parametrize("ordinal", [0, 1, 2])
@pytest.mark.parametrize("name", ["candidate_id", "final_equity", "total_fee", "total_funding",
    "turnover", "fill_count", "status"])
def test_same_pass_matrix_rejects_each_wrong_row_economics_or_identity(ordinal, name):
    payload = literal_matrix()
    payload[name][ordinal] += 1
    with pytest.raises(ValueError):
        controls.check_matrix(payload)


def literal_work(*, prepared=False):
    direct = NS(route="DIRECT_TARGET", candidate_id=30, output_ordinal=2 if prepared else 0,
        account_starts=1, entered_scoring_bars=4, scored_bars=4, opening_baseline_observations=1,
        commands=3, fills=3, last_entered_bar=3, last_completed_bar=3, unavailable_reason=None)
    rows = [direct]
    if prepared:
        rows.append(NS(route="SHARED_PORTFOLIO_TARGET", candidate_id=10, output_ordinal=0,
            account_starts=1, entered_scoring_bars=4, scored_bars=4, opening_baseline_observations=1,
            commands=3, fills=4, last_entered_bar=3, last_completed_bar=3, unavailable_reason=None))
        rows.append(NS(route="STATIC_COMMAND", candidate_id=20, output_ordinal=1,
            **{name: None for name in COUNTERS + FRONTIERS}, unavailable_reason="UNQUALIFIED_OWNER"))
    batch = NS(call_status="COMPLETE", capture_status="INCOMPLETE" if prepared else "COMPLETE",
        capture_complete=not prepared, expected_rows=3 if prepared else 1, rows=tuple(rows))
    return NS(records=(NS(execution_crossings=1, closed=True, native_work=batch),))


@pytest.mark.parametrize("prepared", [False, True])
def test_check_work_literal_four_steps_opening_baseline_and_unknown_not_zero(prepared):
    work = literal_work(prepared=prepared)
    before = deepcopy(work)
    assert controls.check_work(work, prepared=prepared) == dict(known_account_starts=2 if prepared else 1,
        unqualified_rows=1 if prepared else 0, work_capture_status="INCOMPLETE" if prepared else "COMPLETE")
    assert worker.same_tree(work, before)
    if prepared:
        assert [row.output_ordinal for row in work.records[0].native_work.rows] == [2, 0, 1]
        assert all(getattr(work.records[0].native_work.rows[2], name) is None for name in COUNTERS + FRONTIERS)


@pytest.mark.parametrize("ordinal", [0, 1])
@pytest.mark.parametrize("name", COUNTERS + FRONTIERS)
def test_check_work_rejects_each_wrong_known_counter_and_frontier(ordinal, name):
    work = literal_work(prepared=True)
    row = work.records[0].native_work.rows[ordinal]
    setattr(row, name, getattr(row, name) + 1)
    with pytest.raises(ValueError, match="counter|frontier"):
        controls.check_work(work, prepared=True)


def test_shared_reversal_is_four_fills_not_direct_three_but_still_three_commands():
    work = literal_work(prepared=True)
    direct, shared, _unknown = work.records[0].native_work.rows
    assert direct.commands == shared.commands == 3 and (direct.fills, shared.fills) == (3, 4)
    assert controls.oracle(shared=True)["fills"] == 4
    controls.check_work(work, prepared=True)
    shared.fills = 3
    with pytest.raises(ValueError, match="counter fills"):
        controls.check_work(work, prepared=True)
    shared.fills, direct.fills = 4, 4
    with pytest.raises(ValueError, match="counter fills"):
        controls.check_work(work, prepared=True)


@pytest.mark.parametrize("ordinal", [0, 1, 2])
@pytest.mark.parametrize("name", ["candidate_id", "output_ordinal"])
def test_check_work_rejects_forged_physical_output_mapping(ordinal, name):
    work = literal_work(prepared=True)
    row = work.records[0].native_work.rows[ordinal]
    setattr(row, name, getattr(row, name) + 1)
    with pytest.raises(ValueError, match="ordinals|identity"):
        controls.check_work(work, prepared=True)


@pytest.mark.parametrize("name", COUNTERS + FRONTIERS + ("unavailable_reason",))
def test_check_work_rejects_unqualified_owner_promoted_to_observed_zero(name):
    work = literal_work(prepared=True)
    setattr(work.records[0].native_work.rows[2], name, "COMPLETE" if name == "unavailable_reason" else 0)
    with pytest.raises(ValueError):
        controls.check_work(work, prepared=True)


@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("mutation", ["no-record", "two-records", "crossings", "open", "no-work",
    "call-status", "capture-complete", "capture-status", "expected-rows", "no-rows", "extra-row"])
def test_check_work_rejects_incomplete_bridge_or_batch(prepared, mutation):
    work = literal_work(prepared=prepared)
    record = work.records[0]
    batch = record.native_work
    if mutation == "no-record": work.records = ()
    elif mutation == "two-records": work.records = (record, deepcopy(record))
    elif mutation == "crossings": record.execution_crossings = 2
    elif mutation == "open": record.closed = False
    elif mutation == "no-work": record.native_work = None
    elif mutation == "call-status": batch.call_status = "FAILED"
    elif mutation == "capture-complete": batch.capture_complete = prepared
    elif mutation == "capture-status": batch.capture_status = "COMPLETE" if prepared else "INCOMPLETE"
    elif mutation == "expected-rows": batch.expected_rows += 1
    elif mutation == "no-rows": batch.rows = ()
    elif mutation == "extra-row": batch.rows += (deepcopy(batch.rows[0]),)
    with pytest.raises(ValueError):
        controls.check_work(work, prepared=prepared)


class FakeDelegate:
    def __init__(self, output=None, error=None):
        self.output, self.error, self.calls = output, error, []

    def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.error is not None:
            raise self.error
        return self.output


def cold_observer_capture():
    return capture_actual_work(run_id="cold-original-output-observer", producer_revision="a" * 64,
        lineage=True, legacy=True)


def observer_identity():
    return legacy.direct_identity(NS(signature="b" * 64))


def test_original_output_observer_delegates_once_keeps_identity_and_restores_on_success():
    original = legacy._Invocation.call
    result, argument, option = object(), object(), object()
    delegate = FakeDelegate(output=result)
    with controls.retain_original_outputs() as owners:
        assert owners == [] and legacy._Invocation.call is not original
        with cold_observer_capture() as capture:
            with legacy.legacy_invocation(observer_identity) as handle:
                returned = handle.call(delegate, argument, option=option)
                assert returned is result and len(owners) == 1 and owners[0] is result
                assert delegate.calls == [((argument,), {"option": option})]
                with pytest.raises(RuntimeError, match="retry"):
                    handle.call(delegate, argument, option=option)
                assert len(owners) == len(delegate.calls) == 1
        row = capture.legacy_snapshot().records[0]
        assert row.closed and row.execution_crossings == 1 and row.execution_outcome == "COMPLETE"
        assert row.native_work is None
    assert legacy._Invocation.call is original and len(owners) == 1 and owners[0] is result


@pytest.mark.parametrize("failure_type", [ValueError, KeyboardInterrupt])
def test_original_output_observer_preserves_delegate_exception_identity_and_restores(failure_type):
    original = legacy._Invocation.call
    failure = failure_type("registered cold delegate failure")
    argument = object()
    delegate = FakeDelegate(error=failure)
    with pytest.raises(failure_type) as caught:
        with controls.retain_original_outputs() as owners:
            with cold_observer_capture() as capture:
                with legacy.legacy_invocation(observer_identity) as handle:
                    handle.call(delegate, argument)
    assert caught.value is failure and legacy._Invocation.call is original
    assert owners == [] and delegate.calls == [((argument,), {})]
    row = capture.legacy_snapshot().records[0]
    assert row.closed and row.execution_crossings == 1
    assert row.execution_outcome == ("FAILED" if issubclass(failure_type, Exception) else "CANCELLED")
    assert row.execution_exception_type == failure_type.__module__ + "." + failure_type.__qualname__
    assert not hasattr(failure, "quantbt_native_output_owner")


@pytest.mark.parametrize("stage", ["read", "adaptation"])
def test_original_output_is_retained_before_later_failure_without_replay(stage):
    original = legacy._Invocation.call
    result = object()
    failure = RuntimeError("registered cold " + stage + " failure")
    delegate = FakeDelegate(output=result)
    with pytest.raises(RuntimeError) as caught:
        with controls.retain_original_outputs() as owners:
            with cold_observer_capture() as capture:
                with legacy.legacy_invocation(observer_identity) as handle:
                    returned = handle.call(delegate)
                    assert returned is result and len(owners) == 1 and owners[0] is result
                    assert len(delegate.calls) == 1
                    raise failure
    assert caught.value is failure and failure.quantbt_native_output_owner is result
    assert legacy._Invocation.call is original and len(owners) == 1 and owners[0] is result
    assert len(delegate.calls) == 1
    row = capture.legacy_snapshot().records[0]
    assert row.closed and row.execution_crossings == 1 and row.execution_outcome == "COMPLETE"
    assert row.execution_exception_type is None and row.post_execution_exception_type == "builtins.RuntimeError"


def test_nested_original_output_observers_restore_the_immediate_outer_wrapper():
    original = legacy._Invocation.call
    first, second = object(), object()
    with cold_observer_capture():
        with controls.retain_original_outputs() as outer:
            outer_call = legacy._Invocation.call
            with controls.retain_original_outputs() as inner:
                delegate = FakeDelegate(output=first)
                with legacy.legacy_invocation(observer_identity) as handle:
                    assert handle.call(delegate) is first
                assert len(delegate.calls) == len(outer) == len(inner) == 1
                assert outer[0] is inner[0] is first
            assert legacy._Invocation.call is outer_call
            delegate = FakeDelegate(output=second)
            with legacy.legacy_invocation(observer_identity) as handle:
                assert handle.call(delegate) is second
            assert len(delegate.calls) == 1 and len(outer) == 2 and outer[1] is second
            assert len(inner) == 1 and inner[0] is first
        assert legacy._Invocation.call is original


@dataclass(slots=True)
class DeclaredPublic:
    frame: pd.DataFrame
    values: np.ndarray
    metadata: Mapping
    schema_version: int = field(init=False, default=1)

    @property
    def native(self):
        raise AssertionError("undeclared native property must not be read")


def public_sample():
    index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC", name="bar")
    frame = pd.DataFrame({"equity": [1000., 989., 771., 661.],
        "nullable": pd.array([0, 1, pd.NA, 0], dtype="Int64"),
        "status": pd.Categorical(["flat", "long", "short", "flat"],
            categories=["flat", "long", "short"], ordered=True)}, index=index)
    frame.columns.name = "measure"
    frame.attrs = dict(source=("synthetic", None), complete=True)
    frame.flags.allows_duplicate_labels = False
    values = np.array([0x7ff8000000000042, 0x8000000000000000, 0, 0x3ff0000000000000],
        dtype=">u8").view(">f8").reshape(2, 2)
    metadata = MappingProxyType({"by_candidate": MappingProxyType({10: ("shared", 4), "10": ["direct", 3]}),
        "object_array": np.array([[None, "reason"], [np.int16(7), -0.0]], dtype=object),
        "sliced": np.arange(12, dtype="<i4")[::-2], "empty": np.empty((2, 0, 3)),
        "raw": b"\x00\xff", "unknown": None, "scalar": np.float32(-0.0), "dtype": np.dtype(">f8")})
    return DeclaredPublic(frame, values, metadata)


def test_save_declared_full_existing_projection_codec_roundtrip_and_input_immutability(tmp_path):
    value = public_sample()
    original_frame = value.frame.copy(deep=True)
    original_values = value.values.copy()
    original_shape, original_strides = value.values.shape, value.values.strides
    projected = projection.public_value(value)
    before = supplement.encode(projected, max_bytes=PUBLIC_CAP)
    path = tmp_path / "declared" / "public.json"
    reference, decoded = controls.save_declared(path, value)
    raw = path.read_bytes()
    assert reference == dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    assert 0 < len(raw) <= PUBLIC_CAP and raw == before
    assert worker.same_tree(projected, decoded)
    assert worker.same_tree(supplement.decode(raw, max_bytes=PUBLIC_CAP), decoded)
    assert supplement.encode(decoded, max_bytes=PUBLIC_CAP) == raw
    assert set(decoded) == {"kind", "fields"}
    assert decoded["kind"] == __name__ + ".DeclaredPublic"
    retained = decoded["fields"]
    assert set(retained) == {item.name for item in fields(value)}
    assert retained["schema_version"] == 1
    frame = retained["frame"]
    assert set(frame) == {"kind", "index", "columns", "data", "attrs", "allows_duplicate_labels"}
    assert frame["kind"] == "pandas.DataFrame" and frame["allows_duplicate_labels"] is False
    assert frame["attrs"] == value.frame.attrs
    assert frame["columns"]["name"] == "measure" and frame["columns"]["values"] == ("equity", "nullable", "status")
    assert frame["index"]["name"] == "bar" and frame["index"]["dtype"]["timezone"] == "UTC"
    assert frame["index"]["frequency"] == value.frame.index.freqstr
    np.testing.assert_array_equal(frame["index"]["nanoseconds"], value.frame.index.as_unit("ns").asi8)
    assert frame["data"][1]["dtype"]["text"] == "Int64"
    assert frame["data"][1]["values"][2] == dict(kind="pandas_null", value="NA")
    assert frame["data"][2]["dtype"]["ordered"] is True
    assert retained["metadata"]["by_candidate"] == dict(kind="typed_mapping",
        items=((10, ("shared", 4)), ("10", ["direct", 3])))
    assert retained["metadata"]["object_array"]["kind"] == "numpy.object_array"
    assert retained["metadata"]["object_array"]["shape"] == (2, 2)
    for array in (retained["values"], retained["metadata"]["sliced"], retained["metadata"]["empty"]):
        assert not array.flags.writeable
        with pytest.raises(ValueError): array.setflags(write=True)
    assert not np.shares_memory(value.values, retained["values"])
    pd.testing.assert_frame_equal(value.frame, original_frame, check_exact=True, check_flags=True)
    assert value.frame.attrs == original_frame.attrs
    assert value.values.tobytes() == original_values.tobytes() and value.values.flags.writeable
    assert (value.values.shape, value.values.strides) == (original_shape, original_strides)
    assert supplement.encode(projection.public_value(value), max_bytes=PUBLIC_CAP) == before
    value.values.view(">u8")[:] = 0
    value.frame.iloc[0, 0] = -1.
    assert path.read_bytes() == raw and supplement.encode(decoded, max_bytes=PUBLIC_CAP) == raw


def test_save_declared_fixture_mapping_retains_every_field_without_mutating_inputs(tmp_path):
    value = controls.fixture()
    before = deepcopy(value)
    reference, decoded = controls.save_declared(tmp_path / "inputs.json", MappingProxyType(value))
    assert worker.same_tree(value, before) and worker.same_tree(value, decoded)
    assert set(decoded) == set(value) and reference["bytes"] <= PUBLIC_CAP


@pytest.mark.parametrize("kind", ["decoded-array", "encoded-array", "text"])
def test_save_declared_enforces_two_mib_before_publication_without_truncating_input(tmp_path, kind):
    if kind == "text": value = {"large": "x" * (PUBLIC_CAP // 6 + 1)}
    else: value = {"large": np.zeros(PUBLIC_CAP + 1 if kind == "decoded-array" else PUBLIC_CAP * 3 // 4, dtype=np.uint8)}
    before = value["large"].copy() if isinstance(value["large"], np.ndarray) else value["large"]
    path = tmp_path / "over-cap" / "public.json"
    with pytest.raises(ValueError, match="byte budget"):
        controls.save_declared(path, value)
    assert not path.exists() and not path.parent.exists()
    if isinstance(before, np.ndarray):
        assert value["large"].tobytes() == before.tobytes() and value["large"].flags.writeable
    else: assert value["large"] == before


def test_save_declared_rejects_unsupported_values_without_repr_or_partial_output(tmp_path):
    class Unsupported:
        def __repr__(self): raise AssertionError("repr is not an output codec")
    value = {"unsupported": Unsupported()}
    path = tmp_path / "unsupported.json"
    with pytest.raises(ValueError, match="unsupported declared value"):
        controls.save_declared(path, value)
    assert not path.exists() and isinstance(value["unsupported"], Unsupported)


def test_save_declared_is_create_only_and_preserves_original_on_readback_failure(tmp_path, monkeypatch):
    path = tmp_path / "public.json"
    controls.save_declared(path, {"original": [1, None]})
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        controls.save_declared(path, {"replacement": 2})
    assert path.read_bytes() == original
    failed_path = tmp_path / "failed-readback.json"
    failure = ValueError("registered cold readback failure")
    def fail_decode(raw, *, max_bytes):
        assert failed_path.read_bytes() == raw and max_bytes == PUBLIC_CAP
        raise failure
    monkeypatch.setattr(supplement, "decode", fail_decode)
    with pytest.raises(ValueError) as caught:
        controls.save_declared(failed_path, {"original": [1, None]})
    assert caught.value is failure and failed_path.read_bytes() == original


def parity_tree():
    return NS(equity=np.array([1000., 989., 771., 661.]),
        audit={"bits": np.array([0x7ff8000000000042, 0x8000000000000000], dtype="<u8").view("<f8"),
            "nested": [NS(values=np.arange(6, dtype=">i4").reshape(2, 3)), (None, True, -0.0)]},
        fees=np.array([0., 11., 18., 10.]), scalar_nan=float("nan"), final_equity=661.)


def test_same_tree_checks_all_nested_fields_and_exact_nan_signed_zero_bits():
    value = parity_tree()
    assert worker.same_tree(value, deepcopy(value)) and worker.same_tree(vars(value), deepcopy(value))
    assert worker.same_tree(float("nan"), float("nan"))
    assert worker.same_tree(-0.0, -0.0) and not worker.same_tree(-0.0, 0.0)
    left = np.array([0x7ff8000000000042], dtype="<u8").view("<f8")
    assert worker.same_tree(left, left.copy())
    assert not worker.same_tree(left, np.array([0x7ff8000000000043], dtype="<u8").view("<f8"))
    assert not worker.same_tree(left[0].item(), np.array([0x7ff8000000000043], dtype="<u8").view("<f8")[0].item())


@pytest.mark.parametrize("mutation", ["missing", "extra", "value", "dtype", "shape", "nan-bit",
    "zero-bit", "list-tuple", "bool-int", "scalar-type", "nested-field", "array-list"])
def test_same_tree_rejects_bad_fields_types_shapes_or_bits(mutation):
    left, right = parity_tree(), parity_tree()
    if mutation == "missing": del right.fees
    elif mutation == "extra": right.extra = None
    elif mutation == "value": right.equity[2] += 1
    elif mutation == "dtype": right.equity = right.equity.astype(">f8")
    elif mutation == "shape": right.equity = right.equity.reshape(2, 2)
    elif mutation == "nan-bit": right.audit["bits"].view("<u8")[0] += np.uint64(1)
    elif mutation == "zero-bit": right.audit["bits"].view("<u8")[1] = 0
    elif mutation == "list-tuple": right.audit["nested"] = tuple(right.audit["nested"])
    elif mutation == "bool-int": right.audit["nested"][1] = (None, 1, -0.0)
    elif mutation == "scalar-type": right.final_equity = 661
    elif mutation == "nested-field": right.audit["nested"][0].extra = "undeclared"
    elif mutation == "array-list": right.fees = right.fees.tolist()
    assert not worker.same_tree(left, right) and not worker.same_tree(right, left)


def source_function(path, name):
    tree = ast.parse(path.read_bytes())
    matches = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name]
    assert len(matches) == 1
    return matches[0]


def source_call(node, name):
    calls = [item for item in ast.walk(node) if isinstance(item, ast.Call) and ast.unparse(item.func) == name]
    assert len(calls) == 1
    return calls[0]


def assert_expression(actual, expected):
    assert ast.dump(actual, include_attributes=False) == ast.dump(ast.parse(expected, mode="eval").body, include_attributes=False)


def test_source_roster_and_request_recipes_are_fixed_without_building_requests():
    assert controls.CASES == ("direct-score", "direct-compact", "direct-audit", "direct-default",
        "prepared-cold", "prepared-columns", "public-unit", "public-adaptation-error")
    assert controls.SLOTS == {name: 3 if name.startswith("prepared-") else 1 for name in controls.CASES}
    assert sum(controls.SLOTS.values()) == 12
    build = source_function(CONTROL_SOURCE, "build_requests")
    template = source_call(build, "cache.prepare_template")
    keywords = {item.arg: item.value for item in template.keywords}
    assert set(keywords) == {"contract_sizes", "leverages", "fee_rates", "initial_capital",
        "maintenance_ratio", "slippage_rate", "use_funding", "event_contract_code"}
    for name, expected in {"contract_sizes": 'np.array([inputs["multiplier"]])',
        "leverages": 'np.array([inputs["leverage"]])', "fee_rates": 'np.array([inputs["fee_rate"]])',
        "initial_capital": 'inputs["initial_capital"]', "maintenance_ratio": 'inputs["maintenance_ratio"]',
        "slippage_rate": "0.", "use_funding": "False", "event_contract_code": "2"}.items():
        assert_expression(keywords[name], expected)
    direct = source_call(build, "cache.direct_target_request")
    assert {item.arg: ast.unparse(item.value) for item in direct.keywords} == {
        "targets": "inputs['targets']", "target_kind": "'units'", "output_profile": "profile"}
    prepared = source_function(CONTROL_SOURCE, "prepare_batch")
    runtime = source_call(prepared, "NativePreparedEvaluationRuntimeV1")
    assert {item.arg: ast.literal_eval(item.value) for item in runtime.keywords} == {"workers": 1}
    shared = source_call(prepared, "cache.shared_portfolio_target_request")
    assert {item.arg: ast.literal_eval(item.value) for item in shared.keywords if item.arg != "targets"} == {
        "target_kind": "units", "admission_policy": "reduce_first_then_increase", "output_profile": 0}
    specs = next(node.value for node in prepared.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "specs" for target in node.targets))
    assert_expression(specs, "((direct, NativePreparedWorkloadV1.TARGET_UNITS, 30, 1),"
        "(shared, NativePreparedWorkloadV1.PORTFOLIO_TARGET, 10, 3),"
        "(empty, NativePreparedWorkloadV1.STATIC_COMMAND, 20, 2))")
    binding = source_call(prepared, "runtime.bind_request")
    assert {item.arg: ast.literal_eval(item.value) for item in binding.keywords if item.arg in {"fold_id", "scenario_id"}} == {
        "fold_id": 2, "scenario_id": 0}
    empty = source_call(prepared, "cache.command_request")
    assert_expression(next(item.value for item in empty.keywords if item.arg == "command_ptr"), "np.zeros(5, dtype=np.int64)")


def test_public_endpoint_recipe_and_original_adapter_restoration_are_source_only():
    public = source_function(CONTROL_SOURCE, "public_endpoint")
    constructor = source_call(public, "core.QuantBTEndpoint")
    expected = dict(mode="'single_signal'", sizing="'unit'", backend="'native_vectorized'",
        target_runtime="'rust'", initial_capital="inputs['initial_capital']", leverage="inputs['leverage']",
        maintenance_ratio="inputs['maintenance_ratio']", contract_size="inputs['multiplier']",
        fee_rate="inputs['fee_rate']", alloc_per_trade="1000.0", slippage="0.0", use_funding="False")
    assert {item.arg: ast.unparse(item.value) for item in constructor.keywords} == expected
    assert_expression(source_call(public, "pd.to_datetime"), 'pd.to_datetime(inputs["timestamps_ns"], utc=True)')
    assert_expression(source_call(public, "pd.Series"), 'pd.Series(inputs["targets"][:, 0], index=index)')
    backtests = [node for node in ast.walk(public) if isinstance(node, ast.Call) and ast.unparse(node.func) == "endpoint.backtest"]
    assert len(backtests) == 2
    for call in backtests:
        assert_expression(call, 'endpoint.backtest(data=frame, signal=signal, symbols=inputs["symbols"])')
    fail = next(node for node in public.body if isinstance(node, ast.FunctionDef) and node.name == "fail")
    assert_expression(fail.body[0].exc, "RuntimeError(ADAPTER_ERROR)")
    scope = next(node for node in public.body if isinstance(node, ast.Try))
    assert len(scope.finalbody) == 1
    restore = scope.finalbody[0]
    assert isinstance(restore, ast.Assign) and ast.unparse(restore.value) == "original"
    assert ast.unparse(restore.targets[0]) == "NativeVectorizedBackend._rust_target_execution_metadata"
    assert not scope.handlers


def test_original_matrix_packet_completeness_and_cleanup_guards_are_source_only():
    persist = source_function(CONTROL_SOURCE, "persist_outputs")
    matrix = source_function(CONTROL_SOURCE, "save_matrix")
    assert_expression(source_call(persist, "save_matrix"), "save_matrix(out, native_owner)")
    assert_expression(source_call(matrix, "owner.as_dict"), "owner.as_dict()")
    matrix_save = [node for node in ast.walk(matrix) if isinstance(node, ast.Call)
        and ast.unparse(node.func) == "save_declared" and ast.unparse(node.args[0]) == "out / 'native-matrix.json'"]
    assert len(matrix_save) == 1
    completions = [node.value for node in ast.walk(persist) if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "complete" for target in node.targets)
        and isinstance(node.value, ast.BoolOp)]
    assert len(completions) == 1
    assert_expression(completions[0], 'manifest["complete_output"] and not packet.result.capture_errors')
    writes = [node for node in ast.walk(persist) if isinstance(node, ast.Call) and ast.unparse(node.func) == "q.save"
        and ast.unparse(node.args[0]) == "out / 'capture.json'"]
    assert len(writes) == 1 and writes[0].lineno < source_call(persist, "require").lineno
    execute = source_function(CONTROL_SOURCE, "execute")
    assert_expression(source_call(execute, "retain_original_outputs"), "retain_original_outputs()")
    matrix_branch = next(node for node in ast.walk(execute) if isinstance(node, ast.If)
        and any(isinstance(item, ast.Expr) and isinstance(item.value, ast.Call)
            and ast.unparse(item.value.func) == "check_matrix" for item in node.body))
    assert_expression(matrix_branch.test, 'name.startswith("prepared-")')
    assert_expression(source_call(matrix_branch, "check_matrix"), "check_matrix(saved)")
    cleanup = source_call(execute, "_finalize")
    assert_expression(cleanup, "_finalize(runtime.close, error if error is not None else secondary)")
    assert any(isinstance(node, ast.Try) and any(cleanup is item for statement in node.finalbody
        for item in ast.walk(statement)) for node in ast.walk(execute))


@pytest.mark.parametrize("getter_failed", [False, True])
def test_matrix_failure_retains_available_bytes_and_owner_without_getter_retry(monkeypatch, tmp_path, getter_failed):
    import json
    original, calls = RuntimeError("registered matrix custody failure"), []
    payload = literal_matrix()
    def getter():
        calls.append("getter")
        if getter_failed: raise original
        return payload
    owner = NS(as_dict=getter)
    def fail(*args, **kwargs): raise original
    monkeypatch.setattr(controls, "save_declared", fail)
    with pytest.raises(RuntimeError) as raised: controls.save_matrix(tmp_path, owner)
    assert raised.value is original and original.quantbt_native_output_owner is owner
    assert calls == ["getter"]
    receipt = json.loads((tmp_path / "capture-failure.json").read_bytes())
    assert receipt["status"] == "UNCERTIFIED_PREPARED_CAPTURE_FAILURE"
    assert receipt["raw_getter_returned"] is not getter_failed
    assert receipt["custody"]["native_account_pass"] is False
    diagnostic = json.loads((tmp_path / "matrix-failure/failure-diagnostic.json").read_bytes())
    assert diagnostic["output_complete"] is False
    assert receipt["custody"]["full_captured_root"] is not getter_failed
    if not getter_failed:
        assert (tmp_path / "matrix-failure/failure-arrays.npz").is_file()


def test_worker_metadata_guards_require_exact_schema_and_nonfinancial_surface_source_only():
    identity = source_function(WORKER_SOURCE, "identity")
    assert_expression(source_call(identity, "require").args[0],
        "type(native.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION) is int and "
        "native.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION == 1")
    surface = source_function(WORKER_SOURCE, "surface")
    classes = next(node.value for node in surface.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "classes" for target in node.targets))
    assert ast.literal_eval(classes) == ("NativeActualWorkCaptureCore", "NativeActualWorkBatchCore",
        "NativeTargetExecutionRequestCore", "NativeSharedPortfolioTargetRequestCore",
        "NativePreparedEvaluationRuntimeCore", "NativePreparedEvaluationBindingCore")
    metadata = source_call(surface, "dict")
    literals = {item.arg: ast.literal_eval(item.value) for item in metadata.keywords
        if item.arg in {"status", "native_accounts", "core_installed_wheel"}}
    assert literals == dict(status="PASS_EXACT_TARGET_NATIVE_SURFACE_NO_ACCOUNTS",
        native_accounts=0, core_installed_wheel=False)
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"execute", "execute_typed", "execute_score", "backtest"} for node in ast.walk(surface))
    reconciliation = source_function(WORKER_SOURCE, "reconcile")
    assert_expression(source_call(reconciliation, "same_tree"), "same_tree(enabled, disabled)")
    metadata = source_call(reconciliation, "dict")
    assert {item.arg: ast.literal_eval(item.value) for item in metadata.keywords
        if item.arg in {"whole_legacy_counter_qualified", "core_installed_wheel", "whole_phase_qualified"}} == dict(
            whole_legacy_counter_qualified=False, core_installed_wheel=False, whole_phase_qualified=False)
