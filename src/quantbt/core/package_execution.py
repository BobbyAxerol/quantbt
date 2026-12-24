"""Q121-11 immutable package intent; no scheduling or financial computation.

The native carry/account authority owns resource availability, admission, fills,
fees, obligations and recovery. Ordinary policies never imply atomic execution;
the atomic profiles below are explicitly bounded modeled contracts.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction
from itertools import chain
from math import isfinite
from typing import TYPE_CHECKING

from .carry import CarryEvent
from .order_execution import (
    OrderExecutionCommand, _I64_MAX, _I64_MIN, _U16_MAX, _U32_MAX,
    _choice, _decimal, _event, _integer, _tuple,
)
from .product_lifecycle import ProductFactor

if TYPE_CHECKING:
    from .package_events import PackageHedgeUpdate, PackageQuote, PackageRiskUpdate
    from .package_parent_control import PackageParentControlPlanV1

__all__ = [
    "PackageResource", "PackageTrade", "PackageFinancial", "PackageHedge",
    "PackagePlan", "PackageExecutionBundle", "PackageExecutionBundleV2",
    "PackageCashBudgetV1", "PackageExecutionBundleV3",
]

SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY = "sim_account_atomic_multi_currency"
PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY = "order_package_atomic_multi_currency_v1"
SIM_ACCOUNT_ATOMIC_NET_OUTPUT = "sim_account_atomic_net_output"
PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY = "order_package_atomic_net_output_v1"

_POLICIES = (
    "sequential", "concurrent", "hedge_after_primary", "sim_account_atomic",
    "modeled_native_spread", "modeled_rfq", SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
    SIM_ACCOUNT_ATOMIC_NET_OUTPUT,
)
_ATOMIC_POLICIES = (
    "sim_account_atomic", "modeled_native_spread", "modeled_rfq", SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
    SIM_ACCOUNT_ATOMIC_NET_OUTPUT,
)
_RECOVERY_POLICIES = ("abandon", "retry", "hedge", "unwind")
_CARRY_PAYLOADS = {
    "borrow": ("account", "currency", "count"),
    "accrue": ("account", "currency", "flag"),
    "repay": ("account", "currency", "count", "flag", "flag"),
    "recall": ("account", "currency"),
    "transfer_request": ("account", "account", "currency", "count"),
    "transfer_credit": ("reference_id", "count"),
    "transfer_return": ("reference_id", "count"),
    "redeem_request": (
        "account", "currency", "currency", "count", "expires_at", "capacity", "minimum",
    ),
    "redeem_accept": ("reference_id", "count"),
    "redeem_payment": ("reference_id", "count"),
    "redeem_cancel": ("reference_id",),
    "claim_payment": ("reference_id", "count"),
}
_PAYLOAD_BOUNDS = {
    "account": (0, _U32_MAX), "currency": (0, _U16_MAX),
    "count": (1, _I64_MAX), "flag": (0, 1), "reference_id": (0, _I64_MAX),
    "expires_at": (_I64_MIN, _I64_MAX), "capacity": (0, _I64_MAX),
    "minimum": (0, _I64_MAX),
}


def _boolean(value: object, name: str) -> None:
    if type(value) is not bool:
        raise TypeError(f"{name} must be bool")


def _record(value: object, name: str, record_type: type) -> None:
    if type(value) is not record_type:
        raise TypeError(f"{name} must be a {record_type.__name__} record")


def _integers(value: object, name: str, maximum: int, *, high: int = _I64_MAX) -> None:
    _tuple(value, name, int, maximum)
    for item in value:
        _integer(item, name, high=high)


def _finite(value: object, name: str) -> None:
    if type(value) not in (int, float):
        raise TypeError(f"{name} must be a Python int or float, not bool")
    try:
        finite = isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{name} must be finite")


def _node(record: PackageTrade | PackageFinancial) -> None:
    _integer(record.node_id, "node_id")
    _integers(record.after, "after", 64, high=(1 << 64) - 1)
    if len(set(record.after)) != len(record.after):
        raise ValueError("after must contain distinct dependencies")
    if record.node_id in record.after:
        raise ValueError("a node cannot depend on itself")
    _integer(record.not_before, "not_before", _I64_MIN, _I64_MAX)
    if record.resource is not None:
        _record(record.resource, "resource", PackageResource)
    _boolean(record.recovery, "recovery")


def _carry_event(event: CarryEvent) -> None:
    _record(event, "event", CarryEvent)
    _choice(event.kind, "event.kind", tuple(_CARRY_PAYLOADS))
    layout = _CARRY_PAYLOADS[event.kind]
    _tuple(event.payload, "event.payload", int, len(layout))
    if len(event.payload) != len(layout):
        raise ValueError("event.payload has an unsupported carry kind/payload shape")
    for value, name in zip(event.payload, layout):
        _integer(value, f"event.payload.{name}", *_PAYLOAD_BOUNDS[name])
    # Carry ingress defaults receipt to availability; preserve the template.
    _event(replace(event, received_at=(event.available_at if event.received_at is None
                                       else event.received_at)))
    _integer(event.source_sequence, "event.source_sequence", high=_I64_MAX)
    _integer(event.revision, "event.revision", high=_U32_MAX)
    _integers(event.causes, "event.causes", 16)
    _tuple(event.fees, "event.fees", tuple, 16)
    for fee in event.fees:
        _tuple(fee, "event.fees row", int, 3)
        if len(fee) != 3:
            raise ValueError("event.fees row needs currency, count, source_id")
        _integer(fee[0], "event.fees.currency", high=_U16_MAX)
        _integer(fee[1], "event.fees.count", _I64_MIN, _I64_MAX)
        _integer(fee[2], "event.fees.source_id", high=_I64_MAX)
    _decimal(event.rate, "event.rate", positive=event.kind == "redeem_request")
    _decimal(event.reference, "event.reference")
    if event.kind != "redeem_request" and not Decimal(event.rate).is_zero():
        raise ValueError("unused carry rate")
    if not Decimal(event.reference).is_zero():
        raise ValueError("unused carry reference")
    _choice(event.law, "event.law", ("per_period",))


def _factor(factor: ProductFactor) -> None:
    _record(factor, "factor", ProductFactor)
    _integer(factor.factor_id, "factor.factor_id", high=_I64_MAX)
    _choice(factor.unit, "factor.unit", ("price", "volatility", "time_year", "fx"))
    for name in ("economic_at", "available_at"):
        _integer(getattr(factor, name), f"factor.{name}", _I64_MIN, _I64_MAX)
    if factor.economic_at > factor.available_at:
        raise ValueError("factor economic_at must not exceed available_at")
    _integer(factor.maximum_age_ns, "factor.maximum_age_ns", high=_I64_MAX)
    _boolean(factor.smooth, "factor.smooth")
    for name in ("fx_d1", "fx_d2", "mark_d1", "mark_d2"):
        values = getattr(factor, name)
        _tuple(values, f"factor.{name}", object)
        for value in values:
            if value is not None:
                _finite(value, f"factor.{name}")
    if len(factor.fx_d1) != len(factor.fx_d2) or len(factor.mark_d1) != len(factor.mark_d2):
        raise ValueError("factor derivative dimensions must match")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageResource:
    """Bound an allocation of one ancestor's actual available net output.

    Fractions are exact positive uint32 ratios no greater than one. A count cap
    is not an advance credit or a guarantee that this resource will be produced.
    """

    from_node: int
    account: int
    currency: int
    maximum_count: int
    numerator: int = 1
    denominator: int = 1

    def __post_init__(self) -> None:
        _integer(self.from_node, "from_node")
        _integer(self.account, "account", high=_U32_MAX)
        _integer(self.currency, "currency", high=_U16_MAX)
        _integer(self.maximum_count, "maximum_count", 1, _I64_MAX)
        _integer(self.numerator, "numerator", 1, _U32_MAX)
        _integer(self.denominator, "denominator", 1, _U32_MAX)
        if self.numerator > self.denominator:
            raise ValueError("resource fraction must not exceed one")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageTrade:
    node_id: int
    command: OrderExecutionCommand
    after: tuple[int, ...] = ()
    not_before: int = 0
    resource: PackageResource | None = None
    recovery: bool = False

    def __post_init__(self) -> None:
        _node(self)
        _record(self.command, "command", OrderExecutionCommand)
        if self.command.action != "place":
            raise ValueError("command template must be a place command")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageFinancial:
    """An existing endogenous carry action, never a second posting authority.

    reference_node, when supplied, identifies an explicit ancestor. Native
    execution resolves its actual obligation identity, not a predicted event ID.
    """

    node_id: int
    event: CarryEvent
    after: tuple[int, ...] = ()
    not_before: int = 0
    resource: PackageResource | None = None
    reference_node: int | None = None
    recovery: bool = False

    def __post_init__(self) -> None:
        _node(self)
        _carry_event(self.event)
        if self.reference_node is not None:
            _integer(self.reference_node, "reference_node")
            if self.reference_node == self.node_id:
                raise ValueError("reference_node cannot reference itself")
            if _CARRY_PAYLOADS[self.event.kind][0] != "reference_id":
                raise ValueError("reference_node requires an obligation-reference carry kind")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageHedge:
    node_id: int
    factor: ProductFactor
    risk_currency: int
    target: float
    tolerance: float
    exposure_per_lot: float
    maximum_lots: int

    def __post_init__(self) -> None:
        _integer(self.node_id, "node_id")
        _factor(self.factor)
        _integer(self.risk_currency, "risk_currency", high=_U16_MAX)
        for name in ("target", "tolerance", "exposure_per_lot"):
            _finite(getattr(self, name), name)
        if self.tolerance < 0:
            raise ValueError("tolerance must be nonnegative")
        if self.exposure_per_lot == 0:
            raise ValueError("exposure_per_lot must be nonzero")
        _integer(self.maximum_lots, "maximum_lots", 1, _I64_MAX)


def _ancestors(nodes: tuple[PackageTrade | PackageFinancial, ...]) -> dict[int, set[int]]:
    by_id = {node.node_id: node for node in nodes}
    if len(by_id) != len(nodes):
        raise ValueError("nodes must have unique node_id identities")
    if any(dependency not in by_id for node in nodes for dependency in node.after):
        raise ValueError("after dependencies must exist in the plan")
    ancestors: dict[int, set[int]] = {}
    pending = list(nodes)
    while pending:
        ready = [node for node in pending if all(key in ancestors for key in node.after)]
        if not ready:
            raise ValueError("package dependencies must form a DAG, not a cycle")
        for node in ready:
            lineage = set(node.after)
            for dependency in node.after:
                lineage.update(ancestors[dependency])
            ancestors[node.node_id] = lineage
            pending.remove(node)
    return ancestors


def _identities(plans: tuple[PackagePlan, ...]) -> None:
    task_ids: set[int] = set()
    ranges: dict[str, list[tuple[int, int]]] = {"command_id": [], "order_id": []}
    for plan in plans:
        spans = {
            "command_id": plan.maximum_steps + plan.maximum_attempts + 32,
            "order_id": plan.maximum_attempts + 2,
        }
        for node in plan.nodes:
            if type(node) is not PackageTrade:
                continue
            command = node.command
            if command.task_id in task_ids:
                raise ValueError("trades must have unique task_id identities")
            task_ids.add(command.task_id)
            for name, intervals in ranges.items():
                base = getattr(command, name)
                end = base + spans[name]
                _integer(base, name, high=_I64_MAX)
                if end > _I64_MAX:
                    raise ValueError(f"{name} reserved range must fit int64")
                if any(base <= high and low <= end for low, high in intervals):
                    raise ValueError(f"trades must have nonoverlapping {name} reserved ranges")
                intervals.append((base, end))


@dataclass(frozen=True, slots=True, kw_only=True)
class PackagePlan:
    """A bounded DAG with explicit policy, account and recovery intent.

    Trade commands reserve [command_id, command_id + maximum_steps +
    maximum_attempts + 32] for cumulative-step cancel/control commands. Orders
    reserve [order_id, order_id + maximum_attempts + 2]. Both intervals are closed
    and exclusive to each trade, even across disjoint lifetimes; no dynamic
    global IDs are allocated here.
    Resource fractions share a budget by (from_node, account, currency), including
    recovery branches. Model/profile/quote eligibility remains native-owned.
    """

    package_id: int
    profile_revision: int
    account: int
    starts_at: int
    deadline_at: int
    policy: str
    nodes: tuple[PackageTrade | PackageFinancial, ...]
    locus: str = "client"
    maximum_steps: int = 256
    maximum_attempts: int = 4
    retry_delay_ns: int = 1
    recovery_policy: str = "abandon"
    hedge: PackageHedge | None = None
    target_units: int = 1
    net_limit_count: int | None = None
    net_currency: int | None = None
    fees_included: bool = False
    sweep_currency: int | None = None
    risk_recovery: bool = False

    def __post_init__(self) -> None:
        _integer(self.package_id, "package_id")
        _integer(self.profile_revision, "profile_revision")
        _integer(self.account, "account", high=_U32_MAX)
        for name in ("starts_at", "deadline_at"):
            _integer(getattr(self, name), name, _I64_MIN, _I64_MAX)
        if self.starts_at >= self.deadline_at:
            raise ValueError("starts_at must precede deadline_at")
        _choice(self.policy, "policy", _POLICIES)
        _choice(self.locus, "locus", ("client", "native"))
        _choice(self.recovery_policy, "recovery_policy", _RECOVERY_POLICIES)
        _integer(self.maximum_steps, "maximum_steps", 1, 4096)
        _integer(self.maximum_attempts, "maximum_attempts", 1, 32)
        _integer(self.retry_delay_ns, "retry_delay_ns", 1, _I64_MAX)
        if self.deadline_at + self.retry_delay_ns > _I64_MAX:
            raise ValueError("deadline_at + retry_delay_ns must fit int64")
        _integer(self.target_units, "target_units", 1, _I64_MAX)
        _boolean(self.fees_included, "fees_included")
        _boolean(self.risk_recovery, "risk_recovery")
        if self.net_limit_count is not None:
            _integer(self.net_limit_count, "net_limit_count", _I64_MIN, _I64_MAX)
        for name in ("net_currency", "sweep_currency"):
            if getattr(self, name) is not None:
                _integer(getattr(self, name), name, high=_U16_MAX)
        if (self.net_limit_count is None) != (self.net_currency is None):
            raise ValueError("net_limit_count and net_currency must be supplied together")
        if self.policy in ("modeled_native_spread", "modeled_rfq") and self.net_limit_count is None:
            raise ValueError("modeled spread/RFQ requires explicit net_limit_count and net_currency")
        _tuple(self.nodes, "nodes", object, 64)
        if not self.nodes:
            raise ValueError("nodes must be nonempty")
        if any(type(node) not in (PackageTrade, PackageFinancial) for node in self.nodes):
            raise TypeError("nodes must be PackageTrade or PackageFinancial records")
        ancestors = _ancestors(self.nodes)
        allocations: dict[tuple[int, int, int], Fraction] = {}
        for node in self.nodes:
            if node.not_before >= self.deadline_at:
                raise ValueError("node not_before must precede deadline_at")
            if type(node) is PackageTrade:
                if node.command.account != self.account:
                    raise ValueError("trade account must match plan account")
                if (node.command.tif == "gtd"
                        and node.command.expires_at <= max(self.starts_at, node.not_before)):
                    raise ValueError("command expires_at must follow its earliest submission")
            else:
                if (_CARRY_PAYLOADS[node.event.kind][0] == "account"
                        and node.event.payload[0] != self.account):
                    raise ValueError("financial account must match plan account")
                if (node.reference_node is not None
                        and node.reference_node not in ancestors[node.node_id]):
                    raise ValueError("reference_node must be an ancestor on an explicit dependency path")
            resource = node.resource
            if resource is not None:
                if resource.account != self.account:
                    raise ValueError("resource account must match plan account")
                if resource.from_node not in ancestors[node.node_id]:
                    raise ValueError("resource.from_node must be an ancestor on an explicit dependency path")
                key = (resource.from_node, resource.account, resource.currency)
                total = allocations.get(key, Fraction()) + Fraction(resource.numerator, resource.denominator)
                if total > 1:
                    raise ValueError("resource fractions oversubscribe source account/currency output")
                allocations[key] = total
        if self.hedge is not None:
            _record(self.hedge, "hedge", PackageHedge)
            if self.policy != "hedge_after_primary":
                raise ValueError("hedge requires policy='hedge_after_primary'")
            if not any(type(node) is PackageTrade and node.node_id == self.hedge.node_id
                       for node in self.nodes):
                raise ValueError("hedge node_id must reference a trade in the plan")
        elif self.policy == "hedge_after_primary" or self.recovery_policy == "hedge":
            raise ValueError("hedge policy requires an explicit hedge mandate")
        if self.policy in _ATOMIC_POLICIES:
            if self.hedge is not None or any(
                type(node) is not PackageTrade
                or (node.resource is not None and self.policy != SIM_ACCOUNT_ATOMIC_NET_OUTPUT)
                or node.command.demand_unit != "lots" for node in self.nodes
            ):
                raise ValueError("atomic policies require lot-based trades without hedge or financial nodes")
        if self.policy == SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY and (
                len(self.nodes) != 3
                or self.net_currency is not None
                or self.sweep_currency is not None
                or self.fees_included
                or self.recovery_policy not in ("abandon", "retry")
                or any(node.after or node.recovery or node.command.reduce_only or node.command.post_only
                       for node in self.nodes)
        ):
            raise ValueError("multi-currency atomic requires three independent fixed-lot trades and no scalar net or sweep")
        if self.policy == SIM_ACCOUNT_ATOMIC_NET_OUTPUT:
            _validate_atomic_net_output(self, ancestors)
        _identities((self,))


def _validate_atomic_net_output(plan: PackagePlan, ancestors: dict[int, set[int]]) -> None:
    if (
        len(plan.nodes) != 3 or plan.locus != "native"
        or plan.target_units != 1 or plan.maximum_attempts != 1 or plan.maximum_steps < 3
        or plan.recovery_policy != "abandon" or plan.risk_recovery
        or plan.net_currency is not None or plan.sweep_currency is not None or plan.fees_included
    ):
        raise ValueError("atomic net output requires one native attempt at a three-leg cycle")
    chain = sorted(plan.nodes, key=lambda node: len(ancestors[node.node_id]))
    for index, node in enumerate(chain):
        if (
            node.recovery or node.command.style != "limit"
            or node.command.reduce_only or node.command.post_only
        ):
            raise ValueError("atomic net output requires ordinary lot-based limit trades")
        resource = node.resource
        if index == 0:
            if node.after or resource is not None:
                raise ValueError("atomic net output must start from a fixed-lot entry")
            continue
        previous = chain[index - 1].node_id
        if (
            node.after != (previous,) or resource is None or resource.from_node != previous
            or (resource.numerator, resource.denominator) != (1, 1)
        ):
            raise ValueError("atomic net output must consume the previous leg's net output")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageExecutionBundle:
    """Schema-one plans and supplied facts; tuples are kept as supplied.

    Plans sharing ``starts_at`` run in ``package_id`` order, not tuple order.
    At most 100000 external facts share the order/carry event budget. Quotes
    bind only modeled spread/RFQ plans and never substitute independent books.
    """

    plans: tuple[PackagePlan, ...]
    quotes: tuple[PackageQuote, ...] = ()
    risk_updates: tuple[PackageRiskUpdate, ...] = ()
    hedge_updates: tuple[PackageHedgeUpdate, ...] = ()
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        _tuple(self.plans, "plans", PackagePlan, 64)
        for plan in self.plans:
            _record(plan, "plans", PackagePlan)
        if not self.plans:
            raise ValueError("plans must be nonempty")
        if len({plan.package_id for plan in self.plans}) != len(self.plans):
            raise ValueError("plans must have unique package_id identities")
        _identities(self.plans)
        from .package_events import PackageHedgeUpdate, PackageQuote, PackageRiskUpdate

        by_id = {plan.package_id: plan for plan in self.plans}
        events = []
        for name, record_type in (("quotes", PackageQuote), ("risk_updates", PackageRiskUpdate),
                                  ("hedge_updates", PackageHedgeUpdate)):
            values = getattr(self, name)
            _tuple(values, name, record_type, 100_000)
            for value in values:
                _record(value, name, record_type)
            events.extend(values)
        if len(events) > 100_000:
            raise ValueError("combined package facts exceed 100000 events")
        for quote in self.quotes:
            plan = by_id.get(quote.package_id)
            if plan is None or plan.policy not in ("modeled_native_spread", "modeled_rfq"):
                raise ValueError("quote must bind a modeled spread/RFQ plan")
            if (quote.account != plan.account or quote.profile_revision != plan.profile_revision
                    or quote.net_currency != plan.net_currency or quote.fees_included != plan.fees_included):
                raise ValueError("quote account/profile/currency/fee convention must match plan")
            if quote.ratios != tuple(node.command.side * node.command.demand_count for node in plan.nodes):
                raise ValueError("quote signed ratios must match side times fixed lots in plan-node order")
        for update in self.hedge_updates:
            plan = by_id.get(update.package_id)
            if plan is None or plan.policy != "hedge_after_primary" or not any(
                type(node) is PackageTrade and node.node_id == update.hedge.node_id for node in plan.nodes
            ):
                raise ValueError("hedge update must bind a hedge-after-primary trade node")
            original = plan.hedge
            if (update.revision <= plan.profile_revision or update.hedge.node_id != original.node_id
                    or update.hedge.factor.factor_id != original.factor.factor_id
                    or update.hedge.factor.unit != original.factor.unit
                    or update.hedge.risk_currency != original.risk_currency):
                raise ValueError("hedge update must advance revision and preserve node/factor/numeraire identity")
        identities = {}
        sources = {}
        for event in events:
            if event.event_id in identities and identities[event.event_id] != event:
                raise ValueError("conflicting package event_id")
            key = (event.source_id, event.source_sequence)
            if key in sources and sources[key] != event.event_id:
                raise ValueError("duplicate package source sequence")
            identities[event.event_id] = event
            sources[key] = event.event_id


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageExecutionBundleV2(PackageExecutionBundle):
    """Explicit parent-control scope; V1 fields and serialized shape stay intact.

    Commands share the supplied-fact budget and transport namespaces with all
    package observations. No clock here declares effectiveness or feedback.
    """

    parent_controls: PackageParentControlPlanV1
    schema_version: int = field(default=2, init=False)

    def __post_init__(self) -> None:
        from .package_parent_control import PackageParentControlPlanV1

        _integer(self.schema_version, "schema_version", 2, 2)
        _record(self.parent_controls, "parent_controls", PackageParentControlPlanV1)
        PackageParentControlPlanV1.__post_init__(self.parent_controls)
        # Check the combined cap before the legacy validator copies facts.
        for name in ("quotes", "risk_updates", "hedge_updates"):
            _tuple(getattr(self, name), name, object, 100_000)
        commands = self.parent_controls.commands
        if len(self.quotes) + len(self.risk_updates) + len(self.hedge_updates) + len(commands) > 100_000:
            raise ValueError("combined package facts exceed 100000 events")
        PackageExecutionBundle.__post_init__(self)
        by_id = {plan.package_id: plan for plan in self.plans}
        for command in commands:
            plan = by_id.get(command.package_id)
            if (plan is None or plan.policy not in _ATOMIC_POLICIES
                    or plan.policy in (SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, SIM_ACCOUNT_ATOMIC_NET_OUTPUT)):
                raise ValueError("parent control must bind a known atomic package plan")
            if command.account != plan.account:
                raise ValueError("parent control account must match package plan")
            if command.economic_at < plan.starts_at or command.received_at >= plan.deadline_at:
                raise ValueError("parent control request must be at or after starts_at and before deadline_at")
        identities = {}
        sources = {}
        for event in chain(self.quotes, self.risk_updates, self.hedge_updates, commands):
            if event.event_id in identities and identities[event.event_id] != event:
                raise ValueError("conflicting package event_id")
            key = (event.source_id, event.source_sequence)
            if key in sources and sources[key] != event.event_id:
                raise ValueError("duplicate package source sequence")
            identities[event.event_id] = event
            sources[key] = event.event_id


PACKAGE_CASH_BUDGET_CAPABILITY = "order_package_cash_budget_v1"


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageCashBudgetV1:
    """One internal cash ceiling over named package orders in a physical wallet.

    Counts use the wallet currency quantum. Scopes may overlap, and a proposal
    has to fit each applicable ceiling. Actual order cash flows and live
    holds consume capacity. The ceiling itself grants no physical funds.
    """

    scope_id: int
    account: int
    currency: int
    maximum_count: int
    package_ids: tuple[int, ...]

    def __post_init__(self) -> None:
        _integer(self.scope_id, "scope_id", 1)
        _integer(self.account, "account", high=_U32_MAX)
        _integer(self.currency, "currency", high=_U16_MAX)
        _integer(self.maximum_count, "maximum_count", 1, _I64_MAX)
        _tuple(self.package_ids, "package_ids", int, 64)
        for package_id in self.package_ids:
            _integer(package_id, "package_id")
        if not self.package_ids or len(set(self.package_ids)) != len(self.package_ids):
            raise ValueError("cash budget requires distinct nonempty package_ids")


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageExecutionBundleV3(PackageExecutionBundle):
    """Modeled package order admission with explicit internal cash ceilings."""

    cash_budgets: tuple[PackageCashBudgetV1, ...]
    schema_version: int = field(default=3, init=False)

    def __post_init__(self) -> None:
        _integer(self.schema_version, "schema_version", 3, 3)
        _tuple(self.cash_budgets, "cash_budgets", PackageCashBudgetV1, 64)
        PackageExecutionBundle.__post_init__(self)
        plans = {plan.package_id: plan for plan in self.plans}
        scope_ids = set()
        for budget in self.cash_budgets:
            _record(budget, "cash_budgets", PackageCashBudgetV1)
            PackageCashBudgetV1.__post_init__(budget)
            if budget.scope_id in scope_ids:
                raise ValueError("duplicate cash budget scope_id")
            scope_ids.add(budget.scope_id)
            for package_id in budget.package_ids:
                plan = plans.get(package_id)
                if plan is None or plan.account != budget.account or plan.policy in _ATOMIC_POLICIES:
                    raise ValueError("cash budget requires a modeled non-atomic package in the same account")
        if not scope_ids:
            raise ValueError("cash_budgets must be nonempty")
