"""Pure immutable request context shared by execution provenance and reports."""
import json
from .order_risk_observations import RecordedOrderRiskObservationPlanV1, RECORDED_RISK_STATUS
from .risk import uses_binance_account_margin, uses_okx_account_margin, uses_okx_options_margin


def _account_venue_margin(risk):
    return uses_binance_account_margin(risk) or uses_okx_options_margin(risk) or uses_okx_account_margin(risk)


_ACCOUNT_MARGIN_STATUS = "MODELED_NATIVE_VENUE_ACCOUNT_ADMISSION_V1"


def risk_configuration_json(request):
    orders = request.order_bundle
    recorded = orders is not None and type(orders.risk_observation_plan) is RecordedOrderRiskObservationPlanV1
    risk = orders.initial_risk if recorded else request.risk_request
    if risk is None:
        return None
    venue = _account_venue_margin(risk)
    profiles = []
    for profile in risk.profiles:
        margin = profile.margin
        profiles.append({
            "account": int(profile.account), "profile_id": int(profile.profile_id),
            "revision": int(profile.revision), "method": str(profile.method),
            **({"pool_id": profile.pool_id} if profile.method == "cross_gross" else {}),
            **({"source_sha256": profile.source_sha256, "policy_sha256": profile.policy_sha256}
               if profile.method in ("binance_account_margin", "okx_options_margin", "okx_account_margin") else {}),
            "effective_at": int(profile.effective_at), "available_at": int(profile.available_at),
            "maximum_age_ns": int(profile.maximum_age_ns),
            "margin": {key: float(getattr(margin, key)) for key in (
                "initial_rate", "maintenance_rate", "initial_floor", "maintenance_floor", "initial_addon", "maintenance_addon")},
            "collateral": [{"currency": int(row.currency), "mode": str(row.mode),
                "locked_eligible": bool(row.locked_eligible),
                "tiers": [{"upper_bound": None if tier.upper_bound is None else float(tier.upper_bound),
                           "factor": float(tier.factor)} for tier in row.tiers]}
                for row in profile.collateral],
        })
    planner = risk.planner
    actions = [] if planner is None else [{
        "action_id": int(row.action_id), "priority": int(row.priority), "kind": str(row.kind),
        "operation_ids": [int(op.operation_id) for op in row.operations],
        "capacities": [{"operation_id": int(c.operation_id), "maximum_abs_count": int(c.maximum_abs_count)} for c in row.capacities],
    } for row in planner.actions]
    execution_status = RECORDED_RISK_STATUS if recorded else "INTEGRATION_PENDING_Q121_08_11_12"
    if venue:
        execution_status = _ACCOUNT_MARGIN_STATUS
    return json.dumps({
        "schema_version": 1, "source_role": "SUPPLIED_MODEL_NOT_VENUE_CERTIFICATE",
        "risk_currency": int(risk.frame.risk_currency), "as_of": int(request.as_of if recorded else risk.frame.as_of),
        "currency_quantum": [str(currency.quantum) for currency in request.currencies],
        "profiles": profiles, "scenario_ids": [int(s.scenario_id) for s in risk.scenarios],
        "action_definitions": actions, "retry_budget": None if planner is None else int(planner.retry_budget),
        "ranking": ["priority ascending", "maintenance deficit reduction descending", "currency shortfall reduction descending", "actual fee cost ascending", "action ID ascending"],
        "actual_execution": execution_status,
    }, sort_keys=True, allow_nan=False)


def prepare_financial_reporting_context(request):
    from .carry import requires_historical_funding
    from .financial_transport import FinancialExecutionRequestV1, financial_component
    envelope = FinancialExecutionRequestV1.from_mapping(request) if type(request) is dict else request
    request = financial_component(envelope)
    metadata = {
        "funding_entitlement_policy": "historical_actual_lots_v1" if requires_historical_funding(
            request.carry_bundle) else "declared_timely_snapshot_phase_v1",
        "engine_id": "native_currency_financial_events_v1",
        "financial_contract": "native_currency_v1",
        "backend": "rust",
        "matching_certified": False,
        "bar_clock": "NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS",
        "retention": request.retention,
        "valuation_asof_ns": int(request.as_of),
        "reporting_numeraire": f"currency:{request.reporting_currency}",
        "currency_units": tuple((i,d.quantum,d.rounding) for i,d in enumerate(request.currencies)),
        "carry_schema": None if request.carry_bundle is None else request.carry_bundle.schema_version,
        "product_schema": None if request.product_bundle is None else request.product_bundle.schema_version,
        "risk_schema": None if request.risk_request is None else request.risk_request.schema_version,
        "risk_execution_status": "NOT_REQUESTED" if request.risk_request is None else "PLANNING_ONLY_EXECUTION_INTEGRATION_PENDING",
        "risk_configuration_json": risk_configuration_json(request),
        "instrument_units": tuple((i, d.settlement, d.quantity_quantum, d.multiplier, d.product, d.price_domain)
            for i, d in enumerate(request.instruments)),
        "correction_policy": ("retain_observed_v1" if request.product_bundle is not None
            else None if request.carry_bundle is None else request.carry_bundle.correction_policy),
        "performance_status": "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
    }
    from .financial_model_restatement import required_capabilities as model_restatement_capabilities
    orders = request.order_bundle
    if orders is not None and type(orders.risk_observation_plan) is RecordedOrderRiskObservationPlanV1:
        metadata.update(risk_schema=orders.initial_risk.schema_version, risk_execution_status=RECORDED_RISK_STATUS,
                        risk_observation_source=orders.risk_observation_plan.source)
    if model_restatement_capabilities(request):
        metadata.update({
            "correction_policy": "authorized_modeled_product_restatement_v3",
            "product_claim_rights": "model_at_original_fixing_with_supplied_total_precedence_v3",
            "product_payment_history": "immutable_observed_cash_v1",
            "corrected_fill_funding_policy": "retain_prior_observed_rights_use_corrected_lots_for_later_entitlements_v1",
        })
    if type(envelope) is FinancialExecutionRequestV1:
        metadata.update({
            "financial_transport_schema": envelope.schema_version,
            "financial_transport_request_schema": envelope.handshake.request_schema,
            "financial_transport_capabilities": envelope.handshake.required_capabilities,
            "financial_transport_fingerprint": envelope.handshake.fingerprint,
        })
    if request.carry_bundle is not None and any(row.kind in ("ta_bar_configure_v1", "ta_bar_configure_v2")
            for row in request.carry_bundle.events):
        version = 2 if any(row.kind == "ta_bar_configure_v2" for row in request.carry_bundle.events) else 1
        metadata.update(bar_controller_schema=version,
            bar_controller_authority="NATIVE_CONTROLLER_EXISTING_FINANCIAL_OWNER",
            bar_controller_product="MODELED_USD_PER_ETHUSDT_INDEX_POINT_NOT_OBSERVED_ETH_USD",
            bar_controller_timing="MODELED_RANGE_END_PLUS_1MS_OPEN_PLUS_2MS_NO_BACKDATE",
            bar_controller_default_promotion=False)
    return metadata
