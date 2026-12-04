//! Approved Q121-12 historical entitlement: no alternative account engine.
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use quantbt_engine::account::{carry::*, native_currency::*};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const I: InstrumentId = InstrumentId(0);
const Q: CurrencyId = CurrencyId(0);

fn fill(id: u64, at: i64, lots: i64) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 0,
        economic_at: at,
        available_at: at,
        definition_revision: 0,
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

fn event(id: u64, economic_at: i64, available_at: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id,
        source_sequence: 0,
        economic_at,
        available_at,
        received_at: available_at,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action,
    }
}

fn session(retention: FinancialRetentionV1, publication: i64) -> CarrySessionV1 {
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![A],
        currencies: vec![NativeCurrencySpecV1 {
            quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
            rounding: RoundingMode::HalfEven,
            principal_limit: 0,
        }],
        instruments: vec![FinancialInstrumentV1 {
            settlement: Q,
            quantity_quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
            multiplier: "1".parse().unwrap(),
            product: FinancialProductV1::Linear,
            price_domain: PriceDomain::Positive,
        }],
        maximum_operations: 64,
    });
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan,
        opening: FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, Q),
                NativeBalanceV1 {
                    available: 100_000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots: -3,
                    average_entry: 100.0,
                    realized_native_count: 0,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![fill(1, 5, 1), fill(2, 10, 2)],
        admission: FinancialAdmissionV1::RecordedFact,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: Q,
            fx_to_reporting: vec![],
            instrument_marks: vec![],
            collateral_haircuts: vec![],
            locked_collateral_eligible: vec![],
            profile_revision: 0,
        },
    };
    let events = vec![
        event(
            1001,
            10,
            publication,
            CarryActionV1::FundingEntitlement {
                account: A,
                instrument: I,
                requested_lots: -99,
                reference: "100".parse().unwrap(),
            },
        ),
        event(
            1002,
            22,
            22,
            CarryActionV1::FundingPayment {
                entitlement: 1001,
                rate: "0.001".parse().unwrap(),
            },
        ),
    ];
    CarrySessionV1::new(
        request,
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 64,
            max_events_per_timestamp: 32,
            max_microstep: 16,
        },
    )
    .unwrap()
}

#[test]
fn delayed_and_timely_default_boundaries_use_same_actual_lots_not_publication_position() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut timely = session(retention, 10);
        let mut late = session(retention, 20);
        timely.advance_through(19).unwrap();
        late.advance_through(19).unwrap();
        assert_eq!(late.account().state().positions[&(A, I)].lots, 0);
        assert!(late.carry_state().entitlements.is_empty());
        timely.advance_through(22).unwrap();
        late.advance_through(22).unwrap();
        assert_eq!(timely.carry_state().entitlements[&1001].lots, -2);
        assert_eq!(late.carry_state().entitlements[&1001].lots, -2);
        assert_eq!(late.account().state().balances[&(A, Q)].available, 100_020);
        assert_eq!(timely.account().state(), late.account().state());
        let fork = late.checkpoint().unwrap();
        assert_eq!(fork.carry_state().entitlements[&1001].lots, -2);
    }
}
