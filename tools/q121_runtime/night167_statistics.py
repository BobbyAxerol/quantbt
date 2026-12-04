"""N04-only matched warm-timing reduction, not a public inference default.

Intervals describe one timing cell, not economic uncertainty or simultaneous
superiority across routes. The caller owns source/economic comparability,
warmup exclusion, ordered pairing and custody of every untrimmed observation.
Missing baseline capability must be classified NOT_COMPARABLE by that caller.
"""

import numpy as np


_PAIRS = 20
_BLOCK_PAIRS = 4
_DRAWS = 16_384
_SEED = 731
_QUANTILES = (0.5, 0.95)
_LIMITS = {"p50": 1.05, "p95": 1.10, "rss": 1.10}


def _positive(values, name):
    message = f"N04_{name}_FINITE_POSITIVE_NUMBERS_REQUIRED"
    if np.ma.isMaskedArray(values):
        raise ValueError(message)
    if isinstance(values, (list, tuple)) and any(
            isinstance(value, (bool, np.bool_)) for value in values):
        raise ValueError(message)
    try:
        raw = np.asarray(values)
        if raw.dtype.kind not in "iuf":
            raise ValueError(message)
        with np.errstate(over="ignore", invalid="ignore"):
            result = raw.astype(np.float64, copy=True)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(message) from exc
    if not np.all(np.isfinite(result) & (result > 0)):
        raise ValueError(message)
    return result


def _rss_peak(values, name):
    if values is None:
        return None
    values = _positive(values, name)
    if values.shape not in ((), (_PAIRS,)):
        raise ValueError(f"N04_{name}_SCALAR_OR_20_ALIGNED_SAMPLES_REQUIRED")
    return float(np.max(values))


def _paired_block_indices():
    rng = np.random.Generator(np.random.PCG64(_SEED))
    starts = rng.integers(0, _PAIRS - _BLOCK_PAIRS + 1,
                          size=(_DRAWS, _PAIRS // _BLOCK_PAIRS))
    return (starts[:, :, None] + np.arange(_BLOCK_PAIRS)).reshape(_DRAWS, _PAIRS)


def _ratio(candidate, baseline):
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        result = np.divide(candidate, baseline)
    if not np.all(np.isfinite(result) & (result > 0)):
        raise ValueError("N04_RATIO_FINITE_POSITIVE_REPRESENTATION_REQUIRED")
    return result


def matched_summary(baseline_seconds, candidate_seconds, *, baseline_rss=None,
                    candidate_rss=None, work_qualified=False):
    """Reduce exactly 20 ordered, aligned, finite positive warm timing pairs.

    Ratios are candidate arm quantiles divided by baseline arm quantiles, not
    quantiles of individual pair ratios. Five independently selected overlapping
    four-pair blocks form each draw; starts are uniform on 0..16, never wrapped.
    Both arms and both metrics share all 16,384 draws from local PCG64 seed 731.
    All quantiles use linear interpolation; intervals are two-sided per-cell 95%.
    Nothing is sorted before block selection, trimmed, retried or padded.

    RSS accepts a positive observed maximum per arm or 20 aligned positive
    observations in the same units, reduced to each arm's maximum. Its ratio is
    descriptive, without an RSS confidence interval. Missing either arm is None,
    never zero. Missing work/counter qualification (False or None) or RSS makes
    the overall gate INCONCLUSIVE even if timing alone has a supported verdict.
    The caller may assert work_qualified only with complete same-work counters.

    PASS requires both timing point estimates and interval upper bounds at or
    below their limits, plus RSS <=1.10. A timing lower bound above its limit or
    RSS >1.10 supports REGRESSION; other timing uncertainty stays INCONCLUSIVE.
    Invalid samples raise ValueError, not a reduced-sample or zero-cost result.
    """
    baseline = _positive(baseline_seconds, "BASELINE_SECONDS")
    candidate = _positive(candidate_seconds, "CANDIDATE_SECONDS")
    if baseline.shape != (_PAIRS,) or candidate.shape != (_PAIRS,):
        raise ValueError("N04_EXACTLY_20_ALIGNED_UNTRIMMED_TIMING_PAIRS_REQUIRED")
    if work_qualified is not None and not isinstance(work_qualified, (bool, np.bool_)):
        raise ValueError("N04_WORK_QUALIFICATION_MUST_BE_BOOLEAN_OR_NONE")
    work_qualified = bool(work_qualified)
    baseline_peak = _rss_peak(baseline_rss, "BASELINE_RSS")
    candidate_peak = _rss_peak(candidate_rss, "CANDIDATE_RSS")
    rss_ratio = (None if baseline_peak is None or candidate_peak is None
                 else float(_ratio(candidate_peak, baseline_peak)))

    baseline_points = np.quantile(baseline, _QUANTILES, method="linear")
    candidate_points = np.quantile(candidate, _QUANTILES, method="linear")
    points = _ratio(candidate_points, baseline_points)
    indices = _paired_block_indices()
    baseline_draws = np.quantile(baseline[indices], _QUANTILES, axis=1, method="linear")
    candidate_draws = np.quantile(candidate[indices], _QUANTILES, axis=1, method="linear")
    draw_ratios = _ratio(candidate_draws, baseline_draws)
    bounds = np.quantile(draw_ratios, (0.025, 0.975), axis=1, method="linear")
    names = ("p50", "p95")
    ratios = {name: float(points[i]) for i, name in enumerate(names)}
    intervals = {name: bounds[:, i].tolist() for i, name in enumerate(names)}
    if any(intervals[name][0] > _LIMITS[name] for name in names):
        latency_gate = "REGRESSION"
    elif all(ratios[name] <= _LIMITS[name] and intervals[name][1] <= _LIMITS[name]
             for name in names):
        latency_gate = "PASS"
    else:
        latency_gate = "INCONCLUSIVE"

    reasons = []
    if not work_qualified:
        reasons.append("WORK_COUNTER_SUPPORT_MISSING")
    if rss_ratio is None:
        reasons.append("RSS_SUPPORT_MISSING")
    if reasons:
        gate = "INCONCLUSIVE"
    elif rss_ratio > _LIMITS["rss"] or latency_gate == "REGRESSION":
        gate = "REGRESSION"
    else:
        gate = latency_gate
    if latency_gate == "INCONCLUSIVE":
        reasons.append("TIMING_UNCERTAINTY")

    return {
        "scope": "N04_WARM_TIMING_ONLY_PER_CELL_NOT_ECONOMIC_OR_FAMILY",
        "sample_pairs": _PAIRS,
        "block_pairs": _BLOCK_PAIRS,
        "bootstrap_draws": _DRAWS,
        "seed": _SEED,
        "rng": "PCG64",
        "resampling": "paired_nonwrapping_moving_blocks",
        "confidence": 0.95,
        "quantile_method": "linear",
        "baseline_seconds": {name: float(baseline_points[i]) for i, name in enumerate(names)},
        "candidate_seconds": {name: float(candidate_points[i]) for i, name in enumerate(names)},
        "ratios": dict(ratios, rss=rss_ratio),
        "ratio_intervals": intervals,
        "rss": {"baseline_max": baseline_peak, "candidate_max": candidate_peak,
                "statistic": "observed_maximum_no_ci"},
        "limits": dict(_LIMITS),
        "work_qualified": work_qualified,
        "latency_gate": latency_gate,
        "gate": gate,
        "reasons": reasons,
    }
