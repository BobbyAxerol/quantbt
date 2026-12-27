"""Authored cold supplement fixtures only; no account or native execution."""
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, is_dataclass
from enum import Enum, IntEnum
import json
import math
from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import numpy as np
import pytest

from tests.q12116.carry_imports import carry_imports, carry_import_scope as carry_import_scope

ROOT = Path(__file__).resolve().parents[2]
with carry_imports():
    from quantbt.core.research_audit import ColumnarResearchTableV1, _canonical_bytes
    from quantbt.metrics.report_contracts import ReportingCoverageV1, ReportingMetricV1
    from quantbt.metrics.reporting.results import ReportingResult
    from tools.q121_runtime import campaign164_store as store
    from tools.q121_runtime import carry167_score_supplement as supplement
    from tools.q121_runtime.wfo163_study_archive import chunk_payload, restore_chunk


class Status(str, Enum):
    UNDEFINED = "UNDEFINED"
    VALID = "VALID"


class Code(IntEnum):
    MISSING = 7


@dataclass(slots=True)
class Episodes:
    depth: np.ndarray
    reasons: tuple
    extras: Mapping


@dataclass(slots=True)
class AuthoredScore:
    reporting: ReportingResult
    status: Status
    reasons: tuple
    samples: np.ndarray
    metadata: Mapping
    identity: str = field(init=False, default="all-declared-fields")
    schema_version: int = field(init=False, default=1)

    @property
    def native(self):
        raise AssertionError("native getter must not be traversed")

    def to_metadata(self):
        raise AssertionError("exporters must not be called")

    def __repr__(self):
        raise AssertionError("repr must not be called")

    def __reduce_ex__(self, protocol):
        raise AssertionError("pickle must not be called")


def score():
    coverage = ReportingCoverageV1(result_identity="original", producer="authored",
        profile="financial_daily_nav", ledger="unsupported", retained_rows=0,
        dropped_rows=0, reason="daily NAV is not a trade ledger")
    metric = ReportingMetricV1(metric_id="reporting.period.sharpe", contract_identity="a" * 64,
        unit="ratio", status="undefined", value=None, sample_count=2,
        coverage=coverage, reason="zero variance is not a zero score")
    episodes = Episodes(np.array([np.nan, -0.0]), (None, "unavailable"),
                        MappingProxyType({"dtype": np.dtype(">f8"), "status": Status.UNDEFINED}))
    reporting = ReportingResult(contract_identity="a" * 64, input_identity="b" * 64,
        metrics=(metric,), provenance_json='{"retained":true}', episodes=episodes)
    return AuthoredScore(reporting, Status.UNDEFINED, (None, "zero variance"),
        np.array([np.nan, -0.0, np.inf]),
        MappingProxyType({"nested": [{"code": Code.MISSING}], "raw": b"\x00\xff"}))


def assert_immutable(array):
    assert type(array) is np.ndarray and not array.flags.writeable
    owner = array
    while isinstance(owner, np.ndarray):
        assert not owner.flags.writeable
        with pytest.raises(ValueError):
            owner.setflags(write=True)
        owner = owner.base
    assert type(owner) is bytes


def assert_declared(original, projected):
    if isinstance(original, Enum):
        assert set(projected) == {supplement.TAG, "type", "value"}
        assert projected[supplement.TAG] == "enum"
        assert projected["type"] == type(original).__module__ + "." + type(original).__qualname__
        assert_declared(original.value, projected["value"])
    elif is_dataclass(original):
        assert set(projected) == {supplement.TAG, "type", "fields"}
        assert projected[supplement.TAG] == "dataclass"
        assert projected["type"] == type(original).__module__ + "." + type(original).__qualname__
        assert set(projected["fields"]) == {f.name for f in fields(original)}
        for f in fields(original):
            assert_declared(getattr(original, f.name), projected["fields"][f.name])
    elif type(original) is np.ndarray:
        assert original.dtype.str == projected.dtype.str and original.shape == projected.shape
        assert original.tobytes(order="C") == projected.tobytes(order="C")
        assert_immutable(projected)
    elif isinstance(original, np.dtype):
        assert projected == {supplement.TAG: "dtype", "value": original.str}
    elif isinstance(original, np.generic):
        assert projected == {supplement.TAG: "numpy_scalar", "dtype": original.dtype.str,
                             "data": original.tobytes()}
    elif isinstance(original, Mapping):
        assert set(original) == set(projected)
        for key in original:
            assert_declared(original[key], projected[key])
    elif type(original) in (tuple, list):
        assert type(original) is type(projected) and len(original) == len(projected)
        for a, b in zip(original, projected, strict=True):
            assert_declared(a, b)
    elif type(original) is float:
        assert type(projected) is float
        assert math.isnan(projected) if math.isnan(original) else original.hex() == projected.hex()
    else:
        assert type(original) is type(projected) and original == projected


def envelope(value, schema=supplement.SCHEMA):
    return _canonical_bytes(dict(schema=schema, value=value))


def test_all_nested_declared_fields_are_lossless_and_cold():
    value = score()
    raw = supplement.encode(value)
    tree = supplement.decode(raw)
    assert_declared(value, tree)
    assert_declared(value, supplement.declared(value))
    assert supplement.encode(tree) == raw
    assert supplement.encode(supplement.declared(tree)) == raw
    metric = tree["fields"]["reporting"]["fields"]["metrics"][0]["fields"]
    assert metric["value"] is None and metric["status"] == "undefined"
    assert metric["reason"] == "zero variance is not a zero score"
    assert tree["fields"]["identity"] == "all-declared-fields"


@pytest.mark.parametrize("value", [
    np.array([0x7ff8000000000001, 0x7ff0000000000042, 0x8000000000000000],
             dtype="<u8").view("<f8"),
    np.array([0x7ff8000000000033, 0xfff0000000000000], dtype=">u8").view(">f8"),
    np.arange(24, dtype=">i8").reshape(2, 3, 4),
    np.asfortranarray(np.arange(12, dtype="<f8").reshape(3, 4)),
    np.arange(20, dtype="<u4")[::-3], np.array(-0.0), np.empty((2, 0, 3), dtype=">f8"),
    np.array([True, False]), np.array([1 + 2j, complex(np.nan, -0.0)], dtype=">c16"),
    np.array(["NaT", "2026-11-15"], dtype="datetime64[D]"),
])
def test_arrays_preserve_payload_endianness_shape_and_immutable_ownership(value):
    raw = supplement.encode(value)
    result = supplement.decode(raw)
    assert_declared(value, result)
    assert not np.shares_memory(value, result)
    assert supplement.encode(result) == raw


@pytest.mark.parametrize("value", [np.int64(-(2**63)), np.uint64(2**64 - 1),
    np.float32(-0.0), np.array([0x7ff8000000000042], dtype="<u8").view("<f8")[0],
    np.complex64(complex(np.inf, -0.0)), np.bool_(True), np.datetime64("NaT", "ns"),
    np.str_("scalar"), np.bytes_(b"bytes"), np.str_(""), np.bytes_(b""),
    np.dtype(">f8"), np.dtype("datetime64[ns]")])
def test_numpy_scalar_bytes_and_dtype_metadata(value):
    raw = supplement.encode(value)
    result = supplement.decode(raw)
    assert_declared(value, result)
    assert supplement.encode(result) == raw


def test_mutating_source_after_encode_cannot_change_archive_or_declared_snapshot():
    array = np.array([0x7ff8000000000005, 0x8000000000000000], dtype="<u8").view("<f8")
    value = {"array": array, "nested": [1, {"reason": "before"}]}
    raw, snapshot = supplement.encode(value), supplement.declared(value)
    array.view("<u8")[:] = 0
    value["nested"][1]["reason"] = "after"
    value["nested"].append(2)
    assert supplement.encode(snapshot) == raw
    assert supplement.encode(supplement.decode(raw)) == raw
    assert supplement.decode(raw)["nested"] == [1, {"reason": "before"}]


def test_repeated_array_references_have_independent_sealed_headers_and_readbacks():
    source = np.arange(6, dtype="<i8")
    raw = supplement.encode({"first": source, "second": source})
    first, second = supplement.decode(raw), supplement.decode(raw)
    assert not np.shares_memory(first["first"], first["second"])
    assert not np.shares_memory(first["first"], second["first"])
    first["first"].shape = (2, 3)
    assert first["second"].shape == (6,) and second["first"].shape == (6,)
    assert supplement.encode(second) == raw


def test_primitive_values_nonfinite_and_container_distinctions():
    value = [None, True, False, 2**127, -(2**127), "text\n\u2603", b"\x00\xff",
             -0.0, float("nan"), float("inf"), -float("inf"), (), [], ({}, [1])]
    assert_declared(value, supplement.decode(supplement.encode(value)))
    assert supplement.encode({"z": 2, "a": 1}) == supplement.encode({"a": 1, "z": 2})
    assert supplement.encode((1, 2)) != supplement.encode([1, 2])


def test_plain_binding_mappings_remain_plain_and_preserve_nested_containers():
    binding = dict(account="account-1", trial=7, policy=dict(name="independent"),
                   params={"threshold": 1.25}, roles=["fit", "score"], cutoff=(10, None))
    result = supplement.decode(supplement.encode(binding))
    assert type(result) is dict and supplement.TAG not in result
    assert_declared(binding, result)
    assert result == binding


def test_research_chunk_payload_can_be_restored_directly_after_codec_readback():
    rows = [dict(trial=0, role="fit", reason=None, details=(1, [2])),
            dict(trial=1, role="score", reason="undefined", details=(3, [4]))]
    chunk = ColumnarResearchTableV1.from_records(table_name="trials", chunk_id=0, records=rows)
    payload = chunk_payload(chunk)
    raw = supplement.encode(payload)
    result = supplement.decode(raw)
    assert type(result) is dict and supplement.TAG not in result
    assert_declared(payload, result)
    restored = restore_chunk(result)
    assert restored.logical_digest == chunk.logical_digest
    assert restored.to_records() == chunk.to_records()
    assert supplement.encode(result) == raw


def test_default_and_explicit_byte_limits_allow_multi_megabyte_physical_arrays():
    value = {"physical_nav": np.zeros(9 * 1024**2, dtype="u1")}
    raw = supplement.encode(value)
    assert 8 * 1024**2 < len(raw) < supplement.MAX_BYTES
    result = supplement.decode(raw)
    assert_declared(value, result)
    assert supplement.encode(result, max_bytes=16 * 1024**2) == raw
    assert_declared(value, supplement.decode(raw, max_bytes=16 * 1024**2))
    for operation, argument in ((supplement.declared, value), (supplement.encode, value),
                                (supplement.decode, raw)):
        with pytest.raises(ValueError, match="byte budget"):
            operation(argument, max_bytes=8 * 1024**2)


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "64MiB", store.MAX_DECODED + 1])
def test_explicit_byte_limit_must_respect_the_unchanged_store_ceiling(limit):
    for operation, argument in ((supplement.declared, None), (supplement.encode, None),
                                (supplement.decode, supplement.encode(None))):
        with pytest.raises(ValueError, match="max_bytes"):
            operation(argument, max_bytes=limit)


def test_explicit_store_ceiling_is_accepted_without_changing_store_caps():
    assert store.MAX_DECODED == 192 * 1024**2
    raw = supplement.encode({"value": None}, max_bytes=store.MAX_DECODED)
    assert supplement.decode(raw, max_bytes=store.MAX_DECODED) == {"value": None}


def test_declared_type_is_metadata_not_an_import_or_live_reconstruction():
    @dataclass
    class Local:
        value: int
    Local.__module__ = "never.import.this.module"
    raw = supplement.encode(Local(5))
    result = supplement.decode(raw)
    assert result["type"].startswith("never.import.this.module.")
    assert result["fields"] == {"value": 5}
    assert type(result) is dict


class DuplicateMapping(Mapping):
    def __getitem__(self, key):
        return 1

    def __iter__(self):
        return iter(("same", "same"))

    def __len__(self):
        return 2

    def items(self):
        return [("same", 1), ("same", 2)]


@pytest.mark.parametrize("value", [object(), SimpleNamespace(field=1), {1, 2}, complex(1, 2),
    bytearray(b"mutable"), {1: "not string"}, {np.str_("key"): 1}, DuplicateMapping(),
    np.array([object()], dtype=object), np.ma.array([1], mask=[True]),
    np.array([(1,)], dtype=[("field", "i4")]), np.dtype(object), np.dtype([("x", "i4")]),
    np.dtype("i4", metadata={"lost": True}), {supplement.TAG: "collision"}])
def test_unsupported_types_and_mapping_collisions_fail_closed(value):
    with pytest.raises(ValueError):
        supplement.encode(value)


def test_declared_property_descriptor_is_rejected_without_calling_it():
    @dataclass
    class Trap:
        value: int
    instance = Trap(1)

    def getter(_):
        raise AssertionError("declared getter executed")

    Trap.value = property(getter)
    with pytest.raises(ValueError, match="descriptors/getters"):
        supplement.encode(instance)


@pytest.mark.parametrize("tree", [
    {supplement.TAG: "dataclass", "type": "x.Y", "fields": {}, "extra": 1},
    {supplement.TAG: "dataclass", "type": 7, "fields": {}},
    {supplement.TAG: "dataclass", "type": "x.Y", "fields": []},
    {supplement.TAG: "dataclass", "type": "x.Y", "fields": {"bad-field": 1}},
    {supplement.TAG: "enum", "type": "x.Y"},
    {supplement.TAG: "dtype", "value": "float64"},
    {supplement.TAG: "dtype", "value": "|O"},
    {supplement.TAG: "numpy_scalar", "dtype": "<f8", "data": b"short"},
    {supplement.TAG: "numpy_scalar", "dtype": "<f8", "data": "not bytes"},
])
def test_declared_record_schema_is_strict_on_encode_and_decode(tree):
    with pytest.raises(ValueError):
        supplement.encode(tree)
    with pytest.raises(ValueError):
        supplement.decode(envelope(tree))


@pytest.mark.parametrize("schema", ["quantbt.q121167.score_supplement.v0",
    "quantbt.q121167.score_supplement.v2", "other", 1, None])
def test_unknown_envelope_versions_are_rejected(schema):
    with pytest.raises(ValueError, match="envelope schema/version"):
        supplement.decode(envelope(None, schema))


@pytest.mark.parametrize("value", [{}, {"schema": supplement.SCHEMA},
    {"schema": supplement.SCHEMA, "value": None, "extra": None}, None, []])
def test_invalid_envelope_shapes_are_rejected(value):
    with pytest.raises(ValueError):
        supplement.decode(_canonical_bytes(value))


def test_duplicate_json_keys_and_codec_mapping_keys_are_rejected():
    raw = supplement.encode(None)
    duplicate = raw.replace(b'"@quantbt":"mapping"',
                            b'"@quantbt":"mapping","@quantbt":"mapping"', 1)
    with pytest.raises(ValueError, match="duplicate JSON key"):
        supplement.decode(duplicate)
    wire = json.loads(raw)
    wire["items"].append(wire["items"][0])
    with pytest.raises(ValueError, match="mapping key collision"):
        supplement.decode(json.dumps(wire).encode())


@pytest.mark.parametrize("change", [lambda raw: raw + b"\n",
    lambda raw: b" " + raw, lambda raw: json.dumps(json.loads(raw), indent=2).encode(),
    lambda raw: raw.replace(b'"schema"', b'"\\u0073chema"')])
def test_noncanonical_json_bytes_are_rejected(change):
    with pytest.raises(ValueError, match="noncanonical supplement"):
        supplement.decode(change(supplement.encode({"kept": 1})))


@pytest.mark.parametrize("raw", [b"", b"{", b"\xff", b"NaN", b"Infinity",
    b'{"@quantbt":"pickle","value":"not allowed"}',
    b'{"@quantbt":"int","value":"01"}',
    b'{"@quantbt":"float","value":"0x0p+0"}',
    b'{"@quantbt":"bytes","base64":"!!!!"}',
    b'{"@quantbt":"bytes","base64":"AB=="}',
    b'{"@quantbt":"ndarray","dtype":"object","shape":[1],"base64":"AAAAAAAAAAA="}',
    b'{"@quantbt":"ndarray","dtype":"float64","shape":[true],"base64":""}',
    b'{"@quantbt":"ndarray","dtype":"float64","shape":[2],"base64":"AA=="}',
    b'{"@quantbt":"mapping","items":[[1,null]]}',
    b'{"@quantbt":"mapping","items":[["key",null,1]]}'])
def test_corruption_and_unsafe_codec_markers_are_rejected(raw):
    with pytest.raises(ValueError):
        supplement.decode(raw)


def test_depth_cycle_raw_byte_and_node_budgets(monkeypatch):
    assert supplement.MAX_DEPTH == 32 and supplement.MAX_BYTES == 64 * 1024**2
    assert supplement.MAX_BYTES <= store.MAX_DECODED
    value = None
    for _ in range(supplement.MAX_DEPTH):
        value = [value]
    assert supplement.encode(supplement.decode(supplement.encode(value))) == supplement.encode(value)
    with pytest.raises(ValueError, match="nesting depth"):
        supplement.encode([value])
    with pytest.raises(ValueError):
        supplement.decode(envelope([value]))
    cycle = []
    cycle.append(cycle)
    with pytest.raises(ValueError, match="nesting depth"):
        supplement.encode(cycle)
    with pytest.raises(ValueError):
        supplement.decode(b"[" * 2000 + b"null" + b"]" * 2000)
    monkeypatch.setattr(supplement, "MAX_BYTES", 1024)
    for oversized in (b"x" * 1025, np.zeros(1025, dtype="u1"), "x" * 1025):
        with pytest.raises(ValueError, match="byte budget"):
            supplement.encode(oversized)
    with pytest.raises(ValueError, match="raw byte budget"):
        supplement.decode(b" " * 1025)
    monkeypatch.setattr(supplement, "MAX_NODES", 8)
    with pytest.raises(ValueError, match="node budget"):
        supplement.encode([None] * 9)


@pytest.mark.parametrize("raw", [None, "{}", bytearray(b"{}"), memoryview(b"{}")])
def test_decode_requires_owned_bytes(raw):
    with pytest.raises(ValueError, match="budget/type"):
        supplement.decode(raw)
