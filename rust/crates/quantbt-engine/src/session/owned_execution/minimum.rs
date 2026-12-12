//! Compare a grid fill to an inclusive minimum without relaxing the minimum.
//! Keep in sync with quantbt.core.quantity_lattice.below_grid_minimum.

/// Reconstruct small decimal factors at the comparison boundary. The same
/// lot count is used for quantity and notional; bookings stay in native f64.
#[must_use]
pub fn below_grid_minimum(
    amount: f64,
    step: f64,
    price: f64,
    multiplier: f64,
    minimum: f64,
) -> bool {
    if minimum <= 0.0 {
        return false;
    }
    let value = amount * price * multiplier;
    let fallback = value < minimum;
    if !value.is_finite() || (value - minimum).abs() > 2e-15 * minimum {
        return fallback;
    }
    grid_notional(amount, step, price, multiplier) < minimum
}

/// Decimal-grid notional at an admission or valuation frontier.
#[must_use]
pub fn grid_notional(amount: f64, step: f64, price: f64, multiplier: f64) -> f64 {
    let fallback = amount * price * multiplier;
    if amount == 0.0 || !fallback.is_finite() {
        return fallback;
    }
    let (mut numerator, factor) = if step > 0.0 {
        ((amount / step).round_ties_even(), step)
    } else {
        (1.0, amount)
    };
    let mut denominator = 1.0;
    for part in [factor, price, multiplier] {
        let mut scale = 1.0;
        loop {
            let digits = (part * scale).round_ties_even();
            if digits / scale == part {
                numerator *= digits;
                denominator *= scale;
                if numerator > 9_007_199_254_740_991.0 || denominator > 1e22 {
                    return fallback;
                }
                break;
            }
            if scale >= 1e22 {
                return fallback;
            }
            scale *= 10.0;
        }
    }
    numerator / denominator
}

#[cfg(test)]
mod tests {
    use super::below_grid_minimum;
    #[test]
    fn inclusive_on_grid_but_not_one_ulp_higher() {
        for (lots, step, price, multiplier, minimum) in [
            (29., 0.01, 100., 1., 29.0_f64),
            (3., 0.1, 10., 0.1, 0.3),
            (11., 0.03, 1., 1., 0.33),
            (19., 0.00001, 125., 1000., 23.75),
        ] {
            let qty = lots * step;
            assert!(!below_grid_minimum(qty, step, price, multiplier, minimum));
            assert!(below_grid_minimum(
                qty,
                step,
                price,
                multiplier,
                minimum.next_up()
            ));
        }
    }
}
