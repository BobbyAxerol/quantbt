"""Opt-in financial daily NAV measurement through existing MET reducers.

This adapter neither executes a financial request nor changes legacy WFO,
Sharpe, objectives or Ridge. Missing exact evidence never becomes a zero label.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections.abc import Mapping
from enum import Enum
import math

import numpy as np

from ._financial_wfo_evidence import (
    Evidence, MissingEvidence, capital_boundaries, daily_grid, fail, select_rows,
)
from ._financial_wfo_identity import request_identity
from .report_contracts import ReportingContractV1, ReportingCoverageV1
from .reporting.account import reduce_account
from .reporting.flow_units import ExactBoundary, exact_interval
from .reporting.inputs import AccountObservations, ReturnObservations, identity
from .reporting.results import ReportingResult
from .reporting.snapshots import SnapshotValue, immutable_storage

__all__ = ["FinancialWfoScore", "FinancialWfoStatus", "financial_wfo_request_identity", "score_financial_wfo"]

METRIC_IDENTITY = "quantbt.financial_wfo.daily_nav.v1"


class FinancialWfoStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    INSUFFICIENT = "INSUFFICIENT"
    ZERO_VARIANCE = "ZERO_VARIANCE"
    BANKRUPT = "BANKRUPT"
    CENSORED = "CENSORED"
    UNSUPPORTED_WITH_ATTACHED_FLOW_FEES = "UNSUPPORTED_WITH_ATTACHED_FLOW_FEES"


@dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class FinancialWfoScore(SnapshotValue):
    end_times_ns: np.ndarray
    nav: np.ndarray
    unit_nav: np.ndarray
    returns: np.ndarray
    valid: np.ndarray
    sample_status: tuple[FinancialWfoStatus, ...]
    sample_reasons: tuple[str | None, ...]
    opening_at_ns: int
    opening_nav: float | None
    status: FinancialWfoStatus
    reason: str | None
    original_fill_count: int | None
    reporting: ReportingResult | None
    source_identity: str
    physical_times_ns: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    physical_nav: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.float64))
    physical_kinds: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.uint8))
    physical_valid: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.bool_))
    bankruptcy_at_ns: int | None = None
    metric_identity: str = field(default=METRIC_IDENTITY, init=False)
    schema_version: int = field(default=1, init=False)
    identity: str = field(init=False)

    def __post_init__(self):
        arrays = {}
        for name, dtype in (("end_times_ns", np.int64), ("nav", np.float64),
                            ("unit_nav", np.float64), ("returns", np.float64), ("valid", np.bool_)):
            value = getattr(self, name)
            if not isinstance(value, np.ndarray) or value.ndim != 1 or value.dtype != np.dtype(dtype):
                raise ValueError("financial score arrays require exact one-dimensional dtypes")
            arrays[name] = immutable_storage(np.ascontiguousarray(value))
        n = len(arrays["end_times_ns"])
        if any(len(value) != n for value in arrays.values()):
            raise ValueError("financial score samples must align")
        if (type(self.sample_status) is not tuple or type(self.sample_reasons) is not tuple
                or len(self.sample_status) != n or len(self.sample_reasons) != n
                or any(type(s) is not FinancialWfoStatus for s in self.sample_status)
                or type(self.status) is not FinancialWfoStatus):
            raise ValueError("typed aligned financial sample statuses required")
        if not np.array_equal(arrays["valid"], np.isfinite(arrays["returns"])):
            raise ValueError("invalid returns must remain unavailable, not zero")
        if self.original_fill_count is not None and (type(self.original_fill_count) is not int or self.original_fill_count < 0):
            raise ValueError("activity requires an actual nonnegative native fill count")
        if self.reporting is not None and not isinstance(self.reporting, ReportingResult):
            raise ValueError("financial score requires a typed MET result")
        for name, value in arrays.items():
            object.__setattr__(self, name, value)
        physical = {}
        for name, dtype in (("physical_times_ns", np.int64), ("physical_nav", np.float64),
                            ("physical_kinds", np.uint8), ("physical_valid", np.bool_)):
            value = getattr(self, name)
            if not isinstance(value, np.ndarray) or value.ndim != 1 or value.dtype != np.dtype(dtype):
                raise ValueError("physical NAV facts require exact flat native dtypes")
            physical[name] = immutable_storage(np.ascontiguousarray(value))
        if len({len(value) for value in physical.values()}) != 1:
            raise ValueError("physical NAV facts must align")
        for name, value in physical.items():
            object.__setattr__(self, name, value)
        object.__setattr__(self, "identity", identity(dict(
            metric=METRIC_IDENTITY, source=self.source_identity, opening_at=self.opening_at_ns,
            opening_nav=self.opening_nav, status=self.status.value, reason=self.reason,
            samples=[s.value for s in self.sample_status], reasons=self.sample_reasons,
            fills=self.original_fill_count, bankruptcy_at=self.bankruptcy_at_ns,
        ), *arrays.values(), *physical.values()))
        self._seal_arrays()

    @property
    def sample_count(self):
        self.validate_snapshot()
        return len(self.end_times_ns)

    @property
    def activity_status(self):
        return "UNAVAILABLE" if self.original_fill_count is None else "AVAILABLE"

    @property
    def raw_sharpe(self):
        self.validate_snapshot()
        return self.reporting.metric("period.sharpe").value if self.status is FinancialWfoStatus.VALID else None

    @property
    def mean_return(self):
        self.validate_snapshot()
        return self.reporting.metric("period.mean_arithmetic").value if self.reporting is not None else None

    @property
    def total_return(self):
        self.validate_snapshot()
        return self.reporting.metric("account.total_return").value if self.reporting is not None else None

    @property
    def max_drawdown(self):
        self.validate_snapshot()
        return self.reporting.metric("drawdown.max_depth").value if self.reporting is not None else None


def _activity(result, request):
    if request.order_bundle is None:
        return None
    native = getattr(result, "native", None)
    orders = getattr(native, "order_execution", None)
    value = getattr(orders, "original_fill_count", None)
    if value is not None and (type(value) is not int or value < 0):
        fail("original_fill_count", "invalid native order activity")
    return value


def financial_wfo_request_identity(request):
    """Identity to stamp on adapted results using the executed request."""
    from ..core.financial_transport import financial_component
    return request_identity(financial_component(request))


def _source_identity(evidence, request_fingerprint, times, opening):
    return identity(dict(metric=METRIC_IDENTITY, request=request_fingerprint,
        opening_at_ns=opening, annual_periods=365, risk_free_per_period=0,
        variance_ddof=1, flow_policy="net_mtm_twr_v1_reconciled_postcapital_fees",
        complete=evidence.complete, issues=evidence.issues), times, evidence.flows,
        *evidence.buffers.values())


def _physical(evidence):
    if evidence is None:
        return {}
    b = evidence.buffers
    return dict(physical_times_ns=b["clocks"][:, 0], physical_nav=b["nav"],
                physical_kinds=b["kinds"], physical_valid=b["valid"])


def _unavailable(times, opening, fills, reason, *, nav=None, source="unavailable", evidence=None):
    n = len(times)
    status = (FinancialWfoStatus.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES
              if reason == "UNSUPPORTED_WITH_ATTACHED_FLOW_FEES" else FinancialWfoStatus.INVALID)
    return FinancialWfoScore(end_times_ns=times, nav=np.full(n, np.nan) if nav is None else nav,
        unit_nav=np.full(n, np.nan), returns=np.full(n, np.nan), valid=np.zeros(n, dtype=np.bool_),
        sample_status=(status,) * n, sample_reasons=(reason,) * n,
        opening_at_ns=opening, opening_nav=None, status=status,
        reason=reason, original_fill_count=fills, reporting=None, source_identity=source, **_physical(evidence))


def _result_signature(result, request):
    metadata = getattr(result, "metadata", None)
    if not isinstance(metadata, Mapping):
        raise MissingEvidence("MISSING_FINANCIAL_RESULT_SIGNATURE")
    fingerprint = request_identity(request)
    expected = dict(financial_contract="native_currency_v1", backend="rust",
        financial_wfo_request_identity=fingerprint,
        valuation_asof_ns=request.as_of, reporting_numeraire=f"currency:{request.reporting_currency}",
        currency_units=tuple((n, c.quantum, c.rounding) for n, c in enumerate(request.currencies)),
        instrument_units=tuple((n, i.settlement, i.quantity_quantum, i.multiplier, i.product, i.price_domain)
                               for n, i in enumerate(request.instruments)))
    for name, value in expected.items():
        if name not in metadata:
            raise MissingEvidence("MISSING_FINANCIAL_RESULT_SIGNATURE:" + name)
        if metadata[name] != value:
            fail("metadata." + name, "native financial result and request signatures differ")
    return fingerprint


def _periods(evidence, selected, boundaries):
    b = evidence.buffers
    n = len(selected)
    returns, units_nav = np.full(n, np.nan), np.full(n, np.nan)
    states, reasons = [], []
    units, opening = 1.0, float(b["nav"][0])
    blocked = evidence.reason(0)
    bankruptcy_at = None
    capital_termination = None
    if blocked is None and opening <= 0:
        blocked, bankruptcy_at = "NONPOSITIVE_OPENING_CAPITAL", int(b["clocks"][0, 0])
    previous = 0
    for sample, end in enumerate(selected):
        if blocked is not None:
            states.append(FinancialWfoStatus.CENSORED)
            reasons.append(blocked)
            continue
        exact, invalid, boundary_nav = [], None, None
        closing = float(b["nav"][end])
        for row in range(previous + 1, end + 1):
            invalid = evidence.reason(row)
            if invalid is not None:
                break
            if row in boundaries:
                exact.extend(boundaries[row])
                if any(item.pre_nav <= 0 or item.post_nav <= 0 for item in boundaries[row]):
                    closing = boundaries[row][-1].post_nav
                    boundary_nav = float(b["nav"][row])
                    break
            elif b["nav"][row] <= 0 and b["kinds"][row] != 2:
                value = float(b["nav"][row])
                # This is a zero-flow observed loss, never a capital cost waiver.
                exact.append(ExactBoundary(value, value, 0.0, investment_event=True))
                closing = value
                break
        previous = end
        if invalid is not None:
            blocked = invalid
            states.append(FinancialWfoStatus.INVALID)
            reasons.append(invalid)
            continue
        try:
            interval = exact_interval(units, opening, closing, exact)
        except ValueError as error:
            blocked = str(error)
            states.append(FinancialWfoStatus.INVALID)
            reasons.append(blocked)
            continue
        units_nav[sample] = interval.unit_nav
        if interval.simple_return is not None:
            returns[sample] = interval.simple_return
        units, opening = interval.units, interval.unit_nav
        if interval.terminal_reason is not None or opening <= 0:
            blocked = interval.terminal_reason or "NONPOSITIVE_CAPITAL_CONTINUATION"
            if blocked == "INVALID_REDEMPTION_CAPITAL":
                capital_termination = FinancialWfoStatus.INVALID, blocked
            elif blocked == "FULL_REDEMPTION_SCOPE_END_REQUIRED" and boundary_nav is not None and boundary_nav >= 0:
                # A separately observed fee deficit at the same boundary still reaches bankruptcy handling.
                capital_termination = FinancialWfoStatus.CENSORED, blocked
            if capital_termination is None:
                candidates = [row for row in range(selected[sample - 1] + 1 if sample else 1, end + 1)
                              if b["nav"][row] <= 0]
                if candidates:
                    bankruptcy_at = int(b["clocks"][candidates[0], 0])
                states.append(FinancialWfoStatus.BANKRUPT if bankruptcy_at is not None else FinancialWfoStatus.INVALID)
            else:
                states.append(capital_termination[0])
            reasons.append(interval.simple_reason or blocked)
        else:
            states.append(FinancialWfoStatus.VALID)
            reasons.append(None)
    return returns, units_nav, tuple(states), tuple(reasons), bankruptcy_at, capital_termination


def _report(times, unit_nav, returns, opening_at, opening_nav, source):
    coverage = ReportingCoverageV1(result_identity=source, producer=METRIC_IDENTITY,
        profile="financial_daily_nav", ledger="unsupported", retained_rows=0, dropped_rows=0,
        reason="daily NAV is not a closed-trade or campaign ledger")
    policy = ReportingContractV1(scope="scoped", unit="account_period",
        currency=METRIC_IDENTITY + ":UNIT_NAV", baseline_equity=opening_nav,
        baseline_time_ns=opening_at, scope_end_ns=int(times[-1]), sampling="observed_daily_utc",
        annual_periods=365.0, equity_clock="daily_close", calendar_year_days=365.0,
        risk_free_per_period=0.0, variance_ddof=1, min_cagr_days=1.0)
    observations = AccountObservations(times_ns=times, equity=unit_nav, coverage=coverage,
        returns=ReturnObservations(values=returns, end_times_ns=times,
            partial_mask=np.zeros(len(times), dtype=np.bool_), sampling="observed_daily_utc",
            witness=METRIC_IDENTITY + ":authoritative_opening_complete_grid_exact_capital"))
    from .work_capture import metric_work_scope

    with metric_work_scope("FinancialWfo.daily_nav_return_sample", "return_sample_support") as work:
        if work is not None:
            work.record_sample_count(len(observations.returns.values), unit="canonical_returns_v1")
        return reduce_account(observations, policy, backend="python")


def score_financial_wfo(result, request, expected_grid_times_ns, opening_at_ns):
    """Measure one completed native account; never run/replay an execution.

    Daily endpoints are consecutive UTC midnights, starting one complete day
    after the separately observed opening. Native capital rows must be bound
    to exact adjacent pre/post snapshots and reconciled source operations/fees.
    Missing economic evidence yields typed INVALID; malformed evidence raises
    ContractError. No external-flow or post-bankruptcy return is invented.
    """
    from ..core.financial_transport import financial_component

    request = financial_component(request)
    times = daily_grid(expected_grid_times_ns, opening_at_ns)
    if (not request.accounts or len(set(request.accounts)) != len(request.accounts)
            or any(type(account) is not int or account < 0 for account in request.accounts)):
        fail("accounts", "an explicit complete account scope is required")
    if (type(request.reporting_currency) is not int
            or not 0 <= request.reporting_currency < len(request.currencies)):
        fail("reporting_currency", "unknown financial reporting currency")
    if type(request.as_of) is not int or len(times) and request.as_of != int(times[-1]):
        fail("as_of", "financial horizon must end at the final complete UTC daily boundary")
    plan = request.observation_plan
    if plan is None or plan.opening_at != opening_at_ns:
        return _unavailable(times, opening_at_ns, _activity(result, request), "MISSING_DECLARED_OPENING_PLAN")
    fills = _activity(result, request)
    native = getattr(result, "native", None)
    version = getattr(native, "schema_version", None)
    if type(version) is not int or version != 1:
        fail("native.schema_version", "expected financial result schema 1")
    evidence = None
    try:
        request_fingerprint = _result_signature(result, request)
        evidence = Evidence.read(result, request.accounts)
        selected = select_rows(evidence, times, opening_at_ns)
    except MissingEvidence as error:
        return _unavailable(times, opening_at_ns, fills, str(error), evidence=evidence)
    source = _source_identity(evidence, request_fingerprint, times, opening_at_ns)
    nav = np.asarray(evidence.buffers["nav"][list(selected)], dtype=np.float64)
    if not evidence.complete or getattr(native, "status", None) not in ("COMPLETE", "UNPRICEABLE"):
        return _unavailable(times, opening_at_ns, fills, "INCOMPLETE_NATIVE_FINANCIAL_RUN", nav=nav,
                            source=source, evidence=evidence)
    try:
        boundaries = capital_boundaries(evidence, request)
    except MissingEvidence as error:
        return _unavailable(times, opening_at_ns, fills, str(error), nav=nav, source=source, evidence=evidence)
    returns, unit_nav, states, reasons, bankruptcy_at, capital_termination = _periods(evidence, selected, boundaries)
    opening_nav = float(evidence.buffers["nav"][0])
    report = None
    valid = np.isfinite(returns)
    reduction_error = None
    if capital_termination is None and len(times) and valid.all() and opening_nav > 0:
        try:
            report = _report(times, unit_nav, returns, opening_at_ns, opening_nav, source)
        except (ValueError, OverflowError, FloatingPointError) as error:
            reduction_error = "MET_REDUCER_NUMERIC_DOMAIN:" + str(error)
    if capital_termination is not None:
        status, reason = capital_termination
    elif bankruptcy_at is not None:
        status, reason = FinancialWfoStatus.BANKRUPT, "NONPOSITIVE_NAV_RETAINED_FUTURE_RETURNS_CENSORED"
    elif not valid.all() or evidence.reason(0):
        status, reason = FinancialWfoStatus.INVALID, next((r for r in reasons if r), evidence.reason(0))
    elif len(times) < 2:
        status, reason = FinancialWfoStatus.INSUFFICIENT, "FEWER_THAN_TWO_COMPLETE_DAILY_RETURNS"
    elif reduction_error is not None:
        status, reason = FinancialWfoStatus.INVALID, reduction_error
    elif report.metric("period.sharpe").status == "invalid":
        status, reason = FinancialWfoStatus.INVALID, "MET_REDUCER_NUMERIC_DOMAIN"
    elif report.metric("period.sharpe").value is None:
        status, reason = FinancialWfoStatus.ZERO_VARIANCE, "ZERO_DAILY_RETURN_VARIANCE"
    else:
        status, reason = FinancialWfoStatus.VALID, None
    return FinancialWfoScore(end_times_ns=times, nav=nav, unit_nav=unit_nav, returns=returns,
        valid=valid, sample_status=states, sample_reasons=reasons, opening_at_ns=opening_at_ns,
        opening_nav=opening_nav if math.isfinite(opening_nav) else None, status=status, reason=reason,
        original_fill_count=fills, reporting=report, source_identity=source,
        bankruptcy_at_ns=bankruptcy_at, **_physical(evidence))
