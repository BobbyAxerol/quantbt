"""Shared cache keys with fake immutable native handles, never execution."""
import hashlib
import json
import struct
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.event import EVENT_CONTRACT_V2_NEXT_BAR_CLOSE
from quantbt.preparation import CachePolicy
from quantbt.preparation.native_execution import (
    NativeExecutionPreparationCache, NativePreparedMarket, _CACHE_KEY_FORMAT, _digest,
)


def reference(namespace, *parts):
    frames = [(b"N", namespace.encode("ascii"))]
    for value in parts:
        if isinstance(value, np.ndarray):
            array = np.ascontiguousarray(value)
            frames.extend(((b"A", json.dumps([array.dtype.str, list(array.shape)], separators=(",", ":")).encode()),
                           (b"B", array.tobytes(order="C"))))
        else:
            frames.append((b"J", json.dumps(value, sort_keys=True, separators=(",", ":")).encode()))
    content = _CACHE_KEY_FORMAT.encode() + bytes([0])
    return hashlib.sha256(content + b"".join(tag + struct.pack(">Q", len(data)) + data for tag, data in frames)).hexdigest()


@pytest.mark.parametrize("left,right", [
    ((1, 23), (12, 3)), ((1.0, 23.0), (1.02, 3.0)),
    ((1, 23, 4, 2), (12, 3, 4, 2)), ((1, 2, 34), (1, 23, 4)),
    (("ab", "c"), ("a", "bc")), (([1, 23],), ([12, 3],)),
    ((None, 1), ("null", 1)), ((True, 1), ("true", 1)),
    ((1,), ("1",)), ((), ("",)),
])
def test_distinct_adjacent_parts_are_never_aliases(left, right):
    assert _digest("probe", *left) != _digest("probe", *right)
    assert _digest("probe", *left) == reference("probe", *left)
    assert _digest("probe", *right) == reference("probe", *right)


def test_namespace_boundary_is_framed_and_key_version_is_explicit():
    assert _CACHE_KEY_FORMAT == "quantbt-native-preparation-key-v2"
    assert _digest("probe1", 23) != _digest("probe", 123)
    assert _digest("probe", 1, 23) != _digest("probe", 123)


@pytest.mark.parametrize("value", [object(), np.int64(1), {"value": object()}])
def test_non_json_scalars_are_not_silently_converted_to_identity_strings(value):
    with pytest.raises(TypeError):
        _digest("scalar", value)


@pytest.mark.parametrize("value", [
    np.array([1, 2], dtype=np.int64), np.array([True, False]),
    np.empty((0, 16), dtype=np.int64), np.zeros((2, 0)),
    np.arange(24, dtype=np.float64).reshape(4, 6)[:, ::2],
    np.asfortranarray(np.arange(12, dtype=np.float64).reshape(3, 4)),
    np.array([1.0, 2.0], dtype=">f8"), np.array([np.nan, np.inf, -0.0]),
])
def test_array_shape_dtype_bytes_and_c_order_match_the_independent_encoding(value):
    expected = reference("array", 1, value, 23)
    assert _digest("array", 1, value, 23) == expected
    assert _digest("array", 1, value.copy(order="C"), 23) == expected


def test_array_type_shape_content_and_part_order_remain_distinct():
    value = np.arange(8, dtype=np.int64)
    assert _digest("array", value) != _digest("array", value.reshape(2, 4))
    assert _digest("array", value) != _digest("array", value.astype(np.float64))
    assert _digest("array", value) != _digest("array", value + 1)
    assert _digest("array", value, 1) != _digest("array", 1, value)
    assert _digest("array", np.empty(0, dtype=np.int64)) != _digest("array", [])


@pytest.mark.parametrize("value", [np.array([object()]), np.array(["x"]),
    np.array([1j]), np.array([("x", 1)], dtype=[("name", "U1"), ("count", "i8")])])
def test_unsupported_array_objects_never_hash_process_pointers_or_erased_fields(value):
    with pytest.raises(ValueError, match="real numeric or boolean"):
        _digest("array", value)


@pytest.fixture
def rig():
    calls = []

    class Template:
        @staticmethod
        def from_prepared(market, sizes, leverages, fees, capital, maintenance, slip, funding, *, event_contract_code):
            identity = [capital, maintenance, slip, funding, event_contract_code]
            calls.append(("template", identity))
            return NS(fingerprint=hashlib.sha256(json.dumps(identity).encode()).hexdigest(),
                      bars=market.bars, symbols=market.symbols, economics=tuple(identity))

    class Request:
        @staticmethod
        def from_template_package_atomic_market(template, **kwargs):
            identity = [kwargs[name] for name in ("command_bar", "package_id", "max_staleness_ns", "output_profile")]
            calls.append(("request", identity))
            return NS(fingerprint=hashlib.sha256(json.dumps(identity).encode()).hexdigest(), coordinates=tuple(identity))

    module = NS(FullPreparedMarketCore=object, NativeExecutionTemplateCore=Template, NativeExecutionRequestCore=Request)
    cache = NativeExecutionPreparationCache(CachePolicy(max_bytes=100000, max_entries=16), module=module)
    market = NativePreparedMarket(NS(bars=240, symbols=1), "fixed-market", ("A",), 0, 0, 0)
    return NS(cache=cache, market=market, calls=calls)


def template(rig, capital=1000.0, maintenance=0.005):
    return rig.cache.prepare_template(rig.market, contract_sizes=np.ones(1), leverages=np.ones(1),
        fee_rates=np.zeros(1), initial_capital=capital, maintenance_ratio=maintenance,
        slippage_rate=0.0, use_funding=False, event_contract_code=EVENT_CONTRACT_V2_NEXT_BAR_CLOSE)


def test_legacy_template_cache_preserves_both_formerly_colliding_economics(rig):
    first = template(rig, 1.0, 23.0)
    second = template(rig, 1.02, 3.0)
    assert first is not second and first.signature != second.signature
    assert first.core.economics[:2] == (1.0, 23.0)
    assert second.core.economics[:2] == (1.02, 3.0)
    assert template(rig, 1.0, 23.0) is first
    assert template(rig, 1.02, 3.0) is second
    assert len(rig.calls) == 2
    assert rig.cache.diagnostics["cache_key_format"] == _CACHE_KEY_FORMAT
    assert rig.cache.diagnostics["schema"] == "native-execution-preparation-v1"


def atomic(rig, model, bar, package):
    return rig.cache.package_atomic_market_request(model, command_bar=bar, package_id=package,
        max_staleness_ns=4, output_profile=2, order_ids=np.array([1]),
        symbol_ids=np.array([0], dtype=np.uint32), signed_qty=np.array([1.0]),
        source_age_ns=np.array([0]), venue_codes=np.array([0], dtype=np.uint16),
        venue_sequence=np.array([0], dtype=np.uint32), min_qty=np.zeros(1), min_notional=np.zeros(1))


def test_atomic_package_cache_keeps_command_time_and_package_identity(rig):
    model = template(rig)
    first = atomic(rig, model, 1, 23)
    second = atomic(rig, model, 12, 3)
    assert first is not second and first.signature != second.signature
    assert first.core.coordinates == (1, 23, 4, 2)
    assert second.core.coordinates == (12, 3, 4, 2)
    assert atomic(rig, model, 1, 23) is first
    assert atomic(rig, model, 12, 3) is second
    assert rig.cache.diagnostics["tiers"]["request"]["entry_count"] == 2
