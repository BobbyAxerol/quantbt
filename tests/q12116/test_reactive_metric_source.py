"""Real neutral recorder plus simulated transport; not an actual process witness."""
from copy import deepcopy
from dataclasses import replace
import importlib
import os

import pytest

from .test_metric_source_capture import source, invoke, REVISION, REQUEST
from .test_metric_work_boundaries import cold_factory, cold, literal_result
from .test_reactive_wfo_capture import metadata
from .test_reactive_process_work import parent_fixture


@pytest.fixture
def transport(source):
    package = source.work.__name__.split(".")[0]
    source.process_metrics = importlib.import_module(package + ".backends.reactive_process_metric_work")
    source.process_work = importlib.import_module(package + ".backends.reactive_process_work")
    return source


def settings(source):
    return dict(schema=source.process_metrics.REQUEST_SCHEMA, producer_revision=REVISION, maximum_records=256)


def original_worker_capture(source, *, session="source-session", generation=3, request_id=9):
    request = dict(request_id=request_id, physical_work=source.request.to_payload(), metric_work=settings(source))
    state = source.process_metrics.begin_worker_metric_work(request, session, generation)
    literal_result(source).full_report()
    sidecar = source.process_metrics.finish_worker_metric_work(state, request, session, generation)
    return request, sidecar["metric_work"]


def identity(source):
    return dict(session_id="source-session", generation=3, request_id=9, worker_pid=os.getpid(),
                physical_capture=metadata(source.request))


def test_real_recorder_crosses_simulated_process_parser_without_reducing_again(transport):
    request, envelope = original_worker_capture(transport)
    before = deepcopy(envelope)
    value = transport.process_metrics.validate_process_metric_work(envelope, transport.request,
        request["metric_work"], **identity(transport))
    assert value == before == envelope
    assert value["capture"]["records"][0]["source"] == "BacktestResult.full_report"
    assert value["capture"]["records"][0]["binding"] == REQUEST
    value["capture"]["records"].clear()
    assert len(envelope["capture"]["records"]) == 1
    assert transport.work.current_metric_capture() is None


@pytest.mark.parametrize("field", ["generation", "request_id", "worker_pid", "settings", "capture", "binding"])
def test_real_snapshot_foreign_epoch_and_binding_are_not_accepted(transport, field):
    request, envelope = original_worker_capture(transport)
    if field == "settings":
        envelope[field]["producer_revision"] = "b" * 64
    elif field == "capture":
        envelope[field]["producer_pid"] += 1
    elif field == "binding":
        envelope[field]["request_fingerprints"] = ["b" * 64]
    else:
        envelope[field] += 1
    with pytest.raises(ValueError):
        transport.process_metrics.validate_process_metric_work(envelope, transport.request,
            request["metric_work"], **identity(transport))


def test_source_joins_local_and_worker_metric_work_without_double_counting_outer_sink(transport):
    request, envelope = original_worker_capture(transport)
    physical = transport.process_work.process_work_packet(transport.request, metadata(transport.request),
        session_id="source-session", generation=3, request_id=9)
    metric_transport = dict(response=dict(request_id=9, generation=3, kind="score", metric_work=deepcopy(envelope)),
                            validation_error_type=None)
    physical_transport = dict(response=dict(request_id=9, generation=3, kind="score", physical_work=deepcopy(physical)),
                              validation_error_type=None)
    calls = []
    with transport.capture.capture_actual_work(run_id="process-join", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        with transport.capture.work_span("strategy_evaluation", "test.worker_source") as generation:
            with transport.lineage.task_scope("candidate_is", generation_ids=(generation.id,)):
                handle = capture._reactive_work.begin(transport.request, route="metric_process")
                def original():
                    calls.append("once")
                    return literal_result(transport).full_report()
                handle.run(original, snapshot=lambda: physical, transport=lambda: physical_transport,
                    metric_snapshot=lambda: envelope, metric_transport=lambda: metric_transport)
    row = capture.reactive_metric_snapshot().metadata()["records"][0]
    assert calls == ["once"] and row["capture_status"] == "CAPTURED"
    assert len(row["local"]["records"]) == len(row["remote"]["capture"]["records"]) == 1
    assert capture.metric_snapshot().records == ()
    assert row["transport"]["response"]["metric_work"] == envelope
    assert row["local"]["producer_pid"] == row["remote"]["worker_pid"] == os.getpid()
    assert row["scored_bars"] is None


def test_new_ledger_view_keeps_legacy_schema_and_missing_bar_definition_explicit(transport):
    package = transport.work.__name__.split(".")[0]
    ledger = importlib.import_module(package + ".optimization.reactive_work_ledger")
    with transport.capture.capture_actual_work(run_id="ledger", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        invoke(transport, capture._reactive_work, literal_result(transport).full_report)
    args = (capture.source_plan_snapshot(), capture.reactive_snapshot())
    legacy = ledger.build_reactive_work_ledger(*args).metadata()
    current = capture.reactive_work_ledger_snapshot().metadata()
    assert legacy["schema"] == "quantbt.actual_work.reactive_ledger.v1"
    assert legacy["external_metric_work"] == "NOT_OBSERVED_NOT_ZERO"
    assert "external_metric_capture" not in legacy
    assert current["schema"] == "quantbt.actual_work.reactive_ledger.v2"
    assert current["external_metric_work"] == "CAPTURED_DISPATCHES_NOT_BAR_COUNTERS"
    assert current["scored_bars"] is None and current["six_counter_complete"] is False
    assert current["whole_study_qualified"] is False
    assert current["external_metric_outside_invocations"]["records"] == []
    assert current["external_metric_outside_invocations_status"] == "CLOSED_DISPATCH_SCOPE"
    foreign = replace(capture.reactive_metric_snapshot(), producer_revision="b" * 64)
    with pytest.raises(ValueError, match="source identity mismatch"):
        ledger.build_reactive_work_ledger(*args, metric=foreign)


def test_joined_view_retains_report_work_outside_financial_tasks_without_allocating_it_to_an_account(transport):
    result = literal_result(transport)
    with transport.capture.capture_actual_work(run_id="outer-ledger", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        result.full_report()
        invoke(transport, capture._reactive_work, result.full_report)
        result.full_report()
    view = capture.reactive_work_ledger_snapshot().metadata()
    outer = view["external_metric_outside_invocations"]
    inner = view["external_metric_capture"]["records"][0]["local"]
    assert len(outer["records"]) == 2 and len(inner["records"]) == 1
    assert view["report_dispatches_without_financial_task"] == [1, 2]
    assert all(record["binding"] is None for record in outer["records"])
    assert inner["binding"] == REQUEST
    assert view["scored_bars"] is None and not view["whole_study_qualified"]


def test_joined_view_rejects_foreign_outer_report_context_and_revision(transport):
    package = transport.work.__name__.split(".")[0]
    ledger = importlib.import_module(package + ".optimization.reactive_work_ledger")
    with transport.capture.capture_actual_work(run_id="outer-foreign", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        literal_result(transport).full_report()
        invoke(transport, capture._reactive_work, lambda: None)
    args = (capture.source_plan_snapshot(), capture.reactive_snapshot())
    metric, outer = capture.reactive_metric_snapshot(), capture.metric_snapshot()
    with pytest.raises(ValueError, match="source identity mismatch"):
        ledger.build_reactive_work_ledger(*args, metric=metric,
            outer_metric=replace(outer, producer_revision="b" * 64))
    bad = replace(outer.records[0], context=(("source_span_id", None), ("task_ids", (999,))))
    with pytest.raises(ValueError, match="outer report source context"):
        ledger.build_reactive_work_ledger(*args, metric=metric, outer_metric=replace(outer, records=(bad,))).metadata()


def test_closed_metric_prefix_is_not_complete_work_even_when_the_outer_source_closed(transport):
    import json
    package = transport.work.__name__.split(".")[0]
    ledger = importlib.import_module(package + ".optimization.reactive_work_ledger")
    with transport.capture.capture_actual_work(run_id="prefix", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        literal_result(transport).full_report()
        invoke(transport, capture._reactive_work, literal_result(transport).full_report)
    metric, outer = capture.reactive_metric_snapshot(), capture.metric_snapshot()
    local = json.loads(metric.records[0].local_json)
    local["records"][0]["outcome"] = "PARTIAL"
    prefix = replace(metric, records=(replace(metric.records[0], local_json=json.dumps(local)),))
    assert prefix.metadata()["coverage_complete"] is False
    assert prefix.metadata()["records"][0]["capture_complete"] is False
    outer = replace(outer, records=(replace(outer.records[0], outcome="PARTIAL"),))
    view = ledger.build_reactive_work_ledger(capture.source_plan_snapshot(), capture.reactive_snapshot(),
        metric=prefix, outer_metric=outer).metadata()
    assert view["external_metric_outside_invocations_status"] == "CLOSED_PREFIX_NOT_COMPLETE"
    assert view["external_metric_instrumented_capture_complete"] is False
    assert view["external_metric_work"] == "INCOMPLETE_DISPATCH_CUSTODY_NOT_ZERO"


@pytest.mark.parametrize("field,bad", [("schema", "foreign"), ("run_id", "foreign"),
    ("producer_revision", "b" * 64), ("binding", "b" * 64), ("producer_pid", 1),
    ("capture_closed", False), ("maximum_records", 257)])
def test_detached_captured_metric_payload_rejects_foreign_inner_identity(transport, field, bad):
    import json
    with transport.capture.capture_actual_work(run_id="detached", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        invoke(transport, capture._reactive_work, literal_result(transport).full_report)
    snapshot = capture.reactive_metric_snapshot()
    local = json.loads(snapshot.records[0].local_json)
    local[field] = bad
    changed = replace(snapshot.records[0], local_json=json.dumps(local))
    with pytest.raises(ValueError):
        replace(snapshot, records=(changed,)).metadata()


def test_detached_minimal_payload_is_not_complete_and_error_raw_data_survives(transport):
    with transport.capture.capture_actual_work(run_id="minimal", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        invoke(transport, capture._reactive_work, lambda: None)
    snapshot = capture.reactive_metric_snapshot()
    row = replace(snapshot.records[0], local_json='{"capture_closed":true,"records":[]}')
    with pytest.raises(ValueError):
        replace(snapshot, records=(row,)).metadata()
    error = replace(row, route="metric_process", capture_status="ERROR", local_json="[]", remote_json="[]")
    view = replace(snapshot, records=(error,)).metadata()
    assert view["coverage_complete"] is False
    assert view["records"][0]["local"] == view["records"][0]["remote"] == []


def test_caught_outer_capture_capacity_error_remains_incomplete_after_close(transport):
    result = literal_result(transport)
    with transport.capture.capture_actual_work(run_id="bounded", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True, maximum_records=1) as capture:
        result.full_report()
        with pytest.raises(transport.work.CaptureCapacityError):
            result.full_report()
    snapshot = capture.metric_snapshot()
    assert snapshot.capture_closed and len(snapshot.records) == 1
    assert snapshot.capture_error_type.endswith(".CaptureCapacityError")
    view = capture.reactive_work_ledger_snapshot().metadata()
    assert view["external_metric_outside_invocations_status"] == "CLOSED_PREFIX_NOT_COMPLETE"
    assert view["external_metric_instrumented_capture_complete"] is False


def test_detached_process_metric_epoch_rejoins_original_physical_capture(transport):
    import json
    request, envelope = original_worker_capture(transport)
    physical = transport.process_work.process_work_packet(transport.request, metadata(transport.request),
        session_id="source-session", generation=3, request_id=9)
    metric_transport = dict(response=dict(request_id=9, generation=3, kind="score", metric_work=deepcopy(envelope)),
                            validation_error_type=None)
    physical_transport = dict(response=dict(request_id=9, generation=3, kind="score", physical_work=deepcopy(physical)),
                              validation_error_type=None)
    with transport.capture.capture_actual_work(run_id="epoch", producer_revision=REVISION,
            lineage=True, reactive=True, metrics=True) as capture:
        with transport.capture.work_span("strategy_evaluation", "test.worker_source") as generation:
            with transport.lineage.task_scope("candidate_is", generation_ids=(generation.id,)):
                handle = capture._reactive_work.begin(transport.request, route="metric_process")
                handle.run(lambda: None, snapshot=lambda: physical, transport=lambda: physical_transport,
                    metric_snapshot=lambda: envelope, metric_transport=lambda: metric_transport)
    snapshot = capture.reactive_metric_snapshot()
    envelope["generation"] = 4
    envelope["capture"]["run_id"] = "source-session/4/9/metric"
    forged = replace(snapshot, records=(replace(snapshot.records[0], remote_json=json.dumps(envelope)),))
    # Self-consistent envelope identities cannot substitute for the original epoch.
    assert forged.metadata()["coverage_complete"] is True
    package = transport.work.__name__.split(".")[0]
    ledger = importlib.import_module(package + ".optimization.reactive_work_ledger")
    with pytest.raises(ValueError, match="stale/foreign metric process generation"):
        ledger.build_reactive_work_ledger(capture.source_plan_snapshot(), capture.reactive_snapshot(),
            metric=forged).metadata()


def test_batch_metric_binding_uses_actual_original_slot_not_return_order(transport):
    from types import SimpleNamespace
    package = transport.work.__name__.split(".")[0]
    helper = importlib.import_module(package + ".backends.reactive_wfo_metric_work")
    binding = transport.binding.ReactiveWorkBindingV1(("a" * 64, "b" * 64), "c" * 64)
    seen = []
    class Reducer:
        def reduce(self, marker, output, runner):
            seen.append((marker, output, runner))
            literal_result(transport).full_report()
            return 17
    with transport.work.capture_metric_work(run_id="batch", producer_revision=REVISION, binding="c" * 64) as capture:
        assert helper.reduce_batch_metric(Reducer(), "marker", "payload", "runner", SimpleNamespace(binding=binding), 1) == 17
    assert seen == [("marker", "payload", "runner")]
    assert [r.binding for r in capture.snapshot().records] == ["b" * 64, "b" * 64]


@pytest.fixture
def workers(transport, monkeypatch):
    from types import ModuleType, SimpleNamespace
    import sys
    package = transport.work.__name__.split(".")[0]
    strategy = ModuleType(package + ".strategies")
    strategy.resolve_strategy_requirements = lambda value: None
    monkeypatch.setitem(sys.modules, strategy.__name__, strategy)
    transport.workers = importlib.import_module(package + ".backends.reactive_wfo_workers")
    transport.codec, transport.process = transport.binding, transport.process_work
    transport.ns = SimpleNamespace
    return transport


@pytest.mark.parametrize("mutation", [None, "stale", "missing", "false_pid"])
def test_exact_parent_score_method_carries_or_retains_metric_custody(workers, mutation):
    _, envelope = original_worker_capture(workers, session="session", generation=2, request_id=3)
    physical = workers.process_work.process_work_packet(workers.request, metadata(workers.request),
        session_id="session", generation=2, request_id=3)
    response = dict(kind="score", request_id=3, generation=2, row={"sharpe": 1.5},
                    physical_work=physical, metric_work=envelope)
    if mutation == "stale":
        response["request_id"] = 4
    elif mutation == "missing":
        del response["metric_work"]
    elif mutation == "false_pid":
        envelope["worker_pid"] = False
    parent, sent, discarded = parent_fixture(workers, response)
    if mutation is None:
        assert parent.score(workers.ns(), canceled=lambda: False, physical_work=workers.request,
                            metric_work=settings(workers)) == {"sharpe": 1.5}
        assert parent.metric_work_snapshot()["capture"]["capture_closed"]
        assert discarded == []
    else:
        with pytest.raises((ValueError, workers.workers.ReactiveWfoWorkerError)):
            parent.score(workers.ns(), canceled=lambda: False, physical_work=workers.request,
                         metric_work=settings(workers))
        assert discarded
        assert parent.metric_work_transport_snapshot()["validation_error_type"]
    assert len(sent) == 1 and sent[0]["metric_work"] == settings(workers)


@pytest.mark.parametrize("failed", [False, True])
def test_exact_child_function_closes_real_metric_scope_before_response_without_fork(workers, monkeypatch, failed):
    marker, responses, calls = workers.ns(), [], []
    failure = LookupError("source child failure")
    class Executor:
        def execute(self, marker, **options):
            calls.append("execute")
            literal_result(workers).full_report()
            if failed:
                raise failure
            return workers.ns(validate=lambda **kwargs: None, to_payload=lambda: {"literal": True}), None
        def metadata(self):
            return {"scope": "source_double_not_financial_execution"}
        def physical_work_snapshot(self):
            return metadata(workers.request)
        def close(self):
            calls.append("close")
    request = dict(kind="score", request_id=3, marker=marker, physical_work=workers.request.to_payload(),
        metric_work=settings(workers), witness_binding=workers.ns(observer_seed=None))
    requests = iter([request, None])
    monkeypatch.setattr(workers.workers, "_memory_snapshot", lambda _: {})
    workers.workers._fork_score_worker_main(None, None, workers.ns(recv=lambda: next(requests)),
        workers.ns(send=lambda value: responses.append(deepcopy(value))), trading_days=365,
        max_wall_time_ms=None, environment={}, metric_executor=Executor(), generation=2, session_id="session")
    response = responses[0]
    assert response["kind"] == ("error" if failed else "score")
    assert response["metric_work"]["capture"]["capture_closed"]
    assert response["metric_work"]["capture"]["records"][0]["source"] == "BacktestResult.full_report"
    assert response["metric_work"]["capture_error_type"] is None
    assert calls == ["execute", "close"]
    assert workers.work.current_metric_capture() is None
    if failed:
        assert response["error_type"] == "LookupError" and response["message"] == str(failure)
