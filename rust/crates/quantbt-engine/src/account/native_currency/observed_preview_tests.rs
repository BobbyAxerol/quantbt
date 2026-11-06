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
