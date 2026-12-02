use super::super::*;
use super::{charge, copy_operation};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const B: AccountId = AccountId(1);
const QUOTE: CurrencyId = CurrencyId(0);
const OTHER: CurrencyId = CurrencyId(1);
const I: InstrumentId = InstrumentId(0);

// Local fixtures intentionally do not change the existing account test helpers.
fn account(lots: i64, retention: FinancialRetentionV1) -> FinancialAccountV1 {
    let currency = NativeCurrencySpecV1 {
        quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    FinancialAccountV1::new(
        Arc::new(FinancialPlanV1 {
            accounts: vec![A, B],
            currencies: vec![currency.clone(), currency],
            instruments: vec![FinancialInstrumentV1 {
                settlement: QUOTE,
                quantity_quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 64,
        }),
        FinancialStateV1 {
            balances: BTreeMap::from([
                (
                    (A, QUOTE),
                    NativeBalanceV1 {
                        available: 100_000,
                        ..Default::default()
                    },
                ),
                ((A, OTHER), NativeBalanceV1::default()),
            ]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots,
                    average_entry: if lots == 0 { 0.0 } else { 100.0 },
                    realized_native_count: 37,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        retention,
    )
    .unwrap()
}

fn budget() -> FinancialAuditBudgetV1 {
    FinancialAuditBudgetV1::new(64, 256, 128, 2048).unwrap()
}

fn operation(id: u64, at: i64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 9,
        economic_at: at,
        available_at: at,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: Vec::new(),
        reservation: None,
    }
}

fn fill(id: u64, at: i64, lots: i64, price: &str) -> FinancialOperationV1 {
    operation(
        id,
        at,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots,
            price: price.parse().unwrap(),
        },
    )
}

fn fee(id: u64, at: i64, count: i64) -> FinancialOperationV1 {
    let mut op = operation(id, at, FinancialOperationKindV1::Fee { account: A });
    op.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count,
        source_id: id,
    });
    op
}

fn correction(
    id: u64,
    at: i64,
    original: &FinancialOperationV1,
    lots: i64,
    price: &str,
    fee_count: i64,
) -> FinancialOperationV1 {
    let mut replacement = fill(original.operation_id, original.economic_at, lots, price);
    replacement.source_event_id = original.source_event_id;
    replacement.available_at = at;
    replacement.revision = 1;
    replacement.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: fee_count,
        source_id: 77,
    }];
    let mut op = operation(
        id,
        at,
        FinancialOperationKindV1::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
    );
    op.source_event_id = original.source_event_id;
    op.revision = 1;
    op
}

fn apply(owner: &mut FinancialAccountV1, operations: &[FinancialOperationV1]) {
    owner
        .apply(
            operations,
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
}

fn snapshot(owner: &FinancialAccountV1, observed_at: i64) -> FinancialAuditSnapshotV1 {
    match owner.capture_audit_snapshot(observed_at, budget()).unwrap() {
        FinancialAuditCaptureV1::Complete(snapshot) => snapshot,
        FinancialAuditCaptureV1::Omitted { .. } => panic!("audit unexpectedly omitted"),
    }
}

fn assert_corrupt(owner: &FinancialAccountV1) {
    assert_eq!(
        owner.capture_audit_snapshot(100, budget()),
        Err(FinancialErrorV1::InvalidInput(
            "incomplete canonical financial audit history",
        ))
    );
}

#[test]
fn literal_partial_and_reversal_keep_opening_basis_realized_and_signed_fees() {
    let mut owner = account(5, FinancialRetentionV1::Audit);
    let mut partial = fill(1, 10, -2, "110");
    partial.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: 3,
        source_id: 71,
    }];
    let mut reversal = fill(2, 20, -5, "90");
    reversal.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: -2,
        source_id: 72,
    }];
    apply(&mut owner, &[partial.clone(), reversal.clone()]);
    let captured = snapshot(&owner, 20);
    assert_eq!(captured.operations(), &[partial, reversal]);
    assert_eq!(
        captured.opening_state().positions[&(A, I)],
        FinancialPositionV1 {
            lots: 5,
            average_entry: 100.0,
            realized_native_count: 37,
        }
    );
    assert_eq!(
        captured.position_postings(),
        &[
            PositionPostingV1 {
                operation_id: 1,
                source_event_id: 1,
                economic_at: 10,
                available_at: 10,
                key: (A, I),
                before: FinancialPositionV1 {
                    lots: 5,
                    average_entry: 100.0,
                    realized_native_count: 37
                },
                after: FinancialPositionV1 {
                    lots: 3,
                    average_entry: 100.0,
                    realized_native_count: 2037
                },
            },
            PositionPostingV1 {
                operation_id: 2,
                source_event_id: 2,
                economic_at: 20,
                available_at: 20,
                key: (A, I),
                before: FinancialPositionV1 {
                    lots: 3,
                    average_entry: 100.0,
                    realized_native_count: 2037
                },
                after: FinancialPositionV1 {
                    lots: -2,
                    average_entry: 90.0,
                    realized_native_count: -963
                },
            },
        ]
    );
    let cash: Vec<_> = captured
        .cash_postings()
        .iter()
        .map(|p| (p.operation_id, p.before_count, p.after_count))
        .collect();
    assert_eq!(
        cash,
        vec![
            (1, 100_000, 102_000),
            (1, 102_000, 101_997),
            (2, 101_997, 98_997),
            (2, 98_997, 98_999)
        ]
    );
    assert_eq!(
        captured.terminal_state().balances[&(A, QUOTE)].available,
        98_999
    );
    assert_eq!(captured.posting_count(), 4);
    assert_eq!(captured.original_nonzero_fill_count(), Some(2));
    assert_eq!(captured.counts().operation_rows(), 2);
    assert_eq!(captured.counts().cash_posting_rows(), 4);
    assert_eq!(captured.counts().position_posting_rows(), 2);
    assert_eq!(captured.counts().state_cells(), 8);
    assert_eq!(captured.owner(), owner.owner);
    assert_eq!(captured.generation(), 1);
    assert_eq!(captured.last_committed_operation(), Some(2));
    assert_eq!(captured.last_available_at(), Some(20));
    assert_eq!(captured.observed_at(), 20);
    assert!(Arc::ptr_eq(captured.plan(), &owner.plan));
}

#[test]
fn exact_decimal_and_u64_extremes_are_not_float_projected() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let mut op = fill(u64::MAX, -10, 1, "110.000000000000001");
    op.source_event_id = u64::MAX - 1;
    op.correlation_id = u64::MAX - 2;
    op.definition_revision = u64::MAX;
    op.revision = u32::MAX;
    op.available_at = -2;
    op.fees = vec![FinancialFeeV1 {
        currency: OTHER,
        count: -7,
        source_id: u64::MAX,
    }];
    apply(&mut owner, &[op.clone()]);
    let captured = snapshot(&owner, -2);
    assert_eq!(captured.operations(), &[op]);
    assert_eq!(captured.cash_postings()[0].source_event_id, u64::MAX - 1);
    assert_eq!(captured.cash_postings()[0].definition_revision, u64::MAX);
    assert_eq!(captured.cash_postings()[0].before_count, 0);
    assert_eq!(captured.cash_postings()[0].after_count, 7);
    assert_eq!(captured.last_committed_operation(), Some(u64::MAX));
}

#[test]
fn duplicate_retry_keeps_snapshot_frontiers_and_rows_identical() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let op = fill(1, 1, 2, "100");
    apply(&mut owner, std::slice::from_ref(&op));
    let before = snapshot(&owner, 10);
    apply(&mut owner, &[op]);
    assert_eq!(snapshot(&owner, 10), before);
}

#[test]
fn duplicate_operation_conflict_cannot_change_captured_facts() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fill(1, 1, 2, "100")]);
    let before = snapshot(&owner, 10);
    assert!(matches!(
        owner.apply(
            &[fill(1, 2, 3, "100")],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::DuplicateConflict)
    ));
    assert_eq!(snapshot(&owner, 10), before);
}

#[test]
fn duplicate_source_conflict_cannot_add_an_operation() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fill(1, 1, 2, "100")]);
    let before = snapshot(&owner, 10);
    let mut duplicate = fill(2, 2, 1, "100");
    duplicate.source_event_id = 1;
    assert!(matches!(
        owner.apply(
            &[duplicate],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::DuplicateConflict)
    ));
    assert_eq!(snapshot(&owner, 10), before);
}

#[test]
fn correction_keeps_original_fees_revision_and_correction_posting_origin() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let mut original = fill(1, 1, 2, "100");
    original.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: 3,
        source_id: 70,
    }];
    let mut partial = fill(2, 2, -1, "110");
    partial.causation_id = Some(1);
    partial.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: 1,
        source_id: 71,
    }];
    apply(&mut owner, &[original.clone(), partial.clone()]);
    let revision = correction(3, 3, &original, 2, "90", 5);
    apply(&mut owner, std::slice::from_ref(&revision));
    let captured = snapshot(&owner, 3);
    assert_eq!(captured.operations(), &[original, partial, revision]);
    let posting = captured.position_postings().last().unwrap();
    assert_eq!(
        (
            posting.operation_id,
            posting.source_event_id,
            posting.economic_at,
            posting.available_at
        ),
        (3, 1, 3, 3)
    );
    assert_eq!(
        posting.before,
        FinancialPositionV1 {
            lots: 1,
            average_entry: 100.0,
            realized_native_count: 1037
        }
    );
    assert_eq!(
        posting.after,
        FinancialPositionV1 {
            lots: 1,
            average_entry: 90.0,
            realized_native_count: 2037
        }
    );
    let cash = captured.cash_postings().last().unwrap();
    assert_eq!(
        (
            cash.operation_id,
            cash.source_event_id,
            cash.before_count,
            cash.after_count
        ),
        (3, 1, 100_996, 101_994)
    );
    assert_eq!(captured.counts().operation_rows(), 4);
    assert_eq!(captured.counts().state_cells(), 9);
    assert_eq!(captured.original_nonzero_fill_count(), Some(2));
}

#[test]
fn zero_quantity_correction_payload_is_not_replaced_by_restatement_fee_kind() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let mut original = fill(1, 1, 2, "100");
    original.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: 3,
        source_id: 70,
    }];
    apply(&mut owner, &[original.clone()]);
    let revision = correction(2, 2, &original, 0, "100", 1);
    apply(&mut owner, std::slice::from_ref(&revision));
    let captured = snapshot(&owner, 2);
    assert_eq!(captured.operations(), &[original, revision]);
    assert!(
        matches!(&captured.operations()[1].kind, FinancialOperationKindV1::Correction { replacement, .. }
        if matches!(replacement.kind, FinancialOperationKindV1::PositionFill { lots: 0, .. }) && replacement.fees[0].count == 1)
    );
    assert_eq!(
        captured.terminal_state().positions[&(A, I)],
        FinancialPositionV1 {
            lots: 0,
            average_entry: 0.0,
            realized_native_count: 37
        }
    );
    assert_eq!(
        captured.terminal_state().balances[&(A, QUOTE)].available,
        99_999
    );
    assert_eq!(captured.original_nonzero_fill_count(), Some(1));
}

#[test]
fn recursive_payload_copy_is_exact_and_detached_without_financial_restatement() {
    // A type-level ownership fixture, not a claim that nested corrections are
    // currently admitted by the financial operation kernel.
    let leaf = fee(1, 1, -7);
    let inner = operation(
        2,
        2,
        FinancialOperationKindV1::Correction {
            target: 1,
            replacement: Box::new(leaf),
        },
    );
    let mut outer = operation(
        3,
        3,
        FinancialOperationKindV1::Correction {
            target: 2,
            replacement: Box::new(inner),
        },
    );
    let copied = copy_operation(&outer);
    assert_eq!(copied, outer);
    if let FinancialOperationKindV1::Correction { replacement, .. } = &mut outer.kind
        && let FinancialOperationKindV1::Correction { replacement, .. } = &mut replacement.kind
    {
        replacement.fees[0].count = 99;
    }
    if let FinancialOperationKindV1::Correction { replacement, .. } = &copied.kind {
        if let FinancialOperationKindV1::Correction { replacement, .. } = &replacement.kind {
            assert_eq!(replacement.fees[0].count, -7);
        } else {
            panic!("lost inner correction");
        }
    } else {
        panic!("lost outer correction");
    }
}

#[test]
fn uncommitted_preview_and_dropped_preview_are_invisible() {
    let owner = account(0, FinancialRetentionV1::Audit);
    let before = snapshot(&owner, 10);
    let preview = owner
        .preview_batch(
            &[fill(1, 1, 2, "100")],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(snapshot(&owner, 10), before);
    drop(preview);
    assert_eq!(snapshot(&owner, 10), before);
}

#[test]
fn precommit_faults_leave_snapshot_exactly_unchanged() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let before = snapshot(&owner, 10);
    for fault in [
        FinancialFaultV1::AfterValidate,
        FinancialFaultV1::AfterPostings,
        FinancialFaultV1::BeforeCommit,
    ] {
        assert!(matches!(
            owner.apply(&[fee(1, 1, 9)], FinancialAdmissionV1::RecordedFact, fault),
            Err(FinancialErrorV1::InjectedPrecommit)
        ));
        assert_eq!(snapshot(&owner, 10), before);
    }
}

#[test]
fn failed_batch_does_not_publish_its_successful_prefix() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let before = snapshot(&owner, 10);
    assert!(
        owner
            .apply(
                &[fee(1, 1, 3), fill(2, 2, 0, "100")],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None
            )
            .is_err()
    );
    assert_eq!(snapshot(&owner, 10), before);
}

#[test]
fn complete_after_precommit_failure_means_only_the_prior_committed_prefix() {
    let mut owner = account(5, FinancialRetentionV1::Audit);
    let committed = fill(1, 1, -2, "110");
    apply(&mut owner, std::slice::from_ref(&committed));
    assert!(
        owner
            .apply(
                &[fee(2, 2, 3), fill(3, 3, 0, "100")],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .is_err()
    );
    assert!(!owner.poisoned());
    let captured = snapshot(&owner, 10);
    assert_eq!(captured.operations(), &[committed]);
    assert_eq!(captured.last_committed_operation(), Some(1));
    assert_eq!(captured.last_available_at(), Some(1));
    assert_eq!(
        captured.terminal_state().balances[&(A, QUOTE)].available,
        102_000
    );
    assert_eq!(
        captured.terminal_state().positions[&(A, I)].realized_native_count,
        2037
    );
}

#[test]
fn detached_snapshot_survives_continue_reset_and_owner_drop() {
    let captured = {
        let mut owner = account(5, FinancialRetentionV1::Audit);
        apply(&mut owner, &[fill(1, 1, -2, "110")]);
        let captured = snapshot(&owner, 1);
        let original_owner = captured.owner();
        apply(&mut owner, &[fill(2, 2, -5, "90")]);
        owner.history[0].correlation_id = 999;
        assert_eq!(captured.operations().len(), 1);
        assert_eq!(captured.operations()[0].correlation_id, 9);
        assert_eq!(
            captured.terminal_state().positions[&(A, I)].realized_native_count,
            2037
        );
        owner.reset().unwrap();
        assert_ne!(owner.owner, original_owner);
        assert_eq!(captured.owner(), original_owner);
        assert_eq!(captured.last_committed_operation(), Some(1));
        captured
    };
    assert_eq!(captured.terminal_state().positions[&(A, I)].lots, 3);
    assert_eq!(captured.cash_postings()[0].after_count, 102_000);
    assert_eq!(captured.generation(), 1);
}

#[test]
fn postcommit_failure_poison_rejects_new_capture_but_not_existing_snapshot() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut owner = account(0, retention);
        let before = owner.capture_audit_snapshot(10, budget()).unwrap();
        assert!(matches!(
            owner.apply(
                &[fee(1, 1, 3)],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::AfterCommit
            ),
            Err(FinancialErrorV1::CommittedOutputIncomplete)
        ));
        assert_eq!(
            owner.capture_audit_snapshot(10, budget()),
            Err(FinancialErrorV1::Poisoned)
        );
        if let FinancialAuditCaptureV1::Complete(captured) = before {
            assert!(captured.operations().is_empty());
            assert_eq!(
                captured.terminal_state().balances[&(A, QUOTE)].available,
                100_000
            );
        }
    }
}

#[test]
fn score_and_compact_are_explicitly_omitted_even_when_empty_or_over_capture_caps() {
    for retention in [FinancialRetentionV1::Score, FinancialRetentionV1::Compact] {
        let mut owner = account(0, retention);
        let small = FinancialAuditBudgetV1::new(1, 1, 1, 1).unwrap();
        assert_eq!(
            owner.capture_audit_snapshot(10, small),
            Ok(FinancialAuditCaptureV1::Omitted { retention })
        );
        apply(&mut owner, &[fee(1, 1, 3), fee(2, 2, -2)]);
        assert_eq!(
            owner.capture_audit_snapshot(10, small),
            Ok(FinancialAuditCaptureV1::Omitted { retention })
        );
        assert_eq!(owner.posting_count(), 2);
    }
}

#[test]
fn empty_audit_is_complete_with_real_opening_terminal_state_and_no_frontier() {
    let owner = account(5, FinancialRetentionV1::Audit);
    let captured = snapshot(&owner, i64::MIN);
    assert!(captured.operations().is_empty());
    assert!(captured.cash_postings().is_empty());
    assert!(captured.position_postings().is_empty());
    assert!(captured.flows().is_empty());
    assert!(captured.discrepancies().is_empty());
    assert_eq!(captured.opening_state(), captured.terminal_state());
    assert_eq!(captured.counts().state_cells(), 6);
    assert_eq!(captured.last_committed_operation(), None);
    assert_eq!(captured.last_available_at(), None);
    assert_eq!(captured.generation(), 0);
    assert_eq!(captured.posting_count(), 0);
}

#[test]
fn observed_frontier_cannot_filter_or_read_beyond_the_committed_account() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut owner = account(0, retention);
        let mut late = fee(1, 1, 3);
        late.available_at = 10;
        apply(&mut owner, &[late]);
        assert_eq!(
            owner.capture_audit_snapshot(9, budget()),
            Err(FinancialErrorV1::InvalidInput(
                "financial audit knowledge frontier"
            ))
        );
        assert!(owner.capture_audit_snapshot(10, budget()).is_ok());
    }
}

#[test]
fn missing_history_or_applied_row_fails_instead_of_returning_complete_or_omitted() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut owner = account(0, retention);
        apply(&mut owner, &[fee(1, 1, 3)]);
        let mut missing = owner.fork_checkpoint().unwrap();
        missing.history.clear();
        assert_corrupt(&missing);
        owner.applied.clear();
        assert_corrupt(&owner);
    }
}

#[test]
fn history_duplicates_cannot_hide_an_unrepresented_applied_row() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 1, 3), fee(2, 2, -2), fee(3, 3, 1)]);
    owner.history[1] = owner.history[0].clone();
    assert_corrupt(&owner);
}

#[test]
fn applied_payload_divergence_is_rejected() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 1, 3)]);
    owner.applied.get_mut(&1).unwrap().fees[0].count = 4;
    assert_corrupt(&owner);
}

#[test]
fn source_membership_must_be_exact_not_just_equal_sized() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 1, 3), fee(2, 2, 2)]);
    let mut missing = owner.fork_checkpoint().unwrap();
    missing.source_applied.remove(&(1, 0));
    assert_corrupt(&missing);
    owner.source_applied.insert((1, 0), 2);
    assert_corrupt(&owner);
}

#[test]
fn stale_header_and_nonmonotone_or_future_payload_clocks_fail() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 10, 3), fee(2, 20, 2)]);
    let mut stale = owner.fork_checkpoint().unwrap();
    stale.last_committed = Some(1);
    assert_corrupt(&stale);
    let mut stale = owner.fork_checkpoint().unwrap();
    stale.last_available_at = None;
    assert_corrupt(&stale);
    owner.history[0].available_at = 21;
    owner.applied.insert(1, owner.history[0].clone());
    assert_corrupt(&owner);
}

#[test]
fn missing_cash_posting_or_changed_posting_count_fails() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 1, 3)]);
    let mut missing = owner.fork_checkpoint().unwrap();
    missing.postings.clear();
    assert_corrupt(&missing);
    owner.posting_count = u64::MAX;
    assert_corrupt(&owner);
}

#[test]
fn cash_posting_origin_and_recorded_chain_must_match_canonical_history() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 1, 3), fee(2, 2, 2)]);
    for field in 0..6 {
        let mut corrupt = owner.fork_checkpoint().unwrap();
        let posting = &mut corrupt.postings[0];
        match field {
            0 => posting.operation_id = 99,
            1 => posting.source_event_id = 99,
            2 => posting.available_at = 101,
            3 => posting.definition_revision = 99,
            4 => posting.before_count += 1,
            _ => posting.after_count += 1,
        }
        assert_corrupt(&corrupt);
    }
    owner.postings.swap(0, 1);
    assert_corrupt(&owner);
}

#[test]
fn missing_or_duplicate_position_posting_cannot_be_complete() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fill(1, 1, 1, "100")]);
    let mut missing = owner.fork_checkpoint().unwrap();
    missing.position_postings.clear();
    assert_corrupt(&missing);
    owner
        .position_postings
        .push(owner.position_postings[0].clone());
    assert_corrupt(&owner);
}

#[test]
fn realized_before_after_and_terminal_position_corruption_is_not_recomputed() {
    let mut owner = account(5, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fill(1, 1, -2, "110")]);
    for field in 0..3 {
        let mut corrupt = owner.fork_checkpoint().unwrap();
        match field {
            0 => corrupt.position_postings[0].before.realized_native_count += 1,
            1 => corrupt.position_postings[0].after.realized_native_count += 1,
            _ => {
                corrupt
                    .state
                    .positions
                    .get_mut(&(A, I))
                    .unwrap()
                    .realized_native_count += 1
            }
        }
        assert_corrupt(&corrupt);
    }
}

#[test]
fn all_four_budget_caps_are_positive() {
    for caps in [[0, 1, 1, 1], [1, 0, 1, 1], [1, 1, 0, 1], [1, 1, 1, 0]] {
        assert!(matches!(
            FinancialAuditBudgetV1::new(caps[0], caps[1], caps[2], caps[3]),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
    }
    let caps = FinancialAuditBudgetV1::new(1, 2, 3, 4).unwrap();
    assert_eq!(
        (
            caps.maximum_operations(),
            caps.maximum_cash_postings(),
            caps.maximum_position_postings(),
            caps.maximum_state_cells()
        ),
        (1, 2, 3, 4)
    );
}

#[test]
fn each_row_cap_is_inclusive_and_excess_is_error_not_truncation() {
    let mut owner = account(5, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fill(1, 1, -2, "110"), fill(2, 2, -1, "90")]);
    for caps in [[1, 2, 2, 6], [2, 1, 2, 6], [2, 2, 1, 6], [2, 2, 2, 5]] {
        let capped = FinancialAuditBudgetV1::new(caps[0], caps[1], caps[2], caps[3]).unwrap();
        assert_eq!(
            owner.capture_audit_snapshot(2, capped),
            Err(FinancialErrorV1::Capacity)
        );
    }
    let exact = FinancialAuditBudgetV1::new(2, 2, 2, 6).unwrap();
    assert!(matches!(
        owner.capture_audit_snapshot(2, exact),
        Ok(FinancialAuditCaptureV1::Complete(_))
    ));
    assert_eq!(owner.operation_count(), 2);
    assert_eq!(owner.posting_count(), 2);
}

#[test]
fn count_arithmetic_is_checked_before_any_copy() {
    let mut count = usize::MAX;
    assert_eq!(
        charge(&mut count, 1, usize::MAX),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(count, usize::MAX);
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fee(1, 1, 3), fee(2, 2, 2)]);
    owner.applied.clear();
    assert_corrupt(&owner);
}

#[test]
fn recursive_replacements_and_their_fees_are_charged_in_full() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let original = fill(1, 1, 2, "100");
    apply(&mut owner, std::slice::from_ref(&original));
    apply(&mut owner, &[correction(2, 2, &original, 2, "90", 1)]);
    let capped = FinancialAuditBudgetV1::new(2, 10, 10, 100).unwrap();
    assert_eq!(
        owner.capture_audit_snapshot(2, capped),
        Err(FinancialErrorV1::Capacity)
    );
    let state_capped = FinancialAuditBudgetV1::new(3, 10, 10, 6).unwrap();
    assert_eq!(
        owner.capture_audit_snapshot(2, state_capped),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(snapshot(&owner, 2).counts().operation_rows(), 3);
}

#[test]
fn state_cell_cap_includes_opening_terminal_reservations_resources_and_claims() {
    let base = account(0, FinancialRetentionV1::Audit);
    let mut opening = base.state().clone();
    opening.balances.get_mut(&(A, QUOTE)).unwrap().reserved = 5;
    opening.balances.get_mut(&(A, QUOTE)).unwrap().receivable = 7;
    opening.reservations.insert(
        90,
        FinancialReservationV1 {
            id: 90,
            account: A,
            parent_id: u64::MAX,
            package_id: u64::MAX - 1,
            remaining: vec![ResourceAmountV1 {
                currency: QUOTE,
                count: 5,
            }],
        },
    );
    opening.transfer_claims.insert(
        91,
        FinancialTransferClaimV1 {
            claim_id: 91,
            from: A,
            to: B,
            amount: ResourceAmountV1 {
                currency: QUOTE,
                count: 7,
            },
        },
    );
    let mut owner =
        FinancialAccountV1::new(Arc::clone(&base.plan), opening, FinancialRetentionV1::Audit)
            .unwrap();
    let captured = snapshot(&owner, 1);
    assert_eq!(captured.counts().state_cells(), 12);
    assert_eq!(
        captured.opening_state().reservations[&90].remaining[0].count,
        5
    );
    assert_eq!(
        captured.terminal_state().transfer_claims[&91].amount.count,
        7
    );
    let capped = FinancialAuditBudgetV1::new(1, 1, 1, 11).unwrap();
    assert_eq!(
        owner.capture_audit_snapshot(1, capped),
        Err(FinancialErrorV1::Capacity)
    );
    owner.state.reservations.get_mut(&90).unwrap().remaining[0].count = 4;
    owner
        .state
        .transfer_claims
        .get_mut(&91)
        .unwrap()
        .amount
        .count = 6;
    assert_eq!(
        captured.terminal_state().reservations[&90].remaining[0].count,
        5
    );
    assert_eq!(
        captured.terminal_state().transfer_claims[&91].amount.count,
        7
    );
}

#[test]
fn variable_operation_fee_and_reservation_payloads_cannot_bypass_cell_budget() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let reserve = operation(
        1,
        1,
        FinancialOperationKindV1::Reserve(FinancialReservationV1 {
            id: 70,
            account: A,
            parent_id: 71,
            package_id: 72,
            remaining: vec![ResourceAmountV1 {
                currency: QUOTE,
                count: 5,
            }],
        }),
    );
    let mut debit = fee(2, 2, 3);
    debit.reservation = Some(ReservationUseV1 {
        id: 70,
        required_remainder: vec![ResourceAmountV1 {
            currency: QUOTE,
            count: 2,
        }],
    });
    apply(&mut owner, &[reserve, debit]);
    // Six state map rows, terminal reservation+resource, Reserve resource,
    // fee row, reservation-use header and required resource.
    assert_eq!(snapshot(&owner, 2).counts().state_cells(), 12);
    assert_eq!(
        owner.capture_audit_snapshot(2, FinancialAuditBudgetV1::new(2, 10, 1, 11).unwrap()),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn flow_discrepancy_and_funding_sign_are_retained_and_budgeted() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let capital = operation(
        1,
        1,
        FinancialOperationKindV1::Capital {
            from: None,
            to: Some(A),
            amount: ResourceAmountV1 {
                currency: QUOTE,
                count: 10,
            },
        },
    );
    let funding = operation(
        2,
        2,
        FinancialOperationKindV1::SettledCashflow {
            account: A,
            amount: ResourceAmountV1 {
                currency: QUOTE,
                count: -7,
            },
            channel: SettledCashflowChannelV1::Funding,
        },
    );
    let borrowing = operation(
        3,
        3,
        FinancialOperationKindV1::Borrow {
            account: A,
            amount: ResourceAmountV1 {
                currency: QUOTE,
                count: 2,
            },
        },
    );
    apply(&mut owner, &[capital, funding.clone(), borrowing]);
    let captured = snapshot(&owner, 3);
    assert_eq!(captured.operations()[1], funding);
    assert_eq!(
        captured.flows(),
        &[CapitalFlowV1 {
            operation_id: 1,
            economic_at: 1,
            from: None,
            to: Some(A),
            amount: ResourceAmountV1 {
                currency: QUOTE,
                count: 10
            },
        }]
    );
    assert_eq!(
        captured.discrepancies(),
        &[FinancialDiscrepancyV1::BorrowLimit((A, QUOTE))]
    );
    assert_eq!(
        captured.terminal_state().balances[&(A, QUOTE)].available,
        100_005
    );
    assert_eq!(captured.terminal_state().balances[&(A, QUOTE)].principal, 2);
    assert_eq!(captured.counts().state_cells(), 8);
    assert_eq!(
        owner.capture_audit_snapshot(3, FinancialAuditBudgetV1::new(3, 10, 1, 7).unwrap()),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn retained_fill_counter_none_and_plan_ownership_are_not_rederived() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    apply(&mut owner, &[fill(1, 1, 2, "100")]);
    owner.set_original_nonzero_fill_count_for_test(None);
    let captured = snapshot(&owner, 1);
    assert_eq!(captured.original_nonzero_fill_count(), None);
    assert!(Arc::ptr_eq(captured.plan(), &owner.plan));
    Arc::make_mut(&mut owner.plan).maximum_operations = 128;
    assert_eq!(captured.plan().maximum_operations, 64);
    assert!(!Arc::ptr_eq(captured.plan(), &owner.plan));
}
