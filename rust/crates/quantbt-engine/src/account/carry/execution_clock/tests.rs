use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::sync::Arc;
fn fixture(
    retention: FinancialRetentionV1,
    operations: Vec<FinancialOperationV1>,
    events: Vec<CarryEventV1>,
) -> CarrySessionV1 {
    let q = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![AccountId(0)],
                currencies: vec![NativeCurrencySpecV1 {
                    quantum: q,
                    rounding: RoundingMode::HalfEven,
                    principal_limit: 0,
                }],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: CurrencyId(0),
                    quantity_quantum: q,
                    multiplier: "1".parse().unwrap(),
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                }],
                maximum_operations: 32,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::from([(
                    (AccountId(0), CurrencyId(0)),
                    NativeBalanceV1 {
                        available: 1000,
                        ..Default::default()
                    },
                )]),
                positions: BTreeMap::new(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations,
            admission: FinancialAdmissionV1::ModelProposal,
            retention,
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: CurrencyId(0),
                fx_to_reporting: vec![None],
                instrument_marks: vec![None],
                collateral_haircuts: vec![1.],
                locked_collateral_eligible: vec![false],
                profile_revision: 1,
            },
        },
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 64,
            max_events_per_timestamp: 16,
            max_microstep: 8,
        },
    )
    .unwrap()
}
fn event(id: u64, at: i64) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id,
        source_sequence: 0,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::MarkObservation {
            instrument: InstrumentId(0),
            value: 100.,
            maximum_age_ns: 100,
        },
    }
}
fn fill() -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: 1,
        source_event_id: 999,
        causation_id: None,
        correlation_id: 555,
        economic_at: 1,
        available_at: 1,
        definition_revision: 1,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: AccountId(0),
            instrument: InstrumentId(0),
            lots: 2,
            price: "100".parse().unwrap(),
        },
        fees: vec![],
        reservation: None,
    }
}

#[test]
fn actual_ordinal_is_retained_instead_of_sorting_event_identity() {
    let mut s = fixture(
        FinancialRetentionV1::Audit,
        vec![],
        vec![event(30, 1), event(10, 2)],
    );
    s.advance_through(2).unwrap();
    let c = s.capture_execution_clock_v2(2, 16).unwrap().unwrap();
    assert_eq!(
        c.events
            .iter()
            .map(|e| (e.event_id, e.dispatch_ordinal))
            .collect::<Vec<_>>(),
        vec![(30, 1), (10, 2)]
    );
    assert_eq!(
        (
            c.registered_events,
            c.pending_events,
            c.complete_owner,
            c.root_mapping_complete
        ),
        (2, 0, true, true)
    );
}
#[test]
fn raw_financial_root_binds_its_actual_node_not_source_or_correlation_aliases() {
    let mut s = fixture(
        FinancialRetentionV1::Audit,
        vec![fill()],
        vec![event(999, 2), event(555, 3)],
    );
    s.advance_through(3).unwrap();
    let before = s.account.state().clone();
    let work = s.actual_work_snapshot();
    let c = s.capture_execution_clock_v2(3, 16).unwrap().unwrap();
    assert_eq!(
        c.roots,
        vec![FinancialRootClockV2 {
            operation_id: 1,
            kind: "PositionFill",
            event_id: Some(1),
            dispatch_ordinal: Some(1),
            binding: "RAW_INPUT"
        }]
    );
    assert_eq!(s.account.state(), &before);
    assert_eq!(s.actual_work_snapshot(), work);
}
#[test]
fn budget_and_observation_refusals_never_truncate_or_change_the_owner() {
    let mut s = fixture(
        FinancialRetentionV1::Audit,
        vec![fill()],
        vec![event(10, 2)],
    );
    s.advance_through(2).unwrap();
    let before = s.account.state().clone();
    assert!(matches!(
        s.capture_execution_clock_v2(2, 2),
        Err(FinancialErrorV1::Capacity)
    ));
    assert!(s.capture_execution_clock_v2(2, 0).is_err());
    assert!(s.capture_execution_clock_v2(1, 16).is_err());
    let c = s.capture_execution_clock_v2(2, 3).unwrap().unwrap();
    assert_eq!((c.events.len(), c.roots.len()), (2, 1));
    assert_eq!(s.account.state(), &before);
}
#[test]
fn omitted_retention_does_not_mint_clock_evidence() {
    for retention in [FinancialRetentionV1::Score, FinancialRetentionV1::Compact] {
        let mut s = fixture(retention, vec![fill()], vec![]);
        s.advance_through(1).unwrap();
        assert_eq!(s.capture_execution_clock_v2(1, 16).unwrap(), None);
    }
}
#[test]
fn future_registered_events_are_charged_without_being_claimed_dispatched() {
    let mut s = fixture(
        FinancialRetentionV1::Audit,
        vec![fill()],
        vec![event(10, 2)],
    );
    s.advance_through(1).unwrap();
    assert!(matches!(
        s.capture_execution_clock_v2(1, 2),
        Err(FinancialErrorV1::Capacity)
    ));
    let c = s.capture_execution_clock_v2(1, 3).unwrap().unwrap();
    assert_eq!(
        (
            c.registered_events,
            c.pending_events,
            c.events.len(),
            c.roots.len()
        ),
        (2, 1, 1, 1)
    );
}
#[test]
fn a_failed_dispatch_is_retained_as_partial_owner_evidence() {
    let mut bad = event(10, 2);
    bad.action = CarryActionV1::FundingPayment {
        entitlement: 99,
        rate: "0.01".parse().unwrap(),
    };
    let mut s = fixture(FinancialRetentionV1::Audit, vec![fill()], vec![bad]);
    assert!(s.advance_through(2).is_err());
    let c = s.capture_execution_clock_v2(2, 16).unwrap().unwrap();
    assert!(!c.complete_owner);
    assert_eq!(c.events.len(), 2);
    assert_eq!(c.roots.len(), 1);
}
#[test]
fn checkpoint_restores_the_existing_actual_ordinals_under_a_fresh_owner() {
    use crate::session::CallerStateV1;
    let mut s = fixture(
        FinancialRetentionV1::Audit,
        vec![fill()],
        vec![event(10, 2)],
    );
    s.enable_durable_checkpoints_v1().unwrap();
    s.advance_through(1).unwrap();
    let before = s.capture_execution_clock_v2(1, 16).unwrap().unwrap();
    let bytes = s
        .durable_checkpoint_v1(CallerStateV1::new("clock-test.v1".into(), vec![7]).unwrap())
        .unwrap();
    let mut target = fixture(
        FinancialRetentionV1::Audit,
        vec![fill()],
        vec![event(10, 2)],
    );
    let packet = target
        .decode_durable_checkpoint_v1(&bytes, "clock-test.v1")
        .unwrap();
    target
        .restore_financial_checkpoint_v1(packet, "clock-test.v1")
        .unwrap();
    let restored = target.capture_execution_clock_v2(1, 16).unwrap().unwrap();
    assert_ne!(before.account_owner, restored.account_owner);
    assert_eq!(before.events, restored.events);
    assert_eq!(before.roots, restored.roots);
    target.advance_through(2).unwrap();
    let end = target.capture_execution_clock_v2(2, 16).unwrap().unwrap();
    assert_eq!(end.events[1].dispatch_ordinal, 2);
}
