"""Custody of selected cold-OOS work on the original prepared execution path."""
from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .reactive_work import ReactiveWorkCaptureV1


class _ColdWorkControl:
    def __init__(self, capture: ReactiveWorkCaptureV1):
        self._capture = capture

    def attach(self, runner):
        return self._capture

    def detach(self):
        self._capture = None


def run_cold_audit(runtime, task, params):
    """Return the original result/strategy without observing scores or state."""
    from .reactive_wfo_work import active_collector, collect_dispatch

    capture = None

    def delegate(binding, *, scoring_work=False, calendar_work=False, metric_work=None):
        nonlocal capture
        options = {}
        if binding is not None:
            from .reactive_work import ReactiveWorkCaptureV1

            capture = ReactiveWorkCaptureV1(binding, **({"scoring": True} if scoring_work else {}),
                **({"calendar": True} if calendar_work else {}))
            options["_metric_witness_control"] = _ColdWorkControl(capture)
        strategy = runtime._adapter.build_strategy(params=params, task=task)
        result = runtime._prepared_runner.run_window(
            strategy, start_bar=task.start_bar, end_bar=task.end_bar, **options)
        if metric_work is not None:
            from ..optimization.reactive_result_report_work import register_original_result

            register_original_result(result, binding)
        return result, strategy

    if active_collector() is None:
        return delegate(None)

    def snapshot():
        return None if capture is None else capture.metadata()

    def scoring_snapshot():
        return None if capture is None else capture.scoring_metadata()

    def calendar_snapshot():
        return None if capture is None else capture.calendar_metadata()

    return collect_dispatch(runtime, SimpleNamespace(task=task, params=params), 0,
        route="cold_oos", retention=runtime.endpoint.config.report_level,
        role="selected_replay", delegate=delegate, snapshot=snapshot, scoring_snapshot=scoring_snapshot,
        calendar_snapshot=calendar_snapshot)
