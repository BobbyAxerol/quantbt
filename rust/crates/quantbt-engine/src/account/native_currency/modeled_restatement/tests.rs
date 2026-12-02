use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};
const KEY: PositionKeyV1 = (AccountId(0), InstrumentId(0));
const C: CurrencyId = CurrencyId(0);
fn op(id: u64, at: i64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: id,
        economic_at: at,
        available_at: at,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}
fn fixture(
    max: usize,
) -> (
    FinancialAccountV1,
    FinancialOperationV1,
    FinancialOperationV1,
) {
    let q = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![KEY.0],
        currencies: vec![NativeCurrencySpecV1 {
            quantum: q,
            rounding: RoundingMode::HalfEven,
            principal_limit: 0,
        }],
        instruments: vec![FinancialInstrumentV1 {
            settlement: C,
            quantity_quantum: q,
            multiplier: "1".parse().unwrap(),
            product: FinancialProductV1::Linear,
            price_domain: PriceDomain::Positive,
        }],
        maximum_operations: max,
    });
    let mut a = FinancialAccountV1::new(
        plan,
        FinancialStateV1 {
            balances: BTreeMap::from([(
                (KEY.0, C),
                NativeBalanceV1 {
                    available: 1000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    let entry = op(
        1,
        1,
        FinancialOperationKindV1::PositionFill {
            account: KEY.0,
            instrument: KEY.1,
            lots: 2,
            price: "100".parse().unwrap(),
        },
    );
    let settlement = op(
        2,
        10,
        FinancialOperationKindV1::PositionSettlement {
            account: KEY.0,
            instrument: KEY.1,
            price: "110".parse().unwrap(),
            payout: ResourceAmountV1 {
                currency: C,
                count: 20,
            },
            close: true,
            pending: true,
        },
    );
    let paid = op(
        3,
        12,
        FinancialOperationKindV1::SettleReceivable {
            account: KEY.0,
            amount: ResourceAmountV1 {
                currency: C,
                count: 15,
            },
        },
    );
    a.apply(
        &[entry.clone(), settlement, paid],
        FinancialAdmissionV1::ModelProposal,
        FinancialFaultV1::None,
    )
    .unwrap();
    let mut replacement = entry;
    replacement.revision = 1;
    replacement.available_at = 20;
    replacement.kind = FinancialOperationKindV1::PositionFill {
        account: KEY.0,
        instrument: KEY.1,
        lots: 1,
        price: "100".parse().unwrap(),
    };
    let correction = op(
        4,
        20,
        FinancialOperationKindV1::Correction {
            target: 1,
            replacement: Box::new(replacement),
        },
    );
    let mut tail = op(
        (1 << 62) + 15,
        20,
        FinancialOperationKindV1::ModeledSettlementRevisionV3 {
            account: KEY.0,
            instrument: KEY.1,
            settlement_operation_id: 2,
            settlement_id: 2,
            currency: C,
            previous_total: 20,
            revised_total: 10,
            previous_remaining: 5,
            revised_remaining: -5,
            retained_supplied_total: false,
        },
    );
    tail.revision = 1;
    tail.causation_id = Some(4);
    (a, correction, tail)
}
#[test]
fn entire_packet_is_unpublished_until_one_commit_and_paid_cash_never_pulses() {
    let (mut a, c, t) = fixture(32);
    let before = a.state().clone();
    let p = a
        .preview_modeled_correction_v3(
            &c,
            KEY,
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(a.modeled_settlement_positions_v3(&p).unwrap()[0].1.lots, 1);
    let p = a
        .extend_modeled_correction_v3(p, &[t], FinancialAdmissionV1::ModelProposal)
        .unwrap();
    assert_eq!(a.state(), &before);
    a.commit(p, FinancialFaultV1::None).unwrap();
    let b = a.state().balances[&(KEY.0, C)];
    assert_eq!((b.available, b.receivable, b.payable), (1015, 0, 5));
    assert_eq!(a.state().positions[&KEY].realized_native_count, 10);
    assert_eq!(a.operation_count(), 5);
    assert_eq!(a.original_nonzero_fill_count(), Some(1));
}
#[test]
fn correction_and_tail_faults_capacity_and_bad_arithmetic_leave_original_owner_intact() {
    for fault in [
        FinancialFaultV1::AfterValidate,
        FinancialFaultV1::AfterPostings,
    ] {
        let (a, c, _) = fixture(32);
        let before = a.state().clone();
        assert!(
            a.preview_modeled_correction_v3(&c, KEY, FinancialAdmissionV1::ModelProposal, fault)
                .is_err()
        );
        assert_eq!(a.state(), &before);
        assert_eq!(a.operation_count(), 3);
    }
    for case in 0..5 {
        let (mut a, c, mut t) = fixture(if case == 0 { 4 } else { 32 });
        let before = a.state().clone();
        let mut p = a
            .preview_modeled_correction_v3(
                &c,
                KEY,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )
            .unwrap();
        if case == 1 {
            p.journal.fault = FinancialFaultV1::AfterPostings;
        }
        if case == 2 {
            if let FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                previous_total, ..
            } = &mut t.kind
            {
                *previous_total = 21;
            }
        }
        if case == 4 {
            if let FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                revised_total,
                revised_remaining,
                ..
            } = &mut t.kind
            {
                *revised_total = i64::MIN + 15;
                *revised_remaining = i64::MIN;
            }
        }
        if case == 3 {
            let p = a
                .extend_modeled_correction_v3(p, &[t], FinancialAdmissionV1::ModelProposal)
                .unwrap();
            assert!(a.commit(p, FinancialFaultV1::BeforeCommit).is_err());
        } else {
            assert!(
                a.extend_modeled_correction_v3(p, &[t], FinancialAdmissionV1::ModelProposal)
                    .is_err()
            );
        }
        assert_eq!(a.state(), &before);
        assert_eq!(a.operation_count(), 3);
    }
}
#[test]
fn stale_foreign_incomplete_and_misattributed_previews_cannot_publish() {
    for case in 0..6 {
        let (mut a, c, mut t) = fixture(32);
        let p = a
            .preview_modeled_correction_v3(
                &c,
                KEY,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )
            .unwrap();
        match case {
            0 => {
                let b = a.fork_checkpoint().unwrap();
                assert!(matches!(
                    b.extend_modeled_correction_v3(p, &[t], FinancialAdmissionV1::ModelProposal),
                    Err(FinancialErrorV1::StalePreview)
                ));
            }
            1 => {
                a.apply(
                    &[op(5, 20, FinancialOperationKindV1::Fee { account: KEY.0 })],
                    FinancialAdmissionV1::ModelProposal,
                    FinancialFaultV1::None,
                )
                .unwrap();
                assert!(matches!(
                    a.extend_modeled_correction_v3(p, &[t], FinancialAdmissionV1::ModelProposal),
                    Err(FinancialErrorV1::StalePreview)
                ));
            }
            _ => {
                if case == 2 {
                    assert!(
                        a.extend_modeled_correction_v3(p, &[], FinancialAdmissionV1::ModelProposal)
                            .is_err()
                    );
                    continue;
                }
                if case == 3 {
                    t.causation_id = None;
                } else if case == 4 {
                    t.operation_id = 7;
                    t.source_event_id = 7;
                } else {
                    t.available_at = 21;
                }
                assert!(
                    a.extend_modeled_correction_v3(p, &[t], FinancialAdmissionV1::ModelProposal)
                        .is_err()
                );
            }
        }
    }
}
#[test]
fn new_zero_inventory_settlement_and_uncomposed_model_revision_still_refuse() {
    let (mut a, _, t) = fixture(32);
    let before = a.state().clone();
    let s = op(
        5,
        20,
        FinancialOperationKindV1::PositionSettlement {
            account: KEY.0,
            instrument: KEY.1,
            price: "110".parse().unwrap(),
            payout: ResourceAmountV1 {
                currency: C,
                count: 10,
            },
            close: true,
            pending: true,
        },
    );
    assert!(
        a.apply(
            &[s],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None
        )
        .is_err()
    );
    assert!(
        a.apply(
            &[t],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None
        )
        .is_err()
    );
    assert_eq!(a.state(), &before);
}

#[test]
fn detached_correction_uses_original_orders_of_facts_and_commits_only_suffix() {
    let (mut original, correction, tail) = fixture(32);
    let lineage = FinancialCorrectionLineageV1::capture(&original, None, 32).unwrap();
    let mut successor = FinancialAccountV1::new(
        original.plan.clone(),
        original.state.clone(),
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    let later = op(7, 15, FinancialOperationKindV1::Fee { account: KEY.0 });
    for account in [&mut original, &mut successor] {
        account
            .apply(
                std::slice::from_ref(&later),
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
    }
    let prepare = |account: &FinancialAccountV1| {
        let preview = account
            .preview_modeled_correction_v3(
                &correction,
                KEY,
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
        account
            .extend_modeled_correction_v3(
                preview,
                std::slice::from_ref(&tail),
                FinancialAdmissionV1::RecordedFact,
            )
            .unwrap()
    };
    let view = lineage.correction_account(&successor).unwrap();
    let preview = lineage
        .local_preview(&successor, &view, prepare(&view))
        .unwrap();
    assert_eq!(successor.operation_count(), 1);
    original
        .commit(prepare(&original), FinancialFaultV1::None)
        .unwrap();
    successor.commit(preview, FinancialFaultV1::None).unwrap();
    assert_eq!(successor.state(), original.state());
    assert_eq!(
        successor
            .history
            .iter()
            .map(|row| row.operation_id)
            .collect::<Vec<_>>(),
        [
            later.operation_id,
            correction.operation_id,
            tail.operation_id
        ]
    );
    assert_eq!(successor.original_nonzero_fill_count(), Some(0));
    assert_eq!(successor.state().balances[&(KEY.0, C)].payable, 5);
    assert!(
        lineage
            .local_preview(&successor, &view, prepare(&view))
            .is_err()
    );
    let chained = FinancialCorrectionLineageV1::capture(&successor, Some(&lineage), 32).unwrap();
    assert_eq!(chained.operation(1), lineage.operation(1));
    assert_eq!(
        chained.operation(correction.operation_id),
        Some(&correction)
    );
}
