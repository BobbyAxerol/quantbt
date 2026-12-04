use super::*;
use crate::account::native_currency::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::DecimalQuantumV1,
};
use std::{collections::BTreeMap, sync::Arc};

#[test]
fn panic_after_commit_preserves_cash_and_poisons_both_owners() {
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![AccountId(0)],
            currencies: vec![NativeCurrencySpecV1 {
                quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
                rounding: quantbt_domain::quantity_contract::RoundingMode::HalfEven,
                principal_limit: 0,
            }],
            instruments: vec![],
            maximum_operations: 8,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::new(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![],
        admission: FinancialAdmissionV1::RecordedFact,
        retention: FinancialRetentionV1::Audit,
        valuation: FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: CurrencyId(0),
            fx_to_reporting: vec![],
            instrument_marks: vec![],
            collateral_haircuts: vec![],
            locked_collateral_eligible: vec![],
            profile_revision: 0,
        },
    };
    let bundle = CarryBundleV1 {
        version: 1,
        events: vec![],
        maximum_events: 8,
        max_events_per_timestamp: 8,
        max_microstep: 8,
    };
    let mut session = CarrySessionV1::new(request, bundle).unwrap();
    let result = session.guarded_dispatch(99, |s| {
        s.account
            .apply(
                &[FinancialOperationV1 {
                    operation_id: 1,
                    source_event_id: 1,
                    causation_id: None,
                    correlation_id: 0,
                    economic_at: 0,
                    available_at: 0,
                    definition_revision: 0,
                    revision: 0,
                    kind: FinancialOperationKindV1::Capital {
                        from: None,
                        to: Some(AccountId(0)),
                        amount: ResourceAmountV1 {
                            currency: CurrencyId(0),
                            count: 100,
                        },
                    },
                    fees: vec![],
                    reservation: None,
                }],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
        panic!("injected after actual financial commit");
    });
    assert_eq!(result, Err(FinancialErrorV1::CommittedOutputIncomplete));
    assert_eq!(
        session.account().state().balances[&(AccountId(0), CurrencyId(0))].available,
        100
    );
    assert_eq!(session.account().last_committed_operation(), Some(1));
    assert!(session.account().poisoned());
    assert!(session.account().fork_checkpoint().is_err());
    assert!(session.checkpoint().is_err());
    assert!(session.advance_through(1).is_err());
}
