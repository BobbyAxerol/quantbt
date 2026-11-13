"""Pure AST/accounting checks: no QuantBT, native, optimizer or finance imports."""
import ast
import json

import pytest

from tools.q121_runtime import runtime_wfo_bounds as bounds


def source(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return bounds.Source(path)


def test_numeric_payload_includes_base64_padding_but_not_object_memory():
    value = bounds.numeric_payload((768, 1))
    assert value == dict(shape_upper=[768, 1], numeric_buffer_upper_bytes=6144,
                         base64_payload_upper_bytes=8192, base64_json_string_upper_bytes=8194)
    assert bounds.numeric_payload((1,), 1)["base64_payload_upper_bytes"] == 4
    assert bounds.numeric_payload((0,))["base64_json_string_upper_bytes"] == 2
    assert "memory_upper_bytes" not in value


@pytest.mark.parametrize("shape,itemsize", [((-1,), 8), ((True,), 8), ((1.5,), 8), ((1,), 0)])
def test_numeric_payload_rejects_non_source_shapes(shape, itemsize):
    with pytest.raises(ValueError):
        bounds.numeric_payload(shape, itemsize)


def test_declared_fields_does_not_execute_dataclass_or_imports():
    tree = ast.parse("import quantbt\nraise RuntimeError('do not execute')\n"
                     "class Result:\n equity: pd.Series\n metadata: dict = field(default_factory=dict)\n"
                     " @property\n def derived(self): pass\n")
    assert bounds.declared_fields(tree, "Result") == {"equity": "pd.Series", "metadata": "dict"}


def test_source_pins_writer_refs_and_structural_guards(tmp_path):
    value = source(tmp_path, "fake.py", "def writer():\n return np.zeros((768, 1), dtype=np.float64)\n")
    assert value.has("np.zeros((768,1),dtype=np.float64)")
    assert not value.has("np.zeros((769,1),dtype=np.float64)")
    assert value.ref("writer")["line"] == 1
    assert len(value.sha256) == 64
    assert "return" not in json.dumps(value.ref("writer"))


def test_metadata_inventory_keeps_unknown_dynamic_spreads_unexecuted(tmp_path):
    value = source(tmp_path, "fake.py", "result = BacktestResult(metadata={'a': 1, **dynamic, 'b': []})\n")
    assert value.metadata_keys("BacktestResult") == ["a", "b"]
    assert value.metadata_keys("Other") == []


def test_fixture_guards_are_exact_not_measured_sizes(tmp_path):
    cross = source(tmp_path, "cross.py", "MODE4_FOLDS=2\nMODE4_TRIALS=2\nMODE5_TRIALS=4\nFINANCE_CEILING=23\n")
    handoff = source(tmp_path, "handoff.py", "pd.date_range('2020-12-16', periods=32*24, freq='h', tz='UTC')\n"
                     "ranges={'period': (6,24,1)}\n"
                     "dict(initial_capital=20000., fee=.0005, slippage=.0001, alloc_per_trade=.5, "
                     "leverage=1., use_funding=False, symbols=['DEMO'])\n")
    value = bounds._fixture(cross, handoff)
    assert value["continuous_evaluations_per_arm_upper"] == 5
    assert value["annual_views"] == 2 and value["financial_invocations_upper"] == 23
    changed = source(tmp_path, "changed.py", "MODE4_FOLDS=2\nMODE4_TRIALS=2\nMODE5_TRIALS=5\nFINANCE_CEILING=23\n")
    with pytest.raises(ValueError, match="contract changed"):
        bounds._fixture(changed, handoff)


def test_module_has_no_production_imports_or_execution_entrypoint():
    tree = ast.parse(bounds.Path(bounds.__file__).read_bytes())
    imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    imports += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not any(n.split('.')[0] in {"quantbt", "quantbt_native", "_quantbt_native", "optuna", "numpy"}
                   for n in imports)
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec", "compile"}
                   for n in ast.walk(tree))


def test_actual_source_ast_report_is_private_json_and_never_complete():
    checkout = bounds.Path(__file__).resolve().parents[2]
    report = bounds.analyze(checkout, checkout / "src")
    encoded = json.dumps(report, allow_nan=False)
    assert report["complete_output_upper_bound_proven"] is False
    assert report["complete_output_upper_bytes"] is None
    assert report["financial_calls"] == report["production_imports"] == 0
    assert set(report["domains"]) == {"backtest_result", "wfo_graph", "continuous_retention", "export", "read_graph"}
    rows = {r["path"]: r for r in report["domains"]["backtest_result"]}
    assert rows["equity"]["numeric_buffer_upper_bytes"] == 6144
    assert rows["equity"]["json_upper_bytes"] is None
    assert rows["initial_capital"]["json_upper_bytes"] == 7
    assert all(r["writer_refs"] and r["reason"] for domain in report["domains"].values() for r in domain)
    assert '"bytes_base64"' not in encoded and '"array_data"' not in encoded
    assert report["domains"]["export"][0]["json_upper_bytes"] is None
    assert report["domains"]["read_graph"][0]["status"] == "UNKNOWN"
    retention = {r["path"]: r for r in report["domains"]["continuous_retention"]}
    assert retention["entries"]["cardinality_upper"] == 5
    assert retention["entries[].evaluation.annual_views"]["cardinality_upper"] == 2
    assert retention["*._snapshot_layout.array.owner"]["json_upper_bytes"] is None
    assert retention["*._snapshot_layout.array.dtype"]["status"] == "UNKNOWN"


def market_source():
    checkout = bounds.Path(__file__).resolve().parents[2]
    return checkout / "src/quantbt/core/preprocessor.py"


def test_market_array_chain_positive():
    assert bounds.market_array_chain(bounds.Source(market_source()))


@pytest.mark.parametrize("old,new", [
    ("def build_market_arrays(", "def unrelated_allocator("),
    ("market = build_market_arrays(", "market = different_allocator("),
    ("        idx=idx,", "        idx=other_index,"),
    ("return market.closes, market.highs", "return other.closes, market.highs"),
    ("closes = np.zeros((n, s), dtype=np.float64)", "closes = np.zeros((n+1, s), dtype=np.float64)"),
    ("closes = np.zeros((n, s), dtype=np.float64)", "closes = np.zeros((n, s), dtype=np.float32)"),
    ("closes = np.ascontiguousarray(closes, dtype=np.float64)",
     "closes = np.ascontiguousarray(closes, dtype=np.float32)"),
    ("    n = len(idx)", "    n = len(idx)+1"),
    ("    s = len(symbols)", "    s = len(symbols)+1"),
    ("        closes=closes,", "        closes=highs,"),
    ("    return PreparedMarketArrays(", "    closes = np.zeros((1000, 1))\n    return PreparedMarketArrays("),
])
def test_market_array_chain_rejects_disconnected_sources(tmp_path, old, new):
    text = market_source().read_text()
    assert old in text
    changed = source(tmp_path, "mutated.py", text.replace(old, new))
    assert not bounds.market_array_chain(changed)
