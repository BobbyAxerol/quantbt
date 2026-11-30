"""Exact, reporting-only unitization over already valued account observations.

This is not a ledger or fill replay. Physical equity and external flows must
come from their declared financial authority; no price, PnL or flow is inferred.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import math


UNIT_DRAWDOWN_DETAIL_METRICS = (
    "drawdown.mean_recovered_duration_ns", "drawdown.longest_recovered_duration_ns",
    "drawdown.current_open_duration_ns", "drawdown.longest_duration_ns",
    "drawdown.deepest_duration_ns", "drawdown.mean_all_episode_duration_ns",
    "drawdown.episode_count", "drawdown.recovered_episode_count",
)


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
    simple_return: float | None
    log_return: float | None
    log_reason: str | None
    boundary_unit_navs: tuple[tuple[float, float | None], ...] = ()
    terminal_boundary_index: int | None = None
    terminal_reason: str | None = None
    simple_reason: str | None = None


@dataclass(frozen=True)
class ExactBoundary:
    pre_nav: float
    post_nav: float
    external_flow: float
    investment_event: bool = False


def _positive_unit_log(unit_nav, opening_unit_nav, gross):
    # The log difference remains representable at both ends of the quotient's range.
    return math.log(gross) if 0 < gross < math.inf else math.log(unit_nav) - math.log(opening_unit_nav)


def _terminal_interval(units, unit_nav, opening_unit_nav, observed, index, reason):
    gross = unit_nav / opening_unit_nav
    finite_simple = math.isfinite(gross)
    positive_nav = unit_nav > 0
    return UnitInterval(
        units, unit_nav, gross - 1 if finite_simple else None,
        _positive_unit_log(unit_nav, opening_unit_nav, gross) if positive_nav else None,
        None if positive_nav else "NONPOSITIVE_GROSS_RETURN",
        tuple(observed), index, reason,
        simple_reason=None if finite_simple else "UNITIZATION_NUMERIC_OVERFLOW",
    )


def _boundary_unit_nav(equity, units):
    nav = equity / units
    if not math.isfinite(nav) or equity > 0 and nav <= 0:
        raise ValueError("UNITIZATION_NUMERIC_DOMAIN")
    return nav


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
    observed = []
    for index, boundary in enumerate(boundaries):
        if not isinstance(boundary, ExactBoundary):
            boundary = ExactBoundary(*boundary)
        pre, post, flow = boundary.pre_nav, boundary.post_nav, boundary.external_flow
        if not all(math.isfinite(v) for v in (pre, post, flow)):
            raise ValueError("NONFINITE_FLOW_BOUNDARY")
        if not boundary.investment_event and not math.isclose(post, pre + flow, rel_tol=1e-12, abs_tol=0.):
            raise ValueError("FLOW_VALUATION_RECONCILIATION_FAILED")
        unit_nav = _boundary_unit_nav(pre, units)
        if pre <= 0:
            observed.append((unit_nav, None))
            return _terminal_interval(units, unit_nav, opening_unit_nav, observed, index,
                                      "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT")
        if boundary.investment_event:
            post_nav = _boundary_unit_nav(post, units)
            observed.append((unit_nav, post_nav))
            if post <= 0:
                return _terminal_interval(units, post_nav, opening_unit_nav, observed, index,
                                          "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT")
            continue
        if post <= 0:
            observed.append((unit_nav, None))
            reason = "FULL_REDEMPTION_SCOPE_END_REQUIRED" if post == 0 else "INVALID_REDEMPTION_CAPITAL"
            return _terminal_interval(units, unit_nav, opening_unit_nav, observed, index, reason)
        units += flow / unit_nav
        if not math.isfinite(units) or units <= 0:
            raise ValueError("INVALID_UNIT_COUNT")
        observed.append((unit_nav, _boundary_unit_nav(post, units)))
    unit_nav = closing_equity / units
    if closing_equity > 0 and unit_nav <= 0:
        raise ValueError("UNITIZATION_NUMERIC_DOMAIN")
    gross = unit_nav / opening_unit_nav
    simple = gross - 1
    if not all(math.isfinite(v) for v in (unit_nav, gross, simple)):
        raise ValueError("UNITIZATION_NUMERIC_OVERFLOW")
    return UnitInterval(units, unit_nav, simple, _positive_unit_log(unit_nav, opening_unit_nav, gross) if unit_nav > 0 else None,
                        None if unit_nav > 0 else "NONPOSITIVE_GROSS_RETURN", tuple(observed))


def reduce_unit_path(times_ns, unit_nav, contract, *, include_drawdown_details=False):
    """Reuse MET account/DD reducers on a flow-free unit path, never physical NAV.

    Optional elapsed details use recorded clocks and the canonical episode rows.
    Identical same-clock NAVs coalesce with disclosure; differing NAVs retain
    all-mark depth but cannot certify elapsed episodes through strict-clock MET.
    """
    import numpy as np
    from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
    from .account import reduce_account
    from .inputs import AccountObservations

    if not isinstance(contract, FlowAwareReportingContractV1):
        raise TypeError("versioned flow-aware reporting contract required")
    if type(include_drawdown_details) is not bool:
        raise TypeError("explicit boolean drawdown-detail option required")
    times = np.asarray(times_ns, dtype=np.int64)
    nav = np.asarray(unit_nav, dtype=np.float64)
    opening_nav, opening_time = float(nav[0]), int(times[0])
    from .drawdown import scan_ordered_mark_depth
    depth = scan_ordered_mark_depth(times, nav)
    ordered_mark_count = len(times)
    conflicting_clock = include_drawdown_details and bool(np.any(
        (times[1:] == times[:-1]) & (nav[1:] != nav[:-1])))
    # V1 account observations require strict timestamps. Unit-boundary events
    # can share a timestamp: retain the last mark for elapsed growth, while the
    # shared DD kernel above sees every ordered observed extremum.
    selected = np.r_[times[1:] != times[:-1], True]
    times, nav = times[selected], nav[selected]
    baseline = ReportingContractV1(scope="full", unit="account_period", currency="UNIT_NAV",
        baseline_equity=opening_nav, baseline_time_ns=opening_time, scope_end_ns=int(times[-1]),
        sampling="observed_bar", annual_periods=float(contract.year_days), equity_clock="recorded_event",
        calendar_year_days=float(contract.year_days), min_cagr_days=0.)
    coverage = ReportingCoverageV1(result_identity=contract.identity, producer="canonical_exact_unitization",
        profile="apf_unit_nav", ledger="unsupported", retained_rows=0, dropped_rows=0,
        reason="APF returns are not a closed-trade/action ledger")
    report = reduce_account(AccountObservations(times_ns=times, equity=nav, coverage=coverage), baseline,
        retain_episodes=include_drawdown_details and not conflicting_clock)
    wanted = {"account.total_return", "account.cagr_elapsed", "drawdown.max_depth"}
    result = {m.metric_id.removeprefix("reporting."): m.to_metadata() for m in report.metrics
              if m.metric_id.removeprefix("reporting.") in wanted}
    result["drawdown.max_depth"]["value"] = depth
    if include_drawdown_details:
        reason = "DISTINCT_NAV_AT_SAME_TIMESTAMP_ELAPSED_DRAWDOWN_UNAVAILABLE" if conflicting_clock else None
        metrics = {name: report.metric(name).to_metadata() for name in UNIT_DRAWDOWN_DETAIL_METRICS}
        if conflicting_clock:
            for metric in metrics.values():
                metric.update(value=None, status="unavailable", reason=reason, sample_count=0)
        result["drawdown_details"] = dict(
            status="UNAVAILABLE" if conflicting_clock else "VALID", reason=reason,
            duration_unit="nanoseconds", duration_basis="ELAPSED_PEAK_TO_RECOVERY_OR_LAST_OBSERVED_MARK",
            equity_clock="recorded_event", missing_clock_policy="OBSERVED_ONLY_NO_RETROFILL",
            same_timestamp_policy="DISTINCT_NAV_DURATION_UNAVAILABLE" if conflicting_clock else
                "IDENTICAL_NAV_MARKS_COALESCED" if ordered_mark_count != len(times) else "STRICTLY_INCREASING",
            ordered_mark_count=ordered_mark_count, duration_mark_count=None if conflicting_clock else len(times),
            coalesced_identical_marks=0 if conflicting_clock else ordered_mark_count-len(times),
            observed_start_ns=opening_time, observed_end_ns=int(times[-1]),
            metrics=metrics, episodes=None if conflicting_clock else report.episodes.to_rows())
    return result
