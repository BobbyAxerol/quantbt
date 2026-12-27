//! Financial-only Q121 envelope reader. Versions alone grant no other reader.
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyDict, PyInt, PyString, PyTuple},
};

const VERSIONS: [(&str, &str); 7] = [
    ("request_schema", "quantbt.execution_request.q121.v1"),
    ("result_schema", "quantbt.execution_result.q121.v1"),
    ("instrument_schema", "quantbt.instrument_definition.v1"),
    ("data_schema", "quantbt.data_capability_manifest.v1"),
    ("numeric_policy", "quantbt.numeric_policy.v1"),
    ("native_api", crate::API_VERSION),
    ("core_abi", crate::INTERNAL_ABI_VERSION),
];
const COMMITTED_STREAM_RISK: &str = "financial_stream_committed_risk_report_v1";

fn has_hedge_rows(request: &Bound<'_, PyAny>) -> PyResult<bool> {
    let carry = request.getattr("carry_bundle")?;
    if !carry.is_none() {
        for value in carry.getattr("events")?.try_iter()? {
            let kind = value?.getattr("kind")?.extract::<String>()?;
            if matches!(
                kind.as_str(),
                "configure_hedge_order_sides_v1"
                    | "funding_entitlement_by_side_v1"
                    | "order_maintenance_ioc_by_side_v1"
            ) {
                return Ok(true);
            }
        }
    }
    for value in request.getattr("operations")?.try_iter()? {
        if value?.getattr("kind")?.extract::<String>()? == "position_fill_by_side_v1" {
            return Ok(true);
        }
    }
    Ok(false)
}

fn has_delayed_side_check(request: &Bound<'_, PyAny>) -> PyResult<bool> {
    let orders = request.getattr("order_bundle")?;
    if orders.is_none()
        || orders
            .getattr("profile")?
            .getattr("submit_latency_ns")?
            .extract::<u64>()?
            == 0
    {
        return Ok(false);
    }
    let carry = request.getattr("carry_bundle")?;
    if !carry.is_none() {
        for event in carry.getattr("events")?.try_iter()? {
            if event?.getattr("kind")?.extract::<&str>()? == "order_maintenance_ioc_by_side_v1" {
                return Ok(true);
            }
        }
    }
    Ok(false)
}

fn has_joint_margin_profile(request: &Bound<'_, PyAny>) -> PyResult<bool> {
    let orders = request.getattr("order_bundle")?;
    let mut risks = vec![request.getattr("risk_request")?];
    if !orders.is_none() {
        risks.push(orders.getattr("initial_risk")?);
    }
    for risk in risks.into_iter().filter(|risk| !risk.is_none()) {
        for profile in risk.getattr("profiles")?.try_iter()? {
            if profile?.getattr("method")?.extract::<&str>()? == "cross_scenario" {
                return Ok(true);
            }
        }
    }
    Ok(false)
}

const BAR_JOINT: &str = "bar1m_joint_hedge_margin_v1";
const JOINT_HEDGE: &str = "financial_joint_hedge_margin_v1";
const HEDGE_LATENCY: &str = "financial_physical_hedge_maintenance_latency_v1";
const POOL_LATENCY: &str = "financial_cross_pool_hedge_maintenance_latency_v1";
const CAPABILITIES: &[&str] = &[
    POOL_LATENCY,
    HEDGE_LATENCY,
    "financial_physical_hedge_v1",
    "financial_physical_hedge_readback_v1",
    "financial_cross_pool_hedge_v1",
    JOINT_HEDGE,
    BAR_JOINT,
    "financial_cross_pool_hedge_roster_v1",
    "bar1m_physical_hedge_v1",
    "bar1m_physical_hedge_delayed_maintenance_v1",
    "bar1m_physical_hedge_dual_bracket_v1",
    "bar1m_physical_hedge_pool_roster_v1",
    "bar1m_physical_hedge_pool_delayed_maintenance_v1",
    "bar1m_physical_hedge_pool_multi_delay_v1",
    "financial_venue_linear_admission_v1",
    "financial_binance_account_margin_v1",
    "order_binance_takeover_v1",
    "order_binance_takeover_native_ioc_v1",
    "financial_binance_coin_m_account_margin_v1",
    "financial_binance_coin_m_fixed_tick_immediate_v1",
    "financial_binance_coin_m_banded_orders_v1",
    "financial_binance_coin_m_funding_v1",
    "financial_binance_coin_m_hedge_v1",
    "financial_okx_options_margin_v1",
    "financial_venue_okx_option_cash_expiry_v1",
    "financial_okx_account_margin_v1",
    "financial_okx_pending_spot_offset_v1",
    "financial_okx_potential_borrow_v1",
    "financial_okx_derivative_mr8_v1",
    "financial_okx_forced_repay_v1",
    "financial_okx_derivative_auto_borrow_v1",
    "financial_okx_working_credit_v1",
    "financial_okx_forced_repay_upl_v1",
    "financial_joint_portfolio_margin_v1",
    "financial_actual_work_v1",
    "financial_bar_controller_actual_work_v1",
    "financial_envelope_v1",
    "financial_account_v1",
    "financial_carry_v1",
    "financial_products_v1",
    "financial_product_fill_revision_v1",
    "financial_product_claim_revision_v2",
    "financial_product_model_restatement_v3",
    "financial_actual_clock_v2",
    "financial_action_receipt_frontier_v1",
    MODELED_ACTION_RECEIPTS,
    MODELED_TERMINAL_HANDOFF,
    MODELED_WORKING_HANDOFF,
    "financial_imported_product_boundary_v1",
    "financial_imported_product_claims_v1",
    "financial_imported_dormant_product_claims_v1",
    "financial_imported_product_receipts_v1",
    "financial_imported_cash_receipts_v1",
    "financial_imported_position_receipts_v1",
    "financial_imported_position_corrections_v1",
    "financial_imported_position_claim_corrections_v1",
    "financial_imported_terminal_order_receipts_v1",
    "financial_imported_working_orders_v1",
    "financial_imported_cumulative_order_history_v1",
    "financial_imported_correction_history_v1",
    "financial_imported_funding_handoff_v1",
    "financial_imported_product_lifecycle_v1",
    "financial_expiry_boundary_handoff_v1",
    "financial_imported_completed_correction_v1",
    "financial_imported_fx_source_boundary_v1",
    "financial_imported_fx_invalidation_boundary_v1",
    "financial_imported_opening_frontier_v1",
    "financial_imported_spent_identities_v1",
    "order_recorded_gross_linear_product_risk_v1",
    "order_recorded_gross_linear_product_restatement_v1",
    "order_recorded_linear_product_expiry_retirement_v1",
    "order_recorded_product_claim_correction_batch_v1",
    "order_raw_correction_authority_v1",
    "financial_risk_v1",
    "financial_tiered_maintenance_v1",
    "financial_order_quota_borrow_v1",
    "order_execution_v1",
    "order_recorded_reports_v1",
    "order_recorded_limit_and_reduce_integrity_v1",
    "order_recorded_revision_frontier_v1",
    "order_recorded_filled_terminal_frontier_v1",
    "order_recorded_cumulative_confirmation_v1",
    "order_recorded_cumulative_working_correction_v1",
    "order_recorded_cumulative_restatement_v2",
    "order_recorded_correction_group_v1",
    "order_recorded_correction_batch_v1",
    "order_recorded_working_spot_reduction_correction_v1",
    "order_recorded_working_spot_reduction_group_v1",
    "order_recorded_checkpoint_integrity_v1",
    "order_revised_reduce_integrity_v1",
    "order_recorded_spot_reduce_integrity_v1",
    "order_revised_spot_reduce_integrity_v1",
    "order_spot_liquid_owned_reduction_v1",
    "order_recorded_working_spot_correction_v1",
    "order_recorded_working_spot_quantity_correction_v1",
    "order_recorded_working_linear_reduction_correction_v1",
    "order_recorded_working_linear_no_hold_correction_v1",
    "financial_observations_v1",
    "order_effective_rules_v1",
    "liquidity_execution_v1",
    "order_algorithms_v1",
    "order_contingent_bracket_v1",
    "order_recorded_algorithms_v1",
    "order_account_close_all_v1",
    "order_maintenance_ioc_v1",
    "order_maintenance_latency_v1",
    "order_maintenance_business_response_v1",
    "order_modeled_immediate_match_frontier_v1",
    "order_depth_quote_fok_residual_v1",
    "order_synthetic_depth_stp_v1",
    "order_package_synthetic_depth_stp_v1",
    "order_package_stp_position_close_v1",
    "order_package_cash_budget_v1",
    "order_package_atomic_multi_currency_v1",
    "order_package_atomic_net_output_v1",
    "order_modeled_market_lifecycle_v1",
    "modeled_bar_path_v1",
    "modeled_bar_path_suffix_v1",
    MODELED_BAR_LIFECYCLE,
    MODELED_BAR_PROTECTION,
    MODELED_BAR_LIFECYCLE_PROTECTION,
    MODELED_BAR_ACTIVE_MAINTENANCE,
    MODELED_BAR_CROSS_MARKET,
    MODELED_BAR_POOLED_MARKET,
    "bar1m_two_trader_cross_pool_v1",
    "bar1m_three_traded_settlement_v1",
    "bar1m_owned_funding_schedule_v1",
    "bar1m_repeated_maintenance_v1",
    "bar1m_delayed_maintenance_v1",
    "bar1m_cross_minute_maintenance_v1",
    "bar1m_cross_pool_delayed_maintenance_v1",
    "bar1m_cross_pool_secondary_ioc_v1",
    "bar1m_physical_hedge_cross_market_v1",
    "bar1m_funding_correction_v1",
    "bar1m_funding_episode_custody_v1",
    "bar1m_funding_fixing_receipt_v1",
    "bar1m_cross_pool_multi_settlement_v1",
    "bar1m_cross_pool_collateral_fx_v1",
    "bar1m_cross_pool_multi_delay_v1",
    "bar1m_pooled_maintenance_priority_v1",
    "order_venue_liquidation_quote_sequence_v1",
    "order_venue_liquidation_cancel_working_v1",
    "order_okx_liquidation_phase_v1",
    "order_okx_liquidation_search_v1",
    "bar1m_cross_pool_funding_v1",
    "bar1m_cross_pool_funding_schedule_v1",
    "bar1m_intraminute_funding_v1",
    "bar1m_multi_minute_funding_v1",
    "order_campaign_entry_slots_v1",
    "order_depth_definition_epoch_v1",
    "order_modeled_price_grid_reserve_v1",
    "order_modeled_opportunity_eligibility_v1",
    "order_modeled_immediate_match_ownership_v1",
    "package_execution_v1",
    "package_parent_control_v1",
    "historical_funding_entitlement_v1",
    "order_risk_observations_v1",
    "order_risk_observations_v2",
    "order_recorded_gross_risk_v1",
    COMMITTED_STREAM_RISK,
    "financial_received_nav_at_pending_decision_v1",
    "financial_cross_margin_gross_v1",
    "bar1m_cross_margin_gross_v1",
    "bar1m_expanded_collateral_pool_v1",
    "order_protective_handoff_v2",
    "financial_observation_budget_v2",
    "financial_fx_invalidation_v1",
    "order_business_responses_v1",
    "order_business_amend_responses_v1",
    "financial_stream_business_frontier_v1",
    "order_report_frontiers_v1",
    "order_protective_expiry_v1",
    "financial_ohlc_controller_v1",
    quantbt_engine::orders::bar_controller_v1::BAR_AUDIT_CAPABILITY_V2,
    crate::financial_audit_request::CAPABILITY,
    "financial_carry_trace_rows_v1",
];

fn error(message: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(format!("financial envelope: {message}"))
}

#[pyfunction]
pub(crate) fn q121_boundary_descriptor(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let out = PyDict::new(py);
    for (field, value) in VERSIONS {
        out.set_item(field, value)?;
    }
    out.set_item("required_capabilities", CAPABILITIES.to_vec())?;
    Ok(out)
}

/// One cold component walk before lowering; no runtime or account exists here.
const MODELED_ACTION_RECEIPTS: &str = "financial_modeled_action_receipts_v1";
pub(crate) const MODELED_TERMINAL_HANDOFF: &str = "financial_imported_modeled_terminal_receipts_v1";
pub(crate) const MODELED_WORKING_HANDOFF: &str = "financial_imported_modeled_working_orders_v1";
const MODELED_BAR_PROTECTION: &str = "modeled_bar_path_protection_v1";
const MODELED_BAR_LIFECYCLE: &str = "modeled_bar_path_lifecycle_v1";
const MODELED_BAR_LIFECYCLE_PROTECTION: &str = "modeled_bar_path_lifecycle_protection_v1";
pub(crate) const MODELED_BAR_ACTIVE_MAINTENANCE: &str = "modeled_bar_path_active_maintenance_v1";
pub(crate) const MODELED_BAR_CROSS_MARKET: &str = "modeled_bar_path_cross_market_maintenance_v1";
pub(crate) const MODELED_BAR_POOLED_MARKET: &str = "modeled_bar_path_pooled_market_v1";

pub(crate) fn modeled_bar_maintenance_fidelity(fidelity: &str) -> bool {
    matches!(
        fidelity,
        MODELED_BAR_ACTIVE_MAINTENANCE | MODELED_BAR_CROSS_MARKET | MODELED_BAR_POOLED_MARKET
    )
}

pub(crate) fn modeled_cross_market_fidelity(fidelity: &str) -> bool {
    matches!(
        fidelity,
        MODELED_BAR_CROSS_MARKET | MODELED_BAR_POOLED_MARKET
    )
}

// Older cores may supply raw components. Inspect their established fields
// so deciding whether a typed envelope is required needs no new SDK helper.
pub(crate) fn modeled_bar_features(
    request: &Bound<'_, PyAny>,
) -> PyResult<(bool, bool, bool, bool)> {
    if !request.hasattr("order_bundle")? {
        return Ok((false, false, false, false));
    }
    let orders = request.getattr("order_bundle")?;
    if orders.is_none() || !orders.hasattr("liquidity_bundle")? {
        return Ok((false, false, false, false));
    }
    let book = orders.getattr("liquidity_bundle")?;
    if book.is_none() {
        return Ok((false, false, false, false));
    }
    let fidelity = book
        .getattr("profile")?
        .getattr("fidelity")?
        .extract::<String>()?;
    let maintenance = modeled_bar_maintenance_fidelity(&fidelity);
    let lifecycle = fidelity == MODELED_BAR_LIFECYCLE || maintenance;
    let protection = (maintenance
        || matches!(
            fidelity.as_str(),
            "modeled_bar_path_v1" | "modeled_bar_path_suffix_v1" | MODELED_BAR_LIFECYCLE
        ))
        && orders.hasattr("algorithm_bundle")?
        && !orders.getattr("algorithm_bundle")?.is_none();
    Ok((
        lifecycle,
        protection,
        maintenance,
        modeled_cross_market_fidelity(&fidelity),
    ))
}

pub(crate) fn component<'py>(
    request: &Bound<'py, PyAny>,
) -> PyResult<(Bound<'py, PyAny>, bool, bool, bool, bool)> {
    let module = request.py().import("quantbt.core.financial_transport")?;
    let class = module.getattr("FinancialExecutionRequestV1")?;
    let envelope = if request.is_exact_instance_of::<PyDict>() {
        class.call_method1("from_mapping", (request,))?
    } else if request.get_type().is(&class) {
        request.clone()
    } else {
        if request.hasattr("financial")? || request.hasattr("handshake")? {
            return Err(error(
                "expected exact FinancialExecutionRequestV1 or strict envelope mapping",
            ));
        }
        if crate::financial_audit_request::validate_component(request)?
            && !CAPABILITIES.contains(&crate::financial_audit_request::CAPABILITY)
        {
            return Err(error(
                "native wheel lacks financial_outcome_audit_v1; no audit fallback",
            ));
        }
        if has_hedge_rows(request)? {
            return Err(error(
                "SCHEMA_HANDSHAKE_REQUIRED: physical hedge requires a typed financial envelope",
            ));
        }
        if has_joint_margin_profile(request)? {
            return Err(error(
                "SCHEMA_HANDSHAKE_REQUIRED: joint portfolio margin requires a typed financial envelope",
            ));
        }
        // The explicit legacy component path retains its existing lowering.
        let (lifecycle, protection, _, _) = modeled_bar_features(request)?;
        if lifecycle {
            return Err(error(
                "SCHEMA_HANDSHAKE_REQUIRED: modeled BAR path lifecycle requires a typed financial envelope",
            ));
        }
        if protection {
            return Err(error(
                "SCHEMA_HANDSHAKE_REQUIRED: modeled BAR path protection requires a typed financial envelope",
            ));
        }
        request
            .py()
            .import("quantbt.core.fx_invalidation")?
            .getattr("validate_fx_invalidation")?
            .call1((request,))?;
        request
            .py()
            .import("quantbt.core.order_bar_controller")?
            .getattr("validate_request")?
            .call1((request,))?;
        request
            .py()
            .import("quantbt.core.order_close_all")?
            .getattr("required_capabilities")?
            .call1((request,))?;
        request
            .py()
            .import("quantbt.core.order_maintenance")?
            .getattr("required_capabilities")?
            .call1((request,))?;
        return Ok((request.clone(), false, false, false, false));
    };
    let schema = envelope.getattr("schema_version")?;
    if !schema.is_exact_instance_of::<PyInt>() || schema.extract::<u32>()? != 1 {
        return Err(error("unsupported schema_version"));
    }
    envelope.call_method0("validate_components")?;
    let handshake = envelope.getattr("handshake")?;
    for (field, expected) in VERSIONS {
        let value = handshake.getattr(field)?;
        if !value.is_exact_instance_of::<PyString>() || value.extract::<String>()? != expected {
            return Err(error(format!("unsupported {field}")));
        }
    }
    let caps = handshake.getattr("required_capabilities")?;
    if !caps.is_exact_instance_of::<PyTuple>() {
        return Err(error("capabilities must be a tuple"));
    }
    let mut bar_joint = false;
    let mut joint_hedge = false;
    let mut hedge_latency = false;
    let mut pool_latency = false;
    let mut committed_risk = false;
    let mut modeled_receipts = false;
    let mut modeled_handoff = false;
    let mut modeled_working = false;
    let mut modeled_protection = false;
    let mut modeled_lifecycle = false;
    let mut modeled_lifecycle_protection = false;
    let mut modeled_maintenance = false;
    let mut modeled_cross_market = false;
    for value in caps.cast::<PyTuple>()?.iter() {
        if !value.is_exact_instance_of::<PyString>() {
            return Err(error("invalid capability type"));
        }
        let cap = value.extract::<String>()?;
        if !CAPABILITIES.contains(&cap.as_str()) {
            return Err(error(format!("unsupported capability {cap}")));
        }
        bar_joint |= cap == BAR_JOINT;
        joint_hedge |= cap == JOINT_HEDGE;
        hedge_latency |= cap == HEDGE_LATENCY;
        pool_latency |= cap == POOL_LATENCY;
        committed_risk |= cap == COMMITTED_STREAM_RISK;
        modeled_receipts |= cap == MODELED_ACTION_RECEIPTS;
        modeled_handoff |= cap == MODELED_TERMINAL_HANDOFF;
        modeled_working |= cap == MODELED_WORKING_HANDOFF;
        modeled_protection |= cap == MODELED_BAR_PROTECTION;
        modeled_lifecycle |= cap == MODELED_BAR_LIFECYCLE;
        modeled_lifecycle_protection |= cap == MODELED_BAR_LIFECYCLE_PROTECTION;
        modeled_maintenance |= cap == MODELED_BAR_ACTIVE_MAINTENANCE;
        modeled_cross_market |= modeled_cross_market_fidelity(&cap);
    }
    if modeled_handoff && !modeled_receipts {
        return Err(error(
            "modeled terminal handoff requires modeled action receipts",
        ));
    }
    if modeled_working && !modeled_handoff {
        return Err(error(
            "modeled working handoff requires modeled terminal receipt authority",
        ));
    }
    let component = envelope.getattr("financial")?;
    let hedge = has_hedge_rows(&component)?;
    if hedge && (!hedge_latency || !pool_latency) && has_delayed_side_check(&component)? {
        if !hedge_latency {
            return Err(error(format!(
                "MISSING_REQUIRED_CAPABILITY: {HEDGE_LATENCY}"
            )));
        }
        if !pool_latency && component.getattr("accounts")?.len()? > 1 {
            return Err(error(format!(
                "MISSING_REQUIRED_CAPABILITY: {POOL_LATENCY}"
            )));
        }
    }
    if hedge && !joint_hedge && has_joint_margin_profile(&component)? {
        return Err(error(
            "MISSING_REQUIRED_CAPABILITY: financial_joint_hedge_margin_v1",
        ));
    }
    let (lifecycle, protection, maintenance, cross_market) = modeled_bar_features(&component)?;
    if maintenance
        && has_joint_margin_profile(&component)?
        && !(bar_joint && protection && !cross_market && hedge)
    {
        return Err(error(
            "MISSING_REQUIRED_CAPABILITY: bar1m_joint_hedge_margin_v1",
        ));
    }
    if lifecycle && !maintenance && !modeled_lifecycle {
        return Err(error(
            "MISSING_REQUIRED_CAPABILITY: modeled_bar_path_lifecycle_v1",
        ));
    }
    if protection && !modeled_protection {
        return Err(error(
            "MISSING_REQUIRED_CAPABILITY: modeled_bar_path_protection_v1",
        ));
    }
    if lifecycle && protection && !modeled_lifecycle_protection {
        return Err(error(
            "MISSING_REQUIRED_CAPABILITY: modeled_bar_path_lifecycle_protection_v1",
        ));
    }
    if maintenance && (!modeled_maintenance || !committed_risk) {
        return Err(error(
            "modeled BAR maintenance requires active-maintenance and committed-risk capabilities",
        ));
    }
    if cross_market && !modeled_cross_market {
        return Err(error(
            "MISSING_REQUIRED_CAPABILITY: modeled_bar_path_cross_market_maintenance_v1",
        ));
    }
    Ok((
        component,
        committed_risk,
        modeled_receipts,
        modeled_handoff,
        modeled_working,
    ))
}
