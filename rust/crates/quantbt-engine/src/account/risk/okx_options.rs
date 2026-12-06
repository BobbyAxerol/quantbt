//! Fixed-cutoff policy for native derivatives risk units.
use super::{
    types::*,
    validation::{current_price, finite, invalid, nonnegative},
};
use crate::account::native_currency::*;
use std::collections::{BTreeMap, BTreeSet};

pub(super) type SpotRiskOffsets = BTreeMap<u64, (quantbt_domain::ids::CurrencyId, f64)>;

pub(super) fn validate(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    profile: &RiskProfileV1,
    policy: &RiskOkxOptionsPolicyV1,
) -> FinancialResult<()> {
    let p = &profile.margin;
    if account.plan.accounts.as_slice() != [profile.account]
        || profile.collateral.len() != account.plan.currencies.len()
        || account
            .plan
            .currencies
            .iter()
            .any(|c| c.principal_limit != 0)
        || request.scenarios.is_empty()
        || policy.units.is_empty()
        || policy.units.len() > 32
        || policy.anchor.reporting_currency != request.frame.reporting_currency
        || policy.anchor.as_of > request.frame.as_of
        || policy.anchor.instrument_marks.len() != request.frame.instrument_marks.len()
        || policy.anchor.fx_to_reporting.len() != request.frame.fx_to_reporting.len()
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
        return invalid("OKX derivatives margin requires a fixed-cutoff, no-borrow risk grid");
    }
    validate_units(account, &policy.units, &request.scenarios)
}

pub(super) fn validate_units(
    account: &FinancialAccountV1,
    units: &[RiskOkxOptionUnitV1],
    scenarios: &[RiskScenarioV1],
) -> FinancialResult<()> {
    let scenarios: BTreeSet<_> = scenarios.iter().map(|s| s.scenario_id).collect();
    let mut unit_ids = BTreeSet::new();
    let mut instruments = BTreeSet::new();
    for unit in units {
        if !unit_ids.insert(unit.unit_id)
            || unit.contracts.is_empty()
            || !nonnegative(unit.maximum_raw_charge_usd)
            || unit.scenarios.iter().any(|group| {
                group.is_empty()
                    || group.len() > scenarios.len()
                    || group.iter().any(|id| !scenarios.contains(id))
            })
        {
            return invalid("OKX risk unit requires stress groups and a reduction-cost band");
        }
        for row in &unit.contracts {
            let Some(instrument) = account.plan.instruments.get(row.instrument.0 as usize) else {
                return Err(FinancialErrorV1::UnknownInstrument);
            };
            if !instruments.insert(row.instrument)
                || !matches!(
                    instrument.product,
                    FinancialProductV1::Linear | FinancialProductV1::Premium
                )
                || !nonnegative(row.long_per_lot_usd)
                || !nonnegative(row.short_per_lot_usd)
            {
                return invalid("OKX risk units require unique supported derivative contracts");
            }
        }
    }
    if instruments.len() != account.plan.instruments.len() {
        return invalid("OKX risk units must cover the derivatives book");
    }
    Ok(())
}

pub(super) fn qualified_grid(
    anchor: &FinancialValuationFrameV1,
    current: &FinancialValuationFrameV1,
) -> bool {
    anchor
        .instrument_marks
        .iter()
        .zip(&current.instrument_marks)
        .chain(anchor.fx_to_reporting.iter().zip(&current.fx_to_reporting))
        .all(|(a, b)| match (a, b) {
            (Some(a), Some(b)) => {
                a.value == b.value
                    && a.available_at == b.available_at
                    && a.economic_at == b.economic_at
                    && a.revision == b.revision
                    && current_price(Some(*a), current.as_of).is_some()
                    && current_price(Some(*b), current.as_of).is_some()
            }
            _ => false,
        })
}

fn position_value(row: &PositionExposureV1, frame: &FinancialValuationFrameV1) -> Option<f64> {
    row.economic_value_native
        .zip(current_price(
            frame.fx_to_reporting[row.settlement.0 as usize],
            frame.as_of,
        ))
        .map(|(value, fx)| value * fx)
}

pub(super) fn assess(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    request: &RiskRequestV1,
    valuations: &[FinancialValuationV1],
    policy: &RiskOkxOptionsPolicyV1,
) -> FinancialResult<Option<RiskOkxOptionsAssessmentV1>> {
    if !qualified_grid(&policy.anchor, &request.frame) {
        return Ok(None);
    }
    assess_grid(
        account,
        base,
        &request.frame,
        &request.scenarios,
        valuations,
        policy.units.as_slice(),
        &BTreeMap::new(),
    )
}

pub(super) fn assess_grid(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    scenarios: &[RiskScenarioV1],
    valuations: &[FinancialValuationV1],
    declared: &[RiskOkxOptionUnitV1],
    spot_offsets: &SpotRiskOffsets,
) -> FinancialResult<Option<RiskOkxOptionsAssessmentV1>> {
    let positions = base
        .positions
        .iter()
        .map(|row| {
            let (_, instrument, side) = split_position_key_v1(row.key)?;
            if side != PositionSideV1::Net {
                return invalid("OKX stress scope requires net positions");
            }
            Ok((instrument, row))
        })
        .collect::<FinancialResult<BTreeMap<_, _>>>()?;
    let indexes: BTreeMap<_, _> = scenarios
        .iter()
        .enumerate()
        .map(|(i, row)| (row.scenario_id, i))
        .collect();
    let mut margin = 0.0;
    let mut units = Vec::with_capacity(declared.len());
    for unit in declared {
        let spot = spot_offsets.get(&unit.unit_id);
        let mut floor = 0.0;
        for contract in &unit.contracts {
            let lots = account
                .position(
                    account.plan.accounts[0],
                    contract.instrument,
                    PositionSideV1::Net,
                )?
                .lots;
            let cost = if lots >= 0 {
                contract.long_per_lot_usd
            } else {
                contract.short_per_lot_usd
            };
            floor = finite(floor + lots.unsigned_abs() as f64 * cost)?;
        }
        if floor > unit.maximum_raw_charge_usd {
            return Ok(None);
        }
        let mut stresses = [0.0_f64; OKX_STRESS_COMPONENTS.len()];
        for (worst, ids) in stresses.iter_mut().zip(&unit.scenarios) {
            for id in ids {
                let i = indexes[id];
                let mut loss = 0.0;
                for contract in &unit.contracts {
                    let Some(base) = positions.get(&contract.instrument) else {
                        continue;
                    };
                    let Some(scenario) = valuations[i]
                        .positions
                        .iter()
                        .find(|row| row.key == base.key)
                    else {
                        return invalid("OKX scenario position identity differs from native book");
                    };
                    let Some((before, after)) = position_value(base, frame)
                        .zip(position_value(scenario, &scenarios[i].frame))
                    else {
                        return Ok(None);
                    };
                    loss = finite(loss + finite(before - after)?)?;
                }
                if let Some(&(currency, amount)) = spot {
                    let index = currency.0 as usize;
                    let Some((before, after)) =
                        current_price(frame.fx_to_reporting[index], frame.as_of).zip(
                            current_price(scenarios[i].frame.fx_to_reporting[index], frame.as_of),
                        )
                    else {
                        return Ok(None);
                    };
                    loss = finite(loss + amount * (before - after))?;
                }
                *worst = worst.max(loss);
            }
        }
        let [mr1, mr2, mr3, mr4, mr5, extreme, mr9] = stresses;
        stresses[5] = extreme * 0.5;
        let maintenance =
            finite((mr1.max(mr2).max(stresses[5]) + mr3 + mr4 + mr5 + mr9).max(floor))?;
        margin = finite(margin + maintenance)?;
        units.push(RiskOkxOptionUnitAssessmentV1 {
            unit_id: unit.unit_id,
            stresses,
            reduction_floor: floor,
            maintenance_margin: maintenance,
            spot_in_use: spot.map_or(0.0, |(_, count)| *count),
        });
    }
    Ok(Some(RiskOkxOptionsAssessmentV1 {
        units,
        initial_margin: finite(1.3 * margin)?,
        maintenance_margin: margin,
        borrow_potential: 0.0,
        derivative_borrow_deficit: 0.0,
        borrow_initial: 0.0,
        borrow_maintenance: 0.0,
        grid_as_of: frame.as_of,
    }))
}
