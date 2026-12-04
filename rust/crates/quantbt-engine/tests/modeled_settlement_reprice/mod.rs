//! Hand-count controls for one correction + dependent claims, never matching.
use super::*;

fn authorized(
    id: u64,
    at: i64,
    original: &FinancialOperationV1,
    lots: i64,
    value: &str,
    seq: u64,
    revision: u32,
) -> (FinancialOperationV1, CarryEventV1) {
    let mut replacement = original.clone();
    replacement.available_at = at;
    replacement.revision = revision;
    replacement.kind = F::PositionFill {
        account: A,
        instrument: I,
        lots,
        price: dec(value),
    };
    let mut op = operation(
        id,
        at,
        F::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
    );
    op.causation_id = Some(eid(seq));
    (
        op,
        product(
            seq,
            at,
            at,
            P::AuthorizeFillRestatementV3 {
                correction_operation_id: id,
            },
        ),
    )
}
fn varied(
    original: FinancialOperationV1,
    correction: FinancialOperationV1,
    mut extra: Vec<CarryEventV1>,
    retention: FinancialRetentionV1,
) -> CarrySessionV1 {
    let mut events = vec![
        define_future(),
        fixing(2, 10, 10, "110", false),
        variation(3, 10, 10, 2, true),
        payment(4, 12, 3, 15 * Q),
    ];
    events.append(&mut extra);
    session(
        vec![definition(FinancialProductV1::Linear, QUOTE, "1")],
        opening(1000 * Q, 0),
        vec![original, correction],
        &[110.],
        events,
        retention,
    )
}
fn audit_check(s: &CarrySessionV1, at: i64) {
    s.account()
        .capture_audit_snapshot(
            at,
            FinancialAuditBudgetV1::new(256, 2048, 2048, 8192).unwrap(),
        )
        .unwrap();
    s.account()
        .capture_revised_audit_snapshot_v1(
            at,
            FinancialAuditBudgetV1::new(256, 2048, 2048, 8192).unwrap(),
        )
        .unwrap();
}

#[test]
fn revised_quantity_price_bust_and_sign_preserve_paid_cash_then_settle_exact_compensation() {
    for (lots, value, total, remaining, basis) in [
        (1, "100", 10 * Q, -5 * Q, 100.),
        (2, "90", 40 * Q, 25 * Q, 90.),
        (0, "100", 0, -15 * Q, 0.),
        (-1, "100", -10 * Q, -25 * Q, 100.),
    ] {
        for retention in [
            FinancialRetentionV1::Score,
            FinancialRetentionV1::Compact,
            FinancialRetentionV1::Audit,
        ] {
            let old = fill(1, 1, I, 2, "100");
            let (correction, auth) = authorized(50, 20, &old, lots, value, 5, 1);
            let mut s = varied(
                old,
                correction,
                vec![auth, payment(6, 25, 3, remaining.abs())],
                retention,
            );
            s.advance_through(19).unwrap();
            assert_eq!(balance(&s, QUOTE).available, 1015 * Q);
            s.advance_through(20).unwrap();
            let b = balance(&s, QUOTE);
            assert_eq!(
                (b.available, b.receivable, b.payable),
                (1015 * Q, remaining.max(0), (-remaining).max(0))
            );
            let c = &s.carry_state().products.claims[&eid(3)];
            assert_eq!((c.amount, c.remaining, c.revision), (total, remaining, 1));
            assert_eq!(
                (
                    position(&s, I).lots,
                    position(&s, I).average_entry,
                    position(&s, I).realized_native_count
                ),
                (lots, if lots == 0 { 0. } else { 110. }, total)
            );
            assert_eq!(s.carry_state().products.trade_basis[&(A, I)], basis);
            s.advance_through(25).unwrap();
            assert_eq!(balance(&s, QUOTE).available, 1000 * Q + total);
            assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
            if retention == FinancialRetentionV1::Audit {
                audit_check(&s, 25);
            }
        }
    }
}

#[test]
fn expired_position_remains_closed_after_revision_and_bust() {
    for (lots, value, total, remaining) in [
        (1, "100", 10 * Q, -5 * Q),
        (2, "90", 40 * Q, 25 * Q),
        (0, "100", 0, -15 * Q),
    ] {
        let old = fill(1, 1, I, 2, "100");
        let (correction, auth) = authorized(50, 110, &old, lots, value, 5, 1);
        let mut s = linear(
            vec![
                define_future(),
                fixing(2, 100, 100, "110", true),
                product(
                    3,
                    100,
                    100,
                    P::Expiry {
                        account: A,
                        instrument: I,
                        fixing: eid(2),
                        pending: true,
                    },
                ),
                payment(4, 105, 3, 15 * Q),
                auth,
                payment(6, 115, 3, remaining.abs()),
            ],
            vec![old, correction],
        );
        s.advance_through(110).unwrap();
        assert_eq!(position(&s, I).lots, 0);
        assert!(s.carry_state().products.closed.contains(&(A, I)));
        assert_eq!(s.carry_state().products.claims[&eid(3)].amount, total);
        s.advance_through(115).unwrap();
        assert_eq!(balance(&s, QUOTE).available, 1000 * Q + total);
        audit_check(&s, 115);
    }
}

#[test]
fn repeated_model_revisions_retain_payments_and_causal_prefix_ids() {
    let old = fill(1, 1, I, 2, "100");
    let (first, a) = authorized(50, 20, &old, 1, "100", 5, 1);
    let (second, b) = authorized(51, 30, &old, 3, "90", 7, 2);
    let mut events = vec![
        define_future(),
        fixing(2, 10, 10, "110", false),
        variation(3, 10, 10, 2, true),
        payment(4, 12, 3, 15 * Q),
        a,
        payment(6, 25, 3, 5 * Q),
        b,
        payment(8, 35, 3, 50 * Q),
    ];
    let mut s = linear(events.clone(), vec![old.clone(), first, second]);
    s.advance_through(20).unwrap();
    assert_eq!(s.carry_state().products.claims[&eid(3)].amount, 10 * Q);
    s.advance_through(30).unwrap();
    assert_eq!(s.carry_state().products.claims[&eid(3)].remaining, 50 * Q);
    s.advance_through(35).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1060 * Q);
    audit_check(&s, 35);
    // A fresh owner can consume its existing checkpoint; never re-run a public account.
    events.clear();
}

#[test]
fn supplied_total_authority_is_retained_while_native_basis_and_fees_are_corrected() {
    let mut old = fill(1, 1, I, 2, "100");
    old.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 2 * Q,
        source_id: 1,
    });
    let (mut op, auth) = authorized(50, 30, &old, 1, "90", 6, 1);
    if let F::Correction { replacement, .. } = &mut op.kind {
        replacement.fees[0].count = Q;
    }
    let mut supplied = product(
        5,
        20,
        20,
        P::ClaimRevisionV2 {
            settlement: eid(3),
            revised_total: 30 * Q,
        },
    );
    supplied.revision = 1;
    let mut s = varied(
        old,
        op,
        vec![supplied, auth, payment(7, 35, 3, 15 * Q)],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(30).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1014 * Q);
    assert_eq!(
        (
            s.carry_state().products.claims[&eid(3)].amount,
            s.carry_state().products.claims[&eid(3)].remaining
        ),
        (30 * Q, 15 * Q)
    );
    assert_eq!(
        (position(&s, I).lots, position(&s, I).realized_native_count),
        (1, 30 * Q)
    );
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.);
    s.advance_through(35).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1029 * Q);
    audit_check(&s, 35);
}

#[test]
fn multiple_variations_reprice_at_original_fixings_and_keep_claim_payments_separate() {
    let old = fill(1, 1, I, 2, "100");
    let (op, auth) = authorized(50, 30, &old, 3, "90", 7, 1);
    let mut s = varied(
        old,
        op,
        vec![
            fixing(5, 15, 15, "115", false),
            variation(6, 15, 15, 5, true),
            auth,
            payment(8, 35, 3, 45 * Q),
            payment(9, 36, 6, 15 * Q),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(30).unwrap();
    let a = &s.carry_state().products.claims[&eid(3)];
    let b = &s.carry_state().products.claims[&eid(6)];
    assert_eq!(
        (a.amount, a.remaining, b.amount, b.remaining),
        (60 * Q, 45 * Q, 15 * Q, 15 * Q)
    );
    assert_eq!(
        (
            position(&s, I).lots,
            position(&s, I).average_entry,
            position(&s, I).realized_native_count
        ),
        (3, 115., 75 * Q)
    );
    s.advance_through(36).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 1075 * Q);
    audit_check(&s, 36);
}

#[test]
fn missing_future_wrong_and_conflicting_authority_never_mutate_financial_prefix() {
    for case in 0..4 {
        let old = fill(1, 1, I, 2, "100");
        let (mut op, mut auth) = authorized(50, 20, &old, 1, "100", 5, 1);
        let extra = match case {
            0 => {
                op.causation_id = None;
                vec![]
            }
            1 => {
                auth.available_at = 21;
                auth.received_at = 21;
                vec![auth]
            }
            2 => {
                op.causation_id = None;
                vec![auth]
            }
            _ => {
                let duplicate = product(
                    6,
                    20,
                    20,
                    P::AuthorizeFillRestatementV3 {
                        correction_operation_id: 50,
                    },
                );
                vec![auth, duplicate]
            }
        };
        if case == 1 {
            // The shared clock rejects a future cause before an account
            // session exists. The fixture's constructor unwrap is intentional.
            assert!(
                std::panic::catch_unwind(|| varied(old, op, extra, FinancialRetentionV1::Audit))
                    .is_err()
            );
            continue;
        }
        let mut s = varied(old, op, extra, FinancialRetentionV1::Audit);
        s.advance_through(19).unwrap();
        let before = s.account().state().clone();
        let claims = s.carry_state().products.claims.clone();
        assert!(s.advance_through(21).is_err(), "case={case}");
        assert_eq!(s.account().state(), &before);
        assert_eq!(s.carry_state().products.claims, claims);
    }
}

#[test]
fn legacy_append_and_unowned_direct_settlements_cannot_acquire_model_authority() {
    let old = fill(1, 1, I, 2, "100");
    let (op, auth) = authorized(50, 30, &old, 1, "100", 7, 1);
    let mut legacy = product(
        6,
        25,
        25,
        P::Adjustment {
            settlement: eid(3),
            count: -5 * Q,
        },
    );
    legacy.revision = 1;
    let mut s = varied(
        old,
        op,
        vec![payment(5, 20, 3, 5 * Q), legacy, auth],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(29).unwrap();
    let before = s.account().state().clone();
    let claims = s.carry_state().products.claims.clone();
    assert_eq!(
        s.advance_through(30),
        Err(FinancialErrorV1::UnsupportedCorrection)
    );
    assert_eq!(s.account().state(), &before);
    assert_eq!(s.carry_state().products.claims, claims);
    let old = fill(1, 1, I, 2, "100");
    let (op, auth) = authorized(50, 20, &old, 1, "100", 5, 1);
    let direct = operation(
        3,
        10,
        F::PositionSettlement {
            account: A,
            instrument: I,
            price: dec("110"),
            payout: ResourceAmountV1 {
                currency: QUOTE,
                count: 20 * Q,
            },
            close: false,
            pending: true,
        },
    );
    let mut s = linear(vec![define_future(), auth], vec![old, direct, op]);
    s.advance_through(19).unwrap();
    let before = s.account().state().clone();
    assert_eq!(
        s.advance_through(20),
        Err(FinancialErrorV1::UnsupportedCorrection)
    );
    assert_eq!(s.account().state(), &before);
}

#[test]
fn observed_funding_retained_and_later_entitlement_uses_corrected_quantity() {
    let old = fill(1, 1, I, 2, "100");
    let (op, auth) = authorized(50, 20, &old, 3, "90", 7, 1);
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
                    rate: dec("0.025"),
                },
            ),
            fixing(4, 10, 10, "110", false),
            variation(5, 10, 10, 4, true),
            payment(6, 12, 5, 15 * Q),
            auth,
            event(
                8,
                21,
                C::FundingEntitlement {
                    account: A,
                    instrument: I,
                    requested_lots: 99,
                    reference: dec("100"),
                },
            ),
            event(
                9,
                22,
                C::FundingPayment {
                    entitlement: eid(8),
                    rate: dec("0.025"),
                },
            ),
            payment(10, 25, 5, 45 * Q),
        ],
        vec![old, op],
    );
    s.advance_through(25).unwrap();
    assert_eq!(s.carry_state().entitlements[&eid(2)].lots, 2);
    assert_eq!(s.carry_state().entitlements[&eid(8)].lots, 3);
    assert_eq!(
        (
            s.carry_state().funding_payments[&eid(3)].amount,
            s.carry_state().funding_payments[&eid(9)].amount
        ),
        (-5 * Q, -750)
    );
    assert_eq!(balance(&s, QUOTE).available, 104750);
    audit_check(&s, 25);
}

#[test]
fn inverse_and_foreign_premium_reprice_native_counts_without_currency_mixing() {
    for foreign in [false, true] {
        let old = fill(1, 1, I, 2, if foreign { "3" } else { "100" });
        let (op, auth) = authorized(50, 30, &old, 1, if foreign { "4" } else { "100" }, 5, 1);
        let kind = if foreign {
            ProductKindV1::InverseCall
        } else {
            ProductKindV1::InverseFuture
        };
        let mut p = profile(kind, BASE);
        p.expires_at = 20;
        p.last_trade = 19;
        p.fixing_start = 20;
        p.fixing_end = 20;
        p.earliest_payment = 25;
        let mut s = session(
            vec![definition(
                if foreign {
                    FinancialProductV1::Premium
                } else {
                    FinancialProductV1::Inverse
                },
                if foreign { QUOTE } else { BASE },
                if foreign { "1" } else { "100" },
            )],
            opening(1000 * Q, U),
            vec![old, op],
            &[if foreign { 0. } else { 125. }],
            vec![
                product(1, 0, 0, P::Define(p)),
                fixing(2, 20, 20, "125", true),
                product(
                    3,
                    20,
                    20,
                    P::Expiry {
                        account: A,
                        instrument: I,
                        fixing: eid(2),
                        pending: true,
                    },
                ),
                payment(4, 25, 3, 3 * U / 10),
                auth,
                payment(6, 35, 3, U / 10),
            ],
            FinancialRetentionV1::Audit,
        );
        s.advance_through(30).unwrap();
        assert_eq!(
            (balance(&s, BASE).available, balance(&s, BASE).payable),
            (13 * U / 10, U / 10)
        );
        assert_eq!(
            position(&s, I).realized_native_count,
            if foreign { -4 * Q } else { U / 5 }
        );
        if foreign {
            assert_eq!(balance(&s, QUOTE).available, 996 * Q);
        }
        s.advance_through(35).unwrap();
        assert_eq!(balance(&s, BASE).available, 6 * U / 5);
        audit_check(&s, 35);
    }
}

#[test]
fn correction_before_or_after_variation_preserves_distinct_trade_and_settlement_bases() {
    for correct_later in [false, true] {
        let old = fill(1, 1, I, 2, "100");
        let later = fill(2, 15, I, 2, "120");
        let (correction, auth) = authorized(
            50,
            20,
            if correct_later { &later } else { &old },
            if correct_later { 1 } else { 3 },
            if correct_later { "130" } else { "90" },
            5,
            1,
        );
        let mut s = linear(
            vec![
                define_future(),
                fixing(2, 10, 10, "110", false),
                variation(3, 10, 10, 2, true),
                payment(4, 12, 3, 15 * Q),
                auth,
            ],
            vec![old, later, correction],
        );
        s.advance_through(20).unwrap();
        let pos = position(&s, I);
        assert_eq!(
            (pos.lots, pos.realized_native_count),
            if correct_later {
                (3, 20 * Q)
            } else {
                (5, 60 * Q)
            }
        );
        near(
            pos.average_entry,
            if correct_later { 350. / 3. } else { 114. },
            1e-12,
        );
        near(
            s.carry_state().products.trade_basis[&(A, I)],
            if correct_later { 110. } else { 102. },
            1e-12,
        );
        assert_eq!(s.carry_state().products.position_changed_at[&(A, I)], 15);
        assert_eq!(balance(&s, QUOTE).available, 1015 * Q);
        audit_check(&s, 20);
    }
}

#[test]
fn corrected_residual_reopens_only_a_varied_position_and_later_fee_revision_keeps_model_rights() {
    let mut old = fill(1, 1, I, 2, "100");
    old.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 2 * Q,
        source_id: 1,
    });
    let (first, auth) = authorized(50, 20, &old, 3, "90", 5, 1);
    let F::Correction { replacement, .. } = &first.kind else {
        unreachable!()
    };
    let mut fee = replacement.as_ref().clone();
    fee.revision = 2;
    fee.available_at = 30;
    fee.fees[0].count = Q;
    let second = operation(
        51,
        30,
        F::Correction {
            target: 1,
            replacement: Box::new(fee),
        },
    );
    let mut s = linear(
        vec![
            define_future(),
            fixing(2, 10, 10, "110", false),
            variation(3, 10, 10, 2, true),
            auth,
        ],
        vec![old, fill(2, 5, I, -2, "105"), first, second],
    );
    s.advance_through(30).unwrap();
    assert_eq!(
        (position(&s, I).lots, position(&s, I).average_entry),
        (1, 110.)
    );
    //3@90, sell2@105 ->30 cash; residual1 varies90->110 ->20 claim.
    assert_eq!(position(&s, I).realized_native_count, 50 * Q);
    assert_eq!(balance(&s, QUOTE).available, 1029 * Q);
    assert_eq!(s.carry_state().products.claims[&eid(3)].amount, 20 * Q);
    audit_check(&s, 30);
}
