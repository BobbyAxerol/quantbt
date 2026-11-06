"""Versioned fixed-state risk inputs; native account remains financial authority.

All money counts use the financial currency quantum. Tier bounds and analytics
are in native currency units; margin rates/scales are explicit profile inputs.
This module performs no valuation, matching, borrowing or liquidation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .financial_replay import FinancialOperation, FinancialPrice
    from .product_lifecycle import ProductFactor


@dataclass(frozen=True, slots=True)
class RiskFrame:
    as_of: int
    risk_currency: int
    fx: tuple[FinancialPrice | None, ...]
    marks: tuple[FinancialPrice | None, ...] = ()


@dataclass(frozen=True, slots=True)
class CollateralTier:
    upper_bound: float | None
    factor: float


@dataclass(frozen=True, slots=True)
class CollateralSchedule:
    currency: int
    tiers: tuple[CollateralTier, ...]
    mode: str = "marginal"
    locked_eligible: bool = False


@dataclass(frozen=True, slots=True)
class MarginParameters:
    initial_rate: float
    maintenance_rate: float
    initial_floor: float = 0.0
    maintenance_floor: float = 0.0
    initial_addon: float = 0.0
    maintenance_addon: float = 0.0


@dataclass(frozen=True, slots=True)
class RiskProfile:
    account: int
    profile_id: int
    revision: int
    effective_at: int
    available_at: int
    maximum_age_ns: int
    method: str
    collateral: tuple[CollateralSchedule, ...]
    margin: MarginParameters


@dataclass(frozen=True, slots=True)
class RiskScenario:
    scenario_id: int
    frame: RiskFrame
    collateral_factors: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class RiskObligation:
    obligation_id: int
    account: int
    currency: int
    count: int
    due_at: int
    available_at: int
    kind: str = "external_outflow"


@dataclass(frozen=True, slots=True)
class RiskCommitment:
    commitment_id: int
    account: int
    operations: tuple[FinancialOperation, ...]
    initial_charge: float = 0.0
    maintenance_charge: float = 0.0


@dataclass(frozen=True, slots=True)
class RiskActionCapacity:
    operation_id: int
    maximum_abs_count: int


@dataclass(frozen=True, slots=True)
class RiskBorrowTerms:
    rate: str
    law: str
    period_ns: int
    free_count: int
    capacity: int
    grace_until: int
    available_at: int
    maximum_age_ns: int
    minimum_accrual_count: int = 0


@dataclass(frozen=True, slots=True)
class RiskCredit:
    account: int
    currency: int
    terms: RiskBorrowTerms


@dataclass(frozen=True, slots=True)
class RiskAction:
    action_id: int
    priority: int
    kind: str
    operations: tuple[FinancialOperation, ...]
    capacities: tuple[RiskActionCapacity, ...]


@dataclass(frozen=True, slots=True)
class RiskPlanner:
    retry_budget: int
    actions: tuple[RiskAction, ...] = ()
    credit: tuple[RiskCredit, ...] = ()


@dataclass(frozen=True, slots=True)
class RiskFactorBand:
    account: int
    factor: ProductFactor
    target: float
    tolerance: float


@dataclass(frozen=True, slots=True)
class RiskRequest:
    frame: RiskFrame
    profiles: tuple[RiskProfile, ...]
    scenarios: tuple[RiskScenario, ...] = ()
    obligations: tuple[RiskObligation, ...] = ()
    horizons: tuple[int, ...] = ()
    commitments: tuple[RiskCommitment, ...] = ()
    planner: RiskPlanner | None = None
    factor_bands: tuple[RiskFactorBand, ...] = ()
    schema_version: int = field(default=1, init=False)
