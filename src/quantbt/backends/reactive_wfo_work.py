"""Original WFO dispatch custody; no account, metric or selection authority."""
from contextlib import contextmanager

from ..optimization.work_capture import current_capture, work_span


def active_collector():
    capture = current_capture()
    return None if capture is None else capture._reactive_work


def scoring_enabled(collector):
    return collector is not None and getattr(collector, "scoring_records", None) is not None

def calendar_enabled(collector):
    return collector is not None and getattr(collector, "calendar_records", None) is not None


def request_binding(runtime, marker, *, retention, observer_seed=None):
    from ..optimization.meta_selection.common import digest, wire
    from ..optimization.meta_selection.observer import canonical_metric_contract, economics_identity
    from ..optimization.reactive_native_work import ReactiveWorkBindingV1
    from ..core.order_ambiguity import native_order_ambiguity_request_metadata

    task = marker.task
    if (task.market_signature != runtime._adapter.market_signature
            or task.run_id != runtime._adapter.run_id):
        raise ValueError("reactive work marker belongs to another prepared market/run")
    index = runtime._prepared_runner.idx[task.start_bar:task.end_bar]
    if not len(index) or len(index) != task.bars:
        raise ValueError("reactive work identity requires the original prepared window")
    payload = dict(schema="quantbt.reactive.wfo_request_identity.v1", task=wire(task),
        params=wire(marker.params), prepared_market_id=runtime._adapter.market_signature,
        economics_id=economics_identity(runtime.endpoint.config, symbols=runtime.symbols),
        metric_id=canonical_metric_contract(trading_days=runtime.config.scoring_trading_days).metric_id,
        calendar_ns=[int(index[0].value), int(index[-1].value)],
        fold_account_policy=runtime.config.fold_account_policy, retention=retention,
        trading_days=int(runtime.config.scoring_trading_days), observer_seed=observer_seed)
    payload.update(native_order_ambiguity_request_metadata(
        getattr(runtime.endpoint.config, "native_order_ambiguity_capture_limit", None)
    ))
    if scoring_enabled(active_collector()):
        payload.update(schema="quantbt.reactive.wfo_request_identity.v2",
                       reducer_capture="quantbt.reactive.reducer_work.v1")
    if calendar_enabled(active_collector()):
        payload.update(schema="quantbt.reactive.wfo_request_identity.v3",
                       calendar_capture="quantbt.reactive.scoring_calendar.v1")
    if getattr(active_collector(), "metric_records", None) is not None:
        payload.update(schema="quantbt.reactive.wfo_request_identity.v4",
                       python_metric_capture="quantbt.metric_work.capture.v1")
    return ReactiveWorkBindingV1((digest(payload),))


def mark_unjoined_branch(reason):
    collector = active_collector()
    if collector is not None:
        from ..optimization.work_lineage import owner

        owner()._issues.add("reactive_unjoined:" + reason)


@contextmanager
def marker_scope(marker, ordinal, *, role=None):
    from ..optimization.work_lineage import current_task_handle, physical_task, task_scope

    with physical_task(ordinal, allow_unplanned=True) as planned:
        current = planned if planned is not None else current_task_handle()
        if current is not None:
            yield current
        else:
            labels = tuple(sorted(dict(candidate_id=marker.task.candidate_id,
                fold_id=int(marker.task.fold_id), stage=marker.task.stage,
                start_bar=int(marker.task.start_bar), end_bar=int(marker.task.end_bar)).items()))
            with task_scope(role, labels=labels) as current:
                yield current


def collect_dispatch(runtime, marker, ordinal, *, route, retention, delegate,
                     snapshot, transport=None, observer_seed=None, role=None,
                     scoring_snapshot=None, scoring_transport=None, calendar_snapshot=None, calendar_transport=None):
    collector = active_collector()
    if collector is None:
        return delegate(None)
    binding = request_binding(runtime, marker, retention=retention, observer_seed=observer_seed)
    with marker_scope(marker, ordinal, role=role) as task, work_span("strategy_evaluation",
            "ReactiveWfo.marker_evaluation_dispatch", labels=tuple(sorted(dict(
                candidate_id=marker.task.candidate_id, fold_id=int(marker.task.fold_id),
                stage=marker.task.stage, generation_contract="reactive_marker_dispatch_v1").items()))) as generation:
        if task is not None and not task._owner._current(task.id).generations_bound:
            task.bind_generations((generation.id,))
        handle = collector.begin(binding, route=route, labels=(("retention", retention),))
        options = dict(snapshot=snapshot, transport=transport)
        metric_options = {}
        if getattr(collector, "metric_records", None) is not None:
            from .reactive_wfo_metric_work import request as metric_request, getters

            metric_options["metric_work"] = metric_request(collector)
            options.update(getters(runtime, process=route in {"process", "metric_process"}))
        required = scoring_enabled(collector)
        if required:
            options.update(scoring_snapshot=scoring_snapshot, scoring_transport=scoring_transport)
        if calendar_enabled(collector):
            options.update(calendar_snapshot=calendar_snapshot, calendar_transport=calendar_transport)
            return handle.run(lambda: delegate(binding, scoring_work=True, calendar_work=True, **metric_options), **options)
        return handle.run(lambda: delegate(binding, scoring_work=True, **metric_options)
                          if required else delegate(binding, **metric_options), **options)


def score_marker(runtime, marker, ordinal):
    if runtime._meta_boundary is not None:
        boundary = runtime._meta_boundary
        return metric_call(boundary, marker, include_observation=True, ordinal=ordinal)[0]
    process = runtime.runtime_config.worker_mode == "process"

    def delegate(binding, *, scoring_work=False, calendar_work=False, metric_work=None):
        options = {} if binding is None else {"physical_work": binding}
        if scoring_work:
            options["scoring_work"] = True
        if calendar_work:
            options["calendar_work"] = True
        if process:
            if metric_work is not None:
                options["metric_work"] = metric_work
            return runtime._ensure_process_worker().score(marker,
                canceled=lambda: runtime._cancel.canceled, **options)
        return runtime._ensure_scalar_sessions().score(marker, **options)[0]

    def snapshot():
        owner = runtime._process_worker if process else runtime._scalar_sessions
        return None if owner is None else owner.physical_work_snapshot()

    def transport():
        owner = runtime._process_worker
        return None if owner is None else owner.physical_work_transport_snapshot()

    def scoring_snapshot():
        owner = runtime._process_worker if process else runtime._scalar_sessions
        return None if owner is None else owner.scoring_work_snapshot()

    def scoring_transport():
        owner = runtime._process_worker
        return None if owner is None else owner.scoring_work_transport_snapshot()

    def calendar_snapshot():
        owner = runtime._process_worker if process else runtime._scalar_sessions
        return None if owner is None else owner.calendar_work_snapshot()

    def calendar_transport():
        owner = runtime._process_worker
        return None if owner is None else owner.calendar_work_transport_snapshot()

    return collect_dispatch(runtime, marker, ordinal, route="process" if process else "scalar",
        retention="score", delegate=delegate, snapshot=snapshot, transport=transport if process else None,
        scoring_snapshot=scoring_snapshot, scoring_transport=scoring_transport if process else None,
        calendar_snapshot=calendar_snapshot, calendar_transport=calendar_transport if process else None)


def metric_call(boundary, marker, *, include_observation=True, observer_seed=None, ordinal=0):
    runtime = boundary.runtime
    process = runtime.runtime_config.worker_mode == "process"

    def delegate(binding, *, scoring_work=False, calendar_work=False, metric_work=None):
        return boundary._execute(marker, include_observation=include_observation,
            observer_seed=observer_seed, physical_work=binding,
            **({"scoring_work": True} if scoring_work else {}), **({"calendar_work": True} if calendar_work else {}),
            **({"metric_work": metric_work} if metric_work is not None else {}))

    def snapshot():
        owner = runtime._process_worker if process else boundary._executor
        return None if owner is None else owner.physical_work_snapshot()

    def transport():
        owner = runtime._process_worker
        return None if owner is None else owner.physical_work_transport_snapshot()

    def scoring_snapshot():
        owner = runtime._process_worker if process else boundary._executor
        return None if owner is None else owner.scoring_work_snapshot()

    def scoring_transport():
        owner = runtime._process_worker
        return None if owner is None else owner.scoring_work_transport_snapshot()

    def calendar_snapshot():
        owner = runtime._process_worker if process else boundary._executor
        return None if owner is None else owner.calendar_work_snapshot()

    def calendar_transport():
        owner = runtime._process_worker
        return None if owner is None else owner.calendar_work_transport_snapshot()

    role = "observer_forward" if marker.task.stage == "post_seal_counterfactual_forward" else None
    return collect_dispatch(runtime, marker, ordinal, route="metric_process" if process else "metric",
        retention="original_metric_witness_minimal", delegate=delegate, snapshot=snapshot,
        transport=transport if process else None, observer_seed=observer_seed, role=role,
        scoring_snapshot=scoring_snapshot, scoring_transport=scoring_transport if process else None,
        calendar_snapshot=calendar_snapshot, calendar_transport=calendar_transport if process else None)
