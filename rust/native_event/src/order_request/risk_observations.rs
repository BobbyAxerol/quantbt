//! Cold optional source contract. No risk/financial state is mutated here.
use super::*;

pub(super) fn source(
    bundle: &Bound<'_, PyAny>,
    risk: Option<&RiskRequestV1>,
    native: &FinancialReplayRequestV1,
) -> PyResult<Option<OrderRiskObservationSourceV1>> {
    use quantbt_engine::account::risk::RiskMethodV1;
    let pooled = risk.is_some_and(|r| r.profiles.iter().any(|p| p.method.pool_id().is_some()));
    let venue = risk.is_some_and(|r| r.profiles.iter().any(|p| p.method.is_venue_admission()));
    let Some(value) = optional_attr(bundle, "risk_observation_plan")?.filter(|v| !v.is_none())
    else {
        return if pooled || venue {
            Err(error(
                "cross gross orders require live V2 risk observations",
            ))
        } else {
            Ok(None)
        };
    };
    let version = unsigned(&value, "schema_version")?;
    let name = value.getattr("source")?.extract::<String>()?;
    let source = match (version, name.as_str()) {
        (1, "committed_carry_prices_v1") => OrderRiskObservationSourceV1::CommittedCarryPricesV1,
        (2, "committed_carry_prices_v2") => OrderRiskObservationSourceV1::CommittedCarryPricesV2,
        (1, "recorded_committed_carry_prices_v1") => {
            OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1
        }
        _ => return Err(error("unsupported order-risk observation schema/source")),
    };
    let extended = source != OrderRiskObservationSourceV1::CommittedCarryPricesV1;
    let recorded = source == OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1;
    let risk = risk.ok_or_else(|| error("order-risk observations require initial_risk"))?;
    let joint = !recorded
        && extended
        && !risk.scenarios.is_empty()
        && risk
            .profiles
            .iter()
            .all(|profile| profile.method.is_pooled_scenario());
    let options = venue && risk.profiles.iter().any(|p| p.method.is_okx_options());
    if risk.frame.reporting_currency != native.valuation.reporting_currency
        || risk.profiles.is_empty()
        || (venue
            && (source != OrderRiskObservationSourceV1::CommittedCarryPricesV2
                || risk.profiles.len() != 1))
        || risk.profiles.iter().any(|p| {
            p.method != RiskMethodV1::Gross
                && !(extended && p.method.is_gross())
                && !joint
                && !venue
        })
        || ((!joint && !options) && !risk.scenarios.is_empty())
        || !risk.commitments.is_empty()
        || (!extended && (!risk.obligations.is_empty() || !risk.horizons.is_empty()))
        || risk.planner.is_some()
        || !risk.factor_bands.is_empty()
    {
        return Err(error(
            "order-risk observations require bounded gross risk in declared NAV numeraire",
        ));
    }
    let accounts = &native.plan.accounts;
    let pooled_bar = if source == OrderRiskObservationSourceV1::CommittedCarryPricesV2
        && (2..=4).contains(&accounts.len())
        && accounts
            .iter()
            .collect::<std::collections::BTreeSet<_>>()
            .len()
            == accounts.len()
        && matches!(risk.profiles.first().map(|profile| &profile.method),
            Some(RiskMethodV1::CrossGross(pool)) if risk.profiles.len() == accounts.len()
                && risk.profiles.iter().zip(accounts).all(|(profile, account)|
                    profile.account == *account && profile.method == RiskMethodV1::CrossGross(*pool)))
        && let Some(liquidity) = optional_attr(bundle, "liquidity_bundle")?.filter(|v| !v.is_none())
    {
        let fidelity = liquidity
            .getattr("profile")?
            .getattr("fidelity")?
            .extract::<String>()?;
        if accounts.len() == 2 {
            crate::financial_transport::modeled_bar_maintenance_fidelity(&fidelity)
        } else {
            crate::financial_transport::modeled_cross_market_fidelity(&fidelity)
        }
    } else {
        false
    };
    for field in ["liquidity_bundle", "algorithm_bundle", "package_bundle"] {
        let pooled_refusal =
            pooled && field != "liquidity_bundle" && !(pooled_bar && field == "algorithm_bundle");
        let configured = optional_attr(bundle, field)?.filter(|value| !value.is_none());
        let working_credit_book = if field == "liquidity_bundle"
            && risk
                .profiles
                .iter()
                .any(|p| p.method.uses_okx_working_credit())
            && let Some(liquidity) = &configured
        {
            matches!(
                liquidity
                    .getattr("profile")?
                    .getattr("fidelity")?
                    .extract::<&str>()?,
                "synthetic" | "observed_l1" | "observed_l2"
            )
        } else {
            false
        };
        if (!extended || recorded || pooled_refusal || (venue && !working_credit_book))
            && configured.is_some()
        {
            if pooled {
                return Err(error(
                    "cross gross order margin requires live V2 ordinary or depth order authority",
                ));
            }
            return Err(error(
                "order-risk observations v1 require ordinary modeled orders",
            ));
        }
    }
    if !recorded
        && optional_attr(bundle, "recorded_reports")?.is_some()
        && !rows(bundle, "recorded_reports", 100_000)?.is_empty()
    {
        return Err(error(
            "order-risk observations cannot reinterpret recorded facts",
        ));
    }
    Ok(Some(source))
}

/// V1 used the package setup namespace while packages were refused at ingress.
/// The opt-in composition must be distinct without renaming valid V1 roots.
pub(super) fn setup_id(source: Option<OrderRiskObservationSourceV1>) -> u64 {
    guards::SETUP_ID
        + match source {
            Some(OrderRiskObservationSourceV1::CommittedCarryPricesV2) => 1 << 50,
            Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1) => 1 << 49,
            _ => 1 << 52,
        }
}

/// Check every submitted policy revision before a financial owner is built.
pub(super) fn validate_updates(
    source: Option<OrderRiskObservationSourceV1>,
    events: &[CarryEventV1],
    native: &FinancialReplayRequestV1,
) -> PyResult<()> {
    if source != Some(OrderRiskObservationSourceV1::CommittedCarryPricesV2) {
        return Ok(());
    }
    for event in events {
        let CarryActionV1::Order(OrderActionV1::PackageRiskUpdate(request)) = &event.action else {
            continue;
        };
        if request.frame.reporting_currency != native.valuation.reporting_currency
            || request.frame.fx_to_reporting.len() != native.plan.currencies.len()
            || request.frame.instrument_marks.len() != native.plan.instruments.len()
            || request.profiles.is_empty()
            || request
                .profiles
                .iter()
                .any(|p| p.method != quantbt_engine::account::risk::RiskMethodV1::Gross)
            || !request.scenarios.is_empty()
            || !request.commitments.is_empty()
            || request.planner.is_some()
            || !request.factor_bands.is_empty()
            || request
                .frame
                .fx_to_reporting
                .iter()
                .chain(&request.frame.instrument_marks)
                .flatten()
                .any(|p| p.maximum_age_ns < 0)
        {
            return Err(error(
                "live V2 policy update requires gross policies and original price dimensions",
            ));
        }
    }
    Ok(())
}
