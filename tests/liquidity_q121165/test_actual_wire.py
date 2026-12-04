"""Pure closed-layout/real packing witnesses; never a native/account certificate."""
from dataclasses import FrozenInstanceError, replace
import io
import json
from types import SimpleNamespace as NS
import zipfile

import numpy as np
import pytest

from tests.metrics.source_guard import committed_blob
from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture, SIGNED_ALIAS_ERROR, closed_exception
from tools.q121_runtime.limited165.wire_schema import (
    Layout, MaskLink, ROSTER_SHA256, WHEEL_SHA256, native_layout, roster, wire_bounds,
)


def mapping(**fields):
    return Layout("object", fields=tuple(sorted(fields.items())))


def plan(*, count=2, shape=None, dtype="<i8", masks=()):
    native = Layout("object", tagged=True, nullable=True, fields=(
        ("counts", Layout("array", dtype=dtype, shape=(count,) if shape is None else shape)),
        ("status", Layout("str", maximum=16)),))
    return CapturePlan(native, mapping(label=Layout("str", maximum=32)), masks=masks)


def result(*, count=2, dtype="int64"):
    return NS(native=NS(counts=np.arange(count, dtype=dtype), status="COMPLETE"),
              metadata={"label": "\u65e5\u672c\x00\""}, observation_history=None)


def seal(tmp_path, value=None, *, contract=None, **kwargs):
    value = result() if value is None else value
    contract = plan() if contract is None else contract
    root = tmp_path / "output"
    manifest = packets.write_packet(root, value, binding={"request_sha256": "a" * 64},
        provenance={"kind": "synthetic_test"}, capture_plan=contract, **kwargs)
    return root, manifest, packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])


def test_closed_actual_source_roster_is_complete_and_source_bound():
    data = roster()
    assert len(data["classes"]) == 6
    assert sum(len(c["getters"]) for c in data["classes"].values()) == 274
    assert sum(len(c["methods"]) for c in data["classes"].values()) == 1
    assert data["classes"]["FinancialReplayOutputCore"]["methods"] == ["risk_summary"]
    reviewed = "23278ab4517b1e06bac2e7590c0c694fe899ea53"
    archived = json.loads(committed_blob(
        reviewed, "tools/q121_runtime/limited165/actual_roster.json", ROSTER_SHA256,
    ))
    sources = list(data["sources"].items())
    assert len(sources) == 8
    assert sources == list(archived["sources"].items())
    for name, digest in sources:
        committed_blob(reviewed, name, digest)
    assert data["wheel_sha256"] == WHEEL_SHA256
    incomplete = native_layout("FinancialReplayOutputCore", {})
    assert wire_bounds(incomplete)["status"] == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("named,canonical", [
    ("bool", "|b1"), ("int8", "|i1"), ("uint8", "|u1"), ("uint32", "<u4"),
    ("uint64", "<u8"), ("int64", "<i8"), ("float64", "<f8"),
])
def test_named_dtype_normalizes_layout_identity_without_casting(named, canonical):
    from tools.q121_runtime.limited165.wire_schema import fingerprint
    node = Layout("array", dtype=named, shape=(2,))
    exact = Layout("array", dtype=canonical, shape=(2,))
    assert node == exact and node.dtype == canonical and fingerprint(node) == fingerprint(exact)
    contract, canonical_contract = plan(dtype=named), plan(dtype=canonical)
    assert contract.identity == canonical_contract.identity
    assert contract.preflight() == canonical_contract.preflight()
    raw = bytes([255] * (2 * np.dtype(canonical).itemsize))
    data = np.frombuffer(raw, dtype=canonical)
    before = (data.dtype, data.shape, data.strides, data.flags.writeable, data.tobytes())
    value = NS(native=NS(counts=data, status="COMPLETE"), metadata={"label": "same"}, observation_history=None)
    capture = ClosedCapture(contract, proof_kind="synthetic_test")
    _, arrays, complete = capture.capture(value)
    actual = next(iter(arrays.values()))
    assert complete and actual.dtype.str == canonical and actual.tobytes() == raw
    assert (data.dtype, data.shape, data.strides, data.flags.writeable, data.tobytes()) == before
    assert not actual.flags.writeable and not np.shares_memory(data, actual)


@pytest.mark.parametrize("dtype", [
    ">u4", ">u8", ">i8", ">f8", "=i8", "i8", "int32", "float32", "object", "O", "S8", "U8",
    "datetime64[ns]", "complex128", "bool_", "<i1", None, 8, [], {"names": ["x"], "formats": ["i8"]},
    np.dtype("int64"), np.dtype([("x", "int64")]),
])
def test_dtype_boundary_rejects_unregistered_declarations(dtype):
    with pytest.raises(ValueError, match="primitive dtype"):
        Layout("array", dtype=dtype, shape=(2,))


@pytest.mark.parametrize("dtype", [">i8", "uint64", "float64", "object", [("x", "int64")]])
def test_named_layout_rejects_runtime_dtype_instead_of_casting(dtype):
    data = np.zeros(2, dtype=dtype)
    before = (data.dtype, data.shape, data.strides, data.flags.writeable, data.tobytes())
    value = NS(native=NS(counts=data, status="COMPLETE"), metadata={"label": "same"}, observation_history=None)
    with pytest.raises(ValueError, match="array dtype/upper shape"):
        ClosedCapture(plan(dtype="int64"), proof_kind="synthetic_test").capture(value)
    assert (data.dtype, data.shape, data.strides, data.flags.writeable, data.tobytes()) == before


def test_roster_still_rejects_wrong_primitive_even_when_named_dtype_is_valid():
    spec = roster()["classes"]["AlgorithmExecutionCore"]
    name = next(n for n, info in spec["getters"].items() if info["dtype"] == "uint64")
    with pytest.raises(ValueError, match="getter dtype"):
        native_layout("AlgorithmExecutionCore", {name: Layout("array", dtype="int64", shape=(0,))})


def full_fixture(class_name):
    spec = roster()["classes"][class_name]
    fields, values, calls = {}, {}, []
    for name, info in spec["getters"].items():
        if info["dtype"] is not None:
            fields[name] = Layout("array", dtype=info["dtype"], shape=(0,), nullable=info["optional"])
            values[name] = np.array([], dtype=info["dtype"])
        elif info["optional"]:
            fields[name], values[name] = Layout("null"), None
        elif info["rust_type"].startswith("Vec"):
            fields[name], values[name] = Layout("list", maximum=0, item=Layout("unknown")), []
        elif "str" in info["rust_type"]:
            fields[name], values[name] = Layout("str", maximum=32), "EMPTY_FIXTURE"
        elif info["rust_type"] == "bool":
            fields[name], values[name] = Layout("bool"), False
        elif info["rust_type"] == "f64":
            fields[name], values[name] = Layout("float"), 0.0
        else:
            fields[name], values[name] = Layout("int", maximum=64), 0
    for name in spec["methods"]:
        fields[name] = Layout("null")
        def method():
            calls.append("risk_summary")
            return None
        values[name] = method
    return CapturePlan(native_layout(class_name, fields), mapping()), values, calls


@pytest.mark.parametrize("class_name", sorted(roster()["classes"]))
def test_every_declared_getter_and_callable_is_visited_in_synthetic_objects(class_name):
    contract, values, calls = full_fixture(class_name)
    capture = ClosedCapture(contract, proof_kind="synthetic_test")
    tree, _, complete = capture.capture(NS(native=NS(**values), metadata={}, observation_history=None))
    assert complete and set(tree["native"]["$object"]) == set(values)
    assert calls == roster()["classes"][class_name]["methods"]
    assert not contract.preflight()["actual_source_certified"]


def test_signed_alias_failure_keeps_unsigned_data_without_claiming_complete(tmp_path):
    contract, values, _ = full_fixture("FinancialReplayOutputCore")
    fields = dict(contract.native.fields)
    fields["reservation_metadata"] = Layout("array", dtype="<i8", shape=(1,))
    fields["reservation_metadata_u64"] = Layout("array", dtype="<u8", shape=(1,))
    values["reservation_metadata_u64"] = np.array([2**63 + 7], dtype="uint64")
    class Fixture:
        def __dir__(self): return sorted(values)
        def __getattr__(self, name):
            if name == "reservation_metadata": raise ValueError(SIGNED_ALIAS_ERROR)
            return values[name]
    contract = replace(contract, native=native_layout("FinancialReplayOutputCore", fields))
    _, manifest, packet = seal(tmp_path, NS(native=Fixture(), metadata={}, observation_history=None), contract=contract)
    assert not manifest["complete_output"]
    assert packet.result.native.reservation_metadata == {"$capture_error": 0}
    assert packet.result.native.reservation_metadata_u64.tolist() == [2**63 + 7]
    assert packet.result.capture_errors == [dict(path="native.reservation_metadata", message=SIGNED_ALIAS_ERROR)]


def test_native_and_adapted_history_copies_are_both_budgeted(tmp_path):
    array = Layout("array", dtype="<f8", shape=(2,))
    native = Layout("object", tagged=True, fields=(("observation_history", array),))
    history = Layout("object", tagged=True, fields=(("buffers", mapping(nav=array)), ("header", mapping())))
    contract = CapturePlan(native, mapping(), history=history)
    shared = np.array([1.0, 2.0])
    value = NS(native=NS(observation_history=shared), metadata={}, observation_history=NS(buffers={"nav": shared}, header={}))
    _, manifest, packet = seal(tmp_path, value, contract=contract)
    assert len(manifest["arrays"]) == contract.preflight()["array_count"] == 2
    assert packet.result.observation_history.buffers["nav"].tolist() == [1.0, 2.0]


@pytest.mark.parametrize("value", [None, np.array([], dtype="int64")])
def test_nullable_array_retains_null_versus_present_empty(tmp_path, value):
    native = Layout("object", tagged=True, fields=(("detail", Layout("array", dtype="<i8", shape=(0,), nullable=True)),))
    _, manifest, packet = seal(tmp_path, NS(native=NS(detail=value), metadata={}, observation_history=None),
                               contract=CapturePlan(native, mapping()))
    assert (packet.result.native.detail is None) == (value is None)
    assert len(manifest["arrays"]) == (0 if value is None else 1)


def test_explicit_wire_fit_is_not_actual_source_admission_or_caller_total():
    contract = plan()
    declared = contract.preflight()
    assert declared["status"] == "DECLARED_WIRE_DOMAIN_FITS" and not declared["actual_source_certified"]
    answer = packets.admit_output_bound(capture_plan=contract, array_bytes=0, array_count=0,
        archive_bytes=0, expanded_archive_bytes=0, encoded_bytes=0, header_bytes=0,
        complete_schema=True, reserved_bytes=packets.RESERVE_BYTES)
    assert answer["status"] == "HOLD_OUTPUT_BOUND" and not answer["actual_source_certified"]
    assert answer["declared_wire_domain"] == declared
    assert packets.admit_output_bound(capture_plan=plan(count=None))["status"] == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("count", [0, 1, 17, 8192])
def test_npz_gzip_pretty_json_are_below_independent_declared_bounds(tmp_path, count):
    value, contract = result(count=count), plan(count=count)
    root, manifest, packet = seal(tmp_path, value, contract=contract)
    limits = contract.preflight()
    assert manifest["complete_output"] and manifest["binding"]["closed_capture_sha256"] == contract.identity
    assert sum(ref["raw_bytes"] for ref in manifest["payloads"].values()) <= limits["archive_bytes"] + limits["header_bytes"]
    assert sum(ref["encoded_bytes"] for ref in manifest["payloads"].values()) <= limits["encoded_bytes"]
    assert packet.result.metadata == value.metadata
    np.testing.assert_array_equal(packet.result.native.counts, value.native.counts)
    assert not packet.result.native.counts.flags.writeable
    for ref in manifest["payloads"].values():
        assert (root / "blobs" / (ref["encoded_sha256"] + ".blob")).exists()
    with pytest.raises(ValueError):
        packet.result.native.counts.setflags(write=True)


def test_incompressible_fortran_and_alias_occurrences_are_not_deduplicated(tmp_path):
    data = np.random.default_rng(731).integers(0, 2**64, size=(17, 19), dtype="uint64")
    data = np.asfortranarray(data)
    node = Layout("array", dtype="<u8", shape=data.shape)
    native = Layout("object", tagged=True, fields=(("first", node), ("second", node)))
    contract = CapturePlan(native, mapping())
    _, manifest, packet = seal(tmp_path, NS(native=NS(first=data, second=data), metadata={}, observation_history=None), contract=contract)
    assert len(manifest["arrays"]) == 2 and contract.preflight()["array_count"] == 2
    assert packet.result.native.first.flags.f_contiguous
    assert not np.shares_memory(packet.result.native.first, packet.result.native.second)
    np.testing.assert_array_equal(packet.result.native.second, data)


@pytest.mark.parametrize("width", [1, 2, 3])
def test_flattened_row_validity_masks_do_not_invent_per_value_flags(tmp_path, width):
    native = Layout("object", tagged=True, fields=(
        ("values", Layout("array", dtype="<f8", shape=(2 * width,))),
        ("valid", Layout("array", dtype="|b1", shape=(2,)))))
    contract = CapturePlan(native, mapping(), masks=(MaskLink("native.values", "native.valid", width),))
    value = NS(native=NS(values=np.full(2 * width, np.nan), valid=np.array([False, True])), metadata={}, observation_history=None)
    _, _, packet = seal(tmp_path, value, contract=contract)
    assert packet.result.native.valid.tolist() == [False, True]
    assert np.isnan(packet.result.native.values).all()
    value.native.valid = np.array([True])
    with pytest.raises(ValueError, match="mask alignment"):
        ClosedCapture(contract, proof_kind="synthetic_test").capture(value)


@pytest.mark.parametrize("mode", ["unknown_field", "dtype", "shape", "null", "string", "scalar", "history"])
def test_unknown_or_out_of_domain_field_retains_intent_and_failure(tmp_path, mode):
    value = result()
    if mode == "unknown_field": value.native.new_getter = 1
    elif mode == "dtype": value.native.counts = value.native.counts.astype("float64")
    elif mode == "shape": value.native.counts = np.arange(3)
    elif mode == "null": value.native.status = None
    elif mode == "string": value.metadata["label"] = "x" * 33
    elif mode == "scalar": value.native.status = object()
    else: value.observation_history = NS(buffers={}, header={})
    with pytest.raises(ValueError): seal(tmp_path, value)
    root = tmp_path / "output"
    assert (root / packets.INTENT).exists() and (root / packets.FAILURE).exists()
    assert not (root / packets.MANIFEST).exists()
    assert store.json_object((root / packets.FAILURE).read_bytes())["future_admission"] == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("field", ["wheel_sha256", "native"])
def test_artifact_or_roster_substitution_rejected(field):
    with pytest.raises(ValueError):
        replace(plan(), **{field: "f" * 64 if field == "wheel_sha256" else Layout("object", class_name="FinancialReplayOutputCore")})
    with pytest.raises(FrozenInstanceError): plan().wheel_sha256 = "a" * 64
    with pytest.raises(ValueError): native_layout("FinancialReplayOutputCore", {"future": Layout("null")})


def test_mask_substitution_changes_identity():
    assert plan().identity != replace(plan(), masks=(MaskLink("native.counts", "native.mask"),)).identity


def test_capture_owns_immutable_bytes_not_mutable_caller_arrays():
    value = result()
    capture = ClosedCapture(plan(), proof_kind="synthetic_test")
    _, arrays, _ = capture.capture(value)
    value.native.counts[:] = 99
    assert arrays["native__a0000"].tolist() == [0, 1]
    with pytest.raises(ValueError): arrays["native__a0000"].setflags(write=True)


@pytest.mark.parametrize("count", [256, 257])
def test_array_limit_and_zero_sized_member_headers_are_not_free(count):
    node = Layout("array", dtype="<i8", shape=(0,))
    layout = Layout("object", fields=tuple((f"array{i}", node) for i in range(count)))
    bounds = wire_bounds(layout)
    assert bounds["array_count"] == count and bounds["expanded_npy_bytes"] > 0
    assert (bounds["status"] == "REJECT_OUTPUT_BOUND") == (count == 257)


@pytest.mark.parametrize("layout", [Layout("array", dtype="|u1", shape=(4 * 1024**2 + 1,)),
                                   Layout("str", maximum=256 * 1024),
                                   Layout("list", maximum=2**40, item=Layout("int", maximum=64))])
def test_oversized_domains_reject_without_allocating_them(layout):
    assert wire_bounds(layout)["status"] == "REJECT_OUTPUT_BOUND"


@pytest.mark.parametrize("name", ["failed_operation", "uncertain_operation"])
def test_committed_partial_and_marker_presence_survive_without_account_replay(tmp_path, name):
    native = result().native
    error = ValueError("Capacity; failed_operation=Some(7)")
    error.quantbt_financial_partial = native
    setattr(error, name, 7)
    contract = replace(plan(), metadata=replace(mapping(label=Layout("str", maximum=32)), nullable=True))
    root = tmp_path / "partial"
    manifest = packets.write_packet(root, None, binding={}, provenance={"kind": "synthetic_test"},
        exception=error, capture_plan=contract)
    packet = packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])
    assert manifest["complete_output"]  # Complete custody, NOT financial success.
    assert packet.result.exception["classification"] == "NATIVE_PARTIAL"
    assert packet.result.exception["attributes"][name] == dict(present=True, value=7)
    other = "failed_operation" if name == "uncertain_operation" else "uncertain_operation"
    assert packet.result.exception["attributes"][other] == dict(present=False, value=None)
    np.testing.assert_array_equal(packet.result.native.counts, native.counts)
    with pytest.raises(ValueError, match="failed/incomplete"):
        packets.validate_spot(packet, units=None, expected_orders=())


@pytest.mark.parametrize("error", [RuntimeError("user"), ValueError("not a native reason")])
def test_arbitrary_error_is_unregistered_not_a_fabricated_complete_packet(error):
    with pytest.raises(ValueError, match="unregistered"):
        closed_exception(error)


@pytest.mark.parametrize("mode", ["attributes", "cause", "marker"])
def test_unbounded_error_chain_or_attributes_are_not_silently_dropped(mode):
    error = ValueError("Capacity")
    if mode == "attributes": error.secret_or_future = "do not truncate"
    elif mode == "cause": error.__cause__ = RuntimeError("outside native schema")
    else: error.uncertain_operation = -1
    with pytest.raises(ValueError): closed_exception(error)


def test_post_return_publication_failure_keeps_blobs_intent_and_original_values(tmp_path, monkeypatch):
    publish = packets._publish
    def fail(root, name, raw):
        if name == packets.MANIFEST: raise OSError("injected writer error after capture")
        publish(root, name, raw)
    monkeypatch.setattr(packets, "_publish", fail)
    value = result()
    with pytest.raises(OSError): seal(tmp_path, value)
    assert value.native.counts.tolist() == [0, 1]
    root = tmp_path / "output"
    assert (root / packets.INTENT).exists() and (root / packets.FAILURE).exists()
    assert list((root / "blobs").glob("*.blob"))
    assert not (root / packets.MANIFEST).exists()


def test_no_caller_plan_fingerprint_override(tmp_path):
    with pytest.raises(ValueError, match="cannot substitute"):
        packets.write_packet(tmp_path / "output", result(),
            binding={"closed_capture_sha256": "0" * 64}, provenance={"kind": "synthetic_test"}, capture_plan=plan())


@pytest.mark.parametrize("depth", [9, 13])
def test_serialized_object_wrappers_are_bounded_before_success_publication(tmp_path, depth):
    node, value = Layout("str", maximum=1), "x"
    for _ in range(depth):
        node = Layout("object", tagged=True, fields=(("child", node),))
        value = NS(child=value)
    contract = CapturePlan(node, mapping())
    wrapped = NS(native=value, metadata={}, observation_history=None)
    if depth == 13:
        assert contract.preflight()["status"] == "REJECT_OUTPUT_BOUND"
        with pytest.raises(ValueError): seal(tmp_path, wrapped, contract=contract)
        assert not (tmp_path / "output" / packets.MANIFEST).exists()
    else:
        _, manifest, packet = seal(tmp_path, wrapped, contract=contract)
        assert manifest["complete_output"] and packet.result.native is not None


@pytest.mark.parametrize("mode", ["missing_path", "dtype", "count"])
def test_mask_declaration_preflight_never_waits_for_capture(mode):
    native = Layout("object", tagged=True, fields=(
        ("values", Layout("array", dtype="<f8", shape=(4,))),
        ("mask", Layout("array", dtype="<i8" if mode == "dtype" else "|b1", shape=(1 if mode == "count" else 2,)))))
    contract = CapturePlan(native, mapping(), masks=(MaskLink("native.values", "absent" if mode == "missing_path" else "native.mask", 2),))
    assert contract.preflight()["status"] == ("HOLD_OUTPUT_BOUND" if mode == "missing_path" else "REJECT_OUTPUT_BOUND")


def test_failure_after_manifest_link_is_not_a_successful_cold_packet(tmp_path, monkeypatch):
    publish = packets._publish
    def fail(root, name, raw):
        publish(root, name, raw)
        if name == packets.MANIFEST: raise OSError("injected fsync/return failure after manifest link")
    monkeypatch.setattr(packets, "_publish", fail)
    with pytest.raises(OSError): seal(tmp_path)
    root = tmp_path / "output"
    assert (root / packets.MANIFEST).exists() and (root / packets.FAILURE).exists()
    assert not (root / packets.COMMIT).exists()
    manifest_sha = store.digest((root / packets.MANIFEST).read_bytes())
    with pytest.raises(ValueError, match="writer failure"):
        packets.read_packet(root, manifest_sha256=manifest_sha)


@pytest.mark.parametrize("mode", ["missing", "wrong"])
def test_closed_commit_seal_is_required_and_caller_pinned(tmp_path, mode):
    root, manifest, _ = seal(tmp_path)
    commit = root / packets.COMMIT
    if mode == "missing": commit.unlink()
    else:
        data = store.json_object(commit.read_bytes()); data["manifest_sha256"] = "0" * 64
        replacement = root / "test-owned-wrong-commit.json"
        replacement.write_bytes(store.json_bytes(data))
        replacement.replace(commit)
    reason = "unsafe or missing payload" if mode == "missing" else "closed writer commit seal mismatch"
    with pytest.raises(ValueError, match=reason):
        packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])
