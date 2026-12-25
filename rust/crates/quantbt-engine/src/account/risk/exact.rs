//! Two-part floats for margin decisions that one double cannot resolve.
//!
//! At 1e10 neighbouring doubles are 1.9e-6 apart, so a sum of balances there
//! cannot show one missing unit of 1e-6. The inputs still can: native balances
//! are integer counts and prices are short decimals. Two doubles hold about 32
//! digits, far more than any product of those inputs needs.
use crate::account::finite_sum::addition_error;
use quantbt_domain::quantity_contract::ExactDecimalV1;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(super) struct ExactV1 {
    hi: f64,
    lo: f64,
}

impl ExactV1 {
    pub(super) const ZERO: Self = Self { hi: 0.0, lo: 0.0 };

    pub(super) const fn float(value: f64) -> Self {
        Self { hi: value, lo: 0.0 }
    }

    pub(super) fn integer(value: i128) -> Self {
        let hi = value as f64;
        // An i64 count times a lot step stays far inside i128 and binary64.
        Self::sum(hi, (value - hi as i128) as f64)
    }

    fn power_of_ten(exponent: u32) -> Self {
        // 10^22 is the last power a double holds exactly.
        let part = |n: u32| Self::float(10_f64.powi(n as i32));
        let mut left = exponent;
        let mut value = Self::float(1.0);
        while left > 0 {
            let step = left.min(22);
            value = value.times(part(step));
            left -= step;
        }
        value
    }

    pub(super) fn decimal(value: ExactDecimalV1) -> Self {
        Self::integer(value.coefficient()).over(Self::power_of_ten(value.scale()))
    }

    /// The decimal a caller wrote when a double stands for one: every decimal
    /// of up to 15 digits survives binary64. A longer number is used as stored.
    pub(super) fn written(value: f64) -> Self {
        match short_decimal(value) {
            Some((digits, exponent, count)) if count <= 15 => {
                let scale = Self::power_of_ten(exponent.unsigned_abs());
                let digits = Self::integer(digits);
                if exponent < 0 {
                    digits.over(scale)
                } else {
                    digits.times(scale)
                }
            }
            _ => Self::float(value),
        }
    }

    fn sum(a: f64, b: f64) -> Self {
        let hi = a + b;
        Self {
            hi,
            lo: addition_error(a, b, hi),
        }
    }

    pub(super) fn plus(self, other: Self) -> Self {
        let high = Self::sum(self.hi, other.hi);
        let low = Self::sum(self.lo, other.lo);
        let first = Self::sum(high.hi, high.lo + low.hi);
        Self::sum(first.hi, first.lo + low.lo)
    }

    pub(super) fn minus(self, other: Self) -> Self {
        self.plus(other.negated())
    }

    pub(super) fn negated(self) -> Self {
        Self {
            hi: -self.hi,
            lo: -self.lo,
        }
    }

    pub(super) fn times(self, other: Self) -> Self {
        let hi = self.hi * other.hi;
        let error = self.hi.mul_add(other.hi, -hi);
        Self::sum(hi, error + (self.hi * other.lo + self.lo * other.hi))
    }

    pub(super) fn over(self, other: Self) -> Self {
        let first = self.hi / other.hi;
        let rest = self.minus(other.times(Self::float(first)));
        let second = rest.hi / other.hi;
        let rest = rest.minus(other.times(Self::float(second)));
        Self::sum(first, second).plus(Self::float(rest.hi / other.hi))
    }

    pub(super) fn magnitude(self) -> Self {
        if self.hi < 0.0 { self.negated() } else { self }
    }

    pub(super) fn above(self, other: Self) -> bool {
        self.minus(other).hi > 0.0
    }

    pub(super) fn max(self, other: Self) -> Self {
        if other.above(self) { other } else { self }
    }

    pub(super) fn min(self, other: Self) -> Self {
        if self.above(other) { other } else { self }
    }

    pub(super) fn value(self) -> f64 {
        self.hi + self.lo
    }

    pub(super) fn is_finite(self) -> bool {
        self.hi.is_finite() && self.lo.is_finite()
    }
}

/// Digits, power of ten and digit count of the shortest text of a double.
fn short_decimal(value: f64) -> Option<(i128, i32, usize)> {
    let text = format!("{value:e}");
    let (mantissa, exponent) = text.split_once('e')?;
    let fraction = mantissa.split_once('.').map_or(0, |(_, tail)| tail.len());
    let digits = mantissa.replace('.', "");
    let count = digits.trim_start_matches('-').len();
    Some((
        digits.parse().ok()?,
        exponent.parse::<i32>().ok()? - i32::try_from(fraction).ok()?,
        count,
    ))
}

/// Whether an average price is a price somebody traded at. A quotient of two
/// amounts almost never has a text of 12 digits or fewer.
pub(super) fn is_traded_price(value: f64) -> bool {
    short_decimal(value).is_some_and(|(_, _, count)| count <= 12)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn w(value: f64) -> ExactV1 {
        ExactV1::written(value)
    }

    #[test]
    fn decimals_keep_what_binary_rounds_away() {
        assert!(w(0.1).plus(w(0.2)).minus(w(0.3)).value().abs() < 1e-32);
        let unit = ExactV1::integer(1).over(ExactV1::power_of_ten(8));
        let large = ExactV1::integer(10_000_000_000);
        assert!(large.plus(unit).above(large));
        assert_eq!(large.plus(unit).minus(large).value(), 1e-8);
        // 1e10 lots at 99.1 against the same amount written as an integer.
        let gap = large
            .times(w(99.1))
            .minus(ExactV1::integer(991_000_000_000));
        assert!(gap.value().abs() < 1e-18, "{gap:?}");
    }

    #[test]
    fn counts_beyond_a_double_stay_exact() {
        let count = i128::from(i64::MAX);
        let gap = ExactV1::integer(count).minus(ExactV1::integer(count - 1));
        assert_eq!(gap.value(), 1.0);
        let gap = ExactV1::integer(-count).minus(ExactV1::integer(1 - count));
        assert_eq!(gap.value(), -1.0);
    }

    #[test]
    fn a_long_number_is_used_as_stored() {
        let next = f64::from_bits(1.1_f64.to_bits() + 1);
        assert_eq!(w(next), ExactV1::float(next));
        assert_ne!(w(1.1), ExactV1::float(1.1));
        assert!(is_traded_price(99.1) && !is_traded_price(302.0 / 3.0));
    }

    #[test]
    fn division_recovers_the_factor() {
        for (a, b) in [(1.0, 3.0), (99.1, 0.07), (1e12, 7e-9)] {
            let gap = w(a).over(w(b)).times(w(b)).minus(w(a));
            assert!(gap.value().abs() <= a * 1e-30, "{a} {b} {gap:?}");
        }
    }
}
