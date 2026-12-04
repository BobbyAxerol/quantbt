"""Neutral planner snapshots are source facts, not fabricated financial joins."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import pickle
from threading import Thread

import pytest

from quantbt.optimization.source_work_plan import WorkPlanSnapshotV1
from quantbt.optimization.work_capture import capture_actual_work, work_span
from quantbt.optimization.work_lineage import task_scope

SHA = "a" * 64


def populated():
    with capture_actual_work(run_id="source-plan", producer_revision=SHA, lineage=True) as capture:
        with work_span("strategy_evaluation", "authored.generation") as generation:
            generation_id = generation.id
        with task_scope("candidate_is", generation_ids=(generation_id,)):
            pass
        opened = capture.source_plan_snapshot()
    return capture, opened, capture.source_plan_snapshot()


def test_neutral_plan_preserves_source_roster_and_financial_gap():
    capture, opened, closed = populated()
    assert opened.capture_closed is False and "capture_open" in opened.reasons
    assert closed.capture_closed is True and closed.reasons == ()
    assert closed.logical_tasks[0].generation_ids == (1,)
    assert closed.logical_tasks[0].financial_span_id is None
    assert closed.logical_tasks[0].bridge_invocations == ()
    assert closed.source_spans[0].kind == "strategy_evaluation"
    assert "financial_binding_missing" in capture.lineage_snapshot().reasons
    assert capture.legacy_work_ledger_snapshot() is None
    assert closed.metadata()["full_study_qualified"] is False


def test_disabled_getters_do_not_import_or_create_legacy_reducer(monkeypatch):
    import builtins
    original = builtins.__import__
    def forbidden(name, *args, **kwargs):
        if name.endswith("legacy_work_ledger"):
            raise AssertionError("disabled capture imported the legacy reducer")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", forbidden)
    with capture_actual_work(run_id="off", producer_revision=SHA) as capture:
        assert capture.source_plan_snapshot() is None
        assert capture.legacy_work_ledger_snapshot() is None


def test_enabled_legacy_getter_delegates_once_to_closed_detached_snapshots(monkeypatch):
    import sys
    from types import ModuleType
    calls, answer = [], object()
    module = ModuleType("quantbt.optimization.legacy_work_ledger")
    def build(plan, legacy):
        calls.append((plan, legacy))
        return answer
    module.build_legacy_work_ledger = build
    monkeypatch.setitem(sys.modules, module.__name__, module)
    with capture_actual_work(run_id="enabled", producer_revision=SHA, lineage=True, legacy=True) as capture:
        pass
    assert capture.legacy_work_ledger_snapshot() is answer
    assert len(calls) == 1
    plan, legacy = calls[0]
    assert plan.capture_closed and legacy.capture_closed
    assert plan.run_id == legacy.run_id == "enabled"
    assert plan.producer_revision == legacy.producer_revision == SHA


def test_plan_is_frozen_detached_copyable_and_pickleable():
    _, _, plan = populated()
    assert deepcopy(plan) == pickle.loads(pickle.dumps(plan)) == plan
    data = plan.metadata()
    data["logical_tasks"][0]["role"] = "tampered"
    data["source_spans"].clear()
    assert plan.logical_tasks[0].role == "candidate_is" and len(plan.source_spans) == 1
    with pytest.raises(FrozenInstanceError): plan.run_id = "other"


@pytest.mark.parametrize("field,value", [("run_id", " bad"), ("producer_revision", "bad"),
    ("logical_tasks", []), ("source_spans", []), ("capture_closed", 1),
    ("maximum_records", True), ("schema", "wrong"), ("reasons", ("same", "same"))])
def test_plan_refuses_invalid_or_mutable_top_level(field, value):
    _, _, plan = populated()
    with pytest.raises((TypeError, ValueError)):
        replace(plan, **{field: value})


@pytest.mark.parametrize("changes", [dict(id=2), dict(role="unknown"), dict(labels=[]),
    dict(generation_ids=(True,)), dict(bridge_invocations=[]), dict(account_entered=1),
    dict(disposition="invented"), dict(source_task_id=True), dict(request_contract="bad")])
def test_plan_refuses_noncanonical_task_fields(changes):
    _, _, plan = populated()
    with pytest.raises((TypeError, ValueError)):
        replace(plan, logical_tasks=(replace(plan.logical_tasks[0], **changes),))


def test_plan_getter_preserves_identity_mismatch_without_financial_impersonation():
    capture, _, _ = populated()
    foreign = replace(capture.snapshot(), run_id="foreign")
    plan = capture._lineage.plan_snapshot(foreign)
    assert plan.reasons == ("source_identity_mismatch",)
    assert plan.run_id == "source-plan"
    assert plan.logical_tasks[0].financial_span_id is None


@pytest.mark.parametrize("getter", ["source_plan_snapshot", "legacy_work_ledger_snapshot"])
def test_plan_getters_keep_foreign_thread_guard(getter):
    capture, _, _ = populated()
    errors = []
    def other():
        try: getattr(capture, getter)()
        except BaseException as error: errors.append(error)
    thread = Thread(target=other)
    thread.start()
    thread.join()
    assert len(errors) == 1 and isinstance(errors[0], RuntimeError)
