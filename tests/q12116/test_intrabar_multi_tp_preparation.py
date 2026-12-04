"""Cold preparation admission with fake native handles, never financial execution."""

from __future__ import annotations

import hashlib
import importlib
import importlib.abc
import json
from fractions import Fraction
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest


_OMITTED = object()


@pytest.fixture
def api(monkeypatch):
    root = Path(__file__).resolve().parents[2] / "src" / "quantbt"
    prefix = "_q12116_intrabar_multi_tp_preparation"
    for suffix, directory in (
        ("", root),
        (".preparation", root / "preparation"),
        (".contracts", root / "contracts"),
    ):
        package = ModuleType(prefix + suffix)
        package.__path__ = [str(directory)]
        monkeypatch.setitem(sys.modules, prefix + suffix, package)

    class PureImportsOnly(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0] in {
                "quantbt", "_quantbt_native", "quantbt_native", "numba", "optuna",
            }:
                raise AssertionError(f"forbidden production/native/JIT import: {fullname}")
            if fullname.startswith(prefix + ".") and any(
                word in fullname for word in ("account", "kernel", "backends")
            ):
                raise AssertionError(f"forbidden financial import: {fullname}")
            return None

    monkeypatch.setattr(sys, "meta_path", [PureImportsOnly(), *sys.meta_path])
    owner = importlib.import_module(prefix + ".preparation.native_execution")
    subject = importlib.import_module(prefix + ".preparation.native_intrabar_requests")
    cache_types = importlib.import_module(prefix + ".preparation.cache")
    yield SimpleNamespace(owner=owner, subject=subject, cache_types=cache_types, prefix=prefix)
    for name in tuple(sys.modules):
        if name.startswith(prefix + "."):
            sys.modules.pop(name, None)


def _owned(value):
    if not isinstance(value, np.ndarray):
        return value
    result = value.copy(order="C")
    result.flags.writeable = False
    return result


def _fingerprint(market, arrays, kwargs):
    digest = hashlib.sha256(b"fake-intrabar-transport-only")
    digest.update(market.fingerprint.encode("ascii"))
    for name, value in (
        *((str(index), array) for index, array in enumerate(arrays)),
        *kwargs.items(),
    ):
        digest.update(name.encode("ascii"))
        if isinstance(value, np.ndarray):
            digest.update(str((value.dtype, value.shape)).encode("ascii"))
            digest.update(value.tobytes())
        else:
            digest.update(json.dumps(value).encode("ascii"))
    return digest.hexdigest()


@pytest.fixture
def rig(api):
    state = SimpleNamespace(
        calls=[], capability_calls=0, margin_schema=1, multi_tp_schema=1,
        capabilities={"native_intrabar_multi_tp_v1": True}, reject_constructor=False,
    )

    class Core:
        @staticmethod
        def entry_margin_policy_schema_version():
            return state.margin_schema

        @staticmethod
        def multi_tp_schema_version():
            return state.multi_tp_schema

        @classmethod
        def from_prepared(cls, market, *arrays, **kwargs):
            state.calls.append(SimpleNamespace(market=market, arrays=arrays, kwargs=kwargs))
            if state.reject_constructor:
                raise ValueError("fake authoritative request rejection")
            owned_arrays = tuple(_owned(array) for array in arrays)
            owned_kwargs = {name: _owned(value) for name, value in kwargs.items()}
            quantity_rule = None
            if owned_kwargs.get("multi_tp_targets") is not None or owned_kwargs.get("risk_order_policy") == 2:
                quantity_rule = "bounded_ulp_lot_floor_v2"
            return SimpleNamespace(
                fingerprint=_fingerprint(market, owned_arrays, owned_kwargs),
                arrays=owned_arrays, kwargs=owned_kwargs,
                requested_quantity_rule_v2=lambda: quantity_rule,
            )

    def capabilities():
        state.capability_calls += 1
        return state.capabilities

    def requested_quantity_descriptor():
        return {
            "schema": "quantbt.native_event.requested_quantity_descriptor.v2",
            "authority": "shared_native_numeric",
            "rule": "bounded_ulp_lot_floor_v2",
            "max_quantized_count": 9_007_199_254_740_991,
            "legacy_default_unchanged": True,
            "surfaces": ("owned_targets", "ordered_intrabar"),
        }

    native = SimpleNamespace(
        FullPreparedMarketCore=object,
        NativeExecutionTemplateCore=object,
        NativeExecutionRequestCore=object,
        NativeIntrabarRequestCore=Core,
        capabilities=capabilities,
        event_requested_quantity_descriptor_v2=requested_quantity_descriptor,
    )
    cache = api.owner.NativeExecutionPreparationCache(
        api.cache_types.CachePolicy(max_bytes=1_000_000, max_entries=32), module=native,
    )
    market = api.owner.NativePreparedMarket(
        core=SimpleNamespace(bars=3, fingerprint="immutable-market-core"),
        signature="immutable-market", symbols=("ETH",), prepared_bytes=0,
        ingress_copy_count=0, ingress_copied_bytes=0,
    )
    kwargs = dict(
        entry_side=np.array([1, 0, 0], dtype=np.int8),
        entry_size=np.array([10.0, 0.0, 0.0], dtype=np.float64),
        stop_value=None, take_profit_value=None, trailing_value=None,
        exit_long=None, exit_short=None, level_mode=1,
        initial_capital=1_000.0, leverage=1.0, maintenance_ratio=0.005,
        margin_buffer=0.0, contract_size=1.0, fee_rate=0.0004, slippage_rate=0.0,
        sizing_mode=1, fixed_notional=0.0, equity_fraction=1.0, risk_fraction=0.0,
        qty_step=1.0, min_qty=0.0, min_notional=0.0, tick_size=1.0,
        bar_timestamp_semantics=1, same_bar_policy=4, take_profit_gap_policy=1,
        close_on_last_bar=False, entry_margin_policy=2,
    )
    return SimpleNamespace(
        api=api, cache=cache, market=market, native=native, state=state, kwargs=kwargs,
    )


def _targets(*, bars=3, width=2):
    cell = np.array([1, 10, 1, 1, 1, max(4, width), 0], dtype=np.int64)
    return np.tile(cell, (bars, width, 1))


def _prepare(rig, targets=_OMITTED, **overrides):
    kwargs = {**rig.kwargs, **overrides}
    if targets is not _OMITTED:
        kwargs["multi_tp_targets"] = targets
    return rig.cache.intrabar_request(rig.market, **kwargs)


def _assert_preconstructor_rejection(rig):
    assert not rig.state.calls
    assert rig.cache._request_cache.diagnostics["entry_count"] == 0
    assert rig.cache._ingress_copy_count == 0
    assert rig.cache._ingress_copied_bytes == 0


@pytest.mark.parametrize("dtype", (
    np.float64, np.float32, np.bool_, object, np.int32, np.uint64, np.complex128, "U3",
))
def test_non_int64_dtype_rejects_without_coercion_or_native_call(rig, dtype):
    with pytest.raises(ValueError, match="exact dtype int64 without coercion"):
        _prepare(rig, _targets().astype(dtype))
    _assert_preconstructor_rejection(rig)
    assert rig.state.capability_calls == 0


@pytest.mark.parametrize("bad", (True, np.bool_(False), 1.0, "1", None, 2**63))
def test_nested_transport_cannot_hide_coerced_bool_float_object_or_wide_count(rig, bad):
    targets = _targets().tolist()
    targets[2][1][1] = bad
    with pytest.raises(ValueError, match="exact dtype int64|exact nonboolean integers"):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("shape", (
    (), (7,), (3, 7), (1, 2, 7), (4, 2, 7), (3, 0, 7),
    (3, 65, 7), (3, 2, 6), (3, 2, 8), (3, 2, 7, 1),
))
def test_wrong_rank_bar_count_target_count_or_column_count_rejects(rig, shape):
    with pytest.raises(ValueError, match=r"shape \(bars, 1\.\.64, 7\)"):
        _prepare(rig, np.ones(shape, dtype=np.int64))
    _assert_preconstructor_rejection(rig)


def test_ragged_rows_cannot_enter_native_or_cache(rig):
    targets = _targets().tolist()
    targets[-1].pop()
    with pytest.raises(ValueError):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("column,bad,message", (
    (0, -1, "level_kind"), (0, 3, "level_kind"),
    (3, -1, "qty_kind"), (3, 2, "qty_kind"),
    (6, -1, "rounding"), (6, 5, "rounding"),
))
def test_unknown_kind_or_rounding_in_an_inactive_later_row_rejects(rig, column, bad, message):
    targets = _targets()
    targets[2, 1, column] = bad
    with pytest.raises(ValueError, match=message):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("column", (1, 2, 4, 5))
@pytest.mark.parametrize("bad", (0, -1, np.iinfo(np.int64).min))
def test_level_and_quantity_components_require_positive_exact_counts(rig, column, bad):
    targets = _targets()
    targets[2, 1, column] = bad
    with pytest.raises(ValueError, match="INVALID_COUNT"):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("kind", (0, 1))
def test_absolute_and_distance_levels_require_denominator_one(rig, kind):
    targets = _targets()
    targets[2, 1, :3] = [kind, 10, 2]
    with pytest.raises(ValueError, match="tick counts require denominator one"):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


def test_fixed_lots_require_denominator_one(rig):
    targets = _targets()
    targets[2, 1, 3:6] = [0, 1, 2]
    with pytest.raises(ValueError, match="fixed lots require denominator one"):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


def test_individual_share_above_one_rejects(rig):
    targets = _targets()
    targets[2, 1, 4:6] = [5, 4]
    with pytest.raises(ValueError, match="target share must be"):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


def test_later_row_exact_share_total_above_one_rejects_without_float_rounding(rig):
    maximum = np.iinfo(np.int64).max
    targets = _targets()
    targets[2, :, 4:6] = [[maximum - 1, maximum], [2, maximum]]
    with pytest.raises(ValueError, match="TARGET_OVERSUBSCRIPTION"):
        _prepare(rig, targets)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("policy", (1, 0, 3, True, np.bool_(True), 2.0, "2", None))
def test_multi_tp_requires_explicit_integer_postfee_policy_two(rig, policy):
    with pytest.raises(ValueError, match="entry_margin_policy"):
        _prepare(rig, _targets(), entry_margin_policy=policy)
    _assert_preconstructor_rejection(rig)


def test_omitted_margin_policy_is_not_implicitly_promoted(rig):
    rig.kwargs.pop("entry_margin_policy")
    with pytest.raises(ValueError, match="requires entry_margin_policy=2"):
        _prepare(rig, _targets())
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("policy", (0, 1, 2, 3, 6, 4.0, "4", True, np.bool_(False), np.nan))
def test_multi_tp_requires_exact_modeled_path_four_or_five(rig, policy):
    with pytest.raises(ValueError, match="same_bar_policy 4"):
        _prepare(rig, _targets(), same_bar_policy=policy)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("field", ("tick_size", "qty_step"))
@pytest.mark.parametrize("value", (
    0.0, -1.0, np.nan, np.inf, -np.inf, True, np.bool_(True), "1", None, 10**400,
))
def test_multi_tp_requires_finite_positive_real_tick_and_lot_grids(rig, field, value):
    with pytest.raises(ValueError, match=f"finite positive {field}"):
        _prepare(rig, _targets(), **{field: value})
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("field", ("tick_size", "qty_step"))
def test_positive_grid_that_underflows_native_float_transport_rejects(rig, field):
    value = Fraction(1, 10**400)
    assert value > 0 and float(value) == 0
    with pytest.raises(ValueError, match=f"finite positive {field}"):
        _prepare(rig, _targets(), **{field: value})
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("value", (0.0, 100.0, np.inf, -np.inf))
def test_any_non_nan_scalar_tp_conflicts_even_on_an_inactive_bar(rig, value):
    scalar_tp = np.array([np.nan, np.nan, value])
    with pytest.raises(ValueError, match="scalar take_profit_value to be all NaN"):
        _prepare(rig, _targets(), take_profit_value=scalar_tp)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("path", (4, 5, np.int64(4), np.int64(5)))
@pytest.mark.parametrize("width", (1, 4, 64))
def test_valid_tensor_boundaries_paths_and_all_rounding_codes_reach_one_constructor(rig, path, width):
    targets = _targets(width=width)
    targets[:, :, 6] = np.arange(3 * width).reshape(3, width) % 5
    request = _prepare(
        rig, targets, same_bar_policy=path, entry_margin_policy=np.int64(2),
        tick_size=np.float64(0.5), qty_step=np.float64(0.25),
        take_profit_value=np.full(3, np.nan),
    )
    assert len(rig.state.calls) == 1
    assert rig.state.capability_calls == 1
    call = rig.state.calls[0]
    assert call.kwargs["entry_margin_policy"] == 2
    assert call.kwargs["same_bar_policy"] == int(path)
    np.testing.assert_array_equal(call.kwargs["multi_tp_targets"], targets)
    assert call.kwargs["multi_tp_targets"].dtype == np.dtype(np.int64)
    assert request.market_signature == rig.market.signature
    assert request.template is None and request.workload == "intrabar_bracket_v1"


def test_mixed_specs_and_fixed_quotas_are_transported_without_entry_or_anchor_guesses(rig):
    maximum = np.iinfo(np.int64).max
    row = np.array([
        [0, maximum, 1, 0, maximum, 1, 0],
        [1, 10, 1, 1, 1, 3, 1],
        [2, 1, 10, 1, 1, 3, 4],
    ], dtype=np.int64)
    targets = np.tile(row, (3, 1, 1))
    request = _prepare(
        rig, targets, entry_side=np.zeros(3, dtype=np.int8), entry_size=np.zeros(3),
    )
    np.testing.assert_array_equal(request.core.kwargs["multi_tp_targets"], targets)
    assert len(rig.state.calls) == 1


def test_typed_plan_transport_reuses_exact_specs_and_needs_no_ingress_copy(rig):
    contract = importlib.import_module(rig.api.prefix + ".contracts.intrabar_multi_tp")
    row = (
        contract.MultiTpTargetV1(
            contract.LevelSpecV1("absolute_ticks", 110),
            contract.QuantitySpecV1("share", 1, 4), contract.RoundingMode.EXACT,
        ),
        contract.MultiTpTargetV1(
            contract.LevelSpecV1("distance_ticks", 20),
            contract.QuantitySpecV1("fixed_lots", 2), contract.RoundingMode.FLOOR,
        ),
        contract.MultiTpTargetV1(
            contract.LevelSpecV1("fraction", 1, 10),
            contract.QuantitySpecV1("share", 1, 2), contract.RoundingMode.HALF_EVEN,
        ),
    )
    plan = contract.IntrabarMultiTpPlanV1.for_bars(row, 3)
    targets = plan.as_native()
    assert not targets.flags.writeable and targets.flags.c_contiguous
    request = _prepare(rig, targets)
    assert rig.state.calls[0].kwargs["multi_tp_targets"] is targets
    np.testing.assert_array_equal(request.core.kwargs["multi_tp_targets"], targets)
    assert rig.cache._ingress_copy_count == rig.cache._ingress_copied_bytes == 0


@pytest.mark.parametrize("capabilities", (
    None, {}, [], True, {"native_intrabar_multi_tp_v1": False},
    {"native_intrabar_multi_tp_v1": 1}, {"native_intrabar_multi_tp_v1": np.bool_(True)},
))
@pytest.mark.parametrize("reuse", (True, False))
def test_missing_or_non_exact_capability_rejects_before_constructor(rig, capabilities, reuse):
    rig.state.capabilities = capabilities
    with pytest.raises(RuntimeError, match="lacks native_intrabar_multi_tp_v1"):
        _prepare(rig, _targets(), reuse_request=reuse)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("surface", ("missing", "not_callable"))
def test_old_native_without_callable_capabilities_rejects(rig, surface):
    if surface == "missing":
        del rig.native.capabilities
    else:
        rig.native.capabilities = {"native_intrabar_multi_tp_v1": True}
    with pytest.raises(RuntimeError, match="lacks native_intrabar_multi_tp_v1"):
        _prepare(rig, _targets())
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("version", (None, 0, 2, True, 1.0, "1", np.int64(1)))
@pytest.mark.parametrize("reuse", (True, False))
def test_old_or_wrong_multi_tp_schema_rejects_before_constructor(rig, version, reuse):
    rig.state.multi_tp_schema = version
    with pytest.raises(RuntimeError, match="multi_tp_targets schema 1"):
        _prepare(rig, _targets(), reuse_request=reuse)
    _assert_preconstructor_rejection(rig)


@pytest.mark.parametrize("surface", ("missing", "not_callable"))
def test_missing_callable_multi_tp_schema_rejects(rig, surface):
    core = rig.native.NativeIntrabarRequestCore
    if surface == "missing":
        del core.multi_tp_schema_version
    else:
        core.multi_tp_schema_version = 1
    with pytest.raises(RuntimeError, match="multi_tp_targets schema 1"):
        _prepare(rig, _targets())
    _assert_preconstructor_rejection(rig)


def test_multi_tp_cannot_skip_existing_postfee_schema_guard(rig):
    rig.state.margin_schema = None
    with pytest.raises(RuntimeError, match="post_entry_fee_v1 schema 1"):
        _prepare(rig, _targets())
    _assert_preconstructor_rejection(rig)
    assert rig.state.capability_calls == 0


@pytest.mark.parametrize("surface", ("capability", "schema", "margin_schema"))
def test_cache_hit_rechecks_native_support_before_cache_lookup(rig, surface):
    targets = _targets()
    _prepare(rig, targets)
    before = dict(rig.cache._request_cache.diagnostics)
    if surface == "capability":
        rig.state.capabilities = {}
    elif surface == "schema":
        rig.state.multi_tp_schema = 0
    else:
        rig.state.margin_schema = 0
    with pytest.raises(RuntimeError, match="native_intrabar_multi_tp_v1|schema 1"):
        _prepare(rig, targets)
    assert len(rig.state.calls) == 1
    assert rig.cache._request_cache.diagnostics == before


@pytest.mark.parametrize("policy", (1, 2))
def test_none_preserves_preexisting_cache_key_bytes_and_constructor_kwargs(rig, policy):
    del rig.native.capabilities
    del rig.native.NativeIntrabarRequestCore.multi_tp_schema_version
    if policy == 1:
        del rig.native.NativeIntrabarRequestCore.entry_margin_policy_schema_version
    request = _prepare(rig, entry_margin_policy=policy)
    assert _prepare(rig, None, entry_margin_policy=policy) is request
    assert len(rig.state.calls) == 1
    call = rig.state.calls[0]
    assert "multi_tp_targets" not in call.kwargs
    if policy == 1:
        assert "entry_margin_policy" not in call.kwargs
    else:
        assert call.kwargs["entry_margin_policy"] == 2
    expected_scalars = (
        1, 1_000.0, 1.0, 0.005, 0.0, 1.0, 0.0004, 0.0,
        1, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1, 4, 1, False,
        1, 250_000, False, 1, 1, 1, -1, -1, True, True,
    )
    if policy == 2:
        expected_scalars += ("entry_margin_policy_v1", 2)
    expected_key = (
        rig.api.owner._REQUEST_SCHEMA,
        rig.api.owner._digest(
            rig.api.owner._REQUEST_SCHEMA, rig.api.owner._PREPARATION_SCHEMA,
            rig.market.signature, "intrabar_bracket_v1", expected_scalars, *call.arrays,
        ),
    )
    assert tuple(rig.cache._request_cache._entries) == (expected_key,)
    vector_fields = {
        "entry_side", "entry_size", "stop_value", "take_profit_value", "trailing_value",
        "exit_long", "exit_short",
    }
    expected_kwargs = {
        name: value for name, value in rig.kwargs.items()
        if name not in vector_fields and name != "entry_margin_policy"
    }
    expected_kwargs.update(
        output_profile=1, audit_detail_limit=250_000,
        session_id=None, entry_allowed_at_open=None, force_flat_at_open=None,
        entry_position_policy=1, counter_basis=1, protective_reentry_policy=1,
        max_long_entries_per_session=-1, max_short_entries_per_session=-1,
        cancel_pending_on_session_change=True, suppress_entry_on_force_flat_bar=True,
    )
    if policy == 2:
        expected_kwargs["entry_margin_policy"] = 2
    assert call.kwargs == expected_kwargs
    assert request.request_bytes == 3 * (1 + 8 + 3 * 8 + 2)
    assert rig.cache._request_cache.diagnostics["resident_bytes"] == request.request_bytes
    assert rig.cache._ingress_copy_count == rig.cache._ingress_copied_bytes == 0


@pytest.mark.parametrize("column", range(7))
def test_every_transport_column_and_later_bar_is_part_of_request_identity(rig, column):
    targets = _targets(width=1)
    if column == 2:
        targets[:, :, 0] = 2
    if column == 3:
        targets[:, :, 5] = 1
    first = _prepare(rig, targets)
    changed = targets.copy()
    changed[2, 0, column] = {0: 0, 1: 11, 2: 2, 3: 0, 4: 2, 5: 5, 6: 4}[column]
    second = _prepare(rig, changed)
    assert second is not first and second.signature != first.signature
    assert _prepare(rig, targets.copy()) is first
    assert _prepare(rig, changed.copy()) is second
    assert len(rig.state.calls) == 2
    assert rig.cache._request_cache.diagnostics["entry_count"] == 2


def test_tensor_presence_and_target_width_do_not_alias_scalar_or_each_other(rig):
    disabled = _prepare(rig)
    single = _prepare(rig, _targets(width=1))
    multi = _prepare(rig, _targets(width=2))
    assert len({disabled.signature, single.signature, multi.signature}) == 3
    assert rig.cache._request_cache.diagnostics["entry_count"] == 3
    assert _prepare(rig, None) is disabled
    assert _prepare(rig, _targets(width=1)) is single
    assert _prepare(rig, _targets(width=2)) is multi


@pytest.mark.parametrize("layout,copies", (
    ("contiguous", 0), ("readonly", 0), ("strided", 1), ("fortran", 1), ("list", 1),
))
def test_tensor_uses_existing_ingress_and_cache_byte_accounting(rig, layout, copies):
    disabled = _prepare(rig)
    targets = _targets()
    target_bytes = targets.nbytes
    if layout == "readonly":
        targets.flags.writeable = False
    elif layout == "strided":
        storage = np.empty((3, 2, 14), dtype=np.int64)
        view = storage[:, :, ::2]
        view[:] = targets
        targets = view
    elif layout == "fortran":
        targets = np.asfortranarray(targets)
    elif layout == "list":
        targets = targets.tolist()
    before_copies = rig.cache._ingress_copy_count
    before_bytes = rig.cache._ingress_copied_bytes
    request = _prepare(rig, targets)
    assert request.request_bytes == disabled.request_bytes + target_bytes
    assert rig.cache._request_cache.diagnostics["resident_bytes"] == (
        disabled.request_bytes + request.request_bytes
    )
    assert rig.cache._ingress_copy_count - before_copies == copies
    assert rig.cache._ingress_copied_bytes - before_bytes == copies * target_bytes
    sent = rig.state.calls[-1].kwargs["multi_tp_targets"]
    assert sent.dtype == np.dtype(np.int64) and sent.flags.c_contiguous
    np.testing.assert_array_equal(sent, _targets())
    after = rig.cache._ingress_copy_count, rig.cache._ingress_copied_bytes
    assert _prepare(rig, _targets().tolist()) is request
    assert (rig.cache._ingress_copy_count, rig.cache._ingress_copied_bytes) == after
    assert len(rig.state.calls) == 2


def test_fake_native_owns_tensor_and_caller_mutation_creates_new_request(rig):
    targets = _targets()
    original = targets.copy()
    first = _prepare(rig, targets)
    owned = first.core.kwargs["multi_tp_targets"]
    assert not np.shares_memory(owned, targets) and not owned.flags.writeable
    targets[2, 1, 1] = 20
    second = _prepare(rig, targets)
    assert second is not first and second.signature != first.signature
    np.testing.assert_array_equal(owned, original)
    assert _prepare(rig, original) is first


def test_normalization_does_not_reingest_array_protocol_after_validation(rig):
    class Tensor:
        reads = 0

        def __array__(self, dtype=None, copy=None):
            if dtype is not None:
                return _targets().astype(dtype)
            self.reads += 1
            if self.reads > 1:
                return np.full((3, 2, 7), 99.5)
            return _targets()

    targets = Tensor()
    request = _prepare(rig, targets)
    assert targets.reads == 1
    np.testing.assert_array_equal(request.core.kwargs["multi_tp_targets"], _targets())
    assert rig.cache._ingress_copy_count == 1
    assert rig.cache._ingress_copied_bytes == _targets().nbytes


def test_one_shot_skips_only_python_digest_and_cache_not_native_identity(rig, monkeypatch):
    targets = _targets()
    cached = _prepare(rig, targets)
    before = dict(rig.cache._request_cache.diagnostics)

    def forbidden_digest(*args):
        raise AssertionError("one-shot request must not compute a Python request digest")

    monkeypatch.setattr(rig.api.owner, "_digest", forbidden_digest)
    first = _prepare(rig, targets, reuse_request=False)
    second = _prepare(rig, targets.copy(), reuse_request=False)
    assert first is not second and first is not cached
    assert first.signature == second.signature == cached.signature
    assert first.request_bytes == second.request_bytes == cached.request_bytes
    assert rig.cache._request_cache.diagnostics == before
    assert len(rig.state.calls) == rig.state.capability_calls == 3


def test_one_shot_still_rejects_bad_tensor_without_constructor(rig):
    with pytest.raises(ValueError, match="exact dtype int64"):
        _prepare(rig, _targets().astype(float), reuse_request=False)
    _assert_preconstructor_rejection(rig)


def test_native_constructor_rejection_is_not_cached_counted_or_retried(rig):
    rig.state.reject_constructor = True
    with pytest.raises(ValueError, match="fake authoritative request rejection"):
        _prepare(rig, _targets().tolist())
    assert len(rig.state.calls) == 1
    assert rig.cache._request_cache.diagnostics["entry_count"] == 0
    assert rig.cache._ingress_copy_count == rig.cache._ingress_copied_bytes == 0
