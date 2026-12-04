"""Versioned native trace population, distinct from all carry/order dispatches."""

from .outcome_source import OutcomeInvalid, OutcomeUnavailable


CAPABILITY = "financial_carry_trace_rows_v1"
_ABSENT = object()


def retained_carry_trace_rows(native):
    total = getattr(native, "carry_visited", None)
    if total is None:
        raise OutcomeUnavailable("native complete carry visited count is not retained")
    if type(total) is not int or total < 0:
        raise OutcomeInvalid("exact native carry visited count required")
    rows = getattr(native, "carry_trace_rows_v1", _ABSENT)
    if rows is _ABSENT:
        # Older outputs are admitted only by the existing strict length check.
        return total
    if type(rows) is not int or not 0 <= rows <= total:
        raise OutcomeInvalid("exact native retained carry trace row count required")
    return rows
