"""Exact, reporting-only unitization over already valued account observations.

This is not a ledger or fill replay. Physical equity and external flows must
come from their declared financial authority; no price, PnL or flow is inferred.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import math


@dataclass(frozen=True)
class FlowAwareReportingContractV1:
    reporting_currency: str
    risk_numeraire: str
    year_days: int = 365
    version: str = "net_mtm_twr_v1"
    flow_policy: str = "exact_boundary_valuations_only"
    insolvency: str = "retain_loss_require_explicit_recapitalization_segment"

    def __post_init__(self):
        if any(type(x) is not str or not x.strip() for x in (self.reporting_currency, self.risk_numeraire)):
            raise ValueError("explicit reporting and risk numeraires required")
        if type(self.year_days) is not int or self.year_days <= 0:
            raise ValueError("positive explicit annualization days required")
        if (self.version, self.flow_policy, self.insolvency) != ("net_mtm_twr_v1",
                "exact_boundary_valuations_only", "retain_loss_require_explicit_recapitalization_segment"):
            raise ValueError("unsupported flow-aware reporting contract")

    @property
    def identity(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class UnitInterval:
    units: float
    unit_nav: float
    simple_return: float
    log_return: float | None
    log_reason: str | None


def exact_interval(units, opening_unit_nav, closing_equity, boundaries):
    """Boundaries are ordered (pre-flow NAV, post-flow NAV, external amount).

All amounts use the same reporting currency at the boundary. Same-timestamp
ordering and scope classification are validated by the evidence adapter first.
Negative closing NAV is retained as a crossing loss, not a valid new capital
denominator. Further intervals require an explicit recapitalization segment.
"""
    if not all(math.isfinite(v) for v in (units, opening_unit_nav, closing_equity)):
        raise ValueError("nonfinite unitization inputs")
    if units <= 0 or opening_unit_nav <= 0:
        raise ValueError("NONPOSITIVE_CAPITAL_CONTINUATION")
    for pre, post, flow in boundaries:
        if not all(math.isfinite(v) for v in (pre, post, flow)):
            raise ValueError("NONFINITE_FLOW_BOUNDARY")
        if not math.isclose(post, pre + flow, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("FLOW_VALUATION_RECONCILIATION_FAILED")
        if pre <= 0 or post <= 0:
            raise ValueError("NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT")
        unit_nav = pre / units
        units += flow / unit_nav
        if not math.isfinite(units) or units <= 0:
            raise ValueError("INVALID_UNIT_COUNT")
    unit_nav = closing_equity / units
    gross = unit_nav / opening_unit_nav
    simple = gross - 1
    if not all(math.isfinite(v) for v in (unit_nav, gross, simple)):
        raise ValueError("UNITIZATION_NUMERIC_OVERFLOW")
    return UnitInterval(units, unit_nav, simple, math.log(gross) if gross > 0 else None,
                        None if gross > 0 else "NONPOSITIVE_GROSS_RETURN")


def reduce_unit_path(times_ns, unit_nav, contract):
    """Reuse MET account/DD reducers on a flow-free unit path, never physical NAV."""
    import numpy as np
    from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
    from .account import reduce_account
    from .inputs import AccountObservations

    if not isinstance(contract, FlowAwareReportingContractV1):
        raise TypeError("versioned flow-aware reporting contract required")
    times = np.asarray(times_ns, dtype=np.int64)
    nav = np.asarray(unit_nav, dtype=np.float64)
    baseline = ReportingContractV1(scope="full", unit="account_period", currency="UNIT_NAV",
        baseline_equity=float(nav[0]), baseline_time_ns=int(times[0]), scope_end_ns=int(times[-1]),
        sampling="observed_bar", annual_periods=float(contract.year_days), equity_clock="recorded_event",
        calendar_year_days=float(contract.year_days), min_cagr_days=0.)
    coverage = ReportingCoverageV1(result_identity=contract.identity, producer="canonical_exact_unitization",
        profile="apf_unit_nav", ledger="unsupported", retained_rows=0, dropped_rows=0,
        reason="APF returns are not a closed-trade/action ledger")
    report = reduce_account(AccountObservations(times_ns=times, equity=nav, coverage=coverage), baseline)
    wanted = {"account.total_return", "account.cagr_elapsed", "drawdown.max_depth"}
    return {m.metric_id.removeprefix("reporting."): m.to_metadata() for m in report.metrics
            if m.metric_id.removeprefix("reporting.") in wanted}
