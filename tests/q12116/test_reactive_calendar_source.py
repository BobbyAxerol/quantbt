"""Injected source custody only, not native, public WFO or IPC proof."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_reducer_work import receipt as reducer_receipt, work as reducer_work
from .test_reactive_scoring_calendar import (
    CALLBACK_ONLY, DISABLED, receipt as calendar_receipt, work as calendar_work,
)
from .test_reactive_wfo_capture import cold, F1, F2, FB, REVISION, metadata, process, transport
from .test_reactive_wfo_capture_wiring import source_owner

ROOT = Path(__file__).resolve().parents[2]
ROUTES = ("scalar", "metric", "process", "metric_process", "batch", "cold_oos")


@pytest.fixture
def source(cold, monkeypatch):
    package = cold.codec.__name__.removesuffix(".optimization.reactive_native_work")

    def load(relative):
        name = package + "." + relative.replace("/", ".").removesuffix(".py")
        spec = importlib.util.spec_from_file_location(name, ROOT / "src/quantbt" / relative)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
        return module

    reducer = load("optimization/reactive_reducer_work.py")
    calendar = load("optimization/reactive_scoring_calendar.py")
    process_reducer = load("backends/reactive_process_scoring.py")
    process_calendar = load("backends/reactive_process_calendar.py")
    reducer_source = load("optimization/reactive_scoring_capture.py")
    module = load("optimization/reactive_calendar_source.py")
    return NS(capture=cold.work, lineage=cold.lineage, codec=cold.codec, reducer=reducer,
              calendar=calendar, reducer_source=reducer_source, process_reducer=process_reducer,
              process_calendar=process_calendar, module=module)


def binding(source, route="scalar"):
    return (source.codec.ReactiveWorkBindingV1((F1, F2), FB) if route == "batch"
            else source.codec.ReactiveWorkBindingV1((F1,)))


def packets(source, declared, *, route="scalar", outcome="COMPLETE", preparation=False,
            disabled=False, daily=False, post=None):
    process_route = route in {"process", "metric_process"}
    pid = os.getpid() + 100 if process_route else os.getpid()
    physical = metadata(declared, pid=pid, crossings=0 if preparation else 1,
        outcome="NOT_DISPATCHED" if preparation else outcome,
        error="builtins.LookupError" if outcome in {"FAILED", "CANCELLED"} and not preparation else None,
        post=post)

    def rows(original):
        identity = dict(role=original["role"], index=original["candidate_index"],
                        batch=original["shared_callback_owner"], status=original["status"])
        fingerprint = original["request_fingerprint"]
        if original["role"] == "SHARED_BATCH_CALLBACK_OWNER":
            children = [rows(child) for child in original["candidate_work"]]
            reducer = reducer_work(fingerprint, **identity, scoring_status=CALLBACK_ONLY,
                candidate_work=[child[0] for child in children])
            calendar = calendar_work(fingerprint, **identity, calendar_status=CALLBACK_ONLY,
                candidate_work=[child[1] for child in children])
            return reducer, calendar
        if disabled:
            original.update(metric_observations_entered=None, metric_observations_completed=None,
                metric_observation_unit=None, metric_unavailable_reason="SCALAR_METRICS_DISABLED",
                last_metric_entered_bar=None, last_metric_completed_bar=None)
            return (reducer_work(fingerprint, **identity, scoring_status=DISABLED),
                    calendar_work(fingerprint, **identity, calendar_status=DISABLED))
        entered, scored = original["metric_observations_entered"], original["metric_observations_completed"]
        complete = original["status"] == "COMPLETE"
        reducer = reducer_work(fingerprint, **identity,
            scoring_status="FINALIZED" if complete else "PREFIX",
            receipt=reducer_receipt(finalized=complete, entered_marks=entered, completed_marks=scored,
                bar_samples=scored, daily_samples=1,
                population="daily_returns" if daily else "bar_returns",
                selected_samples=(1 if daily else scored) if complete else None))
        calendar = calendar_work(fingerprint, **identity,
            calendar_status="COMPLETE" if complete else "PREFIX",
            receipt=calendar_receipt(start=1, end=3, entered=entered, scored=scored,
                                     coverage_complete=complete))
        return reducer, calendar

    native = physical["native_work"]
    reducer_native, calendar_native = (None, None) if native is None else rows(native)

    def capture(schema, value):
        return dict(schema=schema, binding=declared.to_payload(), producer_pid=pid,
            required=True, capture_error_type=None, native_work=value,
            caller_lineage_qualified=False, six_counter_complete=False)

    reducer = capture(source.reducer.PYTHON_CAPTURE_SCHEMA, reducer_native)
    calendar = capture(source.calendar.PYTHON_CAPTURE_SCHEMA, calendar_native)
    if process_route:
        physical = process(declared, pid=pid, capture=physical)

        def envelope(schema, value):
            return dict(schema=schema, session_id=physical["session_id"],
                generation=physical["generation"], request_id=physical["request_id"],
                worker_pid=pid, binding=declared.to_payload(), capture=value)

        reducer = envelope(source.process_reducer.SCHEMA, reducer)
        calendar = envelope(source.process_calendar.SCHEMA, calendar)
    return NS(physical=physical, reducer=reducer, calendar=calendar, process=process_route)


def sidecar_transport(value, key):
    return dict(response=dict(request_id=value["request_id"], generation=value["generation"],
        kind="score", **{key: deepcopy(value)}), validation_error_type=None)


def options(values):
    return dict(snapshot=lambda: values.physical,
        transport=(lambda: transport(values.physical)) if values.process else None,
        scoring_snapshot=lambda: values.reducer,
        scoring_transport=(lambda: sidecar_transport(values.reducer, "scoring_work")) if values.process else None,
        calendar_snapshot=lambda: values.calendar,
        calendar_transport=(lambda: sidecar_transport(values.calendar, "calendar_work")) if values.process else None)


@pytest.mark.parametrize("route", ROUTES)
def test_six_routes_original_identity_once_detached_copy_pickle_and_old_v1_unchanged(source, route):
    declared = binding(source, route)
    values = packets(source, declared, route=route, daily=True)
    calls, result = [], object()
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        count = 2 if route == "batch" else 1
        with source.lineage.batch_scope((source.lineage.TaskSpec("candidate_is"),) * count,
                                       tuple(range(count)), {}) as task_ids:
            with source.capture.work_span("strategy_evaluation", "calendar.original") as span:
                handle = capture._reactive_work.begin(declared, route=route)
                kwargs = options(values)
                for name, getter in tuple(kwargs.items()):
                    if getter is not None:
                        def tracked(getter=getter, name=name):
                            calls.append(name)
                            return getter()
                        kwargs[name] = tracked
                assert handle.run(lambda: calls.append("original") or result, **kwargs) is result
                assert capture.reactive_snapshot().records[0].source_span_id == span.id
                before_close = capture.reactive_calendar_snapshot()
                physical_before = capture.reactive_snapshot().metadata()
                reducer_before = capture.reactive_scoring_snapshot().metadata()
                assert not before_close.capture_closed
    snapshot = capture.reactive_calendar_snapshot()
    row = snapshot.records[0]
    assert calls == (["original", "snapshot", "transport", "scoring_snapshot", "scoring_transport",
                      "calendar_snapshot", "calendar_transport"] if values.process else
                     ["original", "snapshot", "scoring_snapshot", "calendar_snapshot"])
    assert snapshot.capture_closed and row.closed and row.capture_status == "CAPTURED"
    assert row.invocation == 1 and row.task_ids == task_ids and row.binding == declared
    assert row.route == route and row.producer_pid == os.getpid()
    assert row.native_work.binding == declared
    assert deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    assert not hasattr(row, "__dict__") and not hasattr(snapshot, "__dict__")
    with pytest.raises(FrozenInstanceError):
        row.closed = False
    with pytest.raises(FrozenInstanceError):
        snapshot.records = ()
    original = snapshot.metadata()
    assert original["schema"] == "quantbt.actual_work.reactive_calendar.v1"
    assert row.six_counter_complete is row.whole_study_qualified is False
    assert snapshot.six_counter_complete is snapshot.whole_study_qualified is False
    assert original["six_counter_complete"] is original["whole_study_qualified"] is False
    assert original["scored_bars"] is original["records"][0]["scored_bars"] is None
    observed = row.native_work.as_dict()
    leaf = observed["candidate_work"][0] if route == "batch" else observed
    old_reducer = reducer_before["records"][0]["native_work"]
    old_reducer = old_reducer["candidate_work"][0] if route == "batch" else old_reducer
    assert leaf["receipt"]["scored_bars"] == 2
    assert old_reducer["receipt"]["selected_population"] == "daily_returns"
    assert old_reducer["receipt"]["selected_samples"] == 1 and old_reducer["scored_bars"] is None
    old_physical = physical_before["records"][0]["native_work"]
    old_physical = old_physical["candidate_work"][0] if route == "batch" else old_physical
    assert old_physical["physical"]["committed_steps"] == 3
    assert old_physical["physical"]["scored_bars"] is None
    values.physical.clear()
    values.reducer.clear()
    values.calendar.clear()
    detached = snapshot.metadata()
    detached["records"][0]["task_ids"].clear()
    detached["records"][0]["binding"]["request_fingerprints"].clear()
    detached["records"][0]["raw_capture"].clear()
    detached["records"][0]["native_work"].clear()
    detached["records"].clear()
    assert snapshot.metadata() == original
    assert capture.reactive_snapshot().metadata() == dict(physical_before, capture_closed=True)
    assert capture.reactive_scoring_snapshot().metadata() == dict(reducer_before, capture_closed=True)
    assert "calendar" not in physical_before and "calendar_records" not in reducer_before
    json.dumps(original, allow_nan=False)


@pytest.mark.parametrize("scoring", [False, True])
def test_default_off_leaves_calendar_unobserved_without_getters(source, scoring):
    declared = binding(source)
    values = packets(source, declared)
    with source_owner(source, reactive_scoring=scoring) as capture:
        collector = capture._reactive_work
        assert collector.calendar_records is None and capture.reactive_calendar_snapshot() is None
        kwargs = dict(snapshot=lambda: values.physical)
        if scoring:
            kwargs["scoring_snapshot"] = lambda: values.reducer
        assert collector.begin(declared, route="scalar").run(lambda: 7, **kwargs) == 7
    assert capture.reactive_calendar_snapshot() is None
    assert capture.reactive_snapshot().metadata()["scored_bars"] is None


@pytest.mark.parametrize("value", [None, 0, 1, "true", []])
def test_calendar_option_is_exact_bool_before_source_work(source, value):
    with pytest.raises(TypeError, match="reactive_calendar"):
        with source_owner(source, reactive_scoring=True, reactive_calendar=value):
            pytest.fail("invalid option entered")


@pytest.mark.parametrize("flags", [dict(), dict(lineage=True), dict(lineage=True, reactive=True),
    dict(lineage=True, reactive_scoring=True), dict(reactive=True, reactive_scoring=True)])
def test_calendar_requires_explicit_lineage_physical_and_reducer(source, flags):
    with pytest.raises(TypeError):
        with source.capture.capture_actual_work(run_id="bad-calendar", producer_revision=REVISION,
                                               reactive_calendar=True, **flags):
            pytest.fail("incomplete opt-ins entered")


@pytest.mark.parametrize("getter", [None, 1, "getter"])
def test_missing_calendar_getter_blocks_original_dispatch_and_closes_reserved_prefix(source, getter):
    declared = binding(source)
    values = packets(source, declared)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        handle = capture._reactive_work.begin(declared, route="scalar")
        kwargs = options(values)
        kwargs["calendar_snapshot"] = getter
        with pytest.raises(TypeError):
            handle.run(lambda: pytest.fail("original dispatched"), **kwargs)
        assert capture.reactive_snapshot().records[0].dispatches == 0
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.closed and row.outcome == "NOT_DISPATCHED" and row.native_work is None
    assert row.capture_status == "NOT_OBSERVED"


def test_once_only_live_snapshot_close_capacity_and_inactive_owner(source):
    declared = binding(source)
    values, calls = packets(source, declared), []
    with source_owner(source, reactive_scoring=True, reactive_calendar=True, maximum_records=1) as capture:
        collector = capture._reactive_work
        handle = collector.begin(declared, route="scalar")
        reserved = capture.reactive_calendar_snapshot()
        assert reserved.records[0].invocation == 1 and not reserved.records[0].closed
        with pytest.raises(source.capture.CaptureCapacityError):
            collector.begin(declared, route="scalar")
        def check_live():
            for action in (collector.snapshot, collector.scoring_snapshot, collector.calendar_snapshot, collector.close):
                with pytest.raises(RuntimeError, match="live"):
                    action()
            with pytest.raises(RuntimeError, match="live"):
                collector.begin(declared, route="scalar")
        def execute():
            calls.append("original")
            check_live()
            return 9
        def calendar_getter():
            calls.append("calendar")
            check_live()
            return values.calendar
        kwargs = options(values)
        kwargs["calendar_snapshot"] = calendar_getter
        assert handle.run(execute, **kwargs) == 9
        with pytest.raises(RuntimeError, match="once-only"):
            handle.run(execute, **kwargs)
    assert calls == ["original", "calendar"]
    assert not reserved.capture_closed and not reserved.records[0].closed
    assert capture.reactive_calendar_snapshot().capture_closed
    with pytest.raises(RuntimeError, match="closed"):
        collector.begin(declared, route="scalar")


@pytest.mark.parametrize("context", ["task", "source", "owner"])
def test_reserved_task_source_and_owner_changes_stop_before_original(source, context):
    declared = binding(source)
    values = packets(source, declared)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        if context == "task":
            with source.lineage.task_scope("candidate_is"):
                handle = capture._reactive_work.begin(declared, route="scalar")
        else:
            handle = capture._reactive_work.begin(declared, route="scalar")
        def forbidden():
            pytest.fail("foreign source delegated or called getter")
        kwargs = {name: forbidden if getter is not None else None for name, getter in options(values).items()}
        if context == "task":
            with source.lineage.task_scope("deployment"):
                with pytest.raises(RuntimeError, match="context changed"):
                    handle.run(forbidden, **kwargs)
        elif context == "source":
            with source.capture.work_span("strategy_evaluation", "foreign.calendar"):
                with pytest.raises(RuntimeError, match="context changed"):
                    handle.run(forbidden, **kwargs)
        else:
            token = source.capture._ACTIVE.set(None)
            try:
                with source_owner(source, reactive_scoring=True, reactive_calendar=True):
                    with pytest.raises(RuntimeError, match="foreign"):
                        handle.run(forbidden, **kwargs)
            finally:
                source.capture._ACTIVE.reset(token)
        assert capture.reactive_snapshot().records[0].dispatches == 0
    assert capture.reactive_calendar_snapshot().records[0].outcome == "NOT_DISPATCHED"


@pytest.mark.parametrize("change", [
    lambda p: p.update(schema="future"), lambda p: p.update(extra=1),
    lambda p: p.update(required=1), lambda p: p.update(producer_pid=True),
    lambda p: p.update(producer_pid=os.getpid() + 1),
    lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["native_work"].update(request_fingerprint=F2),
    lambda p: p["native_work"].update(unit="daily_returns"),
    lambda p: p["native_work"]["receipt"].update(scored_bars=True),
    lambda p: p["native_work"].update(calendar_status="PREFIX",
        receipt=calendar_receipt(start=1, end=3, entered=1, scored=1, coverage_complete=False)),
    lambda p: p.update(native_work=None),
    lambda p: p.update(capture_error_type="builtins.ArithmeticError"),
])
def test_calendar_mutations_cannot_hide_completed_delegate_work(source, change):
    declared = binding(source)
    values = packets(source, declared)
    change(values.calendar)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        handle = capture._reactive_work.begin(declared, route="scalar")
        with pytest.raises(ValueError):
            handle.run(lambda: None, **options(values))
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.capture_status == "ERROR" and row.closed and row.outcome == "COMPLETE"
    assert json.loads(row.raw_capture_json) == values.calendar and row.errors


@pytest.mark.parametrize("owner", ["physical", "reducer"])
@pytest.mark.parametrize("field", ["invocation", "task_ids", "binding", "route", "producer_pid"])
def test_same_index_original_source_identity_cannot_be_rebound(source, monkeypatch, owner, field):
    declared = binding(source)
    values = packets(source, declared)
    changes = dict(invocation=2, task_ids=(99,), binding=source.codec.ReactiveWorkBindingV1((F2,)),
                   route="metric", producer_pid=os.getpid() + 1)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        collector = capture._reactive_work
        handle = collector.begin(declared, route="scalar")
        original_harvest = source.reducer_source.harvest
        originals = []
        def mutate_after_original_harvest(*args):
            original_harvest(*args)
            roster = collector.records if owner == "physical" else collector.scoring_records
            originals.append(roster[0])
            update = {field: changes[field]}
            if field == "binding":
                native = roster[0].native_work
                payload = native.as_dict()
                payload["request_fingerprint"] = F2
                if owner == "physical":
                    payload["physical"]["request_fingerprint"] = F2
                update["native_work"] = type(native).parse(payload, changes[field])
            roster[0] = replace(roster[0], **update)
        monkeypatch.setattr(source.reducer_source, "harvest", mutate_after_original_harvest)
        with pytest.raises(ValueError, match="identity mismatch|invocation mismatch"):
            handle.run(lambda: None, **options(values))
        row = collector.calendar_records[0]
        assert row.closed and row.capture_status == "ERROR"
        assert row.invocation == 1 and row.binding == declared and row.producer_pid == os.getpid()
        assert json.loads(row.raw_capture_json) == values.calendar
        roster = collector.records if owner == "physical" else collector.scoring_records
        roster[0] = originals[0]


@pytest.mark.parametrize("process_route", [False, True])
@pytest.mark.parametrize("kind", ["preparation", "native", "adapter", "cancel"])
def test_failed_original_prefix_and_pre_dispatch_none_are_not_fabricated_zero(source, process_route, kind):
    route = "process" if process_route else "scalar"
    declared = binding(source)
    original = KeyboardInterrupt("cancel") if kind == "cancel" else LookupError("original")
    values = packets(source, declared, route=route, preparation=kind == "preparation",
        outcome="CANCELLED" if kind == "cancel" else "FAILED" if kind == "native" else "COMPLETE",
        post="builtins.LookupError" if kind == "adapter" else None)
    def execute():
        raise original
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(type(original)) as caught:
            capture._reactive_work.begin(declared, route=route).run(execute, **options(values))
        assert caught.value is original
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.closed and row.outcome == ("CANCELLED" if kind == "cancel" else "FAILED")
    assert row.capture_status == "CAPTURED" and not row.errors
    if kind == "preparation":
        assert row.native_work is None and row.metadata()["native_work"] is None
        assert capture.reactive_snapshot().records[0].execution_outcome == "NOT_DISPATCHED"
    else:
        native = row.native_work.as_dict()
        assert native["receipt"]["scored_bars"] == 2
        assert native["receipt"]["finalized"] is True
        if kind != "adapter":
            assert native["calendar_status"] == "PREFIX" and not native["receipt"]["coverage_complete"]
            reducer = capture.reactive_scoring_snapshot().records[0].native_work.as_dict()
            assert reducer["receipt"]["finalized"] is False


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_executed_missing_native_calendar_is_error_and_preserves_original(source, outcome):
    declared = binding(source)
    values = packets(source, declared, outcome=outcome)
    values.calendar["native_work"] = None
    original = KeyboardInterrupt("cancel") if outcome == "CANCELLED" else LookupError("original")

    def execute():
        raise original

    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(type(original)) as caught:
            capture._reactive_work.begin(declared, route="scalar").run(execute, **options(values))
        assert caught.value is original
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.closed and row.outcome == outcome and row.capture_status == "ERROR"
    assert row.native_work is None and row.errors == (("capture_validation", "builtins.ValueError"),)
    assert json.loads(row.raw_capture_json) == values.calendar
    assert capture.reactive_snapshot().records[0].execution_crossings == 1


@pytest.mark.parametrize("route", ["scalar", "process", "cold_oos"])
def test_disabled_scalar_calendar_stays_unavailable_not_zero(source, route):
    declared = binding(source)
    values = packets(source, declared, route=route, disabled=True)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        capture._reactive_work.begin(declared, route=route).run(lambda: 3, **options(values))
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.capture_status == "CAPTURED"
    native = row.native_work.as_dict()
    assert native["calendar_status"] == DISABLED and native["unit"] is native["receipt"] is None
    assert row.metadata()["scored_bars"] is None


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("fault", ["capture_getter", "transport_getter", "capture_detach", "transport_detach",
                                  "capture_validation", "transport_validation", "missing_capture"])
def test_both_getters_run_once_and_closed_raw_error_custody_survives_faults(source, fault, failed):
    declared = binding(source)
    values = packets(source, declared, route="process", outcome="FAILED" if failed else "COMPLETE")
    original, getter_error, calls = LookupError("original"), ArithmeticError("getter"), []
    custody = sidecar_transport(values.calendar, "calendar_work")
    if fault == "capture_validation":
        values.calendar["request_id"] += 1
        custody = sidecar_transport(values.calendar, "calendar_work")
    elif fault == "transport_validation":
        custody["validation_error_type"] = "synthetic.TransportError"
    class Hostile:
        def __deepcopy__(self, memo):
            pytest.fail("arbitrary copy protocol")
        def __iter__(self):
            pytest.fail("arbitrary iteration protocol")
        def __str__(self):
            pytest.fail("arbitrary string protocol")
    def calendar_getter():
        calls.append("capture")
        if fault == "capture_getter":
            raise getter_error
        return Hostile() if fault == "capture_detach" else None if fault == "missing_capture" else values.calendar
    def calendar_transport():
        calls.append("transport")
        if fault == "transport_getter":
            raise getter_error
        return Hostile() if fault == "transport_detach" else custody
    def execute():
        if failed:
            raise original
        return 1
    kwargs = options(values)
    kwargs.update(calendar_snapshot=calendar_getter, calendar_transport=calendar_transport)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(BaseException) as caught:
            capture._reactive_work.begin(declared, route="process").run(execute, **kwargs)
        if failed:
            assert caught.value is original
        elif fault in {"capture_getter", "transport_getter"}:
            assert caught.value is getter_error
    assert calls == ["capture", "transport"]
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.closed and row.capture_status == "ERROR" and row.errors[0][0] == fault
    if fault not in {"capture_getter", "capture_detach", "missing_capture"}:
        assert json.loads(row.raw_capture_json) == values.calendar
    if fault not in {"transport_getter", "transport_detach"}:
        assert json.loads(row.raw_transport_json) == custody


@pytest.mark.parametrize("primary,physical_bad,reducer_bad", [
    (True, True, True), (False, True, True), (False, False, True), (False, False, False),
])
def test_original_then_physical_then_reducer_then_calendar_error_priority(source, primary, physical_bad, reducer_bad):
    declared = binding(source)
    values = packets(source, declared, route="process", outcome="FAILED" if primary else "COMPLETE")
    original = RuntimeError("original financial error")
    physical_error, reducer_error, calendar_error = ArithmeticError("physical"), LookupError("reducer"), KeyError("calendar")
    calls = []
    kwargs = options(values)
    for name, failure in (("snapshot", physical_error if physical_bad else None),
                          ("scoring_snapshot", reducer_error if reducer_bad else None),
                          ("calendar_snapshot", calendar_error)):
        getter = kwargs[name]
        def fail(getter=getter, failure=failure, name=name):
            calls.append(name)
            if failure is not None:
                raise failure
            return getter()
        kwargs[name] = fail
    for name in ("transport", "scoring_transport", "calendar_transport"):
        getter = kwargs[name]
        def tracked(getter=getter, name=name):
            calls.append(name)
            value = getter()
            if name == "calendar_transport":
                value["validation_error_type"] = "synthetic.CalendarTransportError"
            return value
        kwargs[name] = tracked
    def execute():
        calls.append("original")
        if primary:
            raise original
        return 1
    expected = original if primary else physical_error if physical_bad else reducer_error if reducer_bad else calendar_error
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(type(expected)) as caught:
            capture._reactive_work.begin(declared, route="process").run(execute, **kwargs)
        assert caught.value is expected
    assert calls == ["original", "snapshot", "transport", "scoring_snapshot", "scoring_transport",
                     "calendar_snapshot", "calendar_transport"]
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.closed and row.capture_status == "ERROR"
    assert row.errors == (("capture_getter", "builtins.KeyError"),
                          ("missing_capture", "builtins.ValueError"),
                          ("transport_validation", "builtins.ValueError"))
    assert json.loads(row.raw_transport_json)["validation_error_type"] == "synthetic.CalendarTransportError"


@pytest.mark.parametrize("failed_owner", ["physical", "reducer"])
def test_prior_harvest_failure_still_retains_valid_calendar_raw_and_transport(source, failed_owner):
    declared = binding(source)
    values, calls = packets(source, declared, route="process"), []
    prior = ArithmeticError("prior harvest")
    kwargs = options(values)
    def fail():
        raise prior
    kwargs["snapshot" if failed_owner == "physical" else "scoring_snapshot"] = fail
    for name in ("calendar_snapshot", "calendar_transport"):
        getter = kwargs[name]
        def tracked(getter=getter, name=name):
            calls.append(name)
            return getter()
        kwargs[name] = tracked
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(ArithmeticError) as caught:
            capture._reactive_work.begin(declared, route="process").run(lambda: 1, **kwargs)
        assert caught.value is prior
    row = capture.reactive_calendar_snapshot().records[0]
    assert calls == ["calendar_snapshot", "calendar_transport"]
    assert row.closed and row.capture_status == "ERROR" and row.errors
    assert json.loads(row.raw_capture_json) == values.calendar
    assert json.loads(row.raw_transport_json)["response"]["calendar_work"] == values.calendar


@pytest.mark.parametrize("field,value", [("session_id", "foreign"), ("generation", 1),
    ("request_id", 4), ("request_id", True), ("worker_pid", os.getpid()), ("schema", "future")])
def test_process_calendar_uses_original_exact_epoch_and_worker_identity(source, field, value):
    declared = binding(source)
    values = packets(source, declared, route="process")
    values.calendar[field] = value
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(ValueError):
            capture._reactive_work.begin(declared, route="process").run(lambda: 1, **options(values))
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.capture_status == "ERROR" and json.loads(row.raw_capture_json) == values.calendar


def test_process_validator_receives_nested_worker_captures_not_parent_source_metadata(source, monkeypatch):
    declared = binding(source)
    values, seen = packets(source, declared, route="metric_process"), []
    original = source.process_calendar.validate_process_calendar_work
    def validate(value, bound, **kwargs):
        seen.append(deepcopy(kwargs))
        assert bound == declared and value == values.calendar
        assert kwargs["physical_capture"] == values.physical["capture"]
        assert kwargs["scoring_capture"] == values.reducer["capture"]
        assert kwargs["worker_pid"] == os.getpid() + 100
        assert "invocation" not in kwargs["physical_capture"]
        assert "invocation" not in kwargs["scoring_capture"]
        return original(value, bound, **kwargs)
    monkeypatch.setattr(source.process_calendar, "validate_process_calendar_work", validate)
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        capture._reactive_work.begin(declared, route="metric_process").run(lambda: 1, **options(values))
    assert len(seen) == 1
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.producer_pid == os.getpid() and row.capture_status == "CAPTURED"
    assert json.loads(row.raw_capture_json)["capture"]["producer_pid"] == os.getpid() + 100


@pytest.mark.parametrize("fault", ["response_value", "generation", "request_id", "kind",
                                  "validation_error", "producer_error"])
def test_original_calendar_transport_is_validated_and_retained(source, fault):
    declared = binding(source)
    values = packets(source, declared, route="process")
    custody = sidecar_transport(values.calendar, "calendar_work")
    if fault == "response_value":
        custody["response"]["calendar_work"]["capture"]["native_work"]["owner_invalid_reason"] = "FOREIGN"
    elif fault in {"generation", "request_id"}:
        custody["response"][fault] += 1
    elif fault == "kind":
        custody["response"]["kind"] = "unknown"
    else:
        custody["validation_error_type" if fault == "validation_error" else "producer_capture_error_type"] = "synthetic.Error"
    kwargs = options(values)
    kwargs["calendar_transport"] = lambda: custody
    with source_owner(source, reactive_scoring=True, reactive_calendar=True) as capture:
        with pytest.raises(ValueError):
            capture._reactive_work.begin(declared, route="process").run(lambda: 1, **kwargs)
    row = capture.reactive_calendar_snapshot().records[0]
    assert row.closed and row.capture_status == "ERROR" and row.native_work is not None
    assert row.errors == (("transport_validation", "builtins.ValueError"),)
    assert json.loads(row.raw_capture_json) == values.calendar
    assert json.loads(row.raw_transport_json) == custody


@pytest.mark.parametrize("change", [
    dict(invocation=True), dict(invocation=0), dict(invocation=100_001),
    dict(producer_pid=True), dict(producer_pid=0), dict(producer_pid=1 << 64),
    dict(task_ids=[]), dict(task_ids=(True,)), dict(task_ids=(1, 1)), dict(task_ids=(1, 2)),
    dict(binding={}), dict(route=[]), dict(route="batch"), dict(outcome=[]),
    dict(outcome="PARTIAL", closed=True), dict(closed=1), dict(capture_status=[]),
    dict(native_work={}), dict(raw_capture_json="NaN"), dict(raw_capture_json="{} "),
    dict(raw_capture_json="{\"x\":1,\"x\":2}"), dict(raw_capture_json="["),
    dict(raw_transport_json="null "), dict(errors=[]), dict(errors=(("", "error"),)),
    dict(errors=(("stage", "x" * 1025),)), dict(errors=(("stage", "error"),) * 17),
])
def test_source_record_rejects_mutable_lossy_foreign_or_unbounded_identity(source, change):
    row = source.module.CalendarSourceRecord(1, (), binding(source), "scalar", os.getpid())
    with pytest.raises(ValueError):
        replace(row, **change)


def test_record_raw_bounds_and_snapshot_contiguous_capacity_closed_roster(source, monkeypatch):
    row = source.module.CalendarSourceRecord(1, (), binding(source), "scalar", os.getpid())
    snapshot = source.module.CalendarSourceSnapshot
    for records, closed in (([row], False), ((replace(row, invocation=2),), False),
                            ((row, row), False), ((row,) * 100_001, False), ((row,), True), ((), 1)):
        with pytest.raises(ValueError):
            snapshot("calendar-source", REVISION, records, closed)
    for run_id, revision in ((" bad", REVISION), ("calendar-source", "A" * 64)):
        with pytest.raises(ValueError):
            snapshot(run_id, revision, (), False)
    with pytest.raises(ValueError, match="bounded"):
        replace(row, raw_capture_json="x" * (2 * 1024 * 1024 + 1))
    for raw in ('{"x":NaN}', '{"x":Infinity}', '[1e400]', '"' + "x" * 2049 + '"',
                '[' + ','.join('null' for _ in range(65)) + ']'):
        with pytest.raises(ValueError):
            replace(row, raw_capture_json=raw)
    monkeypatch.setattr(source.module, "_MAX_RAW_BYTES", 4)
    assert replace(row, raw_capture_json="null").metadata()["raw_capture"] is None
    with pytest.raises(ValueError):
        replace(row, raw_capture_json='"abc"')
    closed = replace(row, closed=True)
    observed = snapshot("calendar-source", REVISION, (closed,), True)
    assert observed.metadata()["records"][0]["native_work"] is None
    json.dumps(observed.metadata(), allow_nan=False)
