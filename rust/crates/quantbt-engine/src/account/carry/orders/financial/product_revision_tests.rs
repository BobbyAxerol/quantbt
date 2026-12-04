//! Same order financial packet and projected effects, not another account book.
use super::*;
use crate::account::products::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};
const A: AccountId = AccountId(7);
const C: CurrencyId = CurrencyId(0);
const I: InstrumentId = InstrumentId(0);
fn dec(s: &str) -> quantbt_domain::quantity_contract::ExactDecimalV1 {
    s.parse().unwrap()
}
fn px(value: f64) -> FinancialPriceV1 {
    FinancialPriceV1 {
        value,
        economic_at: 0,
        available_at: 0,
        revision: 1,
        maximum_age_ns: 1000,
    }
}
fn fill() -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: 1,
        source_event_id: 1,
        causation_id: None,
        correlation_id: 1,
        economic_at: 1,
        available_at: 1,
        definition_revision: 1,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots: 2,
            price: dec("100"),
        },
        fees: vec![FinancialFeeV1 {
            currency: C,
            count: 2,
            source_id: 1,
        }],
        reservation: None,
    }
}
fn correction() -> FinancialOperationV1 {
    let mut replacement = fill();
    replacement.available_at = 10;
    replacement.revision = 1;
    replacement.kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: I,
        lots: 1,
        price: dec("90"),
    };
    replacement.fees[0].count = 1;
    FinancialOperationV1 {
        operation_id: 2,
        source_event_id: 2,
        economic_at: 10,
        available_at: 10,
        kind: FinancialOperationKindV1::Correction {
            target: 1,
            replacement: Box::new(replacement),
        },
        fees: vec![],
        ..fill()
    }
}
fn event(id: u64, at: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: 100,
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
fn owner() -> CarrySessionV1 {
    let events = vec![
        event(
            100,
            0,
            CarryActionV1::Product(ProductActionV1::Define(ProductProfileV1 {
                instrument: I,
                kind: ProductKindV1::LinearFuture,
                quote: C,
                settlement: C,
                strike: dec("0"),
                last_trade: 99,
                fixing_start: 100,
                fixing_end: 100,
                expires_at: 100,
                earliest_payment: 100,
                allow_early_termination: false,
            })),
        ),
        event(
            101,
            15,
            CarryActionV1::MarkObservation {
                instrument: I,
                value: 105.,
                maximum_age_ns: 1000,
            },
        ),
        event(
            102,
            20,
            CarryActionV1::Product(ProductActionV1::Fixing {
                instrument: I,
                value: dec("110"),
                window_start: 20,
                window_end: 20,
                final_fixing: false,
            }),
        ),
        event(
            103,
            20,
            CarryActionV1::Product(ProductActionV1::Variation {
                account: A,
                instrument: I,
                fixing: 102,
                pending: false,
            }),
        ),
    ];
    let mut s = CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A],
                currencies: vec![NativeCurrencySpecV1 {
                    quantum: DecimalQuantumV1::new(dec("1")).unwrap(),
                    rounding: RoundingMode::HalfEven,
                    principal_limit: 0,
                }],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: C,
                    quantity_quantum: DecimalQuantumV1::new(dec("1")).unwrap(),
                    multiplier: dec("1"),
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
                positions: BTreeMap::new(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations: vec![fill()],
            admission: FinancialAdmissionV1::RecordedFact,
            retention: FinancialRetentionV1::Audit,
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: C,
                fx_to_reporting: vec![Some(px(1.))],
                instrument_marks: vec![Some(px(100.))],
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
    .unwrap();
    s.advance_through(10).unwrap();
    s
}
#[test]
fn corrected_order_packet_uses_projected_basis_and_publishes_only_after_commit() {
    let mut s = owner();
    let packet = s
        .prepare_order_financial(&[correction()], FinancialAdmissionV1::RecordedFact)
        .unwrap();
    assert_eq!(packet.state.products.trade_basis[&(A, I)], 90.);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.);
    assert_eq!(s.account().state().balances[&(A, C)].available, 998);
    s.commit_order_financial(packet).unwrap();
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.);
    assert_eq!(s.account().state().balances[&(A, C)].available, 999);
    s.advance_through(20).unwrap();
    assert_eq!(s.account().state().balances[&(A, C)].available, 1019);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 90.);
    assert_eq!(s.account().state().positions[&(A, I)].average_entry, 110.);
}
#[test]
fn stale_actor_packet_cannot_publish_corrected_product_metadata() {
    let mut s = owner();
    let packet = s
        .prepare_order_financial(&[correction()], FinancialAdmissionV1::RecordedFact)
        .unwrap();
    s.advance_through(15).unwrap();
    assert_eq!(
        s.commit_order_financial(packet),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.);
    assert_eq!(s.account().state().balances[&(A, C)].available, 998);
}
#[test]
fn foreign_account_preview_cannot_publish_corrected_product_metadata() {
    let s = owner();
    let packet = s
        .prepare_order_financial(&[correction()], FinancialAdmissionV1::RecordedFact)
        .unwrap();
    let mut other = s.checkpoint().unwrap();
    assert_eq!(
        other.commit_order_financial(packet),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(other.carry_state().products.trade_basis[&(A, I)], 100.);
    assert_eq!(other.account().state(), s.account().state());
}
