"""Different retained artifacts must never become a matched speed claim."""
import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "tools/q121_runtime/order_evidence.py"
spec = importlib.util.spec_from_file_location("q121_order_evidence", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def row(backend, **changes):
    return dict(profile="research", input_mode="orders", backend=backend,
        bars=513, warmups=3, repetitions=20, actual_fill_count=16,
        materialized_fill_rows=16, observed_callbacks_per_run=[0]*20,
        p50_ms=10 if backend == "python" else 20,
        p95_ms=15 if backend == "python" else 30, **changes)


def test_mismatched_materialization_suppresses_performance_ratio():
    a, b = row("python"), row("rust")
    a["materialized_fill_rows"] = 0
    result = module.cost_comparisons([a, b])[0]
    assert result["status"] == "NOT_COMPARABLE_OUTPUT_MISMATCH"
    assert result["mismatched_fields"] == ["materialized_fill_rows"]
    assert result["rust_over_python_p50"] is None
    assert result["rust_over_python_p95"] is None


def test_matched_slower_rust_is_reported_without_renaming_the_result():
    result = module.cost_comparisons([row("python"), row("rust")])[0]
    assert result["status"] == "MATCHED_CURRENT_FIXTURE"
    assert result["rust_over_python_p50"] == result["rust_over_python_p95"] == 2


@pytest.mark.parametrize("rows", [[row("python")], [row("python"), row("python")]])
def test_incomplete_or_duplicate_cost_cells_fail_closed(rows):
    with pytest.raises(ValueError):
        module.cost_comparisons(rows)
