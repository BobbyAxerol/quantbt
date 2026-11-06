"""Small train-only research comparators, not an execution or universal solver."""
from dataclasses import asdict
import numpy as np

from quantbt.mode5.dossier.records import Record

from .contracts import RunKey
from .errors import EvidenceError
from .research_inputs import aligned, series_map, training_keys


def covariance(values, shrinkage):
    x = np.asarray(values,dtype=float)
    if not np.isfinite(shrinkage) or not 0 <= shrinkage <= 1:
        raise EvidenceError("explicit shrinkage fraction in [0,1] required")
    if x.ndim != 2 or len(x) < 2 or not x.shape[1] or not np.isfinite(x).all():
        raise EvidenceError("finite complete joint simple-return sample required")
    centered = x-x.mean(axis=0)
    sample = centered.T@centered/(len(x)-1)
    matrix = (1-shrinkage)*sample+shrinkage*np.diag(np.diag(sample))
    eigen = np.linalg.eigvalsh(matrix)
    if eigen.min() < -1e-12*max(float(np.max(np.abs(matrix))),1e-300):
        raise EvidenceError("non-PSD optimizer matrix; pairwise heatmaps are not joint covariance")
    positive = eigen[eigen>0]
    return dict(matrix=matrix.tolist(),eigenvalues=eigen.tolist(),observations=len(x),
        estimator="sample_ddof1_shrink_diagonal_v1",shrinkage=shrinkage,
        condition=float(eigen.max()/positive.min()) if len(positive) and len(positive)==len(eigen) else None,
        status="PSD" if len(positive)==len(eigen) else "PSD_SINGULAR_NO_INVERSE_CLAIM")


def risk_components(matrix, weights):
    c, w = np.asarray(matrix,dtype=float),np.asarray(weights,dtype=float)
    if w.ndim != 1 or not len(w) or c.shape != (len(w),len(w)) or not np.isfinite(c).all() or not np.isfinite(w).all() or not np.allclose(c,c.T):
        raise EvidenceError("symmetric finite covariance and aligned risk weights required")
    if np.linalg.eigvalsh(c).min() < -1e-12*max(float(np.max(np.abs(c))),1e-300):
        raise EvidenceError("PSD covariance required")
    components = w*(c@w)
    variance = float(components.sum())
    if variance <= 0:
        return dict(status="UNDEFINED_ZERO_VARIANCE",variance=variance,variance_components=components.tolist(),
            volatility=None,volatility_components=None)
    vol = float(np.sqrt(variance))
    return dict(status="VALID",variance=variance,variance_components=components.tolist(),volatility=vol,
        volatility_components=(components/vol).tolist(),sum_variance=float(components.sum()),
        negative_components="RETAINED_HEDGE_CONTRIBUTIONS_NOT_CLIPPED",drawdown_attribution="NONADDITIVE_NO_EULER_CLAIM")


def _weights(values, recipe):
    n = values.shape[1]
    if recipe.allocator == "equal_weight":
        scores = np.ones(n)
    else:
        vol = np.std(values,axis=0,ddof=1)
        scores = np.divide(1.,vol,out=np.zeros(n),where=vol>0)
    raw = scores/scores.sum() if scores.sum()>0 else np.zeros(n)
    weights = np.minimum(raw,recipe.max_weight)
    return dict(weights=weights.tolist(),cash_weight=float(1-weights.sum()),
        policy=recipe.allocator,cap=recipe.max_weight,
        status="FROZEN_RESEARCH_COMPARATOR_NOT_OPTIMUM",constraint_policy="LONG_ONLY_CAP_EXCESS_TO_CASH_NO_REOPTIMIZATION")


def fit_research(training, evaluation, keys, recipe):
    current = series_map(evaluation)
    selected = training_keys(training,current,keys,recipe.evaluation_start_ns)
    start = max(series_map(training)[key]["manifest"]["clock"]["start_ns"] for key in selected)
    end = recipe.evaluation_start_ns
    panel = aligned(training,selected,start,end)
    if not panel["complete"] or len(panel["values"]) < recipe.min_pair:
        return Record.of(dict(schema="quantbt.apf_fit.v1",status="INSUFFICIENT_TRAIN_SUPPORT",
            snapshot_id=training.record.data["snapshot_id"],weights=None,covariance=None))
    x = panel["values"]
    return Record.of(dict(schema="quantbt.apf_fit.v1",status="FITTED_TRAIN_ONLY",
        snapshot_id=panel["snapshot_id"],fit_available_at_ns=training.record.data["plan"]["asof_ns"],
        interval=[start,end],intervals=panel["intervals"],run_keys=[asdict(k) for k in keys],
        train_run_keys=[asdict(k) for k in selected],recipe_id=recipe.identity,
        covariance=covariance(x,recipe.shrinkage),weights=_weights(x,recipe),
        observations=len(x),selection="NO_EVALUATION_OUTCOMES_CONSUMED"))


def replication(training, evaluation, candidate, references, recipe):
    if not references:
        return dict(status="UNAVAILABLE",reason="EXPLICIT_FACTOR_OR_INCUMBENT_ROSTER_REQUIRED")
    keys = (*references,candidate)
    selected = training_keys(training,series_map(evaluation),keys,recipe.evaluation_start_ns)
    start = max(series_map(training)[k]["manifest"]["clock"]["start_ns"] for k in selected)
    train = aligned(training,selected,start,recipe.evaluation_start_ns)
    test = aligned(evaluation,keys,recipe.evaluation_start_ns,recipe.evaluation_end_ns)
    if not train["complete"] or not test["complete"] or len(train["values"]) < max(recipe.min_pair,2*len(keys)):
        return dict(status="INSUFFICIENT",reason="COMPLETE_CHRONOLOGICAL_TRAIN_TEST_REQUIRED")
    x,y = train["values"][:,:-1],train["values"][:,-1]
    design = np.column_stack((np.ones(len(x)),x))
    coef,_,rank,_ = np.linalg.lstsq(design,y,rcond=None)
    xt,yt = test["values"][:,:-1],test["values"][:,-1]
    predicted = coef[0]+xt@coef[1:]
    denominator = float(np.sum((yt-y.mean())**2))
    signed = coef[1:]
    projected = np.minimum(np.maximum(signed,0.),recipe.max_weight)
    if projected.sum()>1:
        projected /= projected.sum()
    halves = []
    for part in np.array_split(train["values"],2):
        halves.append(np.linalg.lstsq(np.column_stack((np.ones(len(part)),part[:,:-1])),part[:,-1],rcond=None)[0].tolist())
    return dict(status="TRAIN_FITTED_DESCRIPTIVE_NOT_ALPHA_EDGE",train_snapshot=train["snapshot_id"],
        fit_available_at_ns=training.record.data["plan"]["asof_ns"],coefficients=coef.tolist(),rank=int(rank),
        oos_r2_train_mean_baseline=1-float(np.sum((yt-predicted)**2))/denominator if denominator>0 else None,
        residual=(yt-predicted).tolist(),coefficient_train_half_stability=halves,
        statistical_span="SIGNED_OLS_NO_EXECUTABILITY_CLAIM",
        feasible_projection=dict(weights=projected.tolist(),cash_weight=float(1-projected.sum()),
            residual=(yt-xt@projected).tolist(),status="LONG_ONLY_CAPPED_PROJECTION_NOT_CONSTRAINED_OPTIMUM"),
        uncertainty="NO_IID_COEFFICIENT_CI_CLAIM; OUTCOME_CI_CONDITIONAL_ON_FIT_ONLY",
        intercept="NOT_CAUSAL_ALPHA_OR_PROFITABILITY_CERTIFICATE")
