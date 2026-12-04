"""Authored reference/custody tests; no native execution or live scoring."""
from dataclasses import dataclass, field
from enum import Enum
import json
from pathlib import Path
from types import MappingProxyType, SimpleNamespace as NS
import weakref

import numpy as np
import pytest

from tools.q121_runtime.joint166_full_inputs import isolated_packages

isolated_packages(Path(__file__).resolve().parents[2])

from quantbt.core.research_audit import ColumnarResearchTableV1
from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_native_reference as ref
from tools.q121_runtime import carry167_packed_archive as packed
from tools.q121_runtime import carry167_score_supplement as codec
from tools.q121_runtime import carry167_study_archive as archive
from .test_carry167_study_archive import account, read, writer
from .test_joint166_archive import replace_file


BINDING = dict(account=0, native_manifest_sha256="a" * 64,
               native_binding_sha256="b" * 64)
DESCRIPTOR_KEYS = {"path", "dtype", "native_shape", "shape", "raw_bytes", "sha256"}


@pytest.fixture(autouse=True)
def bounded_fixture(tmp_path):
    yield
    assert sum(p.stat().st_size for p in tmp_path.rglob("*") if p.is_file()) < 8 * 1024**2


def sealed(value, dtype=None, shape=None):
    value = np.asarray(value, dtype=dtype)
    return np.frombuffer(value.tobytes(order="C"), dtype=value.dtype).reshape(
        value.shape if shape is None else shape)


def immutable(array):
    assert type(array) is np.ndarray
    owner = array
    while isinstance(owner, np.ndarray):
        assert not owner.flags.writeable
        with pytest.raises(ValueError):
            owner.setflags(write=True)
        owner = owner.base
    assert type(owner) is bytes


def same_cold(expected, actual):
    assert codec.encode(actual) == codec.encode(expected)
    if type(actual) is np.ndarray:
        assert actual.dtype.str == expected.dtype.str
        assert actual.shape == expected.shape
        assert actual.tobytes(order="C") == expected.tobytes(order="C")
        immutable(actual)
    elif type(actual) is dict:
        for key in actual:
            same_cold(expected[key], actual[key])
    elif type(actual) in (tuple, list):
        assert type(actual) is type(expected)
        for left, right in zip(expected, actual, strict=True):
            same_cold(left, right)


def sample():
    array = sealed([10, -20, 30, 40, 50, 60], ">i8", (2, 3))
    native = NS(z_last=array, a_flat=array.reshape(6),
                m_exact=MappingProxyType({"values": array}), unavailable=None)
    return array, native


def encoded_sample():
    array, native = sample()
    return ref.encode({"array": array}, native=native, binding=BINDING), native


def descriptor(raw):
    return codec.decode(raw)["value"]["array"][ref.MARKER]


def rewrite_archive(value, manifest, change):
    """Reseal the journal, so tests reach semantic binding/census validation."""
    previous = None
    for index in range(manifest["record_count"]):
        path = value.root / f"record-{index:06d}.json"
        row = json.loads(path.read_bytes())
        change(row)
        row["previous_sha256"] = previous
        raw = store.json_bytes(row)
        replace_file(path, raw)
        previous = store.digest(raw)
    result = {key: item for key, item in manifest.items() if key != "manifest_sha256"}
    result["head_sha256"] = previous
    raw = store.json_bytes(result)
    replace_file(value.root / "manifest.json", raw)
    result["manifest_sha256"] = store.digest(raw)
    replace_file(value.root / "COMMIT", store.json_bytes(dict(
        schema=result["schema"] + ".commit", manifest_sha256=result["manifest_sha256"])))
    return result


def test_public_schema_and_exact_descriptor_prefer_same_shape_before_sorted_path():
    raw, native = encoded_sample()
    assert ref.SCHEMA == "quantbt.q121167.native_reference_supplement.v1"
    assert ref.MARKER == "$carry167_native_array"
    envelope = codec.decode(raw)
    assert set(envelope) == {"schema", "binding", "value"}
    assert envelope["schema"] == ref.SCHEMA and envelope["binding"] == BINDING
    spec = descriptor(raw)
    assert set(spec) == DESCRIPTOR_KEYS
    assert spec == dict(path=["m_exact", "values"], dtype=">i8", native_shape=[2, 3],
                       shape=[2, 3], raw_bytes=48, sha256=store.digest(native.z_last.tobytes()))
    same_cold({"array": native.z_last}, ref.decode(raw, native=native, binding=BINDING))


def test_reshape_only_references_record_both_shapes_and_stable_native_path():
    array, native = sample()
    value = {"array": array.reshape(3, 2)}
    raw = ref.encode(value, native=native, binding=BINDING)
    assert descriptor(raw)["path"] == ["a_flat"]
    assert descriptor(raw)["native_shape"] == [6]
    assert descriptor(raw)["shape"] == [3, 2]
    same_cold(value, ref.decode(raw, native=native, binding=BINDING))
    reordered = NS(m_exact=native.m_exact, a_flat=native.a_flat, z_last=native.z_last,
                   unavailable=None)
    assert ref.encode(value, native=reordered, binding=BINDING) == raw


@pytest.mark.parametrize("container", [dict, MappingProxyType, NS, list, tuple])
def test_native_dictionary_namespace_mappingproxy_and_sequence_paths(container):
    array = sealed([7, 8], "<i8")
    if container in (list, tuple):
        native = container([array])
    elif container is NS:
        native = NS(values=array)
    else:
        native = container({"values": array})
    raw = ref.encode({"array": array}, native=native, binding=BINDING)
    assert descriptor(raw)["path"] == ([0] if container in (list, tuple) else ["values"])
    same_cold({"array": array}, ref.decode(raw, native=native, binding=BINDING))


def test_root_array_path_is_empty_and_rank_zero_is_not_an_empty_array():
    native = sealed(-0.0, "<f8")
    raw = ref.encode({"array": native}, native=native, binding=BINDING)
    assert descriptor(raw)["path"] == []
    assert descriptor(raw)["native_shape"] == descriptor(raw)["shape"] == []
    assert descriptor(raw)["raw_bytes"] == 8
    same_cold({"array": native}, ref.decode(raw, native=native, binding=BINDING))


@pytest.mark.parametrize("layout", ["fortran", "strided", "reversed", "big-endian", "nan-bits"])
def test_matching_is_c_order_dtype_and_bit_exact_for_sealed_layouts(layout):
    base = sealed(np.arange(12), ">i8", (3, 4))
    if layout == "fortran":
        native = base.T
        assert native.flags.f_contiguous
    elif layout == "strided":
        native = base[:, ::2]
    elif layout == "reversed":
        native = base[::-1, ::-1]
    elif layout == "nan-bits":
        native = sealed([0x7ff8000000000042, 0x8000000000000000], "<u8").view("<f8")
    else:
        native = base
    value = {"array": np.array(native, order="C", copy=True)}
    raw = ref.encode(value, native={"values": native}, binding=BINDING)
    assert descriptor(raw)["dtype"] == native.dtype.str
    assert descriptor(raw)["sha256"] == store.digest(native.tobytes(order="C"))
    same_cold(value, ref.decode(raw, native={"values": native}, binding=BINDING))


def test_numeric_equality_reinterpretation_slices_and_empty_arrays_stay_inline():
    bits = sealed([0x7ff8000000000001, 0x8000000000000000], "<u8")
    native = dict(bits=bits.view("<f8"), integers=sealed([1, 2, 3, 4], "<i8"),
                  empty=sealed([], ">i2", (0, 3)))
    value = dict(positive_zero=sealed([0x7ff8000000000001, 0], "<u8").view("<f8"),
                 other_nan=sealed([0x7ff8000000000002, 0x8000000000000000], "<u8").view("<f8"),
                 wrong_dtype=bits, other_endian=sealed([1, 2, 3, 4], ">i8"),
                 slice=sealed([1, 2], "<i8"), empty=native["empty"], unique=sealed([99], "<i8"))
    raw = ref.encode(value, native=native, binding=BINDING)
    transformed = codec.decode(raw)["value"]
    assert all(type(item) is np.ndarray for item in transformed.values())
    same_cold(value, ref.decode(raw, native=native, binding=BINDING))


class Status(str, Enum):
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(slots=True)
class AuthoredScore:
    samples: np.ndarray
    status: Status
    extras: object
    reason: str = "no reconstructed score"
    revision: int = field(init=False, default=7)

    @property
    def native(self):
        raise AssertionError("declared projection must not read getters")


def test_every_declared_field_scalar_dtype_container_and_unavailable_state_survives():
    array, native = sample()
    value = AuthoredScore(array, Status.UNAVAILABLE, MappingProxyType({
        "tuple": (None, -0.0, np.float32(-0.0), np.dtype(">i8")),
        "list": [b"\x00\xff", 2**127, {"missing": None, "label": "kept"}],
        "future": {"array": sealed([77], "<i2")}}))
    raw = ref.encode(value, native=native, binding=BINDING)
    cold = ref.decode(raw, native=native, binding=BINDING)
    same_cold(codec.declared(value), cold)
    assert cold["fields"]["revision"] == 7
    assert cold["fields"]["status"]["value"] == "UNAVAILABLE"
    assert ref.encode(cold, native=native, binding=BINDING) == raw


def test_declared_type_names_are_metadata_and_never_imported():
    @dataclass
    class ColdOnly:
        array: np.ndarray
    ColdOnly.__module__ = "not.an.importable.native.module"
    array, native = sample()
    raw = ref.encode(ColdOnly(array), native=native, binding=BINDING)
    cold = ref.decode(raw, native=native, binding=BINDING)
    assert type(cold) is dict
    assert cold["type"].startswith("not.an.importable.native.module.")
    same_cold(array, cold["fields"]["array"])


def test_repeated_references_have_independent_headers_and_cold_readbacks():
    array, native = sample()
    value = {"first": array, "second": array}
    raw = ref.encode(value, native=native, binding=BINDING)
    first = ref.decode(raw, native=native, binding=BINDING)
    second = ref.decode(raw, native=native, binding=BINDING)
    first["first"].shape = (6,)
    assert first["second"].shape == second["first"].shape == native.z_last.shape == (2, 3)
    same_cold(value, second)


def test_source_mutation_after_encode_cannot_change_references_or_inline_arrays():
    original, native = sample()
    source = np.array(original, copy=True)
    unique = np.array([17, 19], dtype="<i2")
    value = dict(array=source, unique=unique, reasons=["before"])
    expected = codec.declared(value)
    raw = ref.encode(value, native=native, binding=BINDING)
    source[:] = 0
    unique[:] = 0
    value["reasons"].append("after")
    same_cold(expected, ref.decode(raw, native=native, binding=BINDING))


@pytest.mark.parametrize("value", [object(), NS(score=1), {1, 2}, bytearray(b"mutable"),
    np.array([object()], dtype=object), {ref.MARKER: {}},
    {"nested": [{ref.MARKER: {"path": ["anything"]}}]},
    {ref.MARKER: None, "ordinary": 1}])
def test_unsupported_values_and_reserved_marker_collisions_fail_closed(value):
    _, native = sample()
    with pytest.raises((TypeError, ValueError)):
        ref.encode(value, native=native, binding=BINDING)


@pytest.mark.parametrize("owner", ["writeable", "owning-readonly", "writeable-base", "bytearray", "memoryview", "object"])
def test_native_array_requires_sealed_bytes_not_merely_readonly_flags(owner):
    array = np.arange(6, dtype="<i8")
    if owner == "owning-readonly":
        array.setflags(write=False)
    elif owner == "writeable-base":
        array = array.view()
        array.setflags(write=False)
    elif owner == "bytearray":
        array = np.frombuffer(bytearray(array.tobytes()), dtype="<i8")
        array.setflags(write=False)
    elif owner == "memoryview":
        array = np.frombuffer(memoryview(bytearray(array.tobytes())).toreadonly(), dtype="<i8")
    elif owner == "object":
        array = np.array([object()], dtype=object)
        array.setflags(write=False)
    raw, _ = encoded_sample()
    for operation, value in ((ref.encode, None), (ref.decode, raw)):
        with pytest.raises(ValueError):
            operation(value, native={"bad": array}, binding=BINDING)


@pytest.mark.parametrize("native", [object(), NS(values=object()), {1: None}])
def test_unknown_native_objects_are_not_traversed_or_coerced(native):
    raw, _ = encoded_sample()
    for operation, value in ((ref.encode, None), (ref.decode, raw)):
        with pytest.raises(ValueError):
            operation(value, native=native, binding=BINDING)


@pytest.mark.parametrize("field,bad", [
    ("account", True), ("account", -1), ("account", 1.0), ("account", "0"),
    ("native_manifest_sha256", "A" * 64), ("native_manifest_sha256", "a" * 63),
    ("native_binding_sha256", "g" * 64), ("native_binding_sha256", None),
])
def test_external_binding_schema_is_exact_for_both_operations(field, bad):
    raw, native = encoded_sample()
    binding = dict(BINDING, **{field: bad})
    for operation, value in ((ref.encode, None), (ref.decode, raw)):
        with pytest.raises(ValueError, match="binding|account|manifest"):
            operation(value, native=native, binding=binding)


@pytest.mark.parametrize("fault", ["missing", "extra", "proxy"])
def test_binding_requires_exact_dict_and_roster(fault):
    raw, native = encoded_sample()
    binding = dict(BINDING)
    if fault == "missing":
        del binding["account"]
    elif fault == "extra":
        binding["uri"] = "file:///untrusted"
    else:
        binding = MappingProxyType(binding)
    for operation, value in ((ref.encode, None), (ref.decode, raw)):
        with pytest.raises(ValueError):
            operation(value, native=native, binding=binding)


@pytest.mark.parametrize("field", list(BINDING))
def test_valid_but_different_original_binding_cannot_resolve(field):
    raw, native = encoded_sample()
    binding = dict(BINDING, **{field: 1 if field == "account" else "c" * 64})
    with pytest.raises(ValueError, match="binding"):
        ref.decode(raw, native=native, binding=binding)


@pytest.mark.parametrize("fault", ["schema", "missing-binding", "extra-envelope", "missing-value", "not-envelope", "binding-account-bool"])
def test_resealed_invalid_envelopes_fail_before_return(fault):
    raw, native = encoded_sample()
    envelope = codec.decode(raw)
    if fault == "schema":
        envelope["schema"] = ref.SCHEMA + ".future"
    elif fault == "missing-binding":
        del envelope["binding"]
    elif fault == "extra-envelope":
        envelope["uri"] = "https://invalid.example/native"
    elif fault == "missing-value":
        del envelope["value"]
    elif fault == "binding-account-bool":
        envelope["binding"]["account"] = False
    else:
        envelope = []
    with pytest.raises(ValueError):
        ref.decode(codec.encode(envelope), native=native, binding=BINDING)


@pytest.mark.parametrize("field,bad", [
    ("path", None), ("path", ("m_exact", "values")), ("path", ["missing"]),
    ("path", ["m_exact", "__class__"]), ("path", [True]), ("path", [-1]),
    ("path", [0.0]), ("path", [["m_exact"]]), ("path", ["unavailable"]),
    ("dtype", "int64"), ("dtype", "<i8"), ("dtype", "|O"), ("dtype", None),
    ("native_shape", [6]), ("native_shape", [True, 3]), ("native_shape", (2, 3)),
    ("shape", [-2, -3]), ("shape", [True, 6]), ("shape", [6.0]),
    ("shape", [7]), ("shape", []), ("shape", (2, 3)), ("shape", [1] * 33),
    ("raw_bytes", True), ("raw_bytes", 47), ("raw_bytes", 48.0), ("raw_bytes", 0),
    ("sha256", "0" * 64), ("sha256", "A" * 64), ("sha256", "a" * 63),
])
def test_resealed_descriptor_tampering_is_rejected(field, bad):
    raw, native = encoded_sample()
    envelope = codec.decode(raw)
    envelope["value"]["array"][ref.MARKER][field] = bad
    with pytest.raises(ValueError):
        ref.decode(codec.encode(envelope), native=native, binding=BINDING)


@pytest.mark.parametrize("fault", ["missing", "extra", "sibling", "not-dict"])
def test_reference_marker_and_descriptor_have_exact_key_sets(fault):
    raw, native = encoded_sample()
    envelope = codec.decode(raw)
    marker = envelope["value"]["array"]
    if fault == "missing":
        del marker[ref.MARKER]["sha256"]
    elif fault == "extra":
        marker[ref.MARKER]["offset"] = 0
    elif fault == "sibling":
        marker["other"] = None
    else:
        marker[ref.MARKER] = []
    with pytest.raises(ValueError, match="descriptor|schema"):
        ref.decode(codec.encode(envelope), native=native, binding=BINDING)


@pytest.mark.parametrize("fault", ["bits", "dtype", "shape", "missing-path"])
def test_original_native_source_must_still_match_every_pinned_field(fault):
    raw, native = encoded_sample()
    array = native.m_exact["values"]
    if fault == "bits":
        array = sealed([10, -20, 30, 40, 50, 61], ">i8", (2, 3))
    elif fault == "dtype":
        array = array.view(">u8")
    elif fault == "shape":
        array = array.reshape(6)
    else:
        native.m_exact = {}
    if fault != "missing-path":
        native.m_exact = {"values": array}
    with pytest.raises(ValueError):
        ref.decode(raw, native=native, binding=BINDING)


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "64MiB", store.MAX_DECODED + 1])
def test_invalid_finite_budgets_are_rejected(limit):
    raw, native = encoded_sample()
    for operation, value in ((ref.encode, None), (ref.decode, raw)):
        with pytest.raises(ValueError, match="max_bytes|budget"):
            operation(value, native=native, binding=BINDING, max_bytes=limit)


def test_encoded_and_decoded_byte_budgets_include_each_resolved_occurrence():
    native = {"values": sealed(np.arange(16384), "u1")}
    value = {str(index): native["values"] for index in range(4)}
    raw = ref.encode(value, native=native, binding=BINDING)
    limit = max(len(raw) + 1, native["values"].nbytes + 1024)
    assert limit < sum(array.nbytes for array in value.values())
    with pytest.raises(ValueError, match="byte budget"):
        ref.decode(raw, native=native, binding=BINDING, max_bytes=limit)
    with pytest.raises(ValueError, match="byte budget"):
        ref.encode(value, native=native, binding=BINDING, max_bytes=limit)
    with pytest.raises(ValueError, match="budget|byte"):
        ref.decode(raw, native=native, binding=BINDING, max_bytes=len(raw) - 1)


def test_mixed_inline_and_reference_arrays_share_one_decoded_byte_budget():
    native = {"values": sealed(np.arange(16384), "u1")}
    raw = ref.encode({"array": native["values"]}, native=native, binding=BINDING)
    envelope = codec.decode(raw)
    envelope["value"]["inline"] = sealed(np.arange(2048), "u1")
    raw = codec.encode(envelope)
    assert len(raw) < native["values"].nbytes
    with pytest.raises(ValueError, match="byte budget"):
        ref.decode(raw, native=native, binding=BINDING, max_bytes=native["values"].nbytes + 1024)


def test_reference_envelope_preserves_old_codec_maximum_32_nested_lists():
    assert codec.MAX_DEPTH == 32
    value = None
    for _ in range(32):
        value = [value]
    original_raw = codec.encode(value)
    original_cold = codec.decode(original_raw)
    raw = ref.encode(value, native={}, binding=BINDING)
    cold = ref.decode(raw, native={}, binding=BINDING)
    same_cold(original_cold, cold)
    assert codec.encode(cold) == original_raw
    assert ref.encode(cold, native={}, binding=BINDING) == raw
    leaf = cold
    for _ in range(32):
        assert type(leaf) is list and len(leaf) == 1
        leaf = leaf[0]
    assert leaf is None


@pytest.mark.parametrize("levels", [16, 32])
def test_nested_declared_dataclass_physical_fields_do_not_consume_logical_depth(levels):
    @dataclass(slots=True)
    class DepthNode:
        child: object
    array = sealed([20_000, -20], "<i8")
    native = {"values": array}
    value = array
    for _ in range(levels):
        value = DepthNode(value)
    original_raw = codec.encode(value)
    original_cold = codec.decode(original_raw)
    raw = ref.encode(value, native=native, binding=BINDING)
    cold = ref.decode(raw, native=native, binding=BINDING)
    same_cold(original_cold, cold)
    assert codec.encode(cold) == original_raw
    assert ref.encode(cold, native=native, binding=BINDING) == raw
    leaf = cold
    for _ in range(levels):
        assert leaf[codec.TAG] == "dataclass"
        assert set(leaf) == {codec.TAG, "type", "fields"}
        assert set(leaf["fields"]) == {"child"}
        leaf = leaf["fields"]["child"]
    same_cold(array, leaf)


@pytest.mark.parametrize("container", ["list", "declared-dataclass"])
def test_reference_metadata_allowance_does_not_admit_logical_depth_33(container):
    value = None
    for _ in range(33):
        value = [value] if container == "list" else {
            codec.TAG: "dataclass", "type": "authored.DepthNode", "fields": {"child": value}}
    for operation in (lambda: codec.encode(value),
                      lambda: ref.encode(value, native={}, binding=BINDING)):
        with pytest.raises(ValueError, match="depth|nesting|budget"):
            operation()
    # An untrusted writer can emit canonical wire without semantic admission.
    raw = codec._canonical_bytes(dict(schema=codec.SCHEMA, value=dict(
        schema=ref.SCHEMA, binding=BINDING, value=value)))
    with pytest.raises(ValueError, match="depth|nesting|budget"):
        ref.decode(raw, native={}, binding=BINDING)


def test_deep_or_cyclic_declared_trees_fail_finite_traversal():
    value = None
    for _ in range(codec.MAX_DEPTH + 2):
        value = [value]
    cyclic = []
    cyclic.append(cyclic)
    for tree in (value, cyclic):
        with pytest.raises(ValueError, match="depth|nesting|budget"):
            ref.encode(tree, native={}, binding=BINDING)


def test_node_budgets_are_finite_for_encoding_and_decoding(monkeypatch):
    native = {"values": sealed([1, 2], "<i8")}
    value = {"array": native["values"], "metadata": [None] * 64}
    raw = ref.encode(value, native=native, binding=BINDING)
    monkeypatch.setattr(codec, "MAX_NODES", 16)
    for operation, argument in ((ref.encode, value), (ref.decode, raw)):
        with pytest.raises(ValueError, match="node|budget"):
            operation(argument, native=native, binding=BINDING)


def test_maximum_native_path_metadata_preserves_near_limit_logical_nodes(monkeypatch):
    monkeypatch.setattr(codec, "MAX_NODES", 128)
    array = sealed([7], "u1")
    native = array
    for _ in range(32):
        native = {"key": native}
    value = [array] * 63
    assert 1 + 2 * len(value) == 127 < codec.MAX_NODES
    original_raw = codec.encode(value)
    raw = ref.encode(value, native=native, binding=BINDING)
    with pytest.raises(ValueError, match="node|budget"):
        codec._wire(json.loads(raw), codec.MAX_BYTES, max_nodes=16 * codec.MAX_NODES,
                    max_depth=3 * codec.MAX_DEPTH + 32)
    restored = ref.decode(raw, native=native, binding=BINDING)
    assert type(restored) is list and len(restored) == 63
    assert codec.encode(restored) == original_raw
    for item in restored:
        immutable(item)


@pytest.mark.parametrize("encoding", [None, "inline_v1", "native_refs_v1"])
def test_archive_dialect_is_opt_in_and_default_inline_payload_is_unchanged(tmp_path, encoding):
    value = writer(tmp_path, **({} if encoding is None else {"supplement_encoding": encoding}))
    number, _, _ = account(value, tmp_path)
    source = dict(array=np.array([20_000, -20], dtype="<i8"), score=None, reason="UNAVAILABLE")
    value.supplement(number, source)
    manifest = value.finalize(expected_chunks={})
    expected_schema = archive.REFERENCE_SCHEMA if encoding == "native_refs_v1" else archive.SCHEMA
    assert manifest["schema"] == expected_schema
    assert json.loads((value.root / "intent.json").read_bytes())["schema"] == expected_schema + ".intent"
    assert json.loads((value.root / "COMMIT").read_bytes())["schema"] == expected_schema + ".commit"
    rows = read(value, manifest)
    assert all(row["schema"] == expected_schema + ".record" for row in rows)
    row = next(row for row in rows if row["kind"] == "supplement")
    raw = value.objects.get(row["payload"]["object"])
    if encoding == "native_refs_v1":
        envelope = codec.decode(raw)
        assert envelope["schema"] == ref.SCHEMA
        assert envelope["value"]["array"][ref.MARKER]["path"] == ["balance_counts"]
    else:
        assert raw == codec.encode(source)
    same_cold(source, row["decoded"])


@pytest.mark.parametrize("encoding", ["native_refs_v2", "inline", "", None, True])
def test_archive_rejects_unknown_supplement_dialects(tmp_path, encoding):
    with pytest.raises(ValueError):
        writer(tmp_path, supplement_encoding=encoding)
    assert not (tmp_path / "study" / "COMMIT").exists()


def test_reference_archive_resolves_each_original_account_and_complete_chunk_census(tmp_path):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    first, _, first_path = account(value, tmp_path, params=10)
    second, _, second_path = account(value, tmp_path, params=20)
    sources = {first: dict(array=np.array([20_000, -20], dtype="<i8"), decision="first"),
               second: dict(array=np.array([20_000, -20], dtype="<i8").reshape(1, 2), decision="second")}
    value.supplement(second, sources[second])
    value.supplement(first, sources[first])
    chunk = ColumnarResearchTableV1.from_records(table_name="trials", chunk_id="authored-trials",
        records=[dict(attempt=i, account=i, status="UNAVAILABLE") for i in range(2)])
    value.append_chunk(chunk)
    manifest = value.finalize(expected_chunks={"authored-trials": dict(table="trials", rows=2)})
    iterator = archive.iter_records(value.root, manifest_sha256=manifest["manifest_sha256"], limits=value.limits)
    assert iter(iterator) is iterator
    rows = list(iterator)
    assert manifest["account_intents"] == 2 and manifest["table_chunks"] == 1
    assert len([row for row in rows if row["kind"] == "request"]) == 1
    natives = {row["payload"]["account"]: row["payload"] for row in rows if row["kind"] == "native_packet"}
    intents = {row["payload"]["account"]: row["payload"] for row in rows if row["kind"] == "account_intent"}
    assert natives[first]["path"] == str(first_path) and natives[second]["path"] == str(second_path)
    for row in rows:
        if row["kind"] != "supplement":
            continue
        number = row["payload"]["account"]
        envelope = codec.decode(value.objects.get(row["payload"]["object"]))
        assert envelope["binding"] == dict(account=number,
            native_manifest_sha256=natives[number]["manifest_sha256"],
            native_binding_sha256=intents[number]["native_binding_sha256"])
        same_cold(sources[number], row["decoded"])
    restored = archive.restore_chunk(next(row["decoded"] for row in rows if row["kind"] == "table_chunk"))
    assert restored.logical_digest == chunk.logical_digest
    assert rows[-1]["kind"] == "source_chunk_roster"


def test_finish_account_references_declared_score_and_retains_all_wrapper_extras(tmp_path):
    @dataclass
    class Wrapper:
        native: object
        metadata: dict
        observation_history: object
        score: object
        future_field: tuple
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    number, _, _ = account(value, tmp_path)
    score = AuthoredScore(sealed([20_000, -20], "<i8"), Status.UNAVAILABLE, {"kept": None})
    wrapper = Wrapper(object(), {"revision": 9}, None, score, (None, "future"))
    value.finish_account(number, wrapper)
    rows = read(value, value.finalize(expected_chunks={}))
    row = next(row for row in rows if row["kind"] == "supplement")
    cold = row["decoded"]
    assert set(cold["fields"]) == {"metadata", "observation_history", "score", "future_field"}
    assert cold["fields"]["metadata"] == wrapper.metadata
    assert cold["fields"]["observation_history"] is None
    assert cold["fields"]["future_field"] == wrapper.future_field
    same_cold(codec.declared(score), cold["fields"]["score"])
    envelope = codec.decode(value.objects.get(row["payload"]["object"]))
    assert envelope["value"]["fields"]["score"]["fields"]["samples"][ref.MARKER]["path"] == ["balance_counts"]


def test_stream_does_not_retain_an_all_account_native_array_cache(tmp_path, monkeypatch):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    numbers = [account(value, tmp_path, params=params)[0] for params in (10, 20)]
    for number in reversed(numbers):
        value.supplement(number, {"array": sealed([20_000, -20], "<i8")})
    manifest = value.finalize(expected_chunks={})
    original, owners, calls = packed.read_output, [], []
    def observe(root, *, manifest_sha256):
        assert all(owner() is None for owner in owners)
        packet = original(root, manifest_sha256=manifest_sha256)
        owners.append(weakref.ref(packet.result.native.balance_counts))
        calls.append(str(root))
        return packet
    monkeypatch.setattr(packed, "read_output", observe)
    iterator = archive.iter_records(value.root, manifest_sha256=manifest["manifest_sha256"], limits=value.limits)
    for row in iterator:
        assert all(owner() is None for owner in owners)
        if row["kind"] in ("native_packet", "supplement"):
            assert calls[-1] == str(tmp_path / f"native-{row['payload']['account']}")
    assert len(calls) == 4


@pytest.mark.parametrize("field", list(BINDING))
def test_resealed_archive_supplement_cannot_reference_another_account_binding(tmp_path, field):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    first, _, _ = account(value, tmp_path, params=10)
    second, _, _ = account(value, tmp_path, params=20)
    for number in (first, second):
        value.supplement(number, dict(array=np.array([20_000, -20], dtype="<i8")))
    manifest = value.finalize(expected_chunks={})
    rows = read(value, manifest)
    supplements = [row for row in rows if row["kind"] == "supplement"]
    foreign = codec.decode(value.objects.get(supplements[1]["payload"]["object"]))["binding"]
    def change(row):
        if row["kind"] == "supplement" and row["payload"]["account"] == first:
            envelope = codec.decode(value.objects.get(row["payload"]["object"]))
            envelope["binding"][field] = foreign[field]
            row["payload"]["object"] = value.objects.put(codec.encode(envelope))
    manifest = rewrite_archive(value, manifest, change)
    with pytest.raises(ValueError, match="binding"):
        read(value, manifest)


@pytest.mark.parametrize("fault", ["manifest", "commit", "missing"])
def test_reference_archive_requires_original_native_source_at_readback(tmp_path, fault):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    number, _, path = account(value, tmp_path)
    value.supplement(number, dict(array=np.array([20_000, -20], dtype="<i8")))
    manifest = value.finalize(expected_chunks={})
    target = path / ("COMMIT" if fault == "commit" else "manifest.json")
    if fault == "missing":
        target.unlink()
    else:
        raw = target.read_bytes()
        replace_file(target, raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises((ValueError, FileNotFoundError, UnicodeDecodeError)):
        read(value, manifest)


def test_failed_reference_supplement_preserves_native_failure_prefix_and_poison(tmp_path):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    number, _, path = account(value, tmp_path)
    before = {str(p): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="marker|collision"):
        value.supplement(number, {"nested": {ref.MARKER: {}}})
    assert before == {str(p): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    assert value.poisoned and not (value.root / "manifest.json").exists()
    assert not (value.root / "COMMIT").exists()
    last = json.loads((value.root / f"record-{value.count-1:06d}.json").read_bytes())
    assert last["kind"] == "supplement_failure" and last["payload"]["account"] == number
    for operation in (lambda: value.supplement(number, None), lambda: value.finalize(expected_chunks={})):
        with pytest.raises(ValueError, match="failed|closed|retry"):
            operation()


def test_missing_native_before_supplement_poison_retains_journal_without_success(tmp_path):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    number, _, path = account(value, tmp_path)
    manifest_path = path / "manifest.json"
    original = manifest_path.read_bytes()
    replace_file(manifest_path, original[:-1] + bytes([original[-1] ^ 1]))
    before = {str(p): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    with pytest.raises((ValueError, UnicodeDecodeError)):
        value.supplement(number, dict(score=None))
    assert before == {str(p): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    assert value.poisoned and not (value.root / "COMMIT").exists()
    last = json.loads((value.root / f"record-{value.count-1:06d}.json").read_bytes())
    assert last["kind"] == "supplement_failure"


def test_reference_archive_cannot_finalize_an_account_without_its_supplement(tmp_path):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    account(value, tmp_path)
    with pytest.raises(ValueError, match="incomplete account"):
        value.finalize(expected_chunks={})
    assert not (value.root / "manifest.json").exists() and not (value.root / "COMMIT").exists()


def test_reference_archive_rehashed_final_census_still_fails_on_exhaustion(tmp_path):
    value = writer(tmp_path, supplement_encoding="native_refs_v1")
    number, _, _ = account(value, tmp_path)
    value.supplement(number, dict(array=np.array([20_000, -20], dtype="<i8")))
    manifest = value.finalize(expected_chunks={})
    changed = {key: item for key, item in manifest.items() if key != "manifest_sha256"}
    changed["account_intents"] += 1
    raw = store.json_bytes(changed)
    replace_file(value.root / "manifest.json", raw)
    changed["manifest_sha256"] = store.digest(raw)
    replace_file(value.root / "COMMIT", store.json_bytes(dict(schema=archive.REFERENCE_SCHEMA + ".commit",
        manifest_sha256=changed["manifest_sha256"])))
    iterator = archive.iter_records(value.root, manifest_sha256=changed["manifest_sha256"], limits=value.limits)
    assert next(iterator)["kind"] == "binding"
    with pytest.raises(ValueError, match="census"):
        list(iterator)
