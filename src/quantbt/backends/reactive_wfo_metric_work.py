"""Existing reactive dispatch integration for Python measurement custody."""


def enabled(collector):
    return collector is not None and getattr(collector, "metric_records", None) is not None


def request(collector):
    from ..optimization.metric_work_source import metric_request

    return metric_request(collector)


def getters(runtime, *, process):
    if not process:
        return {}

    def snapshot():
        owner = runtime._process_worker
        return None if owner is None else owner.metric_work_snapshot()

    def transport():
        owner = runtime._process_worker
        return None if owner is None else owner.metric_work_transport_snapshot()

    return dict(metric_snapshot=snapshot, metric_transport=transport)


def reduce_batch_metric(reducer, marker, output, runner, work_capture, ordinal):
    from ..metrics.work_capture import current_metric_capture, metric_work_scope

    if current_metric_capture() is None:
        return reducer.reduce(marker, output, runner)
    binding = None if work_capture is None else work_capture.binding.request_fingerprints[ordinal]
    with metric_work_scope("ReactiveWfo.original_batch_candidate_metric", "observation", binding=binding):
        return reducer.reduce(marker, output, runner)
