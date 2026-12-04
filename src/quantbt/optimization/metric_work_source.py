"""Bind neutral Python measurement observations to existing source ownership."""
from contextlib import contextmanager


def source_context(capture):
    from .work_capture import _PARENT
    from .work_lineage import active_task_ids
    from .reactive_result_report_work import original_report_context

    capture._check()
    return original_report_context(capture) or (
        ("source_span_id", _PARENT.get()), ("task_ids", active_task_ids()))


@contextmanager
def source_metric_scope(capture):
    from ..metrics.work_capture import capture_metric_work

    with capture_metric_work(run_id=capture._run_id, producer_revision=capture._revision,
            maximum_records=capture._maximum_records,
            context_provider=lambda: source_context(capture)) as owner:
        capture._metric_work = owner
        yield owner


def metric_request(collector):
    capture = collector.check()
    return dict(schema="quantbt.metric_work.request.v1", producer_revision=capture._revision,
                maximum_records=min(capture._maximum_records, 256))


def binding_id(binding):
    return binding.batch_fingerprint or binding.request_fingerprints[0]


@contextmanager
def invocation_metric_scope(handle):
    from ..metrics.work_capture import capture_metric_work

    capture = handle.collector.check()
    row = handle.collector.records[handle.index]
    settings = metric_request(handle.collector)
    with capture_metric_work(run_id=f"{capture._run_id}/metric/{row.invocation}",
            producer_revision=capture._revision, binding=binding_id(row.binding),
            maximum_records=settings["maximum_records"], allow_nested=True,
            context_provider=lambda: source_context(capture)) as owner:
        handle._local_metric_owner = owner
        yield owner
