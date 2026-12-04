use super::*;

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}

fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(decimal(value)).unwrap()
}

#[test]
fn remaining_preserves_signed_fills_and_working_commitments() {
    assert_eq!(signed_remaining(-3, -1, -1).unwrap(), -1);
    assert_eq!(signed_remaining(-3, -1, 1).unwrap(), -3);
    assert_eq!(signed_remaining(3, 1, 1).unwrap(), 1);
    assert_eq!(signed_remaining(3, 5, 0).unwrap(), -2);
    assert_eq!(signed_remaining(0, 0, 0).unwrap(), 0);
}

#[test]
fn remaining_allows_wide_intermediate_cancellation_but_rejects_wide_results() {
    assert_eq!(signed_remaining(i64::MAX, -1, 1).unwrap(), i64::MAX);
    assert_eq!(signed_remaining(i64::MIN, 1, -1).unwrap(), i64::MIN);
    assert_eq!(signed_remaining(i64::MIN, i64::MIN, 0).unwrap(), 0);
    assert_eq!(
        signed_remaining(i64::MAX, i64::MIN, i64::MIN),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(
        signed_remaining(i64::MIN, i64::MAX, i64::MAX),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn floor_lots_keeps_the_base_fee_residual_explicit() {
    let lots = floor_signed_lots(-1.998, 0.01, 1_000).unwrap();
    assert_eq!(lots, -199);
    let residual = 1.998 + lots as f64 * 0.01;
    assert!((residual - 0.008).abs() < 1e-12);
    assert!(residual > 0.0);
    assert_eq!(floor_signed_lots(50.4, 1.0, 100).unwrap(), 50);
}

#[test]
fn floor_lots_handles_both_exposure_signs_and_capacity() {
    for (needed, per_lot, expected) in [
        (1.0, 0.25, 4),
        (-1.0, 0.25, -4),
        (1.0, -0.25, -4),
        (-1.0, -0.25, 4),
        (0.125, 0.25, 0),
        (-0.125, 0.25, 0),
        (0.0, 0.25, 0),
        (-0.0, 0.25, 0),
    ] {
        assert_eq!(floor_signed_lots(needed, per_lot, 100).unwrap(), expected);
    }
    assert_eq!(floor_signed_lots(1.0, 0.25, 3).unwrap(), 3);
    assert_eq!(floor_signed_lots(-1.0, 0.25, 3).unwrap(), -3);
    assert_eq!(floor_signed_lots(1.0, 0.25, 0).unwrap(), 0);
}

#[test]
fn floor_lots_does_not_widen_a_value_just_below_a_lot() {
    let below_three = f64::from_bits(3.0_f64.to_bits() - 1);
    assert_eq!(floor_signed_lots(below_three, 1.0, 10).unwrap(), 2);
    assert_eq!(floor_signed_lots(-below_three, 1.0, 10).unwrap(), -2);
    assert_eq!(floor_signed_lots(3.0, 1.0, 10).unwrap(), 3);
    assert_eq!(
        floor_signed_lots(f64::MIN_POSITIVE, f64::MAX, 10).unwrap(),
        0
    );
}

#[test]
fn floor_lots_caps_with_integer_precision_at_i64_boundaries() {
    let above_exact_float_integer = (1_i64 << 53) + 1;
    assert_eq!(
        floor_signed_lots(f64::MAX, 1.0, above_exact_float_integer).unwrap(),
        above_exact_float_integer
    );
    assert_eq!(
        floor_signed_lots(f64::MAX, 1.0, i64::MAX).unwrap(),
        i64::MAX
    );
    assert_eq!(
        floor_signed_lots(-f64::MAX, 1.0, i64::MAX).unwrap(),
        -i64::MAX
    );
    let below_i64_boundary = f64::from_bits((i64::MAX as f64).to_bits() - 1);
    assert_eq!(
        floor_signed_lots(below_i64_boundary, 1.0, i64::MAX).unwrap(),
        i64::MAX - 1_023
    );
}

#[test]
fn floor_lots_rejects_invalid_or_nonfinite_inputs_and_ratio_overflow() {
    for invalid in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert!(matches!(
            floor_signed_lots(invalid, 1.0, 1),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
        assert!(matches!(
            floor_signed_lots(1.0, invalid, 1),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
    }
    for zero in [0.0, -0.0] {
        assert!(matches!(
            floor_signed_lots(1.0, zero, 1),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
    }
    assert!(matches!(
        floor_signed_lots(1.0, 1.0, -1),
        Err(FinancialErrorV1::InvalidInput(_))
    ));
    assert_eq!(
        floor_signed_lots(f64::MAX, f64::MIN_POSITIVE, 1),
        Err(FinancialErrorV1::Overflow)
    );
}

#[test]
fn resource_lots_floors_exact_native_counts_on_the_declared_multiple() {
    let currency = quantum("0.001");
    let quantity = quantum("0.01");
    assert_eq!(resource_lots(1_998, currency, quantity, 1).unwrap(), 199);
    assert_eq!(resource_lots(1_998, currency, quantity, 3).unwrap(), 198);
    assert_eq!(resource_lots(9, currency, quantity, 1).unwrap(), 0);
    assert_eq!(
        resource_lots(29, quantum("0.01"), quantum("0.01"), 1).unwrap(),
        29
    );
    assert_eq!(
        resource_lots(1, quantum("0.3"), quantum("0.1"), 1).unwrap(),
        3
    );
    assert_eq!(resource_lots(0, currency, quantity, 1).unwrap(), 0);
    assert_eq!(resource_lots(0, currency, quantity, i64::MAX).unwrap(), 0);
}

#[test]
fn resource_lots_aligns_before_narrowing_and_preserves_large_counts() {
    assert_eq!(
        resource_lots(i64::MAX, quantum("1.5"), quantum("1"), i64::MAX).unwrap(),
        i64::MAX
    );
    assert_eq!(
        resource_lots(i64::MAX, quantum("1e-18"), quantum("1e-18"), 10).unwrap(),
        9_223_372_036_854_775_800
    );
    assert_eq!(
        resource_lots(i64::MAX, quantum("1"), quantum("0.1"), 1),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(
        resource_lots(i64::MAX, quantum("2"), quantum("1"), i64::MAX / 2 + 1),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(
        resource_lots(1, quantum("1.5"), quantum("1"), i64::MAX).unwrap(),
        0
    );
}

#[test]
fn resource_lots_rejects_negative_counts_and_nonpositive_multiples() {
    assert!(matches!(
        resource_lots(-1, quantum("1"), quantum("1"), 1),
        Err(FinancialErrorV1::InvalidInput(_))
    ));
    for multiple in [0, -1, i64::MIN] {
        assert!(matches!(
            resource_lots(0, quantum("1"), quantum("1"), multiple),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
    }
}

#[test]
fn common_units_uses_one_shared_lattice_not_independent_rounding() {
    let steps = [decimal("0.06"), decimal("0.10")];
    let ratios = [decimal("1"), decimal("1")];
    let units = common_units(&steps, &ratios, decimal("0.50")).unwrap();
    assert_eq!(units, decimal("0.30"));
    assert_eq!(
        quantum("0.06").count(units, RoundingMode::Exact).unwrap(),
        5
    );
    assert_eq!(
        quantum("0.10").count(units, RoundingMode::Exact).unwrap(),
        3
    );
    assert_eq!(
        common_units(&steps, &ratios, decimal("0.29")).unwrap(),
        decimal("0")
    );
    assert_eq!(
        common_units(&steps, &ratios, decimal("0.30")).unwrap(),
        decimal("0.30")
    );
    assert_eq!(
        common_units(&steps, &ratios, decimal("0")).unwrap(),
        decimal("0")
    );
}

#[test]
fn common_units_preserves_ratio_units_and_decimal_boundary_capacity() {
    let steps = [decimal("0.06"), decimal("0.10")];
    assert_eq!(
        common_units(&steps, &[decimal("0.6"), decimal("1")], decimal("0.50")).unwrap(),
        decimal("0.50")
    );
    assert_eq!(
        common_units(&steps, &[decimal("2"), decimal("3")], decimal("0.50")).unwrap(),
        decimal("0.30")
    );
    assert_eq!(
        common_units(&[decimal("1e-18")], &[decimal("1")], decimal("9e-18")).unwrap(),
        decimal("9e-18")
    );
}

#[test]
fn common_units_rejects_invalid_lattices_and_negative_capacity() {
    assert!(common_units(&[], &[], decimal("1")).is_err());
    assert!(common_units(&[decimal("1")], &[], decimal("1")).is_err());
    for invalid in [decimal("0"), decimal("-0.1")] {
        assert!(common_units(&[invalid], &[decimal("1")], decimal("1")).is_err());
        assert!(common_units(&[decimal("1")], &[invalid], decimal("1")).is_err());
    }
    assert!(matches!(
        common_units(&[decimal("1")], &[decimal("1")], decimal("-1")),
        Err(FinancialErrorV1::InvalidInput(_))
    ));
    assert!(matches!(
        common_units(&[decimal("1")], &[decimal("3")], decimal("1")),
        Err(FinancialErrorV1::NumericContract("NUMERIC_PRECISION", _))
    ));
}

#[test]
fn common_units_propagates_shared_checked_overflow() {
    assert_eq!(
        common_units(
            &[decimal("1")],
            &[decimal("1")],
            decimal("9223372036854775808"),
        ),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(
        common_units(
            &[ExactDecimalV1::new(i128::MAX, 0).unwrap(), decimal("2")],
            &[decimal("1"), decimal("1")],
            decimal("1"),
        ),
        Err(FinancialErrorV1::Overflow)
    );
}
