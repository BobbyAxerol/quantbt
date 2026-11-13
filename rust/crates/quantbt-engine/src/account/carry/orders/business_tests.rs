//! Written source witnesses; executing these requires separate Rust admission.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(0);
const Q: CurrencyId = CurrencyId(0);
const B: CurrencyId = CurrencyId(1);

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
        causes: if id == 1 { vec![] } else { vec![1] },
        fees: vec![],
        action: CarryActionV1::Order(action),
    }
}

fn place(id: u64, lots: i64, price: i64) -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: id,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: id,
            task_id: id,
            revision_id: 1,
            account: A,
            symbol: 0,
            side: -1,
            style: OrderStyleV1::Limit { price_ticks: price },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(lots),
            reduce_only: false,
            post_only: false,
        }),
    }
}

fn response(
    id: u64,
    command: u64,
    order: u64,
    at: i64,
    outcome: OrderBusinessOutcomeV1,
) -> OrderBusinessResponseV1 {
    OrderBusinessResponseV1 {
        event_id: id,
        source_id: id,
        source_sequence: 0,
        economic_at: at,
        effective_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        command_id: command,
        order_id: order,
        revision_id: 1,
        outcome,
    }
}

fn session(
    plan: Option<OrderBusinessResponsePlanV1>,
    mut rows: Vec<CarryEventV1>,
) -> CarrySessionV1 {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let mut events = vec![event(
        1,
        0,
        OrderActionV1::Configure {
            profile: OrderExecutionProfileV1 {
                revision: 1,
                report_mode: ReportModeV1::Incremental,
                maximum_orders: 16,
                maximum_reports_per_order: 32,
                maximum_commands_per_callback: 8,
                submit_latency_ns: 0,
                cancel_latency_ns: 2,
                amend_latency_ns: 0,
                feedback_latency_ns: 0,
            },
            instruments: vec![OrderInstrumentBindingV1 {
                symbol: 0,
                definition_revision: 1,
                kind: OrderInstrumentKindV1::Spot { base: B, quote: Q },
                price_quantum: quantum,
                quantity_quantum: quantum,
                minimum_lots: 1,
                maximum_lots: 100,
                minimum_quote_notional_count: 0,
                lower_price_ticks: Some(1),
                upper_price_ticks: Some(200),
                maker_fees: vec![],
                taker_fees: vec![],
            }],
            risk: None,
        },
    )];
    if let Some(plan) = plan {
        for r in &plan.responses {
            events.push(event(
                r.event_id,
                r.available_at,
                OrderActionV1::BusinessResponse {
                    response_event_id: r.event_id,
                },
            ));
        }
        events.push(event(2, 0, OrderActionV1::ConfigureBusinessResponses(plan)));
    }
    events.append(&mut rows);
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A],
                currencies: vec![
                    NativeCurrencySpecV1 {
                        quantum,
                        rounding: RoundingMode::HalfEven,
                        principal_limit: 0
                    };
                    2
                ],
                instruments: vec![],
                maximum_operations: 256,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::from([
                    (
                        (A, Q),
                        NativeBalanceV1 {
                            available: 1000,
                            ..Default::default()
                        },
                    ),
                    (
                        (A, B),
                        NativeBalanceV1 {
                            available: 10,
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
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: Q,
                fx_to_reporting: vec![],
                instrument_marks: vec![],
                collateral_haircuts: vec![],
                locked_collateral_eligible: vec![],
                profile_revision: 1,
            },
        },
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 512,
            max_events_per_timestamp: 128,
            max_microstep: 128,
        },
    )
    .unwrap()
}

fn plan(responses: Vec<OrderBusinessResponseV1>) -> Option<OrderBusinessResponsePlanV1> {
    Some(OrderBusinessResponsePlanV1 {
        responses,
        capture_frontiers: true,
        maximum_frontiers: 128,
    })
}

fn quotes() -> Vec<CarryEventV1> {
    vec![
        event(10, 2, OrderActionV1::Submit(place(10, 4, 110))),
        event(11, 4, OrderActionV1::Submit(place(11, 6, 94))),
    ]
}

fn opportunity(id: u64, at: i64, price: i64, lots: i64) -> CarryEventV1 {
    event(
        id,
        at,
        OrderActionV1::Opportunity(OrderOpportunityV1 {
            liquidity_id: id,
            symbol: 0,
            side: -1,
            price_ticks: price,
            lots,
            role: OrderLiquidityRoleV1::Taker,
            maximum_age_ns: 0,
        }),
    )
}

fn cancel(id: u64, order: u64, at: i64) -> CarryEventV1 {
    event(
        id,
        at,
        OrderActionV1::Submit(OrderCommandV1 {
            command_id: id,
            kind: OrderCommandKindV1::Cancel { order_id: order },
        }),
    )
}

#[test]
fn deferred_place_rejection_keeps_tp4_and_free6_without_an_invented_fill() {
    let mut rows = quotes();
    rows.push(opportunity(14, 4, 94, 6));
    let mut s = session(
        plan(vec![response(
            20,
            11,
            11,
            5,
            OrderBusinessOutcomeV1::PlaceRejected,
        )]),
        rows,
    );
    s.advance_through(4).unwrap();
    let owner = s.order_execution().unwrap();
    let output = owner
        .output(s.account(), FinancialRetentionV1::Audit, 4)
        .unwrap();
    let stop = output
        .orders
        .iter()
        .find(|r| r.current_request.order_id == 11)
        .unwrap();
    assert_eq!(stop.lifecycle, LifecycleV1::Submitted);
    assert_eq!((stop.actual_fill_lots, stop.quantities.working), (0, 0));
    s.advance_through(5).unwrap();
    let output = s
        .order_execution()
        .unwrap()
        .output(s.account(), FinancialRetentionV1::Score, 5)
        .unwrap();
    let stop = output
        .orders
        .iter()
        .find(|r| r.current_request.order_id == 11)
        .unwrap();
    assert!(
        matches!(stop.lifecycle,LifecycleV1::Terminal(t) if t.reason==TerminalReasonV1::Rejected)
    );
    assert_eq!(stop.quantities.terminal_remainder, 6);
    assert_eq!(
        s.account().state().balances[&(A, B)].fields(),
        [6, 4, 0, 0, 0, 0, 0]
    );
    assert_eq!(s.account().state().balances[&(A, Q)].available, 1000);
    assert_eq!(output.original_fill_count, 0);
    assert!(
        output
            .report_frontiers
            .unwrap()
            .iter()
            .any(|f| f.at == 5 && f.phase == OrderFrontierPhaseV1::NativeReportApplied)
    );
}

#[test]
fn rejected_cancel_preserves_tp2_and_delayed_corrective_cancel_holds_stop3() {
    let mut rows = quotes();
    rows.extend([
        opportunity(12, 3, 110, 2),
        opportunity(13, 5, 94, 3),
        cancel(30, 10, 5),
        cancel(31, 11, 6),
    ]);
    let responses = vec![
        response(20, 30, 10, 6, OrderBusinessOutcomeV1::CancelRejected),
        response(21, 31, 11, 8, OrderBusinessOutcomeV1::CancelAccepted),
    ];
    let mut s = session(plan(responses), rows);
    s.advance_through(6).unwrap();
    let at6 = s
        .order_execution()
        .unwrap()
        .output(s.account(), FinancialRetentionV1::Audit, 6)
        .unwrap();
    assert_eq!(s.account().state().balances[&(A, Q)].available, 1502);
    assert_eq!(
        s.account().state().balances[&(A, B)].fields(),
        [0, 5, 0, 0, 0, 0, 0]
    );
    let tp = at6
        .orders
        .iter()
        .find(|r| r.current_request.order_id == 10)
        .unwrap();
    let stop = at6
        .orders
        .iter()
        .find(|r| r.current_request.order_id == 11)
        .unwrap();
    assert_eq!((tp.actual_fill_lots, tp.quantities.working), (2, 2));
    assert!(tp.pending_action.is_none());
    assert_eq!((stop.actual_fill_lots, stop.quantities.working), (3, 3));
    assert_eq!(
        stop.pending_action,
        Some(PendingActionV1::Cancel(CommandIdV1(31)))
    );
    let snapshot = at6.report_frontiers.clone();
    s.advance_through(8).unwrap();
    assert_eq!(
        s.account().state().balances[&(A, B)].fields(),
        [3, 2, 0, 0, 0, 0, 0]
    );
    assert_eq!(at6.report_frontiers, snapshot);
    assert_eq!(at6.original_fill_count, 2);
}

#[test]
fn local_price_rejection_cannot_be_relabelled_as_a_later_venue_rejection() {
    let mut rows = quotes();
    rows[1] = event(11, 4, OrderActionV1::Submit(place(11, 6, 201)));
    let mut s = session(
        plan(vec![response(
            20,
            11,
            11,
            5,
            OrderBusinessOutcomeV1::PlaceRejected,
        )]),
        rows,
    );
    s.advance_through(4).unwrap();
    let before = s.account().state().clone();
    assert!(s.advance_through(5).is_err());
    assert_eq!(s.account().state(), &before);
}

#[test]
fn suffix_response_changes_do_not_change_captured_prefix_frontiers() {
    let mut rows = quotes();
    rows.push(cancel(31, 11, 6));
    let mut accepted = session(
        plan(vec![response(
            21,
            31,
            11,
            8,
            OrderBusinessOutcomeV1::CancelAccepted,
        )]),
        rows.clone(),
    );
    let mut rejected = session(
        plan(vec![response(
            21,
            31,
            11,
            8,
            OrderBusinessOutcomeV1::CancelRejected,
        )]),
        rows,
    );
    accepted.advance_through(6).unwrap();
    rejected.advance_through(6).unwrap();
    let snapshot = |s: &CarrySessionV1| {
        s.order_execution()
            .unwrap()
            .output(s.account(), FinancialRetentionV1::Audit, 6)
            .unwrap()
    };
    assert_eq!(
        snapshot(&accepted).report_frontiers,
        snapshot(&rejected).report_frontiers
    );
    assert_eq!(accepted.account().state(), rejected.account().state());
}

#[test]
fn disabled_plan_retains_native_cancel_latency_and_omitted_frontier_outputs() {
    let mut rows = quotes();
    rows.push(cancel(31, 11, 6));
    let mut s = session(None, rows);
    s.advance_through(7).unwrap();
    assert_eq!(s.account().state().balances[&(A, B)].reserved, 10);
    let output = s
        .order_execution()
        .unwrap()
        .output(s.account(), FinancialRetentionV1::Audit, 7)
        .unwrap();
    assert!(output.report_frontiers.is_none());
    assert!(output.business_responses.is_none());
    s.advance_through(8).unwrap();
    assert_eq!(s.account().state().balances[&(A, B)].reserved, 4);
}
