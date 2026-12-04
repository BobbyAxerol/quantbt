use quantbt_domain::quantity_contract::{DecimalQuantumV1, ExactDecimalV1};

fn value(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}
fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(self::value(value)).unwrap()
}

#[test]
fn exact_posting_lattice_uses_reduced_rational_denominator() {
    assert_eq!(
        quantum("0.01")
            .product_count_step(&[value("1"), value("0.015")])
            .unwrap(),
        2
    );
    assert_eq!(
        quantum("0.01")
            .product_count_step(&[value("0.01"), value("0.37")])
            .unwrap(),
        100
    );
    assert_eq!(
        quantum("1")
            .product_count_step(&[value("0.2"), value("0.3")])
            .unwrap(),
        50
    );
    assert_eq!(
        quantum("0.01")
            .product_count_step(&[value("-1"), value("0.015")])
            .unwrap(),
        2
    );
}

#[test]
fn zero_and_exact_integer_products_need_no_extra_lot_multiple() {
    assert_eq!(
        quantum("0.01")
            .product_count_step(&[value("0"), value("100")])
            .unwrap(),
        1
    );
    assert_eq!(
        quantum("0.01")
            .product_count_step(&[value("0.01"), value("100")])
            .unwrap(),
        1
    );
    assert_eq!(
        quantum("0.01")
            .product_count_step(&[value("1000000000000000000"), value("0.000000000000000001")])
            .unwrap(),
        1
    );
}

#[test]
fn unsupported_or_overflowing_lattices_error_instead_of_float_fallback() {
    assert!(quantum("0.01").product_count_step(&[]).is_err());
    assert!(
        quantum("0.01")
            .product_count_step(&[value("1"); 9])
            .is_err()
    );
    assert!(
        quantum("1")
            .product_count_step(&[value("0.000000000000000001"); 3])
            .is_err()
    );
}
