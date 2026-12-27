//! Derive levels without multiplying the rounded value of (1 + offset).
//! Mirrors quantbt.core.price_offset.offset_price.

/// Work in whole decimal units when the factors and intermediate integers
/// fit binary64. Never relax a threshold by moving an observed high or low.
#[must_use]
pub fn offset_price(base: f64, offset: f64, relative: bool) -> f64 {
    if offset == 0.0 {
        return base;
    }
    let fallback = if relative {
        base * (1.0 + offset)
    } else {
        base + offset
    };
    let mut units = [0.0; 2];
    let mut scales = [1.0; 2];
    const LIMIT: f64 = 9_007_199_254_740_991.0;
    for (i, part) in [base, offset].into_iter().enumerate() {
        loop {
            let digits = (part * scales[i]).round_ties_even();
            if digits.abs() > LIMIT || scales[i] > 1e22 {
                return fallback;
            }
            if digits / scales[i] == part {
                units[i] = digits;
                break;
            }
            scales[i] *= 10.0;
        }
    }
    let left = units[0] * scales[1];
    let right = units[1] * if relative { units[0] } else { scales[0] };
    let divisor = scales[0] * scales[1];
    if left.abs().max(right.abs()).max((left + right).abs()) > LIMIT || divisor > 1e22 {
        return fallback;
    }
    (left + right) / divisor
}
