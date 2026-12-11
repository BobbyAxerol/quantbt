use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

fn account(retention: FinancialRetentionV1) -> FinancialAccountV1 {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    FinancialAccountV1::new(
        Arc::new(FinancialPlanV1 {
            accounts: vec![AccountId(0)],
            currencies: vec![NativeCurrencySpecV1 {
                quantum,
                rounding: RoundingMode::HalfEven,
                principal_limit: 0,
            }],
            instruments: vec![FinancialInstrumentV1 {
                settlement: CurrencyId(0),
                quantity_quantum: quantum,
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 32,
        }),
        FinancialStateV1 {
            balances: BTreeMap::from([(
                (AccountId(0), CurrencyId(0)),
                NativeBalanceV1 {
                    available: 20000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        retention,
    )
    .unwrap()
}

fn fill(id: u64, lots: i64, price: &str) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 1,
        economic_at: 1,
        available_at: 1,
        definition_revision: 1,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: AccountId(0),
            instrument: InstrumentId(0),
            lots,
            price: price.parse().unwrap(),
        },
        fees: vec![FinancialFeeV1 {
            currency: CurrencyId(0),
            count: 1,
            source_id: id,
        }],
        reservation: None,
    }
}

#[test]
fn sequential_position_observer_uses_same_journal_before_each_price_level() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut owner = account(retention);
        let original = owner.state().clone();
        let operations = [fill(1, 3, "100"), fill(2, 2, "110"), fill(3, -6, "90")];
        let mut facts = Vec::new();
        let preview = owner
            .preview_batch_observed(
                &operations,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
                &mut |operation, effects| {
                    facts.push((operation.operation_id, effects));
                    Ok(())
                },
            )
            .unwrap();
        assert_eq!(owner.state(), &original);
        let positions: Vec<_> = facts
            .iter()
            .map(|(_, effects)| {
                let row = effects.positions[0];
                (row.before.lots, row.after.lots, row.after.average_entry)
            })
            .collect();
        assert_eq!(positions, vec![(0, 3, 100.0), (3, 5, 104.0), (5, -1, 90.0)]);
        let (_, committed) = owner
            .commit_observed(preview, FinancialFaultV1::None)
            .unwrap();
        let position = owner.state().positions[&(AccountId(0), InstrumentId(0))];
        assert_eq!(position.realized_native_count, -70);
        assert_eq!(
            owner.state().balances[&(AccountId(0), CurrencyId(0))].available,
            19927
        );
        let cash_delta: i64 = facts
            .iter()
            .flat_map(|(_, effects)| &effects.balances)
            .map(|row| row.after.available - row.before.available)
            .sum();
        assert_eq!(cash_delta, -73);
        assert_eq!(
            committed.balances[0].after.available - committed.balances[0].before.available,
            cash_delta
        );
    }
}

#[test]
fn rejected_observer_and_injected_fault_leave_owner_and_history_unmodified() {
    let owner = account(FinancialRetentionV1::Score);
    let original = owner.state().clone();
    let operations = [fill(1, 3, "100"), fill(2, 2, "110")];
    let mut calls = 0;
    let failed = owner.preview_batch_observed(
        &operations,
        FinancialAdmissionV1::ModelProposal,
        FinancialFaultV1::None,
        &mut |_, _| {
            calls += 1;
            if calls == 2 {
                Err(FinancialErrorV1::InjectedPrecommit)
            } else {
                Ok(())
            }
        },
    );
    assert!(matches!(failed, Err(FinancialErrorV1::InjectedPrecommit)));
    assert_eq!(owner.state(), &original);
    assert_eq!(owner.operation_count(), 0);
    let failed = owner.preview_batch_observed(
        &operations,
        FinancialAdmissionV1::ModelProposal,
        FinancialFaultV1::AfterPostings,
        &mut |_, _| panic!("fault precedes observation"),
    );
    assert!(matches!(failed, Err(FinancialErrorV1::InjectedPrecommit)));
    assert_eq!(owner.state(), &original);
}

#[test]
fn same_instrument_hedge_posts_and_restores_each_leg_against_one_cash_balance() {
    let mut owner = account(FinancialRetentionV1::Audit);
    let physical = AccountId(0);
    let instrument = InstrumentId(0);
    let currency = CurrencyId(0);
    let long = PositionSideV1::Long;
    let short = PositionSideV1::Short;
    let hedge_fill = |id, position_side, lots, price: &str| {
        let mut operation = fill(id, lots, price);
        operation.economic_at = id as i64;
        operation.available_at = id as i64;
        operation.kind = FinancialOperationKindV1::PositionFillBySide {
            account: physical,
            instrument,
            position_side,
            lots,
            price: price.parse().unwrap(),
        };
        operation
    };
    let operations = [
        hedge_fill(1, long, 3, "100"),
        hedge_fill(2, short, -2, "105"),
        hedge_fill(3, long, -1, "110"),
        hedge_fill(4, short, 1, "90"),
    ];
    owner
        .apply(
            &operations,
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    let position = |side| owner.position(physical, instrument, side).unwrap();
    assert_eq!(
        (position(long).lots, position(long).realized_native_count),
        (2, 10)
    );
    assert_eq!(
        (position(short).lots, position(short).realized_native_count),
        (-1, 15)
    );
    assert_eq!(owner.state().balances.len(), 1);
    assert_eq!(
        owner.state().balances[&(physical, currency)].available,
        20021
    );
    let price = |value| {
        Some(FinancialPriceV1 {
            value,
            economic_at: 4,
            available_at: 4,
            revision: 1,
            maximum_age_ns: 1,
        })
    };
    let frame = FinancialValuationFrameV1 {
        as_of: 4,
        reporting_currency: currency,
        fx_to_reporting: vec![price(1.0)],
        instrument_marks: vec![price(110.0)],
        collateral_haircuts: vec![1.0],
        locked_collateral_eligible: vec![false],
        profile_revision: 1,
    };
    let valuation = owner.full_valuation(&frame).unwrap();
    assert_eq!(valuation.nav, Some(20036.0));
    assert_eq!(valuation.positions.len(), 2);
    let history_lots = |side| {
        owner.position_lots_before_by_side_with_history(physical, instrument, side, 3, 4, None)
    };
    assert_eq!(history_lots(long), Ok(3));
    assert_eq!(history_lots(short), Ok(-2));
    assert!(history_lots(PositionSideV1::Net).is_err());

    let budget = FinancialAuditBudgetV1::new(32, 64, 32, 128).unwrap();
    let FinancialAuditCaptureV1::Complete(audit) = owner.capture_audit_snapshot(4, budget).unwrap()
    else {
        panic!("expected complete hedge audit");
    };
    assert_eq!(audit.original_nonzero_fill_count(), Some(4));
    let sides: Vec<_> = audit
        .position_postings()
        .iter()
        .map(|posting| split_position_key_v1(posting.key).unwrap())
        .collect();
    assert_eq!(
        sides,
        [
            (physical, instrument, long),
            (physical, instrument, short),
            (physical, instrument, long),
            (physical, instrument, short)
        ]
    );
    let restored = owner.fork_checkpoint().unwrap();
    restored.validate_durable_checkpoint().unwrap();
    assert_eq!(restored.state(), owner.state());
    assert_eq!(restored.full_valuation(&frame).unwrap(), valuation);

    let original = owner.state().clone();
    for invalid in [
        hedge_fill(5, long, -3, "110"),
        hedge_fill(5, short, 2, "90"),
        hedge_fill(5, PositionSideV1::Net, 1, "100"),
        FinancialOperationV1 {
            economic_at: 5,
            available_at: 5,
            ..fill(5, 1, "100")
        },
    ] {
        assert!(
            owner
                .apply(
                    &[invalid],
                    FinancialAdmissionV1::RecordedFact,
                    FinancialFaultV1::None
                )
                .is_err()
        );
        assert_eq!(owner.state(), &original);
        assert_eq!(owner.operation_count(), 4);
    }
    assert_eq!(
        position_key_v1(physical, instrument, PositionSideV1::Net).unwrap(),
        (physical, instrument)
    );
}
