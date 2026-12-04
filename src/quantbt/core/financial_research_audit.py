"""Retain original financial WFO facts in the existing research artifact."""
import numpy as np
import pandas as pd

from .research_audit import ResearchAuditError


def finalize_financial_wfo_audit(artifact, result):
    score = result.score
    score.validate_snapshot()
    history = result.observation_history
    if history is None:
        raise ResearchAuditError("financial WFO original observation history is required")
    level = artifact.plan.financial_retention
    orders = result.native.order_execution
    if level == "audit" and orders is not None and not orders.reports_available:
        raise ResearchAuditError("financial WFO audit requires original native order reports")
    payload = dict(financial_id=0, financial_retention=level,
        financial_scope=artifact.plan.financial_scope,
        financial_completion=f"{level}_complete_original_native_financial_account",
        reconstructed=False, result_type=f"{type(result).__module__}.{type(result).__qualname__}",
        metric_contract=score.metric_identity, metric_identity=score.identity,
        opening_nav=score.opening_nav, final_nav=result.nav, daily_observations=score.sample_count,
        original_fill_count=score.original_fill_count, activity_status=score.activity_status,
        measurement_status=score.status.value)
    artifact._financial_payload = payload
    artifact._replace_records("financial", [payload])
    if level != "score":
        artifact._replace_records("financial_path", [dict(sample_ordinal=i,
            timestamp=pd.Timestamp(int(at), tz="UTC"), native_nav=float(nav) if np.isfinite(nav) else None,
            unit_nav=float(unit) if np.isfinite(unit) else None,
            net_return=float(ret) if np.isfinite(ret) else None,
            status=status.value, reason=reason) for i, (at, nav, unit, ret, status, reason) in enumerate(zip(
                score.end_times_ns, score.nav, score.unit_nav, score.returns,
                score.sample_status, score.sample_reasons, strict=True))])
    if level == "audit":
        # These are original immutable native buffers, not reconstructed fills
        # or inferred funding/fees allocated to daily returns.
        for name, buffers in (("financial_observations", history.buffers),
                ("financial_order_reports", {} if orders is None else {
                    key: getattr(orders, key) for key, *_ in orders.array_schema
                    if getattr(orders, key) is not None})):
            artifact._replace_records(name, [dict(buffer=key, values=values) for key, values in buffers.items()])
