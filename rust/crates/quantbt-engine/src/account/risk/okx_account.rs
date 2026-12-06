//! Qualified OKX stress frames over one native net account.
use super::{
    okx_options::{assess_grid, qualified_grid, validate_units},
    types::*,
    validation::{current_price, finite, invalid, nonnegative, validate_frame},
};
use crate::account::native_currency::*;
use quantbt_domain::ids::CurrencyId;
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

pub(super) fn assess(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    request: &RiskRequestV1,
    policy: &RiskOkxAccountPolicyV1,
) -> FinancialResult<Option<RiskOkxOptionsAssessmentV1>> {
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
    // Holds can take the smaller branch. During admission use the
    // derivatives-only bound across every pending completion state; taking
    // a separate min per state could understate the venue's min-of-maxima.
    if request.commitments.is_empty() && !policy.spot_offsets.is_empty() {
        let Some(offsets) = spot_offsets(account, base, policy, grid)? else {
            return Ok(None);
        };
        if !offsets.is_empty() {
            let Some(with_spot) = assess_grid(
                account,
                base,
                frame,
                &scenarios,
                &valuations,
                &policy.units,
                &offsets,
            )?
            else {
                return Ok(None);
            };
            if with_spot.maintenance_margin < result.maintenance_margin {
                result = with_spot;
            }
        }
    }
    for asset in &base.exposures {
        let liability = finite(asset.principal + asset.interest)?;
        if liability == 0. {
            continue;
        }
        let terms = policy
            .loans
            .iter()
            .find(|terms| terms.currency == asset.currency);
        let index = current_price(
            frame.fx_to_reporting[asset.currency.0 as usize],
            frame.as_of,
        );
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
        result.borrow_initial =
            finite(result.borrow_initial + liability * terms.initial_rate * index)?;
        result.borrow_maintenance =
            finite(result.borrow_maintenance + liability * tier.factor * index)?;
    }
    result.grid_as_of = grid.anchor.as_of;
    result.initial_margin = finite(result.initial_margin + result.borrow_initial)?;
    result.maintenance_margin = finite(result.maintenance_margin + result.borrow_maintenance)?;
    Ok(Some(result))
}

fn spot_offsets(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    policy: &RiskOkxAccountPolicyV1,
    grid: &RiskOkxStressFrameV1,
) -> FinancialResult<Option<BTreeMap<u64, (CurrencyId, f64)>>> {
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
