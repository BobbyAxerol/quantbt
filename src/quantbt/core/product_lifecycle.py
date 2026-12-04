"""Immutable supplied product events and fixed-state risk, not a finance loop."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .financial_replay import FinancialPrice


@dataclass(frozen=True, slots=True)
class ProductProfile:
    instrument: int
    kind: str
    quote_currency: int
    settlement_currency: int
    last_trade: int
    fixing_start: int
    fixing_end: int
    expires_at: int
    earliest_payment: int
    strike: str = "0"
    allow_early_termination: bool = False
    exercise_style: str = "european"
    delivery_style: str = "cash"


@dataclass(frozen=True, slots=True)
class ProductFactor:
    factor_id: int
    unit: str
    economic_at: int
    available_at: int
    maximum_age_ns: int
    fx_d1: tuple[float | None, ...]
    fx_d2: tuple[float | None, ...]
    mark_d1: tuple[float | None, ...]
    mark_d2: tuple[float | None, ...]
    smooth: bool = True


@dataclass(frozen=True, slots=True)
class ProductRiskScenario:
    scenario_id: int
    as_of: int
    fx: tuple[FinancialPrice | None, ...]
    marks: tuple[FinancialPrice | None, ...]


@dataclass(frozen=True, slots=True)
class ProductRiskRequest:
    factors: tuple[ProductFactor, ...] = ()
    scenarios: tuple[ProductRiskScenario, ...] = ()
    source_role: str = "supplied_or_model_fixed_state_v1"


@dataclass(frozen=True, slots=True)
class ProductEvent:
    event_id: int
    kind: str
    payload: tuple[int, ...]
    economic_at: int
    available_at: int
    source_id: int
    source_sequence: int
    value: str = "0"
    profile: ProductProfile | None = None
    risk: ProductRiskRequest | None = None
    received_at: int | None = None
    microstep: int = 0
    revision: int = 0
    causes: tuple[int, ...] = ()
    fees: tuple[tuple[int, int, int], ...] = ()


@dataclass(frozen=True, slots=True)
class ProductBundle:
    events: tuple[ProductEvent, ...]
    maximum_events: int = 100_000
    max_events_per_timestamp: int = 1024
    max_microstep: int = 64
    schema_version: int = field(default=1, init=False)
