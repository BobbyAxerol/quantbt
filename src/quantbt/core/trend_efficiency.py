"""Trend efficiency for a complete, ordered sequence of positive closes."""
from math import fsum


def classify_efficiency(closes, *, chop_at_or_below, efficient_at_or_above):
    changes = [abs(right - left) for left, right in zip(closes, closes[1:])]
    distance = abs(closes[-1] - closes[0])
    try:
        path = fsum(changes)
    except OverflowError:
        scale = max(changes)
        path = fsum(change / scale for change in changes)
        distance /= scale
    if path == 0:
        return "UNKNOWN", "FLAT_UNDEFINED", None
    score = min(1., distance / path)
    if score <= chop_at_or_below:
        return "CHOP_LIKE", "VALID", score
    if score >= efficient_at_or_above:
        return "EFFICIENT", "VALID", score
    return "MIXED_EFFICIENCY", "VALID", score
