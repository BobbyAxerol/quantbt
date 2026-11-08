//! Cold optional source contract. No risk/financial state is mutated here.
use super::*;

pub(super) fn source(
    bundle: &Bound<'_, PyAny>,
    risk: Option<&RiskRequestV1>,
    native: &FinancialReplayRequestV1,
) -> PyResult<Option<OrderRiskObservationSourceV1>> {
    let Some(value) = optional_attr(bundle, "risk_observation_plan")?.filter(|v| !v.is_none()) else {
        return Ok(None);
    };
    if unsigned(&value, "schema_version")? != 1
        || value.getattr("source")?.extract::<String>()? != "committed_carry_prices_v1" {
        return Err(error("unsupported order-risk observation schema/source"));
    }
    let risk = risk.ok_or_else(|| error("order-risk observations require initial_risk"))?;
    if risk.frame.reporting_currency != native.valuation.reporting_currency
        || risk.profiles.is_empty()
        || risk.profiles.iter().any(|p| p.method != quantbt_engine::account::risk::RiskMethodV1::Gross)
        || !risk.scenarios.is_empty() || !risk.obligations.is_empty()
        || !risk.horizons.is_empty() || !risk.commitments.is_empty()
        || risk.planner.is_some() || !risk.factor_bands.is_empty() {
        return Err(error("order-risk observations require bounded gross risk in declared NAV numeraire"));
    }
    for field in ["liquidity_bundle", "algorithm_bundle", "package_bundle"] {
        if optional_attr(bundle, field)?.is_some_and(|v| !v.is_none()) {
            return Err(error("order-risk observations v1 require ordinary modeled orders"));
        }
    }
    if optional_attr(bundle, "recorded_reports")?.is_some()
        && !rows(bundle, "recorded_reports", 100_000)?.is_empty() {
        return Err(error("order-risk observations cannot reinterpret recorded facts"));
    }
    Ok(Some(OrderRiskObservationSourceV1::CommittedCarryPricesV1))
}
