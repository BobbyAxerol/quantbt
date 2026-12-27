//! Boundary and first-passage math for the chronological clock correction.
//! No account mutation or public execution capability is implemented here.

mod sum;
pub(crate) use sum::SimultaneousSum;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BoundaryAccountV1 {
    pub equity: f64,
    pub initial_margin: f64,
    pub maintenance_margin: f64,
    pub gross_notional: f64,
    pub free_initial_margin: f64,
}

fn finite(value: f64, name: &str) -> Result<f64, String> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(format!("{name} must be finite"))
    }
}

fn checked(value: f64) -> Result<f64, String> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err("boundary arithmetic overflow".to_owned())
    }
}

fn quantities(positions: &[f64]) -> Result<usize, String> {
    if positions.is_empty() {
        return Err("positions must not be empty".to_owned());
    }
    for &position in positions {
        finite(position, "positions")?;
    }
    Ok(positions.len())
}

fn vector(values: &[f64], length: usize, name: &str, allow_zero: bool) -> Result<(), String> {
    if values.len() != length {
        return Err("boundary vectors must have identical lengths".to_owned());
    }
    for &value in values {
        finite(value, name)?;
        if value < 0.0 || (!allow_zero && value == 0.0) {
            return Err(format!("{name} has invalid nonpositive units"));
        }
    }
    Ok(())
}

/// Signed exposure for a price move or funding basis on committed lots.
/// Use the same decimal factors as margin, retaining the no-grid fallback.
pub fn signed_grid_value(quantity: f64, price: f64, multiplier: f64, step: f64) -> f64 {
    if step <= 0.0 || price == 0.0 || quantity == 0.0 {
        return quantity * price * multiplier;
    }
    let value = crate::session::owned_execution::grid_notional(
        quantity.abs(),
        step,
        price.abs(),
        multiplier,
    );
    if (quantity < 0.0) != (price < 0.0) {
        -value
    } else {
        value
    }
}

fn risk_notional(qty: f64, price: f64, multiplier: f64, steps: Option<&[f64]>, i: usize) -> f64 {
    match steps {
        Some(grid) if grid[i] > 0.0 => {
            crate::session::owned_execution::grid_notional(qty.abs(), grid[i], price, multiplier)
        }
        _ => qty.abs() * price * multiplier,
    }
}

#[allow(clippy::too_many_arguments)]
pub fn mark_boundary(
    equity: f64,
    positions: &[f64],
    previous_valuation_prices: &[f64],
    valuation_prices: &[f64],
    risk_prices: &[f64],
    multipliers: &[f64],
    leverages: &[f64],
    maintenance_ratios: &[f64],
) -> Result<BoundaryAccountV1, String> {
    mark_boundary_with_steps(
        equity,
        positions,
        previous_valuation_prices,
        valuation_prices,
        risk_prices,
        multipliers,
        leverages,
        maintenance_ratios,
        None,
    )
}

/// TwoSum followed by renormalization keeps charges smaller than one
/// account ULP available for later postings. Never use an epsilon for cash.
#[inline]
pub fn post_equity(balance: f64, residual: &mut f64, delta: f64) -> f64 {
    let sum = balance + delta;
    let part = sum - balance;
    let error = (balance - (sum - part)) + (delta - part);
    let correction = error + *residual;
    let value = sum + correction;
    let low = value - sum;
    *residual = (sum - (value - low)) + (correction - low);
    value
}

#[allow(clippy::too_many_arguments)]
pub fn mark_boundary_with_steps(
    equity: f64,
    positions: &[f64],
    previous_valuation_prices: &[f64],
    valuation_prices: &[f64],
    risk_prices: &[f64],
    multipliers: &[f64],
    leverages: &[f64],
    maintenance_ratios: &[f64],
    steps: Option<&[f64]>,
) -> Result<BoundaryAccountV1, String> {
    mark_with_residual(
        equity,
        positions,
        previous_valuation_prices,
        valuation_prices,
        risk_prices,
        multipliers,
        leverages,
        maintenance_ratios,
        steps,
        &mut 0.0,
    )
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn mark_with_residual(
    equity: f64,
    positions: &[f64],
    previous_valuation_prices: &[f64],
    valuation_prices: &[f64],
    risk_prices: &[f64],
    multipliers: &[f64],
    leverages: &[f64],
    maintenance_ratios: &[f64],
    steps: Option<&[f64]>,
    residual: &mut f64,
) -> Result<BoundaryAccountV1, String> {
    let mut equity = finite(equity, "equity")?;
    let length = quantities(positions)?;
    for (values, name) in [
        (previous_valuation_prices, "previous_valuation_prices"),
        (valuation_prices, "valuation_prices"),
        (risk_prices, "risk_prices"),
        (multipliers, "multipliers"),
        (leverages, "leverages"),
    ] {
        vector(values, length, name, false)?;
    }
    vector(maintenance_ratios, length, "maintenance_ratios", true)?;
    if let Some(steps) = steps {
        vector(steps, length, "quantity_steps", true)?;
    }
    let [mut initial, mut maintenance, mut gross] =
        std::array::from_fn(|_| SimultaneousSum::default());
    for i in 0..length {
        let pnl = checked(signed_grid_value(
            positions[i],
            valuation_prices[i] - previous_valuation_prices[i],
            multipliers[i],
            steps.map_or(0.0, |grid| grid[i]),
        ))?;
        equity = checked(post_equity(equity, residual, pnl))?;
        let notional = checked(risk_notional(
            positions[i],
            risk_prices[i],
            multipliers[i],
            steps,
            i,
        ))?;
        gross.add(notional);
        initial.add(notional / leverages[i]);
        maintenance.add(notional * maintenance_ratios[i]);
    }
    let gross = checked(gross.total())?;
    let initial = checked(initial.total())?;
    let maintenance = checked(maintenance.total())?;
    Ok(BoundaryAccountV1 {
        equity,
        initial_margin: initial,
        maintenance_margin: maintenance,
        gross_notional: gross,
        free_initial_margin: checked(equity - initial)?,
    })
}

pub fn first_passage_fraction(
    start: f64,
    end: f64,
    threshold: f64,
    at_or_above: bool,
) -> Result<Option<f64>, String> {
    for (value, name) in [(start, "start"), (end, "end"), (threshold, "threshold")] {
        finite(value, name)?;
        if value <= 0.0 {
            return Err("segment prices and threshold must be positive".to_owned());
        }
    }
    let satisfied = if at_or_above {
        start >= threshold
    } else {
        start <= threshold
    };
    if satisfied {
        return Ok(Some(0.0));
    }
    let reached = if at_or_above {
        end >= threshold
    } else {
        end <= threshold
    };
    if !reached {
        return Ok(None);
    }
    if threshold == end {
        return Ok(Some(1.0));
    }
    // A strict interior touch must not inherit open or close processing
    // when the subtraction or quotient rounds to an endpoint.
    let fraction = checked((threshold - start) / (end - start))?;
    Ok(Some(fraction.clamp(0.0_f64.next_up(), 1.0_f64.next_down())))
}

/// Inventory is constant and both declared price feeds are linear on the
/// remaining segment. Zero also identifies flat insolvency; the account owner
/// distinguishes it from an exposed maintenance-liquidation event.
#[allow(clippy::too_many_arguments)]
pub fn risk_crossing_fraction(
    equity_start: f64,
    positions: &[f64],
    valuation_start: &[f64],
    valuation_end: &[f64],
    risk_start: &[f64],
    risk_end: &[f64],
    multipliers: &[f64],
    maintenance_ratios: &[f64],
) -> Result<Option<f64>, String> {
    risk_crossing_fraction_with_steps(
        equity_start,
        positions,
        valuation_start,
        valuation_end,
        risk_start,
        risk_end,
        multipliers,
        maintenance_ratios,
        None,
    )
}

#[allow(clippy::too_many_arguments)]
pub fn risk_crossing_fraction_with_steps(
    equity_start: f64,
    positions: &[f64],
    valuation_start: &[f64],
    valuation_end: &[f64],
    risk_start: &[f64],
    risk_end: &[f64],
    multipliers: &[f64],
    maintenance_ratios: &[f64],
    steps: Option<&[f64]>,
) -> Result<Option<f64>, String> {
    risk_crossing_with_residual(
        equity_start,
        0.0,
        positions,
        valuation_start,
        valuation_end,
        risk_start,
        risk_end,
        multipliers,
        maintenance_ratios,
        steps,
    )
}

/// Preview the same carried balance as the next mark without posting it.
/// The opening snapshot is already rounded. Its low part participates
/// exactly once when the segment PnL is added.
#[allow(clippy::too_many_arguments)]
pub fn risk_crossing_with_residual(
    equity_start: f64,
    residual: f64,
    positions: &[f64],
    valuation_start: &[f64],
    valuation_end: &[f64],
    risk_start: &[f64],
    risk_end: &[f64],
    multipliers: &[f64],
    maintenance_ratios: &[f64],
    steps: Option<&[f64]>,
) -> Result<Option<f64>, String> {
    let equity_start = finite(equity_start, "equity_start")?;
    let length = quantities(positions)?;
    for (values, name) in [
        (valuation_start, "valuation_start"),
        (valuation_end, "valuation_end"),
        (risk_start, "risk_start"),
        (risk_end, "risk_end"),
        (multipliers, "multipliers"),
    ] {
        vector(values, length, name, false)?;
    }
    vector(maintenance_ratios, length, "maintenance_ratios", true)?;
    if let Some(steps) = steps {
        vector(steps, length, "quantity_steps", true)?;
    }
    let [mut equity_end, mut mm_start, mut mm_end] =
        std::array::from_fn(|_| SimultaneousSum::default());
    equity_end.add(equity_start);
    equity_end.add(finite(residual, "residual")?);
    for i in 0..length {
        let pnl = checked(signed_grid_value(
            positions[i],
            valuation_end[i] - valuation_start[i],
            multipliers[i],
            steps.map_or(0.0, |grid| grid[i]),
        ))?;
        equity_end.add(pnl);
        mm_start.add(
            risk_notional(positions[i], risk_start[i], multipliers[i], steps, i)
                * maintenance_ratios[i],
        );
        mm_end.add(
            risk_notional(positions[i], risk_end[i], multipliers[i], steps, i)
                * maintenance_ratios[i],
        );
    }
    let equity_end = checked(equity_end.total())?;
    let mm_start = checked(mm_start.total())?;
    let mm_end = checked(mm_end.total())?;
    let head_start = checked(equity_start - mm_start)?;
    let head_end = checked(equity_end - mm_end)?;
    if head_start <= 0.0 {
        return Ok(Some(0.0));
    }
    if head_end > 0.0 {
        return Ok(None);
    }
    Ok(Some(checked(head_start / checked(head_start - head_end)?)?))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn segment_end_includes_the_fee_remainder_once() {
        // 72 - 64 equals MM. Half an ULP of 8 rounds to 8, one ULP survives.
        for (tail, breach) in [(0., true), (4., true), (8., false), (-8., true)] {
            let residual = tail * f64::EPSILON;
            let crossing = risk_crossing_with_residual(
                72.,
                residual,
                &[1.],
                &[128.],
                &[64.],
                &[128.],
                &[64.],
                &[1.],
                &[0.125],
                Some(&[1.]),
            )
            .unwrap();
            assert_eq!(crossing.is_some(), breach);
        }
    }

    fn close(actual: f64, expected: f64) {
        assert!((actual - expected).abs() < 1e-10, "{actual} != {expected}");
    }

    #[test]
    fn original_opening_arithmetic_distinguishes_gaps_and_insolvency() {
        for (quantity, price, equity, maintenance, healthy) in [
            (19.0, 100.0, 999.24, 9.5, true),
            (-19.0, 100.0, 999.24, 9.5, true),
            (19.0, 80.0, 619.24, 7.6, true),
            (-19.0, 120.0, 619.24, 11.4, true),
            (19.0, 47.6, 3.64, 4.522, false),
            (-19.0, 151.9, 13.14, 14.4305, false),
            (19.0, 40.0, -140.76, 3.8, false),
            (-19.0, 160.0, -140.76, 15.2, false),
        ] {
            let row = mark_boundary(
                999.24,
                &[quantity],
                &[100.0],
                &[price],
                &[price],
                &[1.0],
                &[2.0],
                &[0.005],
            )
            .unwrap();
            close(row.equity, equity);
            close(row.maintenance_margin, maintenance);
            assert_eq!(row.equity > row.maintenance_margin, healthy);
        }
    }

    #[test]
    fn negative_free_initial_margin_does_not_imply_maintenance_failure() {
        for (quantity, price) in [(19.0, 80.0), (-19.0, 120.0)] {
            let row = mark_boundary(
                999.24,
                &[quantity],
                &[100.0],
                &[price],
                &[price],
                &[1.0],
                &[2.0],
                &[0.005],
            )
            .unwrap();
            assert!(row.free_initial_margin < 0.0);
            assert!(row.equity > row.maintenance_margin);
        }
    }

    #[test]
    fn valuation_and_risk_units_are_distinct() {
        let row = mark_boundary(
            1000.0,
            &[2.0],
            &[100.0],
            &[105.0],
            &[120.0],
            &[10.0],
            &[4.0],
            &[0.02],
        )
        .unwrap();
        assert_eq!(
            row,
            BoundaryAccountV1 {
                equity: 1100.0,
                initial_margin: 600.0,
                maintenance_margin: 48.0,
                gross_notional: 2400.0,
                free_initial_margin: 500.0
            }
        );
    }

    #[test]
    fn multi_symbol_signed_inventory_marks_and_margins() {
        let row = mark_boundary(
            1000.0,
            &[2.0, -3.0],
            &[100.0, 200.0],
            &[110.0, 190.0],
            &[115.0, 195.0],
            &[10.0, 2.0],
            &[5.0, 3.0],
            &[0.01, 0.02],
        )
        .unwrap();
        close(row.equity, 1260.0);
        close(row.gross_notional, 3470.0);
        close(row.initial_margin, 850.0);
        close(row.maintenance_margin, 46.4);
    }

    #[test]
    fn interior_touches_never_share_the_open_or_close_sentinel() {
        for (start, end, threshold, above) in [
            (100.0, 10.0, 10.0_f64.next_up(), false),
            (1.0e-100, 1.0e300, 1.0e-100_f64.next_up(), true),
        ] {
            let at = first_passage_fraction(start, end, threshold, above)
                .unwrap()
                .unwrap();
            assert!(at > 0.0 && at < 1.0);
        }
    }

    #[test]
    fn first_passage_includes_current_point_and_exact_end() {
        for (a, b, t, above, want) in [
            (100.0, 120.0, 110.0, true, Some(0.5)),
            (120.0, 100.0, 110.0, false, Some(0.5)),
            (100.0, 120.0, 100.0, true, Some(0.0)),
            (100.0, 80.0, 100.0, false, Some(0.0)),
            (100.0, 120.0, 120.0, true, Some(1.0)),
            (120.0, 100.0, 100.0, false, Some(1.0)),
            (100.0, 105.0, 110.0, true, None),
            (120.0, 115.0, 110.0, false, None),
            (100.0, 100.0, 100.0, true, Some(0.0)),
            (100.0, 100.0, 110.0, true, None),
        ] {
            assert_eq!(first_passage_fraction(a, b, t, above).unwrap(), want);
        }
    }

    #[test]
    fn a_child_cannot_reuse_a_crossing_from_before_activation() {
        assert_eq!(
            first_passage_fraction(100.0, 120.0, 110.0, true).unwrap(),
            Some(0.5)
        );
        assert_eq!(
            first_passage_fraction(108.0, 95.0, 110.0, true).unwrap(),
            None
        );
    }

    #[test]
    fn long_and_short_first_margin_crossings() {
        let long = risk_crossing_fraction(
            999.24,
            &[19.0],
            &[100.0],
            &[40.0],
            &[100.0],
            &[40.0],
            &[1.0],
            &[0.005],
        )
        .unwrap()
        .unwrap();
        let short = risk_crossing_fraction(
            999.24,
            &[-19.0],
            &[100.0],
            &[160.0],
            &[100.0],
            &[160.0],
            &[1.0],
            &[0.005],
        )
        .unwrap()
        .unwrap();
        close(long, 989.74 / 1134.3);
        close(short, 989.74 / 1145.7);
        assert!(long > 0.0 && long < 1.0 && short > 0.0 && short < 1.0);
    }

    #[test]
    fn initial_risk_ties_and_flat_insolvency_are_not_ignored() {
        for (equity, quantity, price, end, ratio, want) in [
            (10.0, 1.0, 100.0, 90.0, 0.1, Some(0.0)),
            (9.0, 1.0, 100.0, 90.0, 0.1, Some(0.0)),
            (-1.0, 1.0, 100.0, 110.0, 0.1, Some(0.0)),
            (1000.0, 1.0, 100.0, 90.0, 0.1, None),
            (0.0, 0.0, 100.0, 200.0, 0.1, Some(0.0)),
            (1.0, 0.0, 100.0, 200.0, 0.1, None),
        ] {
            assert_eq!(
                risk_crossing_fraction(
                    equity,
                    &[quantity],
                    &[price],
                    &[end],
                    &[price],
                    &[end],
                    &[1.0],
                    &[ratio]
                )
                .unwrap(),
                want
            );
        }
    }

    #[test]
    fn coherent_joint_hedge_does_not_use_independent_extrema() {
        assert_eq!(
            risk_crossing_fraction(
                100.0,
                &[1.0, -1.0],
                &[100.0, 100.0],
                &[160.0, 160.0],
                &[100.0, 100.0],
                &[160.0, 160.0],
                &[1.0, 1.0],
                &[0.01, 0.01]
            )
            .unwrap(),
            None
        );
    }

    #[test]
    fn invalid_units_shapes_and_nonfinite_values_reject() {
        for bad in [0.0, -1.0, f64::NAN, f64::INFINITY] {
            assert!(
                mark_boundary(
                    1000.0,
                    &[1.0],
                    &[100.0],
                    &[100.0],
                    &[bad],
                    &[1.0],
                    &[2.0],
                    &[0.005]
                )
                .is_err()
            );
            assert!(
                mark_boundary(
                    1000.0,
                    &[1.0],
                    &[100.0],
                    &[100.0],
                    &[100.0],
                    &[1.0],
                    &[bad],
                    &[0.005]
                )
                .is_err()
            );
            assert!(first_passage_fraction(100.0, 110.0, bad, true).is_err());
        }
        assert!(mark_boundary(1000.0, &[], &[], &[], &[], &[], &[], &[]).is_err());
        assert!(
            mark_boundary(
                1000.0,
                &[1.0],
                &[100.0],
                &[100.0],
                &[100.0, 100.0],
                &[1.0],
                &[2.0],
                &[0.005]
            )
            .is_err()
        );
        assert!(
            risk_crossing_fraction(
                1000.0,
                &[f64::NAN],
                &[100.0],
                &[110.0],
                &[100.0],
                &[110.0],
                &[1.0],
                &[0.01]
            )
            .is_err()
        );
    }

    #[test]
    fn arithmetic_overflow_is_not_an_infinite_account() {
        assert!(
            mark_boundary(
                1000.0,
                &[1e308],
                &[100.0],
                &[110.0],
                &[110.0],
                &[10.0],
                &[1.0],
                &[0.01]
            )
            .is_err()
        );
        assert!(
            risk_crossing_fraction(
                1000.0,
                &[1e308],
                &[100.0],
                &[110.0],
                &[100.0],
                &[110.0],
                &[10.0],
                &[0.01]
            )
            .is_err()
        );
    }
}
