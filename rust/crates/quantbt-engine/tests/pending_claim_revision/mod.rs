//! Registered hand-count claim totals. No order/strategy or historical replay.
use super::*;

fn revision(id: u64, at: i64, settlement: u64, total: i64, version: u32) -> CarryEventV1 {
    let mut row = product(
        id,
        at,
        at,
        P::ClaimRevisionV2 {
            settlement: eid(settlement),
            revised_total: total,
        },
    );
    row.revision = version;
    row
}

fn claims(events: Vec<CarryEventV1>, retention: FinancialRetentionV1, lots: i64) -> CarrySessionV1 {
    let mut all = vec![
        define_future(),
        fixing(2, 10, 10, "110", false),
        variation(3, 10, 10, 2, true),
    ];
    all.extend(events);
    session(
        vec![definition(FinancialProductV1::Linear, QUOTE, "1")],
        opening(1_000 * Q, 0),
        vec![fill(1, 1, I, lots, "100")],
        &[110.0],
        all,
        retention,
    )
}

#[test]
fn legacy_pending_cash_adjustment_still_refuses_without_mutation() {
    let mut old = product(
        5,
        20,
        20,
        P::Adjustment {
            settlement: eid(3),
            count: -10 * Q,
        },
    );
    old.revision = 1;
    let mut s = claims(
        vec![payment(4, 12, 3, 15 * Q), old],
        FinancialRetentionV1::Audit,
        2,
    );
    s.advance_through(19).unwrap();
    let before = s.account().state().clone();
    let old = s.carry_state().products.claims.clone();
    assert_eq!(
        s.advance_through(20),
        Err(FinancialErrorV1::UnsupportedCorrection)
    );
    assert_eq!(s.account().state(), &before);
    assert_eq!(s.carry_state().products.claims, old);
}

#[test]
fn positive_and_negative_claim_overpayment_flip_without_changing_paid_cash() {
    for (lots, paid, total, remaining, realized, cash) in [
        (2, 15 * Q, 10 * Q, -5 * Q, 10 * Q, 1015 * Q),
        (-2, 15 * Q, -10 * Q, 5 * Q, -10 * Q, 985 * Q),
    ] {
        for retention in [
            FinancialRetentionV1::Score,
            FinancialRetentionV1::Compact,
            FinancialRetentionV1::Audit,
        ] {
            let mut s = claims(
                vec![
                    payment(4, 12, 3, paid),
                    revision(5, 20, 3, total, 1),
                    payment(6, 25, 3, 5 * Q),
                ],
                retention,
                lots,
            );
            s.advance_through(19).unwrap();
            assert_eq!(balance(&s, QUOTE).available, cash);
            s.advance_through(20).unwrap();
            let b = balance(&s, QUOTE);
            assert_eq!(b.available, cash);
            assert_eq!(b.receivable, remaining.max(0));
            assert_eq!(b.payable, (-remaining).max(0));
            let c = &s.carry_state().products.claims[&eid(3)];
            assert_eq!((c.amount, c.remaining, c.revision), (total, remaining, 1));
            assert_eq!(
                (
                    position(&s, I).lots,
                    position(&s, I).average_entry,
                    position(&s, I).realized_native_count
                ),
                (lots, 110., realized)
            );
            assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.);
            s.advance_through(25).unwrap();
            let b = balance(&s, QUOTE);
            assert_eq!(b.available, 1000 * Q + total);
            assert_eq!((b.receivable, b.payable), (0, 0));
            assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
            if retention == FinancialRetentionV1::Audit {
                s.account()
                    .capture_audit_snapshot(
                        25,
                        FinancialAuditBudgetV1::new(256, 1024, 1024, 4096).unwrap(),
                    )
                    .unwrap();
            }
        }
    }
}

#[test]
fn full_payment_revision_creates_only_a_new_obligation_until_actual_payment() {
    for (total, remaining) in [(10 * Q, -10 * Q), (30 * Q, 10 * Q), (0, -20 * Q)] {
        let mut s = claims(
            vec![
                payment(4, 12, 3, 20 * Q),
                revision(5, 20, 3, total, 1),
                payment(6, 25, 3, remaining.abs()),
            ],
            FinancialRetentionV1::Audit,
            2,
        );
        s.advance_through(20).unwrap();
        assert_eq!(balance(&s, QUOTE).available, 1020 * Q);
        assert_eq!(
            s.carry_state().products.claims[&eid(3)].remaining,
            remaining
        );
        s.advance_through(25).unwrap();
        assert_eq!(balance(&s, QUOTE).available, 1000 * Q + total);
        assert_eq!(position(&s, I).realized_native_count, total);
    }
}

#[test]
fn repeated_revisions_preserve_actual_payments_and_do_not_add_fills() {
    let mut s = claims(
        vec![
            payment(4, 12, 3, 15 * Q),
            revision(5, 20, 3, 10 * Q, 1),
            revision(6, 21, 3, 25 * Q, 2),
            payment(7, 22, 3, 5 * Q),
            revision(8, 23, 3, 18 * Q, 3),
            payment(9, 24, 3, 2 * Q),
        ],
        FinancialRetentionV1::Audit,
        2,
    );
    s.advance_through(24).unwrap();
    let b = balance(&s, QUOTE);
    assert_eq!((b.available, b.receivable, b.payable), (1018 * Q, 0, 0));
    let c = &s.carry_state().products.claims[&eid(3)];
    assert_eq!((c.amount, c.remaining, c.revision), (18 * Q, 0, 3));
    assert_eq!(position(&s, I).realized_native_count, 18 * Q);
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}

#[test]
fn stale_revision_and_unknown_claim_refuse_without_mutating_its_prefix() {
    for invalid in [revision(6, 21, 3, 5 * Q, 1), revision(6, 21, 99, 5 * Q, 2)] {
        let mut s = claims(
            vec![revision(5, 20, 3, 10 * Q, 1), invalid],
            FinancialRetentionV1::Audit,
            2,
        );
        s.advance_through(20).unwrap();
        let before = s.account().state().clone();
        let old = s.carry_state().products.claims.clone();
        assert_eq!(
            s.advance_through(21),
            Err(FinancialErrorV1::UnsupportedCorrection)
        );
        assert_eq!(s.account().state(), &before);
        assert_eq!(s.carry_state().products.claims, old);
    }
}

#[test]
fn unpaid_zero_negative_total_and_unchanged_revision_conserve_native_nav() {
    for (paid, total, remaining, cash) in [
        (0, 0, 0, 1000 * Q),
        (15 * Q, -5 * Q, -20 * Q, 1015 * Q),
        (15 * Q, 20 * Q, 5 * Q, 1015 * Q),
    ] {
        let mut events = vec![];
        if paid != 0 {
            events.push(payment(4, 12, 3, paid));
        }
        events.push(revision(5, 20, 3, total, 1));
        let mut s = claims(events, FinancialRetentionV1::Audit, 2);
        s.advance_through(20).unwrap();
        let b = balance(&s, QUOTE);
        assert_eq!(
            (b.available, b.receivable, b.payable),
            (cash, remaining.max(0), (-remaining).max(0))
        );
        assert_eq!(b.available + b.receivable - b.payable, 1000 * Q + total);
        assert_eq!(position(&s, I).realized_native_count, total);
        assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
        s.account()
            .capture_audit_snapshot(
                20,
                FinancialAuditBudgetV1::new(256, 1024, 1024, 4096).unwrap(),
            )
            .unwrap();
    }
}

#[test]
fn legacy_append_and_v2_total_lineages_cannot_silently_mix() {
    for v2_first in [false, true] {
        let mut old = product(
            5,
            20,
            20,
            P::Adjustment {
                settlement: eid(3),
                count: -5 * Q,
            },
        );
        old.revision = 1;
        let mut later_old = product(
            7,
            30,
            30,
            P::Adjustment {
                settlement: eid(3),
                count: Q,
            },
        );
        later_old.revision = 2;
        let events = if v2_first {
            vec![
                payment(4, 12, 3, 20 * Q),
                revision(5, 20, 3, 10 * Q, 1),
                payment(6, 25, 3, 10 * Q),
                later_old,
            ]
        } else {
            vec![
                payment(4, 12, 3, 20 * Q),
                old,
                revision(7, 30, 3, 10 * Q, 2),
            ]
        };
        let mut s = claims(events, FinancialRetentionV1::Audit, 2);
        s.advance_through(29).unwrap();
        let before = s.account().state().clone();
        let old = s.carry_state().products.claims.clone();
        assert_eq!(
            s.advance_through(30),
            Err(FinancialErrorV1::UnsupportedCorrection)
        );
        assert_eq!(s.account().state(), &before);
        assert_eq!(s.carry_state().products.claims, old);
    }
}

#[test]
fn one_claim_revision_does_not_consume_another_claim_in_the_same_currency() {
    let mut s = claims(
        vec![
            fixing(4, 15, 15, "115", false),
            variation(5, 15, 15, 4, true),
            payment(6, 18, 3, 15 * Q),
            revision(7, 20, 3, 10 * Q, 1),
            payment(8, 25, 3, 5 * Q),
            payment(9, 26, 5, 10 * Q),
        ],
        FinancialRetentionV1::Audit,
        2,
    );
    s.advance_through(20).unwrap();
    let b = balance(&s, QUOTE);
    assert_eq!(
        (b.available, b.receivable, b.payable),
        (1015 * Q, 10 * Q, 5 * Q)
    );
    let other = &s.carry_state().products.claims[&eid(5)];
    assert_eq!(
        (other.amount, other.remaining, other.revision),
        (10 * Q, 10 * Q, 0)
    );
    assert_eq!(position(&s, I).average_entry, 115.);
    assert_eq!(position(&s, I).realized_native_count, 20 * Q);
    s.advance_through(26).unwrap();
    let b = balance(&s, QUOTE);
    assert_eq!((b.available, b.receivable, b.payable), (1020 * Q, 0, 0));
}

#[test]
fn inverse_coin_claim_remeasurement_uses_integer_coin_counts() {
    let mut s = session(
        vec![definition(FinancialProductV1::Inverse, BASE, "100")],
        opening(0, U),
        vec![fill(1, 1, I, 2, "100")],
        &[125.],
        vec![
            product(
                1,
                0,
                0,
                P::Define(profile(ProductKindV1::InverseFuture, BASE)),
            ),
            fixing(2, 10, 10, "125", false),
            variation(3, 10, 10, 2, true),
            payment(4, 12, 3, 3 * U / 10),
            revision(5, 20, 3, U / 5, 1),
            payment(6, 25, 3, U / 10),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(20).unwrap();
    let b = balance(&s, BASE);
    assert_eq!(
        (b.available, b.receivable, b.payable),
        (13 * U / 10, 0, U / 10)
    );
    assert_eq!(
        (
            position(&s, I).lots,
            position(&s, I).average_entry,
            position(&s, I).realized_native_count
        ),
        (2, 125., U / 5)
    );
    s.advance_through(25).unwrap();
    assert_eq!(balance(&s, BASE).available, 6 * U / 5);
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}

#[test]
fn foreign_coin_payoff_never_adds_coin_counts_to_quote_realization() {
    let mut s = session(
        vec![definition(FinancialProductV1::Premium, QUOTE, "1")],
        opening(1000 * Q, 0),
        vec![fill(1, 1, I, 1, "3")],
        &[0.],
        vec![
            product(
                1,
                0,
                0,
                P::Define(profile(ProductKindV1::InverseCall, BASE)),
            ),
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
            payment(4, 26, 3, 3 * U / 20),
            revision(5, 30, 3, U / 10, 1),
            payment(6, 35, 3, U / 20),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(30).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 997 * Q);
    assert_eq!(
        (balance(&s, BASE).available, balance(&s, BASE).payable),
        (3 * U / 20, U / 20)
    );
    assert_eq!(
        (
            position(&s, I).lots,
            position(&s, I).average_entry,
            position(&s, I).realized_native_count
        ),
        (0, 0., -3 * Q)
    );
    s.advance_through(35).unwrap();
    assert_eq!(balance(&s, BASE).available, U / 10);
    assert_eq!(position(&s, I).realized_native_count, -3 * Q);
}

#[test]
fn expired_position_stays_closed_while_revised_claim_refunds_the_overpayment() {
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
            revision(5, 110, 3, 10 * Q, 1),
            payment(6, 115, 3, 5 * Q),
        ],
        vec![fill(1, 1, I, 2, "100")],
    );
    s.advance_through(115).unwrap();
    let b = balance(&s, QUOTE);
    assert_eq!((b.available, b.receivable, b.payable), (1010 * Q, 0, 0));
    assert_eq!(
        (
            position(&s, I).lots,
            position(&s, I).average_entry,
            position(&s, I).realized_native_count
        ),
        (0, 0., 10 * Q)
    );
    assert!(s.carry_state().products.closed.contains(&(A, I)));
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}

#[test]
fn overflow_and_implicit_fees_refuse_with_claim_and_account_unchanged() {
    for overflow in [false, true] {
        let lots = if overflow { -2 } else { 2 };
        let mut invalid = revision(5, 20, 3, if overflow { i64::MAX } else { 10 * Q }, 1);
        if !overflow {
            invalid.fees.push(FinancialFeeV1 {
                currency: QUOTE,
                count: Q,
                source_id: 9,
            });
        }
        let mut s = claims(
            vec![payment(4, 12, 3, 15 * Q), invalid],
            FinancialRetentionV1::Audit,
            lots,
        );
        s.advance_through(19).unwrap();
        let before = s.account().state().clone();
        let old = s.carry_state().products.claims.clone();
        assert_eq!(
            s.advance_through(20),
            Err(if overflow {
                FinancialErrorV1::Overflow
            } else {
                FinancialErrorV1::UnsupportedCorrection
            })
        );
        assert_eq!(s.account().state(), &before);
        assert_eq!(s.carry_state().products.claims, old);
    }
}

#[test]
fn identical_claim_revision_retry_is_not_a_second_claim_or_fill() {
    let update = revision(5, 20, 3, 10 * Q, 1);
    let mut s = claims(
        vec![payment(4, 12, 3, 15 * Q), update.clone(), update],
        FinancialRetentionV1::Audit,
        2,
    );
    s.advance_through(20).unwrap();
    let b = balance(&s, QUOTE);
    assert_eq!((b.available, b.receivable, b.payable), (1015 * Q, 0, 5 * Q));
    assert_eq!(position(&s, I).realized_native_count, 10 * Q);
    assert_eq!(s.account().original_nonzero_fill_count(), Some(1));
}
