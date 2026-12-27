"""Pure hand-built FullCodec goldens; no producers, engines or actual_result.

Source authored during the live renderer. Execution requires the later sealed
codec roster/admission; this file does not itself authorize running anything.
"""
import ast
from dataclasses import fields
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2, OptionBacktestResult
from quantbt.core.intrabar_reference import IntrabarFill, IntrabarFillReason
from quantbt.core.orders import Fill
from quantbt.core.schema import OrderSide, LiquiditySide
from tools.q121_runtime.domain166_result_codec import (
    ResultCodecError, TRANSPORT_CONSTRUCTION, capture_result, decode_result,
)
from tools.q121_runtime.runtime_installed import FullCodec
from tools.q121_runtime.night168_consumer import full_value


BASE_FIELDS = frozenset((
    "equity returns positions closes symbols initial_capital leverage liquidated "
    "liquidation_bar orders fills trades fees funding margin diagnostics metadata"
).split())
OPTION_FIELDS = frozenset((
    "fills_report packages_report cash_report marks_report greeks_report settlements_report "
    "margin_report attribution_report hedge_report option_equity combined_equity "
    "combined_returns run_manifest"
).split())


def encode(result):
    return FullCodec(full_value).encode(result)


def empty_frame():
    return pd.DataFrame(index=pd.Index([], dtype="object", name="rows"),
                        columns=pd.Index([], dtype="object", name="columns"))


def handmade(options=False, unit="ns", timezone="UTC"):
    ticks = np.array([0, 1, 2], dtype=np.int64)
    index = pd.DatetimeIndex(ticks.view(f"datetime64[{unit}]"), name="clock", freq=None)
    if timezone is not None:
        index = index.tz_localize("UTC").tz_convert(timezone)
    bits = np.array([0x8000000000000000, 0x7FF8000000000042,
                     0x7FF0000000000000], dtype=np.uint64).view(np.float64)
    shared = {"tag": "captured"}
    cells = np.empty(3, dtype=object)
    cells[0], cells[1], cells[2] = shared, shared, [shared]
    report = pd.DataFrame({"clock": np.array([2**60 + 1, 2**60 + 3, 2**60 + 5], dtype=np.int64),
                           "flags": np.array([0, 2**17, 2**31], dtype=np.uint32),
                           "cells": cells, "bits": bits}, index=index, copy=False)
    report.attrs["owner"] = shared
    equity = pd.Series(bits.copy(), index=index, name="equity", copy=False)
    returns = pd.Series(np.array([-0.0, 0.1, 0.2]), index=index, name="returns")
    positions = pd.DataFrame({"X": np.array([1, 0, -1], dtype=np.int8)}, index=index)
    closes = pd.DataFrame({"X": np.array([100, 101, 102], dtype=np.float32)}, index=index)
    fill = Fill(timestamp=2**60 + 7, symbol="X", side=OrderSide.BUY, qty=1.0,
                price=100.0, liquidity=LiquiditySide.MAKER, metadata=shared)
    intrabar = IntrabarFill(1, 2, index[1], -1, 2.0, 101.0, 0.1,
                           IntrabarFillReason.STOP_LOSS)
    symbols = ["X"]
    metadata = {"shared": shared, "again": shared, "distinct": dict(shared),
                "objects": cells, "report": report, "symbols": symbols,
                "list": [shared], "tuple": (shared,), ("tuple", 2): "key",
                "nulls": [None, pd.NA, pd.NaT], "bytes": b"\x00\xff",
                "nonfinite": [-0.0, float("nan"), float("inf"), -float("inf")],
                "large": 2**60 + 1}
    cls = OptionBacktestResult if options else BacktestResultV2
    kwargs = dict(equity=equity, returns=returns, positions=positions, closes=closes,
                  symbols=symbols, initial_capital=10000.0, leverage=3.0,
                  liquidated=False, liquidation_bar=2**60 + 9, orders=(),
                  fills=(fill, intrabar, fill), trades=[], fees=returns,
                  funding=returns, margin=report, diagnostics=report, metadata=metadata)
    if options:
        kwargs.update({n: report for n in OPTION_FIELDS if n.endswith("_report")})
        kwargs.update(option_equity=equity, combined_equity=equity,
                      combined_returns=returns, run_manifest={"symbols": symbols, "owner": shared})
    result = cls(**kwargs)
    if options:
        result.metadata["run_manifest"] = result.run_manifest
        result.metadata["captured_no_repair"] = True
        del result.metadata["hedge_report"]
    return result


def graphs(wire):
    if type(wire) is dict:
        if "$id" in wire:
            yield wire
        for item in wire.values():
            yield from graphs(item)
    elif type(wire) in (list, tuple):
        for item in wire:
            yield from graphs(item)


def array_node(wire):
    return next(n for n in graphs(wire) if n["type"] == "numpy.ndarray"
                and "bytes_base64" in n["value"])


@pytest.mark.parametrize("options", (False, True))
def test_complete_public_fields_bytes_types_and_aliases(options):
    original = handmade(options)
    restored = decode_result(encode(original))
    expected = BASE_FIELDS | OPTION_FIELDS if options else BASE_FIELDS
    assert len(expected) == (30 if options else 17)
    assert {f.name for f in fields(restored)} == expected == set(vars(restored))
    assert type(restored) is type(original)
    for name in expected:
        a, b = getattr(original, name), getattr(restored, name)
        assert type(a) is type(b)
        if isinstance(a, (pd.DataFrame, pd.Series)):
            assert a.equals(b)
            if isinstance(a, pd.Series):
                assert a.to_numpy().tobytes() == b.to_numpy().tobytes()
            else:
                for i in range(a.shape[1]):
                    if a.iloc[:, i].dtype != object:
                        assert a.iloc[:, i].to_numpy().tobytes() == b.iloc[:, i].to_numpy().tobytes()
    assert restored.liquidation_bar == 2**60 + 9
    assert restored.fills[0].timestamp == 2**60 + 7
    assert restored.fills[0] is restored.fills[2]
    assert type(restored.fills[0]) is Fill and type(restored.fills[1]) is IntrabarFill
    assert restored.fills[0].side is OrderSide.BUY
    assert restored.fills[0].liquidity is LiquiditySide.MAKER
    assert restored.fills[1].reason is IntrabarFillReason.STOP_LOSS
    shared = restored.metadata["shared"]
    assert shared is restored.metadata["again"] is restored.fills[0].metadata
    assert shared is not restored.metadata["distinct"] and shared == restored.metadata["distinct"]
    assert type(restored.metadata["list"]) is list and type(restored.metadata["tuple"]) is tuple
    assert restored.metadata["list"][0] is restored.metadata["tuple"][0] is shared
    assert restored.metadata[("tuple", 2)] == "key"
    cells = restored.metadata["objects"]
    assert cells[0] is cells[1] is cells[2][0] is shared
    assert restored.margin.iloc[0, 2] is restored.margin.iloc[1, 2] is shared
    assert restored.margin.attrs["owner"] is shared
    assert restored.margin is restored.diagnostics is restored.metadata["report"]
    assert restored.equity.index is restored.positions.index is restored.margin.index
    assert restored.returns is restored.fees is restored.funding
    assert restored.metadata["symbols"] is restored.symbols
    if options:
        assert restored.margin is restored.margin_report is restored.packages_report
        assert restored.metadata["run_manifest"] is restored.run_manifest
        assert restored.run_manifest["symbols"] is restored.symbols
        assert restored.option_equity is restored.combined_equity is restored.equity
        assert "hedge_report" not in restored.metadata


def test_no_post_init_report_or_normalization_callbacks(monkeypatch):
    wire = encode(handmade(True))
    def forbidden(*args, **kwargs):
        raise AssertionError("transport invoked a callback")
    for cls in (BacktestResultV2, OptionBacktestResult, Fill):
        monkeypatch.setattr(cls, "__post_init__", forbidden)
    monkeypatch.setattr(BacktestResultV2, "full_report", forbidden)
    restored = decode_result(wire)
    assert "no-post-init" in TRANSPORT_CONSTRUCTION
    assert "hedge_report" not in restored.metadata


def test_fresh_mutable_ownership_per_decode():
    original = handmade(True)
    wire = encode(original)
    a, b = decode_result(wire), decode_result(wire)
    assert a is not b and a.metadata is not b.metadata
    assert a.fills[0].metadata is not b.fills[0].metadata
    a.metadata["shared"]["tag"] = "changed"
    a.equity.iloc[0] = 7
    a.margin.iloc[0, 0] = 0
    a.symbols.append("Y")
    assert b.metadata["shared"]["tag"] == original.metadata["shared"]["tag"] == "captured"
    assert np.signbit(b.equity.iloc[0]) and np.signbit(original.equity.iloc[0])
    assert b.margin.iloc[0, 0] == 2**60 + 1
    assert b.symbols == original.symbols == ["X"]


@pytest.mark.parametrize("unit", ("ns", "us", "ms", "s"))
@pytest.mark.parametrize("timezone", (None, "UTC"))
def test_integer_ticks_units_and_naive_versus_utc(unit, timezone):
    original = handmade(unit=unit, timezone=timezone)
    restored = decode_result(encode(original))
    index = restored.equity.index
    assert index.unit == unit and str(index.tz) == str(original.equity.index.tz)
    assert index.asi8.tobytes() == original.equity.index.asi8.tobytes()
    assert index.name == "clock" and index.freq is None
    assert restored.fills[1].timestamp == original.fills[1].timestamp
    assert restored.margin["clock"].dtype == np.dtype("int64")
    assert restored.margin["flags"].dtype == np.dtype("uint32")


def test_nulls_nonfinite_and_primitive_bytes():
    result = decode_result(encode(handmade()))
    nulls = result.metadata["nulls"]
    assert nulls[0] is None and nulls[1] is pd.NA and nulls[2] is pd.NaT
    zero, nan, pos, neg = result.metadata["nonfinite"]
    assert zero == 0 and np.signbit(zero) and np.isnan(nan)
    assert pos == float("inf") and neg == -float("inf")
    assert result.metadata["bytes"] == b"\x00\xff" and result.metadata["large"] == 2**60 + 1


@pytest.mark.parametrize("enum", (IntrabarFillReason, OrderSide, LiquiditySide))
def test_every_trusted_enum_member(enum):
    result = handmade()
    result.metadata["members"] = list(enum)
    restored = decode_result(encode(result))
    assert all(a is b for a, b in zip(restored.metadata["members"], enum))


def test_empty_named_state_and_recoverable_range_index():
    result = handmade()
    result.metadata["empty"] = empty_frame()
    result.metadata["empty_series"] = pd.Series([], dtype="uint32", index=pd.Index([], dtype="int64"), name="empty")
    result.metadata["empty_clock"] = pd.DatetimeIndex([], dtype="datetime64[us]", name="empty")
    result.metadata["range_up"] = pd.RangeIndex(3, 7, name="up")
    result.metadata["range_down"] = pd.RangeIndex(4, 0, -1, name="down")
    restored = decode_result(encode(result)).metadata
    assert restored["empty"].equals(result.metadata["empty"])
    assert restored["empty_series"].dtype == np.dtype("uint32")
    assert restored["empty_clock"].unit == "us" and restored["empty_clock"].tz is None
    for name in ("range_up", "range_down"):
        assert type(restored[name]) is pd.RangeIndex
        assert (restored[name].start, restored[name].stop, restored[name].step) == (
            result.metadata[name].start, result.metadata[name].stop, result.metadata[name].step)


@pytest.mark.parametrize("index", (pd.RangeIndex(0), pd.RangeIndex(3, 4),
                                   pd.RangeIndex(0, 5, 2), pd.RangeIndex(7, 0, -2)))
def test_ambiguous_range_parameters_require_sidecar(index):
    result = handmade()
    result.metadata["range"] = index
    with pytest.raises(ResultCodecError, match="sidecar"):
        decode_result(encode(result))


def test_frequency_and_storage_layout_are_not_invented():
    result = handmade()
    index = pd.date_range("2025-01-01", periods=3, freq="h", tz="UTC", name="freq")
    result.metadata["clock_with_uncaptured_freq"] = index
    array = np.arange(12, dtype=np.int64)[::2]
    result.metadata["stride"] = array
    result.metadata["distinct_view"] = array.view()
    restored = decode_result(encode(result)).metadata
    assert restored["clock_with_uncaptured_freq"].equals(index)
    assert restored["clock_with_uncaptured_freq"].freq is None
    assert np.array_equal(restored["stride"], array)
    assert restored["stride"].flags.c_contiguous
    assert not np.shares_memory(restored["stride"], restored["distinct_view"])


def test_raw_endian_nan_payload_signed_zero_integers_and_shapes():
    result = handmade()
    arrays = [np.array([-0.0, np.inf, -np.inf], dtype=">f8"),
              np.array([2**63 + 1, 2**64 - 1], dtype="uint64"),
              np.array(2**60 + 1, dtype="int64"), np.empty((0, 3), dtype="float32"),
              np.array([(2**60 + 1, -0.0)], dtype=[("clock", "<i8"), ("value", ">f8")])]
    result.metadata["arrays"] = arrays
    restored = decode_result(encode(result)).metadata["arrays"]
    for a, b in zip(arrays, restored):
        assert a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def test_mutable_backrefs_and_pandas_attrs_mapping_identity():
    result = handmade()
    cycle = []
    cycle.append(cycle)
    mapping = {"cycle": cycle}
    mapping["self"] = mapping
    objects = np.empty(1, dtype=object)
    objects[0] = objects
    result.metadata.update(cycle=cycle, mapping=mapping, objects_cycle=objects,
                           attrs=result.margin.attrs)
    restored = decode_result(encode(result))
    assert restored.metadata["cycle"][0] is restored.metadata["cycle"]
    assert restored.metadata["mapping"]["self"] is restored.metadata["mapping"]
    assert restored.metadata["objects_cycle"][0] is restored.metadata["objects_cycle"]
    assert restored.metadata["attrs"] is restored.margin.attrs


@pytest.mark.parametrize("mode", ("dict", "text", "bytes", "gzip"))
def test_graph_or_single_json_gzip_member_and_sorted_keys(mode):
    wire = encode(handmade(True))
    raw = json.dumps(wire, sort_keys=True, allow_nan=False).encode()
    inputs = {"dict": wire, "text": raw.decode(), "bytes": raw, "gzip": gzip.compress(raw)}
    result = decode_result(inputs[mode])
    assert result.margin is result.packages_report and result.run_manifest["symbols"] is result.symbols


@pytest.mark.parametrize("mutation", ("unknown", "missing_type", "extra_field", "missing_field",
    "capture", "native_capture", "duplicate_id", "dangling", "forward", "enum", "enum_value", "untagged_enum"))
def test_schema_capture_graph_and_enum_rejections(mutation):
    wire = encode(handmade())
    if mutation == "unknown":
        wire["type"] = "untrusted.module.BacktestResultV2"
    elif mutation == "missing_type":
        del wire["type"]
    elif mutation == "extra_field":
        wire["value"]["surprise"] = None
    elif mutation == "missing_field":
        del wire["value"]["fees"]
    elif mutation in ("capture", "native_capture"):
        wire["value"]["capture_errors" if mutation == "capture" else "native_capture_errors"] = {}
    elif mutation == "duplicate_id":
        nodes = list(graphs(wire))
        nodes[-1]["$id"] = nodes[0]["$id"]
    elif mutation == "dangling":
        wire["value"]["equity"] = {"$ref": "999999"}
    elif mutation == "forward":
        wire["value"]["closes"] = {"$ref": wire["$id"] + "999"}
        wire["value"]["trades"] = {"$id": wire["$id"] + "999", "type": "builtins.list", "value": {"items": []}}
    else:
        fill = next(n for n in graphs(wire) if n["type"] == "quantbt.core.orders.Fill")
        if mutation == "enum":
            fill["value"]["side"]["enum"] = "OrderAction"
        elif mutation == "enum_value":
            fill["value"]["side"]["value"] = "hold"
        else:
            fill["value"]["side"] = "buy"
    with pytest.raises(ResultCodecError):
        decode_result(wire)


@pytest.mark.parametrize("mutation", ("dtype", "description", "base64", "hash", "shape", "order", "raw_object"))
def test_malformed_array_rejections(mutation):
    wire = encode(handmade())
    value = array_node(wire)["value"]
    if mutation == "dtype":
        value["dtype"] = "not-a-dtype"
    elif mutation == "description":
        value["dtype_description"] = [["", "<i8"]]
        value["dtype"] = "<f8"
    elif mutation == "base64":
        value["bytes_base64"] = "!" * len(value["bytes_base64"])
    elif mutation == "hash":
        value["sha256"] = "0" * 64
    elif mutation == "shape":
        value["shape"] = [999]
    elif mutation == "order":
        value["order"] = "F"
    else:
        value["dtype"] = "|O"
        value["dtype_description"] = [["", "|O"]]
    with pytest.raises(ResultCodecError):
        decode_result(wire)


@pytest.mark.parametrize("kwargs", ({"max_nodes": 1}, {"max_bytes": 64}, {"max_depth": 1},
    {"max_nodes": -1}, {"max_bytes": True}, {"max_depth": -1}))
def test_resource_bounds(kwargs):
    with pytest.raises(ResultCodecError):
        decode_result(encode(handmade()), **kwargs)


def test_shape_bomb_is_rejected_before_buffer_allocation():
    wire = encode(handmade())
    array_node(wire)["value"]["shape"] = [2**60, 2**60]
    with pytest.raises(ResultCodecError, match="dimension|limit"):
        decode_result(wire)


@pytest.mark.parametrize("suffix", (
    b"trailing",
    pytest.param(gzip.compress(b"{}", mtime=0), id="second-gzip-member"),
))
def test_gzip_trailing_multimember_and_truncation_rejected(suffix):
    packet = gzip.compress(json.dumps(encode(handmade()), allow_nan=False).encode())
    for invalid in (packet + suffix, packet[:-4]):
        with pytest.raises(ResultCodecError):
            decode_result(invalid)


def test_duplicate_json_keys_nonfinite_and_untagged_leaf_rejected():
    for invalid in ('{"type":null,"type":null}', '{"x":NaN}', {"value": []}):
        with pytest.raises(ResultCodecError):
            decode_result(invalid)


def test_temporal_leaf_cannot_request_current_time():
    wire = encode(handmade())
    node = next(n for n in graphs(wire) if n["type"] == "quantbt.core.intrabar_reference.IntrabarFill")
    node["value"]["timestamp"]["iso8601"] = "now"
    with pytest.raises(ResultCodecError, match="ISO temporal"):
        decode_result(wire)


def test_immutable_cycle_and_missing_object_leaf_type_rejected():
    result = handmade()
    result.metadata["bad"] = (1, 2)
    wire = encode(result)
    node = next(n for n in graphs(wire) if n["type"] == "builtins.tuple" and n["value"]["items"] == [1, 2])
    node["value"]["items"] = [{"$ref": node["$id"]}]
    with pytest.raises(ResultCodecError, match="immutable-cycle"):
        decode_result(wire)
    wire = encode(handmade())
    objects = next(n for n in graphs(wire) if n["type"] == "numpy.ndarray" and "items" in n["value"])
    objects["value"]["items"][0] = {"untyped": 1}
    with pytest.raises(ResultCodecError, match="leaf type"):
        decode_result(wire)


def test_extension_dtype_and_pandas_shape_clock_mismatch_rejected():
    for mutation in ("extension", "length", "unit", "timezone"):
        wire = encode(handmade())
        if mutation in ("extension", "length"):
            node = next(n for n in graphs(wire) if n["type"] == "pandas.core.frame.DataFrame")
            if mutation == "extension":
                node["value"]["extension_metadata"][0] = {"ordered": True}
            else:
                node["value"]["dtypes"].pop()
        else:
            node = next(n for n in graphs(wire) if n["type"] == "pandas.core.indexes.datetimes.DatetimeIndex")
            node["value"][mutation] = "bad"
        with pytest.raises(ResultCodecError):
            decode_result(wire)


def test_source_stays_closed_and_focused():
    path = Path(__file__).resolve().parents[2] / "tools/q121_runtime/domain166_result_codec.py"
    source = path.read_text()
    tree = ast.parse(source)
    assert len(source.splitlines()) < 1000
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert node.end_lineno - node.lineno < 150
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"eval", "exec", "__import__"}
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            assert not any(m and ("pickle" in m or "importlib" in m or "endpoint" in m) for m in modules)


@pytest.mark.parametrize("index",(pd.RangeIndex(0),pd.RangeIndex(3,4),pd.RangeIndex(0,5,2),pd.RangeIndex(7,0,-2)))
def test_versioned_custody_preserves_ambiguous_range_parameters(index):
    original = handmade()
    original.metadata["range"] = index
    original.metadata["empty_default"] = pd.DataFrame()
    original.metadata["empty_series"] = pd.Series([],dtype=float)
    restored = decode_result(capture_result(original))
    actual = restored.metadata["range"]
    assert type(actual) is pd.RangeIndex
    assert (actual.start,actual.stop,actual.step,actual.name) == (index.start,index.stop,index.step,index.name)
    assert type(restored.metadata["empty_default"].index) is pd.RangeIndex
    assert type(restored.metadata["empty_default"].columns) is pd.RangeIndex
    assert restored.metadata["empty_series"].equals(original.metadata["empty_series"])


@pytest.mark.parametrize("unit",("ns","us","ms","s"))
@pytest.mark.parametrize("timezone",(None,"UTC"))
def test_versioned_frequency_custody_and_timezone_columns(unit,timezone):
    original = handmade()
    index = pd.date_range("2025-01-01",periods=3,freq="h",tz=timezone,name="time").as_unit(unit)
    temporal = pd.Series(index,index=index,name="timestamp")
    frame = pd.DataFrame({"timestamp":temporal},index=index)
    original.metadata.update(clock=index,temporal=temporal,temporal_frame=frame,clock_alias=index)
    restored = decode_result(capture_result(original)).metadata
    actual = restored["clock"]
    assert actual is restored["clock_alias"] and actual.freqstr == index.freqstr
    assert actual.unit == unit and actual.asi8.tobytes() == index.asi8.tobytes()
    pd.testing.assert_series_equal(restored["temporal"],temporal)
    pd.testing.assert_frame_equal(restored["temporal_frame"],frame)


@pytest.mark.parametrize("fault",("missing","extra","type","range","frequency","version"))
def test_index_custody_cannot_be_guessed_or_diverge_from_values(fault):
    result = handmade()
    result.metadata["range"] = pd.RangeIndex(0,5,2)
    result.metadata["clock"] = pd.date_range("2025-01-01",periods=3,freq="h",tz="UTC")
    wire = capture_result(result)
    key = next(k for k,r in wire["index_custody"].items() if r["type"].endswith("RangeIndex"))
    if fault == "missing": del wire["index_custody"][key]
    elif fault == "extra": wire["index_custody"]["999999"] = dict(wire["index_custody"][key])
    elif fault == "type": wire["index_custody"][key]["type"] = "builtins.range"
    elif fault == "range": wire["index_custody"][key]["stop"] = 0
    elif fault == "version": wire["schema"] = "unknown"
    else:
        clock = next(k for k,r in wire["index_custody"].items() if r.get("frequency") == "h")
        wire["index_custody"][clock]["frequency"] = "D"
    with pytest.raises(ResultCodecError): decode_result(wire)


def test_versioned_wrapper_keeps_aliases_and_repeated_decodes_independent():
    original = handmade(True)
    wire = capture_result(original)
    a,b = decode_result(wire),decode_result(wire)
    assert a.symbols is a.run_manifest["symbols"]
    assert a.margin is a.packages_report and a.margin.attrs is a.metadata["report"].attrs
    a.metadata["shared"]["tag"] = "changed"
    assert b.metadata["shared"]["tag"] == original.metadata["shared"]["tag"] == "captured"
