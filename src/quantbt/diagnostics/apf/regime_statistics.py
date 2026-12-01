"""Descriptive regime moments and tails on one explicit APF cohort."""
from itertools import combinations

import numpy as np

from .dependence import metric, pearson, _tail_panels
from .errors import EvidenceError
from .models import risk_components


def _population(values, mean):
    centered = values - mean
    return centered.T @ centered / len(values)


def decompose_covariance(values, groups, weights):
    if len(values) < 2:
        return dict(status="INSUFFICIENT", reason="COMMON_SAMPLE_BELOW_TWO", observations=len(values))
    mean = values.mean(axis=0)
    within = np.zeros((values.shape[1], values.shape[1]))
    between = within.copy()
    states = {}
    for label, indices in groups.items():
        if not len(indices):
            states[label] = dict(observations=0, mass=0., mean=None, covariance=None)
            continue
        sample = values[indices]
        center = sample.mean(axis=0)
        covariance = _population(sample, center)
        mass = len(sample) / len(values)
        within += mass * covariance
        between += mass * np.outer(center - mean, center - mean)
        states[label] = dict(observations=len(sample), mass=mass, mean=center.tolist(),
                             covariance=covariance.tolist())
    total = _population(values, mean)
    scale = max(float(np.max(np.abs(total))), 1e-300)
    residual = float(np.max(np.abs(total - within - between)))
    if not np.isfinite(total).all() or not residual <= 1e-12 * scale:
        raise EvidenceError("common population covariance does not reconcile")
    components = {name: risk_components(matrix, weights)
                  for name, matrix in (("total", total), ("within", within), ("between", between))}
    vol = components["total"]["volatility"]
    return dict(status="VALID", observations=len(values), estimator="COMMON_ARITHMETIC_POPULATION_DDOF0",
                mean=mean.tolist(), states=states, within=within.tolist(), between=between.tolist(),
                total=total.tolist(), max_absolute_reconciliation_error=residual,
                baseline_weights=weights.tolist(),
                variance_contributions={name: value["variance_components"] for name, value in components.items()},
                volatility=vol,
                contributions_to_total_volatility={
                    name: (np.asarray(value["variance_components"]) / vol).tolist() if vol else None
                    for name, value in components.items()},
                volatility_status=components["total"]["status"])


def log_dependence(rows, groups, min_pair):
    width = len(rows[0]) if rows else 0
    for label, indices in groups.items():
        valid = [int(i) for i in indices if all(row["log_net_return"] is not None for row in rows[i])]
        pairs = []
        for left, right in combinations(range(width), 2):
            a = [rows[i][left]["log_net_return"] for i in valid]
            b = [rows[i][right]["log_net_return"] for i in valid]
            pairs.append(dict(left=left, right=right, pearson=pearson(a, b, min_n=min_pair)))
        yield label, dict(common_log_observations=len(valid), log_excluded=len(indices)-len(valid), pairs=pairs)


def describe_tails(baseline, candidate, groups, recipe):
    whole = _tail_panels(baseline, candidate, recipe)
    threshold = whole["finite_quantile_coexceedance"]["threshold_left"]["value"]
    all_crisis = np.flatnonzero(baseline <= threshold) if threshold is not None else np.array([], dtype=int)
    states = {}
    for label, indices in groups.items():
        local = _tail_panels(baseline[indices], candidate[indices], recipe)
        crisis = np.intersect1d(indices, all_crisis, assume_unique=True)
        supported = len(crisis) >= recipe.min_tail_mass
        states[label] = dict(within_state_tail=local["finite_quantile_coexceedance"],
            global_baseline_stress=dict(threshold=threshold, count=len(crisis),
                candidate_mean=metric(float(candidate[crisis].mean()) if supported else None,
                                      reason=None if supported else "INSUFFICIENT_BASELINE_STRESS_SUPPORT",
                                      n=len(crisis), unit="decimal_return")))
    own = whole["own_tail"]
    a, b = own["es_left"]["value"], own["es_right"]["value"]
    return dict(by_state=states, own_tail=dict(**own, candidate_minus_baseline_es=b-a if a is not None and b is not None else None),
                global_baseline_cutoff=threshold,
                rule="FINITE_QUANTILES_LINEAR_THRESHOLDS_INCLUSIVE_TIES",
                interpretation="DESCRIPTIVE_OBSERVED_COMMON_COHORT")
