//! Literal continuation controls, frozen before the admitted source gate.
use super::*;
use crate::{
    account::{native_currency::*, products::*},
    orders::execution_v1::*,
    session::CallerStateV1,
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};
const A: AccountId = AccountId(0);
const B: AccountId = AccountId(1);
const USD: CurrencyId = CurrencyId(0);
const EUR: CurrencyId = CurrencyId(1);
const I: InstrumentId = InstrumentId(0);
const FUTURE: InstrumentId = InstrumentId(1);
fn decimal(s: &str) -> quantbt_domain::quantity_contract::ExactDecimalV1 {
    s.parse().unwrap()
}
fn caller() -> CallerStateV1 {
    CallerStateV1::new("test.financial.caller.v1".into(), vec![4, 7, 1]).unwrap()
}
fn event(id: u64, at: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id + 100,
        source_sequence: 0,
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
fn fixture(
    events: Vec<CarryEventV1>,
    operations: Vec<FinancialOperationV1>,
    retention: FinancialRetentionV1,
) -> CarrySessionV1 {
    let q = DecimalQuantumV1::new(decimal("1")).unwrap();
    let price = |v| {
        Some(FinancialPriceV1 {
            value: v,
            economic_at: 0,
            available_at: 0,
            revision: 1,
            maximum_age_ns: 1000,
        })
    };
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A, B],
                currencies: vec![
                    NativeCurrencySpecV1 {
                        quantum: q,
                        rounding: RoundingMode::HalfEven,
                        principal_limit: 1000
                    };
                    2
                ],
                instruments: vec![
                    FinancialInstrumentV1 {
                        settlement: USD,
                        quantity_quantum: q,
                        multiplier: decimal("1"),
                        product: FinancialProductV1::Linear,
                        price_domain: PriceDomain::Positive
                    };
                    2
                ],
                maximum_operations: 256,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::from([
                    (
                        (A, USD),
                        NativeBalanceV1 {
                            available: 1000,
                            ..Default::default()
                        },
                    ),
                    (
                        (A, EUR),
                        NativeBalanceV1 {
                            available: 50,
                            ..Default::default()
                        },
                    ),
                ]),
                positions: BTreeMap::from([
                    (
                        (A, I),
                        FinancialPositionV1 {
                            lots: 2,
                            average_entry: 100.0,
                            realized_native_count: 0,
                        },
                    ),
                    (
                        (A, FUTURE),
                        FinancialPositionV1 {
                            lots: 1,
                            average_entry: 100.0,
                            realized_native_count: 0,
                        },
                    ),
                ]),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations,
            admission: FinancialAdmissionV1::RecordedFact,
            retention,
            valuation: FinancialValuationFrameV1 {
                as_of: 300,
                reporting_currency: USD,
                fx_to_reporting: vec![price(1.0), price(2.0)],
                instrument_marks: vec![price(100.0); 2],
                collateral_haircuts: vec![1.0; 2],
                locked_collateral_eligible: vec![false; 2],
                profile_revision: 1,
            },
        },
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 2048,
            max_events_per_timestamp: 128,
            max_microstep: 64,
        },
    )
    .unwrap()
}
fn fill() -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: 1,
        source_event_id: 1,
        causation_id: None,
        correlation_id: 1,
        economic_at: 10,
        available_at: 10,
        definition_revision: 0,
        revision: 0,
        kind: FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots: -1,
            price: decimal("110"),
        },
        fees: vec![FinancialFeeV1 {
            currency: USD,
            count: 1,
            source_id: 1,
        }],
        reservation: None,
    }
}
fn combined() -> CarrySessionV1 {
    let mut replacement = fill();
    replacement.revision = 1;
    replacement.available_at = 20;
    replacement.kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: I,
        lots: -1,
        price: decimal("105"),
    };
    replacement.fees[0].count = 2;
    let correction = FinancialOperationV1 {
        operation_id: 2,
        source_event_id: 2,
        causation_id: None,
        correlation_id: 1,
        economic_at: 20,
        available_at: 20,
        definition_revision: 0,
        revision: 1,
        kind: FinancialOperationKindV1::Correction {
            target: 1,
            replacement: Box::new(replacement),
        },
        fees: vec![],
        reservation: None,
    };
    let events = vec![
        event(
            11,
            11,
            CarryActionV1::FundingEntitlement {
                account: A,
                instrument: I,
                requested_lots: 99,
                reference: decimal("110"),
            },
        ),
        event(
            12,
            12,
            CarryActionV1::FundingPayment {
                entitlement: 11,
                rate: decimal("0.1"),
            },
        ),
        event(
            21,
            21,
            CarryActionV1::BorrowTerms {
                account: A,
                currency: EUR,
                terms: BorrowTermsV1 {
                    rate: decimal("0.1"),
                    law: RateLawV1::PerPeriod,
                    period_ns: 10,
                    free_count: 0,
                    capacity: 100,
                    grace_until: 0,
                    available_at: 21,
                    maximum_age_ns: 1000,
                    minimum_accrual_count: 0,
                },
            },
        ),
        event(
            22,
            21,
            CarryActionV1::Borrow {
                account: A,
                currency: EUR,
                count: 20,
            },
        ),
        {
            let mut e = event(
                25,
                25,
                CarryActionV1::FundingCorrection {
                    payment: 12,
                    rate: decimal("0.2"),
                },
            );
            e.revision = 1;
            e
        },
        event(
            26,
            26,
            CarryActionV1::Product(ProductActionV1::Define(ProductProfileV1 {
                instrument: FUTURE,
                kind: ProductKindV1::LinearFuture,
                quote: USD,
                settlement: USD,
                strike: decimal("0"),
                last_trade: 100,
                fixing_start: 27,
                fixing_end: 28,
                expires_at: 100,
                earliest_payment: 100,
                allow_early_termination: false,
            })),
        ),
        event(
            28,
            28,
            CarryActionV1::Product(ProductActionV1::Fixing {
                instrument: FUTURE,
                value: decimal("120"),
                window_start: 27,
                window_end: 28,
                final_fixing: false,
            }),
        ),
        {
            let mut e = event(
                30,
                28,
                CarryActionV1::Product(ProductActionV1::Variation {
                    account: A,
                    instrument: FUTURE,
                    fixing: 28,
                    pending: true,
                }),
            );
            e.available_at = 30;
            e.received_at = 30;
            e
        },
        event(
            31,
            31,
            CarryActionV1::Accrue {
                account: A,
                currency: EUR,
                capitalize: false,
            },
        ),
        event(
            32,
            32,
            CarryActionV1::TransferRequest {
                from: A,
                to: B,
                currency: USD,
                count: 10,
            },
        ),
        event(
            35,
            35,
            CarryActionV1::FxObservation {
                asset: EUR,
                value: 3.0,
                maximum_age_ns: 1000,
            },
        ),
        event(
            40,
            40,
            CarryActionV1::Product(ProductActionV1::Payment {
                settlement: 30,
                count: 5,
            }),
        ),
        event(
            45,
            45,
            CarryActionV1::TransferCredit {
                request: 32,
                count: 10,
            },
        ),
        event(
            50,
            50,
            CarryActionV1::Product(ProductActionV1::Payment {
                settlement: 30,
                count: 15,
            }),
        ),
        // Repayment accrues another two periods: total EUR interest is6.
        event(
            51,
            51,
            CarryActionV1::Repay {
                account: A,
                currency: EUR,
                budget: 26,
                interest_first: true,
                partial: false,
            },
        ),
    ];
    fixture(
        events,
        vec![fill(), correction],
        FinancialRetentionV1::Audit,
    )
}

#[test]
fn financial_durable_combined_correction_funding_debt_fx_and_partial_settlement() {
    let mut source = combined();
    source.enable_durable_checkpoints_v1().unwrap();
    source.advance_through(40).unwrap();
    assert_eq!(source.account.state().positions[&(A, I)].lots, 1);
    assert_eq!(source.state.funding_payments[&12].amount, -22);
    assert_eq!(source.state.products.claims[&30].remaining, 15);
    assert_eq!(source.account.state().balances[&(A, EUR)].principal, 20);
    assert_eq!(source.account.state().balances[&(A, EUR)].interest, 2);
    let packet = source.durable_checkpoint_v1(caller()).unwrap();
    let before = source.account.state().clone();
    let mut target = combined();
    let stale = target
        .account
        .preview_batch(&[], target.mode, FinancialFaultV1::None)
        .unwrap();
    assert_eq!(
        target
            .restore_durable_checkpoint_v1(&packet, caller().schema())
            .unwrap(),
        caller()
    );
    assert_eq!(target.account.state(), &before);
    assert_eq!(
        crate::checkpoint_codec::encode(&target.state).unwrap(),
        crate::checkpoint_codec::encode(&source.state).unwrap()
    );
    assert_eq!(target.account.history, source.account.history);
    assert_eq!(target.account.postings(), source.account.postings());
    assert_eq!(
        target.account.position_postings(),
        source.account.position_postings()
    );
    assert_eq!(
        target.account.commit(stale, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(
        target
            .suffix_actual_work_snapshot_v1()
            .original_nonzero_fills,
        Some(0)
    );
    assert_eq!(
        target
            .inherited_continuation_work_v1()
            .unwrap()
            .nonzero_fills,
        Some(1)
    );
    drop(source);
    target.advance_through(51).unwrap();
    // 1000 + corrected realized 5 - fee 2 - funding 22 + variation 20 =1001.
    // Internal transfer leaves991 on A and10 on B; EUR interest costs6.
    assert_eq!(target.account.state().balances[&(A, USD)].available, 991);
    assert_eq!(target.account.state().balances[&(B, USD)].available, 10);
    let eur = target.account.state().balances[&(A, EUR)];
    assert_eq!((eur.available, eur.principal, eur.interest), (44, 0, 0));
    assert!(target.account.state().transfer_claims.is_empty());
    assert_eq!(target.state.products.claims[&30].remaining, 0);
    assert_eq!(target.frame.fx_to_reporting[1].unwrap().value, 3.0);
    assert_eq!(target.account.original_nonzero_fill_count(), Some(1));
    assert!(target.account.revised_audit.is_some());
}

#[test]
fn financial_durable_flat_history_exceeds_codec_recursion_depth() {
    let observed = || {
        let mut s = fixture(vec![], vec![], FinancialRetentionV1::Audit);
        s.enable_observations(FinancialObservationPlanV1 {
            opening_at: 0,
            grid_times: (1..=300).collect(),
            capture_events: false,
            maximum_snapshots: 1000,
        })
        .unwrap();
        s
    };
    let mut source = observed();
    source.enable_durable_checkpoints_v1().unwrap();
    source.advance_through(299).unwrap();
    assert_eq!(source.observation_history().unwrap().len, 300);
    let packet = source.durable_checkpoint_v1(caller()).unwrap();
    let mut restored = observed();
    restored
        .restore_durable_checkpoint_v1(&packet, caller().schema())
        .unwrap();
    assert_eq!(restored.observation_history().unwrap().len, 300);
    assert_eq!(restored.account.state(), source.account.state());
    drop(source);
    restored.advance_through(300).unwrap();
    restored.finish_observations(300).unwrap();
    assert_eq!(restored.observation_history().unwrap().len, 302);
    assert!(restored.observation_history().unwrap().complete);
    assert_eq!(restored.account.operation_count(), 0);
}

#[test]
fn financial_durable_refuses_all_truncations_corruption_wrong_request_and_stale_target() {
    let mut source = fixture(vec![], vec![], FinancialRetentionV1::Audit);
    source.enable_durable_checkpoints_v1().unwrap();
    let bytes = source.durable_checkpoint_v1(caller()).unwrap();
    let mut target = fixture(vec![], vec![], FinancialRetentionV1::Audit);
    let original = target.account.state().clone();
    for cut in 0..bytes.len() {
        assert!(
            target
                .restore_durable_checkpoint_v1(&bytes[..cut], caller().schema())
                .is_err()
        );
    }
    let mut corrupt = bytes.clone();
    corrupt[100] ^= 1;
    assert!(
        target
            .restore_durable_checkpoint_v1(&corrupt, caller().schema())
            .is_err()
    );
    assert!(
        target
            .restore_durable_checkpoint_v1(&bytes, "wrong.codec")
            .is_err()
    );
    assert_eq!(target.account.state(), &original);
    assert_eq!(target.clock.dispatched_count(), 0);
    let mut wrong = fixture(vec![], vec![], FinancialRetentionV1::Score);
    assert!(
        wrong
            .restore_durable_checkpoint_v1(&bytes, caller().schema())
            .is_err()
    );
    target.advance_through(1).unwrap();
    assert!(
        target
            .restore_durable_checkpoint_v1(&bytes, caller().schema())
            .is_err()
    );
    assert_eq!(target.account.state(), &original);
}

pub(super) fn order_fixture() -> CarrySessionV1 {
    let q = DecimalQuantumV1::new(decimal("1")).unwrap();
    let profile = OrderExecutionProfileV1 {
        revision: 1,
        report_mode: crate::orders::lifecycle_v1::ReportModeV1::Incremental,
        maximum_orders: 16,
        maximum_reports_per_order: 32,
        maximum_commands_per_callback: 8,
        submit_latency_ns: 0,
        cancel_latency_ns: 0,
        amend_latency_ns: 0,
        feedback_latency_ns: 5,
    };
    let fee = crate::orders::budget_v1::OrderFeeRuleV1 {
        currency: 0,
        basis: crate::orders::budget_v1::OrderFeeBasisV1::QuoteNotional,
        rate: decimal("0"),
        minimum_count: 1,
    };
    let binding = OrderInstrumentBindingV1 {
        symbol: 0,
        definition_revision: 1,
        kind: OrderInstrumentKindV1::Spot {
            base: EUR,
            quote: USD,
        },
        price_quantum: q,
        quantity_quantum: q,
        minimum_lots: 1,
        maximum_lots: 100,
        minimum_quote_notional_count: 0,
        lower_price_ticks: None,
        upper_price_ticks: None,
        maker_fees: vec![fee.clone()],
        taker_fees: vec![fee],
    };
    let oe = |id, at, a| event(id, at, CarryActionV1::Order(a));
    let mut s = fixture(
        vec![
            oe(
                100,
                0,
                OrderActionV1::Configure {
                    profile,
                    instruments: vec![binding],
                    risk: None,
                },
            ),
            oe(101, 1, OrderActionV1::Decision { decision_id: 1 }),
            oe(103, 3, OrderActionV1::Decision { decision_id: 3 }),
            oe(
                102,
                2,
                OrderActionV1::Opportunity(OrderOpportunityV1 {
                    liquidity_id: 1,
                    symbol: 0,
                    side: 1,
                    price_ticks: 10,
                    lots: 1,
                    role: OrderLiquidityRoleV1::Taker,
                    maximum_age_ns: 0,
                }),
            ),
            oe(
                108,
                8,
                OrderActionV1::Opportunity(OrderOpportunityV1 {
                    liquidity_id: 2,
                    symbol: 0,
                    side: 1,
                    price_ticks: 9,
                    lots: 1,
                    role: OrderLiquidityRoleV1::Taker,
                    maximum_age_ns: 0,
                }),
            ),
        ],
        vec![],
        FinancialRetentionV1::Audit,
    );
    s.enable_order_callbacks().unwrap();
    s
}
pub(super) fn place() -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: 1,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: 7,
            task_id: 1,
            revision_id: 1,
            account: A,
            symbol: 0,
            side: 1,
            style: OrderStyleV1::Limit { price_ticks: 10 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(2),
            reduce_only: false,
            post_only: false,
        }),
    }
}

#[test]
fn financial_durable_pending_callback_partial_limit_and_delayed_reports_do_not_repeat_fills() {
    let mut source = order_fixture();
    source.enable_durable_checkpoints_v1().unwrap();
    assert_eq!(
        source
            .advance_to_order_decision(100)
            .unwrap()
            .unwrap()
            .decision_id,
        1
    );
    source.submit_order_commands(&[place()]).unwrap();
    let pending = source.advance_to_order_decision(100).unwrap().unwrap();
    assert_eq!(pending.decision_id, 3);
    assert_eq!(source.account.original_nonzero_fill_count(), Some(1));
    assert_eq!(pending.delivered_financial_reports, 0);
    let bytes = source.durable_checkpoint_v1(caller()).unwrap();
    let mut target = order_fixture();
    target
        .restore_durable_checkpoint_v1(&bytes, caller().schema())
        .unwrap();
    let view = target.pending_order_decision_v1().unwrap().unwrap();
    assert_eq!(
        (view.decision_id, view.event_id, view.received_at),
        (pending.decision_id, pending.event_id, pending.received_at)
    );
    assert_eq!(view.known_balances, pending.known_balances);
    assert_eq!(view.known_positions, pending.known_positions);
    assert_eq!(target.account.state(), source.account.state());
    drop(source);
    assert!(target.advance_to_order_decision(100).is_err());
    target.submit_order_commands(&[]).unwrap();
    while target.advance_to_order_decision(100).unwrap().is_some() {
        target.submit_order_commands(&[]).unwrap();
    }
    assert_eq!(target.account.original_nonzero_fill_count(), Some(2));
    assert_eq!(
        target
            .suffix_actual_work_snapshot_v1()
            .original_nonzero_fills,
        Some(1)
    );
    assert_eq!(target.account.state().balances[&(A, USD)].available, 979);
    assert_eq!(target.account.state().balances[&(A, EUR)].available, 52);
    assert!(target.account.state().reservations.is_empty());
    assert_eq!(target.actual_work_snapshot().commands.total(), Some(1));
    assert_eq!(
        target.suffix_actual_work_snapshot_v1().commands.total(),
        Some(0)
    );
}

#[test]
fn financial_durable_arming_and_poisoned_state_are_explicit() {
    let mut s = fixture(vec![], vec![], FinancialRetentionV1::Audit);
    assert!(s.durable_checkpoint_v1(caller()).is_err());
    s.enable_durable_checkpoints_v1().unwrap();
    assert!(
        s.enable_observations(FinancialObservationPlanV1 {
            opening_at: 0,
            grid_times: vec![],
            capture_events: false,
            maximum_snapshots: 8
        })
        .is_err()
    );
    s.poisoned = true;
    assert!(s.durable_checkpoint_v1(caller()).is_err());
}

#[test]
fn financial_durable_rejects_inconsistent_resealed_state_without_target_mutation() {
    use crate::{
        checkpoint_codec as codec,
        session::causal_clock::{CausalClock, ClockConfigV1, PhasePolicyIdV1},
    };
    let mut source = fixture(vec![], vec![], FinancialRetentionV1::Audit);
    source.enable_durable_checkpoints_v1().unwrap();
    let bytes = source.durable_checkpoint_v1(caller()).unwrap();
    let mut target = fixture(vec![], vec![], FinancialRetentionV1::Audit);
    let before = target.account.state().clone();
    for case in 0..6 {
        let (mut state, user): (CarrySessionV1, CallerStateV1) =
            codec::decode(&bytes[48..bytes.len() - 32]).unwrap();
        match case {
            0 => {
                state
                    .account
                    .state
                    .balances
                    .get_mut(&(A, USD))
                    .unwrap()
                    .available += 1
            }
            1 => state.account.owner = 0,
            2 => state.order_callbacks = true,
            3 => state.poisoned = true,
            4 => {
                state.financial.insert(1, fill());
            }
            5 => {
                state.clock = CausalClock::new(ClockConfigV1 {
                    phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
                    max_events: 17,
                    max_causes_per_event: 16,
                    max_events_per_timestamp: 128,
                    max_microstep: 64,
                })
                .unwrap()
            }
            _ => unreachable!(),
        }
        let body = codec::encode(&(state, user)).unwrap();
        let mut changed = bytes[..48].to_vec();
        changed[8..16].copy_from_slice(&(body.len() as u64).to_le_bytes());
        changed.extend_from_slice(&body);
        let hash = codec::digest(&changed);
        changed.extend_from_slice(&hash);
        assert!(
            target
                .restore_durable_checkpoint_v1(&changed, caller().schema())
                .is_err(),
            "case{case}"
        );
        assert_eq!(target.account.state(), &before);
        assert_eq!(target.clock.dispatched_count(), 0);
    }
}

#[test]
fn financial_durable_liquidity_preview_cannot_cross_the_restored_owner() {
    use crate::{orders::liquidity_v1::*, session::causal_clock::*};
    use quantbt_domain::ids::TimestampNs;
    let make = || {
        let mut s = order_fixture();
        let spec = LiquiditySpecV1 {
            revision: 1,
            model_id: 1,
            fidelity: LiquidityFidelityV1::ObservedL1,
            maximum_levels: 1,
            maximum_age_ns: 1000,
            participation_ppm: None,
        };
        let action = OrderActionV1::ConfigureLiquidity(spec);
        let (actor, phase) = action.actor_phase();
        let mut e = event(110, 0, CarryActionV1::Order(action));
        e.causes = vec![100];
        s.clock
            .admit_batch(&[ClockEventV1 {
                id: EventIdV1(110),
                source: SourceIdV1(e.source_id),
                source_sequence: 0,
                actor,
                times: EventTimesV1 {
                    economic: TimestampNs(0),
                    available: TimestampNs(0),
                    received: TimestampNs(0),
                },
                at: ClockInstantV1 {
                    ts: TimestampNs(0),
                    microstep: 0,
                },
                phase,
                causes: vec![EventIdV1(100)],
            }])
            .unwrap();
        s.economic.insert(110, e);
        s
    };
    let mut source = make();
    source.enable_durable_checkpoints_v1().unwrap();
    source.advance_to_order_decision(100).unwrap().unwrap();
    let plan = source
        .order_execution
        .as_ref()
        .unwrap()
        .liquidity
        .as_ref()
        .unwrap()
        .preview_consumption(&[], 1)
        .unwrap();
    let bytes = source.durable_checkpoint_v1(caller()).unwrap();
    let mut target = make();
    target
        .restore_durable_checkpoint_v1(&bytes, caller().schema())
        .unwrap();
    let mut called = false;
    let result = target
        .order_execution
        .as_mut()
        .unwrap()
        .liquidity
        .as_mut()
        .unwrap()
        .commit_consumption(plan, || {
            called = true;
            Ok(())
        });
    assert_eq!(result, Err(FinancialErrorV1::StalePreview));
    assert!(!called);
    assert_eq!(source.account.operation_count(), 0);
    assert_eq!(target.account.operation_count(), 0);
}
