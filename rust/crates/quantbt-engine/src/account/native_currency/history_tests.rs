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
    replacement.kind = FinancialOperationKindV1::PositionFill { account:A, instrument:I, lots,
        price:"100".parse().unwrap() };
    FinancialOperationV1 { kind:FinancialOperationKindV1::Correction { target:original.operation_id,
        replacement:Box::new(replacement) }, ..fill(3,30,0) }
}

fn revised(a: &FinancialAccountV1) -> FinancialAuditSnapshotV1 {
    match a.capture_revised_audit_snapshot_v1(100, FinancialAuditBudgetV1::new(128,256,128,1024).unwrap()).unwrap().unwrap() {
        FinancialAuditCaptureV1::Complete(snapshot) => snapshot,
        _ => panic!("complete revised capture required"),
    }
}

#[test]
fn revised_audit_quantity_void_reversal_keep_original_lens_and_native_counts() {
    for (lots, cash, terminal) in [(0,100000,-2),(1,101000,-1),(3,102000,1),(-2,100000,-4)] {
        let mut a=account(0,FinancialRetentionV1::Audit);
        let first=fill(1,10,2);
        apply(&mut a,first.clone());
        let mut close=fill(2,20,-2);
        close.kind=FinancialOperationKindV1::PositionFill { account:A,instrument:I,lots:-2,price:"110".parse().unwrap() };
        apply(&mut a,close);
        let observed=a.position_postings.clone();
        apply(&mut a,corrected(&first,lots));
        let snap=revised(&a);
        assert_eq!(snap.terminal_state(),a.state());
        assert_eq!(snap.terminal_state().balances[&(A,CurrencyId(0))].available,cash);
        assert_eq!(snap.terminal_state().positions[&(A,I)].lots,terminal);
        assert_eq!(&a.position_postings[..2],observed.as_slice());
        assert_eq!(snap.position_postings().len(),if lots==0 {1} else {2});
        assert_eq!(snap.operations().len(),2);
    }
}

#[test]
fn revised_audit_rollback_batch_suffix_checkpoint_and_reset() {
    let mut a=account(0,FinancialRetentionV1::Audit);
    let first=fill(1,10,2);
    apply(&mut a,first.clone());
    let correction=corrected(&first,3);
    let preview=a.preview_batch(&[correction.clone()],FinancialAdmissionV1::RecordedFact,FinancialFaultV1::None).unwrap();
    assert!(a.commit(preview,FinancialFaultV1::BeforeCommit).is_err());
    assert!(a.revised_audit.is_none());
    a.apply(&[correction,fill(4,40,-1)],FinancialAdmissionV1::RecordedFact,FinancialFaultV1::None).unwrap();
    assert_eq!(revised(&a).operations().len(),2);
    assert_eq!(revised(&a).terminal_state().positions[&(A,I)].lots,2);
    apply(&mut a,fill(5,50,-2));
    assert_eq!(revised(&a).operations().len(),3);
    let mut fork=a.fork_checkpoint().unwrap();
    assert_eq!(revised(&fork).terminal_state(),a.state());
    fork.reset().unwrap();
    assert!(fork.revised_audit.is_none());
    assert_eq!(revised(&a).terminal_state().positions[&(A,I)].lots,0);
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
