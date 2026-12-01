//! Opt-in maintenance margin for a declared single linear instrument.
use super::{types::*, validation::{current_price, finite, invalid, nonnegative}};
use crate::account::native_currency::*;
use quantbt_domain::ids::AccountId;

pub(super) fn validate(
    account: &FinancialAccountV1,
    schedule: &RiskMaintenanceScheduleV1,
) -> FinancialResult<()> {
    for digest in [&schedule.manifest_sha256, &schedule.resolved_sha256] {
        if digest.len() != 64 || !digest.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
            return invalid("tiered maintenance source digest");
        }
    }
    let definition = account.plan.instruments.get(schedule.instrument.0 as usize)
        .ok_or(FinancialErrorV1::UnknownInstrument)?;
    if definition.product != FinancialProductV1::Linear {
        return invalid("tiered maintenance requires a linear instrument");
    }
    let lot_basis = matches!(&schedule.basis, RiskMaintenanceBasisV1::Lots { .. });
    if let RiskMaintenanceBasisV1::Lots { contract_step, contract_multiplier } = &schedule.basis {
        if *contract_step != definition.quantity_quantum.step() || *contract_multiplier != definition.multiplier {
            return invalid("tiered maintenance contract units");
        }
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
        if !tier.upper_bound.is_finite() || tier.upper_bound <= lower
            || !nonnegative(tier.rate) || tier.rate > 1.0 || tier.rate < previous_rate
            || !nonnegative(tier.deduction) || lower_amount < previous_amount - tolerance
            || (lot_basis && (tier.upper_bound.fract() != 0.0
                || tier.upper_bound > (1_u64 << 53) as f64 || tier.deduction != 0.0))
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
    let mut positions = valuation.positions.iter().filter(|row| row.key.0 == physical);
    let Some(position) = positions.next() else { return Ok(Some(0.0)); };
    if position.key.1 != schedule.instrument || positions.next().is_some() {
        return invalid("position outside the tiered maintenance scope");
    }
    let Some(mark) = current_price(frame.instrument_marks[schedule.instrument.0 as usize], frame.as_of) else {
        return Ok(None);
    };
    let Some(fx) = current_price(frame.fx_to_reporting[position.settlement.0 as usize], frame.as_of) else {
        return Ok(None);
    };
    let notional = finite(position.multiplier_units.abs() * mark)?;
    let lot_basis = matches!(&schedule.basis, RiskMaintenanceBasisV1::Lots { .. });
    let lots = account.state.positions[&position.key].lots.unsigned_abs();
    let Some(tier) = schedule.tiers.iter().find(|tier| {
        if lot_basis { lots <= tier.upper_bound as u64 } else { notional <= tier.upper_bound }
    }) else {
        return invalid("position exceeds declared maintenance tiers");
    };
    Ok(Some(finite(finite(notional * tier.rate - tier.deduction)?.max(0.0) * fx)?))
}
