use super::types::*;
use crate::account::native_currency::*;
use quantbt_domain::quantity_contract::{ExactDecimalV1, RoundingMode, round_ratio_count};
use std::cmp::Ordering;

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
    let count = if terms.law == RateLawV1::EffectiveApy && dt != terms.period_ns {
        effective_apy_count(spec, eligible, terms.rate, rate, dt, terms.period_ns)?
    } else {
        // A full effective period simplifies to the exact declared rate.
        spec.quantum.product_ratio_count(
            &[spec.quantum.amount(eligible)?, terms.rate],
            dt,
            terms.period_ns,
            spec.rounding,
        )?
    };
    Ok(count.max(terms.minimum_accrual_count))
}

fn effective_apy_count(
    spec: &NativeCurrencySpecV1,
    principal: i64,
    rate: ExactDecimalV1,
    binary_rate: f64,
    elapsed: i64,
    period: i64,
) -> FinancialResult<i64> {
    let elapsed = u128::from(elapsed.unsigned_abs());
    let period = u128::from(period.unsigned_abs());
    let time_divisor = gcd(elapsed, period);
    let power = elapsed / time_divisor;
    let degree = period / time_divisor;
    let denominator = 10_u128.pow(rate.scale());
    let numerator = denominator + rate.coefficient().unsigned_abs();
    let base_divisor = gcd(numerator, denominator);
    let base = (numerator / base_divisor, denominator / base_divisor);
    let count = u128::from(principal.unsigned_abs());

    if let (Some(numerator), Some(denominator)) =
        (exact_root(base.0, degree), exact_root(base.1, degree))
    {
        let denominator = checked_power(denominator, power);
        if spec.rounding == RoundingMode::Exact
            && denominator.is_none_or(|value| !count.is_multiple_of(value))
        {
            // The reduced denominator is coprime to the growth numerator.
            return Err(FinancialErrorV1::NumericContract("OFF_GRID", "value"));
        }
        if let Some((n, d)) = checked_power(numerator, power)
            .zip(denominator)
            .and_then(|(n, d)| scaled_growth_ratio(n, d, count))
        {
            return Ok(round_ratio_count(n, d, spec.rounding)?);
        }
        if spec.rounding == RoundingMode::Exact {
            return Err(FinancialErrorV1::Overflow);
        }
    } else if spec.rounding == RoundingMode::Exact {
        // Coprime elapsed/period and a nonperfect root imply irrational
        // growth, even when the floating-point value lands on the grid.
        return Err(FinancialErrorV1::NumericContract("OFF_GRID", "value"));
    }

    // Preserve growth below one floating-point step at 1.0 for the
    // declared binary booking path whenever an exact small ratio is absent.
    let fraction = elapsed as f64 / period as f64;
    let growth = (binary_rate.ln_1p() * fraction).exp_m1();
    let booked = book_float(spec, native_float(spec, principal)? * growth)?;
    Ok(prove_apy_booking(booked, spec.rounding, count, base, power, degree).unwrap_or(booked))
}

fn gcd(mut left: u128, mut right: u128) -> u128 {
    while right != 0 {
        (left, right) = (right, left % right);
    }
    left
}

fn checked_power(base: u128, power: u128) -> Option<u128> {
    if base == 1 {
        return Some(1);
    }
    base.checked_pow(u32::try_from(power).ok()?)
}

fn exact_root(value: u128, degree: u128) -> Option<u128> {
    if degree == 1 || value == 1 {
        return Some(value);
    }
    let bits = u128::BITS - value.leading_zeros();
    if degree >= u128::from(bits) {
        return None;
    }
    let degree = degree as u32;
    let mut low = 2;
    let mut high = 1_u128 << bits.div_ceil(degree);
    while low <= high {
        let middle = low + (high - low) / 2;
        match middle.checked_pow(degree) {
            Some(powered) if powered == value => return Some(middle),
            Some(powered) if powered < value => low = middle + 1,
            _ => high = middle - 1,
        }
    }
    None
}

fn scaled_growth_ratio(numerator: u128, denominator: u128, count: u128) -> Option<(i128, i128)> {
    let count_divisor = gcd(count, denominator);
    let numerator = (numerator - denominator).checked_mul(count / count_divisor)?;
    Some((
        i128::try_from(numerator).ok()?,
        i128::try_from(denominator / count_divisor).ok()?,
    ))
}

fn prove_apy_booking(
    booked: i64,
    rounding: RoundingMode,
    principal: u128,
    (base_numerator, base_denominator): (u128, u128),
    power: u128,
    degree: u128,
) -> Option<i64> {
    let numerator = checked_power(base_numerator, power)?;
    let denominator = checked_power(base_denominator, power)?;
    let compare = |threshold: u128, units: u128| {
        // Compare base^power to ((principal + threshold / units) / principal)^degree.
        let reference = principal * units;
        let target = reference + threshold;
        let divisor = gcd(target, reference);
        let threshold_numerator = checked_power(target / divisor, degree)?;
        let threshold_denominator = checked_power(reference / divisor, degree)?;
        Some(compare_positive_ratios(
            (numerator, denominator),
            (threshold_numerator, threshold_denominator),
        ))
    };
    let candidate = u128::try_from(booked).ok()?;
    let floor = if compare(candidate, 1)? == Ordering::Less {
        candidate.checked_sub(1)?
    } else if compare(candidate + 1, 1)? != Ordering::Less {
        candidate + 1
    } else {
        candidate
    };
    let at_floor = compare(floor, 1)?;
    if at_floor == Ordering::Less || compare(floor + 1, 1)? != Ordering::Less {
        return None;
    }
    let increment = match rounding {
        RoundingMode::Ceiling => at_floor != Ordering::Equal,
        RoundingMode::HalfEven => match compare(2 * floor + 1, 2)? {
            Ordering::Less => false,
            Ordering::Equal => !floor.is_multiple_of(2),
            Ordering::Greater => true,
        },
        _ => false,
    };
    i64::try_from(if increment { floor + 1 } else { floor }).ok()
}

fn compare_positive_ratios(mut left: (u128, u128), mut right: (u128, u128)) -> Ordering {
    if let (Some(a), Some(b)) = (left.0.checked_mul(right.1), right.0.checked_mul(left.1)) {
        return a.cmp(&b);
    }
    loop {
        let whole = (left.0 / left.1).cmp(&(right.0 / right.1));
        if whole != Ordering::Equal {
            return whole;
        }
        let left_remainder = left.0 % left.1;
        let right_remainder = right.0 % right.1;
        if left_remainder == 0 || right_remainder == 0 {
            return left_remainder.cmp(&right_remainder);
        }
        // After equal integer parts, compare reciprocal remainders with the
        // operands swapped. Both denominators strictly decrease each step.
        (left, right) = ((right.1, right_remainder), (left.1, left_remainder));
    }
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
