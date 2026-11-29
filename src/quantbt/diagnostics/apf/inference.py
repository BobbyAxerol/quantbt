"""Paired contiguous-block outcome uncertainty with an explicit attempt family."""
import numpy as np
from hashlib import sha256

from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.mode5.statistics.tails import expected_shortfall
from .errors import ResourceLimit


def paired_indices(n, recipe):
    if n*recipe.draws > 8_388_608:
        raise ResourceLimit("bootstrap index budget exceeds 64MiB; narrow the declared request")
    rng = np.random.default_rng(recipe.seed)
    block_size = recipe.block_size
    full_blocks, remainder = divmod(n, block_size)
    starts = rng.integers(0, n - block_size + 1, size=(recipe.draws, full_blocks + bool(remainder)))
    indices = np.empty((recipe.draws, n), dtype=starts.dtype)
    offsets = np.arange(block_size)
    full_length = full_blocks * block_size
    full = indices[:, :full_length].reshape(recipe.draws, full_blocks, block_size)
    np.add(starts[:, :full_blocks, None], offsets, out=full)
    if remainder:
        # Materialize only the needed prefix of the last block.
        np.add(starts[:, -1, None], offsets[:remainder], out=indices[:, full_length:])
    return indices


def _risk(values, tail_mass):
    if np.any(values[:-1] <= -1):
        return None
    nav = np.r_[1.,np.cumprod(1+values)]
    if not np.isfinite(nav).all():
        return None
    return (scan_ordered_mark_depth(np.arange(len(nav),dtype=np.int64),nav),
        expected_shortfall(-values,1-tail_mass).value)


def contrast_intervals(left, right, recipe, *, family_size, work_cache=None):
    a,b = np.asarray(left,dtype=float),np.asarray(right,dtype=float)
    n = len(a)
    base = dict(status="INSUFFICIENT",observations=n,temporal_blocks=n//recipe.block_size,
        family_size=family_size,draws=recipe.draws,seed=recipe.seed,block_size=recipe.block_size,
        scope="FROZEN_OUTCOME_CONDITIONAL_ON_FIT_NOT_LEARNING_PROCEDURE_UNCERTAINTY",
        method="paired_nonwrapping_moving_blocks_bonferroni_linear_quantiles_v1",
        intervals=None,reason="COMPLETE_SAMPLE_AND_REGISTERED_BLOCK_SUPPORT_REQUIRED")
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        return base | dict(status="INVALID",reason="ALIGNED_FINITE_PAIRED_PATHS_REQUIRED")
    if n < recipe.min_pair or n//recipe.block_size < recipe.min_blocks or n*recipe.tail_mass < recipe.min_tail_mass:
        return base
    alpha = (1-recipe.confidence)/(2*family_size)
    if recipe.draws*alpha < 1:
        return base | dict(reason="MONTE_CARLO_TAIL_RESOLUTION_INSUFFICIENT",expected_tail_draws=recipe.draws*alpha)
    cache = {} if work_cache is None else work_cache
    index_key = ("indices",n,recipe.identity)
    if index_key not in cache:
        cache[index_key] = paired_indices(n,recipe)
    indices = cache[index_key]
    def risks(values):
        key = ("risk",n,recipe.identity,sha256(values.tobytes()).hexdigest())
        if key not in cache:
            cache[key] = [_risk(values[row],recipe.tail_mass) for row in indices]
        return cache[key]
    left_risk,right_risk = risks(a),risks(b)
    samples = []
    invalid = 0
    for row,rx,ry in zip(indices,left_risk,right_risk):
        x,y = a[row],b[row]
        if rx is None or ry is None or rx[1] is None or ry[1] is None:
            invalid += 1
        else:
            samples.append((float(np.mean(x-y)),rx[0]-ry[0],rx[1]-ry[1]))
    if invalid:
        return base | dict(status="UNAVAILABLE",reason="INVALID_DRAWS_RETAINED_NOT_SURVIVOR_CONDITIONED",invalid_draws=invalid)
    bounds = np.quantile(samples,[alpha,1-alpha],axis=0,method="linear")
    return base | dict(status="VALID",reason=None,intervals={k:bounds[:,i].tolist()
        for i,k in enumerate(("mean_return","max_drawdown","loss_es"))},
        expected_tail_draws=recipe.draws*alpha,family_confidence=recipe.confidence,
        independent_column_resampling=False)


def decision(intervals, mandate):
    if intervals["status"] != "VALID":
        return dict(status="INCONCLUSIVE",reason=intervals["reason"])
    limits = intervals["intervals"]
    gain = limits["mean_return"]
    if gain[0] > mandate.materiality and limits["max_drawdown"][1] <= mandate.dd_noninferiority and limits["loss_es"][1] <= mandate.es_noninferiority:
        return dict(status="MATERIAL_GAIN_WITHIN_SCREEN_SCOPE",reason="PRIMARY_AND_RISK_NONINFERIORITY_BOUNDS_PASS")
    if gain[1] < -mandate.materiality:
        return dict(status="DETRIMENTAL_UNDER_TESTED_POLICY",reason="PRIMARY_INTERVAL_BELOW_NEGATIVE_MATERIALITY")
    if -mandate.materiality <= gain[0] <= gain[1] <= mandate.materiality:
        return dict(status="NO_MATERIAL_GAIN_WITHIN_SCOPE",reason="INTERVAL_WITHIN_REGISTERED_EQUIVALENCE_BAND")
    return dict(status="INCONCLUSIVE",reason="PRIMARY_OR_RISK_BOUNDS_DO_NOT_ESTABLISH_MATERIALITY")
