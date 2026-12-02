//! Capacity helper only: no financial account or matching session.
use super::*;

#[test]
fn capacity_below_a_whole_lot_cannot_grant_the_lot() {
    let cap = 0.9999999999999;
    let mut state = NativeOwnedExecutionV1::new(
        vec![1.0],
        vec![0.0],
        vec![1.0],
        1,
        Some(vec![cap]),
        true,
        100,
    )
    .unwrap();
    state.begin_bar(0).unwrap();
    let actual = state.available(0);
    println!("ORIGINAL_CAPACITY_HELPER cap={cap:?}, step=1, actual={actual:?}, independent=0");
    assert_eq!(actual, 0.0);
}

#[test]
fn capacity_decimal_grid_and_subnormal_boundaries() {
    for (cap, step, want) in [
        (0.09999999999999, 0.1, 0.0),
        (0.3, 0.1, 3.0 * 0.1),
        (0.7, 0.1, 7.0 * 0.1),
        (1.99, 1.0, 1.0),
        (0.0, 1.0, 0.0),
        (3e-9, 1e-9, 3.0 * 1e-9),
        (1.999999999e-9, 1e-9, 1e-9),
        (3e-323, 5e-323, 0.0),
        (1e-323, 5e-324, 1e-323),
        (f64::from_bits(1.0f64.to_bits() - 1), 1.0, 1.0),
        (9_007_199_254_740_991.0, 1.0, 9_007_199_254_740_991.0),
    ] {
        assert_eq!(
            capacity_quantity_floor_v2(cap, step).unwrap(),
            want,
            "cap={cap:?}, step={step:?}"
        );
    }
    for cap in [0.0, 1e-300, 0.3, 1.0, 1e300] {
        assert_eq!(capacity_quantity_floor_v2(cap, 0.0).unwrap(), cap);
    }
}

#[test]
fn capacity_unrepresentable_grid_refuses_at_configuration() {
    for (cap, step) in [
        (1.0, 1e-300),
        (1e308, 1e-308),
        (9_007_199_254_740_992.0, 1.0),
    ] {
        assert!(capacity_quantity_floor_v2(cap, step).is_err());
        assert!(
            NativeOwnedExecutionV1::new(
                vec![step],
                vec![0.0],
                vec![1.0],
                1,
                Some(vec![cap]),
                true,
                100
            )
            .is_err()
        );
    }
}

#[test]
fn capacity_preview_does_not_consume_or_permit_an_excess_lot() {
    let mut state = NativeOwnedExecutionV1::new(
        vec![1.0],
        vec![0.0],
        vec![1.0],
        1,
        Some(vec![0.9999999999999]),
        true,
        100,
    )
    .unwrap();
    state.begin_bar(0).unwrap();
    assert!(state.validate_capacity_commit_v2(0, 1.0).is_err());
    assert_eq!(state.capacity_totals(), &[0.0]);
    let mut grid = NativeOwnedExecutionV1::new(
        vec![0.1],
        vec![0.0],
        vec![1.0],
        1,
        Some(vec![0.3]),
        true,
        100,
    )
    .unwrap();
    grid.begin_bar(0).unwrap();
    grid.commit_capacity(0, 0.1).unwrap();
    grid.commit_capacity(0, 0.2).unwrap();
    assert_eq!(grid.available(0), 0.0);
    assert_eq!(grid.capacity_totals(), &[3.0 * 0.1]);
}
