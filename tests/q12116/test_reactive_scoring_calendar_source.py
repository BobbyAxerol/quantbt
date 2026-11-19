"""Placement guards complement, not replace, later native compiler/runtime proof."""
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[2]


def source(path):
    return (ROOT / path).read_text()


@pytest.mark.parametrize("name", ["ReactiveNumericRunnerCore", "ReactiveCandidateBatchRunnerCore",
                                  "ReactiveNumericRunOutputCore", "ReactiveCandidateBatchRunOutputCore"])
def test_calendar_getters_are_in_the_exact_pyo3_impl_not_only_a_private_impl(name):
    text = source("rust/native_event/src/reactive_numeric.rs")
    marker = "#[pymethods]\nimpl " + name + " {"
    assert text.count(marker) == 1
    block = text.split(marker, 1)[1].split("\n}\n", 1)[0]
    assert block.count("fn scoring_calendar_snapshot") == 1
    if "RunnerCore" in name:
        assert block.count("fn enable_scoring_calendar_capture") == 1


def test_binding_uses_actual_validated_window_before_returning_run_output():
    text = source("rust/native_event/src/reactive_numeric.rs")
    start = text.index("    fn new_run_output(")
    block = text[start:text.index("    fn final_step(", start)]
    assert block.count("work.bind_calendar_window(start_bar, end_bar)") == 1
    assert block.index("start_bar >= end_bar") < block.index("work.bind_calendar_window")
    assert block.index("work.bind_calendar_window") < block.index("Ok(ReactiveRunData")


def test_counter_entry_and_completion_bracket_the_original_reducer_once():
    text = source("rust/native_event/src/reactive_numeric.rs")
    start = text.index("    fn record_step_native(")
    block = text[start:text.index("    fn record_step(", start)]
    assert block.count("work.enter_observation(bar)") == 1
    assert block.count("work.complete_observation(bar, observation.is_ok(), reducer.work_snapshot())") == 1
    assert block.index("work.enter_observation(bar)") < block.index("reducer.observe(")
    assert block.index("reducer.observe(") < block.index("work.complete_observation") < block.index("observation?;")


def test_counter_hook_covers_both_regular_and_sparse_native_bar_loops():
    text = source("rust/native_event/src/reactive_numeric.rs")
    assert text.count("Self::record_step_native(") == 2
    assert text.count("work.bind_calendar_window(start_bar, end_bar)") == 1
    assert "candidate.core.new_run_output(" in text


def test_v1_export_and_validator_still_refuse_a_scored_bar_conversion():
    rust = source("rust/native_event/src/reactive_numeric/work.rs")
    assert 'result.set_item("scored_bars", py.None())?' in rust
    assert 'result.set_item("six_counter_complete", false)?' in rust
    python = source("src/quantbt/optimization/reactive_reducer_work.py")
    assert 'value["scored_bars"] is None and value["six_counter_complete"] is False' in python
    assert 'SCHEMA = "quantbt.reactive.reducer_work.v1"' in python


def test_new_calendar_capability_is_additive_and_exact():
    root = source("rust/native_event/src/lib.rs")
    assert root.count('"REACTIVE_SCORING_CALENDAR_SCHEMA_V1"') == 1
    assert "reactive_numeric::REACTIVE_SCORING_CALENDAR_SCHEMA_V1" in root
    domain = source("rust/crates/quantbt-domain/src/scoring_calendar_work.rs")
    assert '"quantbt.reactive.scoring_calendar.v1"' in domain
    assert '"reactive_scalar_reducer_calendar_bar_visits_v1"' in domain
    assert "AccountState" not in domain and "FinancialAccountV1" not in domain


def test_calendar_counter_is_only_updated_from_actual_observation_hooks():
    rust = source("rust/native_event/src/reactive_numeric/work.rs")
    assert rust.count("calendar.enter(bar)") == rust.count("calendar.complete(bar, succeeded)") == 1
    assert re.search(r"if let Some\(calendar\) = &mut state.scoring_calendar \{\s*calendar.enter\(bar\);", rust)
    assert "calendar.finish(calendar_succeeded)" in rust
