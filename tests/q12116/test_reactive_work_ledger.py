"""Detached source joins only; no native, financial, optimizer or process run."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import importlib.util
import json
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_calendar_source import source, packets, binding, options
from .test_reactive_wfo_capture import cold
from .test_reactive_wfo_capture_wiring import source_owner

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def modules(source, monkeypatch):
    package = source.capture.__name__.removesuffix(".optimization.work_capture")

    def load(name):
        spec = importlib.util.spec_from_file_location(package + ".optimization." + name,
            ROOT / "src/quantbt/optimization" / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    return NS(source=source, plan=load("source_work_plan"), ledger=load("reactive_work_ledger"))


def snapshots(modules, route="scalar", *, outcome="COMPLETE", preparation=False, disabled=False):
    source = modules.source
    declared = binding(source, route)
    values = packets(source, declared, route=route, outcome=outcome,
                     preparation=preparation, disabled=disabled)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        count = len(declared.request_fingerprints)
        with source.lineage.batch_scope((source.lineage.TaskSpec("candidate_is"),) * count,
                                       tuple(range(count)), {}):
            with source.capture.work_span("strategy_evaluation", "ledger.synthetic"):
                handle = capture._reactive_work.begin(declared, route=route)
                if outcome == "COMPLETE":
                    handle.run(lambda: object(), **options(values))
                else:
                    def fail():
                        raise LookupError("synthetic original failure")
                    with pytest.raises(LookupError, match="synthetic original"):
                        handle.run(fail, **options(values))
    plan = capture.source_plan_snapshot()
    tasks = tuple(replace(t, generation_ids=(1,), generations_bound=True,
                          outcome=outcome, exception_type=None if outcome == "COMPLETE"
                          else "builtins.LookupError") for t in plan.logical_tasks)
    plan = replace(plan, logical_tasks=tasks)
    return (plan, capture.reactive_snapshot(), capture.reactive_scoring_snapshot(),
            capture.reactive_calendar_snapshot())


def data(modules, parts):
    return modules.ledger.build_reactive_work_ledger(*parts).metadata()


@pytest.mark.parametrize("route", ["scalar", "process", "metric", "metric_process", "batch", "cold_oos"])
def test_six_routes_disjoint_native_and_bridge_not_samples_or_accounts(modules, route):
    parts = snapshots(modules, route)
    result = data(modules, parts)
    count = 2 if route == "batch" else 1
    assert result["source_coverage_complete"] and not result["coverage_complete"]
    assert result["native_account_slots"] == count and result["physical_invocations"] == 1
    assert len(result["work_units"]) == 2 + count + int(route == "batch")
    assert {name: c["value"] for name, c in result["counters"].items()} == dict(
        strategy_evaluations=1, callbacks=3, commands=2 * count,
        fills=count, native_boundary_calls=1, scored_bars=None)
    assert result["external_metric_work"] == "NOT_OBSERVED_NOT_ZERO"
    assert not result["six_counter_complete"] and not result["whole_study_qualified"]
    assert result["scored_bars"] is None
    json.dumps(result, allow_nan=False)


def test_immutable_copy_pickle_and_detached_metadata(modules):
    ledger = modules.ledger.ReactiveWorkLedgerV1(*snapshots(modules, "batch"))
    original = ledger.metadata()
    assert deepcopy(ledger) == pickle.loads(pickle.dumps(ledger)) == ledger
    with pytest.raises(FrozenInstanceError):
        ledger.units = ()
    with pytest.raises(FrozenInstanceError):
        ledger.units[0].counters = ()
    detached = ledger.metadata()
    detached["work_units"][0]["task_ids"].clear()
    detached["logical_tasks"].clear()
    detached["counters"]["callbacks"]["value"] = -1
    assert ledger.metadata() == original


@pytest.mark.parametrize("field", ["run_id", "producer_revision"])
@pytest.mark.parametrize("slot", [1, 2, 3])
def test_foreign_snapshot_identity_rejected(modules, field, slot):
    parts = list(snapshots(modules))
    parts[slot] = replace(parts[slot], **{field: "foreign" if field == "run_id" else "0" * 64})
    with pytest.raises(ValueError, match="source identity mismatch"):
        data(modules, parts)


@pytest.mark.parametrize("slot", [2, 3])
def test_wrong_empty_sidecar_roster_rejected_even_without_physical_records(modules, slot):
    parts = list(snapshots(modules))
    parts[1] = replace(parts[1], records=())
    with pytest.raises(ValueError, match="roster mismatch"):
        data(modules, parts)


@pytest.mark.parametrize("slot", [2, 3])
def test_missing_sidecar_never_becomes_zero_or_complete(modules, slot):
    parts = list(snapshots(modules))
    parts[slot] = None
    result = data(modules, parts)
    assert not result["source_coverage_complete"]
    assert all(c["value"] is None for c in result["counters"].values())
    assert any("capture_missing" in reason for reason in result["reasons"])
    assert result["work_units"][-1]["counters"][2]["value"] is not None


@pytest.mark.parametrize("slot", [2, 3])
def test_foreign_task_sidecar_cannot_attach_by_position_only(modules, slot):
    parts = list(snapshots(modules))
    parts[slot] = replace(parts[slot], records=(replace(parts[slot].records[0], task_ids=(11,)),))
    with pytest.raises(ValueError, match="original invocation mismatch"):
        data(modules, parts)


@pytest.mark.parametrize("disposition,outcome", [("PHYSICAL", "NOT_STARTED"), ("PHYSICAL", "PARTIAL"),
    ("ALIAS", "REUSED"), ("CACHE_HIT", "REUSED")])
def test_expected_unstarted_unreturned_and_reuse_population_stays_visible(modules, disposition, outcome):
    parts = list(snapshots(modules))
    source = parts[0].logical_tasks[0]
    origin = replace(source, execution_key="key", execution_attempt_id="original")
    task = replace(source, id=2, disposition=disposition, outcome=outcome,
        source_task_id=None if disposition == "PHYSICAL" else 1,
        execution_key="key", reused_from_execution_attempt_id="original")
    parts[0] = replace(parts[0], logical_tasks=(origin, task))
    result = data(modules, parts)
    assert result["task_counts"]["planned"] == 2
    assert result["native_account_slots"] == result["physical_invocations"] == 1
    assert len(result["logical_tasks"]) == 2
    if disposition == "PHYSICAL":
        assert not result["source_coverage_complete"]
        assert result["task_counts"]["not_started" if outcome == "NOT_STARTED" else "unreturned"] == 1
    else:
        assert result["source_coverage_complete"]
        assert result["counters"]["strategy_evaluations"]["value"] == 1


@pytest.mark.parametrize("change", [{"source_task_id": 99}, {"execution_key": "other"},
    {"reused_from_execution_attempt_id": "other"}, {"outcome": "COMPLETE"}])
def test_unresolved_cache_hit_blocks_totals_without_erasing_original(modules, change):
    parts = list(snapshots(modules))
    origin = replace(parts[0].logical_tasks[0], execution_key="key", execution_attempt_id="original")
    changes = dict(id=2, disposition="CACHE_HIT", outcome="REUSED", source_task_id=1,
                   reused_from_execution_attempt_id="original")
    reused = replace(origin, **(changes | change))
    parts[0] = replace(parts[0], logical_tasks=(origin, reused))
    result = data(modules, parts)
    assert "unresolved_cache_hit:2" in result["reasons"]
    assert result["native_account_slots"] == 1


def test_preparation_failure_no_native_account_is_not_a_zero_filled_owner(modules):
    parts = snapshots(modules, outcome="FAILED", preparation=True)
    result = data(modules, parts)
    assert result["native_account_slots"] == 0
    assert result["counters"]["native_boundary_calls"]["value"] == 0
    assert result["counters"]["fills"]["status"] == "NOT_APPLICABLE"
    assert result["task_counts"]["failed"] == 1


def test_failed_execution_preserves_actual_prefix_units(modules):
    result = data(modules, snapshots(modules, outcome="FAILED"))
    assert result["task_counts"]["failed"] == 1
    assert result["counters"]["commands"]["value"] == 2
    assert result["counters"]["fills"]["value"] == 1
    assert result["work_units"][-1]["outcome"] == "FAILED"


def test_disabled_native_metrics_do_not_create_scored_bars(modules):
    result = data(modules, snapshots(modules, "cold_oos", disabled=True))
    assert result["source_coverage_complete"]
    assert result["counters"]["scored_bars"]["status"] == "UNAVAILABLE"


@pytest.mark.parametrize("slot", [0, 1, 2, 3])
def test_live_capture_does_not_claim_complete_snapshot(modules, slot):
    parts = list(snapshots(modules))
    parts[slot] = replace(parts[slot], capture_closed=False)
    assert not data(modules, parts)["source_coverage_complete"]


def test_default_off_accessor_is_lazy(modules):
    source = modules.source
    with source.capture.capture_actual_work(run_id="off", producer_revision="d" * 64) as capture:
        assert capture.reactive_work_ledger_snapshot() is None


def test_accessor_uses_existing_owner_only_and_no_account_getters(modules):
    source = modules.source
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        current = capture.reactive_work_ledger_snapshot()
        assert not current.metadata()["source_coverage_complete"]
    assert capture.reactive_work_ledger_snapshot().metadata()["source_coverage_complete"]


def precomputed(parts):
    origin = replace(parts[0].logical_tasks[0], labels=(("candidate_id", "candidate"),
        ("fold_id", 0), ("stage", "candidate IS")))
    reused = replace(origin, id=2, disposition="CACHE_HIT", outcome="REUSED", source_task_id=1,
        labels=(("candidate_id", "candidate"), ("fold_id", 0),
                ("reuse_kind", "reactive_precomputed_score"), ("stage", "candidate IS")))
    return replace(parts[0], logical_tasks=(origin, reused)), *parts[1:]


def test_source_local_precomputed_reuse_without_legacy_keys(modules):
    result = data(modules, precomputed(snapshots(modules)))
    assert result["source_coverage_complete"]
    assert result["task_counts"]["cache_hit"] == 1 and result["native_account_slots"] == 1
    assert result["counters"]["native_boundary_calls"]["value"] == 1


@pytest.mark.parametrize("key,value", [("candidate_id", "other"), ("fold_id", True),
    ("stage", "other"), ("reuse_kind", "other")])
def test_source_local_reuse_rejects_identity_mismatch(modules, key, value):
    parts = list(precomputed(snapshots(modules)))
    origin, reused = parts[0].logical_tasks
    labels = dict(reused.labels) | {key: value}
    parts[0] = replace(parts[0], logical_tasks=(origin,
        replace(reused, labels=tuple(sorted(labels.items())))))
    assert "unresolved_cache_hit:2" in data(modules, parts)["reasons"]


def test_incomplete_physical_prefix_blocks_source_completeness_and_totals(modules):
    parts = list(snapshots(modules))
    row = parts[1].records[0]
    native = row.native_work.as_dict()
    native["physical"]["physical_capture_complete"] = False
    native["physical"]["uncertain_step"] = True
    updated = modules.source.codec.ReactiveWorkSnapshotV1.parse(native, row.binding)
    parts[1] = replace(parts[1], records=(replace(row, native_work=updated),))
    result = data(modules, parts)
    assert "native_physical_capture_incomplete:1:0" in result["reasons"]
    assert not result["source_coverage_complete"]
    assert result["counters"]["commands"]["value"] is None
    assert result["work_units"][-1]["counters"][3]["value"] == 2


def test_counter_total_overflow_not_coerced_or_wrapped(modules):
    parts = list(snapshots(modules, "batch"))
    row = parts[1].records[0]
    native = row.native_work.as_dict()
    for child in native["candidate_work"]:
        child["physical"]["commands"] = (1 << 64) - 1
    updated = modules.source.codec.ReactiveWorkSnapshotV1.parse(native, row.binding)
    parts[1] = replace(parts[1], records=(replace(row, native_work=updated),))
    result = data(modules, parts)
    assert result["counters"]["commands"]["value"] is None
    assert "counter_overflow:commands" in result["counters"]["commands"]["qualification_reasons"]


def test_account_completed_before_delegate_adaptation_failure(modules):
    parts = list(snapshots(modules))
    task = replace(parts[0].logical_tasks[0], outcome="FAILED", exception_type="builtins.ArithmeticError")
    parts[0] = replace(parts[0], logical_tasks=(task,))
    row = replace(parts[1].records[0], outcome="FAILED", exception_type="builtins.ArithmeticError",
                  post_execution_exception_type="builtins.ArithmeticError")
    parts[1] = replace(parts[1], records=(row,))
    for index in (2, 3):
        parts[index] = replace(parts[index], records=(replace(parts[index].records[0], outcome="FAILED"),))
    result = data(modules, parts)
    account = next(u for u in result["work_units"] if u["kind"] == "native_account")
    assert account["outcome"] == "COMPLETE" and account["dispatch_outcome"] == "FAILED"
    assert account["capture_complete"] and result["source_coverage_complete"]


def test_failed_participant_is_not_success_from_enclosing_batch_return(modules):
    _, reactive, _, _ = snapshots(modules, "batch")
    row = reactive.records[0]
    physical = row.native_work.as_dict()["candidate_work"][0]["physical"]
    physical["status"] = "FAILED"
    unit = modules.ledger._unit("synthetic/failed-participant", "native_account", row,
        reactive.producer_revision, {"commands": 2, "fills": 1, "scored_bars": None},
        physical=physical, ordinal=0)
    assert unit.outcome == "FAILED" and unit.dispatch_outcome == "COMPLETE"


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_started_unsuccessful_task_cannot_lose_its_original_owner(modules, outcome):
    parts = list(snapshots(modules))
    task = replace(parts[0].logical_tasks[0], outcome=outcome, exception_type="builtins.LookupError")
    parts[0] = replace(parts[0], logical_tasks=(task,))
    for index in (1, 2, 3):
        parts[index] = replace(parts[index], records=())
    result = data(modules, parts)
    assert "physical_task_owner_missing:1" in result["reasons"]
    assert not result["source_coverage_complete"]
    assert all(c["value"] is None for c in result["counters"].values())


def test_duplicate_physical_task_ownership_retains_both_but_blocks_totals(modules):
    parts = list(snapshots(modules))
    for index in (1, 2, 3):
        row = parts[index].records[0]
        parts[index] = replace(parts[index], records=(row, replace(row, invocation=2)))
    result = data(modules, parts)
    assert "physical_task_owner_duplicated:1" in result["reasons"]
    assert result["native_account_slots"] == result["physical_invocations"] == 2
    assert result["counters"]["callbacks"]["value"] is None
    assert sum(c["value"] for u in result["work_units"] for c in u["counters"]
               if c["name"] == "callbacks" and c["status"] == "MEASURED") == 6


def test_swapped_existing_generation_spans_are_not_valid_identity_joins(modules):
    parts = list(snapshots(modules))
    task = replace(parts[0].logical_tasks[0], id=2, generation_ids=(2,))
    span = replace(parts[0].source_spans[0], id=2)
    parts[0] = replace(parts[0], logical_tasks=(*parts[0].logical_tasks, task),
                      source_spans=(*parts[0].source_spans, span))
    for index in (1, 2, 3):
        row = parts[index].records[0]
        additions = dict(invocation=2, task_ids=(2,))
        if index == 1:
            additions["source_span_id"] = 2
        parts[index] = replace(parts[index], records=(row, replace(row, **additions)))
    assert data(modules, parts)["source_coverage_complete"]
    first, second = parts[1].records
    parts[1] = replace(parts[1], records=(replace(first, source_span_id=2),
                                        replace(second, source_span_id=1)))
    result = data(modules, parts)
    assert "source_generation_mismatch:1:1" in result["reasons"]
    assert "source_generation_mismatch:2:2" in result["reasons"]
    assert not result["source_coverage_complete"]
