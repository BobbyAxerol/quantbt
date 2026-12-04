"""Authored cold array witnesses; no native/optimizer/metric execution."""
from types import SimpleNamespace as NS
import ast
from pathlib import Path

import numpy as np
import pytest

from tools.q121_runtime.carry167_overlap import arrays, compare


def frozen(values, dtype="<i8", shape=None):
    source = np.asarray(values, dtype=dtype)
    return np.frombuffer(source.tobytes(), dtype=source.dtype).reshape(source.shape if shape is None else shape)


def test_exact_and_reshape_only_matches_preserve_every_source_field():
    a = frozen([1, 2, 3, 4], shape=(2, 2))
    native = NS(z=a, a=a, other=frozen([9]))
    wrapper = dict(exact=a, reshape=a.reshape(4), missing=frozen([7]))
    result = compare(native, wrapper)
    rows = {tuple(row["path"]): row for row in result["wrapper_fields"]}
    assert result["native_arrays"] == result["wrapper_arrays"] == 3
    assert rows[("exact",)]["exact_native_path"] == ["a"]
    assert rows[("exact",)]["exact_native_candidates"] == 2
    assert rows[("reshape",)]["reshape_required"] is True
    assert rows[("reshape",)]["exact_native_path"] is None
    assert rows[("missing",)]["flat_native_path"] is None
    assert result["exact_matched_logical_bytes"] == result["distinct_exact_native_bytes"] == 32
    assert result["reshape_only_logical_bytes"] == 32
    assert result["compressed_savings"] == "NOT_MEASURED" and result["reclaimed_bytes"] == 0


def test_repeated_fields_and_empty_matches_do_not_inflate_distinct_bytes():
    a, empty = frozen([1, 2]), frozen([])
    result = compare(NS(a=a, empty=empty), dict(first=a, second=a, empty=empty))
    assert result["exact_matched_arrays"] == 3 and result["empty_exact_matches"] == 1
    assert result["exact_matched_logical_bytes"] == 32 and result["distinct_exact_native_bytes"] == 16


def test_dtype_and_float_bits_are_not_logical_value_equivalence():
    result = compare(NS(a=frozen([1]), negative=frozen([-0.0], "<f8")),
        dict(unsigned=frozen([1], "<u8"), positive=frozen([0.0], "<f8")))
    assert result["exact_matched_arrays"] == 0 and result["reshape_only_logical_bytes"] == 0


@pytest.mark.parametrize("kind", ["writable", "readonly_owning", "object", "structured"])
def test_mutable_or_unsupported_array_ownership_is_rejected(kind):
    array = np.array([1])
    if kind == "readonly_owning": array.flags.writeable = False
    elif kind == "object": array = np.array([object()], dtype=object)
    elif kind == "structured": array = np.array([(1, 2)], dtype=[("x", "i8"), ("y", "i8")])
    with pytest.raises(ValueError, match="mutable|byte owner|primitive"):
        arrays(dict(value=array))


def test_unknown_objects_and_budgets_fail_closed_without_getter_calls():
    class Unknown:
        @property
        def surprise(self): pytest.fail("no getter may be invoked")
    with pytest.raises(ValueError, match="unknown cold tree object"):
        arrays(Unknown())
    with pytest.raises(ValueError, match="node/depth"):
        arrays(dict(a=[None, None, None]), max_nodes=2)
    with pytest.raises(ValueError, match="raw byte"):
        arrays(dict(a=frozen([1, 2])), max_raw_bytes=1)


def test_sealed_runtime_declares_shared_verifier_identity_before_any_worker():
    path = Path(__file__).resolve().parents[2] / "tools/q121_runtime/carry167_overlap_lane.py"
    tree = ast.parse(path.read_bytes())
    seal = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "seal")
    calls = [node for node in ast.walk(seal) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == "dict" and {k.arg for k in node.keywords} == {"interpreter", "python_version"}]
    assert len(calls) == 1
