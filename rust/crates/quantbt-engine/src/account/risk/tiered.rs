//! Opt-in maintenance margin for a declared single linear instrument.
use super::{
    types::*,
    validation::{current_price, finite, invalid, nonnegative},
};
use crate::account::native_currency::*;
use quantbt_domain::{
    ids::AccountId,
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1, NumericResult, RoundingMode},
};
use std::cmp::Ordering;

pub(super) fn validate(
    account: &FinancialAccountV1,
    schedule: &RiskMaintenanceScheduleV1,
) -> FinancialResult<()> {
    for digest in [&schedule.manifest_sha256, &schedule.resolved_sha256] {
        if digest.len() != 64
            || !digest
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        {
            return invalid("tiered maintenance source digest");
        }
    }
    let definition = account
        .plan
        .instruments
        .get(schedule.instrument.0 as usize)
        .ok_or(FinancialErrorV1::UnknownInstrument)?;
    if !matches!(
        (&schedule.basis, definition.product),
        (
            RiskMaintenanceBasisV1::InverseSettlementNotional,
            FinancialProductV1::Inverse
        ) | (
            RiskMaintenanceBasisV1::Lots { .. } | RiskMaintenanceBasisV1::SettlementNotional,
            FinancialProductV1::Linear
        )
    ) {
        return invalid("tiered maintenance basis does not match instrument product");
    }
    let lot_basis = matches!(&schedule.basis, RiskMaintenanceBasisV1::Lots { .. });
    if let RiskMaintenanceBasisV1::Lots {
        contract_step,
        contract_multiplier,
    } = &schedule.basis
        && (*contract_step != definition.quantity_quantum.step()
            || *contract_multiplier != definition.multiplier)
    {
        return invalid("tiered maintenance contract units");
    }
    if schedule.tiers.is_empty() || schedule.tiers.len() > 256 {
        return invalid("tiered maintenance schedule capacity");
    }
    let mut lower = 0.0;
    let mut previous_rate = 0.0;
    let mut previous_deduction = 0.0;
    for tier in &schedule.tiers {
        let lower_amount = finite(lower * tier.rate - tier.deduction)?;
        let previous_amount = finite(lower * previous_rate - previous_deduction)?;
        let tolerance = previous_amount.abs().max(lower_amount.abs()).max(1.0) * 1e-12;
        if !tier.upper_bound.is_finite()
            || tier.upper_bound <= lower
            || !nonnegative(tier.rate)
            || tier.rate > 1.0
            || tier.rate < previous_rate
            || !nonnegative(tier.deduction)
            || lower_amount < previous_amount - tolerance
            || (lot_basis
                && (tier.upper_bound.fract() != 0.0
                    || tier.upper_bound > (1_u64 << 53) as f64
                    || tier.deduction != 0.0))
        {
            return invalid("tiered maintenance tier bounds or rates");
        }
        lower = tier.upper_bound;
        previous_rate = tier.rate;
        previous_deduction = tier.deduction;
    }
    Ok(())
}

pub(super) fn maintenance(
    account: &FinancialAccountV1,
    valuation: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    physical: AccountId,
    schedule: &RiskMaintenanceScheduleV1,
) -> FinancialResult<Option<f64>> {
    Ok(maintenance_terms(account, valuation, frame, physical, schedule)?.map(|(amount, _)| amount))
}

pub(super) fn maintenance_terms<'a>(
    account: &FinancialAccountV1,
    valuation: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    physical: AccountId,
    schedule: &'a RiskMaintenanceScheduleV1,
) -> FinancialResult<Option<(f64, Option<&'a RiskMaintenanceTierV1>)>> {
    maintenance_for_instrument(account, valuation, frame, physical, schedule, true)
}

pub(super) fn maintenance_for_instrument<'a>(
    account: &FinancialAccountV1,
    valuation: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    physical: AccountId,
    schedule: &'a RiskMaintenanceScheduleV1,
    strict_scope: bool,
) -> FinancialResult<Option<(f64, Option<&'a RiskMaintenanceTierV1>)>> {
    let mut gross_lots = 0_i64;
    let mut gross_units = 0.0;
    for position in valuation
        .positions
        .iter()
        .filter(|row| row.key.0 == physical)
    {
        let (_, instrument, _) = split_position_key_v1(position.key)?;
        if instrument != schedule.instrument {
            if strict_scope {
                return invalid("position outside the tiered maintenance scope");
            }
            continue;
        }
        gross_lots = gross_lots
            .checked_add(account.state.positions[&position.key].lots.abs())
            .ok_or(FinancialErrorV1::Overflow)?;
        gross_units = finite(gross_units + position.multiplier_units.abs())?;
    }
    if gross_lots == 0 {
        return Ok(Some((0.0, None)));
    }
    let definition = &account.plan.instruments[schedule.instrument.0 as usize];
    let Some(mark) = current_price(
        frame.instrument_marks[schedule.instrument.0 as usize],
        frame.as_of,
    ) else {
        return Ok(None);
    };
    let Some(fx) = current_price(
        frame.fx_to_reporting[definition.settlement.0 as usize],
        frame.as_of,
    ) else {
        return Ok(None);
    };
    let inverse = matches!(
        &schedule.basis,
        RiskMaintenanceBasisV1::InverseSettlementNotional
    );
    let notional = settlement_notional(gross_units, mark, inverse)?;
    for tier in &schedule.tiers {
        let notional = match &schedule.basis {
            RiskMaintenanceBasisV1::Lots { .. } => {
                if gross_lots as u64 > tier.upper_bound as u64 {
                    continue;
                }
                notional
            }
            RiskMaintenanceBasisV1::SettlementNotional
            | RiskMaintenanceBasisV1::InverseSettlementNotional => {
                match notional_order(
                    notional,
                    tier.upper_bound,
                    definition,
                    gross_lots,
                    mark,
                    inverse,
                ) {
                    Ordering::Greater => continue,
                    Ordering::Equal => tier.upper_bound,
                    Ordering::Less => notional,
                }
            }
        };
        let maintenance = finite(finite(notional * tier.rate - tier.deduction)?.max(0.0) * fx)?;
        return Ok(Some((maintenance, Some(tier))));
    }
    invalid("position exceeds declared maintenance tiers")
}

pub(super) fn settlement_notional(units: f64, mark: f64, inverse: bool) -> FinancialResult<f64> {
    finite(if inverse { units / mark } else { units * mark })
}

fn notional_order(
    notional: f64,
    boundary: f64,
    definition: &FinancialInstrumentV1,
    lots: i64,
    mark: f64,
    inverse: bool,
) -> Ordering {
    let binary_order = notional.total_cmp(&boundary);
    // At most two binary conversions and two multiplications can obscure an
    // exact inclusive edge. Use the native decimal lattice and round-tripping
    // decimal quote in this band. The band never itself admits a position.
    if (notional - boundary).abs() > boundary * 4.0 * f64::EPSILON {
        return binary_order;
    }
    exact_notional_order(boundary, definition, lots, mark, inverse).unwrap_or(binary_order)
}

fn exact_notional_order(
    boundary: f64,
    definition: &FinancialInstrumentV1,
    lots: i64,
    mark: f64,
    inverse: bool,
) -> NumericResult<Ordering> {
    let quantity = definition.quantity_quantum.amount(lots)?;
    let quantity = ExactDecimalV1::new(quantity.coefficient().abs(), quantity.scale())?;
    let mark = mark.to_string().parse()?;
    let threshold = DecimalQuantumV1::new(boundary.to_string().parse()?)?;
    let count = |mode| {
        if inverse {
            threshold.product_divided_count(&[quantity, definition.multiplier], 1, mark, mode)
        } else {
            threshold.product_ratio_count(&[quantity, definition.multiplier, mark], 1, 1, mode)
        }
    };
    if count(RoundingMode::Ceiling)? > 1 {
        return Ok(Ordering::Greater);
    }
    Ok(count(RoundingMode::Floor)?.cmp(&1))
}
