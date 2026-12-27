//! Command-path source witnesses; execution requires separate admission.

use crate::{
    account::{carry::*, native_currency::*, risk::*},
    orders::{
        budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1},
        execution_v1::*,
        lifecycle_v1::ReportModeV1,
    },
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const USD: CurrencyId = CurrencyId(0);
const FEE: CurrencyId = CurrencyId(1);
const ORDER: u64 = 100;
const IM_REJECTION: &str = "order risk initial deficit requires a nonreversing risk reduction";

fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(value.parse().unwrap()).unwrap()
}

fn price(value: f64) -> Option<FinancialPriceV1> {
    Some(FinancialPriceV1 {
        value,
        economic_at: 0,
        available_at: 0,
        revision: 1,
        maximum_age_ns: 100,
    })
}

fn event(id: u64, at: i64, action: OrderActionV1) -> CarryEventV1 {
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
        action: CarryActionV1::Order(action),
    }
}

fn place() -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: ORDER,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: ORDER,
            task_id: ORDER,
            revision_id: 1,
            account: A,
            symbol: 0,
            side: -1,
            style: OrderStyleV1::Limit { price_ticks: 10 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(1),
            reduce_only: false,
            post_only: false,
        }),
    }
}

fn session(cash_count: i64, third_currency_fee: bool, amend: bool) -> CarrySessionV1 {
    session_with_minimum(cash_count, third_currency_fee, amend, 0)
}

fn session_with_minimum(
    cash_count: i64,
    third_currency_fee: bool,
    amend: bool,
    minimum: i64,
) -> CarrySessionV1 {
    let frame = FinancialValuationFrameV1 {
        as_of: 0,
        reporting_currency: USD,
        fx_to_reporting: vec![price(1.0), price(1.0)],
        instrument_marks: vec![price(10.0)],
        collateral_haircuts: vec![1.0; 2],
        locked_collateral_eligible: vec![false; 2],
        profile_revision: 1,
    };
    let mut shocked = frame.clone();
    shocked.instrument_marks[0] = price(30.0);
    let risk = RiskRequestV1 {
        version: RISK_SCHEMA_V1,
        frame: frame.clone(),
        profiles: vec![RiskProfileV1 {
            account: A,
            profile_id: 1,
            revision: 1,
            effective_at: 0,
            available_at: 0,
            maximum_age_ns: 100,
            method: RiskMethodV1::Scenario,
            collateral: [USD, FEE]
                .into_iter()
                .map(|currency| RiskCollateralScheduleV1 {
                    currency,
                    mode: RiskTierModeV1::Marginal,
                    tiers: vec![RiskCollateralTierV1 {
                        upper_bound: None,
                        factor: 1.0,
                    }],
                    locked_eligible: false,
                })
                .collect(),
            margin: RiskMarginParametersV1 {
                initial_rate: 1.0,
                maintenance_rate: 0.5,
                initial_floor: 0.0,
                maintenance_floor: 0.0,
                initial_addon: 0.0,
                maintenance_addon: 0.0,
            },
        }],
        scenarios: vec![RiskScenarioV1 {
            scenario_id: 1,
            frame: shocked,
            collateral_factors: vec![1.0; 2],
        }],
        obligations: vec![],
        horizons: vec![],
        commitments: vec![],
        planner: None,
        factor_bands: vec![],
    };
    let fees = if third_currency_fee {
        vec![OrderFeeRuleV1 {
            currency: u32::from(FEE.0),
            basis: OrderFeeBasisV1::NativePerLot,
            rate: "0.05".parse().unwrap(),
            minimum_count: 0,
        }]
    } else {
        vec![]
    };
    let binding = OrderInstrumentBindingV1 {
        symbol: 0,
        definition_revision: 1,
        kind: OrderInstrumentKindV1::Position {
            instrument: InstrumentId(0),
        },
        price_quantum: quantum("1"),
        quantity_quantum: quantum("1"),
        minimum_lots: 1,
        maximum_lots: 10,
        minimum_quote_notional_count: minimum,
        lower_price_ticks: Some(1),
        upper_price_ticks: Some(1000),
        maker_fees: fees.clone(),
        taker_fees: fees,
    };
    let mut events = vec![
        event(
            1,
            0,
            OrderActionV1::Configure {
                profile: OrderExecutionProfileV1 {
                    revision: 1,
                    report_mode: ReportModeV1::Incremental,
                    maximum_orders: 8,
                    maximum_reports_per_order: 16,
                    maximum_commands_per_callback: 8,
                    submit_latency_ns: 0,
                    cancel_latency_ns: 0,
                    amend_latency_ns: 0,
                    feedback_latency_ns: 0,
                },
                instruments: vec![binding],
                risk: Some(Box::new(risk)),
            },
        ),
        event(2, 1, OrderActionV1::Submit(place())),
    ];
    if amend {
        events.push(event(
            3,
            2,
            OrderActionV1::Submit(OrderCommandV1 {
                command_id: ORDER + 1,
                kind: OrderCommandKindV1::Amend {
                    order_id: ORDER,
                    revision_id: 2,
                    total: OrderDemandV1::Lots(2),
                    price_ticks: None,
                },
            }),
        ));
    }
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A],
                currencies: vec![
                    NativeCurrencySpecV1 {
                        quantum: quantum("0.01"),
                        rounding: RoundingMode::HalfEven,
                        principal_limit: 0,
                    };
                    2
                ],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: USD,
                    quantity_quantum: quantum("1"),
                    multiplier: "1".parse().unwrap(),
                    product: FinancialProductV1::Premium,
                    price_domain: PriceDomain::Nonnegative,
                }],
                maximum_operations: 128,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::from([
                    (
                        (A, USD),
                        NativeBalanceV1 {
                            available: cash_count,
                            ..Default::default()
                        },
                    ),
                    (
                        (A, FEE),
                        NativeBalanceV1 {
                            available: if third_currency_fee { 10 } else { 0 },
                            ..Default::default()
                        },
                    ),
                ]),
                positions: BTreeMap::new(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations: vec![],
            admission: FinancialAdmissionV1::ModelProposal,
            retention: FinancialRetentionV1::Audit,
            valuation: frame,
        },
        CarryBundleV1 {
            version: CARRY_SCHEMA_V1,
            events,
            maximum_events: 128,
            max_events_per_timestamp: 32,
            max_microstep: 16,
        },
    )
    .unwrap()
}

fn reports(session: &CarrySessionV1) -> Vec<OrderReportV1> {
    let owner = session.order_execution().unwrap();
    (1..owner.next_report_id())
        .filter_map(|id| owner.order_report(id).cloned())
        .collect()
}

#[test]
fn premium_sell_command_rejects_cash19_and_admits_cash20_before_any_fill() {
    for (cash_count, expected) in [
        (1900, OrderReportKindV1::Rejected),
        (2000, OrderReportKindV1::Accepted),
    ] {
        let mut session = session(cash_count, false, false);
        let opening = session.account().state().clone();
        session.advance_through(1).unwrap();
        let reports = reports(&session);
        let decisions: Vec<_> = reports
            .iter()
            .filter(|report| {
                matches!(
                    report.kind,
                    OrderReportKindV1::Accepted
                        | OrderReportKindV1::Rejected
                        | OrderReportKindV1::Canceled
                        | OrderReportKindV1::Filled
                )
            })
            .collect();
        assert_eq!(decisions.len(), 1);
        let decision = decisions[0];
        assert_eq!(decision.command_id, ORDER);
        assert_eq!(decision.kind, expected);
        assert_eq!(
            (
                decision.economic_at,
                decision.available_at,
                decision.received_at
            ),
            (1, 1, 1)
        );
        assert_eq!(decision.actual_fill_lots, 0);
        assert_eq!(
            decision.accepted_count,
            if cash_count == 1900 { 0 } else { 1 }
        );
        assert_eq!(
            decision.reason,
            if cash_count == 1900 {
                Some(IM_REJECTION)
            } else {
                None
            }
        );
        assert_eq!(session.account().state(), &opening);
        assert_eq!(session.account().operation_count(), 0);
        let owner = session.order_execution().unwrap();
        let order = owner.orders.iter().next().unwrap().1;
        assert_eq!(order.lifecycle.lifecycle().is_working(), cash_count == 2000);
        assert_eq!(
            order.lifecycle.quantities().working,
            if cash_count == 1900 { 0 } else { 1 }
        );
        assert!(order.reservation_id.is_none());
        if cash_count == 2000 {
            assert_eq!(order.reserve_price_ticks, 1000);
        }
    }
}

#[test]
fn rejected_total_amend_retains_accepted_revision_and_third_currency_reserve() {
    let mut session = session(2000, true, true);
    session.advance_through(1).unwrap();
    assert!(
        reports(&session)
            .iter()
            .any(|report| report.kind == OrderReportKindV1::Accepted && report.command_id == ORDER)
    );
    let before = session.account().state().clone();
    assert_eq!(before.balances[&(A, FEE)].available, 5);
    assert_eq!(before.balances[&(A, FEE)].reserved, 5);
    let operations = session.account().operation_count();
    let owner = session.order_execution().unwrap();
    let old = owner.orders.iter().next().unwrap().1.clone();
    let revision = old.lifecycle.current_revision().unwrap();
    let history = old.lifecycle.revision_history().to_vec();
    let reservation = old
        .reservation_id
        .expect("third-currency fee must be reserved");
    assert_eq!(
        before.reservations[&reservation].remaining,
        vec![ResourceAmountV1 {
            currency: FEE,
            count: 5,
        }]
    );
    let next_operation = owner.next_operation;
    let next_priority = owner.next_priority;

    session.advance_through(2).unwrap();
    let reports = reports(&session);
    let rejected = reports
        .iter()
        .find(|report| report.command_id == ORDER + 1 && report.kind == OrderReportKindV1::Rejected)
        .unwrap();
    assert_eq!(rejected.reason, Some(IM_REJECTION));
    assert_eq!(
        (
            rejected.economic_at,
            rejected.available_at,
            rejected.received_at
        ),
        (2, 2, 2)
    );
    assert!(!reports.iter().any(|report| matches!(
        report.kind,
        OrderReportKindV1::Amended | OrderReportKindV1::Canceled | OrderReportKindV1::Filled
    )));
    assert_eq!(session.account().state(), &before);
    assert_eq!(session.account().operation_count(), operations);
    let owner = session.order_execution().unwrap();
    let current = owner.orders.iter().next().unwrap().1;
    assert_eq!(current.place, old.place);
    assert_eq!(current.lifecycle.current_revision(), Some(revision));
    assert_eq!(current.lifecycle.revision_history(), history.as_slice());
    assert_eq!(current.lifecycle.quantities(), old.lifecycle.quantities());
    assert!(current.lifecycle.pending_action().is_none());
    assert!(current.lifecycle.lifecycle().is_working());
    assert_eq!(current.reservation_id, Some(reservation));
    assert_eq!(current.reserve_price_ticks, 1000);
    assert_eq!(current.sequence, old.sequence);
    assert_eq!(current.actual_fill_lots, 0);
    assert_eq!(owner.next_operation, next_operation);
    assert_eq!(owner.next_priority, next_priority);
}

#[test]
fn premium_sell_minimum_checks_submitted_price_before_reserving_at_upper_band() {
    // One lot at limit 10 and cent precision. The band goes to 1000.
    for (minimum, expected) in [(1000, None), (1001, Some("NOTIONAL_MINIMUM"))] {
        let mut session = session_with_minimum(2000, false, false, minimum);
        let opening = session.account().state().clone();
        session.advance_through(1).unwrap();
        let decisions = reports(&session);
        let decision = decisions
            .iter()
            .find(|r| {
                matches!(
                    r.kind,
                    OrderReportKindV1::Accepted | OrderReportKindV1::Rejected
                )
            })
            .unwrap();
        assert_eq!(decision.reason, expected);
        if expected.is_some() {
            assert_eq!(decision.kind, OrderReportKindV1::Rejected);
            assert_eq!(session.account().state(), &opening);
        } else {
            assert_eq!(decision.kind, OrderReportKindV1::Accepted);
        }
    }
}
