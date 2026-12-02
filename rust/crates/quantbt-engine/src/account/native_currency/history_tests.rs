use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const I: InstrumentId = InstrumentId(0);

fn account(lots: i64, retention: FinancialRetentionV1) -> FinancialAccountV1 {
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![A],
        currencies: vec![NativeCurrencySpecV1 {
            quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
            rounding: RoundingMode::HalfEven,
            principal_limit: 0,
        }],
        instruments: vec![FinancialInstrumentV1 {
            settlement: CurrencyId(0),
            quantity_quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
            multiplier: "1".parse().unwrap(),
            product: FinancialProductV1::Linear,
            price_domain: PriceDomain::Positive,
        }],
        maximum_operations: 64,
    });
    FinancialAccountV1::new(
        plan,
        FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, CurrencyId(0)),
                NativeBalanceV1 {
                    available: 100_000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots,
                    average_entry: if lots == 0 { 0.0 } else { 100.0 },
                    realized_native_count: 0,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        retention,
    )
    .unwrap()
}

fn fill(id: u64, at: i64, lots: i64) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        economic_at: at,
        available_at: at,
        causation_id: None,
        correlation_id: 0,
        definition_revision: 1,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots,
            price: "100".parse().unwrap(),
        },
        fees: vec![],
        reservation: None,
    }
}

fn apply(account: &mut FinancialAccountV1, op: FinancialOperationV1) {
    account
        .apply(
            &[op],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
}

fn corrected(original: &FinancialOperationV1, lots: i64) -> FinancialOperationV1 {
    let mut replacement = original.clone();
    replacement.available_at = 30;
    replacement.revision = 1;
    replacement.kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: I,
        lots,
        price: "100".parse().unwrap(),
    };
    FinancialOperationV1 {
        kind: FinancialOperationKindV1::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
        ..fill(3, 30, 0)
    }
}

fn revised(a: &FinancialAccountV1) -> FinancialAuditSnapshotV1 {
    match a
        .capture_revised_audit_snapshot_v1(
            100,
            FinancialAuditBudgetV1::new(128, 256, 128, 1024).unwrap(),
        )
        .unwrap()
        .unwrap()
    {
        FinancialAuditCaptureV1::Complete(snapshot) => snapshot,
        _ => panic!("complete revised capture required"),
    }
}

fn grouped_correction(
    original: &FinancialOperationV1,
    id: u64,
    kind: FinancialOperationKindV1,
    fee: i64,
) -> FinancialOperationV1 {
    let replacement = FinancialOperationV1 {
        kind,
        fees: vec![FinancialFeeV1 {
            currency: CurrencyId(0),
            count: fee,
            source_id: 700,
        }],
        available_at: 30,
        revision: 1,
        ..original.clone()
    };
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: original.source_event_id,
        causation_id: Some(90),
        economic_at: original.economic_at,
        available_at: 30,
        revision: 1,
        kind: FinancialOperationKindV1::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
        ..fill(id, 30, 0)
    }
}

fn linear_correction_fixture(
    retention: FinancialRetentionV1,
) -> (FinancialAccountV1, [FinancialOperationV1; 2]) {
    let mut owner = account(2, retention);
    let close = |lots, price: &str| FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: I,
        lots,
        price: price.parse().unwrap(),
    };
    let first = FinancialOperationV1 {
        kind: close(-1, "110"),
        fees: vec![FinancialFeeV1 {
            currency: CurrencyId(0),
            count: 3,
            source_id: 700,
        }],
        ..fill(1, 10, -1)
    };
    let second = FinancialOperationV1 {
        kind: close(-1, "120"),
        fees: vec![FinancialFeeV1 {
            currency: CurrencyId(0),
            count: 7,
            source_id: 700,
        }],
        ..fill(2, 20, -1)
    };
    apply(&mut owner, first.clone());
    apply(&mut owner, second.clone());
    owner.complete_external_cause(90);
    let corrections = [
        grouped_correction(&first, 11, close(-2, "110"), 5),
        grouped_correction(&second, 12, close(0, "120"), 2),
    ];
    (owner, corrections)
}

#[test]
fn grouped_linear_corrections_project_only_the_final_owned_position_and_pnl() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let (mut owner, corrections) = linear_correction_fixture(retention);
        let initial = owner.position_postings().to_vec();
        assert_eq!(
            owner.state().balances[&(A, CurrencyId(0))].available,
            102_990
        );
        let single = owner
            .preview_batch(
                &corrections[..1],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
        let (positions, _) = owner.restated_reduction_evidence(&single).unwrap();
        assert_eq!(positions[1].1.lots, 0);
        assert!(matches!(
            positions[1].0.kind,
            FinancialOperationKindV1::PositionFill { lots: -1, .. }
        ));

        let preview = owner
            .preview_correction_group(&corrections, &[], FinancialFaultV1::None)
            .unwrap();
        let (positions, _) = owner.restated_reduction_evidence(&preview).unwrap();
        assert_eq!(positions.len(), 1);
        assert_eq!(positions[0].1.lots, 2);
        assert!(matches!(
            positions[0].0.kind,
            FinancialOperationKindV1::PositionFill { lots: -2, .. }
        ));
        let generation = owner.generation;
        let commit = owner.commit(preview, FinancialFaultV1::None).unwrap();
        assert_eq!(commit.applied_operations, 2);
        assert_eq!(commit.last_committed_operation, Some(12));
        assert_eq!(owner.generation, generation + 1);
        assert_eq!(owner.original_nonzero_fill_count(), Some(2));
        assert_eq!(
            owner.state().balances[&(A, CurrencyId(0))].available,
            101_993
        );
        let position = owner.state().positions[&(A, I)];
        assert_eq!((position.lots, position.realized_native_count), (0, 2000));
        if retention == FinancialRetentionV1::Audit {
            assert_eq!(&owner.position_postings()[..2], initial);
            assert_eq!(owner.position_postings()[2].operation_id, 12);
            assert_eq!(owner.postings().last().unwrap().operation_id, 12);
            let lens = revised(&owner);
            assert_eq!(lens.terminal_state(), owner.state());
            assert_eq!(lens.operations().len(), 2);
            assert!(matches!(
                lens.operations()[1].kind,
                FinancialOperationKindV1::Fee { .. }
            ));
            assert_eq!(lens.operations()[1].fees[0].count, 2);
        }
        assert_eq!(&owner.history[2..], &corrections);
        owner.validate_durable_checkpoint().unwrap();
    }
}

#[test]
fn grouped_spot_corrections_do_not_post_an_intermediate_inventory_shortfall() {
    let template = account(0, FinancialRetentionV1::Audit);
    let base = CurrencyId(1);
    let quote = CurrencyId(0);
    let mut plan = template.plan.as_ref().clone();
    plan.currencies.push(plan.currencies[0].clone());
    let mut opening = template.opening.clone();
    opening.balances.insert(
        (A, base),
        NativeBalanceV1 {
            available: 200,
            ..Default::default()
        },
    );
    let mut owner =
        FinancialAccountV1::new(Arc::new(plan), opening, FinancialRetentionV1::Audit).unwrap();
    let sale = |base_count, price: &str| FinancialOperationKindV1::SpotFill {
        account: A,
        base,
        quote,
        base_count,
        price: price.parse().unwrap(),
    };
    let first = FinancialOperationV1 {
        kind: sale(-100, "10"),
        ..fill(1, 10, 0)
    };
    let second = FinancialOperationV1 {
        kind: sale(-100, "20"),
        ..fill(2, 20, 0)
    };
    apply(&mut owner, first.clone());
    apply(&mut owner, second.clone());
    owner.complete_external_cause(90);
    let corrections = [
        grouped_correction(&first, 11, sale(-200, "10"), 3),
        grouped_correction(&second, 12, sale(0, "20"), 1),
    ];
    let single = owner
        .preview_batch(
            &corrections[..1],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(owner.restated_reduction_evidence(&single).unwrap().1, &[2]);
    let preview = owner
        .preview_correction_group(&corrections, &[], FinancialFaultV1::None)
        .unwrap();
    assert!(
        owner
            .restated_reduction_evidence(&preview)
            .unwrap()
            .1
            .is_empty()
    );
    owner.commit(preview, FinancialFaultV1::None).unwrap();
    assert_eq!(owner.state().balances[&(A, base)].available, 0);
    assert_eq!(owner.state().balances[&(A, quote)].available, 101_996);
    assert!(owner.discrepancies().is_empty());
    assert_eq!(revised(&owner).terminal_state(), owner.state());
}

#[test]
fn correction_group_rolls_back_failed_members_and_retries_exactly_after_restore() {
    let (mut owner, corrections) = linear_correction_fixture(FinancialRetentionV1::Audit);
    let original = owner.state().clone();
    let generation = owner.generation;
    let mut invalid = corrections.clone();
    if let FinancialOperationKindV1::Correction { replacement, .. } = &mut invalid[1].kind {
        replacement.definition_revision = 2;
    }
    assert!(matches!(
        owner.preview_correction_group(&invalid, &[], FinancialFaultV1::None),
        Err(FinancialErrorV1::UnsupportedCorrection)
    ));
    for fault in [
        FinancialFaultV1::AfterValidate,
        FinancialFaultV1::AfterPostings,
    ] {
        assert!(matches!(
            owner.preview_correction_group(&corrections, &[], fault),
            Err(FinancialErrorV1::InjectedPrecommit)
        ));
    }
    assert!(matches!(
        owner.preview_batch(
            &corrections,
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::UnsupportedCorrection)
    ));
    let preview = owner
        .preview_correction_group(&corrections, &[], FinancialFaultV1::None)
        .unwrap();
    assert!(matches!(
        owner.commit(preview, FinancialFaultV1::BeforeCommit),
        Err(FinancialErrorV1::InjectedPrecommit)
    ));
    assert_eq!(owner.state(), &original);
    assert_eq!(owner.generation, generation);
    assert_eq!(owner.history.len(), 2);
    assert!(owner.revised_audit.is_none());

    let old_preview = owner
        .preview_correction_group(&corrections, &[], FinancialFaultV1::None)
        .unwrap();
    let preview = owner
        .preview_correction_group(&corrections, &[], FinancialFaultV1::None)
        .unwrap();
    owner.commit(preview, FinancialFaultV1::None).unwrap();
    let bytes = crate::checkpoint_codec::encode(&owner).unwrap();
    let restored: FinancialAccountV1 = crate::checkpoint_codec::decode(&bytes).unwrap();
    restored.validate_durable_checkpoint().unwrap();
    let mut restored = restored.fork_checkpoint().unwrap();
    assert!(matches!(
        restored.commit(old_preview, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    ));
    let retry = restored
        .preview_correction_group(&corrections, &[], FinancialFaultV1::None)
        .unwrap();
    assert_eq!(
        restored
            .commit(retry, FinancialFaultV1::None)
            .unwrap()
            .applied_operations,
        0
    );
    assert_eq!(restored.generation, owner.generation);
    let reversed = [corrections[1].clone(), corrections[0].clone()];
    assert!(matches!(
        restored.preview_correction_group(&reversed, &[], FinancialFaultV1::None),
        Err(FinancialErrorV1::DuplicateConflict)
    ));
    assert_eq!(restored.state(), owner.state());
    assert_eq!(restored.postings(), owner.postings());
}

#[test]
fn correction_group_funds_its_reservation_only_from_the_revised_book() {
    let (mut owner, corrections) = linear_correction_fixture(FinancialRetentionV1::Audit);
    let original = owner.state().clone();
    let reserve = |count| FinancialOperationV1 {
        causation_id: Some(90),
        kind: FinancialOperationKindV1::Reserve(FinancialReservationV1 {
            id: 13,
            account: A,
            parent_id: 7,
            package_id: 0,
            remaining: vec![ResourceAmountV1 {
                currency: CurrencyId(0),
                count,
            }],
        }),
        ..fill(13, 30, 0)
    };
    let unfunded = [reserve(102_000)];
    assert!(matches!(
        owner.preview_correction_group(&corrections, &unfunded, FinancialFaultV1::None),
        Err(FinancialErrorV1::InsufficientSpendable)
    ));
    assert_eq!(owner.state(), &original);
    assert_eq!(owner.history.len(), 2);
    assert!(owner.revised_audit.is_none());

    let funded = [reserve(101_900)];
    let preview = owner
        .preview_correction_group(&corrections, &funded, FinancialFaultV1::None)
        .unwrap();
    let commit = owner.commit(preview, FinancialFaultV1::None).unwrap();
    assert_eq!(commit.applied_operations, 3);
    let balance = owner.state().balances[&(A, CurrencyId(0))];
    assert_eq!((balance.available, balance.reserved), (93, 101_900));
    assert_eq!(owner.state().reservations[&13].remaining[0].count, 101_900);
    let lens = revised(&owner);
    assert_eq!(lens.terminal_state(), owner.state());
    assert_eq!(lens.operations().len(), 3);
    assert_eq!(lens.operations()[2], funded[0]);
    owner.validate_durable_checkpoint().unwrap();
    assert!(matches!(
        owner.preview_correction_group(&corrections, &[], FinancialFaultV1::None),
        Err(FinancialErrorV1::DuplicateConflict)
    ));
    let retry = owner
        .preview_correction_group(&corrections, &funded, FinancialFaultV1::None)
        .unwrap();
    assert_eq!(
        owner
            .commit(retry, FinancialFaultV1::None)
            .unwrap()
            .applied_operations,
        0
    );
}

#[test]
fn revised_audit_quantity_void_reversal_keep_original_lens_and_native_counts() {
    for (lots, cash, terminal) in [
        (0, 100000, -2),
        (1, 101000, -1),
        (3, 102000, 1),
        (-2, 100000, -4),
    ] {
        let mut a = account(0, FinancialRetentionV1::Audit);
        let first = fill(1, 10, 2);
        apply(&mut a, first.clone());
        let mut close = fill(2, 20, -2);
        close.kind = FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots: -2,
            price: "110".parse().unwrap(),
        };
        apply(&mut a, close);
        let observed = a.position_postings.clone();
        apply(&mut a, corrected(&first, lots));
        let snap = revised(&a);
        assert_eq!(snap.terminal_state(), a.state());
        assert_eq!(
            snap.terminal_state().balances[&(A, CurrencyId(0))].available,
            cash
        );
        assert_eq!(snap.terminal_state().positions[&(A, I)].lots, terminal);
        assert_eq!(&a.position_postings[..2], observed.as_slice());
        assert_eq!(
            snap.position_postings().len(),
            if lots == 0 { 1 } else { 2 }
        );
        assert_eq!(snap.operations().len(), 2);
    }
}

#[test]
fn revised_audit_rollback_batch_suffix_checkpoint_and_reset() {
    let mut a = account(0, FinancialRetentionV1::Audit);
    let first = fill(1, 10, 2);
    apply(&mut a, first.clone());
    let correction = corrected(&first, 3);
    let preview = a
        .preview_batch(
            std::slice::from_ref(&correction),
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert!(a.commit(preview, FinancialFaultV1::BeforeCommit).is_err());
    assert!(a.revised_audit.is_none());
    a.apply(
        &[correction, fill(4, 40, -1)],
        FinancialAdmissionV1::RecordedFact,
        FinancialFaultV1::None,
    )
    .unwrap();
    assert_eq!(revised(&a).operations().len(), 2);
    assert_eq!(revised(&a).terminal_state().positions[&(A, I)].lots, 2);
    apply(&mut a, fill(5, 50, -2));
    assert_eq!(revised(&a).operations().len(), 3);
    let mut fork = a.fork_checkpoint().unwrap();
    assert_eq!(revised(&fork).terminal_state(), a.state());
    fork.reset().unwrap();
    assert!(fork.revised_audit.is_none());
    assert_eq!(revised(&a).terminal_state().positions[&(A, I)].lots, 0);
}

#[test]
fn historical_lots_exclude_boundary_fills_and_survive_all_retentions_and_checkpoint() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut a = account(-3, retention);
        apply(&mut a, fill(1, 5, 1));
        apply(&mut a, fill(2, 10, 2));
        apply(&mut a, fill(3, 20, 5));
        assert_eq!(a.state.positions[&(A, I)].lots, 5);
        assert_eq!(a.position_lots_before(A, I, 5, 30).unwrap(), -3);
        assert_eq!(a.position_lots_before(A, I, 10, 30).unwrap(), -2);
        assert_eq!(a.position_lots_before(A, I, 20, 30).unwrap(), 0);
        assert_eq!(a.position_lots_before(A, I, 21, 30).unwrap(), 5);
        assert_eq!(
            a.fork_checkpoint()
                .unwrap()
                .position_lots_before(A, I, 10, 30)
                .unwrap(),
            -2
        );
    }
}

#[test]
fn historical_lots_use_committed_revisions_known_before_sealing_not_current_position() {
    let mut a = account(0, FinancialRetentionV1::Score);
    let original = fill(1, 5, -2);
    apply(&mut a, original.clone());
    apply(&mut a, fill(2, 12, 2));
    let mut replacement = original.clone();
    replacement.available_at = 15;
    replacement.revision = 1;
    replacement.kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: I,
        lots: -3,
        price: "100".parse().unwrap(),
    };
    let correction = FinancialOperationV1 {
        operation_id: 3,
        source_event_id: 3,
        economic_at: 15,
        available_at: 15,
        kind: FinancialOperationKindV1::Correction {
            target: 1,
            replacement: Box::new(replacement),
        },
        ..fill(3, 15, 0)
    };
    apply(&mut a, correction);
    assert_eq!(a.state.positions[&(A, I)].lots, -1);
    assert_eq!(a.position_lots_before(A, I, 10, 15).unwrap(), -3);
    assert!(a.position_lots_before(A, I, 10, 14).is_err());
}

#[test]
fn detached_funding_uses_later_known_correction_to_the_original_fill() {
    let mut predecessor = account(0, FinancialRetentionV1::Audit);
    let original = fill(1, 3, 2);
    apply(&mut predecessor, original.clone());
    apply(&mut predecessor, fill(2, 8, -2));
    let history = FundingPositionHistoryV1::capture(&predecessor, None, 0, 8, 16).unwrap();
    let mut successor = FinancialAccountV1::new(
        predecessor.plan.clone(),
        predecessor.state.clone(),
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    assert_eq!(
        successor
            .position_lots_before_with_history(A, I, 8, 12, Some(&history))
            .unwrap(),
        2
    );
    let mut replacement = fill(1, 3, 3);
    replacement.available_at = 12;
    replacement.revision = 1;
    let correction = FinancialOperationV1 {
        operation_id: 3,
        source_event_id: original.source_event_id,
        revision: 1,
        kind: FinancialOperationKindV1::Correction {
            target: 1,
            replacement: Box::new(replacement),
        },
        ..fill(3, 12, 0)
    };
    let lineage = FinancialCorrectionLineageV1::capture(&predecessor, None, 16).unwrap();
    let mut canonical = lineage.correction_account(&successor).unwrap();
    apply(&mut canonical, correction.clone());
    successor.append_revised_facts(canonical.state(), &[correction], &[], &[], &[], &[]);
    assert_eq!(
        successor
            .position_lots_before_with_history(A, I, 8, 12, Some(&history))
            .unwrap(),
        3
    );
    assert_eq!(
        successor
            .position_lots_before_with_history(A, I, 9, 12, Some(&history))
            .unwrap(),
        1
    );
    assert!(
        successor
            .position_lots_before_with_history(A, I, 8, 11, Some(&history))
            .is_err()
    );
    assert!(
        successor
            .position_lots_before_with_history(A, I, 0, 12, Some(&history))
            .is_err()
    );
    let next = FundingPositionHistoryV1::capture(&successor, Some(&history), 8, 12, 16).unwrap();
    let detached = FinancialAccountV1::new(
        successor.plan.clone(),
        successor.state.clone(),
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    assert_eq!(
        detached
            .position_lots_before_with_history(A, I, 8, 15, Some(&next))
            .unwrap(),
        3
    );
}

#[test]
fn historical_lots_handle_variation_and_terminal_settlement_without_pnl_replay() {
    let mut a = account(-3, FinancialRetentionV1::Compact);
    apply(&mut a, fill(1, 5, 1));
    for (id, at, close) in [(2, 6, false), (3, 12, true)] {
        apply(
            &mut a,
            FinancialOperationV1 {
                kind: FinancialOperationKindV1::PositionSettlement {
                    account: A,
                    instrument: I,
                    price: "100".parse().unwrap(),
                    payout: ResourceAmountV1 {
                        currency: CurrencyId(0),
                        count: 0,
                    },
                    close,
                    pending: false,
                },
                ..fill(id, at, 0)
            },
        );
    }
    assert_eq!(a.position_lots_before(A, I, 10, 20).unwrap(), -2);
    assert_eq!(
        a.position_lots_before(A, I, 12, 20),
        Err(FinancialErrorV1::InvalidInput(
            "unqualified settlement phase in funding history"
        ))
    );
    assert_eq!(a.position_lots_before(A, I, 13, 20).unwrap(), 0);
    let settlement = a.history.last_mut().unwrap();
    settlement.available_at = 14;
    a.applied
        .insert(settlement.operation_id, settlement.clone());
    a.last_available_at = Some(14);
    assert!(a.position_lots_before(A, I, 13, 20).is_err());
}

#[test]
fn historical_lots_never_reads_uncommitted_preview_or_incomplete_poisoned_history() {
    let mut a = account(0, FinancialRetentionV1::Score);
    let preview = a
        .preview_batch(
            &[fill(1, 5, -2)],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(a.position_lots_before(A, I, 10, 20).unwrap(), 0);
    a.commit(preview, FinancialFaultV1::None).unwrap();
    assert_eq!(a.position_lots_before(A, I, 10, 20).unwrap(), -2);
    let mut missing = a.fork_checkpoint().unwrap();
    missing.history.clear();
    assert_eq!(
        missing.position_lots_before(A, I, 10, 20),
        Err(FinancialErrorV1::InvalidInput(
            "incomplete canonical position history"
        ))
    );
    let mut duplicate = a.fork_checkpoint().unwrap();
    apply(&mut duplicate, fill(2, 6, 1));
    duplicate.history[1] = duplicate.history[0].clone();
    assert!(duplicate.position_lots_before(A, I, 10, 20).is_err());
    a.poisoned = true;
    assert_eq!(
        a.position_lots_before(A, I, 10, 20),
        Err(FinancialErrorV1::Poisoned)
    );
    assert!(
        missing
            .position_lots_before(AccountId(99), I, 10, 20)
            .is_err()
    );
    assert!(
        missing
            .position_lots_before(A, InstrumentId(99), 10, 20)
            .is_err()
    );
    assert!(missing.position_lots_before(A, I, 20, 10).is_err());
}
