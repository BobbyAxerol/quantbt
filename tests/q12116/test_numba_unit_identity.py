"""Prospective cold identity tests; no account, optimizer, native or JIT calls.

Load only the source file, never the optimization package facade. These tests
are authored for a separately admitted cold run, not runtime/financial proof.
"""

import ast
import builtins
from collections import UserDict
import hashlib
import importlib.util
from pathlib import Path
import struct

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/quantbt/optimization/numba_unit_identity.py"
FIELDS = (
    "timestamps_ns", "symbols", "highs", "lows", "closes", "target_units",
    "funding_rates", "is_funding_bar", "leverages", "fee_rates", "contract_sizes",
    "min_qtys", "min_notionals", "qty_step", "tradable", "init_capital",
    "maint_ratio", "slippage", "use_funding", "output_kind", "trading_days",
    "retain_attribution",
    "base_currency",
)
FLOAT_ARRAY_FIELDS = (
    "highs", "lows", "closes", "target_units", "funding_rates", "leverages",
    "fee_rates", "contract_sizes", "min_qtys", "min_notionals", "qty_step",
)
ARRAY_FIELDS = ("timestamps_ns", *FLOAT_ARRAY_FIELDS, "is_funding_bar", "tradable")


def load_identity():
    spec = importlib.util.spec_from_file_location("_q12116_numba_unit_identity_cold", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


identity = load_identity()


def request(*, bars=5, symbols=("AAA", "BBB")):
    count = len(symbols)
    shape = (bars, count)
    matrix = np.arange(bars * count, dtype=np.float64).reshape(shape)
    return dict(
        timestamps_ns=np.arange(bars, dtype=np.int64) * 60_000_000_000 + 1_700_000_000_000_000_000,
        symbols=symbols,
        highs=matrix + 3.0,
        lows=matrix + 1.0,
        closes=matrix + 2.0,
        target_units=matrix / 10.0,
        funding_rates=np.full(shape, 0.0001, dtype=np.float64),
        is_funding_bar=np.zeros(bars, dtype=np.bool_),
        leverages=np.full(count, 2.0, dtype=np.float64),
        fee_rates=np.full(count, 0.001, dtype=np.float64),
        contract_sizes=np.ones(count, dtype=np.float64),
        min_qtys=np.zeros(count, dtype=np.float64),
        min_notionals=np.zeros(count, dtype=np.float64),
        qty_step=np.full(count, 0.01, dtype=np.float64),
        tradable=np.ones(shape, dtype=np.bool_),
        init_capital=1_000.0,
        maint_ratio=0.005,
        slippage=0.001,
        use_funding=True,
        output_kind="scalar_score",
        trading_days=252,
        retain_attribution=False,
        base_currency="USD",
    )


def raw_bytes(array):
    # Only tiny test fixtures use materialized bytes; production must stream.
    if not array.nbytes:
        return b""
    with memoryview(array) as view:
        with view.cast("B") as raw:
            return bytes(raw)


def reference_digest(inputs):
    """Independent tiny-fixture encoder pins the complete V1 wire grammar."""
    def frame(payload):
        return struct.pack(">Q", len(payload)) + payload

    def uint(value):
        return frame(struct.pack(">Q", value))

    def encode(value):
        if value is None:
            return frame(b"none")
        if type(value) is np.ndarray:
            return b"".join((
                frame(b"ndarray"), frame(value.dtype.str.encode("ascii")),
                uint(value.ndim), *(uint(size) for size in value.shape),
                frame(raw_bytes(value)),
            ))
        if type(value) in (tuple, list):
            return b"".join((frame(b"symbols"), uint(len(value)), *(
                frame(symbol.encode("utf-8", "surrogatepass")) for symbol in value
            )))
        if type(value) is float:
            return frame(b"float64") + frame(struct.pack(">d", value))
        if isinstance(value, np.generic):
            return frame(b"numpy_scalar") + frame(value.dtype.str.encode("ascii")) + frame(value.tobytes())
        if type(value) is bool:
            return frame(b"bool") + frame(bytes((int(value),)))
        if type(value) is int:
            size = (abs(value).bit_length() + 7) // 8
            return frame(b"positive_int" if value >= 0 else b"negative_int") + frame(abs(value).to_bytes(size, "big"))
        assert type(value) is str
        return frame(b"text") + frame(value.encode("utf-8", "surrogatepass"))

    wire = b"".join((
        frame(b"quantbt.actual_work.numba_units.request.v1"),
        frame(b"numba_units_v2;close_targets;opening_equity_only;executable_from_bar_1"),
        uint(23), *(frame(name.encode("ascii")) + encode(inputs[name]) for name in FIELDS),
    ))
    return hashlib.sha256(wire).hexdigest()


@pytest.mark.parametrize("output_kind,days", [("scalar_score", 252), ("full_result", None)])
def test_v1_closed_structure_matches_independent_tiny_encoder(output_kind, days):
    inputs = request()
    inputs.update(output_kind=output_kind, trading_days=days)
    result = identity.numba_unit_request_digest(inputs)
    assert type(result) is str and len(result) == 64
    assert set(result) <= set("0123456789abcdef")
    assert result == reference_digest(inputs)
    assert identity.numba_unit_request_digest(dict(reversed(tuple(inputs.items())))) == result
    inputs["symbols"] = list(inputs["symbols"])
    assert identity.numba_unit_request_digest(inputs) == result


@pytest.mark.parametrize("name", ARRAY_FIELDS)
def test_every_array_full_content_including_middle_is_identity(name):
    inputs = request()
    before = identity.numba_unit_request_digest(inputs)
    raw = inputs[name].view(np.uint8).reshape(-1)
    raw[len(raw) // 2] ^= np.uint8(1)
    assert identity.numba_unit_request_digest(inputs) != before


def test_middle_clock_mutation_with_same_endpoints_is_not_a_summary_signature():
    inputs = request()
    before = identity.numba_unit_request_digest(inputs)
    endpoints = tuple(inputs["timestamps_ns"][[0, -1]])
    inputs["timestamps_ns"][2] += 1
    assert tuple(inputs["timestamps_ns"][[0, -1]]) == endpoints
    assert identity.numba_unit_request_digest(inputs) != before


@pytest.mark.parametrize("name,value", [
    ("symbols", ("BBB", "AAA")), ("init_capital", 1_001.0),
    ("maint_ratio", 0.006), ("slippage", 0.002), ("use_funding", False),
    ("trading_days", 365), ("retain_attribution", True), ("base_currency", "USDT"),
])
def test_symbol_order_config_calendar_and_retention_are_identity(name, value):
    inputs = request()
    before = identity.numba_unit_request_digest(inputs)
    inputs[name] = value
    assert identity.numba_unit_request_digest(inputs) != before


def test_full_and_scalar_outputs_have_distinct_identity():
    inputs = request()
    before = identity.numba_unit_request_digest(inputs)
    inputs.update(output_kind="full_result", trading_days=None)
    assert identity.numba_unit_request_digest(inputs) != before


@pytest.mark.parametrize("name", ["min_qtys", "min_notionals", "tradable"])
def test_none_is_not_an_explicit_minimum_vector_or_tradability_mask(name):
    inputs = request()
    before = identity.numba_unit_request_digest(inputs)
    inputs[name] = None
    assert identity.numba_unit_request_digest(inputs) != before
    assert identity.numba_unit_request_digest(inputs) == reference_digest(inputs)


@pytest.mark.parametrize("name", FLOAT_ARRAY_FIELDS)
@pytest.mark.parametrize("left,right", [
    (0x0000000000000000, 0x8000000000000000),
    (0x7FF0000000000000, 0xFFF0000000000000),
    (0x7FF8000000000001, 0x7FF8000000000002),
    (0x7FF0000000000001, 0x7FF8000000000001),
    (0x7FF8000000000001, 0xFFF8000000000001),
])
def test_float_array_signed_zero_infinities_and_nan_payload_bits_survive(name, left, right):
    inputs = request()
    words = inputs[name].view(np.uint64).reshape(-1)
    middle = len(words) // 2
    words[middle] = np.uint64(left)
    before = raw_bytes(inputs[name])
    first = identity.numba_unit_request_digest(inputs)
    assert raw_bytes(inputs[name]) == before
    words[middle] = np.uint64(right)
    before = raw_bytes(inputs[name])
    assert identity.numba_unit_request_digest(inputs) != first
    assert raw_bytes(inputs[name]) == before


@pytest.mark.parametrize("name", ["init_capital", "maint_ratio", "slippage"])
def test_scalar_signed_zero_is_not_normalized(name):
    inputs = request()
    inputs[name] = 0.0
    before = identity.numba_unit_request_digest(inputs)
    inputs[name] = -0.0
    assert identity.numba_unit_request_digest(inputs) != before


@pytest.mark.parametrize("name", ["is_funding_bar", "tradable"])
def test_bool_array_storage_bits_are_hashed_not_reconstructed_from_truth(name):
    inputs = request()
    raw = inputs[name].view(np.uint8).reshape(-1)
    raw[len(raw) // 2] = 1
    first = identity.numba_unit_request_digest(inputs)
    raw[len(raw) // 2] = 2
    assert bool(inputs[name].reshape(-1)[len(raw) // 2]) is True
    assert identity.numba_unit_request_digest(inputs) != first
    assert raw[len(raw) // 2] == 2


@pytest.mark.parametrize("left,right", [
    (("AB", "C"), ("A", "BC")),
    (("A|B", "C"), ("A", "B|C")),
    (("A\x00", "B"), ("A", "\x00B")),
    (("\u00e9", "B"), ("e\u0301", "B")),
])
def test_symbol_length_framing_and_no_unicode_normalization(left, right):
    first, second = request(symbols=left), request(symbols=right)
    for name in ARRAY_FIELDS:
        assert raw_bytes(first[name]) == raw_bytes(second[name])
    assert identity.numba_unit_request_digest(first) != identity.numba_unit_request_digest(second)


def test_readonly_contiguous_views_are_accepted_and_sources_remain_unchanged():
    inputs = request()
    result = identity.numba_unit_request_digest(inputs)
    originals = {name: inputs[name] for name in ARRAY_FIELDS}
    inputs["symbols"] = list(inputs["symbols"])
    for name in ARRAY_FIELDS:
        inputs[name] = originals[name].view()
        inputs[name].flags.writeable = False
    before = {
        name: (id(inputs[name]), inputs[name].dtype, inputs[name].shape,
               inputs[name].strides, inputs[name].flags.writeable, raw_bytes(inputs[name]))
        for name in ARRAY_FIELDS
    }
    keys, symbols = tuple(inputs), tuple(inputs["symbols"])
    assert identity.numba_unit_request_digest(inputs) == result
    assert tuple(inputs) == keys and tuple(inputs["symbols"]) == symbols
    for name in ARRAY_FIELDS:
        array = inputs[name]
        assert (id(array), array.dtype, array.shape, array.strides,
                array.flags.writeable, raw_bytes(array)) == before[name]
        assert originals[name].flags.writeable


def test_identity_does_not_add_financial_or_calendar_validation():
    inputs = request()
    inputs.update(init_capital=-1.0, maint_ratio=-2.0, slippage=-3.0)
    inputs["timestamps_ns"][:] = -1
    inputs["closes"][:] = np.nan
    inputs["target_units"][:] = np.inf
    inputs["leverages"][:] = -np.inf
    inputs["fee_rates"][:] = -1.0
    assert identity.numba_unit_request_digest(inputs) == reference_digest(inputs)


def test_zero_bar_shapes_have_an_exact_empty_content_identity_without_running_an_engine():
    inputs = request(bars=0)
    assert identity.numba_unit_request_digest(inputs) == reference_digest(inputs)


@pytest.mark.parametrize("name", FIELDS)
def test_every_field_is_required(name):
    inputs = request()
    del inputs[name]
    with pytest.raises(ValueError, match="fields"):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("name,value", [
    ("n_bars", 5), ("n_syms", 2), ("attribution", None), ("schema_version", 1),
])
def test_extra_fields_are_not_ignored(name, value):
    inputs = request()
    inputs[name] = value
    with pytest.raises(ValueError, match="fields"):
        identity.numba_unit_request_digest(inputs)


def test_exact_dict_and_exact_string_keys_are_required():
    class DictSubclass(dict):
        pass

    class StringSubclass(str):
        pass

    inputs = request()
    for bad in (UserDict(inputs), DictSubclass(inputs), tuple(inputs.items())):
        with pytest.raises(TypeError, match="exact dict"):
            identity.numba_unit_request_digest(bad)
    inputs[StringSubclass("symbols")] = inputs.pop("symbols")
    with pytest.raises(TypeError, match="field names"):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("symbols", [
    "AAA", {"AAA", "BBB"}, {"AAA": 1, "BBB": 2}, np.array(["AAA", "BBB"]),
    (), [], ("AAA", "AAA"), ("", "BBB"), (1, "BBB"), (np.str_("AAA"), "BBB"),
])
def test_symbols_reject_unordered_empty_duplicate_or_coerced_values(symbols):
    inputs = request()
    inputs["symbols"] = symbols
    with pytest.raises((TypeError, ValueError)):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("name", ARRAY_FIELDS)
@pytest.mark.parametrize("kind", ["list", "subclass", "wrong_dtype", "shape", "strided", "reverse"])
def test_arrays_require_exact_native_dtype_shape_and_contiguous_storage(name, kind):
    class ArraySubclass(np.ndarray):
        pass

    inputs = request()
    array = inputs[name]
    if kind == "list":
        bad = array.tolist()
    elif kind == "subclass":
        bad = array.view(ArraySubclass)
    elif kind == "wrong_dtype":
        dtype = np.uint8 if array.dtype == np.dtype(np.bool_) else np.float32
        bad = array.astype(dtype)
    elif kind == "shape":
        bad = array.reshape((array.size, 1))
    elif kind == "strided":
        storage = np.empty((array.shape[0] * 2, *array.shape[1:]), dtype=array.dtype)
        bad = storage[::2]
        bad[...] = array
        assert bad.shape == array.shape and not bad.flags.c_contiguous
    else:
        bad = array[::-1]
        assert not bad.flags.c_contiguous
    inputs[name] = bad
    with pytest.raises((TypeError, ValueError), match=name):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("name", ("timestamps_ns", *FLOAT_ARRAY_FIELDS))
def test_foreign_endian_arrays_are_rejected_without_silent_native_cast(name):
    inputs = request()
    inputs[name] = inputs[name].astype(inputs[name].dtype.newbyteorder("S"))
    assert not inputs[name].dtype.isnative
    before = raw_bytes(inputs[name])
    with pytest.raises(TypeError, match=name):
        identity.numba_unit_request_digest(inputs)
    assert raw_bytes(inputs[name]) == before


@pytest.mark.parametrize("name", ARRAY_FIELDS)
def test_dtype_metadata_is_not_silently_erased(name):
    inputs = request()
    inputs[name] = inputs[name].view(np.dtype(inputs[name].dtype, metadata={"foreign": True}))
    with pytest.raises(TypeError, match=name):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("name", ("highs", "lows", "closes", "target_units", "funding_rates", "tradable"))
def test_fortran_matrices_are_not_silently_copied(name):
    inputs = request()
    inputs[name] = np.asfortranarray(inputs[name])
    assert inputs[name].flags.f_contiguous and not inputs[name].flags.c_contiguous
    with pytest.raises(ValueError, match="C-contiguous"):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("name", ["init_capital", "maint_ratio", "slippage"])
@pytest.mark.parametrize("value", [True, "1.0", np.bool_(True), None, float("nan"), float("inf"),
    -float("inf"), np.float32("nan"), 1 << 64, -(1 << 63) - 1])
def test_config_numbers_reject_non_numeric_nonfinite_or_unbounded_values(name, value):
    inputs = request()
    inputs[name] = value
    with pytest.raises((TypeError, ValueError), match=name):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("name", ["init_capital", "maint_ratio", "slippage"])
@pytest.mark.parametrize("value", [0, 1, -1, 1 << 63, (1 << 64) - 1, -(1 << 63),
    np.int64(1), np.uint64((1 << 64) - 1), np.float32(1), np.float64(1), -0., np.float32(-0.)])
def test_actual_config_scalar_forms_are_retained_without_coercion(name, value):
    inputs = request(); inputs[name] = value
    assert identity.numba_unit_request_digest(inputs) == reference_digest(inputs)
    assert inputs[name] is value


def test_same_numeric_value_with_different_executable_scalar_types_has_distinct_identity():
    digests = []
    for value in (1, 1., np.int32(1), np.int64(1), np.uint64(1), np.float32(1), np.float64(1)):
        inputs = request(); inputs["init_capital"] = value
        digests.append(identity.numba_unit_request_digest(inputs))
    assert len(set(digests)) == len(digests)


@pytest.mark.parametrize("name", ["use_funding", "retain_attribution"])
@pytest.mark.parametrize("value", [0, 1, "true", None, np.bool_(True)])
def test_flags_require_exact_booleans(name, value):
    inputs = request()
    inputs[name] = value
    with pytest.raises(TypeError, match=name):
        identity.numba_unit_request_digest(inputs)


@pytest.mark.parametrize("output_kind,days", [
    ("scalar_score", None), ("scalar_score", True), ("scalar_score", 252.0),
    ("scalar_score", np.int64(252)), ("scalar_score", "252"),
    ("scalar_score", 0), ("scalar_score", -1), ("full_result", 252),
    ("full_result", False), (" full_result", None), ("FULL_RESULT", None),
    ("summary", None), (np.str_("scalar_score"), 252), (None, None),
])
def test_output_kind_and_calendar_are_closed_and_not_coerced(output_kind, days):
    inputs = request()
    inputs.update(output_kind=output_kind, trading_days=days)
    with pytest.raises((TypeError, ValueError)):
        identity.numba_unit_request_digest(inputs)


def test_invalid_structure_is_rejected_before_hashing(monkeypatch):
    def forbidden_hash(*args, **kwargs):
        raise AssertionError("invalid requests must not begin hashing")

    monkeypatch.setattr(identity.hashlib, "sha256", forbidden_hash)
    inputs = request()
    inputs["retention"] = False
    with pytest.raises(ValueError, match="fields"):
        identity.numba_unit_request_digest(inputs)


def test_streaming_uses_original_buffers_and_at_most_one_mib_per_update(monkeypatch):
    chunk_limit = 1 << 20
    inputs = request(bars=chunk_limit // 16 + 3)
    expected = identity.numba_unit_request_digest(inputs)
    arrays = {id(inputs[name]): inputs[name] for name in ARRAY_FIELDS}
    observed = {owner: [] for owner in arrays}
    real_sha256 = hashlib.sha256
    hashers = []

    class HashSpy:
        def __init__(self):
            self.real = real_sha256()

        def update(self, data):
            assert len(data) <= chunk_limit
            if type(data) is memoryview:
                assert data.format == "B" and data.c_contiguous
                assert data.obj is arrays[id(data.obj)]
                observed[id(data.obj)].append(len(data))
            self.real.update(data)

        def hexdigest(self):
            return self.real.hexdigest()

    def hash_factory():
        hasher = HashSpy()
        hashers.append(hasher)
        return hasher

    def forbidden_copy(*args, **kwargs):
        raise AssertionError("identity must use existing normalized buffers")

    monkeypatch.setattr(identity.hashlib, "sha256", hash_factory)
    for name in ("array", "asarray", "ascontiguousarray", "copy"):
        monkeypatch.setattr(identity.np, name, forbidden_copy)
    assert identity.numba_unit_request_digest(inputs) == expected
    assert len(hashers) == 1
    for owner, array in arrays.items():
        assert sum(observed[owner]) == array.nbytes
        if array.nbytes > chunk_limit:
            assert len(observed[owner]) >= 2 and observed[owner][0] == chunk_limit


def test_cold_module_never_imports_package_facades_numba_or_native(monkeypatch):
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.split(".")[0] in {"quantbt", "numba", "pandas", "_quantbt"}:
            raise AssertionError(f"cold identity attempted an engine/package import: {name}")
        return original_import(name, *args, **kwargs)

    inputs = request()
    monkeypatch.setattr(builtins, "__import__", guarded_import)
    cold = load_identity()
    assert cold.numba_unit_request_digest(inputs) == identity.numba_unit_request_digest(inputs)


def test_production_source_has_only_stdlib_numpy_imports_and_no_array_copy_calls():
    tree = ast.parse(SOURCE.read_bytes(), filename=str(SOURCE))
    allowed = {"__future__", "hashlib", "math", "struct", "numpy"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name in allowed for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module in allowed
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"tobytes", "tostring", "copy", "astype", "flatten"}
