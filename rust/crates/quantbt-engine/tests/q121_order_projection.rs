use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use quantbt_engine::{account::native_currency::*, orders::received_v1::*};
use std::{collections::BTreeMap, sync::Arc};

fn account(retention: FinancialRetentionV1) -> FinancialAccountV1 {
    let currency = NativeCurrencySpecV1 {
        quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![AccountId(0)],
        currencies: vec![currency.clone(), currency],
        instruments: vec![],
        maximum_operations: 100,
    });
    let mut balances = BTreeMap::new();
    balances.insert(
        (AccountId(0), CurrencyId(0)),
        NativeBalanceV1 {
            available: 10000,
            ..Default::default()
        },
    );
    FinancialAccountV1::new(
        plan,
        FinancialStateV1 {
            balances,
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        retention,
    )
    .unwrap()
}
fn buy() -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: 1,
        source_event_id: 1,
        causation_id: None,
        correlation_id: 0,
        economic_at: 10,
        available_at: 10,
        definition_revision: 0,
        revision: 0,
        kind: FinancialOperationKindV1::SpotFill {
            account: AccountId(0),
            base: CurrencyId(1),
            quote: CurrencyId(0),
            base_count: 100,
            price: "10".parse().unwrap(),
        },
        fees: vec![FinancialFeeV1 {
            currency: CurrencyId(1),
            count: 1,
            source_id: 1,
        }],
        reservation: None,
    }
}

#[test]
fn score_retention_still_delivers_exact_committed_net_output_at_receive_time() {
    let mut a = account(FinancialRetentionV1::Score);
    let mut client = ReceivedProjectionV1::new(a.state(), 0, 10).unwrap();
    let preview = a
        .preview_batch(
            &[buy()],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        a.state().balances[&(AccountId(0), CurrencyId(0))].available,
        10000
    );
    let (_, effects) = a.commit_observed(preview, FinancialFaultV1::None).unwrap();
    assert!(a.postings().is_empty());
    assert_eq!(effects.balances.len(), 2);
    assert_eq!(client.balances[&(AccountId(0), CurrencyId(0))][0], 10000);
    let fact = ReceivedFinancialFactV1 {
        report_id: 1,
        economic_at: 10,
        available_at: 10,
        received_at: 12,
        effects,
    };
    assert!(client.deliver(fact.clone(), 11).is_err());
    client.deliver(fact.clone(), 12).unwrap();
    assert_eq!(client.balances[&(AccountId(0), CurrencyId(0))][0], 9000);
    assert_eq!(client.balances[&(AccountId(0), CurrencyId(1))][0], 99);
    assert!(!client.deliver(fact, 12).unwrap());
    assert_eq!(client.balances[&(AccountId(0), CurrencyId(1))][0], 99);
}

#[test]
fn foreign_or_stale_preview_cannot_emit_effects_or_mutate_finance() {
    let a = account(FinancialRetentionV1::Audit);
    let preview = a
        .preview_batch(
            &[buy()],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    let mut b = account(FinancialRetentionV1::Audit);
    assert!(matches!(
        b.commit_observed(preview, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    ));
    assert_eq!(b.operation_count(), 0);
    assert_eq!(
        b.state().balances[&(AccountId(0), CurrencyId(0))].available,
        10000
    );
}

#[test]
fn precommit_fault_does_not_return_observable_phantom_effects() {
    let mut a = account(FinancialRetentionV1::Compact);
    let preview = a
        .preview_batch(
            &[buy()],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert!(matches!(
        a.commit_observed(preview, FinancialFaultV1::BeforeCommit),
        Err(FinancialErrorV1::InjectedPrecommit)
    ));
    assert_eq!(a.operation_count(), 0);
    assert_eq!(
        a.state().balances[&(AccountId(0), CurrencyId(0))].available,
        10000
    );
}
