"""Exact normalization body and numeric oracles, never an engine/native call."""
import ast
import hashlib
import json
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from numbers import Integral, Real
from pathlib import Path
import warnings

import numpy as np
import pytest

from .test_target_wfo_work_bridge import bridge, executions, runtime

ROOT = Path(__file__).resolve().parents[2]


def normalizer():
    path = ROOT / "src/quantbt/backends/native_wfo_support.py"
    nodes = [n for n in ast.parse(path.read_bytes()).body
        if isinstance(n, ast.FunctionDef) and n.name == "_candidate_ids"]
    assert len(nodes) == 1
    namespace = dict(np=np, Decimal=Decimal, InvalidOperation=InvalidOperation,
        Integral=Integral, Real=Real)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    return namespace["_candidate_ids"]


def previous_normalizer():
    path = ROOT / "tests/q12116/fixtures/actual_work_source_baselines.json"
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "ec38acd789bf8b8ead3f05868bf4892c826aaf5be392820aceb03e5f8af2c98f"
    baseline = json.loads(raw)["files"]["src/quantbt/backends/native_wfo_support.py"]
    assert baseline["original_source_sha256"] == "23d3841095bdc11fdab53cbae8b2309e1b2150905ed81e0ef82c9e61372830e8"
    node = next(n for n in ast.parse(baseline["definition"]).body if isinstance(n, ast.FunctionDef) and n.name == "_candidate_ids")
    namespace = dict(np=np)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    return namespace["_candidate_ids"]


@pytest.mark.parametrize("value", [0, (1 << 53) + 1, (1 << 63) + 1, (1 << 64) - 1])
@pytest.mark.parametrize("container", [list, lambda x: np.array(x, dtype=np.uint64),
    lambda x: np.array(x, dtype=object)])
def test_exact_integer_boundaries_never_pass_through_float(value, container):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = normalizer()(container([value]), expected_size=1)
    assert result.tolist() == [value] and result.dtype == np.uint64


def test_mixed_sequences_preserve_the_integer_before_numpy_promotion():
    assert normalizer()([(1 << 53) + 1, 2.0], expected_size=2).tolist() == [(1 << 53) + 1, 2]


@pytest.mark.parametrize("values", [[1, 2, 3], (1.0, 2.0, 3.0), ["1", "2.0", "3e0"],
    [Decimal("1"), Decimal("2.0"), Decimal("3")], [Fraction(1), Fraction(2), Fraction(3)],
    np.array([1, 2, 3], dtype=np.int32)])
def test_existing_integral_input_forms_have_the_same_small_ids(values):
    assert normalizer()(values, expected_size=3).tolist() == [1, 2, 3]


@pytest.mark.parametrize("value", [True, np.bool_(False), -1, (1 << 64),
    1.5, float("nan"), float("inf"), float(1 << 64), "NaN", "Inf", "1.5", "18446744073709551616",
    Decimal("1.000000000000000000001"), Decimal("1e1000000000"), complex(1, 0), None])
def test_invalid_values_never_wrap_round_or_become_valid_ids(value):
    with pytest.raises(ValueError):
        normalizer()([value], expected_size=1)


def test_booleans_in_mixed_inputs_cannot_be_promoted_into_integer_ids():
    with pytest.raises(ValueError): normalizer()([True, 2], expected_size=2)


@pytest.mark.parametrize("values", [[1, 1], [1, 1.0], ["1", Decimal("1")]])
def test_duplicates_remain_duplicates_after_exact_normalization(values):
    with pytest.raises(ValueError, match="unique"):
        normalizer()(values, expected_size=2)


def test_distinct_adjacent_large_ids_are_not_falsely_merged():
    values = [(1 << 53), (1 << 53) + 1]
    assert normalizer()(values, expected_size=2).tolist() == values


def test_output_remains_owned_contiguous_and_independent_of_input_mutation():
    original = np.arange(8, dtype=np.uint64)[::2]
    result = normalizer()(original, expected_size=4)
    assert result.flags.c_contiguous and result.flags.owndata
    original[:] = 99
    assert result.tolist() == [0, 2, 4, 6]


@pytest.mark.parametrize("values,size", [(None, None), ([1], 2), ([[1]], 1), ([], True), ([], -1)])
def test_required_shape_and_size_contract_is_explicit(values, size):
    with pytest.raises(ValueError): normalizer()(values, expected_size=size)


def test_default_and_empty_ids_keep_the_declared_contract():
    assert normalizer()(None, expected_size=3).tolist() == [0, 1, 2]
    assert normalizer()([], expected_size=0).dtype == np.uint64


@pytest.mark.parametrize("values,size", [(None, 4), ([7, 4, 0], 3), ([7.0, 4.0, 0.0], 3),
    (["7", "4", "0"], 3), (np.arange(8, dtype=np.int64)[::2], 4), ([], 0)])
def test_unaffected_valid_contract_matches_the_exact_saved_old_body(values, size):
    np.testing.assert_array_equal(normalizer()(values, expected_size=size),
        previous_normalizer()(values, expected_size=size))


@pytest.mark.parametrize("identifier", [(1 << 53) + 1, (1 << 63) + 1, (1 << 64) - 1])
def test_real_normalizer_and_capture_preserve_selected_large_identity(monkeypatch, bridge, identifier):
    owner, batch, events, expected, _ = runtime(monkeypatch, bridge, candidate_ids=(identifier, 11))
    monkeypatch.setitem(owner.audit_prepared_batch.__func__.__globals__, "_candidate_ids", normalizer())
    capture = bridge.TargetWfoWorkCapture()
    assert owner.audit_prepared_batch(batch, selected_candidate_ids=np.array([identifier], dtype=np.uint64),
        expected_intent_fingerprint="b" * 64, work_capture=capture) is expected
    assert len(executions(events)) == 1
    assert capture.snapshot().capture_complete
    assert [(r.candidate_id, r.fold_id) for r in capture.snapshot().rows] == [(identifier, 20), (identifier, 10)]
