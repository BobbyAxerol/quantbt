"""Opt-in calendar receipt custody; never dispatch or retry an account."""
from __future__ import annotations

import os

from ..optimization.reactive_scoring_calendar import (
    SCHEMA, ReactiveScoringCalendarSnapshotV1, validate_calendar_physical_join,
)
from ..optimization.work_capture import _exception_type


class ReactiveCalendarCaptureV1:
    def __init__(self, binding):
        self.binding = binding
        self.snapshot = None
        self.capture_error_type = None

    def preflight(self, module, core_type, output_type):
        marker = getattr(module, "REACTIVE_SCORING_CALENDAR_SCHEMA_V1", None)
        if type(marker) is not str or marker != SCHEMA:
            raise ValueError("native scoring-calendar capability unavailable or unsupported")
        if not callable(getattr(core_type, "enable_scoring_calendar_capture", None)):
            raise TypeError("native scoring-calendar enable method required")
        for cls in (core_type, output_type):
            if not callable(getattr(cls, "scoring_calendar_snapshot", None)):
                raise TypeError("exact native scoring_calendar_snapshot getter required")

    def enable(self, core):
        try:
            core.enable_scoring_calendar_capture()
        except BaseException as error:
            self.capture_error_type = _exception_type(error)
            raise

    def read(self, core, output, *, returned, physical):
        try:
            snapshot = ReactiveScoringCalendarSnapshotV1.parse(core.scoring_calendar_snapshot(), self.binding)
            self.snapshot = snapshot
            value = snapshot.as_dict()
            if any(row["status"] == "ACTIVE" for row in [value, *value.get("candidate_work", [])]):
                raise ValueError("terminated invocation retained ACTIVE scoring calendar")
            if returned:
                echoed = ReactiveScoringCalendarSnapshotV1.parse(output.scoring_calendar_snapshot(), self.binding)
                if echoed != snapshot:
                    raise ValueError("scoring-calendar output and original owner disagree")
            if physical is not None:
                validate_calendar_physical_join(value, physical, returned=returned)
        except BaseException as error:
            self.capture_error_type = _exception_type(error)
            raise

    def metadata(self):
        return dict(schema="quantbt.reactive.python_scoring_calendar.v1", binding=self.binding.to_payload(),
            producer_pid=os.getpid(), required=True, capture_error_type=self.capture_error_type,
            native_work=None if self.snapshot is None else self.snapshot.as_dict(),
            caller_lineage_qualified=False, six_counter_complete=False)
