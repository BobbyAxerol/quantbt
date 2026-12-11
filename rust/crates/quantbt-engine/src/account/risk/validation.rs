use super::types::*;
use crate::account::native_currency::*;
use std::collections::{BTreeMap, BTreeSet};

pub fn validate_risk_request_v1(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
) -> FinancialResult<()> {
    validate_risk_request_through(account, request, request.frame.as_of, None)
}

pub(super) fn validate_risk_request_through(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ledger_through: i64,
    native_order_start: Option<usize>,
) -> FinancialResult<()> {
    if request.version != RISK_SCHEMA_V1 {
        return invalid("risk schema version");
    }
    if request.commitments.len() > RISK_MAX_COMMITMENTS_V1
        || request.scenarios.len() > RISK_MAX_SCENARIOS_V1
        || request.obligations.len() > 4096
        || request.horizons.len() > 64
        || request.profiles.len() > account.plan.accounts.len()
        || request.factor_bands.len() > 64
    {
        return Err(FinancialErrorV1::Capacity);
    }
    validate_frame(account, &request.frame)?;
    if request
        .profiles
        .iter()
        .any(|p| matches!(p.method, RiskMethodV1::CrossGross(_)))
        && (!request.scenarios.is_empty()
            || request.planner.is_some()
            || !request.factor_bands.is_empty())
    {
        return invalid("cross gross margin has no scenario, factor or recovery planner authority");
    }
    let mut pools = BTreeMap::<u64, (&RiskProfileV1, usize)>::new();
    for profile in &request.profiles {
        if let Some(pool_id) = profile.method.pool_id() {
            let (first, members) = pools.entry(pool_id).or_insert((profile, 0));
            if first.method != profile.method
                || (profile.method.is_pooled_scenario() && first.margin != profile.margin)
            {
                return invalid("inconsistent margin policy within one shared collateral pool");
            }
            *members += 1;
        }
    }
    if pools.values().any(|(profile, size)| {
        profile.method.is_pooled_scenario()
            && (*size < 2
                || request.scenarios.is_empty()
                || request.planner.is_some()
                || !request.factor_bands.is_empty())
    }) {
        return invalid(
            "joint portfolio margin requires multiple members and a declared scenario grid",
        );
    }
    let mut factor_ids = BTreeSet::new();
    for band in &request.factor_bands {
        if !account.plan.accounts.contains(&band.account) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        if !factor_ids.insert((band.account, band.factor.factor_id))
            || !band.target.is_finite()
            || !nonnegative(band.tolerance)
        {
            return invalid("risk factor band identity/target/tolerance");
        }
        validate_factor(account, request, &band.factor)?;
    }
    if account
        .last_available_at
        .is_some_and(|at| at > ledger_through)
    {
        return invalid("risk before financial knowledge frontier");
    }
    let now = request.frame.as_of;
    let mut previous = None;
    for &horizon in &request.horizons {
        if horizon < now || previous.is_some_and(|p| p >= horizon) {
            return invalid("risk liquidity horizons");
        }
        previous = Some(horizon);
    }
    let mut profiles = BTreeSet::new();
    for profile in &request.profiles {
        if !account.plan.accounts.contains(&profile.account) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        if !profiles.insert(profile.account) || profile.maximum_age_ns < 0 {
            return invalid("risk profile identity/timestamps");
        }
        let p = &profile.margin;
        if let RiskMethodV1::VenueLinear(policy) = &profile.method {
            super::venue_linear::validate(account, request, profile, policy)?;
        }
        if let RiskMethodV1::BinanceAccount(policy) = &profile.method {
            super::binance_account::validate(account, request, profile, policy)?;
        }
        if let Some(policy) = profile.method.okx_account_policy() {
            super::okx_account::validate(account, request, profile, policy)?;
        }
        if let RiskMethodV1::OkxOptions(policy) = &profile.method {
            super::okx_options::validate(account, request, profile, policy)?;
        }
        if let RiskMethodV1::TieredGross(schedule) = &profile.method {
            if matches!(
                &schedule.basis,
                RiskMaintenanceBasisV1::InverseSettlementNotional
            ) || p.maintenance_rate != 0.0
                || p.maintenance_addon != 0.0
                || !request.scenarios.is_empty()
                || request.planner.is_some()
                || !request.factor_bands.is_empty()
            {
                return invalid("tiered maintenance requires an unambiguous gross profile");
            }
            super::tiered::validate(account, schedule)?;
        }
        let pairs = [
            (p.initial_rate, p.maintenance_rate),
            (p.initial_floor, p.maintenance_floor),
            (p.initial_addon, p.maintenance_addon),
        ];
        for (initial, maintenance) in pairs {
            if !nonnegative(initial) || !nonnegative(maintenance) || initial < maintenance {
                return invalid("risk IM/MM parameters");
            }
        }
        let mut currencies = BTreeSet::new();
        for schedule in &profile.collateral {
            if schedule.currency.0 as usize >= account.plan.currencies.len() {
                return Err(FinancialErrorV1::UnknownCurrency);
            }
            if !currencies.insert(schedule.currency)
                || schedule.tiers.is_empty()
                || schedule.tiers.len() > 256
            {
                return invalid("risk collateral schedule");
            }
            let mut lower = 0.0;
            for (index, tier) in schedule.tiers.iter().enumerate() {
                if !unit_factor(tier.factor) {
                    return invalid("risk collateral factor");
                }
                match tier.upper_bound {
                    Some(upper)
                        if upper.is_finite()
                            && upper > lower
                            && index + 1 < schedule.tiers.len() =>
                    {
                        lower = upper
                    }
                    None if index + 1 == schedule.tiers.len() => {}
                    _ => return invalid("risk collateral tier bounds"),
                }
            }
        }
    }
    let mut scenario_ids = BTreeSet::new();
    for scenario in &request.scenarios {
        if !scenario_ids.insert(scenario.scenario_id) {
            return invalid("duplicate risk scenario ID");
        }
        validate_frame(account, &scenario.frame)?;
        if scenario.frame.as_of != now
            || scenario.frame.reporting_currency != request.frame.reporting_currency
            || scenario.collateral_factors.len() != account.plan.currencies.len()
            || scenario.collateral_factors.iter().any(|&v| !unit_factor(v))
        {
            return invalid("risk joint scenario frontier/numeraire/collateral");
        }
    }
    let mut ids = BTreeSet::new();
    for obligation in &request.obligations {
        account.validate_key((obligation.account, obligation.currency))?;
        if !ids.insert(obligation.obligation_id)
            || obligation.count < 0
            || obligation.available_at > now
        {
            return invalid("risk obligation identity/count/knowledge");
        }
    }
    validate_source_amounts(account, request)?;
    ids.clear();
    let mut operation_ids = BTreeSet::new();
    for (index, commitment) in request.commitments.iter().enumerate() {
        if !account.plan.accounts.contains(&commitment.account) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        if !ids.insert(commitment.commitment_id)
            || !nonnegative(commitment.initial_charge)
            || !nonnegative(commitment.maintenance_charge)
            || commitment.initial_charge < commitment.maintenance_charge
        {
            return invalid("risk commitment identity/charges");
        }
        validate_packet(&commitment.operations)?;
        validate_commitment_owner(
            account,
            commitment,
            native_order_start.is_some_and(|start| index >= start),
        )?;
        for operation in &commitment.operations {
            if !operation_ids.insert(operation.operation_id) {
                return invalid("risk commitment operation identity");
            }
        }
    }
    if let Some(planner) = &request.planner {
        if planner.actions.len() > RISK_MAX_ACTIONS_V1
            || planner.retry_budget > RISK_MAX_ACTIONS_V1
            || planner.credit.len() > 4096
        {
            return Err(FinancialErrorV1::Capacity);
        }
        ids.clear();
        for action in &planner.actions {
            if !ids.insert(action.action_id) {
                return invalid("duplicate risk action ID");
            }
            validate_packet(&action.operations)?;
            let mut capacity_ids = BTreeSet::new();
            if action.capacities.len() > RISK_MAX_PACKET_OPERATIONS_V1 {
                return Err(FinancialErrorV1::Capacity);
            }
            for capacity in &action.capacities {
                if capacity.maximum_abs_count < 0 || !capacity_ids.insert(capacity.operation_id) {
                    return invalid("risk action capacity");
                }
            }
        }
        let mut credit_keys = BTreeSet::new();
        for credit in &planner.credit {
            account.validate_key((credit.account, credit.currency))?;
            let terms = &credit.terms;
            if !credit_keys.insert((credit.account, credit.currency))
                || terms.capacity < 0
                || terms.maximum_age_ns < 0
                || terms.period_ns <= 0
                || terms.free_count < 0
                || terms.minimum_accrual_count < 0
                || decimal_float(terms.rate)? < 0.0
            {
                return invalid("risk credit terms");
            }
        }
    }
    Ok(())
}

fn validate_commitment_owner(
    account: &FinancialAccountV1,
    packet: &RiskCommitmentV1,
    native_order: bool,
) -> FinancialResult<()> {
    use FinancialOperationKindV1 as K;
    for (index, operation) in packet.operations.iter().enumerate() {
        let owner = match &operation.kind {
            K::PositionFill { account, .. }
            | K::PositionFillBySide { account, .. }
            | K::SpotFill { account, .. }
            | K::Fee { account }
            | K::Borrow { account, .. }
            | K::Repay { account, .. }
            | K::PayInterest { account, .. } => *account,
            // Only the carry owner projects accrued interest immediately
            // before its matching draw. A pending projection has no booked
            // cause. An actual candidate carries the same cause on both rows.
            K::AccrueInterest { account, amount }
                if native_order
                    && amount.count > 0
                    && packet.operations.get(index + 1).is_some_and(|next| {
                        matches!(next.kind, K::Borrow { account: borrower, amount: draw }
                            if borrower == *account && draw.currency == amount.currency && draw.count > 0)
                            && next.causation_id == operation.causation_id
                            && next.correlation_id == operation.correlation_id
                            && next.economic_at == operation.economic_at
                            && next.available_at == operation.available_at
                    }) =>
            {
                *account
            }
            K::Reserve(reservation) => reservation.account,
            K::Release { id } => account
                .state
                .reservations
                .get(id)
                .map(|r| r.account)
                .or_else(|| {
                    packet.operations.iter().find_map(|op| match &op.kind {
                        K::Reserve(r) if r.id == *id => Some(r.account),
                        _ => None,
                    })
                })
                .ok_or(FinancialErrorV1::InvalidReservation)?,
            _ => {
                return invalid(
                    "unsupported risk commitment operation; lifecycle authority required",
                );
            }
        };
        if owner != packet.account {
            return invalid("risk commitment physical account mismatch");
        }
    }
    Ok(())
}

fn validate_factor(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    factor: &crate::account::products::risk::ProductFactorV1,
) -> FinancialResult<()> {
    if factor.unit > crate::account::products::risk::PRODUCT_FACTOR_UNIT_FX_V1
        || factor.fx_d1.len() != account.plan.currencies.len()
        || factor.fx_d2.len() != account.plan.currencies.len()
        || factor.mark_d1.len() != account.plan.instruments.len()
        || factor.mark_d2.len() != account.plan.instruments.len()
        || factor.maximum_age_ns < 0
        || factor.available_at < factor.economic_at
        || factor
            .fx_d1
            .iter()
            .chain(&factor.fx_d2)
            .chain(&factor.mark_d1)
            .chain(&factor.mark_d2)
            .flatten()
            .any(|v| !v.is_finite())
    {
        return invalid("risk factor dimensions/derivatives/time");
    }
    let numeraire = request.frame.reporting_currency.0 as usize;
    if factor.fx_d1[numeraire].is_some_and(|v| v != 0.0)
        || factor.fx_d2[numeraire].is_some_and(|v| v != 0.0)
    {
        return invalid("risk numeraire derivative");
    }
    Ok(())
}

fn validate_source_amounts(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
) -> FinancialResult<()> {
    let mut amounts = std::collections::BTreeMap::new();
    for item in &request.obligations {
        let kind = match item.kind {
            RiskObligationKindV1::ExternalOutflow => continue,
            RiskObligationKindV1::Payable => 0_u8,
            RiskObligationKindV1::BorrowRecall => 1_u8,
        };
        *amounts
            .entry((item.account, item.currency, kind))
            .or_insert(0_i128) += i128::from(item.count);
    }
    for ((physical, currency, kind), supplied) in amounts {
        let b = account
            .state
            .balances
            .get(&(physical, currency))
            .copied()
            .unwrap_or_default();
        let recognized = if kind == 0 {
            i128::from(b.payable)
        } else {
            i128::from(b.principal) + i128::from(b.interest)
        };
        if supplied > recognized {
            return invalid("risk source obligations exceed recognized liability");
        }
    }
    Ok(())
}

fn validate_packet(operations: &[FinancialOperationV1]) -> FinancialResult<()> {
    if operations.is_empty() || operations.len() > RISK_MAX_PACKET_OPERATIONS_V1 {
        return Err(FinancialErrorV1::Capacity);
    }
    let mut ids = BTreeSet::new();
    if operations.iter().any(|op| !ids.insert(op.operation_id)) {
        return invalid("duplicate risk packet operation ID");
    }
    Ok(())
}

pub(super) fn validate_frame(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
) -> FinancialResult<()> {
    let n = account.plan.currencies.len();
    if frame.reporting_currency.0 as usize >= n
        || frame.fx_to_reporting.len() != n
        || frame.collateral_haircuts.len() != n
        || frame.locked_collateral_eligible.len() != n
        || frame.instrument_marks.len() != account.plan.instruments.len()
        || frame.collateral_haircuts.iter().any(|&v| !unit_factor(v))
    {
        return invalid("risk frame dimensions");
    }
    for price in frame
        .fx_to_reporting
        .iter()
        .chain(&frame.instrument_marks)
        .flatten()
    {
        if !price.value.is_finite()
            || price.maximum_age_ns < 0
            || price.available_at < price.economic_at
        {
            return invalid("risk price/timestamps");
        }
    }
    if frame
        .fx_to_reporting
        .iter()
        .flatten()
        .any(|p| p.value <= 0.0)
        || frame.fx_to_reporting[frame.reporting_currency.0 as usize]
            .is_some_and(|p| p.value != 1.0)
    {
        return invalid("risk FX numeraire");
    }
    Ok(())
}

pub(super) fn current_price(price: Option<FinancialPriceV1>, now: i64) -> Option<f64> {
    price
        .filter(|p| {
            p.economic_at <= now
                && p.available_at <= now
                && i128::from(now) - i128::from(p.economic_at) <= i128::from(p.maximum_age_ns)
        })
        .map(|p| p.value)
}

pub(super) fn finite(value: f64) -> FinancialResult<f64> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(FinancialErrorV1::Overflow)
    }
}
pub(super) fn invalid<T>(message: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(message))
}
pub(super) fn nonnegative(value: f64) -> bool {
    value.is_finite() && value >= 0.0
}
fn unit_factor(value: f64) -> bool {
    value.is_finite() && (0.0..=1.0).contains(&value)
}
