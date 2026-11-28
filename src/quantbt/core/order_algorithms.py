"""Q121-10 immutable policy inputs; no scheduling, matching or accounting.

Prices and distances use exact integer ticks or parts per million. Times are
signed int64 UTC nanoseconds. These records perform cold validation only; the
native session owns causal observations, order admission and actual executions.
Policy identity is independent of the stable task identity on its place template.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from ..contracts.contingent import allocate_targets_v1
from .order_contingent import ActualFillBracket, FillProfitTarget
from .order_execution import (
    OrderExecutionCommand, _I64_MAX, _I64_MIN, _U64_MAX, _choice, _event, _integer, _tuple,
)

__all__ = [
    "BboReference", "ProfitTarget", "TrailingDistance", "AlgorithmBbo",
    "AlgorithmChase", "AlgorithmSlicing", "AlgorithmBracket", "AlgorithmBracketV2", "AlgorithmTrailing",
    "FillProfitTarget", "ActualFillBracket",
    "ExecutionAlgorithmTask", "ExecutionAlgorithmObservation", "ExecutionAlgorithmBundle",
]

_MAXIMUM_LIFETIME_NS = 10**18
_MAXIMUM_ACTIONS = 4096
_SOURCES = ("last", "mark", "index")


def _boolean(value: object, name: str) -> None:
    if type(value) is not bool:
        raise TypeError(f"{name} must be bool")


def _record(value: object, name: str, record_type: type) -> None:
    if type(value) is not record_type:
        raise TypeError(f"{name} must be a {record_type.__name__} record")


def _records(value: object, name: str, record_type: type, maximum: int | None = None) -> None:
    _tuple(value, name, record_type, maximum)
    for item in value:
        _record(item, name, record_type)


@dataclass(frozen=True, slots=True, kw_only=True)
class BboReference:
    """General price level, never queue rank; no price is resolved here."""

    same_side: bool
    level: int
    offset_ticks: int
    maximum_age_ns: int
    resolve: Literal["decision", "arrival", "refresh"]

    def __post_init__(self) -> None:
        _boolean(self.same_side, "same_side")
        _integer(self.level, "level", 1, 1000)
        _integer(self.offset_ticks, "offset_ticks", _I64_MIN, _I64_MAX)
        _integer(self.maximum_age_ns, "maximum_age_ns", high=_I64_MAX)
        _choice(self.resolve, "resolve", ("decision", "arrival", "refresh"))


@dataclass(frozen=True, slots=True, kw_only=True)
class ProfitTarget:
    trigger_ticks: int
    limit_ticks: int
    lots: int

    def __post_init__(self) -> None:
        for name in ("trigger_ticks", "limit_ticks", "lots"):
            _integer(getattr(self, name), name, 1, _I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class TrailingDistance:
    kind: Literal["ticks", "ppm"]
    value: int

    def __post_init__(self) -> None:
        _choice(self.kind, "kind", ("ticks", "ppm"))
        _integer(self.value, "value", 1, 999_999 if self.kind == "ppm" else _I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class AlgorithmBbo:
    reference: BboReference
    kind: Literal["bbo"] = field(default="bbo", init=False)

    def __post_init__(self) -> None:
        _record(self.reference, "reference", BboReference)


@dataclass(frozen=True, slots=True, kw_only=True)
class AlgorithmChase:
    reference: BboReference
    cadence_ns: int
    max_attempts: int
    max_distance_ticks: int
    kind: Literal["chase"] = field(default="chase", init=False)

    def __post_init__(self) -> None:
        _record(self.reference, "reference", BboReference)
        _integer(self.cadence_ns, "cadence_ns", 1, _I64_MAX)
        _integer(self.max_attempts, "max_attempts", 1, _MAXIMUM_ACTIONS)
        _integer(self.max_distance_ticks, "max_distance_ticks", high=_I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class AlgorithmSlicing:
    """Visible child size counts in the template's unchanged demand unit."""

    child_count: int
    minimum_child_count: int
    cadence_ns: int
    twap: bool
    reference: BboReference | None = None
    random_seed: int | None = None
    kind: Literal["slicing"] = field(default="slicing", init=False)

    def __post_init__(self) -> None:
        if self.reference is not None:
            _record(self.reference, "reference", BboReference)
        _integer(self.child_count, "child_count", 1, _I64_MAX)
        _integer(self.minimum_child_count, "minimum_child_count", 1, self.child_count)
        _integer(self.cadence_ns, "cadence_ns", 1, _I64_MAX)
        if self.random_seed is not None:
            _integer(self.random_seed, "random_seed")
        _boolean(self.twap, "twap")


@dataclass(frozen=True, slots=True, kw_only=True)
class AlgorithmBracket:
    """Protective stops may opt into an absolute GTD within the parent deadline.

    None retains parent GTD for every protective child. An explicit expiry is
    immutable across bounded stop retries; it never changes take-profit GTD.
    """

    activation: Literal["incremental", "full_or_cancel"]
    oco: Literal["fill", "trigger"]
    source: Literal["last", "mark", "index"]
    stop_ticks: int
    take_profits: tuple[ProfitTarget, ...]
    stop_limit_ticks: int | None = None
    stop_expires_at: int | None = None
    kind: Literal["bracket"] = field(default="bracket", init=False)

    def __post_init__(self) -> None:
        _choice(self.activation, "activation", ("incremental", "full_or_cancel"))
        _choice(self.oco, "oco", ("fill", "trigger"))
        _choice(self.source, "source", _SOURCES)
        _integer(self.stop_ticks, "stop_ticks", 1, _I64_MAX)
        if self.stop_limit_ticks is not None:
            _integer(self.stop_limit_ticks, "stop_limit_ticks", 1, _I64_MAX)
        if self.stop_expires_at is not None:
            _integer(self.stop_expires_at, "stop_expires_at", _I64_MIN, _I64_MAX)
        _records(self.take_profits, "take_profits", ProfitTarget, 64)


@dataclass(frozen=True, slots=True, kw_only=True)
class AlgorithmBracketV2(AlgorithmBracket):
    """Cancel owned crossing entries and wait for terminal knowledge before exits.

    Late entry fills remain protected. Cancellation latency and absent exit
    liquidity can leave inventory open; no price or execution is guaranteed.
    """

    kind: Literal["bracket_handoff_v2"] = field(default="bracket_handoff_v2", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class AlgorithmTrailing:
    source: Literal["last", "mark", "index"]
    distance: TrailingDistance
    activation_ticks: int | None = None
    stop_limit_offset_ticks: int | None = None
    kind: Literal["trailing"] = field(default="trailing", init=False)

    def __post_init__(self) -> None:
        _choice(self.source, "source", _SOURCES)
        _record(self.distance, "distance", TrailingDistance)
        if self.activation_ticks is not None:
            _integer(self.activation_ticks, "activation_ticks", 1, _I64_MAX)
        if self.stop_limit_offset_ticks is not None:
            _integer(self.stop_limit_offset_ticks, "stop_limit_offset_ticks", high=_I64_MAX)


_POLICY_TYPES = (AlgorithmBbo, AlgorithmChase, AlgorithmSlicing, AlgorithmBracket, AlgorithmBracketV2, AlgorithmTrailing,
                 ActualFillBracket)


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionAlgorithmTask:
    """Bounded policy plus a stable place template, not an accepted order.

    Lifetime is at most 10**18 ns. Order and generated-command reservations are
    closed intervals [base, base + maximum_actions], both below 2**63. Bundle
    validation gives each task exclusive ranges even across disjoint lifetimes.
    policy_id is not required to equal template.task_id or template.command_id.
    At least two actions reserve capacity for a terminal cancel; chase attempts
    cannot consume that final action.
    """

    policy_id: int
    profile_revision: int
    locus: Literal["client", "native"]
    starts_at: int
    submit_at: int
    deadline_at: int
    maximum_actions: int
    command_id_base: int
    template: OrderExecutionCommand
    policy: AlgorithmBbo | AlgorithmChase | AlgorithmSlicing | AlgorithmBracket | AlgorithmBracketV2 | AlgorithmTrailing | ActualFillBracket

    def __post_init__(self) -> None:
        _integer(self.policy_id, "policy_id")
        _integer(self.profile_revision, "profile_revision")
        _choice(self.locus, "locus", ("client", "native"))
        for name in ("starts_at", "submit_at", "deadline_at"):
            _integer(getattr(self, name), name, _I64_MIN, _I64_MAX)
        if not self.starts_at <= self.submit_at < self.deadline_at:
            raise ValueError("task times require starts_at <= submit_at < deadline_at")
        if self.deadline_at - self.starts_at > _MAXIMUM_LIFETIME_NS:
            raise ValueError("task lifetime must not exceed 1000000000000000000 ns")
        _integer(self.maximum_actions, "maximum_actions", 2, _MAXIMUM_ACTIONS)
        _integer(self.command_id_base, "command_id_base", high=_I64_MAX)
        _record(self.template, "template", OrderExecutionCommand)
        if self.template.action != "place":
            raise ValueError("template must be a place command")
        if self.template.order_id + self.maximum_actions > _I64_MAX:
            raise ValueError("template.order_id + maximum_actions must be below 2**63")
        if self.command_id_base + self.maximum_actions > _I64_MAX:
            raise ValueError("command_id_base + maximum_actions must be below 2**63")
        if self.template.revision_id + self.maximum_actions > _U64_MAX:
            raise ValueError("template.revision_id + maximum_actions must fit uint64")
        if self.template.tif == "gtd" and self.template.expires_at <= self.submit_at:
            raise ValueError("template.expires_at must be after submit_at")
        if type(self.policy) not in _POLICY_TYPES:
            raise TypeError("policy must be an AlgorithmBbo/Chase/Slicing/Bracket/Trailing or ActualFillBracket record")
        reference = None
        if type(self.policy) in (AlgorithmBbo, AlgorithmChase, AlgorithmSlicing):
            reference = self.policy.reference
            if reference is not None and reference.resolve == "arrival" and self.locus != "native":
                raise ValueError("arrival reference requires locus='native'")
        if self.template.post_only and self.template.style == "market" and reference is None:
            raise ValueError("post_only market template requires a BBO reference")
        if type(self.policy) in (AlgorithmChase, AlgorithmSlicing):
            if self.deadline_at + self.policy.cadence_ns > _I64_MAX:
                raise ValueError("cadence_ns + deadline_at must fit int64")
        if type(self.policy) is AlgorithmChase:
            if self.policy.max_attempts > self.maximum_actions - 1:
                raise ValueError("max_attempts must not exceed maximum_actions - 1")
        if type(self.policy) in (AlgorithmBracket, AlgorithmBracketV2, AlgorithmTrailing, ActualFillBracket):
            if self.template.demand_unit != "lots":
                raise ValueError("bracket and trailing policies require lots demand, not quote budgets")
            if self.template.reduce_only:
                raise ValueError("protective policy requires an entry template, not reduce_only")
        if type(self.policy) in (AlgorithmBracket, AlgorithmBracketV2, ActualFillBracket):
            expiry = self.policy.stop_expires_at
            if expiry is not None:
                if not self.submit_at < expiry <= self.deadline_at:
                    raise ValueError("stop_expires_at must satisfy submit_at < expiry <= deadline_at")
                if self.template.tif == "gtd" and expiry > self.template.expires_at:
                    raise ValueError("stop_expires_at must not exceed template.expires_at")
        if type(self.policy) is ActualFillBracket:
            allocate_targets_v1(self.template.demand_count,
                                tuple(target.quantity for target in self.policy.take_profits))
        if type(self.policy) in (AlgorithmBracket, AlgorithmBracketV2):
            if sum(target.lots for target in self.policy.take_profits) > self.template.demand_count:
                raise ValueError("sum of take_profits lots must not exceed template.demand_count")
            previous = self.policy.stop_ticks
            for target in self.policy.take_profits:
                if (target.trigger_ticks - previous) * self.template.side <= 0:
                    raise ValueError("take_profits trigger_ticks must be strictly directional after stop_ticks")
                previous = target.trigger_ticks


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionAlgorithmObservation:
    """Explicit trigger-source price with the existing external event clocks."""

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    symbol: int
    source: Literal["last", "mark", "index"]
    price_ticks: int
    microstep: int = 0

    def __post_init__(self) -> None:
        _event(self)
        _integer(self.symbol, "symbol", high=255)
        _choice(self.source, "source", _SOURCES)
        _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionAlgorithmBundle:
    """Schema-one inputs; preserve observation order and retries verbatim.

    One to 64 tasks with distinct policy and template-task identities, and at
    most 100000 observations. Native admission remains responsible for conflicts
    with ordinary scheduled commands and other tapes.
    """

    tasks: tuple[ExecutionAlgorithmTask, ...]
    observations: tuple[ExecutionAlgorithmObservation, ...] = ()
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        _records(self.tasks, "tasks", ExecutionAlgorithmTask, 64)
        _records(self.observations, "observations", ExecutionAlgorithmObservation, 100_000)
        if not self.tasks:
            raise ValueError("tasks must be nonempty")
        policy_ids = {task.policy_id for task in self.tasks}
        if len(policy_ids) != len(self.tasks):
            raise ValueError("tasks must have distinct policy_id identities")
        task_ids = {task.template.task_id for task in self.tasks}
        if len(task_ids) != len(self.tasks):
            raise ValueError("tasks must have distinct template.task_id identities")
        for index, task in enumerate(self.tasks):
            for earlier in self.tasks[:index]:
                if (task.template.order_id <= earlier.template.order_id + earlier.maximum_actions
                        and earlier.template.order_id <= task.template.order_id + task.maximum_actions):
                    raise ValueError("tasks must have nonoverlapping order_id ranges")
                if (task.command_id_base <= earlier.command_id_base + earlier.maximum_actions
                        and earlier.command_id_base <= task.command_id_base + task.maximum_actions):
                    raise ValueError("tasks must have nonoverlapping command_id_base ranges")


PROTECTIVE_HANDOFF_CAPABILITY = "order_protective_handoff_v2"


def protective_handoff_capabilities(financial: object) -> tuple[str, ...]:
    orders = getattr(financial, "order_bundle", None)
    bundle = getattr(orders, "algorithm_bundle", None)
    if bundle is not None and any(type(getattr(task, "policy", None)) is AlgorithmBracketV2 for task in bundle.tasks):
        return (PROTECTIVE_HANDOFF_CAPABILITY,)
    return ()
