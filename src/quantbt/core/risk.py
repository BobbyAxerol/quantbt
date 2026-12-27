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


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceLinearVenuePolicyV1:
    source_sha256: str
    policy_sha256: str
    maintenance_schedule: MaintenanceScheduleV1
    venue: str = field(default="binance", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxLinearVenuePolicyV1:
    source_sha256: str
    policy_sha256: str
    spot_shock: float
    extreme_shock: float
    basis_rate: float
    minimum_charge_rate: float
    maximum_raw_charge_usd: float
    depeg_rate: float
    venue: str = field(default="okx", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueLinearRiskProfileV1(RiskProfile):
    """Modeled venue portfolio margin for one net linear risk unit valued in USD.

    Collateral tier thresholds are expressed in the USD risk numeraire.
    """

    venue_policy: BinanceLinearVenuePolicyV1 | OkxLinearVenuePolicyV1
    method: str = field(default="venue_linear", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceFuturesMarginV1:
    schedule: MaintenanceScheduleV1
    initial_rate: float


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceLoanMarginV1:
    currency: int
    initial_rate: float
    maintenance_rate: float


@dataclass(frozen=True, slots=True, kw_only=True)
class BinanceAccountRiskProfileV1(RiskProfile):
    """Unified portfolio margin with individually qualified asset and product schedules."""

    source_sha256: str
    policy_sha256: str
    futures: tuple[BinanceFuturesMarginV1, ...]
    loans: tuple[BinanceLoanMarginV1, ...] = ()
    method: str = field(default="binance_account_margin", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxOptionChargeV1:
    instrument: int
    long_per_lot_usd: float
    short_per_lot_usd: float


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxStressGroupsV1:
    mr1: tuple[int, ...]
    mr2: tuple[int, ...]
    mr3: tuple[int, ...]
    mr4: tuple[int, ...]
    mr5: tuple[int, ...]
    mr6: tuple[int, ...]
    mr9: tuple[int, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxOptionRiskUnitV1:
    unit_id: int
    contracts: tuple[OkxOptionChargeV1, ...]
    stress: OkxStressGroupsV1
    maximum_raw_charge_usd: float


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxOptionsRiskProfileV1(RiskProfile):
    """Account risk from qualified fixed-cutoff option premiums and stress marks."""

    source_sha256: str
    policy_sha256: str
    anchor: RiskFrame
    units: tuple[OkxOptionRiskUnitV1, ...]
    method: str = field(default="okx_options_margin", init=False)


@dataclass(frozen=True, slots=True)
class RiskScenario:
    scenario_id: int
    frame: RiskFrame
    collateral_factors: tuple[float, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxStressFrameV1:
    anchor: RiskFrame
    scenarios: tuple[RiskScenario, ...]
    deltas: tuple[float | None, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxSpotOffsetV1:
    unit_id: int
    currency: int
    maximum_spot_in_use: float


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxLoanScheduleV1:
    currency: int
    initial_rate: float
    maintenance: tuple[CollateralTier, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxAccountRiskProfileV1(RiskProfile):
    """Time-indexed derivatives grids, modeled held spot offset and native MR8 debt."""

    source_sha256: str
    policy_sha256: str
    units: tuple[OkxOptionRiskUnitV1, ...]
    grids: tuple[OkxStressFrameV1, ...]
    spot_offsets: tuple[OkxSpotOffsetV1, ...] = ()
    loans: tuple[OkxLoanScheduleV1, ...] = ()
    derivative_mr8: bool = False
    method: str = field(default="okx_account_margin", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxAccountAutoBorrowProfileV1(OkxAccountRiskProfileV1):
    """Explicit credit authority with a separate checkpoint input identity."""

    derivative_mr8: bool = field(default=True, init=False)
    derivative_auto_borrow: bool = field(default=True, init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxAccountWorkingCreditProfileV1(OkxAccountAutoBorrowProfileV1):
    """Settlement credit for fixed-lot working and depth-book orders."""

    derivative_working_credit: bool = field(default=True, init=False)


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
                    | PortfolioMarginRiskProfileV1 | VenueLinearRiskProfileV1 | BinanceAccountRiskProfileV1 | OkxOptionsRiskProfileV1 | OkxAccountRiskProfileV1 | OkxAccountAutoBorrowProfileV1 | OkxAccountWorkingCreditProfileV1, ...]
    scenarios: tuple[RiskScenario, ...] = ()
    obligations: tuple[RiskObligation, ...] = ()
    horizons: tuple[int, ...] = ()
    commitments: tuple[RiskCommitment, ...] = ()
    planner: RiskPlanner | None = None
    factor_bands: tuple[RiskFactorBand, ...] = ()
    schema_version: int = field(default=1, init=False)

PORTFOLIO_MARGIN_CAPABILITY = "financial_joint_portfolio_margin_v1"
VENUE_LINEAR_CAPABILITY = "financial_venue_linear_admission_v1"
BINANCE_ACCOUNT_MARGIN_CAPABILITY = "financial_binance_account_margin_v1"
BINANCE_TAKEOVER_CAPABILITY = "order_binance_takeover_v1"
BINANCE_NATIVE_IOC_CAPABILITY = "order_binance_takeover_native_ioc_v1"
BINANCE_COIN_MARGIN_CAPABILITY = "financial_binance_coin_m_account_margin_v1"
BINANCE_COIN_IOC_CAPABILITY = "financial_binance_coin_m_fixed_tick_immediate_v1"
BINANCE_COIN_BAND_CAPABILITY = "financial_binance_coin_m_banded_orders_v1"
BINANCE_COIN_FUNDING_CAPABILITY = "financial_binance_coin_m_funding_v1"


OKX_OPTIONS_MARGIN_CAPABILITY = "financial_okx_options_margin_v1"
OKX_OPTION_EXPIRY_CAPABILITY = "financial_venue_okx_option_cash_expiry_v1"
OKX_ACCOUNT_MARGIN_CAPABILITY = "financial_okx_account_margin_v1"
OKX_PENDING_SPOT_CAPABILITY = "financial_okx_pending_spot_offset_v1"
OKX_POTENTIAL_BORROW_CAPABILITY = "financial_okx_potential_borrow_v1"
OKX_DERIVATIVE_MR8_CAPABILITY = "financial_okx_derivative_mr8_v1"
OKX_DERIVATIVE_BORROW_CAPABILITY = "financial_okx_derivative_auto_borrow_v1"
OKX_WORKING_CREDIT_CAPABILITY = "financial_okx_working_credit_v1"


def uses_okx_options_margin(request):
    if request is None:
        return False
    if any((type(profile) is OkxOptionsRiskProfileV1) != (profile.method == "okx_options_margin")
           for profile in request.profiles):
        raise ValueError("OKX options margin requires an exact OkxOptionsRiskProfileV1")
    return any(type(profile) is OkxOptionsRiskProfileV1 for profile in request.profiles)


def uses_okx_account_margin(request):
    if request is None:
        return False
    profiles = (OkxAccountRiskProfileV1, OkxAccountAutoBorrowProfileV1, OkxAccountWorkingCreditProfileV1)
    if any((type(profile) in profiles) != (profile.method == "okx_account_margin")
           for profile in request.profiles):
        raise ValueError("OKX account margin requires an exact native account risk profile")
    return any(type(profile) in profiles for profile in request.profiles)


def required_okx_options_capabilities(financial):
    from ..contracts._shared import require_digest
    from .carry import order_quota_capabilities
    from .financial_audit import FinancialAuditedReplayRequestV2
    from .okx_carry import OKX_FORCED_REPAY_CAPABILITY, OKX_FORCED_REPAY_UPL_CAPABILITY
    from .order_risk_observations import OrderRiskObservationPlanV2

    orders = financial.order_bundle
    initial = None if orders is None else orders.initial_risk
    terminal = financial.risk_request
    dynamic = uses_okx_account_margin(initial)
    dynamic_report = uses_okx_account_margin(terminal)
    live = uses_okx_options_margin(initial) or dynamic
    report = uses_okx_options_margin(terminal) or dynamic_report
    if not live and not report:
        return ()
    from .order_maintenance import OKX_LIQUIDATION_PHASE_CAPABILITY, OKX_LIQUIDATION_SEARCH_CAPABILITY

    actions = ("mark", "fx", "order_maintenance_ioc_v1",
               OKX_LIQUIDATION_PHASE_CAPABILITY, OKX_LIQUIDATION_SEARCH_CAPABILITY)
    if dynamic:
        actions += ("borrow_terms", "borrow", "repay", "accrue", "okx_forced_repay_v1", "okx_forced_repay_upl_v1")
    carry = () if financial.carry_bundle is None else financial.carry_bundle.events
    working_credit = dynamic and any(type(profile) is OkxAccountWorkingCreditProfileV1
                                     for profile in initial.profiles)
    if working_credit:
        actions += ("recall",)
    book = orders.liquidity_bundle if orders is not None else None
    products = financial.product_bundle
    if products is not None and (orders is None or book is not None or orders.decision_times
            or any(row.kind not in ("mark", "fx") for row in carry)
            or any(
                row.kind not in ("definition", "fixing", "expiry_retire_orders_v1", "payment")
                or (row.kind != "payment" and row.fees)
                or (row.kind == "definition" and (
                    row.profile is None or row.profile.kind not in (
                        "premium_call", "premium_put", "inverse_call", "inverse_put",
                    ) or row.profile.allow_early_termination
                    or not 0 <= row.profile.instrument < len(financial.instruments)
                    or financial.instruments[row.profile.instrument].settlement != row.profile.settlement_currency
                ))
                or (row.kind in ("fixing", "expiry_retire_orders_v1") and (
                    len(row.payload) != 4 or row.payload[3] != 1
                ))
                for row in products.events
            )):
        raise ValueError("OKX cash expiry requires explicit premium options, final fixing, pending settlement and payment")
    unsupported_book = book is not None and (
        not working_credit or book.profile.fidelity not in ("synthetic", "observed_l1", "observed_l2")
    )
    if (not live or not report or type(financial) is not FinancialAuditedReplayRequestV2
            or financial.admission != "model_proposal" or len(financial.accounts) != 1
            or type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
            or not orders.instruments or orders.recorded_reports or orders.fee_profiles
            or (not dynamic and any(binding.kind != "position" for binding in orders.instruments))
            or (not dynamic and any(currency.principal_limit for currency in financial.currencies))
            or unsupported_book
            or any((orders.algorithm_bundle, orders.package_bundle,
                    orders.business_response_plan, orders.definition_events, financial.operations,
                    financial.observation_plan))
            or any(row.kind not in actions for row in carry)
            or any(row.product not in ("linear", "premium") for row in financial.instruments)):
        raise ValueError("OKX options margin requires audited V2 net derivatives and a fixed stress grid")
    if (len(initial.profiles) != 1 or initial.profiles != terminal.profiles
            or dynamic != dynamic_report or terminal.frame.as_of != financial.as_of
            or bool(initial.scenarios) == dynamic
            or tuple(replace(s, frame=replace(s.frame, as_of=terminal.frame.as_of)) for s in initial.scenarios)
            != terminal.scenarios
            or any(r.frame.risk_currency != financial.reporting_currency or r.obligations
                   or r.commitments or r.planner is not None or r.factor_bands for r in (initial, terminal))):
        raise ValueError("OKX options margin requires the same policy and stress grid for admission and valuation")
    profile = initial.profiles[0]
    require_digest(profile.source_sha256)
    require_digest(profile.policy_sha256)
    if type(profile.units) is not tuple or any(
        type(unit) is not OkxOptionRiskUnitV1 or type(unit.stress) is not OkxStressGroupsV1
        or type(unit.contracts) is not tuple or any(type(row) is not OkxOptionChargeV1 for row in unit.contracts)
        for unit in profile.units
    ):
        raise ValueError("OKX options margin requires typed risk units and contract charges")
    capability = OKX_ACCOUNT_MARGIN_CAPABILITY if dynamic else OKX_OPTIONS_MARGIN_CAPABILITY
    spot_caps = (OKX_PENDING_SPOT_CAPABILITY,) if dynamic and profile.spot_offsets else ()
    loan_caps = (OKX_POTENTIAL_BORROW_CAPABILITY,) if dynamic and order_quota_capabilities(financial.carry_bundle) else ()
    derivative_caps = ()
    if dynamic:
        if type(profile.derivative_mr8) is not bool:
            raise TypeError("OKX derivative MR8 requires an explicit boolean")
        if profile.derivative_mr8:
            derivative_caps = (OKX_DERIVATIVE_MR8_CAPABILITY,)
        if any(row.kind == "okx_forced_repay_v1" for row in carry):
            if not profile.derivative_mr8:
                raise ValueError("OKX forced repayment requires derivative MR8 authority")
            derivative_caps += (OKX_FORCED_REPAY_CAPABILITY,)
        auto_borrow = isinstance(profile, OkxAccountAutoBorrowProfileV1)
        if auto_borrow:
            derivative_caps += (OKX_DERIVATIVE_BORROW_CAPABILITY,)
        if working_credit:
            derivative_caps += (OKX_WORKING_CREDIT_CAPABILITY,)
        if any(row.kind == "okx_forced_repay_upl_v1" for row in carry):
            if not profile.derivative_mr8 or auto_borrow:
                raise ValueError("OKX UPL repayment requires derivative MR8 with auto-borrow off")
            derivative_caps += (OKX_FORCED_REPAY_UPL_CAPABILITY,)
    expiry_caps = (OKX_OPTION_EXPIRY_CAPABILITY,) if products is not None else ()
    return (capability, "financial_stream_committed_risk_report_v1", *spot_caps, *loan_caps,
            *derivative_caps, *expiry_caps)


def uses_binance_account_margin(request):
    if request is None:
        return False
    if any((type(profile) is BinanceAccountRiskProfileV1) != (profile.method == "binance_account_margin")
           for profile in request.profiles):
        raise ValueError("Binance account margin requires an exact BinanceAccountRiskProfileV1")
    return any(type(profile) is BinanceAccountRiskProfileV1 for profile in request.profiles)


def required_binance_account_capabilities(financial):
    from ..contracts._shared import require_digest
    from .financial_audit import FinancialAuditedReplayRequestV2
    from .order_risk_observations import OrderRiskObservationPlanV2

    orders = financial.order_bundle
    initial = None if orders is None else orders.initial_risk
    terminal = financial.risk_request
    live, report = uses_binance_account_margin(initial), uses_binance_account_margin(terminal)
    carry = () if financial.carry_bundle is None else financial.carry_bundle.events
    scopes = {row for row in carry if row.kind == "order_binance_takeover_scope_v1"}
    native_ioc = any(row.kind == BINANCE_NATIVE_IOC_CAPABILITY for row in carry)
    mandates = native_ioc or any(row.kind == BINANCE_TAKEOVER_CAPABILITY for row in carry)
    takeover = bool(scopes)
    if (takeover or mandates) and (len(scopes) != 1 or not live or not report):
        raise ValueError("Binance takeover requires one audited Binance margin scope")
    if not live and not report:
        return ()
    if (not live or not report or type(financial) is not FinancialAuditedReplayRequestV2
            or financial.admission != "model_proposal" or (not takeover and len(financial.accounts) != 1)
            or type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
            or not orders.instruments or orders.recorded_reports or orders.fee_profiles
            or any((orders.liquidity_bundle, orders.algorithm_bundle, orders.package_bundle,
                    orders.business_response_plan, orders.definition_events,
                    financial.product_bundle, financial.observation_plan))
            or any(instrument.product not in ("linear", "inverse") or instrument.price_domain != "positive"
                   for instrument in financial.instruments)):
        raise ValueError("Binance account margin requires one audited net account with qualified futures and spot")
    coin_positions = {i for i, instrument in enumerate(financial.instruments) if instrument.product == "inverse"}
    funding = tuple(row for row in carry if row.kind in (
        "funding_entitlement", "funding_entitlement_by_side_v1", "funding_payment", "funding_correction",
    ))
    if funding and (not coin_positions or takeover or any(
        len(row.payload) != 3 or row.payload[1] not in coin_positions
        for row in funding if row.kind == "funding_entitlement"
    )):
        raise ValueError("Binance COIN-M funding requires the inverse contract and its fixing reference")
    coin_orders = tuple(binding for binding in orders.instruments if binding.instrument in coin_positions)
    if any(binding.lower_price_ticks is None or binding.upper_price_ticks is None for binding in coin_orders):
        raise ValueError("Binance COIN-M modeled orders require a bounded execution price grid")
    if (len(initial.profiles) != 1 or initial.profiles != terminal.profiles
            or terminal.frame.as_of != financial.as_of
            or any(r.frame.risk_currency != financial.reporting_currency or r.scenarios or r.obligations
                   or r.commitments or r.planner is not None or r.factor_bands for r in (initial, terminal))):
        raise ValueError("Binance account margin requires the same policy at admission and valuation")
    profile = initial.profiles[0]
    if takeover:
        scope, = scopes
        if (len(scope.payload) != 4 or scope.payload[0] != profile.account
                or scope.payload[1] == profile.account or scope.payload[1] not in financial.accounts
                or orders.decision_times
                or any(row.kind not in ("order_binance_takeover_scope_v1", BINANCE_TAKEOVER_CAPABILITY,
                                        BINANCE_NATIVE_IOC_CAPABILITY,
                                        "order_maintenance_ioc_v1", "mark", "fx") for row in carry)):
            raise ValueError("Binance takeover requires a passive fund and one active net trader")
    require_digest(profile.source_sha256)
    require_digest(profile.policy_sha256)
    if (type(profile.futures) is not tuple or any(type(row) is not BinanceFuturesMarginV1 for row in profile.futures)
            or type(profile.loans) is not tuple or any(type(row) is not BinanceLoanMarginV1 for row in profile.loans)):
        raise ValueError("Binance account margin schedules require typed futures and loan rules")
    coin_caps = (BINANCE_COIN_MARGIN_CAPABILITY,) if coin_positions else ()
    immediate_caps = (BINANCE_COIN_IOC_CAPABILITY,) if coin_orders else ()
    band_caps = ((BINANCE_COIN_BAND_CAPABILITY,) if any(binding.lower_price_ticks != binding.upper_price_ticks
                                                       for binding in coin_orders) else ())
    funding_caps = (BINANCE_COIN_FUNDING_CAPABILITY,) if funding else ()
    takeover_caps = (BINANCE_TAKEOVER_CAPABILITY,) if takeover else ()
    if native_ioc:
        takeover_caps += (BINANCE_NATIVE_IOC_CAPABILITY,)
    return (BINANCE_ACCOUNT_MARGIN_CAPABILITY, "financial_stream_committed_risk_report_v1",
            *coin_caps, *immediate_caps, *band_caps, *takeover_caps, *funding_caps)


def uses_venue_linear(request):
    if request is None:
        return False
    if any((type(profile) is VenueLinearRiskProfileV1) != (profile.method == "venue_linear")
           for profile in request.profiles):
        raise ValueError("venue linear margin requires an exact VenueLinearRiskProfileV1")
    return any(type(profile) is VenueLinearRiskProfileV1 for profile in request.profiles)


def required_venue_linear_capabilities(financial):
    from ..contracts._shared import require_digest
    from .financial_audit import FinancialAuditedReplayRequestV2
    from .order_risk_observations import OrderRiskObservationPlanV2

    orders = financial.order_bundle
    initial = None if orders is None else orders.initial_risk
    terminal = financial.risk_request
    live, report = uses_venue_linear(initial), uses_venue_linear(terminal)
    if not live and not report:
        return ()
    carry = () if financial.carry_bundle is None else financial.carry_bundle.events
    if (not live or not report or type(financial) is not FinancialAuditedReplayRequestV2
            or financial.admission != "model_proposal" or len(financial.accounts) != 1
            or len(financial.instruments) != 1 or len(financial.currencies) != 2
            or financial.instruments[0].product != "linear" or financial.instruments[0].price_domain != "positive"
            or financial.instruments[0].settlement == financial.reporting_currency
            or any(currency.principal_limit for currency in financial.currencies)
            or type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
            or len(orders.instruments) != 1 or orders.instruments[0].kind != "position"
            or orders.instruments[0].instrument != 0 or orders.recorded_reports
            or any((orders.liquidity_bundle, orders.algorithm_bundle, orders.package_bundle,
                    orders.business_response_plan, orders.fee_profiles, orders.definition_events,
                    financial.operations, financial.opening_reservations, financial.opening_transfer_claims,
                    financial.product_bundle, financial.observation_plan))
            or any(row.kind not in ("mark", "fx") for row in carry)):
        raise ValueError("venue linear margin requires one audited net account with ordinary V2 orders and one settlement")
    if (len(initial.profiles) != 1 or initial.profiles != terminal.profiles
            or terminal.frame.as_of != financial.as_of
            or any(r.frame.risk_currency != financial.reporting_currency or r.scenarios or r.obligations
                   or r.commitments or r.planner is not None or r.factor_bands for r in (initial, terminal))):
        raise ValueError("venue linear margin must preserve the same policy through terminal valuation")
    policy = initial.profiles[0].venue_policy
    if type(policy) not in (BinanceLinearVenuePolicyV1, OkxLinearVenuePolicyV1):
        raise ValueError("venue linear margin requires a qualified typed policy")
    require_digest(policy.source_sha256)
    require_digest(policy.policy_sha256)
    return (VENUE_LINEAR_CAPABILITY, "financial_stream_committed_risk_report_v1")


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
        from .financial_hedge import bar1m_hedge_profile

        bar = bar1m_hedge_profile(financial)
        if bar and any(s.frame.fx != r.frame.fx or s.collateral_factors != (1.0,) * len(r.frame.fx)
                       for r in (initial, terminal) if r is not None for s in r.scenarios):
            raise ValueError("joint BAR1M uses mark stress only with committed FX and unit collateral")
        if bar and any(
            len(c.tiers) != 1 or c.tiers[0].upper_bound is not None or c.tiers[0].factor != 1.0
            for profile in initial.profiles for c in profile.collateral
        ):
            raise ValueError("joint BAR1M needs linear unit collateral before admission")
        if bar and (len(financial.accounts) != 2 or len(orders.instruments) != 1
                    or not report or not initial.scenarios or financial.retention != "audit"
                    or tuple(p.account for p in initial.profiles) != financial.accounts
                    or any(type(p) is not PortfolioMarginRiskProfileV1 for p in initial.profiles)
                    or len({p.pool_id for p in initial.profiles}) != 1):
            raise ValueError("joint BAR1M requires two audited accounts in a single stress pool")
        if bar and any(
            sum(c.currency == instrument.settlement for c in profile.collateral) != 1
            for profile in initial.profiles for instrument in financial.instruments
        ):
            raise ValueError("joint BAR1M requires one settlement collateral schedule per member")
        if (type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or orders.recorded_reports or orders.package_bundle is not None
                or (orders.algorithm_bundle is not None and not bar) or financial.product_bundle is not None
                or any(type(p) is not PortfolioMarginRiskProfileV1 for p in initial.profiles)):
            raise ValueError("live joint portfolio margin requires ordinary modeled orders and native V2 prices")
        if terminal is not None and (not report or initial.profiles != terminal.profiles
                or initial.scenarios != tuple(replace(scenario, frame=replace(scenario.frame, as_of=initial.frame.as_of))
                                              for scenario in terminal.scenarios)):
            raise ValueError("terminal joint margin must preserve pool policies and scenario grid")
    return (PORTFOLIO_MARGIN_CAPABILITY,) if live or report else ()


CROSS_MARGIN_CAPABILITY = "financial_cross_margin_gross_v1"
BAR1M_CROSS_MARGIN_CAPABILITY = "bar1m_cross_margin_gross_v1"
BAR1M_EXPANDED_POOL_CAPABILITY = "bar1m_expanded_collateral_pool_v1"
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
        from .liquidity_execution import ModeledBarPathCrossMarketProfileV1, ModeledBarPathPooledMarketProfileV1
        from .order_maintenance import BAR1M_COLLATERAL_FX_CAPABILITY, modeled_extra_collateral_wallets

        profiles = orders.initial_risk.profiles
        if (type(orders.risk_observation_plan) is not OrderRiskObservationPlanV2
                or not 2 <= len(financial.accounts) <= 4
                or tuple(profile.account for profile in profiles) != financial.accounts
                or any(type(profile) is not CrossMarginRiskProfileV1 for profile in profiles)
                or len({profile.pool_id for profile in profiles}) != 1 or orders.algorithm_bundle is None
                or financial.risk_request is None or financial.risk_request.profiles != profiles):
            raise ValueError("BAR1M_CROSS_MARGIN_SCOPE: expected a shared gross pool with distinct named accounts")
        base = (CROSS_MARGIN_CAPABILITY, BAR1M_CROSS_MARGIN_CAPABILITY)
        collateral = modeled_extra_collateral_wallets(financial)
        if type(orders.liquidity_bundle.profile) is ModeledBarPathPooledMarketProfileV1 and collateral:
            raise ValueError("BAR1M_CROSS_MARGIN_SCOPE: pooled trading requires traded settlement wallets")
        if len(financial.accounts) > 2 or collateral:
            if not isinstance(orders.liquidity_bundle.profile, ModeledBarPathCrossMarketProfileV1):
                raise ValueError("BAR1M_CROSS_MARGIN_SCOPE: more collateral requires the cross-market profile")
            if len(financial.accounts) > 2:
                base += (BAR1M_EXPANDED_POOL_CAPABILITY,)
            if collateral:
                base += (BAR1M_COLLATERAL_FX_CAPABILITY,)
        return base
    if orders is not None and orders.package_bundle is not None:
        if any(uses_cross_margin(row.request) for row in orders.package_bundle.risk_updates):
            raise ValueError("cross gross package risk needs an explicit pooled package authority")
    return (CROSS_MARGIN_CAPABILITY,) if live or uses_cross_margin(financial.risk_request) else ()
