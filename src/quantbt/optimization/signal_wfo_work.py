"""Detached signal-WFO batch observations in original FullSession work units."""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from .target_wfo_work import (
    ExpectedTargetWfoWork, MAX_ROWS, PROBE_SCHEMA, TargetWfoWorkSnapshot,
)

SCHEMA = "quantbt.signal_wfo.actual_work_capture.v1"
SCORING_UNIT = "full_session_metric_calendar_steps_including_opening_v1"


@dataclass(frozen=True, slots=True)
class ExpectedSignalWfoWork(ExpectedTargetWfoWork):
    LABEL: ClassVar[str] = "signal-WFO"
    ROUTES: ClassVar[frozenset[str]] = frozenset({"GENERIC_EXECUTION"})


@dataclass(frozen=True, slots=True)
class SignalWfoWorkSnapshot(TargetWfoWorkSnapshot):
    SCHEMA: ClassVar[str] = SCHEMA
    SCORING_UNIT: ClassVar[str] = SCORING_UNIT
    EXPECTED_TYPE: ClassVar[type[ExpectedTargetWfoWork]] = ExpectedSignalWfoWork
    NONEXECUTION: ClassVar[frozenset[str]] = TargetWfoWorkSnapshot.NONEXECUTION | {"BUDGET_EXCEEDED"}
    LABEL: ClassVar[str] = "signal-WFO"


__all__ = ["ExpectedSignalWfoWork", "SignalWfoWorkSnapshot", "MAX_ROWS", "PROBE_SCHEMA",
           "SCHEMA", "SCORING_UNIT"]
