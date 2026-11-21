"""Immutable actual-fill bracket inputs; native owns activation and resolution.

The price anchor and resolved levels freeze at activation. Target quantities
use cumulative actual entry lots through the shared native allocator, not the
activation quantity or requested-price estimates. No mutable campaign lives here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from ..contracts.contingent import LevelSpecV1, QuantitySpecV1
from ..contracts.numeric import RoundingMode
from .order_execution import _I64_MAX, _I64_MIN, _choice, _integer, _tuple

__all__ = ["FillProfitTarget", "ActualFillBracket", "CAPABILITY", "required_capabilities"]

CAPABILITY = "order_contingent_bracket_v1"


def _exact(value: object, name: str, record_type: type) -> None:
    if type(value) is not record_type:
        raise TypeError(f"{name} must be exact {record_type.__name__}")


@dataclass(frozen=True, slots=True, kw_only=True)
class FillProfitTarget:
    trigger: LevelSpecV1
    limit: LevelSpecV1
    quantity: QuantitySpecV1
    rounding: RoundingMode

    def __post_init__(self) -> None:
        _exact(self.trigger, "trigger", LevelSpecV1)
        _exact(self.limit, "limit", LevelSpecV1)
        _exact(self.quantity, "quantity", QuantitySpecV1)
        _exact(self.rounding, "rounding", RoundingMode)


@dataclass(frozen=True, slots=True, kw_only=True)
class ActualFillBracket:
    """Opt-in fill basis; fixed/mixed quotas require strict full activation.

    First-fill and terminal-with-fill activation permit only shares because
    actual entry can be partial. Stop expiry bounds are checked against the
    parent task without changing take-profit expiry or legacy bracket defaults.
    """

    activation: Literal["first_fill", "full_fill", "parent_terminal_with_fill"]
    anchor: Literal["first_fill", "activation_vwap"]
    oco: Literal["fill", "trigger"]
    source: Literal["last", "mark", "index"]
    stop: LevelSpecV1
    stop_rounding: RoundingMode
    take_profits: tuple[FillProfitTarget, ...]
    stop_limit: LevelSpecV1 | None = None
    stop_expires_at: int | None = None
    kind: Literal["bracket_actual_fill_v1"] = field(default="bracket_actual_fill_v1", init=False)

    def __post_init__(self) -> None:
        _choice(self.activation, "activation", ("first_fill", "full_fill", "parent_terminal_with_fill"))
        _choice(self.anchor, "anchor", ("first_fill", "activation_vwap"))
        _choice(self.oco, "oco", ("fill", "trigger"))
        _choice(self.source, "source", ("last", "mark", "index"))
        _exact(self.stop, "stop", LevelSpecV1)
        _exact(self.stop_rounding, "stop_rounding", RoundingMode)
        if self.stop_limit is not None:
            _exact(self.stop_limit, "stop_limit", LevelSpecV1)
        if self.stop_expires_at is not None:
            _integer(self.stop_expires_at, "stop_expires_at", _I64_MIN, _I64_MAX)
        _tuple(self.take_profits, "take_profits", FillProfitTarget, 64)
        if not self.take_profits:
            raise ValueError("take_profits must be nonempty")
        for target in self.take_profits:
            _exact(target, "take_profits item", FillProfitTarget)
            if self.activation != "full_fill" and target.quantity.kind != "share":
                raise ValueError("fixed or mixed targets require activation='full_fill'; "
                                 "partial activation requires shares")


def required_capabilities(request) -> tuple[str, ...]:
    """Discover only exact task/policy records without an algorithm import cycle."""
    from .order_algorithms import ExecutionAlgorithmTask

    orders = getattr(request, "order_bundle", None)
    algorithms = getattr(orders, "algorithm_bundle", None)
    required = set()
    for task in getattr(algorithms, "tasks", ()):
        if type(task) is ExecutionAlgorithmTask and type(task.policy) is ActualFillBracket:
            required.add(CAPABILITY)
            if task.policy.stop_expires_at is not None:
                required.add("order_protective_expiry_v1")
    return tuple(sorted(required))
