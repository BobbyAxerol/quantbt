"""Descriptive compounding of selected canonical investment intervals."""

from collections import defaultdict
from math import expm1, fsum, ulp


def _growth(rows):
    values = [row["log_net_return"] for row in rows if row["log_net_return"] is not None]
    reasons = set()
    for row in rows:
        if row["log_net_return"] is None:
            reasons.update(row["reasons"])
            if row["log_reason"]:
                reasons.add(row["log_reason"])
            elif not row["reasons"]:
                reasons.add("CANONICAL_LOG_RETURN_UNAVAILABLE")
    log_growth, compounded = None, None
    if not rows:
        reasons.add("NO_CANONICAL_RETURN_PERIODS")
    elif len(values) == len(rows):
        log_growth = fsum(values)
        try:
            compounded = expm1(log_growth)
        except OverflowError:
            reasons.add("COMPOUNDED_GROWTH_OVERFLOW")
        if compounded == -1.0:
            compounded = None
            reasons.add("COMPOUNDED_GROWTH_BELOW_RESOLUTION")
    return dict(periods=len(rows), eligible_periods=len(values), log_growth=log_growth,
                compounded_growth=compounded, reasons=sorted(reasons))


def _log_reconciliation(account, states):
    total = account["log_growth"]
    components = [row["log_growth"] for row in states]
    if total is None or any(value is None for value in components):
        return dict(status="UNAVAILABLE", state_log_growth=None, residual=None, rounding_tolerance=None)
    attributed = fsum(components)
    difference = total - attributed
    tolerance = fsum(ulp(value) for value in (total, attributed, *components))
    return dict(status="RECONCILED" if abs(difference) <= tolerance else "OUTSIDE_ROUNDING_TOLERANCE",
                state_log_growth=attributed, residual=difference, rounding_tolerance=tolerance)


def selected_interval_growth(periods, marks):
    """Group only canonical within-segment intervals by their opening labels."""
    segments, boundaries = [], []
    groups, within_segment = defaultdict(list), []
    for period, opening, closing in zip(periods, marks[:-1], marks[1:], strict=True):
        segment = opening["segment_id"]
        next_segment = closing["segment_id"]
        if segment != next_segment:
            segments.append(_segment_growth(segment, within_segment, groups))
            boundaries.append(dict(start_ns=period["start_ns"], end_ns=period["end_ns"],
                                   opening_segment_id=segment, closing_segment_id=next_segment,
                                   reasons=closing["reasons"]))
            groups, within_segment = defaultdict(list), []
            continue
        groups[period["label"]].append(closing)
        within_segment.append(closing)
    segments.append(_segment_growth(marks[-1]["segment_id"], within_segment, groups))
    return dict(basis="CANONICAL_LOG_NET_RETURN", scope="DESCRIPTIVE_SELECTED_INTERVALS",
                periods=len(periods), segments=segments, capital_boundaries=boundaries)


def _segment_growth(segment, rows, groups):
    account = _growth(rows)
    states = [dict(label=label, **_growth(group)) for label, group in sorted(groups.items())]
    return dict(segment_id=segment, account=account, states=states,
                log_reconciliation=_log_reconciliation(account, states))
