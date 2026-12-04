use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const I: InstrumentId = InstrumentId(0);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);

fn account(lots: i64, retention: FinancialRetentionV1) -> FinancialAccountV1 {
    let currency = NativeCurrencySpecV1 {
        quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    FinancialAccountV1::new(
        Arc::new(FinancialPlanV1 {
            accounts: vec![A],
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
                ((A, BASE), NativeBalanceV1::default()),
            ]),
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

fn operation(id: u64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    let at = i64::try_from(id).unwrap();
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        economic_at: at,
        available_at: at,
        causation_id: None,
        correlation_id: 1,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}

fn spot(id: u64, base_count: i64) -> FinancialOperationV1 {
    operation(
        id,
        FinancialOperationKindV1::SpotFill {
            account: A,
            base: BASE,
            quote: QUOTE,
            base_count,
            price: "100".parse().unwrap(),
        },
    )
}

fn position(id: u64, lots: i64, price: &str) -> FinancialOperationV1 {
    operation(
        id,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots,
            price: price.parse().unwrap(),
        },
    )
}

fn correction(
    id: u64,
    original: &FinancialOperationV1,
    revision: u32,
    kind: FinancialOperationKindV1,
) -> FinancialOperationV1 {
    let mut replacement = original.clone();
    replacement.kind = kind;
    replacement.revision = revision;
    replacement.available_at = i64::try_from(id).unwrap();
    operation(
        id,
        FinancialOperationKindV1::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
    )
}

fn apply(
    account: &mut FinancialAccountV1,
    operations: &[FinancialOperationV1],
) -> FinancialCommitV1 {
    account
        .apply(
            operations,
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap()
}

#[test]
fn original_partial_spot_and_position_rows_count_in_all_retentions() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut owner = account(0, retention);
        assert_eq!(owner.original_nonzero_fill_count(), Some(0));
        // Shared correlation identifies partial executions, not a single fill row.
        let committed = apply(&mut owner, &[spot(1, 3), spot(2, 2), spot(3, -1)]);
        assert_eq!(committed.applied_operations, 3);
        assert_eq!(owner.original_nonzero_fill_count(), Some(3));
        assert_eq!(owner.state().balances[&(A, BASE)].available, 4);
        assert_eq!(owner.state().balances[&(A, QUOTE)].available, 99_600);
        apply(
            &mut owner,
            &[
                position(4, 3, "100"),
                position(5, 2, "110"),
                position(6, -6, "90"),
            ],
        );
        assert_eq!(owner.original_nonzero_fill_count(), Some(6));
        assert_eq!(owner.state().positions[&(A, I)].lots, -1);
        assert_eq!(owner.state().positions[&(A, I)].average_entry, 90.0);
        assert_eq!(
            owner.state().positions[&(A, I)].realized_native_count,
            -7_000
        );
        assert_eq!(owner.state().balances[&(A, QUOTE)].available, 92_600);
        assert_eq!(owner.posting_count(), 7);
        assert_eq!(owner.operation_count(), 6);
        assert_eq!(
            owner.postings().len(),
            if retention == FinancialRetentionV1::Audit {
                7
            } else {
                0
            }
        );
        assert_eq!(
            owner.position_postings().len(),
            if retention == FinancialRetentionV1::Audit {
                3
            } else {
                0
            }
        );
    }
}

#[test]
fn zero_original_fill_rejections_and_failed_batch_prefixes_never_count() {
    for (zero, expected) in [
        (spot(2, 0), FinancialErrorV1::InvalidInput("spot fill")),
        (
            position(2, 0, "100"),
            FinancialErrorV1::InvalidInput("position lots"),
        ),
    ] {
        let mut owner = account(0, FinancialRetentionV1::Audit);
        let before = owner.state().clone();
        assert_eq!(
            owner.apply(
                &[spot(1, 1), zero],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            ),
            Err(expected)
        );
        assert_eq!(owner.original_nonzero_fill_count(), Some(0));
        assert_eq!(owner.state(), &before);
        assert_eq!(owner.operation_count(), 0);
        assert_eq!(owner.posting_count(), 0);
    }
    let mut owner = account(0, FinancialRetentionV1::Score);
    assert_eq!(
        owner.apply(
            &[spot(1, 2_000)],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
}

#[test]
fn duplicate_rows_are_not_new_fills_even_in_a_mixed_batch() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let first = spot(1, 1);
    apply(&mut owner, std::slice::from_ref(&first));
    let before = owner.state().clone();
    let retried = apply(&mut owner, std::slice::from_ref(&first));
    assert_eq!(retried.applied_operations, 0);
    assert_eq!(owner.operation_count(), 1);
    assert_eq!(owner.original_nonzero_fill_count(), Some(1));
    assert_eq!(owner.state(), &before);
    let mixed = apply(&mut owner, &[first, position(2, -2, "100")]);
    assert_eq!(mixed.applied_operations, 1);
    assert_eq!(owner.original_nonzero_fill_count(), Some(2));
    assert_eq!(
        owner.apply(
            &[spot(1, 2)],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        ),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(owner.original_nonzero_fill_count(), Some(2));
}

#[test]
fn correction_restatements_and_busts_never_replace_actual_owner_count() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let originals = [spot(1, 3), position(2, 2, "100")];
    apply(&mut owner, &originals);
    for (index, original) in originals.iter().enumerate() {
        let revised_kind = match original.kind {
            FinancialOperationKindV1::SpotFill { .. } => spot(0, 1).kind,
            _ => position(0, 1, "100").kind,
        };
        let revise = correction(3 + index as u64, original, 1, revised_kind);
        apply(&mut owner, std::slice::from_ref(&revise));
        assert_eq!(owner.original_nonzero_fill_count(), Some(2));
        assert_eq!(apply(&mut owner, &[revise]).applied_operations, 0);
        assert_eq!(owner.original_nonzero_fill_count(), Some(2));
    }
    for (index, original) in originals.iter().enumerate() {
        let void_kind = match original.kind {
            FinancialOperationKindV1::SpotFill { .. } => spot(0, 0).kind,
            _ => position(0, 0, "100").kind,
        };
        apply(
            &mut owner,
            &[correction(5 + index as u64, original, 2, void_kind)],
        );
        assert_eq!(owner.original_nonzero_fill_count(), Some(2));
    }
    assert_eq!(owner.state().balances[&(A, BASE)].available, 0);
    assert_eq!(owner.state().balances[&(A, QUOTE)].available, 100_000);
    assert_eq!(owner.state().positions[&(A, I)].lots, 0);
    apply(&mut owner, &[position(7, -1, "100")]);
    assert_eq!(owner.original_nonzero_fill_count(), Some(3));
}

#[test]
fn fees_funding_and_product_settlement_are_not_fills() {
    let mut owner = account(2, FinancialRetentionV1::Audit);
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
    let mut fee = operation(1, FinancialOperationKindV1::Fee { account: A });
    fee.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 3,
        source_id: 1,
    });
    apply(
        &mut owner,
        &[
            fee,
            operation(
                2,
                FinancialOperationKindV1::SettledCashflow {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: QUOTE,
                        count: 7,
                    },
                    channel: SettledCashflowChannelV1::Funding,
                },
            ),
            operation(
                3,
                FinancialOperationKindV1::PositionSettlement {
                    account: A,
                    instrument: I,
                    price: "100".parse().unwrap(),
                    payout: ResourceAmountV1 {
                        currency: QUOTE,
                        count: 0,
                    },
                    close: true,
                    pending: false,
                },
            ),
        ],
    );
    assert_eq!(owner.operation_count(), 3);
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
    assert_eq!(owner.state().balances[&(A, QUOTE)].available, 100_004);
    assert_eq!(owner.state().positions[&(A, I)].lots, 0);
}

#[test]
fn previews_precommit_faults_and_stale_previews_never_publish_fills() {
    for fault in [
        FinancialFaultV1::AfterValidate,
        FinancialFaultV1::AfterPostings,
        FinancialFaultV1::BeforeCommit,
    ] {
        let mut owner = account(0, FinancialRetentionV1::Audit);
        let before = owner.state().clone();
        assert_eq!(
            owner.apply(&[spot(1, 1)], FinancialAdmissionV1::RecordedFact, fault),
            Err(FinancialErrorV1::InjectedPrecommit)
        );
        assert_eq!(owner.original_nonzero_fill_count(), Some(0));
        assert_eq!(owner.state(), &before);
        assert_eq!(owner.operation_count(), 0);
    }
    let mut owner = account(0, FinancialRetentionV1::Score);
    let preview = owner
        .preview_batch(
            &[spot(1, 1)],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
    drop(preview);
    let preview = owner
        .preview_batch(
            &[spot(2, 1)],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    apply(&mut owner, &[position(1, 1, "100")]);
    assert_eq!(
        owner.commit(preview, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(owner.original_nonzero_fill_count(), Some(1));
    let preview = owner
        .preview_batch(
            &[spot(2, 1)],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    let mut checkpoint = owner.fork_checkpoint().unwrap();
    assert_eq!(
        checkpoint.commit(preview, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(checkpoint.original_nonzero_fill_count(), Some(1));
}

#[test]
fn output_faults_retain_committed_fills_and_readable_poisoned_prefix() {
    for fault in [
        FinancialFaultV1::AfterCommit,
        FinancialFaultV1::RequiredOutput,
    ] {
        let mut owner = account(0, FinancialRetentionV1::Score);
        apply(&mut owner, &[position(1, 1, "100")]);
        assert_eq!(
            owner.apply(&[spot(2, 1)], FinancialAdmissionV1::RecordedFact, fault),
            Err(FinancialErrorV1::CommittedOutputIncomplete)
        );
        assert!(owner.poisoned());
        assert_eq!(owner.original_nonzero_fill_count(), Some(2));
        assert_eq!(owner.operation_count(), 2);
        assert_eq!(owner.state().balances[&(A, BASE)].available, 1);
        assert_eq!(owner.state().balances[&(A, QUOTE)].available, 99_900);
        assert_eq!(
            owner.apply(
                &[spot(3, 1)],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            ),
            Err(FinancialErrorV1::Poisoned)
        );
        assert_eq!(owner.original_nonzero_fill_count(), Some(2));
    }
}

#[test]
fn checkpoint_inherits_history_but_discarded_work_and_reset_are_independent() {
    let mut owner = account(-3, FinancialRetentionV1::Compact);
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
    apply(&mut owner, &[position(1, 1, "100")]);
    let mut checkpoint = owner.fork_checkpoint().unwrap();
    assert_eq!(checkpoint.original_nonzero_fill_count(), Some(1));
    apply(&mut checkpoint, &[spot(2, 1)]);
    assert_eq!(checkpoint.original_nonzero_fill_count(), Some(2));
    assert_eq!(owner.original_nonzero_fill_count(), Some(1));
    drop(checkpoint);
    assert_eq!(owner.original_nonzero_fill_count(), Some(1));
    owner.reset().unwrap();
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
    assert_eq!(owner.state().positions[&(A, I)].lots, -3);
    assert_eq!(owner.operation_count(), 0);
}

#[test]
fn counter_overflow_is_sticky_without_changing_financial_commit_results() {
    let mut owner = account(0, FinancialRetentionV1::Audit);
    let mut control = account(0, FinancialRetentionV1::Audit);
    owner.set_original_nonzero_fill_count_for_test(Some(u64::MAX - 1));
    let first = spot(1, 1);
    assert_eq!(
        apply(&mut owner, std::slice::from_ref(&first)),
        apply(&mut control, std::slice::from_ref(&first))
    );
    assert_eq!(owner.original_nonzero_fill_count(), Some(u64::MAX));
    assert_eq!(apply(&mut owner, &[first]).applied_operations, 0);
    assert_eq!(owner.original_nonzero_fill_count(), Some(u64::MAX));
    let operations = [position(2, 2, "100"), position(3, -1, "110")];
    assert_eq!(
        apply(&mut owner, &operations),
        apply(&mut control, &operations)
    );
    assert_eq!(owner.original_nonzero_fill_count(), None);
    assert_eq!(control.original_nonzero_fill_count(), Some(3));
    let revise = correction(4, &spot(1, 1), 1, spot(0, 2).kind);
    assert_eq!(
        apply(&mut owner, std::slice::from_ref(&revise)),
        apply(&mut control, &[revise])
    );
    assert_eq!(owner.original_nonzero_fill_count(), None);
    assert_eq!(owner.state(), control.state());
    assert_eq!(owner.history, control.history);
    assert_eq!(owner.postings(), control.postings());
    assert_eq!(owner.position_postings(), control.position_postings());
    assert_eq!(owner.discrepancies(), control.discrepancies());
    assert!(!owner.poisoned());
    let mut checkpoint = owner.fork_checkpoint().unwrap();
    assert_eq!(checkpoint.original_nonzero_fill_count(), None);
    apply(&mut checkpoint, &[spot(5, 1)]);
    assert_eq!(checkpoint.original_nonzero_fill_count(), None);
    owner.reset().unwrap();
    assert_eq!(owner.original_nonzero_fill_count(), Some(0));
}

#[test]
fn financial_commit_overflow_does_not_advance_the_fill_counter() {
    for posting_overflow in [false, true] {
        let mut owner = account(0, FinancialRetentionV1::Score);
        let before = owner.state().clone();
        let mut preview = owner
            .preview_batch(
                &[spot(1, 1)],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
        if posting_overflow {
            owner.posting_count = u64::MAX;
        } else {
            owner.generation = u64::MAX;
            // Keep owner admission valid to reach the checked generation increment.
            preview.generation = u64::MAX;
        }
        assert_eq!(
            owner.commit(preview, FinancialFaultV1::None),
            Err(FinancialErrorV1::Overflow)
        );
        assert_eq!(owner.original_nonzero_fill_count(), Some(0));
        assert_eq!(owner.operation_count(), 0);
        assert_eq!(owner.state(), &before);
    }
}
