//! Pure package sizing arithmetic; no account mutation or residual reduction.

use crate::account::native_currency::{FinancialErrorV1, FinancialResult};
use quantbt_domain::quantity_contract::{
    DecimalQuantumV1, ExactDecimalV1, RoundingMode, common_lot_step,
};

/// Filled and eligible working quantities retain their signed exposure units.
pub fn signed_remaining(target: i64, filled: i64, working: i64) -> FinancialResult<i64> {
    let remaining = i128::from(target)
        .checked_sub(i128::from(filled))
        .and_then(|value| value.checked_sub(i128::from(working)))
        .ok_or(FinancialErrorV1::Overflow)?;
    i64::try_from(remaining).map_err(|_| FinancialErrorV1::Overflow)
}

/// Floor the absolute exposure ratio, cap its magnitude, then restore its sign.
/// No tolerance widens the ratio; the caller retains any fractional residual.
pub fn floor_signed_lots(
    exposure_needed: f64,
    exposure_per_lot: f64,
    maximum_lots: i64,
) -> FinancialResult<i64> {
    if !exposure_needed.is_finite() || !exposure_per_lot.is_finite() {
        return Err(FinancialErrorV1::InvalidInput("nonfinite lot exposure"));
    }
    if exposure_per_lot == 0.0 || maximum_lots < 0 {
        return Err(FinancialErrorV1::InvalidInput(
            "nonzero exposure per lot and nonnegative lot capacity required",
        ));
    }
    if exposure_needed == 0.0 || maximum_lots == 0 {
        return Ok(0);
    }
    let raw = (exposure_needed.abs() / exposure_per_lot.abs()).floor();
    if !raw.is_finite() {
        return Err(FinancialErrorV1::Overflow);
    }
    // i64::MAX rounds up to 2^63 in f64. Below that boundary the cast is exact
    // for integral f64 values; apply the actual integer cap, not its float image.
    let magnitude = if raw >= i64::MAX as f64 {
        maximum_lots
    } else {
        (raw as i64).min(maximum_lots)
    };
    Ok(
        if exposure_needed.is_sign_negative() != exposure_per_lot.is_sign_negative() {
            -magnitude
        } else {
            magnitude
        },
    )
}

/// Return quantity-quantum lot counts aligned to a positive lot multiple.
/// Both quanta must describe the same resource unit, not a price/FX conversion.
pub fn resource_lots(
    available_count: i64,
    currency_quantum: DecimalQuantumV1,
    quantity_quantum: DecimalQuantumV1,
    lot_multiple: i64,
) -> FinancialResult<i64> {
    if available_count < 0 || lot_multiple <= 0 {
        return Err(FinancialErrorV1::InvalidInput(
            "nonnegative resource count and positive lot multiple required",
        ));
    }
    // Round whole blocks once, so an oversized unaligned lot count need not
    // overflow before it is reduced to a representable multiple.
    let blocks = quantity_quantum.product_ratio_count(
        &[currency_quantum.step()],
        available_count,
        lot_multiple,
        RoundingMode::Floor,
    )?;
    blocks
        .checked_mul(lot_multiple)
        .ok_or(FinancialErrorV1::Overflow)
}

/// Ratios are positive native amounts per package unit; side is separate.
pub fn common_units(
    steps: &[ExactDecimalV1],
    ratios: &[ExactDecimalV1],
    capacity: ExactDecimalV1,
) -> FinancialResult<ExactDecimalV1> {
    if capacity.coefficient() < 0 {
        return Err(FinancialErrorV1::InvalidInput(
            "nonnegative package capacity required",
        ));
    }
    let quantum = DecimalQuantumV1::new(common_lot_step(steps, Some(ratios))?)?;
    Ok(quantum.quantize(capacity, RoundingMode::Floor)?)
}

#[cfg(test)]
#[path = "math_tests.rs"]
mod tests;
