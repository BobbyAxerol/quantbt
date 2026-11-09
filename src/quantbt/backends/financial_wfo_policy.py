"""Opt-in disposition of financially valid, undefined outer OOS metrics."""
from dataclasses import replace
import math

import numpy as np

from ..metrics.financial_wfo import FinancialWfoScore, FinancialWfoStatus


OOS_POLICY_KEY = "financial_undefined_oos_policy"
OOS_PRESERVE = "preserve_undefined_v1"
OUTER_OOS_CONTEXT = "post-selection outer OOS realization"
OOS_REPORT_FIELDS = ("financial_metric_status", "financial_metric_reason",
                     "financial_undefined_oos_measurement")


def validate_oos_policy(config):
    policy = config.metadata.get(OOS_POLICY_KEY, "raise")
    if type(policy) is not str or policy not in {"raise", OOS_PRESERVE}:
        raise ValueError(f"{OOS_POLICY_KEY} must be raise or {OOS_PRESERVE}")
    if policy != "raise" and (
            config.optimization_schedule != "per_fold_causal"
            or config.optimization_mode not in {"mode_1_decay", "mode_4_is_only_robust"}
            or config.scoring_backend.lower().strip() != "endpoint"
            or config.target_mode != "event_driven" or config.optuna_trials <= 0
            or config.mode5_calibration is not None):
        raise NotImplementedError("financial undefined OOS retention requires causal financial endpoint scoring")


def preserved_oos_evidence(score, *, policy, context, fold_id):
    if policy != OOS_PRESERVE or context != OUTER_OOS_CONTEXT:
        return None
    if type(score) is not FinancialWfoScore or score.status not in {
            FinancialWfoStatus.ZERO_VARIANCE, FinancialWfoStatus.INSUFFICIENT}:
        return None
    score.validate_snapshot()
    if replace(score).identity != score.identity:
        raise ValueError("financial score identity changed")
    if (score.opening_nav is None or not math.isfinite(score.opening_nav) or score.opening_nav <= 0
            or score.bankruptcy_at_ns is not None or not score.valid.all()
            or any(s is not FinancialWfoStatus.VALID for s in score.sample_status)
            or not np.isfinite(score.nav).all() or np.any(score.nav <= 0)
            or not np.isfinite(score.unit_nav).all() or np.any(score.unit_nav <= 0)
            or not score.physical_valid.all() or not np.isfinite(score.physical_nav).all()
            or np.any(score.physical_nav <= 0)):
        return None
    if score.status is FinancialWfoStatus.INSUFFICIENT and score.sample_count >= 2:
        return None
    if score.status is FinancialWfoStatus.ZERO_VARIANCE and (
            score.reporting is None or score.reporting.metric("period.sharpe").value is not None):
        return None
    return dict(schema="financial-wfo-undefined-oos-v1", status=score.status.value,
        outcome_status="NO_VARIANCE" if score.status is FinancialWfoStatus.ZERO_VARIANCE
            else "INSUFFICIENT_SAMPLE",
        reason=score.reason, raw_sharpe=None, context=context, fold_id=fold_id,
        metric_identity=score.metric_identity, score_identity=score.identity,
        source_identity=score.source_identity, opening_at_ns=score.opening_at_ns,
        opening_nav=score.opening_nav, sample_count=score.sample_count,
        original_fill_count=score.original_fill_count,
        physical_observation_count=len(score.physical_times_ns),
        end_times_ns=score.end_times_ns.tolist(), nav=score.nav.tolist(),
        unit_nav=score.unit_nav.tolist(), returns=score.returns.tolist(),
        valid=score.valid.tolist(), sample_status=[s.value for s in score.sample_status],
        sample_reasons=list(score.sample_reasons))
