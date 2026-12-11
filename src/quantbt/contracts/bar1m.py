"""Inputs for an explicitly requested modeled minute close."""

from dataclasses import dataclass
from typing import Literal

from ._shared import require_identifier
from .bundle import QualifiedMiniBundle, _instant
from .data import DataIntervalV1, _check, _decimal, _integer
from .point_risk import PointRiskMarketInputsV1, PointRiskSourceBindingV1
from ..core.carry import CarryEvent
from ..core.financial_hedge import ENTITLEMENT as HEDGE_ENTITLEMENT
from ..core.order_execution import OrderExecutionOpportunity
from ..core.order_maintenance import MAX_BAR1M_MAINTENANCE_CHECKS, validate_maintenance_check


MODELED_BAR_PATH_LIFECYCLE_POLICY = "native_limit_lifecycle_v1"
MAX_BAR1M_EXTERNAL_ID = (1 << 56) - 1
MAX_BAR1M_POOL_ACCOUNTS = 4
MAX_BAR1M_FUNDING_CORRECTIONS = 4


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MExecutableQuoteV1:
    """One declared synthetic execution quote on the native order grid."""

    event: OrderExecutionOpportunity
    known_at: int
    source_record_id: str

    def __post_init__(self):
        event = self.event
        _check(type(event) is OrderExecutionOpportunity, "BAR1M_RISK_QUOTE", "event",
               "expected an exact native order opportunity")
        event.__post_init__()
        require_identifier(self.source_record_id, "source_record_id")
        _check(type(self.known_at) is int and event.economic_at <= self.known_at <= event.available_at,
               "BAR1M_RISK_QUOTE_CLOCK", "known_at", "native known time must lie between economic time and availability")
        _check(0 < event.event_id <= MAX_BAR1M_EXTERNAL_ID and 0 < event.source_id <= MAX_BAR1M_EXTERNAL_ID
               and event.role == "taker" and event.microstep == 0,
               "BAR1M_RISK_QUOTE", "event", "expected a taker quote with external identity at the source frontier")


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MFundingInputsV1:
    """One authored funding entitlement, payment and optional bill revisions."""

    entitlement: CarryEvent
    payment: CarryEvent
    corrections: tuple[CarryEvent, ...] = ()

    def __post_init__(self):
        entitlement, payment = self.entitlement, self.payment
        corrections = getattr(self, "corrections", ())
        _check(type(corrections) is tuple and len(corrections) <= MAX_BAR1M_FUNDING_CORRECTIONS,
               "BAR1M_FUNDING_SOURCE", "corrections", "expected at most four payment revisions")
        rows = (
            ("entitlement", entitlement, ("funding_entitlement", HEDGE_ENTITLEMENT), 0),
            ("payment", payment, ("funding_payment",), 0),
        )
        rows += tuple(("corrections", row, ("funding_correction",), revision)
                      for revision, row in enumerate(corrections, 1))
        for name, event, kinds, revision in rows:
            _check(type(event) is CarryEvent and event.kind in kinds
                   and type(event.payload) is tuple and all(type(value) is int for value in event.payload)
                   and type(event.causes) is tuple and type(event.fees) is tuple and not event.fees
                   and type(event.microstep) is int and event.microstep == 0
                   and type(event.revision) is int and event.revision == revision and event.law == "per_period",
                   "BAR1M_FUNDING_SOURCE", name, "expected a native bill event with its exact revision")
            _check(all(type(value) is int and 0 < value <= MAX_BAR1M_EXTERNAL_ID
                       for value in (event.event_id, event.source_id))
                   and type(event.source_sequence) is int and 0 <= event.source_sequence < (1 << 63),
                   "BAR1M_FUNDING_SOURCE", name, "funding source and event IDs are required")
            _check(all(type(value) is int and -(1 << 63) <= value < (1 << 63)
                       for value in (event.economic_at, event.available_at, event.received_at))
                   and event.economic_at <= event.available_at <= event.received_at,
                   "BAR1M_FUNDING_CLOCK", name, "expected explicit source economic, availability and receipt clocks")
        payload_ok = (len(entitlement.payload) == 3 if entitlement.kind == "funding_entitlement"
                      else len(entitlement.payload) == 4 and entitlement.payload[2] in (1, 2))
        _check(payload_ok and entitlement.causes == () and entitlement.rate == "0"
               and type(entitlement.reference) is str and _decimal(entitlement.reference, "entitlement.reference") > 0
               and payment.payload == payment.causes == (entitlement.event_id,)
               and payment.event_id != entitlement.event_id and payment.reference == "0" and type(payment.rate) is str,
               "BAR1M_FUNDING_SOURCE", "funding", "payment must bind one specific entitlement and rate")
        _decimal(payment.rate, "payment.rate")
        _check(entitlement.economic_at == entitlement.available_at < payment.economic_at,
               "BAR1M_FUNDING_CLOCK", "funding", "funding entitlement must precede the payment")
        previous = payment
        for correction in corrections:
            causes = (payment.event_id,) if previous is payment else (payment.event_id, previous.event_id)
            _check(correction.payload == (payment.event_id,) and correction.causes == causes
                   and correction.reference == "0" and type(correction.rate) is str,
                   "BAR1M_FUNDING_SOURCE", "corrections", "revision must cite the payment and previous revision")
            _decimal(correction.rate, "corrections.rate")
            _check(previous.economic_at <= correction.economic_at
                   and previous.available_at < correction.available_at,
                   "BAR1M_FUNDING_CLOCK", "corrections", "revision must follow the prior bill")
            previous = correction


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MPooledMaintenancePriorityV1:
    """Order explicitly linked arrivals and permit sharing one quote at a cursor."""

    arrival_event_ids: tuple[int, ...]

    def __post_init__(self):
        ids = self.arrival_event_ids
        _check(type(ids) is tuple and 1 < len(ids) <= MAX_BAR1M_MAINTENANCE_CHECKS // 2
               and all(type(value) is int and 0 < value <= MAX_BAR1M_EXTERNAL_ID for value in ids)
               and len(set(ids)) == len(ids), "BAR1M_RISK_PRIORITY", "arrival_event_ids",
               "declare two to four distinct arrival event IDs in priority order")


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MActiveMaintenanceInputsV1:
    """Bind maintenance mandates to independent qualified mark, FX and depth.

    An empty executable quote tuple explicitly declares zero covered depth.
    The modeled trade path has its own liquidity and does not fund maintenance.
    Additional mandates use disjoint identities at strictly later frontiers.
    """

    point_risk: PointRiskMarketInputsV1
    maintenance: CarryEvent
    executable_quotes: tuple[Bar1MExecutableQuoteV1, ...]
    additional_checks: tuple[CarryEvent, ...] = ()
    funding: Bar1MFundingInputsV1 | None = None
    additional_funding: tuple[Bar1MFundingInputsV1, ...] = ()
    pooled_priority: Bar1MPooledMaintenancePriorityV1 | None = None

    @property
    def checks(self) -> tuple[CarryEvent, ...]:
        return (self.maintenance, *getattr(self, "additional_checks", ()))

    @property
    def funding_pairs(self) -> tuple[Bar1MFundingInputsV1, ...]:
        funding = getattr(self, "funding", None)
        return () if funding is None else (funding, *getattr(self, "additional_funding", ()))

    def __post_init__(self):
        _check(type(self.point_risk) is PointRiskMarketInputsV1, "BAR1M_RISK_SCOPE", "point_risk",
               "expected qualified point mark and scope-appropriate FX inputs")
        self.point_risk.__post_init__()
        additional = getattr(self, "additional_checks", ())
        _check(type(additional) is tuple and len(additional) < MAX_BAR1M_MAINTENANCE_CHECKS,
               "BAR1M_RISK_MANDATE", "additional_checks", "expected a bounded tuple of additional mandates")
        checks = self.checks
        for check in checks:
            validate_maintenance_check(check)
        priority = getattr(self, "pooled_priority", None)
        if priority is None:
            _check(all(left.available_at < right.available_at for left, right in zip(checks, checks[1:])),
                   "BAR1M_RISK_MANDATE", "additional_checks", "mandate clocks must be strictly increasing")
        else:
            _check(type(priority) is Bar1MPooledMaintenancePriorityV1, "BAR1M_RISK_PRIORITY", "pooled_priority",
                   "expected a typed pooled maintenance priority")
            priority.__post_init__()
            _check(all(left.available_at <= right.available_at for left, right in zip(checks, checks[1:])),
                   "BAR1M_RISK_MANDATE", "additional_checks", "mandate clocks must be chronological")
        _check(type(self.executable_quotes) is tuple and len(self.executable_quotes) <= len(checks)
               and all(type(quote) is Bar1MExecutableQuoteV1 for quote in self.executable_quotes),
               "BAR1M_RISK_QUOTE", "executable_quotes", "declare at most one modeled quote per mandate")
        for quote in self.executable_quotes:
            quote.__post_init__()
        additional_funding = getattr(self, "additional_funding", ())
        _check(type(additional_funding) is tuple and (not additional_funding or self.funding is not None),
               "BAR1M_FUNDING_SOURCE", "additional_funding", "append authored pairs after the initial funding pair")
        for pair in self.funding_pairs:
            _check(type(pair) is Bar1MFundingInputsV1, "BAR1M_FUNDING_SOURCE", "funding",
                   "expected authored funding pairs")
            pair.__post_init__()
        _check(all(_funding_pair_precedes(left, right) for left, right in zip(self.funding_pairs, self.funding_pairs[1:])),
               "BAR1M_FUNDING_CLOCK", "funding", "funding pairs must be in chronological order")


def _funding_pair_precedes(left, right):
    first, following = left.entitlement, right.entitlement
    if left.payment.available_at < following.available_at:
        return True
    if first.kind != following.kind:
        return False
    if first.payload[:2] != following.payload[:2]:
        return (first.available_at, first.source_id, first.source_sequence) < (
            following.available_at, following.source_id, following.source_sequence)
    return (first.kind == HEDGE_ENTITLEMENT and first.payload[2] != following.payload[2]
            and first.economic_at == following.economic_at
            and (left.payment.available_at, left.payment.source_sequence)
                < (right.payment.available_at, right.payment.source_sequence))


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MCrossMarketInputsV1:
    """Independent trade minutes and marks for an additional linear market."""

    instrument_id: str
    base_asset_id: str
    execution_minutes: QualifiedMiniBundle
    mark_points: PointRiskMarketInputsV1
    quote_asset_id: str | None = None

    def __post_init__(self):
        require_identifier(self.instrument_id, "cross_market.instrument_id")
        require_identifier(self.base_asset_id, "cross_market.base_asset_id")
        if self.quote_asset_id is not None:
            require_identifier(self.quote_asset_id, "cross_market.quote_asset_id")
            _check(self.quote_asset_id != self.base_asset_id, "BAR1M_CROSS_MARKET_SOURCE",
                   "cross_market.quote_asset_id", "declare distinct base and quote assets")
        _check(type(self.execution_minutes) is QualifiedMiniBundle
               and type(self.mark_points) is PointRiskMarketInputsV1,
               "BAR1M_CROSS_MARKET_SOURCE", "cross_market", "expected exact qualified trade and mark inputs")
        self.mark_points.__post_init__()
        marks = tuple(row for row in self.mark_points.bindings if row.requirement.kind == "mark")
        _check(len(marks) == 1 and marks[0].native_id in (1, 2)
               and len(self.mark_points.bindings) == (2 if self.quote_asset_id is not None else 1)
               and all(row.requirement.instrument_id == self.instrument_id for row in self.mark_points.bindings),
               "BAR1M_CROSS_MARKET_SOURCE", "cross_market.mark_points",
               "bind the additional instrument mark and its FX when a separate settlement is declared")


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MCollateralFXInputsV1:
    """A qualified conversion tape for a funded collateral-only asset."""

    donor_account: int
    asset_id: str
    reporting_asset_id: str
    source: QualifiedMiniBundle
    clock_origin_ns: int
    risk_interval: DataIntervalV1
    binding: PointRiskSourceBindingV1

    @property
    def bindings(self):
        return (self.binding,)

    def __post_init__(self):
        _integer(self.donor_account, "collateral_fx.donor_account", maximum=(1 << 32) - 1)
        require_identifier(self.asset_id, "collateral_fx.asset_id")
        require_identifier(self.reporting_asset_id, "collateral_fx.reporting_asset_id")
        _instant(self.clock_origin_ns, "collateral_fx.clock_origin_ns")
        _check(self.asset_id != self.reporting_asset_id and "/" not in self.asset_id
               and "/" not in self.reporting_asset_id
               and type(self.source) is QualifiedMiniBundle and type(self.risk_interval) is DataIntervalV1
               and self.risk_interval.start_ns >= self.clock_origin_ns
               and type(self.binding) is PointRiskSourceBindingV1,
               "BAR1M_COLLATERAL_FX", "collateral_fx", "declare the pair, exact source and FX interval")
        self.binding.__post_init__()
        requirement = self.binding.requirement
        _check(requirement.kind == "fx"
               and requirement.instrument_id == f"{self.asset_id}/{self.reporting_asset_id}",
               "BAR1M_COLLATERAL_FX", "collateral_fx.binding",
               "qualified point identity must name this collateral/reporting pair")


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MCloseInputsV1:
    """Keep supplied parent information separate from minute execution data.

    The clock origin maps UTC nanoseconds to the existing financial request's
    clocks by subtraction. Receipt assumptions are explicit for synthetic data.
    The default profile uses one cash-spot instrument and one parent close.
    The default uses the next trade minute. An explicit execution interval
    declares consecutive trade minutes beginning at the parent close.
    An explicit modeled path selects the private order of OHLC price touches.
    An explicit arrival policy binds in-minute orders to the eligible suffix
    of that path. The three segment durations describe the simulation model.
    The optional lifecycle policy admits ordinary GTC amend and cancel on
    that suffix. Active maintenance explicitly selects the isolated linear
    profile. Account, latency and size limits stay in their native owners.
    """

    parent_source: QualifiedMiniBundle
    parent_minutes: QualifiedMiniBundle
    execution_minutes: QualifiedMiniBundle
    parent_interval: DataIntervalV1
    instrument_id: str
    base_asset_id: str
    quote_asset_id: str
    clock_origin_ns: int
    participation_ppm: int
    market_receipt_delay_ns: int
    parent_receipt_ns: int | None = None
    execution_interval: DataIntervalV1 | None = None
    modeled_path: Literal["OHLC", "OLHC"] | None = None
    modeled_arrival_policy: Literal["equal_thirds_v1"] | None = None
    modeled_lifecycle_policy: Literal["native_limit_lifecycle_v1"] | None = None
    active_maintenance: Bar1MActiveMaintenanceInputsV1 | None = None
    cross_margin_pool_id: int | None = None
    cross_market: Bar1MCrossMarketInputsV1 | None = None
    additional_collateral_accounts: tuple[int, ...] = ()
    collateral_fx: Bar1MCollateralFXInputsV1 | None = None
    trading_accounts: tuple[int, int] | None = None
    third_market: Bar1MCrossMarketInputsV1 | None = None

    def __post_init__(self):
        for name in ("parent_source", "parent_minutes", "execution_minutes"):
            _check(type(getattr(self, name)) is QualifiedMiniBundle, "INVALID_SCHEMA", name,
                   "expected an exact byte-owned qualified mini bundle")
        _check(type(self.parent_interval) is DataIntervalV1, "INVALID_SCHEMA", "parent_interval",
               "expected an explicit UTC parent interval")
        if self.execution_interval is not None:
            _check(type(self.execution_interval) is DataIntervalV1, "INVALID_SCHEMA", "execution_interval",
                   "expected an explicit UTC execution interval")
            _check(self.execution_interval.start_ns == self.parent_interval.end_ns,
                   "BAR1M_EXECUTION_INTERVAL", "execution_interval", "must begin at the UTC parent close")
        if self.modeled_path is not None:
            _check(type(self.modeled_path) is str and self.modeled_path in ("OHLC", "OLHC"),
                   "BAR1M_MODELED_PATH", "modeled_path", "select an explicit OHLC or OLHC path")
        arrival_policy = getattr(self, "modeled_arrival_policy", None)
        if arrival_policy is not None:
            _check(type(arrival_policy) is str and arrival_policy == "equal_thirds_v1"
                   and self.modeled_path is not None, "BAR1M_MODELED_ARRIVAL_POLICY",
                   "modeled_arrival_policy", "equal_thirds_v1 requires an explicit modeled path")
        lifecycle_policy = getattr(self, "modeled_lifecycle_policy", None)
        if lifecycle_policy is not None:
            _check(type(lifecycle_policy) is str and lifecycle_policy == MODELED_BAR_PATH_LIFECYCLE_POLICY
                   and arrival_policy == "equal_thirds_v1" and self.modeled_path in ("OHLC", "OLHC"),
                   "BAR1M_MODELED_LIFECYCLE_POLICY", "modeled_lifecycle_policy",
                   "native_limit_lifecycle_v1 requires equal_thirds_v1 and an explicit OHLC or OLHC path")
        active = getattr(self, "active_maintenance", None)
        if active is not None:
            _check(type(active) is Bar1MActiveMaintenanceInputsV1 and lifecycle_policy is not None
                   and self.execution_interval is not None, "BAR1M_RISK_SCOPE", "active_maintenance",
                   "active maintenance requires the declared path lifecycle and finite execution interval")
            active.__post_init__()
        pool = getattr(self, "cross_margin_pool_id", None)
        if pool is not None:
            _integer(pool, "cross_margin_pool_id", maximum=(1 << 64) - 1)
            _check(active is not None, "BAR1M_CROSS_MARGIN_SCOPE", "cross_margin_pool_id",
                   "a shared gross pool requires the active native maintenance profile")
        additional = getattr(self, "additional_collateral_accounts", ())
        _check(type(additional) is tuple and len(additional) <= MAX_BAR1M_POOL_ACCOUNTS - 2
               and all(type(account) is int and 0 <= account < 1 << 32 for account in additional)
               and len(set(additional)) == len(additional) and (not additional or pool is not None),
               "BAR1M_CROSS_MARGIN_SCOPE", "additional_collateral_accounts",
               "declare at most two additional collateral-only accounts in a shared pool")
        _check(active is None or getattr(active, "pooled_priority", None) is None or pool is not None,
               "BAR1M_RISK_PRIORITY", "pooled_priority", "arrival priority requires one declared shared pool")
        cross = getattr(self, "cross_market", None)
        if cross is not None:
            _check(type(cross) is Bar1MCrossMarketInputsV1 and pool is not None,
                   "BAR1M_CROSS_MARGIN_SCOPE", "cross_market", "two-market input requires the declared shared pool")
            cross.__post_init__()
            _check(cross.instrument_id != self.instrument_id
                   and cross.base_asset_id not in (self.base_asset_id, self.quote_asset_id)
                   and any(row.requirement.kind == "mark" and row.native_id == 1
                           for row in cross.mark_points.bindings)
                   and cross.mark_points.clock_origin_ns == self.clock_origin_ns,
                   "BAR1M_CROSS_MARKET_SOURCE", "cross_market", "declare distinct market identities and common clocks")
        traders = getattr(self, "trading_accounts", None)
        if traders is not None:
            _check(cross is not None and type(traders) is tuple and len(traders) == 2
                   and all(type(account) is int and 0 <= account < 1 << 32 for account in traders)
                   and traders[0] != traders[1] and not set(traders).intersection(additional),
                   "BAR1M_CROSS_MARGIN_SCOPE", "trading_accounts",
                   "declare the two distinct trading accounts of the cross-market pool")
        third = getattr(self, "third_market", None)
        if third is not None:
            _check(type(third) is Bar1MCrossMarketInputsV1 and traders is not None,
                   "BAR1M_CROSS_MARKET_SOURCE", "third_market", "the third market requires two trading accounts")
            third.__post_init__()
            quotes = {self.quote_asset_id, cross.quote_asset_id, third.quote_asset_id}
            _check(None not in quotes and len(quotes) == 3
                   and third.instrument_id not in (self.instrument_id, cross.instrument_id)
                   and third.mark_points.clock_origin_ns == self.clock_origin_ns
                   and any(row.requirement.kind == "mark" and row.native_id == 2
                           for row in third.mark_points.bindings),
                   "BAR1M_CROSS_MARKET_SOURCE", "third_market",
                   "bind a distinct third market, settlement and mark on the common clock")
        collateral_fx = getattr(self, "collateral_fx", None)
        if collateral_fx is not None:
            _check(type(collateral_fx) is Bar1MCollateralFXInputsV1 and cross is not None and traders is None
                   and cross.quote_asset_id is not None and collateral_fx.clock_origin_ns == self.clock_origin_ns
                   and collateral_fx.risk_interval.start_ns <= self.execution_interval.start_ns
                   and collateral_fx.risk_interval.end_ns == self.execution_interval.end_ns
                   and not {collateral_fx.asset_id, collateral_fx.reporting_asset_id} & {
                       self.base_asset_id, self.quote_asset_id, cross.base_asset_id, cross.quote_asset_id},
                   "BAR1M_COLLATERAL_FX", "collateral_fx",
                   "declare one distinct collateral pair on the two-settlement execution interval")
            collateral_fx.__post_init__()
        for name in ("instrument_id", "base_asset_id", "quote_asset_id"):
            require_identifier(getattr(self, name), name)
        _check(self.base_asset_id != self.quote_asset_id, "MARKET_ASSET_MISMATCH", "quote_asset_id",
               "execution requires distinct base and quote assets")
        _instant(self.clock_origin_ns, "clock_origin_ns")
        _check(self.clock_origin_ns <= self.parent_interval.start_ns, "INVALID_TIMESTAMP", "clock_origin_ns",
               "clock origin must be at or before the parent opening")
        _integer(self.participation_ppm, "participation_ppm", maximum=1_000_000)
        _integer(self.market_receipt_delay_ns, "market_receipt_delay_ns", maximum=(1 << 63) - 1)
        if self.parent_receipt_ns is not None:
            _instant(self.parent_receipt_ns, "parent_receipt_ns")


__all__ = ["Bar1MCloseInputsV1", "Bar1MCrossMarketInputsV1", "Bar1MActiveMaintenanceInputsV1",
           "Bar1MExecutableQuoteV1", "Bar1MFundingInputsV1", "Bar1MPooledMaintenancePriorityV1",
           "Bar1MCollateralFXInputsV1"]
