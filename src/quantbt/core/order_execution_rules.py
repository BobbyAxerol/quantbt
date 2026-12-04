"""Opt-in modeled effective rules; no fee arithmetic or financial state here."""
from __future__ import annotations

from dataclasses import dataclass

from .order_execution import (
    OrderExecutionFee, OrderExecutionInstrument, _integer, _tuple, _event,
    _I64_MIN, _I64_MAX, _U16_MAX, _U32_MAX,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionFeeTier:
    minimum_committed_count: int
    maker_fees: tuple[OrderExecutionFee, ...] | None = None
    taker_fees: tuple[OrderExecutionFee, ...] | None = None

    def __post_init__(self):
        _integer(self.minimum_committed_count, "minimum_committed_count", high=_I64_MAX)
        for name in ("maker_fees", "taker_fees"):
            if getattr(self, name) is not None:
                _tuple(getattr(self, name), name, OrderExecutionFee, 16)


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionFeeSchedule:
    revision: int
    effective_at: int
    available_at: int
    tiers: tuple[OrderExecutionFeeTier, ...]

    def __post_init__(self):
        _integer(self.revision, "revision")
        _integer(self.effective_at, "effective_at", _I64_MIN, _I64_MAX)
        _integer(self.available_at, "available_at", _I64_MIN, _I64_MAX)
        _tuple(self.tiers, "tiers", OrderExecutionFeeTier, 64)
        if not self.tiers or self.tiers[0].minimum_committed_count != 0:
            raise ValueError("fee schedule requires a zero-base tier")
        if any(a.minimum_committed_count >= b.minimum_committed_count for a, b in zip(self.tiers, self.tiers[1:])):
            raise ValueError("fee thresholds must strictly increase")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionFeeProfile:
    """Cumulative gross native quote volume of this run's modeled order fills.

    Opening volume is an explicitly qualified external committed amount. This
    is not rolling30-day venue volume, FX-converted volume or a tier forecast.
    None fee overrides inherit; empty tuples explicitly waive that role's fees.
    """
    account: int
    currency: int
    opening_volume_count: int
    schedules: tuple[OrderExecutionFeeSchedule, ...]

    def __post_init__(self):
        _integer(self.account, "account", high=_U32_MAX)
        _integer(self.currency, "currency", high=_U16_MAX)
        _integer(self.opening_volume_count, "opening_volume_count", high=_I64_MAX)
        _tuple(self.schedules, "schedules", OrderExecutionFeeSchedule, 64)
        if not self.schedules:
            raise ValueError("fee profile requires schedules")
        if any(a.revision >= b.revision or a.effective_at >= b.effective_at
               for a, b in zip(self.schedules, self.schedules[1:])):
            raise ValueError("fee schedule revisions/effective times must strictly increase")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionDefinition:
    """Effective constraints/alias on a stable symbol and canonical encoding.

    price_tick_multiple is the tradable increment in immutable price counts.
    Changing price_quantum/quantity_quantum is NOT a tick-rule update. The
    modeled policy explicitly cancels all working orders before installing the
    new constraints; it does not promise venue-native amend or atomic migration.
    """
    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    binding: OrderExecutionInstrument
    display_alias: str
    price_tick_multiple: int
    policy: str = "cancel_all"
    microstep: int = 0

    def __post_init__(self):
        _event(self)
        if not isinstance(self.binding, OrderExecutionInstrument):
            raise TypeError("definition binding requires OrderExecutionInstrument")
        if type(self.display_alias) is not str or not self.display_alias.strip() or len(self.display_alias.encode()) > 256:
            raise ValueError("definition alias must be nonempty and at most256 UTF-8 bytes")
        _integer(self.price_tick_multiple, "price_tick_multiple", 1, _I64_MAX)
        if self.policy != "cancel_all":
            raise ValueError("only explicit cancel_all definition policy is qualified")
