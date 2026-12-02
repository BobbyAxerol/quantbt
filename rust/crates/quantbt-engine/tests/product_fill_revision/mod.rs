//! Frozen authored native-count controls; not a strategy or matching oracle.
use super::*;

fn corrected(
    id: u64,
    at: i64,
    original: &FinancialOperationV1,
    replacement: F,
) -> FinancialOperationV1 {
    let mut revised = original.clone();
    revised.kind = replacement;
    revised.available_at = at;
    revised.revision = 1;
    operation(
        id,
        at,
        F::Correction {
            target: original.operation_id,
            replacement: Box::new(revised),
        },
    )
}

#[test]
fn baseline_unrelated_fill_revision_after_another_product_settlement() {
    let original = fill(2, 2, HEDGE, 1, "100");
    let correction = corrected(
        20,
        20,
        &original,
        F::PositionFill {
            account: A,
            instrument: HEDGE,
            lots: 1,
            price: dec("90"),
        },
    );
    let mut s = session(
        vec![definition(FinancialProductV1::Linear, QUOTE, "1"); 2],
        opening(1_000 * Q, 0),
        vec![
            fill(1, 1, I, 1, "100"),
            original,
            correction,
            fill(30, 30, HEDGE, -1, "110"),
        ],
        &[100.0, 100.0],
        vec![
            define_future(),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, false),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(19).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_010 * Q);
    eprintln!("ORIGINAL_UNRELATED_PREFIX {:?}", s.account().state());
    assert_eq!(s.advance_through(20), Ok(()));
    assert_eq!(s.carry_state().products.claims[&eid(4)].amount, 10 * Q);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.0);
    assert_eq!(position(&s, I).average_entry, 110.0);
    s.advance_through(30).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_030 * Q);
    assert_eq!(position(&s, HEDGE).lots, 0);
    assert_eq!(position(&s, HEDGE).realized_native_count, 20 * Q);
}

#[test]
fn baseline_managed_entry_revision_before_first_settlement_preserves_trade_basis() {
    let original = fill(1, 1, I, 2, "100");
    let correction = corrected(
        5,
        5,
        &original,
        F::PositionFill {
            account: A,
            instrument: I,
            lots: 1,
            price: dec("90"),
        },
    );
    let mut s = linear(
        vec![
            define_future(),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, false),
        ],
        vec![original, correction],
    );
    s.advance_through(4).unwrap();
    assert_eq!(position(&s, I).lots, 2);
    assert_eq!(balance(&s, QUOTE).available, 1_000 * Q);
    eprintln!("ORIGINAL_MANAGED_PREFIX {:?}", s.account().state());
    assert_eq!(s.advance_through(5), Ok(()));
    assert_eq!(position(&s, I).lots, 1);
    assert_eq!(position(&s, I).average_entry, 90.0);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.0);
    s.advance_through(10).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_020 * Q);
    assert_eq!(position(&s, I).average_entry, 110.0);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.0);
}

#[test]
fn baseline_fee_revision_after_paid_product_preserves_original_claim() {
    let mut fee = operation(2, 2, F::Fee { account: A });
    fee.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 3 * Q,
        source_id: 2,
    });
    let mut replacement = fee.clone();
    replacement.available_at = 20;
    replacement.revision = 1;
    replacement.fees[0].count = Q;
    let correction = operation(
        20,
        20,
        F::Correction {
            target: 2,
            replacement: Box::new(replacement),
        },
    );
    let mut s = linear(
        vec![
            define_future(),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, false),
        ],
        vec![fill(1, 1, I, 1, "100"), fee, correction],
    );
    s.advance_through(19).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_007 * Q);
    eprintln!("ORIGINAL_FEE_PREFIX {:?}", s.account().state());
    assert_eq!(s.advance_through(20), Ok(()));
    assert_eq!(balance(&s, QUOTE).available, 1_009 * Q);
    let claim = &s.carry_state().products.claims[&eid(4)];
    assert_eq!((claim.amount, claim.remaining), (10 * Q, 0));
}

#[test]
fn deferred_managed_fee_only_revision_with_partial_claim() {
    let mut original = fill(1, 1, I, 1, "100");
    original.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 3 * Q,
        source_id: 1,
    });
    let mut replacement = original.clone();
    replacement.available_at = 15;
    replacement.revision = 1;
    replacement.fees[0].count = Q;
    let correction = operation(
        15,
        15,
        F::Correction {
            target: 1,
            replacement: Box::new(replacement),
        },
    );
    let mut s = linear(
        vec![
            define_future(),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, true),
            payment(5, 12, 4, 4 * Q),
            payment(6, 20, 4, 6 * Q),
        ],
        vec![original, correction],
    );
    s.advance_through(14).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_001 * Q);
    assert_eq!(s.carry_state().products.claims[&eid(4)].remaining, 6 * Q);
    eprintln!(
        "ORIGINAL_PARTIAL_CLAIM_FEE_PREFIX {:?}",
        s.account().state()
    );
    assert_eq!(s.advance_through(15), Ok(()));
    assert_eq!(balance(&s, QUOTE).available, 1_003 * Q);
    assert_eq!(s.carry_state().products.claims[&eid(4)].remaining, 6 * Q);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.0);
    assert_eq!(position(&s, I).average_entry, 110.0);
    s.advance_through(20).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_009 * Q);
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}

#[test]
fn latest_effective_fill_kind_guards_fee_only_revision() {
    let mut original = fill(1, 1, I, 2, "100");
    original.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 3 * Q,
        source_id: 1,
    });
    let mut first = original.clone();
    first.available_at = 5;
    first.revision = 1;
    first.fees[0].count = 2 * Q;
    first.kind = F::PositionFill {
        account: A,
        instrument: I,
        lots: 1,
        price: dec("90"),
    };
    let mut second = first.clone();
    second.available_at = 15;
    second.revision = 2;
    second.fees[0].count = Q;
    let mut s = linear(
        vec![
            define_future(),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, false),
        ],
        vec![
            original,
            operation(
                5,
                5,
                F::Correction {
                    target: 1,
                    replacement: Box::new(first),
                },
            ),
            operation(
                15,
                15,
                F::Correction {
                    target: 1,
                    replacement: Box::new(second),
                },
            ),
        ],
    );
    s.advance_through(14).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_018 * Q);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.0);
    s.advance_through(15).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_019 * Q);
    assert_eq!(position(&s, I).average_entry, 110.0);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.0);
    assert_eq!(s.carry_state().products.claims[&eid(4)].amount, 20 * Q);
}

#[test]
fn managed_price_or_quantity_revision_after_settlement_refuses_without_mutation() {
    for (lots, price) in [(1, "100"), (2, "90")] {
        let original = fill(1, 1, I, 2, "100");
        let correction = corrected(
            20,
            20,
            &original,
            F::PositionFill {
                account: A,
                instrument: I,
                lots,
                price: dec(price),
            },
        );
        let mut s = linear(
            vec![
                define_future(),
                fixing(3, 10, 10, "110", false),
                variation(4, 10, 10, 3, true),
            ],
            vec![original, correction],
        );
        s.advance_through(19).unwrap();
        let before = s.account().state().clone();
        let claims = s.carry_state().products.claims.clone();
        assert_eq!(
            s.advance_through(20),
            Err(FinancialErrorV1::UnsupportedCorrection)
        );
        assert_eq!(s.account().state(), &before);
        assert_eq!(s.carry_state().products.claims, claims);
        assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.0);
    }
}

#[test]
fn scheduled_settlement_at_same_clock_precedes_financial_correction() {
    let original = fill(1, 1, I, 2, "100");
    let correction = corrected(
        10,
        10,
        &original,
        F::PositionFill {
            account: A,
            instrument: I,
            lots: 1,
            price: dec("90"),
        },
    );
    let mut s = linear(
        vec![
            define_future(),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, true),
        ],
        vec![original, correction],
    );
    assert_eq!(
        s.advance_through(10),
        Err(FinancialErrorV1::UnsupportedCorrection)
    );
    assert_eq!(balance(&s, QUOTE).receivable, 20 * Q);
    assert_eq!(position(&s, I).lots, 2);
    assert_eq!(position(&s, I).average_entry, 110.0);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.0);
}

#[test]
fn direct_native_settlement_cannot_bypass_the_managed_revision_guard() {
    let original = fill(1, 1, I, 2, "100");
    let settlement = operation(
        3,
        3,
        F::PositionSettlement {
            account: A,
            instrument: I,
            price: dec("110"),
            payout: ResourceAmountV1 {
                currency: QUOTE,
                count: 20 * Q,
            },
            close: false,
            pending: false,
        },
    );
    let correction = corrected(
        5,
        5,
        &original,
        F::PositionFill {
            account: A,
            instrument: I,
            lots: 1,
            price: dec("90"),
        },
    );
    let mut s = linear(
        vec![define_future()],
        vec![original, settlement, correction],
    );
    s.advance_through(4).unwrap();
    let before = s.account().state().clone();
    assert!(s.carry_state().products.claims.is_empty());
    assert_eq!(
        s.advance_through(5),
        Err(FinancialErrorV1::UnsupportedCorrection)
    );
    assert_eq!(s.account().state(), &before);
}

#[test]
fn bust_preserves_paid_funding_and_fee_without_a_new_fill() {
    let mut original = fill(1, 1, I, 1, "100");
    original.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 2 * Q,
        source_id: 1,
    });
    let mut replacement = original.clone();
    replacement.available_at = 5;
    replacement.revision = 1;
    replacement.fees[0].count = Q;
    replacement.kind = F::PositionFill {
        account: A,
        instrument: I,
        lots: 0,
        price: dec("100"),
    };
    let mut s = linear(
        vec![
            define_future(),
            event(
                2,
                2,
                C::FundingEntitlement {
                    account: A,
                    instrument: I,
                    requested_lots: 99,
                    reference: dec("100"),
                },
            ),
            event(
                3,
                3,
                C::FundingPayment {
                    entitlement: eid(2),
                    rate: dec("0.1"),
                },
            ),
            fixing(4, 10, 10, "110", false),
            variation(5, 10, 10, 4, false),
        ],
        vec![
            original,
            operation(
                5,
                5,
                F::Correction {
                    target: 1,
                    replacement: Box::new(replacement),
                },
            ),
        ],
    );
    s.advance_through(10).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 989 * Q);
    assert_eq!(position(&s, I).lots, 0);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 0.0);
    assert_eq!(s.carry_state().entitlements[&eid(2)].lots, 1);
    assert_eq!(s.carry_state().funding_payments[&eid(3)].amount, -10 * Q);
    assert_eq!(s.carry_state().products.claims[&eid(5)].amount, 0);
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}

#[test]
fn revision_reopening_inventory_binds_the_actual_new_basis() {
    let original = fill(1, 1, I, 2, "100");
    let correction = corrected(
        5,
        5,
        &original,
        F::PositionFill {
            account: A,
            instrument: I,
            lots: 3,
            price: dec("90"),
        },
    );
    let mut s = linear(
        vec![
            define_future(),
            fixing(3, 10, 10, "100", false),
            variation(4, 10, 10, 3, false),
        ],
        vec![original, fill(3, 3, I, -2, "110"), correction],
    );
    s.advance_through(4).unwrap();
    assert_eq!(position(&s, I).lots, 0);
    s.advance_through(5).unwrap();
    assert_eq!(
        (position(&s, I).lots, position(&s, I).average_entry),
        (1, 90.0)
    );
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.0);
    assert_eq!(balance(&s, QUOTE).available, 1_040 * Q);
    s.advance_through(10).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1_050 * Q);
    assert_eq!(s.carry_state().products.claims[&eid(4)].amount, 10 * Q);
}

#[test]
fn corrected_quantity_preserves_sealed_funding_and_changes_later_rights() {
    let mut original = fill(1, 1, I, 2, "100");
    original.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 3 * Q,
        source_id: 1,
    });
    let mut replacement = original.clone();
    replacement.available_at = 10;
    replacement.revision = 1;
    replacement.fees[0].count = Q;
    replacement.kind = F::PositionFill {
        account: A,
        instrument: I,
        lots: 1,
        price: dec("90"),
    };
    let mut s = linear(
        vec![
            define_future(),
            event(
                2,
                5,
                C::FundingEntitlement {
                    account: A,
                    instrument: I,
                    requested_lots: 99,
                    reference: dec("100"),
                },
            ),
            event(
                3,
                6,
                C::FundingPayment {
                    entitlement: eid(2),
                    rate: dec("0.1"),
                },
            ),
            event(
                4,
                11,
                C::FundingEntitlement {
                    account: A,
                    instrument: I,
                    requested_lots: 99,
                    reference: dec("100"),
                },
            ),
            event(
                5,
                12,
                C::FundingPayment {
                    entitlement: eid(4),
                    rate: dec("0.1"),
                },
            ),
            fixing(6, 15, 15, "110", false),
            variation(7, 15, 15, 6, false),
            fixing(8, 100, 100, "105", true),
            product(
                9,
                100,
                100,
                P::Expiry {
                    account: A,
                    instrument: I,
                    fixing: eid(8),
                    pending: true,
                },
            ),
            payment(10, 105, 9, 5 * Q),
        ],
        vec![
            original,
            operation(
                10,
                10,
                F::Correction {
                    target: 1,
                    replacement: Box::new(replacement),
                },
            ),
        ],
    );
    s.advance_through(12).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 969 * Q);
    assert_eq!(s.carry_state().entitlements[&eid(2)].lots, 2);
    assert_eq!(s.carry_state().entitlements[&eid(4)].lots, 1);
    assert_eq!(s.carry_state().funding_payments[&eid(3)].amount, -20 * Q);
    assert_eq!(s.carry_state().funding_payments[&eid(5)].amount, -10 * Q);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.0);
    s.advance_through(105).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 984 * Q);
    assert_eq!(
        (balance(&s, QUOTE).receivable, balance(&s, QUOTE).payable),
        (0, 0)
    );
    assert_eq!(position(&s, I).lots, 0);
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}

#[test]
fn inverse_harmonic_revision_reuses_actual_account_basis_and_native_rounding() {
    let original = fill(1, 1, I, 2, "100");
    let correction = corrected(
        5,
        5,
        &original,
        F::PositionFill {
            account: A,
            instrument: I,
            lots: 1,
            price: dec("50"),
        },
    );
    let mut s = session(
        vec![definition(FinancialProductV1::Inverse, BASE, "100")],
        opening(0, U),
        vec![original, fill(2, 2, I, 1, "100"), correction],
        &[100.0],
        vec![
            product(
                1,
                0,
                0,
                P::Define(profile(ProductKindV1::InverseFuture, BASE)),
            ),
            fixing(3, 10, 10, "100", false),
            variation(4, 10, 10, 3, false),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(5).unwrap();
    let actual_basis = position(&s, I).average_entry;
    near(actual_basis, 200.0 / 3.0, 1e-12);
    assert_eq!(
        s.carry_state().products.trade_basis[&(A, I)].to_bits(),
        actual_basis.to_bits()
    );
    s.advance_through(10).unwrap();
    assert_eq!(balance(&s, BASE).available, 2 * U);
    assert_eq!(s.carry_state().products.claims[&eid(4)].amount, U);
    assert_eq!(position(&s, I).average_entry, 100.0);
    assert_eq!(
        s.carry_state().products.trade_basis[&(A, I)].to_bits(),
        actual_basis.to_bits()
    );
}

#[test]
fn european_premium_and_futures_style_revisions_do_not_double_charge_premium() {
    // Independent native-count expectations. Inverse1/6 rounds half-even to
    //166666666667 at the declared1e-12 quantum; no tolerance is widened.
    for (kind, product_kind, currency, old_price, new_price, wallet, prefix, payout, terminal) in [
        (
            ProductKindV1::PremiumCall,
            FinancialProductV1::Premium,
            QUOTE,
            "10",
            "8",
            1_000 * Q,
            992 * Q,
            20 * Q,
            1_012 * Q,
        ),
        (
            ProductKindV1::FuturesCall,
            FinancialProductV1::Linear,
            QUOTE,
            "10",
            "8",
            1_000 * Q,
            1_000 * Q,
            12 * Q,
            1_012 * Q,
        ),
        (
            ProductKindV1::InverseCall,
            FinancialProductV1::Premium,
            BASE,
            "0.01",
            "0.008",
            U,
            992_000_000_000,
            166_666_666_667,
            1_158_666_666_667,
        ),
        (
            ProductKindV1::InverseFuturesCall,
            FinancialProductV1::Linear,
            BASE,
            "0.01",
            "0.008",
            U,
            U,
            158_666_666_667,
            1_158_666_666_667,
        ),
    ] {
        let original = fill(1, 1, I, 2, old_price);
        let correction = corrected(
            5,
            5,
            &original,
            F::PositionFill {
                account: A,
                instrument: I,
                lots: 1,
                price: dec(new_price),
            },
        );
        let opening_state = if currency == QUOTE {
            opening(wallet, 0)
        } else {
            opening(0, wallet)
        };
        let mut s = session(
            vec![definition(product_kind, currency, "1")],
            opening_state,
            vec![original, correction],
            &[if currency == QUOTE { 10.0 } else { 0.01 }],
            vec![
                product(1, 0, 0, P::Define(profile(kind, currency))),
                fixing(3, 20, 20, "120", true),
                product(
                    4,
                    20,
                    20,
                    P::Expiry {
                        account: A,
                        instrument: I,
                        fixing: eid(3),
                        pending: true,
                    },
                ),
                payment(5, 25, 4, payout),
            ],
            FinancialRetentionV1::Audit,
        );
        s.advance_through(5).unwrap();
        assert_eq!(balance(&s, currency).available, prefix, "{kind:?}");
        assert_eq!(
            s.carry_state().products.trade_basis[&(A, I)],
            decimal_float_for_test(new_price)
        );
        s.advance_through(20).unwrap();
        assert_eq!(balance(&s, currency).receivable, payout, "{kind:?}");
        assert_eq!(s.carry_state().products.claims[&eid(4)].amount, payout);
        assert_eq!(position(&s, I).lots, 0);
        s.advance_through(25).unwrap();
        assert_eq!(balance(&s, currency).available, terminal, "{kind:?}");
        assert_eq!(balance(&s, currency).receivable, 0);
        assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
    }
}
fn decimal_float_for_test(value: &str) -> f64 {
    value.parse().unwrap()
}
