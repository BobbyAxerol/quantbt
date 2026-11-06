"""Research paths reduce through the existing MET account and tail authorities."""
import numpy as np

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.account import reduce_account
from quantbt.metrics.reporting.inputs import AccountObservations, ReturnObservations
from quantbt.mode5.statistics.tails import expected_shortfall

from .errors import EvidenceError


def path_metrics(values, intervals, currency, year_days, tail_mass):
    values = np.asarray(values,dtype=float)
    if len(values) != len(intervals) or not len(values) or not np.isfinite(values).all():
        raise EvidenceError("finite complete path and exact return intervals required")
    if any(values[:-1] <= -1):
        return dict(status="BLOCKED_NONPOSITIVE_CAPITAL_CONTINUATION",metrics={},path=[])
    times = np.array([intervals[0][0],*(b for _,b in intervals)],dtype=np.int64)
    nav = np.r_[1.,np.cumprod(1+values)]
    if not np.isfinite(nav).all():
        return dict(status="NUMERIC_OVERFLOW",metrics={},path=[])
    frequency = intervals[0][1]-intervals[0][0]
    annual = year_days*86400_000_000_000/frequency
    contract = ReportingContractV1(scope="full",unit="account_period",currency=currency,baseline_equity=1.,baseline_time_ns=int(times[0]),
        scope_end_ns=int(times[-1]),sampling="explicit_period_returns",annual_periods=annual,
        calendar_year_days=float(year_days),min_cagr_days=0.,equity_clock="recorded_event")
    coverage = ReportingCoverageV1(result_identity="apf-independent-sleeve-screen",producer="apf",
        profile="frozen_pre_return_weights",ledger="unsupported",retained_rows=0,dropped_rows=0,
        reason="return mixture is not a fill/trade/action ledger or joint account replay")
    returns = ReturnObservations(values=values,end_times_ns=times[1:],partial_mask=np.zeros(len(values),dtype=bool),
        sampling="explicit_period_returns",witness="qualified net returns, pre-return fixed rebalance weights")
    result = reduce_account(AccountObservations(times_ns=times,equity=nav,coverage=coverage,returns=returns),
        contract,retain_episodes=True)
    metrics = {m.metric_id.removeprefix("reporting."):m.to_metadata() for m in result.metrics}
    es = expected_shortfall(-values,1-tail_mass)
    metrics["period.loss_es"] = dict(value=es.value,status=es.status,reason=es.reason,unit="decimal_return",count=len(values))
    peak = np.maximum.accumulate(nav)
    return dict(status="SUPPORTED_RETURN_SCREEN",metrics=metrics,
        path=[dict(time_ns=int(t),unit_nav=float(v),drawdown=float(1-v/p)) for t,v,p in zip(times,nav,peak)],
        episodes=result.episodes.to_rows() if result.episodes is not None else [],
        financial_authority="MET_ACCOUNT_REDUCER; NOT_SHARED_ACCOUNT_EXECUTION")


def value(summary, key):
    return summary.get("metrics",{}).get(key,{}).get("value")
