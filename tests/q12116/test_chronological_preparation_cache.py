"""Pure fake-native admission tests; no native, account, or kernel imports."""

from __future__ import annotations

from dataclasses import replace
import hashlib
import importlib
import importlib.abc
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest


def _fingerprint(*parts):
    digest = hashlib.sha256(b"fake-native-v2")
    for part in parts:
        if isinstance(part, np.ndarray):
            digest.update(str((part.dtype, part.shape)).encode())
            digest.update(part.tobytes())
        else:
            digest.update(json.dumps(part, sort_keys=True).encode())
    return digest.hexdigest()


def _owned(array):
    result = array.copy()
    result.flags.writeable = False
    return result


@pytest.fixture
def api(monkeypatch):
    # Import only the actual preparation files, bypassing public package init.
    root = Path(__file__).resolve().parents[2] / "src" / "quantbt"
    prefix = "_q12116_chronological_preparation_test"
    for suffix, directory in (("", root), (".preparation", root / "preparation"),
                              (".core", root / "core")):
        package = ModuleType(prefix + suffix)
        package.__path__ = [str(directory)]
        monkeypatch.setitem(sys.modules, prefix + suffix, package)

    class PureImportsOnly(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "_quantbt_native" or fullname.startswith("quantbt."):
                raise AssertionError(f"forbidden production/native import: {fullname}")
            if fullname.startswith(prefix + ".") and any(
                word in fullname for word in ("account", "kernel", "backends")
            ):
                raise AssertionError(f"forbidden account/kernel import: {fullname}")
            return None

    monkeypatch.setattr(sys, "meta_path", [PureImportsOnly(), *sys.meta_path])
    owner = importlib.import_module(prefix + ".preparation.native_execution")
    helpers = importlib.import_module(prefix + ".preparation.native_chronological_requests")
    cache_types = importlib.import_module(prefix + ".preparation.cache")
    bundle = importlib.import_module(
        prefix + ".core.generated_chronology_contracts"
    ).CHRONOLOGY_BUNDLE_FINGERPRINT
    yield SimpleNamespace(owner=owner, helpers=helpers, cache_types=cache_types, bundle=bundle)
    for name in tuple(sys.modules):
        if name.startswith(prefix + "."):
            sys.modules.pop(name, None)


def _fake_native(api):
    state = SimpleNamespace(
        capabilities={"native_event_chronological_request_v2": True},
        descriptor={
            "schema": "quantbt.native_event.chronological_request_descriptor.v2",
            "request_schema": "native-chronological-request-v2",
            "output_schema": "quantbt.native_event.chronological_output.v2",
            "bundle_fingerprint": api.bundle,
            "expiry_unit": "UTC_nanoseconds_i64_with_presence_mask",
            "workloads": ("static_command_tape",),
            "account_authority": "FullSession",
            "legacy_registry_unchanged": True,
        },
        template_calls=0, request_calls=0, window_calls=0,
        capability_calls=0, descriptor_calls=0, reject_request=False,
    )

    class Market:
        def __init__(self, *arrays):
            self.arrays = tuple(_owned(array) for array in arrays)
            self.bars, self.symbols = arrays[1].shape
            self.prepared_bytes = sum(array.nbytes for array in arrays)

    class Template:
        @classmethod
        def from_prepared(cls, market, opening, path, minima, sizes, leverages,
                          fees, capital, maintenance, slippage, funding, bundle):
            state.template_calls += 1
            closing = market.arrays[0]
            if (
                np.any(opening == np.iinfo(np.int64).min)
                or np.any(opening >= closing)
                or np.any(opening[1:] < closing[:-1])
            ):
                raise ValueError("fake native opening/closing intervals invalid")
            result = cls()
            result.market = market
            result.opening_owner = _owned(opening)
            result.start, result.end = 0, market.bars
            result.economics = tuple(_owned(a) for a in (minima, sizes, leverages, fees))
            result.policy = (path, capital, maintenance, slippage, funding, bundle)
            result._identify()
            return result

        def _identify(self):
            self.opening = self.opening_owner[self.start:self.end]
            self.closing = self.market.arrays[0][self.start:self.end]
            self.bars, self.symbols = self.end - self.start, self.market.symbols
            self.fingerprint = _fingerprint(
                *self.market.arrays, self.start, self.end, self.opening,
                *self.economics, self.policy,
            )

        def window(self, start, end):
            state.window_calls += 1
            result = type(self)()
            result.market = self.market
            result.opening_owner = self.opening_owner
            result.start, result.end = self.start + start, self.start + end
            result.economics, result.policy = self.economics, self.policy
            result._identify()
            return result

    class Request:
        @classmethod
        def from_template_command_tape(cls, template, ptr, codes, values, expiry, present,
                                       *, output_profile=0, detail_row_limit=None):
            state.request_calls += 1
            if state.reject_request:
                raise ValueError("fake native authoritative validation failed")
            boundaries = {int(value) for value in (*template.opening, *template.closing)}
            if any(int(value) not in boundaries for value in expiry[present]):
                raise ValueError("fake native expiry must name an explicit boundary")
            result = cls()
            result.template = template
            result.arrays = tuple(_owned(a) for a in (ptr, codes, values, expiry, present))
            result.profile, result.limit = output_profile, detail_row_limit
            result.fingerprint = _fingerprint(
                template.fingerprint, *result.arrays, output_profile, detail_row_limit,
            )
            return result

        def new_runner(self):
            raise AssertionError("preparation must never create an account/runner")

    def capabilities():
        state.capability_calls += 1
        return state.capabilities

    def descriptor():
        state.descriptor_calls += 1
        return state.descriptor

    return SimpleNamespace(
        FullPreparedMarketCore=Market,
        NativeExecutionTemplateCore=object,
        NativeExecutionRequestCore=object,
        NativeChronologicalTemplateCoreV2=Template,
        NativeChronologicalRequestCoreV2=Request,
        capabilities=capabilities,
        chronological_request_descriptor_v2=descriptor,
        state=state,
    )


def _market(rig, closing=None, **overrides):
    closing = rig.opening + 9 if closing is None else closing
    shape = (len(closing), 2)
    inputs = dict(
        timestamps_ns=closing, opens=np.full(shape, 100.0), highs=np.full(shape, 105.0),
        lows=np.full(shape, 95.0), closes=np.full(shape, 101.0), volumes=np.ones(shape),
        funding=np.zeros(shape), funding_mask=np.zeros(len(closing), dtype=bool),
        symbols=("A", "B"),
    )
    return rig.cache.prepare_market(**(inputs | overrides))


def _rig(api, *, max_bytes=100_000, max_entries=8):
    native = _fake_native(api)
    cache = api.owner.NativeExecutionPreparationCache(
        api.cache_types.CachePolicy(max_bytes=max_bytes, max_entries=max_entries), module=native,
    )
    opening = np.array([2**53 + 1 + 10 * index for index in range(4)], dtype=np.int64)
    rig = SimpleNamespace(api=api, cache=cache, native=native, opening=opening)
    rig.market = _market(rig)
    return rig


@pytest.fixture
def rig(api):
    return _rig(api)


def _template_inputs(rig):
    return dict(
        opening_ns=rig.opening.copy(), path="OHLC", minimum_notionals=np.array([0.0, 5.0]),
        contract_sizes=np.array([1.0, 2.0]), leverages=np.array([3.0, 4.0]),
        fee_rates=np.array([0.001, 0.002]), initial_capital=1000.0,
        maintenance_ratio=0.1, slippage_rate=0.01, use_funding=True,
    )


def _template(rig, market=None, **overrides):
    return rig.api.helpers.prepare_chronological_template(
        rig.cache, rig.market if market is None else market,
        **(_template_inputs(rig) | overrides),
    )


def _tape(template):
    ptr = np.ones(template.core.bars + 1, dtype=np.int64)
    ptr[:2] = 0
    return dict(
        command_ptr=ptr,
        command_codes=np.array([
            [0, 0, 1, 1, 3, 0, 1, -1, -1, -1, -1, 0, 7, -1, -1, -1],
        ], dtype=np.int64),
        command_values=np.array([[1.0, 95.0, 0.0]]),
        expiry_ns=np.array([template.core.opening[-1]], dtype=np.int64),
        expiry_present=np.array([True]),
    )


def _request(rig, template, **overrides):
    return rig.api.helpers.prepare_chronological_command_request(
        rig.cache, template, **(_tape(template) | overrides),
    )


def _window(rig, template, start=1, end=4):
    return rig.api.helpers.prepare_chronological_window(
        rig.cache, template, start=start, end=end,
    )


def test_shared_tiers_native_signatures_and_repeat_hits(rig):
    template = _template(rig)
    request = _request(rig, template)
    window = _window(rig, template)
    assert _template(rig) is template
    assert _request(rig, template) is request
    assert _window(rig, template) is window
    assert template.signature == template.core.fingerprint
    assert request.signature == request.core.fingerprint
    assert window.signature == window.core.fingerprint
    assert request.workload == "chronological_command_tape_v2"
    assert request.market_signature == rig.market.signature
    assert request.template is template and template.market is rig.market
    assert request.request_bytes == sum(a.nbytes for a in request.core.arrays)
    assert template.model_bytes == rig.opening.nbytes + 4 * 2 * 8
    assert rig.native.state.template_calls == rig.native.state.request_calls == 1
    assert rig.native.state.window_calls == 1
    assert rig.native.state.capability_calls == rig.native.state.descriptor_calls == 6
    assert rig.cache.diagnostics["tiers"]["template"]["entry_count"] == 2
    assert rig.cache.diagnostics["tiers"]["request"]["entry_count"] == 1
    assert rig.cache.diagnostics["cache_hit"] == 3


@pytest.mark.parametrize("field,value", (
    ("opening_ns", np.array([2**53 + 2 + 10 * i for i in range(4)], dtype=np.int64)),
    ("path", "OLHC"), ("minimum_notionals", [1.0, 5.0]),
    ("contract_sizes", [1.0, 3.0]), ("leverages", [3.0, 5.0]),
    ("fee_rates", [0.001, 0.003]), ("initial_capital", 1001.0),
    ("maintenance_ratio", 0.2), ("slippage_rate", 0.02), ("use_funding", False),
))
def test_every_template_clock_path_and_economic_field_changes_identity(rig, field, value):
    original = _template(rig)
    changed = _template(rig, **{field: value})
    assert changed is not original and changed.signature != original.signature
    assert _template(rig, **{field: value}) is changed


def test_adjacent_economic_scalars_cannot_alias_cache_identity(rig):
    first = _template(rig, initial_capital=1.0, maintenance_ratio=23.0)
    second = _template(rig, initial_capital=1.02, maintenance_ratio=3.0)
    assert first is not second and first.signature != second.signature
    assert _template(rig, initial_capital=1.0, maintenance_ratio=23.0) is first
    assert _template(rig, initial_capital=1.02, maintenance_ratio=3.0) is second
    assert rig.native.state.template_calls == 2


def test_multi_digit_window_bounds_cannot_alias_cache_identity(rig):
    rig.opening = np.arange(240, dtype=np.int64) * 10
    rig.market = _market(rig)
    template = _template(rig)
    first = _window(rig, template, 1, 234)
    second = _window(rig, template, 12, 34)
    assert first is not second and first.signature != second.signature
    assert (first.core.bars, second.core.bars) == (233, 22)
    np.testing.assert_array_equal(first.core.opening, rig.opening[1:234])
    np.testing.assert_array_equal(second.core.opening, rig.opening[12:34])
    assert _window(rig, template, 1, 234) is first
    assert _window(rig, template, 12, 34) is second


@pytest.mark.parametrize("field", ("timestamps_ns", "volumes", "funding", "funding_mask"))
def test_market_content_invalidates_templates_and_requests(rig, field):
    original = _template(rig)
    request = _request(rig, original)
    values = {
        "timestamps_ns": rig.opening + 8,
        "volumes": np.full((4, 2), 2.0),
        "funding": np.full((4, 2), 0.001),
        "funding_mask": np.ones(4, dtype=bool),
    }
    market = _market(rig, **{field: values[field]})
    changed = _template(rig, market)
    assert changed.signature != original.signature
    changed_request = _request(rig, changed)
    assert changed_request.signature != request.signature
    assert changed_request.market_signature == market.signature


@pytest.mark.parametrize("field", (
    "command_ptr", "command_codes", "command_values", "expiry_ns", "expiry_present",
    "output_profile", "detail_row_limit", "template",
))
def test_request_identity_includes_full_arrays_template_and_retention(rig, field):
    template = _template(rig)
    original = _request(rig, template, output_profile=2)
    inputs = _tape(template) | dict(output_profile=2)
    if field == "template":
        template = _template(rig, initial_capital=2000.0)
    elif field == "command_ptr":
        inputs[field] = np.array([0, 0, 0, 1, 1], dtype=np.int64)
    elif field == "command_codes":
        inputs[field][0, 12] += 1
    elif field == "command_values":
        inputs[field][0, 0] += 1
    elif field == "expiry_ns":
        inputs[field][0] = template.core.closing[-1]
    elif field == "expiry_present":
        inputs[field][0] = False
    elif field == "output_profile":
        inputs[field] = 1
    else:
        inputs[field] = 0
    changed = _request(rig, template, **inputs)
    assert changed is not original and changed.signature != original.signature
    assert _request(rig, template, **inputs) is changed


def test_python_schema_version_is_part_of_all_keys(rig, monkeypatch):
    template = _template(rig)
    window = _window(rig, template)
    request = _request(rig, template)
    monkeypatch.setattr(rig.api.owner, "_PREPARATION_SCHEMA", "future-test-schema")
    assert _template(rig) is not template
    assert _window(rig, template) is not window
    assert _request(rig, template) is not request


def _warm_route(rig, route):
    template = _template(rig)
    if route == "template":
        return lambda: _template(rig)
    if route == "window":
        _window(rig, template)
        return lambda: _window(rig, template)
    _request(rig, template)
    return lambda: _request(rig, template)


@pytest.mark.parametrize("route", ("template", "window", "request"))
@pytest.mark.parametrize("capability", (None, {}, {"native_event_chronological_v1": True},
    {"native_event_chronological_request_v2": 1},
    {"native_event_chronological_request_v2": np.bool_(True)},
    {"native_event_chronological_request_v2": False}))
def test_exact_capability_is_checked_before_even_a_warm_lookup(rig, route, capability):
    call = _warm_route(rig, route)
    before = rig.cache.diagnostics
    rig.native.state.capabilities = capability
    with pytest.raises(RuntimeError, match="native_event_chronological_request_v2"):
        call()
    assert rig.cache.diagnostics == before


@pytest.mark.parametrize("route", ("template", "window", "request"))
@pytest.mark.parametrize("field,bad", (
    ("schema", "old"), ("request_schema", "native-chronological-request-v1"),
    ("output_schema", "old"), ("bundle_fingerprint", "0" * 64),
    ("expiry_unit", "bar_index"), ("workloads", ["static_command_tape"]),
    ("workloads", ("static_command_tape", "strategy_ir")),
    ("account_authority", "Python"), ("legacy_registry_unchanged", 1),
))
def test_each_descriptor_field_is_exact_before_cache_hits(rig, route, field, bad):
    call = _warm_route(rig, route)
    before = rig.cache.diagnostics
    rig.native.state.descriptor[field] = bad
    with pytest.raises(RuntimeError, match=field):
        call()
    assert rig.cache.diagnostics == before


@pytest.mark.parametrize("field", (
    "schema", "request_schema", "output_schema", "bundle_fingerprint", "expiry_unit",
    "workloads", "account_authority", "legacy_registry_unchanged",
))
def test_missing_descriptor_fields_reject_cold_admission(rig, field):
    del rig.native.state.descriptor[field]
    with pytest.raises(RuntimeError, match=field):
        _template(rig)
    assert rig.native.state.template_calls == 0


@pytest.mark.parametrize("missing", (
    "capabilities", "chronological_request_descriptor_v2",
    "NativeChronologicalTemplateCoreV2", "NativeChronologicalRequestCoreV2",
))
def test_old_wheels_with_only_legacy_handles_fail_explicitly(rig, missing):
    delattr(rig.native, missing)
    with pytest.raises(RuntimeError):
        _template(rig)
    assert rig.cache.diagnostics["tiers"]["template"]["cache_miss"] == 0


@pytest.mark.parametrize("name,method", (
    ("NativeChronologicalTemplateCoreV2", "from_prepared"),
    ("NativeChronologicalTemplateCoreV2", "window"),
    ("NativeChronologicalRequestCoreV2", "from_template_command_tape"),
))
def test_incomplete_v2_classes_reject_before_lookup(rig, monkeypatch, name, method):
    monkeypatch.setattr(getattr(rig.native, name), method, None)
    with pytest.raises(RuntimeError, match=name):
        _template(rig)
    assert rig.cache.diagnostics["tiers"]["template"]["cache_miss"] == 0


@pytest.mark.parametrize("descriptor", (None, (), []))
def test_descriptor_must_be_a_mapping(rig, descriptor):
    rig.native.state.descriptor = descriptor
    with pytest.raises(RuntimeError, match="descriptor"):
        _template(rig)


def test_legacy_cache_native_check_still_runs_first(rig):
    call = _warm_route(rig, "request")
    del rig.native.FullPreparedMarketCore
    calls = rig.native.state.capability_calls
    with pytest.raises(RuntimeError, match="ABI-0.5"):
        call()
    assert rig.native.state.capability_calls == calls


@pytest.mark.parametrize("dtype", (np.float64, np.float32, np.bool_, np.int32, np.uint64, object))
@pytest.mark.parametrize("field", ("opening_ns", "command_ptr", "command_codes", "expiry_ns"))
def test_integer_arrays_are_not_cast_from_other_dtypes(rig, field, dtype):
    if field == "opening_ns":
        with pytest.raises(ValueError, match="exact dtype"):
            _template(rig, opening_ns=rig.opening.astype(dtype))
    else:
        template = _template(rig)
        value = _tape(template)[field].astype(dtype)
        with pytest.raises(ValueError, match="exact dtype"):
            _request(rig, template, **{field: value})


@pytest.mark.parametrize("value", ([2**63] * 4, [True, 10, 20, 30],
    [0.0, 10.0, 20.0, 30.0], [-(2**63) - 1] * 4))
def test_python_clock_sequences_cannot_hide_overflow_float_or_bool(rig, value):
    with pytest.raises(ValueError, match="exact dtype"):
        _template(rig, opening_ns=value)


@pytest.mark.parametrize("value", (np.array([1]), np.array([1.0]), np.array([True], dtype=object), [1]))
def test_presence_mask_is_exact_bool(rig, value):
    template = _template(rig)
    with pytest.raises(ValueError, match="exact dtype bool"):
        _request(rig, template, expiry_present=value)


@pytest.mark.parametrize("field", ("minimum_notionals", "contract_sizes", "leverages", "fee_rates"))
@pytest.mark.parametrize("value", ([float("nan"), 1.0], [float("inf"), 1.0],
    [1.0], [[1.0, 2.0]], [-1.0, 2.0], [True, False], [True, 1.0], [1j, 2j], ["1", "2"]))
def test_symbol_vectors_require_finite_numeric_shape_and_domain(rig, field, value):
    with pytest.raises(ValueError):
        _template(rig, **{field: value})
    assert rig.native.state.template_calls == 0


@pytest.mark.parametrize("field", ("contract_sizes", "leverages"))
def test_instrument_sizes_and_leverages_are_strictly_positive(rig, field):
    with pytest.raises(ValueError, match="domain"):
        _template(rig, **{field: [0.0, 1.0]})


@pytest.mark.parametrize("field", ("initial_capital", "maintenance_ratio", "slippage_rate"))
@pytest.mark.parametrize("value", (True, np.bool_(False), "1", None, [1], 1j,
    float("nan"), float("inf"), -1.0, 10**1000))
def test_account_matrix_rejects_non_numeric_nonfinite_bool_and_negative(rig, field, value):
    with pytest.raises(ValueError, match=field):
        _template(rig, **{field: value})
    assert rig.native.state.template_calls == 0


@pytest.mark.parametrize("field,value", (("initial_capital", 0), ("slippage_rate", 1),
    ("slippage_rate", 2), ("use_funding", 1), ("use_funding", "false")))
def test_account_domain_edges_are_not_coerced(rig, field, value):
    with pytest.raises(ValueError, match=field):
        _template(rig, **{field: value})


def test_zero_costs_minima_and_numpy_numeric_scalars_are_valid(rig):
    template = _template(rig, minimum_notionals=[0, 0], fee_rates=[0, 0],
        initial_capital=np.int64(1), maintenance_ratio=np.float64(0),
        slippage_rate=np.float32(0), use_funding=np.bool_(False))
    assert template.core.policy[1:5] == (1.0, 0.0, 0.0, False)


@pytest.mark.parametrize("field,value", (("path", "ohlc"), ("path", " OHLC"),
    ("path", 0), ("opening_ns", np.ones((4, 1), dtype=np.int64)),
    ("opening_ns", np.ones(3, dtype=np.int64)),
    ("opening_ns", np.array([0, 10, 10, 30], dtype=np.int64))))
def test_path_clock_shape_and_order_fail_before_native(rig, field, value):
    with pytest.raises(ValueError):
        _template(rig, **{field: value})
    assert rig.native.state.template_calls == 0


@pytest.mark.parametrize("offsets", ([9, 10, 20, 30], [0, 8, 20, 30], [0, 10, 20, 40]))
def test_native_retains_authority_for_open_close_interval_validation(rig, offsets):
    opening = np.array([2**53 + 1 + value for value in offsets], dtype=np.int64)
    with pytest.raises(ValueError, match="fake native opening/closing"):
        _template(rig, opening_ns=opening)
    assert rig.native.state.template_calls == 1
    assert rig.cache.diagnostics["tiers"]["template"]["entry_count"] == 0


@pytest.mark.parametrize("field,value", (
    ("command_ptr", np.array([0, 0, 1], dtype=np.int64)),
    ("command_ptr", np.array([0, 1, 1, 1, 1], dtype=np.int64)),
    ("command_ptr", np.array([0, 0, 1, 0, 1], dtype=np.int64)),
    ("command_ptr", np.array([0, 0, -1, 1, 1], dtype=np.int64)),
    ("command_ptr", np.array([0, 0, 1, 1, 2], dtype=np.int64)),
    ("command_codes", np.zeros((1, 15), dtype=np.int64)),
    ("command_codes", np.zeros(16, dtype=np.int64)),
    ("command_values", np.zeros((1, 2))),
    ("command_values", np.zeros((2, 3))),
    ("command_values", np.full((1, 3), float("nan"))),
    ("command_values", np.full((1, 3), float("inf"))),
    ("expiry_ns", np.array([], dtype=np.int64)),
    ("expiry_present", np.array([], dtype=bool)),
))
def test_request_shapes_partitions_and_finite_values_fail_before_native(rig, field, value):
    template = _template(rig)
    with pytest.raises(ValueError):
        _request(rig, template, **{field: value})
    assert rig.native.state.request_calls == 0


@pytest.mark.parametrize("index", (-1, 2**32, 2**63 - 1))
def test_source_command_indices_cannot_be_clamped(rig, index):
    template = _template(rig)
    codes = _tape(template)["command_codes"]
    codes[0, 12] = index
    with pytest.raises(ValueError, match="fit u32"):
        _request(rig, template, command_codes=codes)


@pytest.mark.parametrize("value", (True, np.bool_(True), 1.0, 1.5, "1", -1, 3, 2**100))
def test_output_profile_is_strict_nonboolean_integral(rig, value):
    template = _template(rig)
    with pytest.raises(ValueError, match="output_profile"):
        _request(rig, template, output_profile=value)


@pytest.mark.parametrize("value", (True, np.bool_(False), 0.0, 1.5, "1", -1, 2**100))
def test_detail_limit_is_strict_nonboolean_usize(rig, value):
    template = _template(rig)
    with pytest.raises(ValueError, match="detail_row_limit"):
        _request(rig, template, output_profile=2, detail_row_limit=value)


@pytest.mark.parametrize("profile", (0, 1))
def test_detail_limit_requires_audit_even_when_zero(rig, profile):
    template = _template(rig)
    with pytest.raises(ValueError, match="requires audit"):
        _request(rig, template, output_profile=profile, detail_row_limit=0)


def test_detail_limit_accepts_full_native_usize_range(rig):
    template = _template(rig)
    maximum = int(np.iinfo(np.uintp).max)
    unlimited = _request(rig, template, output_profile=2)
    zero = _request(rig, template, output_profile=2, detail_row_limit=0)
    largest = _request(rig, template, output_profile=2, detail_row_limit=np.uintp(maximum))
    assert largest.core.limit == maximum
    assert len({unlimited.signature, zero.signature, largest.signature}) == 3
    assert _request(rig, template, output_profile=2, detail_row_limit=maximum) is largest


@pytest.mark.parametrize("start,end", ((True, 4), (0, False), (1.0, 4), (1, 3.9),
    ("1", 4), (-1, 4), (1, 2**100), (2, 2), (3, 2), (0, 5)))
def test_window_bounds_are_strict_and_local(rig, start, end):
    template = _template(rig)
    before = rig.cache.diagnostics
    with pytest.raises(ValueError):
        _window(rig, template, start, end)
    assert rig.native.state.window_calls == 0
    assert rig.cache.diagnostics == before


def test_exact_expiry_above_float_precision_and_native_boundary_rejection(rig):
    template = _template(rig)
    request = _request(rig, template)
    assert int(request.core.arrays[3][0]) == int(rig.opening[-1]) > 2**53
    with pytest.raises(ValueError, match="explicit boundary"):
        _request(rig, template, expiry_ns=np.array([2**53], dtype=np.int64))
    assert rig.native.state.request_calls == 2


def test_present_minus_one_is_not_an_absence_sentinel(rig):
    opening = np.array([-5, 0], dtype=np.int64)
    market = _market(rig, closing=np.array([-1, 9], dtype=np.int64))
    template = _template(rig, market, opening_ns=opening)
    expiry = np.array([-1], dtype=np.int64)
    present = _request(rig, template, expiry_ns=expiry)
    absent = _request(rig, template, expiry_ns=expiry, expiry_present=np.array([False]))
    assert present.signature != absent.signature
    assert present.core.arrays[3].tolist() == [-1]
    assert present.core.arrays[4].tolist() == [True]
    assert absent.core.arrays[3].tolist() == [0]
    assert absent.core.arrays[4].tolist() == [False]
    assert expiry.tolist() == [-1]
    assert _request(rig, template, expiry_ns=np.array([2**63 - 1], dtype=np.int64),
        expiry_present=np.array([False])) is absent


def test_mixed_expiry_mask_canonicalizes_only_absent_rows(rig):
    template = _template(rig)
    tape = _tape(template)
    tape["command_ptr"] = np.array([0, 0, 2, 2, 2], dtype=np.int64)
    tape["command_codes"] = np.repeat(tape["command_codes"], 2, axis=0)
    tape["command_codes"][1, 12] = 2**32 - 1
    tape["command_values"] = np.repeat(tape["command_values"], 2, axis=0)
    tape["expiry_ns"] = np.array([rig.opening[-1], -1], dtype=np.int64)
    tape["expiry_present"] = np.array([True, False])
    original_expiry = tape["expiry_ns"].copy()
    request = _request(rig, template, **tape)
    np.testing.assert_array_equal(request.core.arrays[3], [rig.opening[-1], 0])
    np.testing.assert_array_equal(tape["expiry_ns"], original_expiry)
    tape["expiry_ns"][1] = np.iinfo(np.int64).min
    assert _request(rig, template, **tape) is request
    tape["expiry_ns"][1] = rig.opening[2]
    tape["expiry_present"][1] = True
    changed = _request(rig, template, **tape)
    assert changed.signature != request.signature
    np.testing.assert_array_equal(changed.core.arrays[3], tape["expiry_ns"])


def test_extreme_int64_clocks_do_not_overflow_an_order_check(rig):
    low, high = np.iinfo(np.int64).min, np.iinfo(np.int64).max
    opening = np.array([low + 1, high - 1], dtype=np.int64)
    market = _market(rig, closing=np.array([low + 2, high], dtype=np.int64))
    template = _template(rig, market, opening_ns=opening)
    np.testing.assert_array_equal(template.core.opening, opening)
    for boundary in (low + 2, high):
        request = _request(rig, template, expiry_ns=np.array([boundary], dtype=np.int64))
        assert int(request.core.arrays[3][0]) == boundary


def test_nonreused_requests_skip_only_python_digest_and_cache(rig, monkeypatch):
    template = _template(rig)
    cached = _request(rig, template)
    before = rig.cache.diagnostics

    def forbidden_digest(*args):
        raise AssertionError("one-shot request performed a Python digest")

    monkeypatch.setattr(rig.api.owner, "_digest", forbidden_digest)
    first = _request(rig, template, reuse_request=False)
    second = _request(rig, template, reuse_request=False)
    assert first is not second and first is not cached
    assert first.signature == second.signature == cached.signature
    assert rig.cache.diagnostics == before
    assert rig.native.state.request_calls == 3
    rig.native.state.reject_request = True
    with pytest.raises(ValueError, match="authoritative validation"):
        _request(rig, template, reuse_request=False)
    assert rig.cache.diagnostics == before


@pytest.mark.parametrize("value", (0, 1, "false", None))
def test_reuse_flag_is_boolean_not_truthy(rig, value):
    with pytest.raises(ValueError, match="reuse_request"):
        _request(rig, _template(rig), reuse_request=value)


def test_same_signature_different_market_owner_never_reuses_cached_template(rig):
    template = _template(rig)
    window = _window(rig, template)
    request = _request(rig, template)
    new_core = rig.native.FullPreparedMarketCore(*rig.market.core.arrays)
    forged_market = replace(rig.market, core=new_core)
    new_template = _template(rig, forged_market)
    assert new_template is not template
    assert new_template.market.core is new_core
    assert new_template.signature == template.signature
    assert _window(rig, new_template) is not window
    new_request = _request(rig, new_template)
    assert new_request is not request
    assert new_request.template.core is new_template.core


def test_content_equal_template_core_recreation_does_not_reuse_request_owner(rig):
    template = _template(rig)
    request = _request(rig, template)
    rig.cache._template_cache.clear()
    new_template = _template(rig)
    assert new_template.signature == template.signature
    assert new_template.core is not template.core
    changed = _request(rig, new_template)
    assert changed is not request and changed.template is new_template


@pytest.mark.parametrize("route", ("window", "request"))
def test_forged_input_template_signature_is_rejected_before_lookup(rig, route):
    template = _template(rig)
    _request(rig, template)
    forged = replace(template, signature="forged")
    before = rig.cache.diagnostics
    with pytest.raises(ValueError, match="fingerprint/header"):
        (_window if route == "window" else _request)(rig, forged)
    assert rig.cache.diagnostics == before


@pytest.mark.parametrize("route", ("template", "window", "request"))
def test_corrupted_cached_core_fingerprint_is_rejected(rig, route):
    template = _template(rig)
    record = template if route == "template" else (
        _window(rig, template) if route == "window" else _request(rig, template)
    )
    record.core.fingerprint = "corrupted-native-owner"
    with pytest.raises(ValueError, match="fingerprint/header"):
        if route == "template":
            _template(rig)
        elif route == "window":
            _window(rig, template)
        else:
            _request(rig, template)


@pytest.mark.parametrize("field,value", (("signature", "forged"),
    ("market_signature", "forged"), ("workload", "command_tape_v5"), ("template", None)))
def test_cached_request_headers_are_not_authority(rig, field, value):
    template = _template(rig)
    request = _request(rig, template)
    entry, = rig.cache._request_cache._entries.values()
    entry.value = replace(request, **{field: value})
    with pytest.raises(ValueError, match="fingerprint/header"):
        _request(rig, template)


def test_market_symbol_header_and_legacy_template_cannot_bypass_v2(rig):
    with pytest.raises(ValueError, match="header"):
        _template(rig, replace(rig.market, symbols=("A",)))
    legacy = rig.api.owner.NativePreparedTemplate(
        core=SimpleNamespace(fingerprint="legacy", bars=4, symbols=2, opening=rig.opening),
        market=rig.market, signature="legacy", model_bytes=0,
    )
    with pytest.raises(ValueError, match="native V2"):
        _request(rig, legacy)


def test_nested_windows_have_exact_local_clocks_and_full_owner_charge(rig):
    template = _template(rig)
    window = _window(rig, template, np.int64(1), np.int64(4))
    nested = _window(rig, window, 1, 3)
    direct = _window(rig, template, 2, 4)
    assert nested.signature == direct.signature
    np.testing.assert_array_equal(window.core.opening, rig.opening[1:4])
    np.testing.assert_array_equal(nested.core.opening, rig.opening[2:4])
    assert nested.core.opening_owner is template.core.opening_owner
    assert np.shares_memory(nested.core.opening, template.core.opening)
    assert nested.model_bytes == window.model_bytes == template.model_bytes > 0
    request = _request(rig, nested, output_profile=np.int64(2), detail_row_limit=np.int64(0))
    assert request.core.arrays[0].shape == (3,)
    assert request.core.profile == 2 and request.core.limit == 0
    with pytest.raises(ValueError, match="explicit boundary"):
        _request(rig, nested, expiry_ns=rig.opening[:1])


def test_eviction_and_clear_preserve_immutable_external_owners(api):
    rig = _rig(api, max_entries=1)
    template = _template(rig)
    request = _request(rig, template)
    window = _window(rig, template)
    assert rig.cache.diagnostics["tiers"]["template"]["entry_count"] == 1
    assert rig.cache.diagnostics["tiers"]["template"]["resident_bytes"] == template.model_bytes
    assert rig.cache.diagnostics["tiers"]["template"]["eviction_count"] == 1
    _request(rig, window)
    assert rig.cache.diagnostics["tiers"]["request"]["eviction_count"] == 1
    receipt = rig.cache.clear()
    assert receipt["released"]["templates"]["released_bytes"] == window.model_bytes
    assert rig.cache.diagnostics["resident_bytes"] == 0
    assert request.template is template
    np.testing.assert_array_equal(window.core.opening, rig.opening[1:])
    assert _request(rig, template).signature == request.signature


@pytest.mark.parametrize("budgets", (dict(max_bytes=0), dict(max_entries=0), dict(max_bytes=100)))
def test_zero_and_undersized_budgets_never_create_unbounded_side_caches(api, budgets):
    rig = _rig(api, **budgets)
    first = _template(rig)
    second = _template(rig)
    assert first is not second and first.signature == second.signature
    request = _request(rig, first)
    assert _request(rig, first) is not request
    window = _window(rig, first)
    assert _window(rig, first) is not window
    assert window.model_bytes == first.model_bytes > 0
    assert rig.cache.diagnostics["entry_count"] == 0
    assert rig.cache.diagnostics["resident_bytes"] == 0


def test_window_byte_budget_stays_charged_after_parent_eviction(api):
    rig = _rig(api, max_bytes=700)
    template = _template(rig)
    assert template.model_bytes == 96
    window = _window(rig, template)
    diagnostics = rig.cache.diagnostics["tiers"]["template"]
    assert diagnostics["entry_count"] == 1
    assert diagnostics["resident_bytes"] == 96
    assert diagnostics["eviction_count"] == 1
    assert _window(rig, template) is window


def test_copy_diagnostics_follow_existing_ingress_miss_convention(rig):
    before = rig.cache.diagnostics
    opening = np.repeat(rig.opening, 2)[::2]
    minima = np.array([0.0, 5.0], dtype=np.float32)
    template = _template(rig, opening_ns=opening, minimum_notionals=minima)
    after = rig.cache.diagnostics
    assert after["ingress_copy_count"] - before["ingress_copy_count"] == 2
    assert after["ingress_copied_bytes"] - before["ingress_copied_bytes"] == 32 + 16
    assert _template(rig, opening_ns=opening, minimum_notionals=minima) is template
    assert rig.cache.diagnostics["ingress_copy_count"] == after["ingress_copy_count"]
    tape = _tape(template)
    tape["command_values"] = tape["command_values"].astype(np.float32)
    tape["command_ptr"] = tape["command_ptr"].tolist()
    tape["expiry_ns"] = np.array([-1], dtype=np.int64)
    tape["expiry_present"] = np.array([False])
    request = _request(rig, template, **tape)
    copied = rig.cache.diagnostics
    assert copied["ingress_copy_count"] - after["ingress_copy_count"] == 3
    assert copied["ingress_copied_bytes"] - after["ingress_copied_bytes"] == 24 + 40 + 8
    assert _request(rig, template, **tape) is request
    assert rig.cache.diagnostics["ingress_copy_count"] == copied["ingress_copy_count"]
    _request(rig, template, reuse_request=False, **tape)
    assert rig.cache.diagnostics["ingress_copy_count"] == copied["ingress_copy_count"] + 3
    assert tape["expiry_ns"].tolist() == [-1]


def test_ingress_mutation_does_not_change_prepared_owners_and_changes_keys(rig):
    inputs = _template_inputs(rig)
    template = _template(rig, **inputs)
    tape = _tape(template)
    request = _request(rig, template, **tape)
    signature = request.signature
    inputs["opening_ns"][0] += 1
    inputs["contract_sizes"][0] = 2
    tape["command_values"][0, 0] = 2
    assert template.core.opening[0] == rig.opening[0]
    assert template.core.economics[1][0] == 1
    assert request.core.arrays[2][0, 0] == 1
    assert request.signature == signature
    assert _template(rig, **inputs).signature != template.signature
    assert _request(rig, template, **tape).signature != signature


def test_empty_command_tapes_keep_shapes_and_no_mutable_execution_state(rig):
    template = _template(rig)
    request = _request(rig, template,
        command_ptr=np.zeros(5, dtype=np.int64), command_codes=np.empty((0, 16), dtype=np.int64),
        command_values=np.empty((0, 3)), expiry_ns=np.empty(0, dtype=np.int64),
        expiry_present=np.empty(0, dtype=bool))
    assert request.request_bytes == 40
    assert not any(hasattr(request, name) for name in ("runner", "account", "orders", "rng"))
    assert not any(hasattr(template, name) for name in ("runner", "account", "orders", "rng"))
