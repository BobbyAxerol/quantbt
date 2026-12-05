"""Q121-08 immutable inputs for native CarrySession order actions.

This modeled profile is not a venue specification. IDs are numeric; prices and
quantities are integer ticks/lots, money is native-currency quantum counts, and
decimal strings retain their original spelling. All timestamps are signed int64
UTC nanoseconds. Collection inputs must be tuples, not mutable lists.

Only cold structural validation lives here. Native code owns admission, matching,
rounding, reservations, accounting, command retries and received-fact projection.
Native capability checks guard FinancialReplayRequest integration; public-route
promotion and actual callback certification remain separate gates.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Literal, TYPE_CHECKING
from ..contracts.numeric import validate_rate

if TYPE_CHECKING:
    from .package_execution import PackageExecutionBundle, PackageExecutionBundleV2, PackageExecutionBundleV3
    from .order_algorithms import ExecutionAlgorithmBundle
    from .order_close_all import ExecutionAlgorithmBundleV2
    from .liquidity_execution import LiquidityExecutionBundle, SyntheticDepthStpBundleV1
    from .risk import RiskRequest
    from .order_execution_rules import OrderExecutionFeeProfile, OrderExecutionDefinition
    from .order_recorded import (OrderExecutionRecordedCorrectionBatchV1, OrderExecutionRecordedCorrectionGroupV1, OrderExecutionRecordedReport,
                                 OrderExecutionRecordedRestatementV2)
    from .order_risk_observations import OrderRiskObservationPlan, OrderRiskObservationPlanV2, RecordedOrderRiskObservationPlanV1
    from .order_business import OrderBusinessResponsePlan

__all__ = [
    "OrderExecutionProfile", "OrderExecutionInstrument", "OrderExecutionFee",
    "OrderExecutionCommand", "OrderExecutionScheduledCommand",
    "OrderExecutionOpportunity", "OrderExecutionBundle",
    "CampaignEntryOrderBundleV1",
]

CAMPAIGN_ENTRY_SLOTS_CAPABILITY = "order_campaign_entry_slots_v1"
FEEDBACK_POLICIES = ("SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK")

_I64_MIN, _I64_MAX = -(1 << 63), (1 << 63) - 1
_U16_MAX, _U32_MAX, _U64_MAX = (1 << 16) - 1, (1 << 32) - 1, (1 << 64) - 1
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _integer(value: object, name: str, low: int = 0, high: int = _U64_MAX) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be a Python int, not bool or float")
    if not low <= value <= high:
        raise ValueError(f"{name} must be in [{low}, {high}]")


def _choice(value: object, name: str, choices: tuple[str, ...]) -> None:
    if type(value) is not str or value not in choices:
        raise ValueError(f"{name} must be one of {choices}")


def _tuple(value: object, name: str, item_type: type, maximum: int | None = None) -> None:
    if type(value) is not tuple:
        raise TypeError(f"{name} must be an immutable tuple")
    if maximum is not None and len(value) > maximum:
        raise ValueError(f"{name} may contain at most {maximum} items")
    if any(not isinstance(item, item_type) for item in value):
        raise TypeError(f"{name} items must be {item_type.__name__} records")


def _decimal(value: object, name: str, *, positive: bool = False) -> None:
    if type(value) is not str:
        raise TypeError(f"{name} must be an exact decimal string")
    # Native ingress trims whitespace/underscores but never stores a float.
    text = value.strip().replace("_", "")
    if _DECIMAL.fullmatch(text) is None:
        raise ValueError(f"{name} must be a finite decimal string")
    number = validate_rate(text, allow_negative=True)
    if positive and number <= 0:
        raise ValueError(f"{name} must be strictly positive")


def _event(record: OrderExecutionScheduledCommand | OrderExecutionOpportunity) -> None:
    # The opt-in order profile reserves distinct setup/generated namespaces so
    # unseen suffix identities cannot change earlier generated event IDs.
    _integer(record.event_id, "event_id", high=(1 << 56) - 1)
    _integer(record.source_id, "source_id", 1, _I64_MAX)
    _integer(record.source_sequence, "source_sequence")
    for name in ("economic_at", "available_at", "received_at"):
        _integer(getattr(record, name), name, _I64_MIN, _I64_MAX)
    if not record.economic_at <= record.available_at <= record.received_at:
        raise ValueError("event times must satisfy economic_at <= available_at <= received_at")
    _integer(record.microstep, "microstep", high=_U32_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionProfile:
    """Bounded synthetic rules; latencies are nonnegative int64 nanoseconds.

    Native capacities are 4096 orders, 4096 reports/order, 1000000 reports total,
    and 256 commands/callback. Revision is a uint64 modeled-profile identity.
    """

    revision: int
    maximum_orders: int
    maximum_reports_per_order: int
    maximum_commands_per_callback: int
    submit_latency_ns: int
    cancel_latency_ns: int
    amend_latency_ns: int
    feedback_latency_ns: int
    report_mode: Literal["incremental", "cumulative"] = "incremental"

    def __post_init__(self) -> None:
        _choice(self.report_mode, "report_mode", ("incremental", "cumulative"))
        _integer(self.revision, "revision")
        _integer(self.maximum_orders, "maximum_orders", 1, 4096)
        _integer(self.maximum_reports_per_order, "maximum_reports_per_order", 1, 4096)
        _integer(self.maximum_commands_per_callback, "maximum_commands_per_callback", 1, 256)
        if self.maximum_orders * self.maximum_reports_per_order > 1_000_000:
            raise ValueError("maximum_orders * maximum_reports_per_order must not exceed 1000000")
        for name in ("submit_latency_ns", "cancel_latency_ns", "amend_latency_ns", "feedback_latency_ns"):
            _integer(getattr(self, name), name, high=_I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionFee:
    """Per-fill native fee rule; a negative rate is a signed rebate.

    Currency is uint32; native plan binding checks that the currency exists.
    minimum_count is nonnegative int64 in that currency, not a converted value.
    """

    currency: int
    basis: Literal["quote_notional", "base_quantity", "native_per_lot"]
    rate: str
    minimum_count: int

    def __post_init__(self) -> None:
        _integer(self.currency, "currency", high=_U32_MAX)
        _choice(self.basis, "basis", ("quote_notional", "base_quantity", "native_per_lot"))
        _decimal(self.rate, "rate")
        _integer(self.minimum_count, "minimum_count", high=_I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionInstrument:
    """Bind one of 256 symbols to a compiled financial-plan definition.

    Spot requires distinct uint16 base/quote IDs and no instrument ID. Position
    requires a uint32 instrument ID and no base/quote IDs. Positive exact grids
    define price ticks and quantity lots separately. Limits are inclusive int64;
    each role has at most 16 fee rules. Plan compatibility remains native-owned.
    """

    symbol: int
    definition_revision: int
    kind: Literal["spot", "position"]
    price_quantum: str
    quantity_quantum: str
    minimum_lots: int
    maximum_lots: int
    minimum_quote_notional_count: int
    base: int | None = None
    quote: int | None = None
    instrument: int | None = None
    lower_price_ticks: int | None = None
    upper_price_ticks: int | None = None
    maker_fees: tuple[OrderExecutionFee, ...] = ()
    taker_fees: tuple[OrderExecutionFee, ...] = ()

    def __post_init__(self) -> None:
        _integer(self.symbol, "symbol", high=255)
        _integer(self.definition_revision, "definition_revision")
        _choice(self.kind, "kind", ("spot", "position"))
        if self.kind == "spot":
            _integer(self.base, "base", high=_U16_MAX)
            _integer(self.quote, "quote", high=_U16_MAX)
            if self.base == self.quote or self.instrument is not None:
                raise ValueError("spot requires distinct base/quote and instrument=None")
        else:
            _integer(self.instrument, "instrument", high=_U32_MAX)
            if self.base is not None or self.quote is not None:
                raise ValueError("position requires base=None and quote=None")
        _decimal(self.price_quantum, "price_quantum", positive=True)
        _decimal(self.quantity_quantum, "quantity_quantum", positive=True)
        _integer(self.minimum_lots, "minimum_lots", 1, _I64_MAX)
        _integer(self.maximum_lots, "maximum_lots", self.minimum_lots, _I64_MAX)
        _integer(self.minimum_quote_notional_count, "minimum_quote_notional_count", high=_I64_MAX)
        for name in ("lower_price_ticks", "upper_price_ticks"):
            if getattr(self, name) is not None:
                _integer(getattr(self, name), name, 1, _I64_MAX)
        if (self.lower_price_ticks is not None and self.upper_price_ticks is not None
                and self.lower_price_ticks > self.upper_price_ticks):
            raise ValueError("lower_price_ticks must not exceed upper_price_ticks")
        for name in ("maker_fees", "taker_fees"):
            _tuple(getattr(self, name), name, OrderExecutionFee, 16)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionCommand:
    """One native command, with no irrelevant action fields silently ignored.

    Every action requires uint64 command/order IDs. Cancel permits no other
    fields. Amend requires revision_id and demand_unit/count; optional price_ticks
    changes the existing limit, and demand_count is the new TOTAL, never leaves.
    Place requires every field except price_ticks (limit only) and expires_at
    (GTD only). Task/revision IDs are uint64, account/symbol uint32, side +1 buy
    or -1 sell, and positive demand/price counts int64. Flags must be real bools.

    Quote-notional caps trade notional only; quote-fee-inclusive also caps positive
    quote fee debits. Base/third-currency fees never become quote spending here.
    Business acceptance, unknown IDs and unsupported combinations are native-owned.
    """

    command_id: int
    action: Literal["place", "cancel", "amend"]
    order_id: int
    task_id: int | None = None
    revision_id: int | None = None
    account: int | None = None
    symbol: int | None = None
    side: int | None = None
    style: Literal["market", "limit"] | None = None
    price_ticks: int | None = None
    tif: Literal["gtc", "ioc", "fok", "gtd"] | None = None
    expires_at: int | None = None
    demand_unit: Literal["lots", "quote_notional", "quote_fee_inclusive"] | None = None
    demand_count: int | None = None
    reduce_only: bool | None = None
    post_only: bool | None = None

    def __post_init__(self) -> None:
        _integer(self.command_id, "command_id")
        _integer(self.order_id, "order_id", high=_I64_MAX)
        _choice(self.action, "action", ("place", "cancel", "amend"))
        place_only = ("task_id", "account", "symbol", "side", "style", "tif",
                      "expires_at", "reduce_only", "post_only")
        if self.action != "place":
            forbidden = place_only
            if self.action == "cancel":
                forbidden += ("revision_id", "price_ticks", "demand_unit", "demand_count")
            for name in forbidden:
                if getattr(self, name) is not None:
                    raise ValueError(f"{name} is not valid for {self.action}")
            if self.action == "cancel":
                return
        _integer(self.revision_id, "revision_id")
        _choice(self.demand_unit, "demand_unit", ("lots", "quote_notional", "quote_fee_inclusive"))
        _integer(self.demand_count, "demand_count", 1, _I64_MAX)
        if self.price_ticks is not None:
            _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)
        if self.action == "amend":
            return
        _integer(self.task_id, "task_id")
        _integer(self.account, "account", high=_U32_MAX)
        _integer(self.symbol, "symbol", high=_U32_MAX)
        _integer(self.side, "side", -1, 1)
        if self.side == 0:
            raise ValueError("side must be -1 or +1")
        _choice(self.style, "style", ("market", "limit"))
        if (self.style == "limit") != (self.price_ticks is not None):
            raise ValueError("price_ticks is required exactly when style='limit'")
        _choice(self.tif, "tif", ("gtc", "ioc", "fok", "gtd"))
        if self.tif == "gtd":
            _integer(self.expires_at, "expires_at", _I64_MIN, _I64_MAX)
        elif self.expires_at is not None:
            raise ValueError("expires_at is only valid for tif='gtd'")
        for name in ("reduce_only", "post_only"):
            if type(getattr(self, name)) is not bool:
                raise TypeError(f"{name} must be bool for place")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionScheduledCommand:
    """Client submission with explicit identity and three distinct event times.

    Event IDs are below 2**56 (order profile); source IDs are nonzero int63,
    source sequences uint64 and microsteps uint32. Times satisfy economic <=
    available <= received; received_at is required, never inferred from latency.
    """

    command: OrderExecutionCommand
    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    microstep: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.command, OrderExecutionCommand):
            raise TypeError("command must be an OrderExecutionCommand")
        _event(self)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionOpportunity:
    """Shared bounded synthetic liquidity, not a prescribed financial fill.

    Identity/clocks follow ScheduledCommand. Liquidity ID is uint64, symbol
    uint32, side +1 buy/-1 sell, price ticks/lots positive int64, and maximum age
    nonnegative int64 nanoseconds. Native eligibility consumes the shared lots.
    The modeled opportunity is not an authoritative execution fact. Matching
    creates a new action at the exchange-known availability frontier; maximum
    age is measured since eligibility, not a calibrated observed-book quote age.
    Recorded executions retain their actual source times in their own contract.
    """

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    liquidity_id: int
    symbol: int
    side: int
    price_ticks: int
    lots: int
    role: Literal["maker", "taker"]
    maximum_age_ns: int
    microstep: int = 0

    def __post_init__(self) -> None:
        _event(self)
        _integer(self.liquidity_id, "liquidity_id")
        _integer(self.symbol, "symbol", high=_U32_MAX)
        _integer(self.side, "side", -1, 1)
        if self.side == 0:
            raise ValueError("side must be -1 or +1")
        _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)
        _integer(self.lots, "lots", 1, _I64_MAX)
        _choice(self.role, "role", ("maker", "taker"))
        _integer(self.maximum_age_ns, "maximum_age_ns", high=_I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionBundle:
    """Version-one cold inputs; native integration supplies CarrySession actions.

    Instruments contain 1..256 distinct symbols. Decision times are explicit
    client frontiers, not exchange-state getters. Input order is preserved;
    native clock ordering, event/retry identity and run capacities stay native.
    business_response_plan=None preserves the default modeled response authority.
    """

    profile: OrderExecutionProfile
    instruments: tuple[OrderExecutionInstrument, ...]
    scheduled_commands: tuple[OrderExecutionScheduledCommand, ...] = ()
    opportunities: tuple[OrderExecutionOpportunity, ...] = ()
    decision_times: tuple[int, ...] = ()
    started_at: int = 0
    maximum_events: int = 65_536
    max_events_per_timestamp: int = 4_096
    max_microstep: int = 1_024
    initial_risk: RiskRequest | None = None
    risk_observation_plan: OrderRiskObservationPlan | OrderRiskObservationPlanV2 | RecordedOrderRiskObservationPlanV1 | None = None
    fee_profiles: tuple[OrderExecutionFeeProfile, ...] = ()
    definition_events: tuple[OrderExecutionDefinition, ...] = ()
    liquidity_bundle: LiquidityExecutionBundle | SyntheticDepthStpBundleV1 | None = None
    algorithm_bundle: ExecutionAlgorithmBundle | ExecutionAlgorithmBundleV2 | None = None
    package_bundle: PackageExecutionBundle | PackageExecutionBundleV2 | PackageExecutionBundleV3 | None = None
    recorded_reports: tuple[OrderExecutionRecordedReport | OrderExecutionRecordedRestatementV2
                            | OrderExecutionRecordedCorrectionGroupV1 | OrderExecutionRecordedCorrectionBatchV1, ...] = ()
    business_response_plan: OrderBusinessResponsePlan | None = None
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        from .order_algorithms import ExecutionAlgorithmBundle
        from .order_execution_rules import OrderExecutionFeeProfile, OrderExecutionDefinition
        from .liquidity_execution import (LiquidityExecutionBundle, MODELED_BAR_PATH_MAINTENANCE_FIDELITIES,
                                          SyntheticDepthStpBundleV1)
        from .order_recorded import (OrderExecutionRecordedCorrectionBatchV1, OrderExecutionRecordedCorrectionGroupV1,
                                     OrderExecutionRecordedReport)
        from .order_risk_observations import risk_observation_capability
        from .order_business import OrderBusinessResponsePlan
        from .order_recorded_algorithms import validate_bundle as validate_recorded_bundle
        if self.business_response_plan is not None and type(self.business_response_plan) is not OrderBusinessResponsePlan:
            raise TypeError("business_response_plan must be OrderBusinessResponsePlan")
        if self.risk_observation_plan is not None:
            if risk_observation_capability(self.risk_observation_plan) is None:
                raise TypeError("risk_observation_plan must be an exact supported order-risk observation plan")
            self.risk_observation_plan.validate_bundle(self)
        if type(self.recorded_reports) is not tuple or any(
            not isinstance(row, (OrderExecutionRecordedReport, OrderExecutionRecordedCorrectionGroupV1,
                                 OrderExecutionRecordedCorrectionBatchV1))
            for row in self.recorded_reports
        ):
            raise TypeError("recorded_reports must be an immutable tuple of recorded source facts")
        validate_recorded_bundle(self)
        liquidity_events = ()
        algorithm_events = ()
        package_events = ()
        if self.package_bundle is not None:
            from ._package_compatibility import validate_package_combinations
            package_events = validate_package_combinations(self)
        if self.algorithm_bundle is not None:
            if not isinstance(self.algorithm_bundle, ExecutionAlgorithmBundle):
                raise TypeError("algorithm_bundle must be an ExecutionAlgorithmBundle")
            algorithm_events = self.algorithm_bundle.observations
            for task in self.algorithm_bundle.tasks:
                if task.starts_at < self.started_at:
                    raise ValueError("algorithm starts_at must not precede order setup")
                if task.template.symbol not in {item.symbol for item in self.instruments}:
                    raise ValueError("algorithm symbol must bind an order instrument")
                for row in self.scheduled_commands:
                    command = row.command
                    if task.command_id_base <= command.command_id <= task.command_id_base + task.maximum_actions:
                        raise ValueError("scheduled command overlaps algorithm command range")
                    if command.action == "place" and task.template.order_id <= command.order_id <= task.template.order_id + task.maximum_actions:
                        raise ValueError("scheduled place overlaps algorithm child range")
                    if command.action == "amend" and task.template.order_id <= command.order_id <= task.template.order_id + task.maximum_actions:
                        raise ValueError("external algorithm child amendment unsupported; policy owns revisions")
        if self.liquidity_bundle is not None:
            if not isinstance(self.liquidity_bundle, LiquidityExecutionBundle):
                raise TypeError("liquidity_bundle must be a LiquidityExecutionBundle")
            if self.opportunities and self.liquidity_bundle.profile.fidelity not in MODELED_BAR_PATH_MAINTENANCE_FIDELITIES:
                raise ValueError("liquidity_bundle cannot mix with legacy opportunities")
            if type(self.liquidity_bundle) is SyntheticDepthStpBundleV1 and self.package_bundle is not None:
                from .package_execution import _ATOMIC_POLICIES

                if any(plan.policy in _ATOMIC_POLICIES for plan in self.package_bundle.plans):
                    raise ValueError("synthetic depth STP cannot combine with atomic package matching")
            liquidity_events = self.liquidity_bundle.events
        _tuple(self.fee_profiles, "fee_profiles", OrderExecutionFeeProfile, 16)
        _tuple(self.definition_events, "definition_events", OrderExecutionDefinition, 4096)
        _integer(self.maximum_events, "maximum_events", 1, 1_000_000)
        _integer(self.max_events_per_timestamp, "max_events_per_timestamp", 1, 1_000_000)
        _integer(self.max_microstep, "max_microstep", 0, _U32_MAX)
        if self.initial_risk is not None:
            from .risk import RiskRequest
            if not isinstance(self.initial_risk, RiskRequest):
                raise TypeError("initial_risk must be a RiskRequest")
            if self.initial_risk.frame.as_of != self.started_at:
                raise ValueError("initial_risk frontier must equal started_at, not final-report as_of")
        if not isinstance(self.profile, OrderExecutionProfile):
            raise TypeError("profile must be an OrderExecutionProfile")
        _tuple(self.instruments, "instruments", OrderExecutionInstrument, 256)
        if not self.instruments or len({item.symbol for item in self.instruments}) != len(self.instruments):
            raise ValueError("instruments must contain 1..256 distinct symbols")
        _tuple(self.scheduled_commands, "scheduled_commands", OrderExecutionScheduledCommand)
        _tuple(self.opportunities, "opportunities", OrderExecutionOpportunity)
        _tuple(self.decision_times, "decision_times", int)
        business_events = (1 + len(self.business_response_plan.responses)
                           if self.business_response_plan is not None else 0)
        if 1 + business_events + (self.risk_observation_plan is not None) + len(self.recorded_reports) + (self.package_bundle is not None) + len(package_events) + (self.liquidity_bundle is not None) + (self.algorithm_bundle is not None) + len(algorithm_events) + len(liquidity_events) + len(self.fee_profiles) + len(self.definition_events) + len(self.scheduled_commands) + len(self.opportunities) + len(self.decision_times) > self.maximum_events:
            raise ValueError("order inputs exceed maximum_events before generated events")
        _integer(self.started_at, "started_at", _I64_MIN, _I64_MAX)
        for instant in self.decision_times:
            _integer(instant, "decision_times item", self.started_at, _I64_MAX)
        if any(event.symbol not in {item.symbol for item in self.instruments} for event in liquidity_events):
            raise ValueError("liquidity event symbol must bind an order instrument")
        if any(event.symbol not in {item.symbol for item in self.instruments} for event in algorithm_events):
            raise ValueError("algorithm observation symbol must bind an order instrument")
        for events in (self.recorded_reports, self.scheduled_commands, self.opportunities, self.definition_events, liquidity_events, algorithm_events):
            if any(event.available_at < self.started_at for event in events):
                raise ValueError("event available_at must not precede started_at")
        if self.algorithm_bundle is not None:
            from ._order_close_all_validation import validate_bundle as validate_close_all_bundle
            validate_close_all_bundle(self)
            from ._order_algorithm_compatibility import validate_algorithm_combinations
            validate_algorithm_combinations(self)
        if self.business_response_plan is not None:
            self.business_response_plan.validate_bundle(self)


@dataclass(frozen=True, slots=True, kw_only=True)
class CampaignEntryOrderBundleV1(OrderExecutionBundle):
    """Exclusive modeled position route with a cap on concurrent campaigns.

    Each task_id identifies one campaign on the single bound account and
    position symbol. Its opening lots and close commitments share that key.
    Native staging owns slot admission before scheduling an order arrival.
    """

    maximum_entry_slots: int
    entry_side: Literal[-1, 1]

    def __post_init__(self) -> None:
        OrderExecutionBundle.__post_init__(self)
        _integer(self.maximum_entry_slots, "maximum_entry_slots", 1, self.profile.maximum_orders)
        _integer(self.entry_side, "entry_side", -1, 1)
        if self.entry_side == 0:
            raise ValueError("entry_side must be -1 or +1")
        if len(self.instruments) != 1 or self.instruments[0].kind != "position":
            raise ValueError("campaign slots require one position symbol")
        if (self.recorded_reports or self.algorithm_bundle is not None or self.package_bundle is not None
                or self.business_response_plan is not None or self.definition_events):
            raise ValueError("campaign slots require exclusive ordinary modeled order ownership")


def campaign_entry_capabilities(orders: OrderExecutionBundle | None) -> tuple[str, ...]:
    if type(orders) is CampaignEntryOrderBundleV1:
        return (CAMPAIGN_ENTRY_SLOTS_CAPABILITY,)
    return ()
