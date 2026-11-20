"""Explicit reactive bar-counter mapping; not a producer or sample counter."""
from __future__ import annotations

from .reactive_scoring_calendar import UNIT
from .work_telemetry import CounterEvidence, SOURCES


def validate_scoring_unit(unit):
    if unit is not None and (type(unit) is not str or unit != UNIT):
        raise ValueError("exact supported reactive scoring unit required")


def calendar_bar_counter(calendar, revision):
    """Map a previously validated/joined calendar owner, retaining invalidity.

    A failed terminal owner can have completely captured completed visits.
    A pending/entered bar is not a completed visit. Disabled native metrics
    say nothing about metric work subsequently performed outside this owner.
    """
    reason = "SCORING_CALENDAR_OWNER_MISSING"
    if calendar is not None:
        status, receipt = calendar["calendar_status"], calendar["receipt"]
        if status == "NOT_APPLICABLE_SCALAR_METRICS_DISABLED":
            return CounterEvidence("scored_bars", "NOT_APPLICABLE", None,
                "execution_contract.not_applicable", revision, "NATIVE_SCALAR_METRICS_DISABLED")
        reason = "SCORING_CALENDAR_" + status
        if (status in {"COMPLETE", "PREFIX"} and calendar["status"] in {"COMPLETE", "FAILED"}
                and calendar["unit"] == UNIT and receipt is not None
                and receipt["finalized"] and receipt["invalid_reason"] is None
                and calendar["owner_invalid_reason"] is None):
            return CounterEvidence("scored_bars", "MEASURED", receipt["scored_bars"],
                SOURCES["scored_bars"], revision)
    return CounterEvidence("scored_bars", "UNAVAILABLE", None, "missing_producer", revision, reason)


def mapping_metadata(counters):
    scored = counters["scored_bars"]
    return dict(schema="quantbt.actual_work.reactive_ledger.v3",
        scoring_unit=UNIT, scoring_mapping="EXPLICIT_NATIVE_COMPLETED_CALENDAR_VISITS_V1",
        scored_bars=scored["value"], scoring_status=scored["status"],
        execution_counter_values_available=all(c["status"] != "UNAVAILABLE" for c in counters.values()),
        scoring_mapping_limits=dict(includes_entered_uncompleted_bars=False,
            includes_external_python_samples=False, includes_requested_or_reused_bars=False,
            metrics_disabled_is_zero_python_work=False,
            producer_or_whole_study_attestation=False))
