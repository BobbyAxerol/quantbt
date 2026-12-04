"""Original R3B dispatch and cache provenance, never an executor/cache policy."""
import weakref
from types import SimpleNamespace

from ..optimization.work_capture import current_capture, work_span
from .reactive_wfo_work import active_collector, request_binding, scoring_enabled, calendar_enabled


def marker_role(marker):
    stage = marker.task.stage
    if stage == "out-of-sample scoring":
        return "counterfactual_forward"
    if stage in {"anti-leakage in-sample search", "in-sample scoring"} or stage.startswith("is-only robustness subperiod "):
        return "candidate_is"
    return None


def runtime_view(scheduler):
    prepared = scheduler._prepared_runner
    return SimpleNamespace(_adapter=scheduler._adapter, _prepared_runner=prepared,
        endpoint=prepared.endpoint, symbols=prepared.symbols,
        config=SimpleNamespace(scoring_trading_days=scheduler._trading_days, fold_account_policy="reset_flat"))


def collect_batch(scheduler, markers, delegate):
    collector = active_collector()
    if collector is None:
        return delegate(None)
    from ..optimization.meta_selection.common import digest
    from ..optimization.reactive_native_work import ReactiveWorkBindingV1
    from ..optimization.work_lineage import TaskSpec, batch_scope, physical_batch
    from .reactive_work import ReactiveWorkCaptureV1
    from .reactive_wfo_batch import reactive_wfo_marker_key

    capture = current_capture()
    runtime = runtime_view(scheduler)
    retention = "score_original_metric_paths" if scheduler._metric_witness is not None else "score"
    requests = tuple(request_binding(runtime, marker, retention=retention).request_fingerprints[0]
                     for marker in markers)
    binding = ReactiveWorkBindingV1(requests, digest(dict(
        schema="quantbt.reactive.wfo_shared_dispatch.v1", ordered_requests=list(requests))))
    if getattr(scheduler, "_work_capture", lambda: None)() is not capture:
        scheduler._work_capture = weakref.ref(capture)
        scheduler._work_origins = {}
    state = [None]
    with work_span("strategy_evaluation", "ReactiveWfo.candidate_batch_marker_dispatch",
            labels=(("participant_count", len(markers)),)) as generation:
        specs = tuple(TaskSpec(marker_role(marker), tuple(sorted(dict(candidate_id=marker.task.candidate_id,
            fold_id=int(marker.task.fold_id), stage=marker.task.stage, start_bar=int(marker.task.start_bar),
            end_bar=int(marker.task.end_bar), requested_retention=retention).items())), (generation.id,)) for marker in markers)
        with batch_scope(specs, tuple(range(len(markers))), {}), physical_batch() as task_ids:
            handle = collector.begin(binding, route="batch", labels=(("retention", retention),))

            def execute():
                state[0] = ReactiveWorkCaptureV1(binding, **({"scoring": True} if scoring_enabled(collector) else {}),
                    **({"calendar": True} if calendar_enabled(collector) else {}))
                return delegate(state[0])

            options = dict(snapshot=lambda: None if state[0] is None else state[0].metadata())
            if scoring_enabled(collector):
                options["scoring_snapshot"] = lambda: None if state[0] is None else state[0].scoring_metadata()
            if calendar_enabled(collector):
                options["calendar_snapshot"] = lambda: None if state[0] is None else state[0].calendar_metadata()
            result = handle.run(execute, **options)
        for marker, task_id, request in zip(markers, task_ids, requests, strict=True):
            scheduler._work_origins[reactive_wfo_marker_key(marker)] = (task_id, request, retention)
    return result


def remember_origins(engine, scheduler):
    if active_collector() is None:
        return
    capture = current_capture()
    if getattr(scheduler, "_work_capture", lambda: None)() is not capture:
        raise ValueError("R3B scores lack current source provenance")
    reference = getattr(engine, "_precomputed_work_capture", None)
    if reference is None or reference() is not capture:
        engine._precomputed_work_capture = weakref.ref(capture)
        engine._precomputed_work_origins = {}
    engine._precomputed_work_origins.update(scheduler._work_origins)


def reuse_origins(engine, markers):
    if active_collector() is None:
        return
    from ..optimization.work_lineage import reused_tasks
    from .reactive_wfo_batch import reactive_wfo_marker_key
    capture = current_capture()
    reference = getattr(engine, "_precomputed_work_capture", None)
    if reference is None or reference() is not capture:
        raise ValueError("precomputed scores lack original capture-local source provenance")
    checked = []
    for marker in markers:
        origin = engine._precomputed_work_origins.get(reactive_wfo_marker_key(marker))
        if origin is None:
            raise ValueError("precomputed score source participant is missing")
        source_id, request, retention = origin
        actual = request_binding(engine._reactive_runtime, marker, retention=retention)
        if actual.request_fingerprints != (request,):
            raise ValueError("precomputed source request identity changed")
        checked.append((marker, source_id))
    reused_tasks(tuple((source_id, marker_role(marker), tuple(sorted(dict(
            candidate_id=marker.task.candidate_id, fold_id=int(marker.task.fold_id),
            stage=marker.task.stage, reuse_kind="reactive_precomputed_score").items())))
        for marker, source_id in checked))
