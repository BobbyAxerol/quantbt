"""Dtype/snapshot custody only: no installed package, engine, account or search."""
from dataclasses import dataclass
import copy
import importlib.util
import json
from pathlib import Path
import struct

import numpy as np
import pytest

from tools.q121_runtime import runtime_dtype as codec
from tools.q121_runtime import runtime_installed as runtime


CASES = (
    np.dtype("f8"), np.dtype(">i8"), np.dtype("u1"), np.dtype("S7"), np.dtype("U5"),
    np.dtype("M8[ns]"), np.dtype("m8[us]"), np.dtype("O"), np.dtype("V0"), np.dtype("V17"),
    np.dtype((">f4", (2, 3))), np.dtype(("i2", (0, 2))),
    np.dtype(dict(names=["a", "b"], formats=["u1", ">f4"], offsets=[0, 4], itemsize=12)),
    np.dtype(dict(names=["a", "b"], formats=["i4", "f4"], offsets=[0, 0], itemsize=4)),
    np.dtype([(("display", "field"), "i2")]), np.dtype([("a", "u1"), ("b", "i4")], align=True),
    np.dtype([("x", "i4"), ("nested", [("y", ">f8"), ("z", "i2", (2,))])]),
    np.dtype("f8").newbyteorder("<"), np.dtype([]),
)


@pytest.mark.parametrize("dtype", CASES)
def test_lossless_json_roundtrip(dtype):
    descriptor = codec.encode_dtype(dtype)
    restored = codec.decode_dtype(json.loads(json.dumps(descriptor, allow_nan=False)))
    assert restored == dtype
    assert restored.str == dtype.str and restored.byteorder == dtype.byteorder
    assert restored.itemsize == dtype.itemsize and restored.alignment == dtype.alignment
    assert restored.flags == dtype.flags and restored.isalignedstruct == dtype.isalignedstruct
    assert codec.encode_dtype(restored) == descriptor


def test_metadata_types_and_float_bits_are_preserved():
    nan = struct.unpack(">d", bytes.fromhex("7ff8000000000042"))[0]
    metadata = dict(empty=None, count=12, enabled=True, text="dtype units", payload=b"\x00\xff",
        items=[1, (False, "x")], floating=(-0., float("inf"), nan), nested={"tag": "value"})
    original = np.dtype("f8", metadata=metadata)
    saved = codec.encode_dtype(original)
    restored = codec.decode_dtype(json.loads(json.dumps(saved, allow_nan=False)))
    assert codec.encode_dtype(restored) == saved
    assert type(restored.metadata["items"]) is list and type(restored.metadata["items"][1]) is tuple
    assert struct.pack(">d", restored.metadata["floating"][2]).hex() == "7ff8000000000042"
    assert restored.metadata["payload"] == b"\x00\xff"
    restored.metadata["items"].append("changed copy")
    assert len(original.metadata["items"]) == 2


def test_empty_metadata_is_not_replaced_with_none():
    original = np.dtype("i4", metadata={})
    assert codec.decode_dtype(codec.encode_dtype(original)).metadata is not None
    assert codec.decode_dtype(codec.encode_dtype(np.dtype("i4"))).metadata is None


def test_field_metadata_and_titles_are_preserved():
    child = np.dtype(">i4", metadata=dict(unit="lots"))
    original = np.dtype([(("shown", "amount"), child), ("matrix", "f8", (2, 2))], metadata=dict(source="synthetic"))
    restored = codec.decode_dtype(codec.encode_dtype(original))
    assert restored.fields["amount"][2] == "shown"
    assert restored.fields["shown"][0].metadata["unit"] == "lots"
    assert codec.encode_dtype(restored) == codec.encode_dtype(original)


@pytest.mark.parametrize("value", [object(), np.int64(1), lambda: None])
def test_unknown_metadata_is_rejected_not_dropped(value):
    with pytest.raises(ValueError, match="unsupported metadata"):
        codec.encode_dtype(np.dtype("i8", metadata=dict(value=value)))


def test_metadata_cycles_are_bounded():
    cycle = []
    cycle.append(cycle)
    with pytest.raises(ValueError, match="depth/node"):
        codec.encode_dtype(np.dtype("i8", metadata=dict(cycle=cycle)))


def test_unknown_schema_fields_and_executable_metadata_are_rejected():
    original = codec.encode_dtype(np.dtype("f8"))
    for patch in (dict(schema="other"), dict(extra="not allowed")):
        changed = {**original, **patch}
        with pytest.raises(ValueError, match="schema"):
            codec.decode_dtype(changed)
    bad = copy.deepcopy(original)
    bad["node"]["metadata"] = dict(kind="pickle", value="not executed")
    with pytest.raises(ValueError, match="schema"):
        codec.decode_dtype(bad)


@pytest.mark.parametrize("field,value", [("itemsize", 4), ("alignment", 1), ("hasobject", True), ("byteorder", "bad")])
def test_forged_dtype_headers_are_rejected(field, value):
    bad = codec.encode_dtype(np.dtype("f8"))
    bad["node"][field] = value
    with pytest.raises(ValueError):
        codec.decode_dtype(bad)


def test_valid_but_contradictory_endian_header_is_rejected():
    bad = codec.encode_dtype(np.dtype(">i8"))
    bad["node"]["byteorder"] = "<"
    with pytest.raises(ValueError, match="contradictory"):
        codec.decode_dtype(bad)


@pytest.mark.parametrize("node", [
    dict(kind="float64", bits="00000000000000  "),
    dict(kind="float64", bits="00000000000000zz"),
    dict(kind="bytes", hex="00 ff"), dict(kind="bytes", hex="0"),
])
def test_malformed_metadata_hex_has_explicit_value_error(node):
    with pytest.raises(ValueError, match="metadata"):
        codec.Metadata().decode(node)


def test_non_text_dtype_kind_has_explicit_value_error():
    bad = codec.encode_dtype(np.dtype("f8"))
    bad["node"]["kind"] = []
    with pytest.raises(ValueError, match="node fields"):
        codec.decode_dtype(bad)


def test_plain_kind_cannot_smuggle_structured_or_noncanonical_dtype():
    for code in ("f8", "<f8, <f8", "<i04"):
        bad = codec.encode_dtype(np.dtype("f8"))
        bad["node"]["code"] = code
        with pytest.raises((ValueError, TypeError)):
            codec.decode_dtype(bad)


def test_duplicate_fields_and_unbounded_subarrays_are_rejected():
    bad = codec.encode_dtype(np.dtype([("x", "i8"), ("y", "i8")]))
    bad["node"]["fields"][1]["name"] = "x"
    with pytest.raises(ValueError, match="name/offset"):
        codec.decode_dtype(bad)
    bad = codec.encode_dtype(np.dtype(("f8", (2,))))
    bad["node"]["shape"] = [1] * 33
    with pytest.raises(ValueError, match="shape"):
        codec.decode_dtype(bad)


def leaf(value):
    return runtime.load_tool(runtime.ROOT, "night168_consumer").full_value(value)


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def test_actual_snapshot_layout_dtype_is_retained_without_financial_import(tmp_path):
    path = runtime.ROOT / "src/quantbt/metrics/reporting/snapshots.py"
    spec = importlib.util.spec_from_file_location("_pure_snapshot_source", path)
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    @dataclass(frozen=True)
    class Snapshot(source.SnapshotValue):
        values: object

        def __post_init__(self):
            self._seal_arrays()

    data = np.frombuffer(np.array([1., -0., np.nan], dtype=">f8").tobytes(), dtype=">f8")
    snapshot = Snapshot(data)
    snapshot.validate_snapshot()
    captured = runtime.FullCodec(leaf).encode(snapshot)
    assert not runtime.incomplete(captured)
    descriptors = [n["numpy_dtype"] for n in nodes(captured) if "numpy_dtype" in n]
    assert descriptors and codec.decode_dtype(descriptors[0]) == data.dtype
    assert "_snapshot_layout" in captured["value"]
    record = runtime.retain_full(tmp_path, "snapshot", snapshot, leaf, limit=256 * 1024)
    assert record["status"] == "FULL_OUTPUT_RETAINED"
    snapshot.validate_snapshot()
    assert not data.flags.writeable


def test_full_codec_keeps_other_fields_when_dtype_metadata_is_unsupported(tmp_path):
    @dataclass
    class Result:
        values: object
        dtype: object
    result = Result(np.array([1., 2.]), np.dtype("i4", metadata=dict(unsafe=object())))
    with pytest.raises(ValueError, match="incomplete"):
        runtime.retain_full(tmp_path, "unsupported", result, leaf, limit=256 * 1024)
    assert (tmp_path / "unsupported.json.gz").is_file()
    assert json.loads((tmp_path / "unsupported-manifest.json").read_bytes())["status"] == "FAIL_RETAINED"
