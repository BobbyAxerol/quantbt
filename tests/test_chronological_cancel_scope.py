"""Pure source-contract tests; no backend, native, or account imports."""

from __future__ import annotations

from collections.abc import Mapping
import ast
import copy
from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import importlib
import importlib.abc
from pathlib import Path
import pickle
import struct
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def api(monkeypatch):
    root = Path(__file__).resolve().parents[1] / "src" / "quantbt"
    prefix = "_chronological_cancel_scope_test"
    for suffix, directory in (("", root), (".core", root / "core")):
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
                raise AssertionError(f"forbidden financial import: {fullname}")
            return None

    monkeypatch.setattr(sys, "meta_path", [PureImportsOnly(), *sys.meta_path])
    scope = importlib.import_module(prefix + ".core.chronological_cancel_scope")
    orders = importlib.import_module(prefix + ".core.orders")
    schema = importlib.import_module(prefix + ".core.schema")
    yield SimpleNamespace(scope=scope, orders=orders, schema=schema)
    for name in tuple(sys.modules):
        if name.startswith(prefix + "."):
            sys.modules.pop(name, None)


def _cancel(api, **kwargs):
    return api.orders.OrderCommand(timestamp=0, action=api.orders.OrderAction.CANCEL_ALL, **kwargs)


@pytest.mark.parametrize("chronological", (False, True))
def test_callback_v4_defers_scopes_until_dispatch_legacy_expansion_unchanged(api, chronological):
    source = Path(__file__).resolve().parents[1] / "src/quantbt/backends/native_event.py"
    tree = ast.parse(source.read_bytes())
    function = next(node for node in ast.walk(tree)
                    if isinstance(node, ast.FunctionDef) and node.name == "expand_scoped")
    calls = []
    context = object()
    rows = (_cancel(api, tag="focus"),)

    def expand(commands, actual_context):
        calls.append((commands, actual_context))
        return ("legacy-expanded",)

    namespace = dict(CommandBatchView=type("CommandBatchView", (), {}),
        OrderAction=api.orders.OrderAction,
        self=SimpleNamespace(config=SimpleNamespace(chronology=object() if chronological else None),
            _has_string_cancel_scope=lambda command: True,
            _expand_scoped_cancel_all_commands=expand))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[])), str(source), "exec"), namespace)
    result = namespace["expand_scoped"](rows, 1, context=context)
    if chronological:
        assert result is rows and calls == []
    else:
        assert result == ("legacy-expanded",) and calls == [(rows, context)]


def _creator(api, **kwargs):
    fields = dict(
        timestamp=0, symbol="BTC", side=api.schema.OrderSide.BUY,
        order_type=api.schema.OrderType.MARKET, qty=1.0,
    )
    fields.update(kwargs)
    return api.orders.OrderCommand(**fields)


def _relation(api, commands=(5,), offsets=(0, 1), creators=(2,)):
    return api.scope.CancelCreatorScopeV1(
        *(np.asarray(values, dtype=np.int64) for values in (commands, offsets, creators))
    )


def _assert_arrays(plan, commands, offsets, creators):
    native = plan.as_native()
    assert tuple(native) == ("command_indices", "offsets", "creator_indices")
    for name, values in zip(native, (commands, offsets, creators)):
        array = native[name]
        assert array is getattr(plan, name)
        np.testing.assert_array_equal(array, values)
        assert array.dtype == np.dtype(np.int64)
        assert array.ndim == 1 and array.flags.c_contiguous
        assert not array.flags.writeable
        assert type(array.base) is bytes
        with pytest.raises(ValueError):
            array.setflags(write=True)


def test_literal_exact_prefix_compound_none_and_empty_scopes(api):
    creators = {
        8: _creator(api, tag=None),
        2: _creator(api, tag="grid:a", metadata={"campaign_id": "c", "cycle_id": 2, "level_id": 0}),
        9: _creator(api, tag="grid:b", metadata={"campaign_id": "c", "cycle_id": 3, "level_id": 0}),
        1: _creator(api, tag="other", metadata={"campaign_id": None}),
        7: _creator(api, tag="", metadata={"campaign_id": "x"}),
    }
    commands = [
        (16, _cancel(api, tag="absent")),
        (14, _cancel(api, metadata={"campaign_id": None})),
        (11, _cancel(api, tag_prefix="grid:")),
        (13, _cancel(api, tag="")),
        (10, _cancel(api, tag="grid:a")),
        (15, _cancel(api, tag_prefix="")),
        (12, _cancel(api, tag_prefix="grid:", metadata={"campaign_id": "c", "cycle_id": 2, "level_id": 0})),
    ]
    plan = api.scope.compile_cancel_creator_scopes(iter(commands), creators)
    _assert_arrays(
        plan, [10, 11, 12, 13, 14, 15, 16], [0, 1, 3, 4, 5, 7, 12, 12],
        [2, 2, 9, 2, 7, 1, 8, 1, 2, 7, 8, 9],
    )


@pytest.mark.parametrize("key", ["campaign_id", "cycle_id", "level_id"])
def test_missing_and_explicit_none_are_preserved(api, key):
    target = _creator(api)
    match = api.scope.matches_extra_cancel_scope
    assert match(_cancel(api, metadata={key: None}), target)
    assert match(_cancel(api, metadata={key: None}), replace(target, metadata={key: None}))
    assert not match(_cancel(api, metadata={key: None}), replace(target, metadata={key: 0}))
    assert not match(_cancel(api, metadata={key: 0}), target)
    assert match(_cancel(api, metadata={"unrelated": 3}), target)


@pytest.mark.parametrize("left,right,expected", [
    (True, 1, True), (False, 0, True), (1, 1.0, True),
    (np.int64(2), 2.0, True), (np.bool_(True), 1, True),
    (True, 2, False), ("1", 1, False), (0, None, False),
    ([1, 2], [1, 2], True), ({"x": 1}, {"x": True}, True),
])
def test_python_equality_without_serialization_or_stringification(api, left, right, expected):
    assert api.scope.matches_extra_cancel_scope(
        _cancel(api, metadata={"level_id": left}),
        _creator(api, metadata={"level_id": right}),
    ) is expected


def test_only_extra_filters_are_matched_and_only_cancel_all_requires_them(api):
    cancel = _cancel(
        api, symbol="ETH", side=api.schema.OrderSide.SELL,
        order_type=api.schema.OrderType.LIMIT, parent_order_id="p",
        group_id="g", oco_group_id="o", tag="grid",
    )
    assert api.scope.matches_extra_cancel_scope(cancel, _creator(api, tag="grid"))
    assert api.scope.requires_extra_cancel_scope(cancel)
    assert not api.scope.requires_extra_cancel_scope(_creator(api, tag="grid"))
    assert not api.scope.requires_extra_cancel_scope(_cancel(api, metadata={"unrelated": 1}))
    assert api.scope.requires_extra_cancel_scope(_cancel(api, metadata={"level_id": None}))
    assert api.scope.requires_extra_cancel_scope(_cancel(api, tag_prefix=""))
    assert not api.scope.requires_extra_cancel_scope(_cancel(api, tag=None))


@pytest.mark.parametrize("value", [np.array([]), np.array([1]), np.array([1, 2])])
@pytest.mark.parametrize("on_cancel", [False, True])
def test_non_scalar_comparisons_are_rejected_even_for_singletons(api, value, on_cancel):
    left, right = (value, 1) if on_cancel else (1, value)
    cancel = _cancel(api, metadata={"level_id": left})
    creator = _creator(api, metadata={"level_id": right})
    with pytest.raises((TypeError, ValueError)):
        api.scope.compile_cancel_creator_scopes([(5, cancel)], {2: creator})
    with pytest.raises(TypeError, match="scalar"):
        api.scope.matches_extra_cancel_scope(_cancel(api, tag_prefix=""), _creator(api, tag=value))


def test_includes_all_source_creators_not_just_earlier_or_live(api):
    creators = {
        0: _creator(api, tag="same", metadata={"accepted": False}),
        99: _creator(api, timestamp=999, tag="same", action=api.orders.OrderAction.REPLACE,
                     target_order_id="old", metadata={"live": False}),
    }
    plan = api.scope.compile_cancel_creator_scopes([(5, _cancel(api, tag="same"))], creators)
    _assert_arrays(plan, [5], [0, 2], [0, 99])


def test_no_scope_returns_none_and_present_empty_is_not_none(api):
    compile_scopes = api.scope.compile_cancel_creator_scopes
    assert compile_scopes([], {}) is None
    assert compile_scopes([(1, _cancel(api)), (2, _creator(api, tag="x"))], {2: _creator(api)}) is None
    plan = compile_scopes([(7, _cancel(api, tag="x")), (3, _cancel(api, tag="y"))], {})
    _assert_arrays(plan, [3, 7], [0, 0, 0], [])


@pytest.mark.parametrize("commands,offsets,creators", [
    ([], [0], []), ([1, 1], [0, 0, 0], []), ([2, 1], [0, 0, 0], []),
    ([-1], [0, 0], []), ([2**32], [0, 0], []),
    ([1], [0], []), ([1], [1, 1], [2]), ([1], [0, 0], [2]),
    ([1, 2, 3], [0, 2, 1, 2], [1, 2]),
    ([1, 2], [0, -1, 0], []), ([1, 2], [0, 3, 2], [1, 2]),
    ([1], [0, 2], [2, 2]), ([1], [0, 2], [3, 2]),
    ([1], [0, 1], [-1]), ([1], [0, 1], [2**32]),
])
def test_malformed_csr_is_rejected(api, commands, offsets, creators):
    with pytest.raises(ValueError):
        _relation(api, commands, offsets, creators)


def test_restarts_repeated_offsets_and_u32_limits_are_valid(api):
    _assert_arrays(
        _relation(api, [0, 1, 2, 2**32 - 1], [0, 2, 2, 2, 4], [0, 2**32 - 1, 0, 2]),
        [0, 1, 2, 2**32 - 1], [0, 2, 2, 2, 4], [0, 2**32 - 1, 0, 2],
    )


@pytest.mark.parametrize("field", range(3))
@pytest.mark.parametrize("value", [
    [1], np.array([True]), np.array([1], dtype=np.int32),
    np.array([1], dtype=np.uint64), np.array([1.0]), np.array([1], dtype=object),
    np.array([[1]], dtype=np.int64), np.array(1, dtype=np.int64),
])
def test_exact_array_types_and_shapes(api, field, value):
    arrays = [np.array([5], dtype=np.int64), np.array([0, 1], dtype=np.int64), np.array([2], dtype=np.int64)]
    arrays[field] = value
    with pytest.raises((TypeError, ValueError)):
        api.scope.CancelCreatorScopeV1(*arrays)


@pytest.mark.parametrize("index", [True, np.bool_(False), -1, 2**32, 1.0, "1", None])
def test_invalid_source_ids_are_rejected_on_both_inputs(api, index):
    with pytest.raises((TypeError, ValueError)):
        api.scope.compile_cancel_creator_scopes([(index, _cancel(api, tag="x"))], {})
    with pytest.raises((TypeError, ValueError)):
        api.scope.compile_cancel_creator_scopes([], {index: _creator(api)})


def test_strict_commands_duplicate_ids_and_amend_metadata_rejected(api):
    compile_scopes = api.scope.compile_cancel_creator_scopes
    with pytest.raises(ValueError, match="unique"):
        compile_scopes([(1, _cancel(api)), (np.int64(1), _creator(api))], {})
    for invalid in (None, {}, SimpleNamespace(action=api.orders.OrderAction.CANCEL_ALL)):
        with pytest.raises(TypeError):
            compile_scopes([(1, invalid)], {})
        with pytest.raises(TypeError):
            compile_scopes([], {1: invalid})
    class DerivedCommand(api.orders.OrderCommand):
        pass
    with pytest.raises(TypeError, match="exact"):
        compile_scopes([(1, DerivedCommand(timestamp=0, action=api.orders.OrderAction.CANCEL_ALL))], {})
    for action in (api.orders.OrderAction.AMEND, api.orders.OrderAction.CANCEL):
        with pytest.raises(ValueError, match="PLACE or REPLACE"):
            compile_scopes([], {1: api.orders.OrderCommand(timestamp=0, action=action, target_order_id="old")})
    with pytest.raises(TypeError):
        compile_scopes([], [])
    with pytest.raises(TypeError):
        compile_scopes([(1,)], {})
    with pytest.raises(TypeError, match="mapping"):
        compile_scopes([(1, _cancel(api, metadata=None))], {})


def test_input_ownership_readonly_slots_copy_and_pickle(api):
    arrays = [np.array([5], dtype=np.int64), np.array([0, 1], dtype=np.int64), np.array([2], dtype=np.int64)]
    plan = api.scope.CancelCreatorScopeV1(*arrays)
    before = plan.fingerprint
    for array in arrays:
        array[:] = 99
    assert not hasattr(plan, "__dict__")
    with pytest.raises(FrozenInstanceError):
        plan.fingerprint = "changed"
    with pytest.raises(FrozenInstanceError):
        plan.command_indices = arrays[0]
    for restored in (plan, copy.copy(plan), copy.deepcopy(plan)):
        _assert_arrays(restored, [5], [0, 1], [2])
        assert restored.fingerprint == before
    for protocol in range(pickle.HIGHEST_PROTOCOL + 1):
        restored = pickle.loads(pickle.dumps(plan, protocol=protocol))
        _assert_arrays(restored, [5], [0, 1], [2])
        assert restored.fingerprint == before
    with pytest.raises(ValueError):
        plan.creator_indices[0] = 10


def test_canonical_fingerprint_and_deterministic_source_identity(api):
    plan = _relation(api)
    payload = b"quantbt.native_event.cancel_creator_scope.v1\0"
    for values in ((5,), (0, 1), (2,)):
        payload += struct.pack("<Q", len(values)) + struct.pack("<" + "q" * len(values), *values)
    assert plan.schema == "quantbt.native_event.cancel_creator_scope.v1"
    assert plan.fingerprint == sha256(payload).hexdigest()
    assert len(plan.fingerprint) == 64
    assert plan.fingerprint != _relation(api, commands=(6,)).fingerprint
    assert plan.fingerprint != _relation(api, creators=(3,)).fingerprint
    assert _relation(api, [5, 6], [0, 1, 1], [2]).fingerprint != _relation(api, [5, 6], [0, 0, 1], [2]).fingerprint
    cancel = _cancel(api, tag="x")
    creators = {9: _creator(api, tag="x"), 2: _creator(api, tag="x")}
    first = api.scope.compile_cancel_creator_scopes([(8, cancel), (4, cancel)], creators)
    second = api.scope.compile_cancel_creator_scopes([(4, replace(cancel, timestamp=99)), (8, cancel)], dict(reversed(list(creators.items()))))
    assert first.fingerprint == second.fingerprint
    creators[2].metadata["level_id"] = "later mutation"
    assert first.fingerprint == second.fingerprint


def test_caps_are_explicit_and_checked_before_comparisons(api, monkeypatch):
    scope = api.scope
    assert scope.MAX_CANCEL_SCOPE_ROWS == 1_000_000
    assert scope.MAX_CANCEL_SCOPE_RELATION_ELEMENTS == 1_000_000
    assert scope.MAX_CANCEL_SCOPE_COMPARISONS == 10_000_000

    class OversizedCreators(Mapping):
        def __len__(self):
            return 10_000_001
        def __iter__(self):
            raise AssertionError("oversized creators must not be scanned")
        def __getitem__(self, key):
            raise AssertionError("oversized creators must not be read")

    with pytest.raises(ValueError, match="comparison cap"):
        scope.compile_cancel_creator_scopes([(5, _cancel(api, tag="x"))], OversizedCreators())
    monkeypatch.setattr(scope, "MAX_CANCEL_SCOPE_ROWS", 1)
    with pytest.raises(ValueError, match="cap"):
        _relation(api, [1, 2], [0, 0, 0], [])
    with pytest.raises(ValueError, match="row cap"):
        scope.compile_cancel_creator_scopes([(1, _cancel(api, tag="x")), (2, _cancel(api, tag="x"))], {})
    monkeypatch.setattr(scope, "MAX_CANCEL_SCOPE_RELATION_ELEMENTS", 1)
    with pytest.raises(ValueError, match="cap"):
        _relation(api, [5], [0, 2], [1, 2])
    with pytest.raises(ValueError, match="relation element cap"):
        scope.compile_cancel_creator_scopes([(5, _cancel(api, tag="x"))], {1: _creator(api, tag="x"), 2: _creator(api, tag="x")})
    monkeypatch.setattr(scope, "MAX_CANCEL_SCOPE_COMPARISONS", 1)
    calls = []
    monkeypatch.setattr(scope, "matches_extra_cancel_scope", lambda *args: calls.append(args))
    with pytest.raises(ValueError, match="comparison cap"):
        scope.compile_cancel_creator_scopes([(5, _cancel(api, tag="x"))], {1: _creator(api), 2: _creator(api)})
    assert calls == []
