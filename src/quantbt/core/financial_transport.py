"""Narrow typed financial envelope, not a generic JSON or financial decoder.

Header and content-specific capability checks precede the full immutable
component walk. The native cold reader calls validate_components before lowering
the request and independently checks its compiled boundary before execution.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from functools import lru_cache
from importlib import import_module
from types import UnionType
from typing import Literal, Union, get_args, get_origin, get_type_hints

from ..contracts._shared import ContractError
from ..contracts.compatibility import BoundaryHandshakeV1
from ..contracts.contingent import LevelSpecV1, QuantitySpecV1
from ..contracts.numeric import RoundingMode
from . import carry, financial_hedge, financial_observations, liquidity_execution
from . import order_algorithms, order_business, order_execution, order_risk_observations, package_execution, product_lifecycle, risk
from .financial_replay import (
    FinancialReplayRequest, RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY,
    RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY, RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY,
)
from .financial_replay import (
    RECORDED_CORRECTION_BATCH_CAPABILITY, RECORDED_CORRECTION_GROUP_CAPABILITY,
    RECORDED_WORKING_SPOT_REDUCTION_CORRECTION_CAPABILITY,
    RECORDED_WORKING_SPOT_REDUCTION_GROUP_CAPABILITY,
)
from .order_recorded import (OrderExecutionRecordedCorrectionBatchV1, OrderExecutionRecordedCorrectionGroupV1, OrderExecutionRecordedReport,
                             OrderExecutionRecordedRestatementV2)
from .financial_audit import (CAPABILITY as _AUDIT_CAPABILITY, FinancialAuditedReplayRequestV2,
                             required_capabilities as audit_capabilities)
from .fx_invalidation import CAPABILITY as _FX_INVALIDATION_CAPABILITY, validate_fx_invalidation
from .financial_product_revision import CAPABILITY as _PRODUCT_REVISION_CAPABILITY, required_capabilities as product_revision_capabilities
from .order_financial_revision import CAPABILITY as _ORDER_REVISION_CAPABILITY, required_capabilities as order_revision_capabilities
from .financial_model_restatement import CAPABILITY as _MODEL_RESTATEMENT_CAPABILITY, required_capabilities as model_restatement_capabilities
from .financial_claim_revision import CAPABILITY as _CLAIM_REVISION_CAPABILITY, required_capabilities as claim_revision_capabilities
from .financial_actual_clock import CAPABILITY as _ACTUAL_CLOCK_CAPABILITY
from .financial_action_receipts import (CAPABILITY as _ACTION_RECEIPT_CAPABILITY,
                                        MODELED_CAPABILITY as _MODELED_ACTION_RECEIPT_CAPABILITY)
from .financial_imported_product_claims import CAPABILITY as _IMPORTED_PRODUCT_CLAIMS_CAPABILITY
from .financial_imported_product_receipts import CAPABILITY as _IMPORTED_PRODUCT_RECEIPTS_CAPABILITY
from .financial_direct_corrections import (
    CAPABILITY as _IMPORTED_POSITION_CORRECTIONS_CAPABILITY,
    CLAIM_CAPABILITY as _IMPORTED_POSITION_CLAIM_CORRECTIONS_CAPABILITY,
)
from .financial_imported_cash_receipts import (
    CAPABILITY as _IMPORTED_CASH_RECEIPTS_CAPABILITY,
    POSITION_CAPABILITY as _IMPORTED_POSITION_RECEIPTS_CAPABILITY,
)
from .financial_imported_order_receipts import CAPABILITY as _IMPORTED_ORDER_RECEIPTS_CAPABILITY
from .financial_imported_order_receipts import MODELED_TERMINAL_CAPABILITY as _IMPORTED_MODELED_TERMINAL_CAPABILITY
from .financial_imported_order_receipts import MODELED_WORKING_CAPABILITY as _IMPORTED_MODELED_WORKING_CAPABILITY
from .financial_imported_order_receipts import WORKING_CAPABILITY as _IMPORTED_WORKING_ORDERS_CAPABILITY
from .financial_imported_order_receipts import CUMULATIVE_CAPABILITY as _IMPORTED_CUMULATIVE_ORDER_HISTORY_CAPABILITY
from .financial_imported_order_receipts import CORRECTION_CAPABILITY as _IMPORTED_CORRECTION_HISTORY_CAPABILITY
from .financial_imported_order_receipts import COMPLETED_CORRECTION_CAPABILITY as _IMPORTED_COMPLETED_CORRECTION_CAPABILITY
from .order_bar_controller import (CAPABILITY as _BAR_CAPABILITY, AUDIT_CAPABILITY as _BAR_AUDIT_CAPABILITY,
                                   required_capabilities as controller_capabilities)
from .order_contingent import (CAPABILITY as _CONTINGENT_CAPABILITY,
                               required_capabilities as contingent_capabilities,
                               validate_modeled_bar_path_protection)
from .order_recorded_algorithms import (CAPABILITY as _RECORDED_ALGORITHM_CAPABILITY,
                                      RecordedAlgorithmOrderBundleV2,
                                      required_capabilities as recorded_algorithm_capabilities)
from .order_close_all import (CAPABILITY as _CLOSE_ALL_CAPABILITY, ExecutionAlgorithmBundleV2,
                             required_capabilities as close_all_capabilities)
from .order_maintenance import (CAPABILITY as _MAINTENANCE_CAPABILITY,
                                LATENCY_CAPABILITY as _MAINTENANCE_LATENCY_CAPABILITY,
                                BAR1M_REPEATED_CAPABILITY, BAR1M_DELAYED_CAPABILITY, BAR1M_CROSS_MINUTE_CAPABILITY,
                                BAR1M_CROSS_POOL_DELAYED_CAPABILITY, BAR1M_CROSS_POOL_FUNDING_CAPABILITY,
                                BAR1M_CROSS_POOL_SECONDARY_IOC_CAPABILITY,
                                BAR1M_FUNDING_CORRECTION_CAPABILITY,
                                BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY,
                                BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY, BAR1M_MULTI_SETTLEMENT_CAPABILITY,
                                BAR1M_COLLATERAL_FX_CAPABILITY, BAR1M_POOLED_PRIORITY_CAPABILITY,
                                BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY,
                                VENUE_LIQUIDATION_CANCEL_CAPABILITY, VENUE_LIQUIDATION_SEQUENCE_CAPABILITY,
                                OKX_LIQUIDATION_PHASE_CAPABILITY, OKX_LIQUIDATION_SEARCH_CAPABILITY,
                                required_capabilities as maintenance_capabilities)
from .package_parent_control import (CAPABILITY as _PARENT_CONTROL_CAPABILITY,
                                     PackageParentControlPlanV1)

__all__ = ["FinancialExecutionRequestV1", "financial_component"]

_BASE_CAPABILITIES = frozenset(("financial_envelope_v1", "financial_account_v1"))
_SUPPORTED_CAPABILITIES = _BASE_CAPABILITIES | frozenset((
    financial_hedge.CAPABILITY,
    financial_hedge.READBACK_CAPABILITY,
    financial_hedge.MAINTENANCE_LATENCY_CAPABILITY,
    financial_hedge.POOL_LATENCY_CAPABILITY,
    financial_hedge.COIN_M_HEDGE_CAPABILITY,
    financial_hedge.CROSS_POOL_CAPABILITY,
    financial_hedge.POOL_ROSTER_CAPABILITY,
    financial_hedge.JOINT_HEDGE_CAPABILITY,
    financial_hedge.BAR_JOINT_CAPABILITY,
    financial_hedge.BAR1M_CAPABILITY,
    financial_hedge.BAR1M_CROSS_MARKET_CAPABILITY,
    financial_hedge.BAR1M_DELAY_CAPABILITY,
    financial_hedge.BAR1M_DUAL_BRACKET_CAPABILITY,
    financial_hedge.BAR1M_POOL_ROSTER_CAPABILITY,
    financial_hedge.BAR1M_POOL_DELAY_CAPABILITY,
    financial_hedge.BAR1M_POOL_MULTI_DELAY_CAPABILITY,
    risk.VENUE_LINEAR_CAPABILITY,
    risk.BINANCE_ACCOUNT_MARGIN_CAPABILITY,
    risk.BINANCE_TAKEOVER_CAPABILITY,
    risk.BINANCE_NATIVE_IOC_CAPABILITY,
    risk.BINANCE_COIN_MARGIN_CAPABILITY,
    risk.BINANCE_COIN_IOC_CAPABILITY,
    risk.BINANCE_COIN_BAND_CAPABILITY,
    risk.BINANCE_COIN_FUNDING_CAPABILITY,
    risk.OKX_OPTIONS_MARGIN_CAPABILITY,
    risk.OKX_OPTION_EXPIRY_CAPABILITY,
    risk.OKX_ACCOUNT_MARGIN_CAPABILITY,
    risk.OKX_PENDING_SPOT_CAPABILITY,
    risk.OKX_POTENTIAL_BORROW_CAPABILITY,
    risk.OKX_DERIVATIVE_MR8_CAPABILITY,
    "financial_okx_forced_repay_v1",
    risk.OKX_DERIVATIVE_BORROW_CAPABILITY,
    risk.OKX_WORKING_CREDIT_CAPABILITY,
    "financial_okx_forced_repay_upl_v1",
    "financial_actual_work_v1",
    "financial_bar_controller_actual_work_v1",
    "financial_carry_trace_rows_v1",
    "financial_carry_v1", "financial_products_v1", "financial_risk_v1",
    "order_execution_v1", "order_recorded_reports_v1", "financial_observations_v1",
    RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY,
    RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY,
    RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY,
    RECORDED_CORRECTION_GROUP_CAPABILITY,
    RECORDED_CORRECTION_BATCH_CAPABILITY,
    RECORDED_WORKING_SPOT_REDUCTION_CORRECTION_CAPABILITY,
    RECORDED_WORKING_SPOT_REDUCTION_GROUP_CAPABILITY,
    "order_recorded_working_spot_correction_v1",
    "order_recorded_working_spot_quantity_correction_v1",
    "order_recorded_working_linear_reduction_correction_v1",
    "order_recorded_working_linear_no_hold_correction_v1",
    "order_effective_rules_v1", "liquidity_execution_v1", "order_algorithms_v1",
    liquidity_execution.SYNTHETIC_DEPTH_STP_CAPABILITY,
    liquidity_execution.PACKAGE_SYNTHETIC_DEPTH_STP_CAPABILITY,
    liquidity_execution.PACKAGE_STP_POSITION_CLOSE_CAPABILITY,
    liquidity_execution.MARKET_LIFECYCLE_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_SUFFIX_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_PROTECTION_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_LIFECYCLE_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY,
    liquidity_execution.MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY,
    liquidity_execution.BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY,
    liquidity_execution.BAR1M_THREE_TRADED_SETTLEMENT_CAPABILITY,
    carry.BAR1M_INTRAMINUTE_FUNDING_CAPABILITY,
    carry.BAR1M_MULTI_MINUTE_FUNDING_CAPABILITY,
    carry.BAR1M_FUNDING_EPISODE_CUSTODY_CAPABILITY,
    carry.BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY,
    order_execution.CAMPAIGN_ENTRY_SLOTS_CAPABILITY,
    "package_execution_v1", package_execution.PACKAGE_CASH_BUDGET_CAPABILITY, "historical_funding_entitlement_v1",
    package_execution.PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY,
    package_execution.PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY,
    "financial_stream_committed_risk_report_v1",
    "financial_received_nav_at_pending_decision_v1",
    "order_risk_observations_v1", "order_risk_observations_v2", "order_protective_handoff_v2", "financial_observation_budget_v2",
    order_risk_observations.RECORDED_RISK_CAPABILITY,
    risk.CROSS_MARGIN_CAPABILITY,
    risk.PORTFOLIO_MARGIN_CAPABILITY,
    risk.BAR1M_CROSS_MARGIN_CAPABILITY,
    risk.BAR1M_EXPANDED_POOL_CAPABILITY,
    risk.TIERED_MAINTENANCE_CAPABILITY,
    carry.ORDER_QUOTA_CAPABILITY,
    "order_business_responses_v1", "order_report_frontiers_v1", "order_protective_expiry_v1",
    order_business.STREAM_FRONTIER_CAPABILITY,
    order_business.MAINTENANCE_RESPONSE_CAPABILITY,
    order_business.AMEND_RESPONSE_CAPABILITY,
    _FX_INVALIDATION_CAPABILITY,
    _PRODUCT_REVISION_CAPABILITY,
    _ORDER_REVISION_CAPABILITY,
    _CLAIM_REVISION_CAPABILITY,
    _ACTUAL_CLOCK_CAPABILITY,
    _ACTION_RECEIPT_CAPABILITY,
    _MODELED_ACTION_RECEIPT_CAPABILITY,
    _IMPORTED_MODELED_TERMINAL_CAPABILITY,
    _IMPORTED_MODELED_WORKING_CAPABILITY,
    _IMPORTED_PRODUCT_CLAIMS_CAPABILITY,
    _IMPORTED_PRODUCT_RECEIPTS_CAPABILITY,
    _IMPORTED_CASH_RECEIPTS_CAPABILITY,
    _IMPORTED_POSITION_RECEIPTS_CAPABILITY,
    _IMPORTED_POSITION_CORRECTIONS_CAPABILITY,
    _IMPORTED_POSITION_CLAIM_CORRECTIONS_CAPABILITY,
    _IMPORTED_ORDER_RECEIPTS_CAPABILITY,
    _IMPORTED_WORKING_ORDERS_CAPABILITY,
    _IMPORTED_CUMULATIVE_ORDER_HISTORY_CAPABILITY,
    _IMPORTED_CORRECTION_HISTORY_CAPABILITY,
    _IMPORTED_COMPLETED_CORRECTION_CAPABILITY,
    order_risk_observations.RECORDED_LINEAR_PRODUCT_RISK_CAPABILITY,
    order_risk_observations.RECORDED_LINEAR_PRODUCT_RESTATEMENT_CAPABILITY,
    order_risk_observations.RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY,
    order_risk_observations.RECORDED_PRODUCT_CLAIM_BATCH_CAPABILITY,
    _MODEL_RESTATEMENT_CAPABILITY,
    _BAR_CAPABILITY,
    _BAR_AUDIT_CAPABILITY,
    _CONTINGENT_CAPABILITY,
    _RECORDED_ALGORITHM_CAPABILITY,
    _CLOSE_ALL_CAPABILITY,
    _MAINTENANCE_CAPABILITY,
    BAR1M_REPEATED_CAPABILITY,
    BAR1M_DELAYED_CAPABILITY,
    BAR1M_CROSS_MINUTE_CAPABILITY,
    BAR1M_CROSS_POOL_DELAYED_CAPABILITY, BAR1M_CROSS_POOL_FUNDING_CAPABILITY,
    BAR1M_CROSS_POOL_SECONDARY_IOC_CAPABILITY,
    BAR1M_FUNDING_CORRECTION_CAPABILITY,
    BAR1M_MULTI_SETTLEMENT_CAPABILITY, BAR1M_CROSS_POOL_MULTI_DELAY_CAPABILITY,
    BAR1M_COLLATERAL_FX_CAPABILITY,
    BAR1M_POOLED_PRIORITY_CAPABILITY,
    BAR1M_CROSS_POOL_FUNDING_SCHEDULE_CAPABILITY,
    BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY,
    VENUE_LIQUIDATION_SEQUENCE_CAPABILITY, VENUE_LIQUIDATION_CANCEL_CAPABILITY,
    OKX_LIQUIDATION_PHASE_CAPABILITY, OKX_LIQUIDATION_SEARCH_CAPABILITY,
    _MAINTENANCE_LATENCY_CAPABILITY,
    _AUDIT_CAPABILITY,
    _PARENT_CONTROL_CAPABILITY,
))
_HANDSHAKE_DEFAULT = BoundaryHandshakeV1()
_HANDSHAKE_FIELDS = frozenset(item.name for item in fields(BoundaryHandshakeV1))
_VERSION_FIELDS = tuple(name for name in BoundaryHandshakeV1.__dataclass_fields__
                        if name != "required_capabilities")
_ENVELOPE_FIELDS = frozenset(("schema_version", "handshake", "financial"))
_COMPONENT_MODULES = (
    "financial_replay", "financial_audit", "financial_observations", "carry", "product_lifecycle", "risk",
    "order_execution", "order_execution_rules", "order_recorded", "order_algorithms", "liquidity_execution",
    "package_execution", "package_events", "package_parent_control", "order_risk_observations", "order_business", "order_contingent", "order_recorded_algorithms", "order_close_all",
)


def _error(path: str, message: str) -> ContractError:
    return ContractError("INVALID_FINANCIAL_COMPONENT", path, message)


def _state(value: object, names: frozenset[str], path: str) -> None:
    state = getattr(value, "__dict__", None)
    if state is not None and (type(state) is not dict or set(state) != names):
        raise _error(path, "record state must contain only its declared fields")


def _schema(value: object, path: str) -> None:
    version = getattr(value, "schema_version", None)
    if type(value) is package_execution.PackageExecutionBundleV3:
        expected = 3
    elif type(value) in (financial_observations.FinancialObservationPlanV2,
                                   RecordedAlgorithmOrderBundleV2, ExecutionAlgorithmBundleV2,
                                   order_risk_observations.OrderRiskObservationPlanV2,
                                   FinancialAuditedReplayRequestV2,
                                   OrderExecutionRecordedRestatementV2,
                                   package_execution.PackageExecutionBundleV2):
        expected = 2
    else:
        expected = 1
    if type(version) is not int or version != expected:
        raise ContractError("SCHEMA_VERSION_MISMATCH", path + ".schema_version", f"expected version {expected}")


def _root(value: object, record_type: type, path: str) -> None:
    if type(value) is not record_type:
        raise _error(path, f"expected exact {record_type.__name__}")
    _state(value, frozenset(item.name for item in fields(record_type)), path)
    _schema(value, path)


def _financial_root(value: object, path: str = "financial") -> None:
    """Check only the two exact financial root schemas, without copying fields."""
    _root(value, FinancialAuditedReplayRequestV2 if type(value) is FinancialAuditedReplayRequestV2
          else FinancialReplayRequest, path)


def _tuple(value: object, path: str) -> tuple:
    if type(value) is not tuple:
        raise _error(path, "expected an immutable tuple")
    return value


def _bar1m_fixing_extends_publication(events, orders) -> bool:
    """Require the fixing receipt gate when it advances the previous clock."""
    latency = orders.profile.feedback_latency_ns
    fixings = tuple(event for event in events
                    if event.kind in ("funding_entitlement", financial_hedge.ENTITLEMENT)
                    and type(event.received_at) is int and event.received_at > event.available_at + latency)
    if not fixings:
        return False
    bills = tuple(event for event in events if event.kind in ("funding_payment", "funding_correction")
                  and type(event.received_at) is int)
    for bar in orders.liquidity_bundle.events:
        if type(bar) is not liquidity_execution.ModeledBarPathEventV1:
            continue
        previous_receipt = max(bar.received_at, bar.available_at + latency)
        fixing_receipt = max((row.received_at for row in fixings if row.available_at < bar.available_at),
                             default=previous_receipt)
        if fixing_receipt > previous_receipt and not any(
                bill.available_at < bar.available_at and bill.received_at >= fixing_receipt for bill in bills):
            return True
    return False


def _required_capabilities(financial: FinancialReplayRequest) -> tuple[str, ...]:
    _financial_root(financial)
    required = set(_BASE_CAPABILITIES)
    required.update(audit_capabilities(financial))
    required.update(financial_hedge.required_capabilities(financial))
    required.update(product_revision_capabilities(financial))
    required.update(order_revision_capabilities(financial))
    required.update(claim_revision_capabilities(financial))
    required.update(model_restatement_capabilities(financial))
    if validate_fx_invalidation(financial):
        required.add(_FX_INVALIDATION_CAPABILITY)
    required.update(controller_capabilities(financial))
    required.update(contingent_capabilities(financial))
    required.update(close_all_capabilities(financial))
    required.update(maintenance_capabilities(financial))
    required.update(risk.required_cross_margin_capabilities(financial))
    required.update(risk.required_portfolio_margin_capabilities(financial))
    required.update(risk.required_tiered_maintenance_capabilities(financial))
    required.update(risk.required_venue_linear_capabilities(financial))
    required.update(risk.required_binance_account_capabilities(financial))
    required.update(risk.required_okx_options_capabilities(financial))
    required.update(carry.order_quota_capabilities(financial.carry_bundle))
    required.update(order_risk_observations.recorded_linear_product_risk_capabilities(financial))
    required.update(order_algorithms.protective_handoff_capabilities(financial))
    for name, record_type, capability in (
        ("carry_bundle", carry.CarryBundle, "financial_carry_v1"),
        ("product_bundle", product_lifecycle.ProductBundle, "financial_products_v1"),
        ("risk_request", risk.RiskRequest, "financial_risk_v1"),
        ("order_bundle", type(financial.order_bundle)
         if type(financial.order_bundle) in (RecordedAlgorithmOrderBundleV2, order_execution.CampaignEntryOrderBundleV1)
         else order_execution.OrderExecutionBundle, "order_execution_v1"),
    ):
        component = getattr(financial, name)
        if component is not None:
            _root(component, record_type, "financial." + name)
            required.add(capability)
    observation = financial.observation_plan
    if observation is not None:
        if type(observation) is financial_observations.FinancialObservationPlanV2:
            _root(observation, financial_observations.FinancialObservationPlanV2,
                  "financial.observation_plan")
            required.add("financial_observation_budget_v2")
        else:
            _root(observation, financial_observations.FinancialObservationPlan,
                  "financial.observation_plan")
        required.add("financial_observations_v1")
    if financial.carry_bundle is not None:
        # Entitlement history depends on these event clocks, not just bundle presence.
        for event in _tuple(financial.carry_bundle.events, "financial.carry_bundle.events"):
            if type(event) is not carry.CarryEvent or type(event.kind) is not str:
                raise _error("financial.carry_bundle.events", "expected exact CarryEvent records")
            if event.kind == "funding_entitlement":
                if type(event.economic_at) is not int or type(event.available_at) is not int:
                    raise _error("financial.carry_bundle.events", "entitlement clocks must be Python ints")
                if event.available_at > event.economic_at:
                    required.add("historical_funding_entitlement_v1")
    orders = financial.order_bundle
    if orders is not None:
        required.update(recorded_algorithm_capabilities(financial))
        prefix = "financial.order_bundle."
        if orders.initial_risk is not None:
            _root(orders.initial_risk, risk.RiskRequest, prefix + "initial_risk")
            required.add("financial_risk_v1")
        if orders.risk_observation_plan is not None:
            plan = orders.risk_observation_plan
            capability = order_risk_observations.risk_observation_capability(plan)
            if capability is None:
                raise _error(prefix + "risk_observation_plan", "expected exact supported order-risk observation plan")
            _root(plan, type(plan), prefix + "risk_observation_plan")
            required.add(capability)
        if (_tuple(orders.fee_profiles, prefix + "fee_profiles")
                or _tuple(orders.definition_events, prefix + "definition_events")):
            required.add("order_effective_rules_v1")
        reports = _tuple(getattr(orders, "recorded_reports", ()), prefix + "recorded_reports")
        if reports:
            required.add("order_recorded_reports_v1")
            if any(type(report) in (OrderExecutionRecordedReport, OrderExecutionRecordedRestatementV2)
                   and type(report.mode) is str
                   and report.mode == "cumulative" and type(report.report_revision) is int
                   and report.report_revision > 0 for report in reports):
                required.add(RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY)
            if any(type(report) is OrderExecutionRecordedRestatementV2 for report in reports):
                required.add(RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY)
            if any(type(report) is OrderExecutionRecordedCorrectionGroupV1 for report in reports):
                required.add(RECORDED_CORRECTION_GROUP_CAPABILITY)
            if any(type(report) is OrderExecutionRecordedCorrectionBatchV1 for report in reports):
                required.add(RECORDED_CORRECTION_BATCH_CAPABILITY)
        package_type = type(orders.package_bundle)
        if package_type not in (package_execution.PackageExecutionBundleV2, package_execution.PackageExecutionBundleV3):
            package_type = package_execution.PackageExecutionBundle
        for name, record_type, capability in (
            ("liquidity_bundle", liquidity_execution.SyntheticDepthStpBundleV1
             if type(orders.liquidity_bundle) is liquidity_execution.SyntheticDepthStpBundleV1
             else liquidity_execution.LiquidityExecutionBundle, "liquidity_execution_v1"),
            ("algorithm_bundle", ExecutionAlgorithmBundleV2 if type(orders.algorithm_bundle) is ExecutionAlgorithmBundleV2
             else order_algorithms.ExecutionAlgorithmBundle, "order_algorithms_v1"),
            ("package_bundle", package_type, "package_execution_v1"),
        ):
            component = getattr(orders, name)
            if component is not None:
                _root(component, record_type, prefix + name)
                required.add(capability)
        if type(orders.liquidity_bundle) is liquidity_execution.SyntheticDepthStpBundleV1:
            required.add(liquidity_execution.SYNTHETIC_DEPTH_STP_CAPABILITY)
        modeled_path_caps = liquidity_execution.modeled_bar_path_capabilities(orders.liquidity_bundle)
        required.update(modeled_path_caps)
        active_maintenance = liquidity_execution.MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY in modeled_path_caps
        if active_maintenance:
            if financial.carry_bundle is not None and any(
                    event.kind == "funding_correction" for event in financial.carry_bundle.events):
                required.add(BAR1M_FUNDING_CORRECTION_CAPABILITY)
            required.update((_MAINTENANCE_CAPABILITY, "financial_stream_committed_risk_report_v1"))
            carry_events = () if financial.carry_bundle is None else financial.carry_bundle.events
            if _bar1m_fixing_extends_publication(carry_events, orders):
                required.add(carry.BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY)
            funding_events = tuple(event for event in carry_events if event.kind in carry.FUNDING_PAIR_KINDS)
            if funding_events:
                required.add(carry.BAR1M_INTRAMINUTE_FUNDING_CAPABILITY)
            if sum(event.kind == "funding_entitlement" for event in funding_events) > 1 or any(
                    event.kind == "funding_payment" and type(event.received_at) is int and any(
                        event.available_at < bar.bar_open_at and bar.economic_at < event.received_at
                        for bar in orders.liquidity_bundle.events)
                    for event in funding_events):
                required.add(carry.BAR1M_MULTI_MINUTE_FUNDING_CAPABILITY)
        if modeled_path_caps and orders.algorithm_bundle is not None:
            lifecycle = active_maintenance or liquidity_execution.MODELED_BAR_PATH_LIFECYCLE_CAPABILITY in modeled_path_caps
            if not lifecycle and liquidity_execution.MODELED_BAR_PATH_SUFFIX_CAPABILITY not in modeled_path_caps:
                raise ContractError("UNSUPPORTED_MODELED_BAR_PATH_PROTECTION", prefix + "algorithm_bundle",
                                    "native protection requires the explicit modeled path suffix")
            accounts = financial.accounts[:1] if (risk.uses_bar1m_cross_margin(orders)
                       or financial_hedge.BAR_JOINT_CAPABILITY in required) else financial.accounts
            validate_modeled_bar_path_protection(
                orders, accounts, physical_hedge=financial_hedge.bar1m_hedge_profile(financial),
                execution_end_at=orders.liquidity_bundle.profile.execution_end_at,
                active_maintenance=active_maintenance,
            )
            required.add(liquidity_execution.MODELED_BAR_PATH_PROTECTION_CAPABILITY)
            if lifecycle:
                required.add(liquidity_execution.MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY)
        if type(orders.package_bundle) is package_execution.PackageExecutionBundleV2:
            _root(orders.package_bundle.parent_controls, PackageParentControlPlanV1,
                  prefix + "package_bundle.parent_controls")
            package_execution.PackageExecutionBundleV2.__post_init__(orders.package_bundle)
            required.add(_PARENT_CONTROL_CAPABILITY)
        if package_type is package_execution.PackageExecutionBundleV3:
            package_type.__post_init__(orders.package_bundle)
        if orders.package_bundle is not None and _tuple(
                orders.package_bundle.risk_updates, prefix + "package_bundle.risk_updates"):
            required.add("financial_risk_v1")
        if orders.business_response_plan is not None:
            _root(orders.business_response_plan, order_business.OrderBusinessResponsePlan,
                  prefix + "business_response_plan")
        required.update(order_business.required_order_capabilities(orders))
        required.update(order_execution.campaign_entry_capabilities(orders))
    return tuple(sorted(required))


def _validate_handshake(handshake: object, required: tuple[str, ...]) -> None:
    if type(handshake) is not BoundaryHandshakeV1:
        raise ContractError("SCHEMA_HANDSHAKE_REQUIRED", "handshake", "expected exact BoundaryHandshakeV1")
    _state(handshake, _HANDSHAKE_FIELDS, "handshake")
    for name in _VERSION_FIELDS:
        value = getattr(handshake, name)
        if type(value) is not str or value != getattr(_HANDSHAKE_DEFAULT, name):
            raise ContractError("SCHEMA_VERSION_MISMATCH", "handshake." + name,
                                "expected the default boundary schema/API/ABI")
    caps = _tuple(handshake.required_capabilities, "handshake.required_capabilities")
    if any(type(capability) is not str for capability in caps):
        raise _error("handshake.required_capabilities", "capabilities must be exact strings")
    if len(set(caps)) != len(caps):
        raise ContractError("DUPLICATE_CAPABILITY", "handshake.required_capabilities", "capabilities must be unique")
    unknown = sorted(set(caps) - _SUPPORTED_CAPABILITIES)
    if unknown:
        raise ContractError("UNSUPPORTED_CAPABILITY", "handshake.required_capabilities", ", ".join(unknown))
    missing = sorted(set(required) - set(caps))
    if missing:
        raise ContractError("MISSING_REQUIRED_CAPABILITY", "handshake.required_capabilities", ", ".join(missing))


@lru_cache(maxsize=1)
def _component_contracts() -> dict:
    modules = tuple(import_module("." + name, __package__) for name in _COMPONENT_MODULES)
    records = {
        value for module in modules for value in vars(module).values()
        if isinstance(value, type) and is_dataclass(value)
        and value.__module__ == module.__name__ and value.__dataclass_params__.frozen
    }
    # Only these shared records are financial leaves; do not register their modules.
    records.update((LevelSpecV1, QuantitySpecV1))
    namespace = {record.__name__: record for record in records}
    contracts = {}
    for record in records:
        module = import_module(record.__module__)
        hints = get_type_hints(record, globalns=vars(module), localns=namespace)
        contracts[record] = tuple((item, hints[item.name]) for item in fields(record))
    return contracts


def _matches(value: object, expected: object) -> bool:
    origin, arguments = get_origin(expected), get_args(expected)
    if origin in (Union, UnionType):
        return any(_matches(value, item) for item in arguments)
    if origin is Literal:
        return any(type(value) is type(item) and value == item for item in arguments)
    if origin is tuple:
        return type(value) is tuple
    if expected is float:
        return type(value) in (int, float)
    return type(value) is expected


def _validate_tree(value: object, expected: object, path: str,
                   contracts: dict, active: set, checked: set) -> None:
    if not _matches(value, expected):
        raise _error(path, f"expected immutable typed {expected}")
    origin, arguments = get_origin(expected), get_args(expected)
    if origin in (Union, UnionType):
        expected = next(item for item in arguments if _matches(value, item))
        origin, arguments = get_origin(expected), get_args(expected)
    if origin is Literal or expected in (str, int, float, bool, type(None), RoundingMode):
        return
    identity = (id(value), expected)
    if id(value) in active:
        raise _error(path, "cyclic component records are unsupported")
    if identity in checked:
        return
    active.add(id(value))
    try:
        if origin is tuple:
            if len(arguments) == 2 and arguments[1] is Ellipsis:
                for index, item in enumerate(value):
                    _validate_tree(item, arguments[0], f"{path}[{index}]", contracts, active, checked)
            else:
                if len(value) != len(arguments):
                    raise _error(path, "tuple width differs from the declared schema")
                for index, (item, item_type) in enumerate(zip(value, arguments)):
                    _validate_tree(item, item_type, f"{path}[{index}]", contracts, active, checked)
        else:
            if type(value) not in contracts:
                raise _error(path, "record type is not an allowed financial component")
            contract = contracts[type(value)]
            _state(value, frozenset(item.name for item, _ in contract), path)
            for item, item_type in contract:
                child = getattr(value, item.name)
                if item.name == "schema_version":
                    _schema(value, path)
                _validate_tree(child, item_type, path + "." + item.name, contracts, active, checked)
    except AttributeError as error:
        raise _error(path, "component record has an incomplete field state") from error
    finally:
        active.remove(id(value))
    checked.add(identity)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialExecutionRequestV1:
    """Opt-in envelope retaining the exact existing financial request object.

    Construction and validate check headers, component roots and cold feature
    requirements. validate_components performs the full strict ingress walk,
    not a per-bridge copy. Native capability negotiation remains mandatory.
    """

    financial: FinancialReplayRequest | FinancialAuditedReplayRequestV2
    handshake: BoundaryHandshakeV1 | None = None
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        if self.handshake is None:
            object.__setattr__(self, "handshake", BoundaryHandshakeV1(
                required_capabilities=_required_capabilities(self.financial)))
        self.validate()

    def validate(self) -> None:
        """Recheck headers, root schemas and requirements, including tampering."""
        if type(self) is not FinancialExecutionRequestV1:
            raise _error("financial_request", "expected exact FinancialExecutionRequestV1")
        _state(self, _ENVELOPE_FIELDS, "financial_request")
        _schema(self, "financial_request")
        _validate_handshake(self.handshake, _required_capabilities(self.financial))

    def validate_components(self) -> None:
        """Validate immutable field types once at native cold ingress, not economics."""
        self.validate()
        _validate_tree(self.financial, FinancialReplayRequest | FinancialAuditedReplayRequestV2, "financial",
                       _component_contracts(), set(), set())

    @classmethod
    def from_mapping(cls, value: dict) -> FinancialExecutionRequestV1:
        """Read exactly three envelope fields; financial must already be typed.

        Only a complete typed handshake or an exact eight-field dict is read.
        A handshake dict may use a list of strings, normalized to a sealed tuple.
        This method does not deserialize financial JSON or arbitrary objects.
        """
        if cls is not FinancialExecutionRequestV1:
            raise _error("financial_request", "envelope subclasses are unsupported")
        if (type(value) is not dict or any(type(key) is not str for key in value)
                or set(value) != _ENVELOPE_FIELDS):
            raise _error("financial_request", "expected exactly schema_version, handshake and financial")
        if type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise ContractError("SCHEMA_VERSION_MISMATCH", "schema_version", "expected version 1")
        handshake = value["handshake"]
        if type(handshake) is dict:
            if (any(type(key) is not str for key in handshake)
                    or set(handshake) != _HANDSHAKE_FIELDS):
                raise _error("handshake", "every boundary schema/API/ABI/capability field is required")
            if any(type(handshake[name]) is not str for name in _VERSION_FIELDS):
                raise _error("handshake", "boundary versions must be exact strings")
            caps = handshake["required_capabilities"]
            if type(caps) not in (tuple, list) or any(type(cap) is not str for cap in caps):
                raise _error("handshake.required_capabilities", "expected a tuple or list of exact strings")
            handshake = BoundaryHandshakeV1(**handshake)
        if type(handshake) is not BoundaryHandshakeV1:
            raise ContractError("SCHEMA_HANDSHAKE_REQUIRED", "handshake", "expected a complete boundary handshake")
        return cls(financial=value["financial"], handshake=handshake)


def _guard_untyped_modeled_bar_path(value: FinancialReplayRequest) -> None:
    orders = value.order_bundle
    bundle = None if orders is None else orders.liquidity_bundle
    if not isinstance(bundle, liquidity_execution.LiquidityExecutionBundle):
        return
    if bundle.profile.fidelity in (liquidity_execution.MODELED_BAR_PATH_LIFECYCLE_CAPABILITY,
                                   *liquidity_execution.MODELED_BAR_PATH_MAINTENANCE_FIDELITIES):
        raise ContractError("SCHEMA_HANDSHAKE_REQUIRED", "financial_request",
                            "modeled BAR path lifecycle requires a typed financial envelope")
    if orders.algorithm_bundle is not None and liquidity_execution.modeled_bar_path_capabilities(bundle):
        raise ContractError("SCHEMA_HANDSHAKE_REQUIRED", "financial_request",
                            "modeled BAR path protection requires a typed financial envelope")


def financial_component(value: object) -> FinancialReplayRequest:
    """Unwrap a checked envelope, preserving the legacy component-direct path."""
    if type(value) is dict:
        return FinancialExecutionRequestV1.from_mapping(value).financial
    if type(value) is FinancialExecutionRequestV1:
        value.validate()
        return value.financial
    if isinstance(value, FinancialReplayRequest):
        _guard_untyped_modeled_bar_path(value)
        return value
    raise _error("financial_request", "expected a strict envelope dict, FinancialExecutionRequestV1 or FinancialReplayRequest")
