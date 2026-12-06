"""Versioned fixed-state risk inputs; native account remains financial authority.

All money counts use the financial currency quantum. Tier bounds and analytics
are in native currency units; margin rates/scales are explicit profile inputs.
This module performs no valuation, matching, borrowing or liquidation.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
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


@dataclass(frozen=True, slots=True, kw_only=True)
class CrossMarginRiskProfileV1(RiskProfile):
    """One physical member of a shared gross collateral pool."""

    pool_id: int
    method: str = field(default="cross_gross", init=False)

    def __post_init__(self):
        if type(self.pool_id) is not int or not 0 <= self.pool_id < 1 << 64:
            raise ValueError("cross margin pool_id must be an unsigned 64-bit integer")


@dataclass(frozen=True, slots=True, kw_only=True)
class PortfolioMarginRiskProfileV1(RiskProfile):
    """One physical member valued against a common explicit scenario grid."""

    pool_id: int
    method: str = field(default="cross_scenario", init=False)

    def __post_init__(self):
        if type(self.pool_id) is not int or not 0 <= self.pool_id < 1 << 64:
            raise ValueError("portfolio margin pool_id must be an unsigned 64-bit integer")


@dataclass(frozen=True, slots=True)
class MaintenanceTierV1:
    upper_bound: float
    rate: float
    deduction: float = 0.0


@dataclass(frozen=True, slots=True)
class MaintenanceScheduleV1:
    instrument: int
    basis: str
    tiers: tuple[MaintenanceTierV1, ...]
    manifest_sha256: str
    resolved_sha256: str
    contract_step: str = "1"
    contract_multiplier: str = "1"


@dataclass(frozen=True, slots=True, kw_only=True)
class TieredMaintenanceRiskProfileV1(RiskProfile):
    """Single linear-instrument profile using an explicit maintenance schedule."""

    maintenance_schedule: MaintenanceScheduleV1
    method: str = field(default="tiered_gross", init=False)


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
    profiles: tuple[RiskProfile | CrossMarginRiskProfileV1 | TieredMaintenanceRiskProfileV1
                    | PortfolioMarginRiskProfileV1, ...]
    scenarios: tuple[RiskScenario, ...] = ()
    obligations: tuple[RiskObligation, ...] = ()
    horizons: tuple[int, ...] = ()
    commitments: tuple[RiskCommitment, ...] = ()
    planner: RiskPlanner | None = None
    factor_bands: tuple[RiskFactorBand, ...] = ()
    schema_version: int = field(default=1, init=False)

PORTFOLIO_MARGIN_CAPABILITY = "financial_joint_portfolio_margin_v1"


def uses_portfolio_margin(request):
    if request is None:
        return False
    if any((profile.method == "cross_scenario") != (type(profile) is PortfolioMarginRiskProfileV1)
           for profile in request.profiles):
        raise ValueError("joint margin requires an exact PortfolioMarginRiskProfileV1")
    return any(type(profile) is PortfolioMarginRiskProfileV1 for profile in request.profiles)


def required_portfolio_margin_capabilities(financial):
    orders = financial.order_bundle
    initial = None if orders is None else orders.initial_risk
    terminal = financial.risk_request
    live = uses_portfolio_margin(initial)
    report = uses_portfolio_margin(terminal)
    for policy, selected in ((initial, live), (terminal, report)):
        if selected and any(
                scenario.frame.as_of != policy.frame.as_of for scenario in policy.scenarios):
            raise ValueError("joint portfolio margin scenario frontier differs from base")
    if live:
        from .order_risk_observations import OrderRiskObservationPlanV2

        if (type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or orders.recorded_reports or orders.package_bundle is not None
                or orders.algorithm_bundle is not None or financial.product_bundle is not None
                or any(type(p) is not PortfolioMarginRiskProfileV1 for p in initial.profiles)):
            raise ValueError("live joint portfolio margin requires ordinary modeled orders and native V2 prices")
        if terminal is not None and (not report or initial.profiles != terminal.profiles
                or initial.scenarios != tuple(replace(scenario, frame=replace(scenario.frame, as_of=initial.frame.as_of))
                                              for scenario in terminal.scenarios)):
            raise ValueError("terminal joint margin must preserve pool policies and scenario grid")
    return (PORTFOLIO_MARGIN_CAPABILITY,) if live or report else ()


CROSS_MARGIN_CAPABILITY = "financial_cross_margin_gross_v1"
BAR1M_CROSS_MARGIN_CAPABILITY = "bar1m_cross_margin_gross_v1"
TIERED_MAINTENANCE_CAPABILITY = "financial_tiered_maintenance_v1"


def uses_tiered_maintenance(request):
    if request is None:
        return False
    enabled = False
    for profile in request.profiles:
        typed = type(profile) is TieredMaintenanceRiskProfileV1
        if typed != (profile.method == "tiered_gross"):
            raise ValueError("tiered maintenance requires an exact TieredMaintenanceRiskProfileV1")
        enabled |= typed
    return enabled


def required_tiered_maintenance_capabilities(financial):
    orders = financial.order_bundle
    live = orders is not None and uses_tiered_maintenance(orders.initial_risk)
    if live:
        from .order_risk_observations import OrderRiskObservationPlanV2

        if (type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or orders.recorded_reports or orders.package_bundle is not None
                or orders.algorithm_bundle is not None):
            raise ValueError("tiered maintenance requires a modeled ordinary order risk V2 route")
    return (TIERED_MAINTENANCE_CAPABILITY,) if live or uses_tiered_maintenance(financial.risk_request) else ()


def uses_cross_margin(request):
    if request is None:
        return False
    pooled = False
    for profile in request.profiles:
        typed = type(profile) is CrossMarginRiskProfileV1
        if typed != (profile.method == "cross_gross"):
            raise ValueError("cross gross margin requires an exact CrossMarginRiskProfileV1")
        if typed:
            profile.__post_init__()
            pooled = True
    if pooled and (request.scenarios or request.planner is not None or request.factor_bands):
        raise ValueError("cross gross margin requires gross policies without a scenario or recovery planner")
    return pooled


def uses_bar1m_cross_margin(orders):
    from .liquidity_execution import MODELED_BAR_PATH_MAINTENANCE_FIDELITIES

    return (orders is not None
            and getattr(getattr(orders.liquidity_bundle, "profile", None), "fidelity", None) in MODELED_BAR_PATH_MAINTENANCE_FIDELITIES
            and uses_cross_margin(orders.initial_risk))


def required_cross_margin_capabilities(financial):
    orders = financial.order_bundle
    live = uses_cross_margin(None if orders is None else orders.initial_risk)
    active_bar = live and uses_bar1m_cross_margin(orders)
    if live:
        from .order_risk_observations import OrderRiskObservationPlanV2, RecordedOrderRiskObservationPlanV1

        recorded = type(orders.risk_observation_plan) is RecordedOrderRiskObservationPlanV1
        if (not recorded and type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or orders.package_bundle is not None or (orders.algorithm_bundle is not None and not active_bar)
                or orders.recorded_reports and not recorded):
            raise ValueError("cross gross order margin requires live V2 ordinary or depth orders")
    if active_bar:
        profiles = orders.initial_risk.profiles
        if (type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or len(financial.accounts) != 2 or tuple(profile.account for profile in profiles) != financial.accounts
                or any(type(profile) is not CrossMarginRiskProfileV1 for profile in profiles)
                or profiles[0].pool_id != profiles[1].pool_id or orders.algorithm_bundle is None
                or financial.risk_request is None or financial.risk_request.profiles != profiles):
            raise ValueError("BAR1M_CROSS_MARGIN_SCOPE: expected one shared gross pool with two named accounts")
        return (CROSS_MARGIN_CAPABILITY, BAR1M_CROSS_MARGIN_CAPABILITY)
    if orders is not None and orders.package_bundle is not None:
        if any(uses_cross_margin(row.request) for row in orders.package_bundle.risk_updates):
            raise ValueError("cross gross package risk needs an explicit pooled package authority")
    return (CROSS_MARGIN_CAPABILITY,) if live or uses_cross_margin(financial.risk_request) else ()
