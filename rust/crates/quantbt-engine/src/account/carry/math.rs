use super::types::*;
use crate::account::native_currency::*;
use quantbt_domain::quantity_contract::ExactDecimalV1;

pub(crate) fn interest_count(
    spec: &NativeCurrencySpecV1,
    principal: i64,
    terms: &BorrowTermsV1,
    start: i64,
    end: i64,
    allow_unused_expired: bool,
) -> FinancialResult<i64> {
    let dt = end
        .checked_sub(start.max(terms.grace_until))
        .ok_or(FinancialErrorV1::Overflow)?
        .max(0);
    let rate = decimal_float(terms.rate)?;
    if terms.period_ns <= 0
        || terms.free_count < 0
        || terms.capacity < 0
        || terms.maximum_age_ns < 0
        || terms.minimum_accrual_count < 0
        || rate < 0.0
        || end < start
    {
        return Err(FinancialErrorV1::InvalidInput("borrow terms/rate/time"));
    }
    let rate_horizon = terms
        .available_at
        .checked_add(terms.maximum_age_ns)
        .ok_or(FinancialErrorV1::Overflow)?;
    let eligible = principal.saturating_sub(terms.free_count).max(0);
    if end > rate_horizon && !(allow_unused_expired && eligible == 0) {
        return Err(FinancialErrorV1::InvalidInput("stale borrow rate"));
    }
    if eligible == 0 || dt == 0 || rate == 0.0 {
        return Ok(0);
    }
    let count = match terms.law {
        RateLawV1::PerPeriod | RateLawV1::NominalApr | RateLawV1::OrderQuotaPerPeriod { .. } => {
            Ok(spec.quantum.product_ratio_count(
                &[spec.quantum.amount(eligible)?, terms.rate],
                dt,
                terms.period_ns,
                spec.rounding,
            )?)
        }
        RateLawV1::EffectiveApy => {
            let fraction = dt as f64 / terms.period_ns as f64;
            // Preserve the growth below one floating-point step at 1.0.
            let growth = (rate.ln_1p() * fraction).exp_m1();
            book_float(spec, native_float(spec, eligible)? * growth)
        }
    }?;
    Ok(count.max(terms.minimum_accrual_count))
}

pub(crate) fn scaled_count(
    input: &NativeCurrencySpecV1,
    count: i64,
    ratio: ExactDecimalV1,
    output: &NativeCurrencySpecV1,
) -> FinancialResult<i64> {
    Ok(output
        .quantum
        .product_count(&[input.quantum.amount(count)?, ratio], output.rounding)?)
}
