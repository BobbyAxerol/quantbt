"""Q121-11 supplied package facts; no quote discovery or financial execution.

Quote ratios are signed lots per package unit in plan-node order and must match
template side times per-unit lots. Net prices use net_currency quantum counts.
event_revision versions the causal fact, independently of a hedge mandate's
revision. Risk snapshots bind to available_at, not delayed client receipt.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import risk as _risk
from .financial_replay import FinancialOperation, FinancialPrice
from .order_execution import (
    _I64_MAX, _I64_MIN, _U16_MAX, _U32_MAX, _choice, _decimal, _event, _integer, _tuple,
)
from .package_execution import PackageHedge, _boolean, _factor, _finite, _record

__all__ = ["PackageQuote", "PackageRiskUpdate", "PackageHedgeUpdate"]


def _records(values: object, name: str, record_type: type, maximum: int) -> None:
    _tuple(values, name, record_type, maximum)
    for value in values:
        _record(value, name, record_type)


def _ints(row: object, names: tuple[str, ...], low: int = 0, high: int = _I64_MAX) -> None:
    for name in names:
        _integer(getattr(row, name), name, low, high)


def _numbers(row: object, names: tuple[str, ...], *, nonnegative: bool = False) -> None:
    for name in names:
        value = getattr(row, name)
        _finite(value, name)
        if nonnegative and value < 0:
            raise ValueError(f"{name} must be nonnegative")


def _event_metadata(row: object) -> None:
    _event(row)
    _integer(row.event_revision, "event_revision", high=_U32_MAX)
    _tuple(row.causes, "causes", int, 16)
    for cause in row.causes:
        _integer(cause, "causes item", high=(1 << 56) - 1)
        if cause == row.event_id:
            raise ValueError("an event cannot cause itself")
    if len(set(row.causes)) != len(row.causes):
        raise ValueError("causes must be distinct")


def _fee_rows(values: object, name: str, width: int, maximum: int) -> None:
    _tuple(values, name, tuple, maximum)
    for row in values:
        _tuple(row, name, int, width)
        if len(row) != width:
            raise ValueError(f"{name} rows need {width} integers")
        _integer(row[0], f"{name}.currency", high=_U16_MAX)
        _integer(row[1], f"{name}.count", _I64_MIN, _I64_MAX)
        if width == 3:
            _integer(row[2], f"{name}.source_id", high=_I64_MAX)


def _operation(row: FinancialOperation, depth: int = 0) -> None:
    if depth > 1:
        raise ValueError("nested financial correction is unsupported")
    _record(row, "operation", FinancialOperation)
    _ints(row, ("operation_id", "source_event_id"), high=(1 << 56) - 1)
    _ints(row, ("economic_at", "available_at"), _I64_MIN)
    _ints(row, ("correlation_id", "definition_revision", "revision"))
    _integer(row.revision, "operation.revision", high=_U32_MAX)
    if type(row.kind) is not str or not row.kind:
        raise TypeError("operation kind must be a nonempty string")
    _tuple(row.payload, "operation.payload", int, 16)
    for item in row.payload:
        _integer(item, "operation.payload item", _I64_MIN, _I64_MAX)
    _decimal(row.price, "operation.price")
    _fee_rows(row.fees, "operation.fees", 3, 16)
    _fee_rows(row.resources, "operation.resources", 2, 65_536)
    for name, maximum in (("reservation_id", (1 << 61) - 1), ("causation_id", (1 << 56) - 1)):
        if getattr(row, name) is not None:
            _integer(getattr(row, name), name, high=maximum)
    if row.replacement is not None:
        _operation(row.replacement, depth + 1)


def _operations(row: object) -> None:
    _records(row.operations, "operations", FinancialOperation, 64)
    if not row.operations:
        raise ValueError("risk operation packets must be nonempty")
    for operation in row.operations:
        _operation(operation)


def _frame(frame: _risk.RiskFrame) -> None:
    _record(frame, "frame", _risk.RiskFrame)
    _integer(frame.as_of, "frame.as_of", _I64_MIN, _I64_MAX)
    _integer(frame.risk_currency, "frame.risk_currency", high=_U16_MAX)
    for name in ("fx", "marks"):
        values = getattr(frame, name)
        _tuple(values, f"frame.{name}", object, 65_536)
        for price in values:
            if price is None:
                continue
            _record(price, f"frame.{name} price", FinancialPrice)
            _numbers(price, ("value",))
            _ints(price, ("economic_at", "available_at"), _I64_MIN)
            _ints(price, ("revision", "maximum_age_ns"))
            if price.economic_at > price.available_at:
                raise ValueError("risk price economic_at must not exceed available_at")
            if name == "fx" and price.value <= 0:
                raise ValueError("risk FX prices must be positive")
    if frame.risk_currency >= len(frame.fx):
        raise ValueError("frame.risk_currency must index fx")


def _risk_request(request: _risk.RiskRequest) -> None:
    """Validate immutable supplied structure; native risk retains assessment."""
    _record(request, "request", _risk.RiskRequest)
    _integer(request.schema_version, "risk.schema_version", 1, 1)
    _frame(request.frame)
    currencies = len(request.frame.fx)
    _records(request.profiles, "profiles", _risk.RiskProfile, 65_536)
    for profile in request.profiles:
        _ints(profile, ("account",), high=_U32_MAX)
        _ints(profile, ("profile_id", "revision", "maximum_age_ns"))
        _ints(profile, ("effective_at", "available_at"), _I64_MIN)
        _choice(profile.method, "method", ("gross", "scenario", "venue_exact"))
        _record(profile.margin, "margin", _risk.MarginParameters)
        _numbers(profile.margin, ("initial_rate", "maintenance_rate", "initial_floor",
                                 "maintenance_floor", "initial_addon", "maintenance_addon"),
                 nonnegative=True)
        _records(profile.collateral, "collateral", _risk.CollateralSchedule, currencies)
        for schedule in profile.collateral:
            _integer(schedule.currency, "collateral.currency", high=currencies - 1)
            _choice(schedule.mode, "mode", ("marginal", "whole_balance"))
            _boolean(schedule.locked_eligible, "locked_eligible")
            _records(schedule.tiers, "tiers", _risk.CollateralTier, 256)
            if not schedule.tiers:
                raise ValueError("collateral tiers must be nonempty")
            for tier in schedule.tiers:
                _numbers(tier, ("factor",))
                if not 0 <= tier.factor <= 1:
                    raise ValueError("collateral factor must be in [0, 1]")
                if tier.upper_bound is not None:
                    _numbers(tier, ("upper_bound",))
    _records(request.scenarios, "scenarios", _risk.RiskScenario, 256)
    for scenario in request.scenarios:
        _ints(scenario, ("scenario_id",))
        _frame(scenario.frame)
        if (scenario.frame.as_of != request.frame.as_of
                or scenario.frame.risk_currency != request.frame.risk_currency):
            raise ValueError("scenario frontier/numeraire must match the risk frame")
        _tuple(scenario.collateral_factors, "collateral_factors", object, currencies)
        if len(scenario.collateral_factors) != currencies:
            raise ValueError("collateral_factors must match risk FX dimensions")
        for value in scenario.collateral_factors:
            _finite(value, "collateral_factors item")
            if not 0 <= value <= 1:
                raise ValueError("collateral_factors must be in [0, 1]")
    _records(request.obligations, "obligations", _risk.RiskObligation, 4096)
    for obligation in request.obligations:
        _ints(obligation, ("obligation_id", "count"))
        _ints(obligation, ("account",), high=_U32_MAX)
        _ints(obligation, ("currency",), high=currencies - 1)
        _ints(obligation, ("due_at", "available_at"), _I64_MIN)
        _choice(obligation.kind, "obligation.kind", ("external_outflow", "payable", "borrow_recall"))
    _tuple(request.horizons, "horizons", int, 64)
    previous = None
    for horizon in request.horizons:
        _integer(horizon, "horizon", request.frame.as_of, _I64_MAX)
        if previous is not None and horizon <= previous:
            raise ValueError("horizons must be strictly increasing")
        previous = horizon
    _records(request.commitments, "commitments", _risk.RiskCommitment, 8)
    for commitment in request.commitments:
        _ints(commitment, ("commitment_id",))
        _ints(commitment, ("account",), high=_U32_MAX)
        _numbers(commitment, ("initial_charge", "maintenance_charge"), nonnegative=True)
        _operations(commitment)
    _records(request.factor_bands, "factor_bands", _risk.RiskFactorBand, 64)
    for band in request.factor_bands:
        _ints(band, ("account",), high=_U32_MAX)
        _factor(band.factor)
        _numbers(band, ("target", "tolerance"))
        if band.tolerance < 0:
            raise ValueError("factor tolerance must be nonnegative")
    if request.planner is None:
        return
    planner = request.planner
    _record(planner, "planner", _risk.RiskPlanner)
    _integer(planner.retry_budget, "retry_budget", high=64)
    _records(planner.actions, "actions", _risk.RiskAction, 64)
    for action in planner.actions:
        _ints(action, ("action_id",))
        _ints(action, ("priority",), high=_U32_MAX)
        _choice(action.kind, "action.kind", ("repay", "reduce", "hedge", "partial_liquidation", "borrow"))
        _operations(action)
        _records(action.capacities, "capacities", _risk.RiskActionCapacity, 64)
        for capacity in action.capacities:
            _ints(capacity, ("operation_id", "maximum_abs_count"))
    _records(planner.credit, "credit", _risk.RiskCredit, 4096)
    for credit in planner.credit:
        _ints(credit, ("account",), high=_U32_MAX)
        _ints(credit, ("currency",), high=currencies - 1)
        _record(credit.terms, "terms", _risk.RiskBorrowTerms)
        terms = credit.terms
        _decimal(terms.rate, "terms.rate")
        _choice(terms.law, "terms.law", ("per_period", "nominal_apr", "effective_apy"))
        _integer(terms.period_ns, "period_ns", 1, _I64_MAX)
        _ints(terms, ("free_count", "capacity", "maximum_age_ns", "minimum_accrual_count"))
        _ints(terms, ("grace_until", "available_at"), _I64_MIN)


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageQuote:
    """A modeled quote/revocation fact, not observed venue-native evidence.

    Expired, indicative and revoked facts may be supplied; runtime eligibility
    must reject them as executable liquidity. No expiry is inferred from age.
    """

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    quote_id: int
    profile_revision: int
    account: int
    package_id: int
    firm: bool
    revoked: bool
    valid_until: int
    minimum_units: int
    maximum_units: int
    net_currency: int
    net_price_count: int
    fees_included: bool
    ratios: tuple[int, ...]
    prices: tuple[int, ...]
    parent_fok: bool = False
    microstep: int = 0
    event_revision: int = 0
    causes: tuple[int, ...] = ()
    fidelity: str = field(default="modeled", init=False)

    def __post_init__(self) -> None:
        _event_metadata(self)
        for name in ("quote_id", "profile_revision", "package_id"):
            _integer(getattr(self, name), name)
        _integer(self.account, "account", high=_U32_MAX)
        _integer(self.valid_until, "valid_until", _I64_MIN, _I64_MAX)
        _integer(self.minimum_units, "minimum_units", 1, _I64_MAX)
        _integer(self.maximum_units, "maximum_units", self.minimum_units, _I64_MAX)
        _integer(self.net_currency, "net_currency", high=_U16_MAX)
        _integer(self.net_price_count, "net_price_count", _I64_MIN, _I64_MAX)
        for name in ("firm", "revoked", "fees_included", "parent_fok"):
            _boolean(getattr(self, name), name)
        for name in ("ratios", "prices"):
            values = getattr(self, name)
            _tuple(values, name, int, 64)
            for value in values:
                _integer(value, f"{name} item", _I64_MIN if name == "ratios" else 1, _I64_MAX)
                if name == "ratios" and value == 0:
                    raise ValueError("quote ratios must be signed nonzero lot counts")
        if not self.ratios or len(self.ratios) != len(self.prices):
            raise ValueError("quote ratios/prices must have matching nonempty dimensions")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageRiskUpdate:
    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    request: _risk.RiskRequest
    microstep: int = 0
    event_revision: int = 0
    causes: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _event_metadata(self)
        _risk_request(self.request)
        if self.request.commitments or self.request.planner is not None:
            raise ValueError("package risk updates require fixed-state snapshots without commitments/planner")
        if self.request.frame.as_of != self.available_at:
            raise ValueError("risk frame.as_of must equal update available_at")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageHedgeUpdate:
    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    package_id: int
    revision: int
    hedge: PackageHedge
    microstep: int = 0
    event_revision: int = 0
    causes: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _event_metadata(self)
        _integer(self.package_id, "package_id")
        _integer(self.revision, "revision", 1)
        _record(self.hedge, "hedge", PackageHedge)
