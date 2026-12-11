"""Explicit native-currency financial replay; no matching or Python ledger.

This opt-in internal contract does not change the legacy fill_replay endpoint.
Currency amounts are integer counts of the declared quantum. Price strings are
exact ingress values; product analytics retain the declared binary pricing law.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING
from .carry import CarryBundle
from .product_lifecycle import ProductBundle
from .financial_observations import FinancialObservationPlan, FinancialObservationPlanV2

if TYPE_CHECKING:
    from .risk import RiskRequest
    from .order_execution import CampaignEntryOrderBundleV1, OrderExecutionBundle
    from .order_recorded_algorithms import RecordedAlgorithmOrderBundleV2


RECORDED_REVISION_FRONTIER_CAPABILITY = "order_recorded_revision_frontier_v1"
RECORDED_FILLED_TERMINAL_CAPABILITY = "order_recorded_filled_terminal_frontier_v1"
RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY = "order_recorded_cumulative_confirmation_v1"
RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY = "order_recorded_cumulative_working_correction_v1"
RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY = "order_recorded_cumulative_restatement_v2"
RECORDED_CORRECTION_GROUP_CAPABILITY = "order_recorded_correction_group_v1"
RECORDED_CORRECTION_BATCH_CAPABILITY = "order_recorded_correction_batch_v1"
RECORDED_WORKING_SPOT_REDUCTION_CORRECTION_CAPABILITY = "order_recorded_working_spot_reduction_correction_v1"
RECORDED_WORKING_SPOT_REDUCTION_GROUP_CAPABILITY = "order_recorded_working_spot_reduction_group_v1"
MODELED_IMMEDIATE_MATCH_CAPABILITY = "order_modeled_immediate_match_frontier_v1"
MODELED_OPPORTUNITY_ELIGIBILITY_CAPABILITY = "order_modeled_opportunity_eligibility_v1"
MODELED_IMMEDIATE_MATCH_OWNERSHIP_CAPABILITY = "order_modeled_immediate_match_ownership_v1"
DEPTH_QUOTE_FOK_CAPABILITY = "order_depth_quote_fok_residual_v1"
DEPTH_DEFINITION_EPOCH_CAPABILITY = "order_depth_definition_epoch_v1"
MODELED_PRICE_GRID_RESERVE_CAPABILITY = "order_modeled_price_grid_reserve_v1"


@dataclass(frozen=True, slots=True)
class FinancialCurrency:
    quantum: str
    rounding: str = "half_even"
    principal_limit: int = 0


@dataclass(frozen=True, slots=True)
class FinancialInstrument:
    settlement: int
    quantity_quantum: str
    multiplier: str = "1"
    product: str = "linear"
    price_domain: str = "positive"


@dataclass(frozen=True, slots=True)
class FinancialPrice:
    value: float
    economic_at: int
    available_at: int
    revision: int = 0
    maximum_age_ns: int = 0


@dataclass(frozen=True, slots=True)
class FinancialOpeningReservation:
    reservation_id: int
    account: int
    parent_id: int
    package_id: int
    resources: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class FinancialOpeningTransferClaim:
    claim_id: int
    source_account: int
    destination_account: int
    currency: int
    count: int


@dataclass(frozen=True, slots=True)
class FinancialOperation:
    operation_id: int
    source_event_id: int
    kind: str
    payload: tuple[int, ...]
    economic_at: int
    available_at: int
    price: str = "0"
    fees: tuple[tuple[int, int, int], ...] = ()
    resources: tuple[tuple[int, int], ...] = ()
    reservation_id: int | None = None
    causation_id: int | None = None
    correlation_id: int = 0
    definition_revision: int = 0
    revision: int = 0
    replacement: FinancialOperation | None = None


@dataclass(frozen=True, slots=True)
class FinancialReplayRequest:
    accounts: tuple[int, ...]
    currencies: tuple[FinancialCurrency, ...]
    operations: tuple[FinancialOperation, ...]
    as_of: int
    reporting_currency: int
    fx: tuple[FinancialPrice | None, ...]
    instruments: tuple[FinancialInstrument, ...] = ()
    opening_balances: tuple[tuple[int, int, tuple[int, ...]], ...] = ()
    opening_positions: tuple[tuple[int, int, int, float, int], ...] = ()
    opening_reservations: tuple[FinancialOpeningReservation, ...] = ()
    opening_transfer_claims: tuple[FinancialOpeningTransferClaim, ...] = ()
    marks: tuple[FinancialPrice | None, ...] = ()
    haircuts: tuple[float, ...] = ()
    locked_collateral: tuple[bool, ...] = ()
    profile_revision: int = 0
    admission: str = "recorded_fact"
    retention: str = "score"
    maximum_operations: int = 100_000
    carry_bundle: CarryBundle | None = None
    product_bundle: ProductBundle | None = None
    risk_request: RiskRequest | None = None
    order_bundle: OrderExecutionBundle | CampaignEntryOrderBundleV1 | RecordedAlgorithmOrderBundleV2 | None = None
    observation_plan: FinancialObservationPlan | FinancialObservationPlanV2 | None = None
    schema_version: int = field(default=1, init=False)


def native_financial_module(request: FinancialReplayRequest) -> Any:
    """Check one shared native boundary without executing a financial run."""
    from .financial_transport import FinancialExecutionRequestV1, financial_component
    from .fx_invalidation import CAPABILITY, validate_fx_invalidation
    from .liquidity_execution import modeled_bar_path_capabilities
    from .order_business import OrderBusinessResponsePlan, required_order_capabilities
    from .order_execution import campaign_entry_capabilities
    from .order_bar_controller import required_capabilities as controller_capabilities
    from .order_contingent import required_capabilities as contingent_capabilities
    from .order_recorded_algorithms import required_capabilities as recorded_algorithm_capabilities
    from .order_risk_observations import recorded_linear_product_risk_capabilities, risk_observation_capability
    from .order_close_all import required_capabilities as close_all_capabilities
    from .order_maintenance import required_capabilities as maintenance_capabilities
    from .financial_audit import required_capabilities as audit_capabilities
    from .package_parent_control import required_capabilities as parent_capabilities
    from .risk import required_cross_margin_capabilities
    envelope = FinancialExecutionRequestV1.from_mapping(request) if type(request) is dict else request
    request = financial_component(envelope)
    orders = request.order_bundle
    liquidity = orders.liquidity_bundle if orders is not None else None
    if liquidity is not None and liquidity.profile.fidelity == "bar_conditional" and any(
        event.kind == "bar" and event.economic_at != event.available_at for event in liquidity.events
    ):
        from ..contracts._shared import ContractError

        raise ContractError(
            "UNSUPPORTED_BAR_CLOSE_AVAILABILITY",
            "liquidity_bundle.events",
            "Native bar_conditional v1 requires availability at the economic close. Client receipt may follow the close.",
        )
    audit_requirements = audit_capabilities(request)
    from .carry import order_quota_capabilities
    from .risk import required_tiered_maintenance_capabilities

    cross_margin = (*required_cross_margin_capabilities(request),
                    *required_tiered_maintenance_capabilities(request))
    product_order_capabilities = recorded_linear_product_risk_capabilities(request)
    quota_requirements = order_quota_capabilities(request.carry_bundle)
    bar_capabilities = controller_capabilities(request)
    bracket_capabilities = contingent_capabilities(request)
    recorded_capabilities = recorded_algorithm_capabilities(request)
    from .order_algorithms import protective_handoff_capabilities
    handoff_capabilities = protective_handoff_capabilities(request)
    close_capabilities = close_all_capabilities(request)
    maintenance_requirements = maintenance_capabilities(request)
    parent_requirements = parent_capabilities(request)
    from .financial_product_revision import required_capabilities as product_revision_capabilities, validate_native_descriptor as validate_product_revision_native
    product_revision_requirements = product_revision_capabilities(request)
    from .order_financial_revision import required_capabilities as order_revision_capabilities, validate_native_descriptor as validate_order_revision_native
    order_revision_requirements = order_revision_capabilities(request)
    from .financial_claim_revision import required_capabilities as claim_revision_capabilities, validate_native_descriptor as validate_claim_revision_native
    claim_revision_requirements = claim_revision_capabilities(request)
    from .financial_model_restatement import required_capabilities as model_restatement_capabilities, validate_native_descriptor as validate_model_restatement_native
    model_restatement_requirements = model_restatement_capabilities(request)
    needs_fx_invalidation = (type(envelope) is not FinancialExecutionRequestV1
                             and validate_fx_invalidation(request))
    order_capabilities = ()
    if request.order_bundle is not None:
        plan = request.order_bundle.business_response_plan
        if plan is not None:
            if type(plan) is not OrderBusinessResponsePlan:
                raise TypeError("business_response_plan must be OrderBusinessResponsePlan")
            plan.validate_bundle(request.order_bundle)
        order_capabilities = (required_order_capabilities(request.order_bundle) + product_order_capabilities
                              + campaign_entry_capabilities(request.order_bundle))
        if type(envelope) is not FinancialExecutionRequestV1:
            order_capabilities += modeled_bar_path_capabilities(liquidity)
        risk_capability = risk_observation_capability(request.order_bundle.risk_observation_plan)
        if risk_capability is not None:
            order_capabilities += (risk_capability,)
    import _quantbt_native as native

    from .financial_actual_clock import CAPABILITY as ACTUAL_CLOCK_CAPABILITY, validate_native_descriptor as validate_actual_clock_native

    if type(envelope) is FinancialExecutionRequestV1:
        from ..contracts.compatibility import require_native_boundary
        require_native_boundary(envelope.handshake, native)
    elif quota_requirements or cross_margin or handoff_capabilities or needs_fx_invalidation or order_capabilities or bar_capabilities or bracket_capabilities or recorded_capabilities or close_capabilities or maintenance_requirements or audit_requirements or parent_requirements or product_revision_requirements or order_revision_requirements or claim_revision_requirements or model_restatement_requirements:
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        required = set(order_capabilities)
        required.update(cross_margin)
        required.update(quota_requirements)
        if needs_fx_invalidation:
            required.add(CAPABILITY)
        required.update(bar_capabilities)
        required.update(bracket_capabilities)
        required.update(handoff_capabilities)
        required.update(recorded_capabilities)
        required.update(close_capabilities)
        required.update(maintenance_requirements)
        required.update(audit_requirements)
        required.update(parent_requirements)
        required.update(product_revision_requirements)
        required.update(order_revision_requirements)
        required.update(claim_revision_requirements)
        required.update(model_restatement_requirements)
        require_native_boundary(BoundaryHandshakeV1(required_capabilities=tuple(sorted(required))), native)

    from .order_risk_observations import RecordedOrderRiskObservationPlanV1
    spot = orders is not None and any(instrument.kind == 'spot' for instrument in orders.instruments)
    recorded_orders = orders is not None and (bool(orders.recorded_reports)
        or type(orders.risk_observation_plan) is RecordedOrderRiskObservationPlanV1)
    if orders is not None and orders.opportunities and not recorded_orders:
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        require_native_boundary(BoundaryHandshakeV1(
            required_capabilities=(MODELED_IMMEDIATE_MATCH_CAPABILITY, MODELED_OPPORTUNITY_ELIGIBILITY_CAPABILITY,
                                   MODELED_IMMEDIATE_MATCH_OWNERSHIP_CAPABILITY)), native)
    if orders is not None and orders.liquidity_bundle is not None:
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        from .liquidity_execution import SYNTHETIC_DEPTH_STP_CAPABILITY, SyntheticDepthStpBundleV1
        required = (DEPTH_QUOTE_FOK_CAPABILITY, DEPTH_DEFINITION_EPOCH_CAPABILITY)
        if type(orders.liquidity_bundle) is SyntheticDepthStpBundleV1:
            orders.liquidity_bundle.__post_init__()
            required += (SYNTHETIC_DEPTH_STP_CAPABILITY,)
        require_native_boundary(BoundaryHandshakeV1(
            required_capabilities=required), native)
    if orders is not None and request.admission == "model_proposal" and any(
        rule.binding.upper_price_ticks is not None
        and rule.binding.upper_price_ticks % rule.price_tick_multiple for rule in orders.definition_events
    ):
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        require_native_boundary(BoundaryHandshakeV1(
            required_capabilities=(MODELED_PRICE_GRID_RESERVE_CAPABILITY,)), native)
    if orders is not None and (recorded_orders or any(op.kind == "correction" for op in request.operations)):
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        from .order_recorded import (OrderExecutionRecordedCorrectionBatchV1, OrderExecutionRecordedCorrectionGroupV1,
                                     OrderExecutionRecordedRestatementV2)
        # Runtime capability checks leave the original envelope and retained
        # request identities usable for historical audit and result readback.
        integrity_capabilities = ('order_revised_reduce_integrity_v1',)
        if spot:
            integrity_capabilities = (*integrity_capabilities, 'order_revised_spot_reduce_integrity_v1')
        if recorded_orders:
            integrity_capabilities = (
                'order_recorded_limit_and_reduce_integrity_v1',
                RECORDED_FILLED_TERMINAL_CAPABILITY,
                RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY,
                RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY,
                RECORDED_REVISION_FRONTIER_CAPABILITY,
                *integrity_capabilities,
            )
            if spot:
                integrity_capabilities = (*integrity_capabilities, 'order_recorded_spot_reduce_integrity_v1')
            if any(type(report) is OrderExecutionRecordedRestatementV2 for report in orders.recorded_reports):
                integrity_capabilities = (*integrity_capabilities, RECORDED_CUMULATIVE_RESTATEMENT_CAPABILITY)
            if any(type(report) is OrderExecutionRecordedCorrectionGroupV1 for report in orders.recorded_reports):
                integrity_capabilities = (*integrity_capabilities, RECORDED_CORRECTION_GROUP_CAPABILITY)
            if any(type(report) is OrderExecutionRecordedCorrectionBatchV1 for report in orders.recorded_reports):
                integrity_capabilities = (*integrity_capabilities, RECORDED_CORRECTION_BATCH_CAPABILITY)
        require_native_boundary(BoundaryHandshakeV1(
            required_capabilities=integrity_capabilities), native)

    if product_revision_requirements:
        validate_product_revision_native(native)
    if order_revision_requirements:
        validate_order_revision_native(native)
    if claim_revision_requirements:
        validate_claim_revision_native(native)
    if type(envelope) is FinancialExecutionRequestV1 and ACTUAL_CLOCK_CAPABILITY in envelope.handshake.required_capabilities:
        validate_actual_clock_native(native)
    if type(envelope) is FinancialExecutionRequestV1:
        from .financial_action_receipts import CAPABILITY as RECEIPT_CAPABILITY, validate_native_descriptor as validate_receipt_native
        if RECEIPT_CAPABILITY in envelope.handshake.required_capabilities:
            validate_receipt_native(native)
    if model_restatement_requirements:
        validate_model_restatement_native(native)

    if request.observation_plan is not None:
        if (type(request.observation_plan) is not FinancialObservationPlanV2
                and not isinstance(request.observation_plan, FinancialObservationPlan)):
            raise TypeError("observation_plan must be FinancialObservationPlan or FinancialObservationPlanV2")
        request.observation_plan.validate_horizon(request.as_of)
        if type(request.observation_plan) is FinancialObservationPlanV2:
            budget_version = getattr(native, "FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION", 0)
            output_version = getattr(native, "FINANCIAL_OBSERVATION_SCHEMA_VERSION", 0)
            if (type(budget_version) is not int or budget_version != 2
                    or type(output_version) is not int or output_version != 1):
                raise RuntimeError("native wheel lacks financial observation budget v2 with observations v1; no silent budget fallback")
        elif getattr(native, "FINANCIAL_OBSERVATION_SCHEMA_VERSION", 0) != 1:
            raise RuntimeError("native wheel lacks financial observations v1; no terminal-NAV reconstruction")

    from .carry import requires_historical_funding
    if (requires_historical_funding(request.carry_bundle)
            and getattr(native, "FUNDING_ENTITLEMENT_HISTORY_SCHEMA_VERSION", 0) != 1):
        raise RuntimeError("native wheel lacks historical funding entitlement v1; no current-position or zero fallback")

    execute = getattr(native, "run_financial_account_v1", None)
    if execute is None:
        raise RuntimeError("native wheel lacks financial-account request v1; no legacy fallback")
    if request.carry_bundle is not None and getattr(native, "FINANCIAL_CARRY_SCHEMA_VERSION", 0) != request.carry_bundle.schema_version:
        raise RuntimeError("native wheel lacks compatible financial-carry schema; no silent carry fallback")
    if request.product_bundle is not None and getattr(native, "FINANCIAL_PRODUCT_SCHEMA_VERSION", 0) != request.product_bundle.schema_version:
        raise RuntimeError("native wheel lacks compatible product-lifecycle schema; no silent product fallback")
    if request.risk_request is not None and getattr(native, "FINANCIAL_RISK_SCHEMA_VERSION", 0) != request.risk_request.schema_version:
        raise RuntimeError("native wheel lacks compatible financial-risk schema; no silent gross fallback")
    # V2 retains the base order ABI; its additional reader is capability-gated.
    if handoff_capabilities and (type(getattr(native, "ORDER_PROTECTIVE_HANDOFF_SCHEMA_VERSION", None)) is not int
                                 or native.ORDER_PROTECTIVE_HANDOFF_SCHEMA_VERSION != 2):
        raise RuntimeError("native wheel lacks protective handoff v2; no parallel-exit fallback")
    order_schema = 1 if recorded_capabilities else (None if request.order_bundle is None else request.order_bundle.schema_version)
    if request.order_bundle is not None and getattr(native, "ORDER_EXECUTION_SCHEMA_VERSION", 0) != order_schema:
        raise RuntimeError("native wheel lacks compatible order-execution schema; no silent replay-only fallback")
    if request.order_bundle is not None and request.order_bundle.risk_observation_plan is not None:
        request.order_bundle.risk_observation_plan.validate_bundle(request.order_bundle)
        from .order_risk_observations import OrderRiskObservationPlanV2, RecordedOrderRiskObservationPlanV1
        from .risk import OKX_OPTION_EXPIRY_CAPABILITY

        plan_type = type(request.order_bundle.risk_observation_plan)
        modeled_option_expiry = (plan_type is OrderRiskObservationPlanV2
            and type(envelope) is FinancialExecutionRequestV1
            and OKX_OPTION_EXPIRY_CAPABILITY in envelope.handshake.required_capabilities)
        if (request.product_bundle is not None and plan_type is not RecordedOrderRiskObservationPlanV1
                and not modeled_option_expiry):
            raise ValueError("modeled committed order-risk observations do not support product-managed marks")
        if request.order_bundle.initial_risk.frame.risk_currency != request.reporting_currency:
            raise ValueError("committed order-risk prices require the declared risk/reporting numeraire to match")
        if plan_type is RecordedOrderRiskObservationPlanV1:
            if request.risk_request is not None:
                raise ValueError("recorded risk reports use the same initial_risk policy at the actual frontier")
        elif plan_type is OrderRiskObservationPlanV2:
            if getattr(native, "ORDER_RISK_OBSERVATION_V2_SCHEMA_VERSION", 0) != 2:
                raise RuntimeError("native wheel lacks order-risk observations v2; no fixed-price or timestamp fallback")
        elif getattr(native, "ORDER_RISK_OBSERVATION_SCHEMA_VERSION", 0) != 1:
            raise RuntimeError("native wheel lacks order-risk observations v1; no stale-frame or timestamp fallback")
    if (request.order_bundle is not None and request.order_bundle.recorded_reports
            and getattr(native, "ORDER_RECORDED_REPORT_SCHEMA_VERSION", 0) != 1):
        raise RuntimeError("native wheel lacks recorded order reports v1; no synthetic fill fallback")
    if request.order_bundle is not None and request.order_bundle.initial_risk is not None and getattr(native, "FINANCIAL_RISK_SCHEMA_VERSION", 0) != request.order_bundle.initial_risk.schema_version:
        raise RuntimeError("native wheel lacks compatible initial order-risk schema; no silent margin proxy")
    if (request.order_bundle is not None
            and (request.order_bundle.fee_profiles or request.order_bundle.definition_events)
            and getattr(native, "ORDER_EFFECTIVE_RULES_SCHEMA_VERSION", 0) != 1):
        raise RuntimeError("native wheel lacks compatible effective order-rule schema; no silent fee/definition fallback")
    if (request.order_bundle is not None
            and request.order_bundle.liquidity_bundle is not None
            and getattr(native, "LIQUIDITY_EXECUTION_SCHEMA_VERSION", 0) != 1):
        raise RuntimeError("native wheel lacks compatible liquidity-execution schema; no synthetic/depth fallback")
    if (request.order_bundle is not None
            and request.order_bundle.algorithm_bundle is not None
            and getattr(native, "ORDER_ALGORITHMS_SCHEMA_VERSION", 0) != 1):
        raise RuntimeError("native wheel lacks compatible order-algorithms schema; no callback-policy fallback")
    if (request.order_bundle is not None
            and request.order_bundle.package_bundle is not None
            and getattr(native, "PACKAGE_EXECUTION_SCHEMA_VERSION", 0) != 1):
        raise RuntimeError("native wheel lacks compatible package-execution schema; no per-leg or Python fallback")
    if spot:
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        require_native_boundary(BoundaryHandshakeV1(
            required_capabilities=('order_spot_liquid_owned_reduction_v1',)), native)
    return native


def run_financial_replay(request: FinancialReplayRequest) -> Any:
    """One native batch call; typed outputs own immutable storage.

    Recorded facts preserve actual fills and discrepancies. Model proposals
    enforce declared native funds/risk, not an inferred venue margin model.
    """
    module = native_financial_module(request)
    from ..optimization.financial_work_capture import financial_execution_work
    with financial_execution_work(request, module, "static") as work:
        if work is None:
            return module.run_financial_account_v1(request)
        try:
            result = work.call("batch", module.run_financial_account_v1, request)
        except BaseException as error:
            work.partial(error)
            raise
        work.result(result)
        return result
