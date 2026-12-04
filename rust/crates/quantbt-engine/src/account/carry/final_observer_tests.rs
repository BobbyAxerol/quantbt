use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{cell::Cell, collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const C: CurrencyId = CurrencyId(0);
const I: InstrumentId = InstrumentId(0);

fn request(retention: FinancialRetentionV1) -> FinancialReplayRequestV1 {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![A],
            currencies: vec![NativeCurrencySpecV1 {
                quantum,
                rounding: RoundingMode::HalfEven,
                principal_limit: 1000,
            }],
            instruments: vec![FinancialInstrumentV1 {
                settlement: C,
                quantity_quantum: quantum,
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 64,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, C),
                NativeBalanceV1 {
                    available: 1000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots: 2,
                    average_entry: 10.0,
                    realized_native_count: 0,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![],
        admission: FinancialAdmissionV1::RecordedFact,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 3,
            reporting_currency: C,
            fx_to_reporting: vec![Some(FinancialPriceV1 {
                value: 1.0,
                economic_at: 0,
                available_at: 0,
                revision: 1,
                maximum_age_ns: 3,
            })],
            instrument_marks: vec![Some(FinancialPriceV1 {
                value: 10.0,
                economic_at: 0,
                available_at: 0,
                revision: 1,
                maximum_age_ns: 3,
            })],
            collateral_haircuts: vec![1.0],
            locked_collateral_eligible: vec![false],
            profile_revision: 0,
        },
    }
}

fn event(id: u64, at: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: 1,
        source_sequence: id,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action,
    }
}

fn bundle(fail: bool) -> CarryBundleV1 {
    let mut events = vec![
        event(
            1,
            1,
            CarryActionV1::FundingEntitlement {
                account: A,
                instrument: I,
                requested_lots: 99,
                reference: "10".parse().unwrap(),
            },
        ),
        event(
            2,
            2,
            CarryActionV1::FundingPayment {
                entitlement: 1,
                rate: "0.1".parse().unwrap(),
            },
        ),
    ];
    if fail {
        events.push(event(
            3,
            3,
            CarryActionV1::FundingPayment {
                entitlement: 99,
                rate: "0.1".parse().unwrap(),
            },
        ));
    }
    CarryBundleV1 {
        version: 1,
        events,
        maximum_events: 64,
        max_events_per_timestamp: 64,
        max_microstep: 64,
    }
}

#[test]
fn final_observer_runs_once_on_same_success_owner_without_economic_changes() {
    let old =
        run_budgeted_financial_carry_v1(request(FinancialRetentionV1::Audit), bundle(false), None)
            .unwrap();
    let calls = Cell::new(0);
    let (executed, observed) = run_financial_carry_with_final_observer_v1(
        request(FinancialRetentionV1::Audit),
        bundle(false),
        None,
        |s| {
            calls.set(calls.get() + 1);
            (
                s.account.owner,
                s.account.state().clone(),
                s.account.postings().to_vec(),
                s.state.funding_payments[&2].amount,
            )
        },
    );
    let new = executed.unwrap();
    let (owner, state, postings, paid) = observed.unwrap();
    assert_eq!(calls.get(), 1);
    assert_eq!(owner, new.0.account.owner);
    assert_eq!(state, *new.0.account.state());
    assert_eq!(state, *old.0.account.state());
    assert_eq!(postings, new.0.account.postings());
    assert_eq!(paid, -2);
    assert_eq!(state.balances[&(A, C)].available, 998);
    assert_eq!(new.0.account.postings(), old.0.account.postings());
    assert_eq!(new.1, old.1);
    assert_eq!(new.2, old.2);
}

#[test]
fn failed_run_observes_committed_prefix_once_and_keeps_original_error() {
    let old =
        run_budgeted_financial_carry_v1(request(FinancialRetentionV1::Audit), bundle(true), None)
            .unwrap_err();
    let calls = Cell::new(0);
    let (executed, observed) = run_financial_carry_with_final_observer_v1(
        request(FinancialRetentionV1::Audit),
        bundle(true),
        None,
        |s| {
            calls.set(calls.get() + 1);
            (s.account.owner, s.account.state().clone())
        },
    );
    let failure = executed.unwrap_err();
    let (owner, state) = observed.unwrap();
    assert_eq!(calls.get(), 1);
    assert_eq!(failure.financial.error, old.financial.error);
    assert_eq!(
        failure.financial.failed_operation,
        old.financial.failed_operation
    );
    assert_eq!(
        failure.financial.uncertain_operation,
        old.financial.uncertain_operation
    );
    let account = failure.financial.account.as_ref().unwrap();
    assert_eq!(owner, account.owner);
    assert_eq!(state, *account.state());
    assert_eq!(state, *old.financial.account.as_ref().unwrap().state());
    assert_eq!(state.balances[&(A, C)].available, 998);
}

#[test]
fn rejected_constructor_has_no_owner_and_never_calls_final_observer() {
    let mut invalid = request(FinancialRetentionV1::Audit);
    invalid.version = 99;
    let calls = Cell::new(0);
    let (result, observed) =
        run_financial_carry_with_final_observer_v1(invalid, bundle(false), None, |_| {
            calls.set(calls.get() + 1)
        });
    assert!(result.unwrap_err().financial.account.is_none());
    assert!(observed.is_none());
    assert_eq!(calls.get(), 0);
}

#[test]
fn projection_error_is_data_not_a_replacement_financial_result() {
    let (result, observed) = run_financial_carry_with_final_observer_v1(
        request(FinancialRetentionV1::Audit),
        bundle(false),
        None,
        |_| Err::<(), _>(FinancialErrorV1::Capacity),
    );
    assert_eq!(observed, Some(Err(FinancialErrorV1::Capacity)));
    assert_eq!(
        result.unwrap().0.account.state().balances[&(A, C)].available,
        998
    );
}

#[test]
fn observation_capture_is_detached_after_returned_owner_changes() {
    let (result, observed) = run_financial_carry_with_final_observer_v1(
        request(FinancialRetentionV1::Audit),
        bundle(false),
        None,
        |s| {
            s.account
                .capture_audit_snapshot(3, FinancialAuditBudgetV1::new(64, 128, 64, 256).unwrap())
                .unwrap()
        },
    );
    let mut account = result.unwrap().0.account;
    let snapshot = match observed.unwrap() {
        FinancialAuditCaptureV1::Complete(s) => s,
        _ => panic!("audit required"),
    };
    let count = snapshot.terminal_state().balances[&(A, C)].available;
    account
        .apply(
            &[FinancialOperationV1 {
                operation_id: 1,
                source_event_id: 1,
                causation_id: None,
                correlation_id: 1,
                economic_at: 4,
                available_at: 4,
                definition_revision: 0,
                revision: 0,
                kind: FinancialOperationKindV1::Capital {
                    from: None,
                    to: Some(A),
                    amount: ResourceAmountV1 {
                        currency: C,
                        count: 43,
                    },
                },
                fees: vec![],
                reservation: None,
            }],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(count, 998);
    assert_eq!(snapshot.terminal_state().balances[&(A, C)].available, 998);
    assert_eq!(account.state().balances[&(A, C)].available, 1041);
}

#[test]
fn legacy_retention_and_committed_economics_remain_equal_without_audit_copy() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let (result, observed) = run_financial_carry_with_final_observer_v1(
            request(retention),
            bundle(false),
            None,
            |_| (),
        );
        assert_eq!(observed, Some(()));
        let output = result.unwrap();
        assert_eq!(output.0.account.state().balances[&(A, C)].available, 998);
        assert_eq!(
            output.1.trace.is_empty(),
            retention == FinancialRetentionV1::Score
        );
    }
}
