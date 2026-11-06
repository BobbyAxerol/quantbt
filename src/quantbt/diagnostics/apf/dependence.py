"""Descriptive dependence on already aligned arrays, never account economics.

Rows are neither dropped nor imputed. Nonfinite observations invalidate the
affected statistic, preserving clock positions for registered lags/windows.
The left series is the baseline; supplied logs are a distinct input view.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from quantbt.mode5.statistics.tails import expected_shortfall

from .errors import EvidenceError

if TYPE_CHECKING:
    from .recipes import APFRecipe

__all__ = ["metric", "pearson", "spearman", "mutual_information", "pair_diagnostics"]


def metric(value=None, reason=None, n=0, unit="ratio"):
    """Return a JSON-safe scalar; a reason always suppresses the value.

    Status is VALID or UNDEFINED here. Estimator gates additionally distinguish
    INVALID inputs, INSUFFICIENT support and UNAVAILABLE evidence/estimators.
    ``n`` counts supplied observations, not independent temporal episodes.
    """
    if type(n) is not int or n < 0:
        raise EvidenceError("nonnegative integer metric count required")
    if type(unit) is not str or not unit:
        raise EvidenceError("explicit metric unit required")
    if reason is not None and (type(reason) is not str or not reason):
        raise EvidenceError("nonempty metric reason required")
    if reason is None:
        if value is None:
            reason = "VALUE_UNAVAILABLE"
        else:
            try:
                value = float(value)
            except OverflowError:
                reason = "NONFINITE_RESULT"
            except (TypeError, ValueError):
                reason = "NONNUMERIC_RESULT"
            else:
                if not math.isfinite(value):
                    reason = "NONFINITE_RESULT"
    return dict(value=None if reason else value, reason=reason, n=n, unit=unit,
                status="UNDEFINED" if reason else "VALID")


def _missing(reason, n=0, unit="ratio", status="UNDEFINED"):
    result = metric(reason=reason, n=n, unit=unit)
    result["status"] = status
    return result


def _pair(x, y):
    try:
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    except (TypeError, ValueError, OverflowError) as exc:
        raise EvidenceError("numeric one-dimensional paired arrays required") from exc
    if x.ndim != 1 or y.ndim != 1 or x.shape != y.shape:
        raise EvidenceError("equal-length one-dimensional paired arrays required")
    return x, y


def _gate(x, y, min_n, unit="ratio"):
    if type(min_n) is not int or min_n < 2:
        raise EvidenceError("minimum pair support must be an integer at least two")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        return _missing("NONFINITE_OBSERVATIONS_NO_ROW_DROPPING", len(x), unit, "INVALID")
    if len(x) < min_n:
        return _missing("BELOW_MIN_PAIR", len(x), unit, "INSUFFICIENT")
    return None


def _centered_unit(x):
    scale = float(np.max(np.abs(x)))
    if scale == 0 or np.all(x == x[0]):
        return None
    centered = x / scale - float(x[0]) / scale
    centered = centered - centered.mean()
    norm = float(np.linalg.norm(centered))
    return centered / norm if norm > 0 else None


def pearson(x, y, min_n=16):
    """Signed Pearson correlation; constants are undefined, not zero."""
    x, y = _pair(x, y)
    blocked = _gate(x, y, min_n)
    if blocked is not None:
        return blocked
    left, right = _centered_unit(x), _centered_unit(y)
    if left is None or right is None:
        return _missing("CONSTANT_SERIES", len(x))
    value = float(np.dot(left, right))
    return metric(float(np.clip(value, -1., 1.)), n=len(x))


def _ranks(x):
    _, inverse, counts = np.unique(x, return_inverse=True, return_counts=True)
    average_ranks = np.cumsum(counts) - (counts - 1) / 2.
    return average_ranks[inverse]


def spearman(x, y, min_n=16):
    """Pearson correlation of one-based, average-tied ranks."""
    x, y = _pair(x, y)
    blocked = _gate(x, y, min_n)
    if blocked is not None:
        return blocked
    return pearson(_ranks(x), _ranks(y), min_n)


def _plugin_mi(left, right, n, *, estimator, bins=()):
    _, left = np.unique(left, return_inverse=True)
    _, right = np.unique(right, return_inverse=True)
    counts = np.zeros((int(left.max()) + 1, int(right.max()) + 1), dtype=float)
    np.add.at(counts, (left, right), 1.)
    i, j = np.nonzero(counts)
    joint = counts[i, j]
    ratios = (joint / counts.sum(axis=1)[i]) * (n / counts.sum(axis=0)[j])
    value = float(np.sum((joint / n) * np.log(ratios)))
    result = metric(max(0., value) if math.isfinite(value) else value, n=n, unit="nats")
    result.update(estimator=estimator, log_base="e", bins=list(bins),
                  states_left=counts.shape[0], states_right=counts.shape[1])
    return result


def mutual_information(x, y, recipe: APFRecipe):
    """Exact empirical discrete plug-in MI in nats, with no bias correction.

    With no bins, unique values must fit the recipe's state bound. Explicit
    edges take precedence and apply to both axes: [a,b), with the last interval
    closed at its right edge. Out-of-range values invalidate the estimator;
    they are never clipped, discarded or assigned inferred overflow bins.
    Constant discrete variables have mathematically valid MI zero, unlike rho.
    """
    x, y = _pair(x, y)
    blocked = _gate(x, y, recipe.min_pair, "nats")
    if blocked is not None:
        return blocked
    if recipe.mi_bins:
        edges = np.asarray(recipe.mi_bins, dtype=float)
        if np.any(x < edges[0]) or np.any(x > edges[-1]) or np.any(y < edges[0]) or np.any(y > edges[-1]):
            return _missing("OUTSIDE_FIXED_MI_BINS", len(x), "nats", "UNAVAILABLE")
        last = len(edges) - 2
        left = np.minimum(np.searchsorted(edges, x, side="right") - 1, last)
        right = np.minimum(np.searchsorted(edges, y, side="right") - 1, last)
        return _plugin_mi(left, right, len(x), estimator="fixed_bin_plugin", bins=recipe.mi_bins)
    if max(len(np.unique(x)), len(np.unique(y))) > recipe.max_discrete_states:
        return _missing("FIXED_MI_BINS_REQUIRED", len(x), "nats", "UNAVAILABLE")
    return _plugin_mi(x, y, len(x), estimator="exact_discrete_plugin")


def _return_panel(x, y, min_n, logs):
    log_metric = (_missing("LOG_INPUTS_REQUIRED", status="UNAVAILABLE") if logs is None
                  else pearson(*logs, min_n=min_n))
    return dict(pearson_simple=pearson(x, y, min_n), pearson_log=log_metric,
                spearman=spearman(x, y, min_n))


def _mean(values, minimum):
    n = len(values)
    if n < minimum:
        return _missing("BELOW_CONDITIONAL_SUPPORT", n, "decimal_return", "INSUFFICIENT")
    scale = float(np.max(np.abs(values)))
    value = float(np.mean(values / scale)) * scale if scale else 0.
    return metric(value, n=n, unit="decimal_return")


def _frequency(hits, n, minimum):
    if n < minimum:
        return _missing("BELOW_CONDITIONAL_SUPPORT", n, status="INSUFFICIENT")
    return metric(hits / n, n=n)


def _tail_panels(x, y, recipe):
    n = len(x)
    blocked = _gate(x, y, recipe.min_pair)
    if blocked is not None:
        finite = blocked["status"] != "INVALID"
        baseline_n = int((x < 0).sum()) if finite else None
        joint_n = int(((x < 0) & (y < 0)).sum()) if finite else None

        def missing(unit="ratio", count=None):
            return _missing(blocked["reason"], n if count is None else count, unit, blocked["status"])

        return dict(
            baseline_loss=dict(condition="left < 0", n=baseline_n,
                               mean_left=missing("decimal_return", baseline_n),
                               mean_right=missing("decimal_return", baseline_n),
                               pearson=missing(count=baseline_n),
                               right_loss_probability=missing(count=baseline_n)),
            own_tail=dict(tail_mass=recipe.tail_mass, effective_tail_n=n * recipe.tail_mass,
                          definition="canonical_upper_loss_mass_es_on_negated_returns",
                          es_left=missing("decimal_return"), es_right=missing("decimal_return")),
            co_loss=dict(condition="left < 0 AND right < 0", n=joint_n, frequency=missing(),
                         severity_left=missing("decimal_return", joint_n),
                         severity_right=missing("decimal_return", joint_n)),
            finite_quantile_coexceedance=dict(tail_mass=recipe.tail_mass, quantile_method="linear",
                definition="P(right <= Q_right(q) | left <= Q_left(q)); finite sample, not asymptotic",
                left_n=None, right_n=None, joint_n=None, threshold_left=missing("decimal_return"),
                threshold_right=missing("decimal_return"), probability=missing()))

    baseline = x < 0
    joint_loss = baseline & (y < 0)
    baseline_n, joint_n = int(baseline.sum()), int(joint_loss.sum())
    support = recipe.min_tail_mass
    baseline_loss = dict(condition="left < 0", n=baseline_n,
        mean_left=_mean(x[baseline], support), mean_right=_mean(y[baseline], support),
        pearson=pearson(x[baseline], y[baseline], recipe.min_pair),
        right_loss_probability=_frequency(joint_n, baseline_n, support))
    co_loss = dict(condition="left < 0 AND right < 0", n=joint_n,
        frequency=_frequency(joint_n, n, recipe.min_pair),
        severity_left=_mean(-x[joint_loss], support), severity_right=_mean(-y[joint_loss], support))

    effective = n * recipe.tail_mass
    own_tail = dict(tail_mass=recipe.tail_mass, effective_tail_n=effective,
                    definition="canonical_upper_loss_mass_es_on_negated_returns")
    for name, values in (("es_left", x), ("es_right", y)):
        if effective < support:
            own_tail[name] = _missing("BELOW_MIN_TAIL_MASS", n, "decimal_return", "INSUFFICIENT")
        else:
            es = expected_shortfall(-values, 1 - recipe.tail_mass, unit="decimal_return")
            own_tail[name] = metric(es.value, es.reason, n, es.unit)
            own_tail[name]["status"] = es.status
            own_tail[name]["components"] = dict(es.components)

    with np.errstate(over="ignore", invalid="ignore"):
        qx = float(np.quantile(x, recipe.tail_mass, method="linear"))
        qy = float(np.quantile(y, recipe.tail_mass, method="linear"))
    coexceedance = dict(tail_mass=recipe.tail_mass, quantile_method="linear",
        definition="P(right <= Q_right(q) | left <= Q_left(q)); finite sample, not asymptotic",
        threshold_left=metric(qx, n=n, unit="decimal_return"),
        threshold_right=metric(qy, n=n, unit="decimal_return"))
    if not math.isfinite(qx) or not math.isfinite(qy):
        coexceedance.update(left_n=None, right_n=None, joint_n=None,
            probability=_missing("NONFINITE_QUANTILE", n, status="INVALID"))
    else:
        left_tail, right_tail = x <= qx, y <= qy
        left_n, right_n = int(left_tail.sum()), int(right_tail.sum())
        both_n = int((left_tail & right_tail).sum())
        if effective < support:
            probability = _missing("BELOW_MIN_TAIL_MASS", left_n, status="INSUFFICIENT")
        else:
            probability = _frequency(both_n, left_n, support)
        coexceedance.update(left_n=left_n, right_n=right_n, joint_n=both_n, probability=probability)
    return dict(baseline_loss=baseline_loss, own_tail=own_tail, co_loss=co_loss,
                finite_quantile_coexceedance=coexceedance)


def _activity(x, y, recipe, logs, active_left, active_right):
    condition = "left_active AND right_active"
    if active_left is None or active_right is None:
        result = {}
        for name in ("pearson_simple", "pearson_log", "spearman", "mutual_information",
                     "activity_mi", "overlap", "joint_frequency"):
            unit = "nats" if name in {"mutual_information", "activity_mi"} else "ratio"
            result[name] = _missing("ACTIVITY_FLAGS_REQUIRED", unit=unit, status="UNAVAILABLE")
        return dict(result, status="UNAVAILABLE", reason="ACTIVITY_FLAGS_REQUIRED", condition=condition,
                    n=0, left_active_n=None, right_active_n=None, either_active_n=None)
    left, right = np.asarray(active_left), np.asarray(active_right)
    if left.dtype.kind != "b" or right.dtype.kind != "b" or left.shape != x.shape or right.shape != y.shape:
        raise EvidenceError("aligned boolean activity arrays required; no activity inferred from returns")
    both, either = left & right, left | right
    n, union = int(both.sum()), int(either.sum())
    subset_logs = None if logs is None else (logs[0][both], logs[1][both])
    result = _return_panel(x[both], y[both], recipe.min_pair, subset_logs)
    flag_gate = _gate(left, right, recipe.min_pair, "nats")
    activity_mi = (flag_gate if flag_gate is not None else
                   _plugin_mi(left, right, len(x), estimator="exact_discrete_activity_plugin"))
    result.update(status="AVAILABLE", reason=None, condition=condition, n=n,
        left_active_n=int(left.sum()), right_active_n=int(right.sum()), either_active_n=union,
        mutual_information=mutual_information(x[both], y[both], recipe), activity_mi=activity_mi,
        overlap=_frequency(n, union, 1), joint_frequency=_frequency(n, len(x), 1))
    return result


def pair_diagnostics(x, y, recipe: APFRecipe, *, log_left=None, log_right=None,
                     active_left=None, active_right=None):
    """Return separate unconditional, lag, rolling, downside and active panels.

    Positive lag k compares x[:-k] with y[k:]; negative k compares x[-k:]
    with y[:k]. Every registered lag is returned, with no best-lag selection.
    Rolling windows use original row positions and [start, stop) boundaries;
    only complete windows are emitted. Activity means BOTH supplied flags.
    Missing log/activity inputs do not block unconditional simple returns.
    Counts are observations, never inferred independent episodes or certainty.
    """
    x, y = _pair(x, y)
    n = len(x)
    logs = None
    if log_left is not None and log_right is not None:
        logs = _pair(log_left, log_right)
        if len(logs[0]) != n:
            raise EvidenceError("log views must retain the same aligned row positions")
    unconditional = _return_panel(x, y, recipe.min_pair, logs)
    unconditional["mutual_information"] = mutual_information(x, y, recipe)
    lags = []
    for lag in recipe.lags:
        if abs(lag) >= n:
            left, right = slice(0, 0), slice(0, 0)
        elif lag > 0:
            left, right = slice(None, -lag), slice(lag, None)
        elif lag < 0:
            left, right = slice(-lag, None), slice(None, lag)
        else:
            left = right = slice(None)
        lag_logs = None if logs is None else (logs[0][left], logs[1][right])
        lags.append(dict(lag=lag, n=len(x[left]),
                         **_return_panel(x[left], y[right], recipe.min_pair, lag_logs)))
    windows = []
    width = recipe.rolling_window
    for stop in range(width, n + 1):
        start = stop - width
        window_logs = None if logs is None else (logs[0][start:stop], logs[1][start:stop])
        windows.append(dict(start=start, stop=stop, n=width,
            **_return_panel(x[start:stop], y[start:stop], recipe.min_pair, window_logs)))
    return dict(scope="DESCRIPTIVE", inference="NO_UNCERTAINTY_ESTIMATE", baseline="left", n=n,
        finite_pair_n=int((np.isfinite(x) & np.isfinite(y)).sum()), unconditional=unconditional,
        lag_definition="positive k: left[:-k] versus right[k:]", lags=lags,
        rolling=dict(window=width, status="AVAILABLE" if windows else "INSUFFICIENT",
                     reason=None if windows else "BELOW_ROLLING_WINDOW", windows=windows),
        active_only=_activity(x, y, recipe, logs, active_left, active_right),
        **_tail_panels(x, y, recipe))
