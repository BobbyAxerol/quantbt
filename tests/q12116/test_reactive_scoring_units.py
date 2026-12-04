"""Cold unit mapping, not native/public execution or producer attestation."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import importlib.util
import json
from pathlib import Path
import pickle
import sys

import pytest

from .test_reactive_work_ledger import modules, snapshots, precomputed
from .test_reactive_calendar_source import source
from .test_reactive_wfo_capture import cold

ROOT = Path(__file__).resolve().parents[2]
UNIT = "reactive_scalar_reducer_calendar_bar_visits_v1"


@pytest.fixture
def qualified(modules, monkeypatch):
    package = modules.ledger.__name__.removesuffix("reactive_work_ledger")
    spec = importlib.util.spec_from_file_location(package + "reactive_scoring_units",
        ROOT / "src/quantbt/optimization/reactive_scoring_units.py")
    loaded = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, loaded)
    spec.loader.exec_module(loaded)
    modules.mapping = loaded
    return modules


def mapped(modules, parts):
    return modules.ledger.build_reactive_work_ledger(*parts, scoring_unit=UNIT).metadata()


@pytest.mark.parametrize("route", ["scalar", "process", "metric", "metric_process", "batch", "cold_oos"])
def test_explicit_completed_visits_not_physical_steps_or_samples(qualified, route):
    parts = snapshots(qualified, route)
    result = mapped(qualified, parts)
    count = 2 if route == "batch" else 1
    assert result["schema"] == "quantbt.actual_work.reactive_ledger.v3"
    assert result["scoring_unit"] == UNIT
    assert result["source_coverage_complete"] and result["execution_counter_values_available"]
    assert result["scored_bars"] == result["counters"]["scored_bars"]["value"] == 2 * count
    assert result["scoring_status"] == "MEASURED"
    assert not result["six_counter_complete"] and not result["whole_study_qualified"]
    assert not result["coverage_complete"]
    assert not any(result["scoring_mapping_limits"].values())
    assert result["external_metric_work"] == "NOT_OBSERVED_NOT_ZERO"
    # The same saved source still renders exactly its original V1 contract.
    old = qualified.ledger.build_reactive_work_ledger(*parts).metadata()
    assert old["schema"].endswith("v1") and old["scored_bars"] is None
    assert "scoring_unit" not in old and "execution_counter_values_available" not in old


def test_batch_shared_callback_never_allocates_extra_bar_visit(qualified):
    result = mapped(qualified, snapshots(qualified, "batch"))
    counters = [(u["kind"], next(c for c in u["counters"] if c["name"] == "scored_bars"))
                for u in result["work_units"]]
    assert [c["value"] for kind, c in counters if kind == "native_account"] == [2, 2]
    assert all(c["status"] == "NOT_APPLICABLE" for kind, c in counters if kind != "native_account")


@pytest.mark.parametrize("route", ["scalar", "process", "metric", "metric_process", "batch", "cold_oos"])
def test_disabled_scalar_metrics_are_na_not_zero_python_work(qualified, route):
    result = mapped(qualified, snapshots(qualified, route, disabled=True))
    assert result["counters"]["scored_bars"]["status"] == "NOT_APPLICABLE"
    assert result["scored_bars"] is None and result["execution_counter_values_available"]
    assert result["external_metric_work"] == "NOT_OBSERVED_NOT_ZERO"
    assert not result["scoring_mapping_limits"]["metrics_disabled_is_zero_python_work"]
    accounts = [u for u in result["work_units"] if u["kind"] == "native_account"]
    assert all(next(c for c in u["counters"] if c["name"] == "scored_bars")["reason"]
               == "NATIVE_SCALAR_METRICS_DISABLED" for u in accounts)


def test_preparation_failure_does_not_invent_zero_bar_owner(qualified):
    result = mapped(qualified, snapshots(qualified, outcome="FAILED", preparation=True))
    assert result["native_account_slots"] == 0 and result["scored_bars"] is None
    assert result["scoring_status"] == "NOT_APPLICABLE"
    assert result["task_counts"]["failed"] == 1


@pytest.mark.parametrize("route", ["scalar", "process", "batch"])
def test_terminal_failure_retains_completed_visits_without_success_claim(qualified, route):
    result = mapped(qualified, snapshots(qualified, route, outcome="FAILED"))
    assert result["scored_bars"] == (4 if route == "batch" else 2)
    assert result["execution_counter_values_available"] and result["task_counts"]["failed"] > 0
    assert not result["whole_study_qualified"] and not result["six_counter_complete"]


@pytest.mark.parametrize("slot", [1, 2, 3])
def test_missing_owner_never_becomes_smaller_complete_total(qualified, slot):
    parts = list(snapshots(qualified))
    parts[slot] = None
    if slot == 1:
        parts[2] = parts[3] = None
    result = mapped(qualified, parts)
    assert result["scored_bars"] is None and result["scoring_status"] == "UNAVAILABLE"
    assert not result["source_coverage_complete"] and not result["execution_counter_values_available"]


@pytest.mark.parametrize("slot", [0, 1, 2, 3])
def test_open_capture_keeps_totals_unavailable(qualified, slot):
    parts = list(snapshots(qualified))
    parts[slot] = replace(parts[slot], capture_closed=False)
    result = mapped(qualified, parts)
    assert result["scored_bars"] is None and not result["execution_counter_values_available"]


@pytest.mark.parametrize("outcome", ["NOT_STARTED", "PARTIAL"])
def test_unexecuted_expected_task_still_blocks_total(qualified, outcome):
    parts = list(snapshots(qualified))
    task = replace(parts[0].logical_tasks[0], id=2, outcome=outcome)
    parts[0] = replace(parts[0], logical_tasks=(*parts[0].logical_tasks, task))
    result = mapped(qualified, parts)
    assert not result["source_coverage_complete"] and result["scored_bars"] is None
    original = [u for u in result["work_units"] if u["kind"] == "native_account"][0]
    assert next(c for c in original["counters"] if c["name"] == "scored_bars")["value"] == 2


def test_precomputed_reuse_does_not_multiply_executed_visits(qualified):
    result = mapped(qualified, precomputed(snapshots(qualified)))
    assert result["task_counts"]["cache_hit"] == 1 and result["scored_bars"] == 2


@pytest.mark.parametrize("status", ["INVALID", "NOT_BOUND"])
def test_unavailable_calendar_keeps_reason_not_guessed_window(qualified, status):
    result = qualified.mapping.calendar_bar_counter(dict(calendar_status=status, receipt=None), "d" * 64)
    assert result.status == "UNAVAILABLE" and result.value is None
    assert result.reason == "SCORING_CALENDAR_" + status


def test_entered_pending_bar_is_not_counted_as_completed(qualified):
    source = dict(calendar_status="PREFIX", status="FAILED", unit=UNIT, owner_invalid_reason=None,
                  receipt=dict(finalized=True, invalid_reason=None, entered_scoring_bars=2,
                               scored_bars=1, pending_bar=2))
    counter = qualified.mapping.calendar_bar_counter(source, "d" * 64)
    assert counter.status == "MEASURED" and counter.value == 1


def test_native_observed_zero_is_measured_not_missing(qualified):
    counter = qualified.mapping.calendar_bar_counter(dict(calendar_status="PREFIX", status="FAILED",
        unit=UNIT, owner_invalid_reason=None, receipt=dict(finalized=True, invalid_reason=None,
                                                         scored_bars=0)), "d" * 64)
    assert counter.status == "MEASURED" and counter.value == 0


@pytest.mark.parametrize("change", [{"status": "ACTIVE"}, {"owner_invalid_reason": "BROKEN"},
    {"unit": None}, {"receipt": None}])
def test_unusable_owner_cannot_promote_a_prefix(qualified, change):
    value = dict(calendar_status="PREFIX", status="FAILED", unit=UNIT, owner_invalid_reason=None,
                 receipt=dict(finalized=True, invalid_reason=None, scored_bars=1))
    counter = qualified.mapping.calendar_bar_counter(value | change, "d" * 64)
    assert counter.status == "UNAVAILABLE" and counter.value is None


def test_overflow_does_not_wrap_or_hide_other_counter_values(qualified):
    from dataclasses import replace

    ledger = qualified.ledger.build_reactive_work_ledger(*snapshots(qualified, "batch"), scoring_unit=UNIT)
    # Probe the reducer separately after the genuine source join; this is not
    # an alternative way to construct producer evidence.
    units = []
    for unit in ledger.units:
        counters = tuple(replace(c, value=(1 << 64) - 1) if c.name == "scored_bars"
                         and c.status == "MEASURED" else c for c in unit.counters)
        units.append(replace(unit, counters=counters))
    object.__setattr__(ledger, "units", tuple(units))
    value = ledger.metadata()
    assert value["scored_bars"] is None and value["scoring_status"] == "UNAVAILABLE"
    assert value["counters"]["scored_bars"]["qualification_reasons"] == ["counter_overflow:scored_bars"]
    assert value["counters"]["fills"]["value"] == 2


def test_source_foreign_calendar_cannot_be_used_for_mapping(qualified):
    parts = list(snapshots(qualified))
    row = parts[3].records[0]
    parts[3] = replace(parts[3], records=(replace(row, task_ids=(13,)),))
    with pytest.raises(ValueError, match="original invocation mismatch"):
        mapped(qualified, parts)


@pytest.mark.parametrize("slot", [2, 3])
@pytest.mark.parametrize("change", [{"capture_status": "ERROR"}, {"capture_status": "MISSING"},
    {"errors": (("capture", "builtins.ValueError"),)}, {"native_work": None}, {"outcome": "FAILED"}])
def test_incomplete_sidecar_custody_does_not_qualify_local_counter(qualified, slot, change):
    parts = list(snapshots(qualified))
    row = parts[slot].records[0]
    parts[slot] = replace(parts[slot], records=(replace(row, **change),))
    value = mapped(qualified, parts)
    account = next(u for u in value["work_units"] if u["kind"] == "native_account")
    counter = next(c for c in account["counters"] if c["name"] == "scored_bars")
    assert counter["status"] == "UNAVAILABLE" and counter["value"] is None
    assert "CUSTODY_INCOMPLETE" in counter["reason"] and not account["capture_complete"]
    assert value["scored_bars"] is None and not value["execution_counter_values_available"]


@pytest.mark.parametrize("missing", [True, False])
def test_missing_incomplete_physical_owner_keeps_local_bars_unavailable(qualified, missing):
    parts = list(snapshots(qualified))
    row = parts[1].records[0]
    native = row.native_work.as_dict()
    if missing:
        native["physical"] = None
    else:
        native["physical"].update(physical_capture_complete=False, uncertain_step=True)
    updated = qualified.source.codec.ReactiveWorkSnapshotV1.parse(native, row.binding)
    parts[1] = replace(parts[1], records=(replace(row, native_work=updated),))
    value = mapped(qualified, parts)
    account = next(u for u in value["work_units"] if u["kind"] == "native_account")
    counter = next(c for c in account["counters"] if c["name"] == "scored_bars")
    assert counter["status"] == "UNAVAILABLE" and not account["capture_complete"]
    assert value["scored_bars"] is None


@pytest.mark.parametrize("slot", [1, 2, 3])
def test_live_sidecar_snapshot_keeps_local_counter_unavailable(qualified, slot):
    parts = list(snapshots(qualified))
    parts[slot] = replace(parts[slot], capture_closed=False)
    value = mapped(qualified, parts)
    account = next(u for u in value["work_units"] if u["kind"] == "native_account")
    assert not account["capture_complete"]
    assert next(c for c in account["counters"] if c["name"] == "scored_bars")["status"] == "UNAVAILABLE"


@pytest.mark.parametrize("change", [{"capture_error_type": "builtins.ValueError"},
    {"native_capture_error_type": "builtins.ValueError"}, {"capture_status": "ERROR"},
    {"capture_errors": (("getter", "builtins.ValueError"),)}])
def test_physical_source_error_is_not_hidden_by_retained_valid_receipt(qualified, change):
    parts = list(snapshots(qualified))
    parts[1] = replace(parts[1], records=(replace(parts[1].records[0], **change),))
    value = mapped(qualified, parts)
    account = next(u for u in value["work_units"] if u["kind"] == "native_account")
    assert next(c for c in account["counters"] if c["name"] == "scored_bars")["status"] == "UNAVAILABLE"
    assert not account["capture_complete"] and value["scored_bars"] is None


def test_mapping_object_and_metadata_are_immutable_detached(qualified):
    ledger = qualified.ledger.build_reactive_work_ledger(*snapshots(qualified), scoring_unit=UNIT)
    assert deepcopy(ledger) == pickle.loads(pickle.dumps(ledger)) == ledger
    with pytest.raises(FrozenInstanceError):
        ledger.scoring_unit = None
    before = ledger.metadata()
    detached = ledger.metadata()
    detached["scoring_mapping_limits"]["includes_external_python_samples"] = True
    detached["counters"]["scored_bars"]["value"] = -1
    assert ledger.metadata() == before
    json.dumps(before, allow_nan=False)


@pytest.mark.parametrize("value", [True, False, 1, 0, "", "sample_count", [], {}, UNIT + " "])
def test_unknown_unit_rejects_before_any_mapping(qualified, value):
    with pytest.raises(ValueError, match="exact supported reactive scoring unit"):
        qualified.ledger.build_reactive_work_ledger(*snapshots(qualified), scoring_unit=value)


def test_option_never_coerces_str_subclass(qualified):
    class Sneaky(str):
        pass
    with pytest.raises(ValueError, match="exact supported reactive scoring unit"):
        qualified.mapping.validate_scoring_unit(Sneaky(UNIT))


def test_dataclass_scoring_option_is_keyword_only(qualified):
    with pytest.raises(TypeError):
        qualified.ledger.ReactiveWorkLedgerV1(*snapshots(qualified), None, None, UNIT)


def test_disabled_accessor_is_lazy_and_explicit_option_strict(qualified):
    with qualified.source.capture.capture_actual_work(run_id="off", producer_revision="d" * 64) as capture:
        assert capture.reactive_work_ledger_snapshot() is None
        assert capture.reactive_work_ledger_snapshot(scoring_unit=UNIT) is None
        with pytest.raises(ValueError, match="exact supported reactive scoring unit"):
            capture.reactive_work_ledger_snapshot(scoring_unit=True)


def test_enabled_accessor_maps_only_existing_snapshots(qualified, monkeypatch):
    parts = snapshots(qualified)
    with qualified.source.capture.capture_actual_work(run_id="accessor", producer_revision="d" * 64) as capture:
        capture._lineage = object()
        capture._reactive_work = object()
        for name, value in zip(("source_plan_snapshot", "reactive_snapshot", "reactive_scoring_snapshot",
                                "reactive_calendar_snapshot"), parts, strict=True):
            monkeypatch.setattr(capture, name, lambda value=value: value)
        result = capture.reactive_work_ledger_snapshot(scoring_unit=UNIT).metadata()
        assert result["scored_bars"] == 2
        # No account/runtime owner was constructed for the detached read.
        capture._lineage = capture._reactive_work = None
