//! Qualified OKX stress frames over one native net account.
use super::{
    okx_options::{SpotRiskOffsets, assess_grid, qualified_grid, validate_units},
    types::*,
    validation::{current_price, finite, invalid, nonnegative, validate_frame},
};
use crate::account::native_currency::*;
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn validate(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    profile: &RiskProfileV1,
    policy: &RiskOkxAccountPolicyV1,
) -> FinancialResult<()> {
    let p = &profile.margin;
    if account.plan.accounts.as_slice() != [profile.account]
        || profile.collateral.len() != account.plan.currencies.len()
        || !request.scenarios.is_empty()
        || policy.grids.is_empty()
        || policy.grids.len() > 32
        || policy.units.is_empty()
        || policy.units.len() > 32
        || !request.obligations.is_empty()
        || request.planner.is_some()
        || !request.factor_bands.is_empty()
        || request
            .commitments
            .iter()
            .any(|c| c.initial_charge != 0.0 || c.maintenance_charge != 0.0)
        || [&policy.source_sha256, &policy.policy_sha256]
            .iter()
            .any(|digest| {
                digest.len() != 64
                    || !digest
                        .bytes()
                        .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
        || [
            p.initial_rate,
            p.maintenance_rate,
            p.initial_addon,
            p.maintenance_addon,
            p.initial_floor,
            p.maintenance_floor,
        ]
        .iter()
        .any(|&x| x != 0.0)
    {
        return invalid("OKX account margin requires qualified account stress and native custody");
    }
    let mut previous = None;
    for grid in &policy.grids {
        validate_frame(account, &grid.anchor)?;
        if grid.anchor.reporting_currency != request.frame.reporting_currency
            || previous.is_some_and(|at| at >= grid.anchor.as_of)
            || grid.scenarios.len() > RISK_MAX_SCENARIOS_V1
            || grid.deltas.len() != account.plan.instruments.len()
            || grid.deltas.iter().flatten().any(|delta| !delta.is_finite())
        {
            return invalid("OKX stress frontier, numeraire or delta dimensions");
        }
        previous = Some(grid.anchor.as_of);
        let mut ids = BTreeSet::new();
        for scenario in &grid.scenarios {
            validate_frame(account, &scenario.frame)?;
            if scenario.frame.reporting_currency != grid.anchor.reporting_currency
                || scenario.frame.as_of != grid.anchor.as_of
                || scenario
                    .frame
                    .instrument_marks
                    .iter()
                    .chain(&scenario.frame.fx_to_reporting)
                    .any(|p| current_price(*p, grid.anchor.as_of).is_none())
                || !ids.insert(scenario.scenario_id)
            {
                return invalid(
                    "OKX scenarios require qualified complete values at the grid frontier",
                );
            }
        }
        validate_units(account, &policy.units, &grid.scenarios)?;
    }
    let mut offset_units = BTreeSet::new();
    let mut offset_currencies = BTreeSet::new();
    for offset in &policy.spot_offsets {
        if !offset_units.insert(offset.unit_id)
            || !offset_currencies.insert(offset.currency)
            || offset.currency.0 as usize >= account.plan.currencies.len()
            || offset.currency == request.frame.reporting_currency
            || !nonnegative(offset.maximum_spot_in_use)
            || !policy
                .units
                .iter()
                .any(|unit| unit.unit_id == offset.unit_id)
        {
            return invalid("OKX spot offset requires one owned asset per risk unit");
        }
    }
    let mut currencies = BTreeSet::new();
    for loan in &policy.loans {
        if !currencies.insert(loan.currency)
            || loan.currency.0 as usize >= account.plan.currencies.len()
            || !(0.0 < loan.initial_rate && loan.initial_rate <= 1.)
            || loan.maintenance.is_empty()
            || loan.maintenance.len() > 64
        {
            return invalid("OKX MR8 loan scope");
        }
        let (mut cap, mut rate) = (0., 0.);
        for (i, tier) in loan.maintenance.iter().enumerate() {
            if !(nonnegative(tier.factor)
                && tier.factor >= rate
                && tier.factor <= loan.initial_rate)
                || tier
                    .upper_bound
                    .map_or(i + 1 != loan.maintenance.len(), |n| {
                        !n.is_finite() || n <= cap
                    })
            {
                return invalid("OKX MR8 loan tier");
            }
            cap = tier.upper_bound.unwrap_or(f64::INFINITY);
            rate = tier.factor;
        }
    }
    Ok(())
}

pub(super) struct AccountRiskBranches {
    pub(super) derivatives: RiskOkxOptionsAssessmentV1,
    pub(super) with_spot: Option<RiskOkxOptionsAssessmentV1>,
}

pub(super) fn assess(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    request: &RiskRequestV1,
    physical: quantbt_domain::ids::AccountId,
    method: &RiskMethodV1,
    completed: u16,
    working_quota: Option<(BalanceKeyV1, i64)>,
) -> FinancialResult<Option<AccountRiskBranches>> {
    let policy = method
        .okx_account_policy()
        .expect("qualified OKX account method");
    let frame = &request.frame;
    let Some(grid) = policy
        .grids
        .iter()
        .rev()
        .find(|grid| grid.anchor.as_of <= frame.as_of)
    else {
        return Ok(None);
    };
    if !qualified_grid(&grid.anchor, frame) {
        return Ok(None);
    }
    let mut scenarios = grid.scenarios.clone();
    for scenario in &mut scenarios {
        scenario.frame.as_of = frame.as_of;
    }
    let valuations = scenarios
        .iter()
        .map(|row| account.full_valuation(&row.frame))
        .collect::<FinancialResult<Vec<_>>>()?;
    let empty = BTreeMap::new();
    let Some(mut result) = assess_grid(
        account,
        base,
        frame,
        &scenarios,
        &valuations,
        &policy.units,
        &empty,
    )?
    else {
        return Ok(None);
    };
    let mut with_spot = if policy.spot_offsets.is_empty() {
        None
    } else if let Some(offsets) = spot_offsets(account, base, policy, grid)? {
        if offsets.is_empty() {
            Some(result.clone())
        } else {
            assess_grid(
                account,
                base,
                frame,
                &scenarios,
                &valuations,
                &policy.units,
                &offsets,
            )?
        }
    } else {
        // A missing delta cannot justify spot relief in the envelope.
        None
    };
    let mut potential = BTreeMap::new();
    let mut frozen = BTreeMap::new();
    if let Some(((account, currency), count)) = working_quota
        && account == physical
    {
        potential.insert(currency, count);
    }
    for (index, packet) in request.commitments.iter().enumerate() {
        if packet.account != physical || completed & (1 << index) != 0 {
            continue;
        }
        for operation in &packet.operations {
            if let FinancialOperationKindV1::Borrow { account, amount } = &operation.kind
                && *account == physical
            {
                let count = potential.entry(amount.currency).or_insert(0_i64);
                *count = add(*count, amount.count)?;
            }
            if method.uses_okx_derivative_mr8() {
                if let FinancialOperationKindV1::SpotFill {
                    account: owner,
                    base,
                    quote,
                    base_count,
                    price,
                } = operation.kind
                {
                    let (spent, _) =
                        account.spot_fill_resources(owner, base, quote, base_count, price)?;
                    let count = frozen.entry(spent.currency).or_insert(0_i64);
                    *count = add(*count, spent.count)?;
                }
                if operation.kind.position_fill().is_some()
                    || matches!(operation.kind, FinancialOperationKindV1::SpotFill { .. })
                {
                    for fee in operation.fees.iter().filter(|fee| fee.count > 0) {
                        let count = frozen.entry(fee.currency).or_insert(0_i64);
                        *count = add(*count, fee.count)?;
                    }
                }
            }
        }
    }
    for (i, currency) in account.plan.currencies.iter().enumerate() {
        let currency_id = quantbt_domain::ids::CurrencyId(i as u16);
        let asset = base
            .exposures
            .iter()
            .find(|asset| asset.account == physical && asset.currency == currency_id);
        let actual = asset.map_or(0., |asset| asset.principal + asset.interest);
        let units = decimal_float(
            currency
                .quantum
                .amount(potential.get(&currency_id).copied().unwrap_or(0))?,
        )?;
        let derivative_deficit = if method.uses_okx_derivative_mr8() {
            let mut equity =
                asset.map_or(0., |asset| asset.available + asset.reserved - asset.payable);
            for position in base
                .positions
                .iter()
                .filter(|p| p.key.0 == physical && p.settlement == currency_id)
            {
                let Some(value) = position.economic_value_native else {
                    return Ok(None);
                };
                equity = finite(equity + value)?;
            }
            let outflow = decimal_float(
                currency
                    .quantum
                    .amount(frozen.get(&currency_id).copied().unwrap_or(0))?,
            )?;
            // Existing order quota already covers the spot-only deficit.
            finite(outflow - equity - units)?.max(0.)
        } else {
            0.
        };
        let liability = finite(actual + units + derivative_deficit)?;
        if liability == 0. {
            continue;
        }
        let terms = policy
            .loans
            .iter()
            .find(|terms| terms.currency == currency_id);
        let index = current_price(frame.fx_to_reporting[i], frame.as_of);
        let Some((terms, index)) = terms.zip(index) else {
            return Ok(None);
        };
        let Some(tier) = terms
            .maintenance
            .iter()
            .find(|tier| tier.upper_bound.is_none_or(|cap| liability <= cap))
        else {
            return Ok(None);
        };
        result.borrow_potential =
            finite(result.borrow_potential + (units + derivative_deficit) * index)?;
        result.derivative_borrow_deficit =
            finite(result.derivative_borrow_deficit + derivative_deficit * index)?;
        result.borrow_initial =
            finite(result.borrow_initial + liability * terms.initial_rate * index)?;
        result.borrow_maintenance =
            finite(result.borrow_maintenance + liability * tier.factor * index)?;
    }
    if let Some(spot) = &mut with_spot {
        spot.borrow_potential = result.borrow_potential;
        spot.derivative_borrow_deficit = result.derivative_borrow_deficit;
        spot.borrow_initial = result.borrow_initial;
        spot.borrow_maintenance = result.borrow_maintenance;
    }
    for assessment in std::iter::once(&mut result).chain(with_spot.iter_mut()) {
        assessment.grid_as_of = grid.anchor.as_of;
        assessment.initial_margin = finite(assessment.initial_margin + assessment.borrow_initial)?;
        assessment.maintenance_margin =
            finite(assessment.maintenance_margin + assessment.borrow_maintenance)?;
    }
    Ok(Some(AccountRiskBranches {
        derivatives: result,
        with_spot,
    }))
}

fn spot_offsets(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    policy: &RiskOkxAccountPolicyV1,
    grid: &RiskOkxStressFrameV1,
) -> FinancialResult<Option<SpotRiskOffsets>> {
    let mut output = BTreeMap::new();
    for offset in &policy.spot_offsets {
        let equity = base
            .exposures
            .iter()
            .find(|asset| asset.currency == offset.currency)
            .map_or(0., |asset| asset.net_actual);
        if equity == 0. || offset.maximum_spot_in_use == 0. {
            continue;
        }
        let unit = policy
            .units
            .iter()
            .find(|row| row.unit_id == offset.unit_id)
            .expect("validated risk unit membership");
        let mut delta = 0.0;
        for row in &base.positions {
            let (_, instrument, _) = split_position_key_v1(row.key)?;
            if row.multiplier_units == 0.
                || !unit.contracts.iter().any(|c| c.instrument == instrument)
            {
                continue;
            }
            let i = instrument.0 as usize;
            let multiplier = if account.plan.instruments[i].product == FinancialProductV1::Linear {
                1.
            } else {
                let Some(delta) = grid.deltas[i] else {
                    return Ok(None);
                };
                delta
            };
            delta = finite(delta + row.multiplier_units * multiplier)?;
        }
        if delta != 0. && delta.signum() != equity.signum() {
            let used = equity
                .abs()
                .min(delta.abs())
                .min(offset.maximum_spot_in_use)
                .copysign(equity);
            output.insert(offset.unit_id, (offset.currency, used));
        }
    }
    Ok(Some(output))
}

/// Choose one portfolio branch before inspecting individual masks. Taking a
/// separate minimum per mask understates the venue's minimum of maxima.
/// Enumerating the existing completion family additionally covers mixed fills.
pub(super) fn select_completion_branch(paths: &mut [RiskCompletionPathV1]) -> FinancialResult<()> {
    use super::assessment::{merge_flags, status};

    let mut worst_derivatives = 0.0_f64;
    let mut worst_spot = 0.0_f64;
    // OKX account scope is one native account. Other risk methods have no alternate.
    for snapshot in paths.iter().filter_map(|path| path.snapshot.as_ref()) {
        let [unit] = snapshot.units.as_slice() else {
            return Ok(());
        };
        let (Some(a), Some(b)) = (&unit.okx_options, &unit.okx_spot_alternative) else {
            return Ok(());
        };
        if unit.flags.unavailable {
            return Ok(());
        }
        worst_derivatives = worst_derivatives.max(a.maintenance_margin - a.borrow_maintenance);
        worst_spot = worst_spot.max(b.maintenance_margin - b.borrow_maintenance);
    }
    if worst_spot >= worst_derivatives {
        return Ok(());
    }
    for snapshot in paths.iter_mut().filter_map(|path| path.snapshot.as_mut()) {
        let unit = &mut snapshot.units[0];
        let spot = unit
            .okx_spot_alternative
            .take()
            .expect("qualified completion branch");
        let collateral = unit.eligible_collateral.expect("available risk");
        unit.initial_margin = Some(spot.initial_margin);
        unit.maintenance_margin = Some(spot.maintenance_margin);
        unit.initial_shortfall = Some(finite(spot.initial_margin - collateral)?.max(0.0));
        unit.maintenance_shortfall = Some(finite(spot.maintenance_margin - collateral)?.max(0.0));
        unit.flags.margin_breach = unit.initial_shortfall.is_some_and(|v| v > 0.)
            || unit.maintenance_shortfall.is_some_and(|v| v > 0.);
        unit.status = status(&unit.flags);
        unit.okx_options = Some(spot);
        snapshot.flags = RiskFlagsV1::default();
        merge_flags(&mut snapshot.flags, &unit.flags);
        snapshot.status = status(&snapshot.flags);
    }
    Ok(())
}
