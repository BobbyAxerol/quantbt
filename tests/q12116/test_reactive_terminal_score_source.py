"""Cold contract/placement checks, not native execution or linked FFI proof."""
import ast
from pathlib import Path
import re
from types import SimpleNamespace

import numpy as np
import pytest

from tests.metrics.source_guard import committed_blob
from .test_metric_work_boundaries import bound_adapter, cold, cold_factory, literal_result

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "rust/native_event/src/reactive_numeric.rs"
HELPER = ROOT / "rust/native_event/src/reactive_numeric/score_completion.rs"
PUBLIC = ROOT / "src/quantbt/backends/_native_event_rust.py"


def public_padding():
    tree = ast.parse(PUBLIC.read_bytes())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "RustReactiveNumericCoRuntime")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_pad_terminal_paths")
    namespace = {"np": np, "Mapping": dict, "NativeEventRustBackendError": ValueError}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(PUBLIC), "exec"), namespace)
    return namespace[method.name]


@pytest.mark.parametrize("equity", [0.0, 700.0])
@pytest.mark.parametrize("symbols", [1, 2])
def test_existing_public_contract_retains_terminal_state_and_adds_no_flow(equity, symbols):
    original = {
        "bars_processed": 3, "equity": np.array([1000., 998., equity]),
        "initial_margin": np.array([0., 400., 0.]), "maintenance_margin": np.array([0., 10., 0.]),
        "fees": np.array([0., 2., 0.]), "turnover": np.array([0., 2000., 0.]),
        "funding": np.zeros(3), "positions": np.zeros(3 * symbols),
    }
    before = {key: value.copy() for key, value in original.items() if isinstance(value, np.ndarray)}
    output = public_padding()(SimpleNamespace(idx=range(32), symbols=list(range(symbols))), original)
    assert output["bars_processed"] == 3
    assert output["terminal_path_original_bars"] == 3
    for key in ("equity", "initial_margin", "maintenance_margin"):
        np.testing.assert_array_equal(output[key][:3], original[key])
        np.testing.assert_array_equal(output[key][3:], np.full(29, original[key][-1]))
    for key in ("fees", "turnover", "funding"):
        np.testing.assert_array_equal(output[key][:3], original[key])
        np.testing.assert_array_equal(output[key][3:], np.zeros(29))
    assert output["positions"].shape == (32 * symbols,)
    for key in before:
        np.testing.assert_array_equal(original[key], before[key])
        assert not np.shares_memory(output[key], original[key])


def test_completion_is_guarded_by_actual_terminal_state_and_scalar_retention():
    text = HELPER.read_text()
    assert "if !output.liquidated || output.score_reducer.is_none()" in text
    assert "checked_add(output.bars_processed)" in text
    assert "*next > start_bar && *next <= end_bar" in text
    assert "for bar in next_bar..end_bar" in text
    assert "timestamp_ns_at(bar)" in text
    for field in ("final_equity", "final_positions", "final_initial_margin", "final_maintenance_margin"):
        assert "output." + field in text


def test_completion_records_actual_reducer_calls_not_inferred_work_or_execution():
    text = HELPER.read_text()
    assert text.count("reducer.observe(") == 1
    assert text.index("work.enter_observation(bar)") < text.index("reducer.observe(")
    assert text.index("reducer.observe(") < text.index("work.complete_observation(")
    assert "observation.map_err(PyValueError::new_err)?" in text
    for forbidden in ("advance_bar", "record_step", "invoke_callback", "bars_processed =", "scored_bars =",
                      "score_snapshot =", "reducer.finish(", "inner.positions", "inner.step", "scheduled_commands"):
        assert forbidden not in text


def test_cancellation_is_bounded_and_checked_again_before_finalization():
    text = HELPER.read_text()
    assert "if (bar - next_bar).is_multiple_of(REACTIVE_CANCEL_CHECK_INTERVAL_BARS)" in text
    assert text.count("self.check_interrupt(output)?") == 2
    assert text.index("self.check_interrupt(output)?") < text.index("reducer.observe(")
    assert text.rindex("self.check_interrupt(output)?") > text.index("observation.map_err")


def test_detached_gil_policy_is_preserved_for_metric_completion():
    text = HELPER.read_text()
    assert "if release_between_callbacks {" in text
    assert "py.detach(complete)" in text
    assert "output.gil_acquisitions = output.gil_acquisitions.saturating_add(1)" in text


@pytest.mark.parametrize("method,next_method", [
    ("run_every_bar_window", "run_sparse_range"),
    ("run_sparse_range", "run_block_range"),
    ("run_block_range", "enable_scoring_calendar_capture"),
])
def test_successful_scalar_routes_complete_calendar_before_finishing(method, next_method):
    text = NATIVE.read_text()
    block = text[text.index("    fn " + method + "("):text.index("    fn " + next_method + "(")]
    calls = list(re.finditer(
        r"self\.complete_terminal_score_calendar\(\s*py,\s*release_between_callbacks,"
        r"\s*&mut output,\s*start_bar,\s*end_bar,?\s*\)\?;",
        block,
    ))
    assert block.count("self.complete_terminal_score_calendar(") == 1
    call, = calls
    assert block.index("self.check_interrupt(&mut output)?;") < call.start()
    assert call.end() < block.index("self.finish_run_output(&mut output);")


def test_failed_batch_candidate_prefixes_are_not_completed():
    text = NATIVE.read_text()
    marker = "for (candidate, output) in self.candidates.iter_mut().zip(outputs.iter_mut()) {"
    block = text[text.index(marker):text.index("        let candidate_error_codes =", text.index(marker))]
    assert "if candidate.error_code == 0 {" in block
    assert block.index("if candidate.error_code == 0 {") < block.index(".complete_terminal_score_calendar(")
    assert block.index(".complete_terminal_score_calendar(") < block.index("candidate.core.finish_run_output(output)")


def test_existing_meta_observer_censors_liquidation_before_metric_eligibility(cold):
    text = committed_blob(
        "949e05bbb67bd3c19493d6f13b7a60331de38adb",
        "src/quantbt/optimization/meta_selection/observer.py",
        "2e65e3d3d807e487653413fb3cee67c2ef9f080fb1a34e6b7e904c33f4e1b19c",
    ).decode()
    assert "elif result.liquidated:\n            status = OutcomeStatus.CENSORED" in text
    assert text.index("elif result.liquidated:") < text.index("elif count < 2:")

    for liquidated in (True, False):
        result = literal_result(
            cold, equity=[100.0, 0.0, 10.0, 10.0, 10.0, 10.0],
            returns=[0.0, -1.0, np.nan, np.nan, np.nan, np.nan],
        )
        result.liquidated = liquidated
        result.metadata["return_contract"] = cold.observer.POSITIVE_CAPITAL_PREFIX
        adapter, options = bound_adapter(cold, result)
        observation = adapter.observe(result, report={"sharpe": 2.0, "num_trades": 3}, **options)
        assert observation.status is cold.observer.OutcomeStatus.CENSORED
        assert observation.sample_count == 2

    exhausted = literal_result(cold, equity=[0.0] * 6, returns=[np.nan] * 6)
    exhausted.metadata["return_contract"] = cold.observer.POSITIVE_CAPITAL_PREFIX
    adapter, options = bound_adapter(cold, exhausted)
    observation = adapter.observe(exhausted, report={"sharpe": 2.0, "num_trades": 3}, **options)
    assert observation.sample_count == 0
    assert observation.status is cold.observer.OutcomeStatus.CENSORED


def test_legacy_reducer_formula_is_unchanged_by_completion_hook():
    text = HELPER.read_text()
    assert "score_sharpe" not in text and "daily_points" not in text
    assert "trading_days" not in text and "bar_annualization" not in text
