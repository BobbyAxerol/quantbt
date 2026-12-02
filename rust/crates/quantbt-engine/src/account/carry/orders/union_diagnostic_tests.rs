//! The exact retained Python union input, with test-only clock diagnostics.
use super::*;
use crate::session::causal_clock::*;

const SETUP: u64 = 1 << 56;

fn input_event(
    id: u64,
    source: u64,
    sequence: u64,
    economic: i64,
    available: i64,
    action: CarryActionV1,
    causes: Vec<u64>,
) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: source,
        source_sequence: sequence,
        economic_at: economic,
        available_at: available,
        received_at: available,
        microstep: 0,
        revision: 0,
        causes,
        fees: vec![],
        action,
    }
}

fn union_session() -> CarrySessionV1 {
    let q = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let currency = NativeCurrencySpecV1 {
        quantum: q,
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    let balance = |available| NativeBalanceV1 {
        available,
        ..Default::default()
    };
    let price = |value| {
        Some(FinancialPriceV1 {
            value,
            economic_at: 0,
            available_at: 0,
            revision: 0,
            maximum_age_ns: 100,
        })
    };
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![ACCOUNT],
            currencies: vec![currency; 3],
            instruments: vec![],
            maximum_operations: 16,
        }),
        opening: FinancialStateV1 {
            balances: [
                ((ACCOUNT, QUOTE), balance(1000)),
                ((ACCOUNT, BASE), balance(2)),
                ((ACCOUNT, CurrencyId(2)), balance(3)),
            ]
            .into_iter()
            .collect(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![FinancialOperationV1 {
            operation_id: 50,
            source_event_id: 500,
            causation_id: None,
            correlation_id: 0,
            economic_at: 25,
            available_at: 25,
            definition_revision: 0,
            revision: 0,
            kind: FinancialOperationKindV1::AccrueInterest {
                account: ACCOUNT,
                amount: ResourceAmountV1 {
                    currency: QUOTE,
                    count: 5,
                },
            },
            fees: vec![],
            reservation: None,
        }],
        admission: FinancialAdmissionV1::RecordedFact,
        retention: FinancialRetentionV1::Audit,
        valuation: FinancialValuationFrameV1 {
            as_of: 50,
            reporting_currency: QUOTE,
            fx_to_reporting: vec![price(1.), price(10.), price(20.)],
            instrument_marks: vec![],
            collateral_haircuts: vec![1.; 3],
            locked_collateral_eligible: vec![false; 3],
            profile_revision: 0,
        },
    };
    let profile = OrderExecutionProfileV1 {
        report_mode: crate::orders::lifecycle_v1::ReportModeV1::Incremental,
        revision: 1,
        maximum_orders: 4,
        maximum_reports_per_order: 8,
        maximum_commands_per_callback: 2,
        submit_latency_ns: 0,
        cancel_latency_ns: 0,
        amend_latency_ns: 0,
        feedback_latency_ns: 0,
    };
    let bindings = (1..=2)
        .map(|currency| OrderInstrumentBindingV1 {
            symbol: u32::from(currency) - 1,
            definition_revision: 1,
            kind: OrderInstrumentKindV1::Spot {
                base: CurrencyId(currency),
                quote: QUOTE,
            },
            price_quantum: q,
            quantity_quantum: q,
            minimum_lots: 1,
            maximum_lots: 10,
            minimum_quote_notional_count: 0,
            lower_price_ticks: None,
            upper_price_ticks: None,
            maker_fees: vec![],
            taker_fees: vec![],
        })
        .collect();
    let setup = input_event(
        SETUP,
        (1 << 63) | SETUP,
        0,
        0,
        0,
        CarryActionV1::Order(OrderActionV1::Configure {
            profile,
            instruments: bindings,
            risk: None,
        }),
        vec![],
    );
    let mut events = vec![setup];
    for (id, source, sequence, currency, economic, value) in [
        (101, 101, 1, 1, 10, 11.),
        (201, 102, 1, 2, 20, 21.),
        (102, 101, 2, 1, 30, 12.),
        (202, 102, 2, 2, 40, 22.),
    ] {
        events.push(input_event(
            id,
            source,
            sequence,
            economic,
            economic + 1,
            CarryActionV1::FxObservation {
                asset: CurrencyId(currency),
                value,
                maximum_age_ns: 100,
            },
            vec![],
        ));
    }
    events.push(input_event(
        701,
        701,
        1,
        35,
        35,
        CarryActionV1::Order(OrderActionV1::Opportunity(OrderOpportunityV1 {
            liquidity_id: 701,
            symbol: 0,
            side: 1,
            price_ticks: 12,
            lots: 1,
            role: OrderLiquidityRoleV1::Taker,
            maximum_age_ns: 0,
        })),
        vec![SETUP],
    ));
    for (index, at) in [22, 28].into_iter().enumerate() {
        let id = SETUP + index as u64 + 1;
        events.push(input_event(
            id,
            (1 << 63) | id,
            0,
            at,
            at,
            CarryActionV1::Order(OrderActionV1::Decision { decision_id: id }),
            vec![SETUP],
        ));
    }
    let mut session = CarrySessionV1::new(
        request,
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 16,
            max_events_per_timestamp: 1024,
            max_microstep: 64,
        },
    )
    .unwrap();
    session
        .enable_observations(FinancialObservationPlanV1 {
            opening_at: 0,
            grid_times: vec![11, 21, 22, 25, 28, 31, 35, 41, 50],
            capture_events: true,
            maximum_snapshots: 64,
        })
        .unwrap();
    session.enable_order_callbacks().unwrap();
    session
}

#[test]
fn union_current_native_diagnostic_exposes_precise_clock_error() {
    let mut session = union_session();
    let mut sent = false;
    let mut decisions = Vec::new();
    let mut failure = None;
    for _ in 0..120 {
        match session.advance_to_order_decision(50) {
            Ok(Some(view)) => {
                eprintln!(
                    "UNION_DECISION at={} id={}",
                    view.received_at, view.decision_id
                );
                decisions.push(view.received_at);
                let commands = if view.received_at >= 22 && !sent {
                    sent = true;
                    vec![OrderCommandV1 {
                        command_id: 1001,
                        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                            order_id: 1001,
                            task_id: 1001,
                            revision_id: 1,
                            account: ACCOUNT,
                            symbol: 0,
                            side: 1,
                            style: OrderStyleV1::Limit { price_ticks: 20 },
                            tif: OrderTimeInForceV1::Gtc,
                            demand: OrderDemandV1::Lots(1),
                            reduce_only: false,
                            post_only: false,
                        }),
                    }]
                } else {
                    vec![]
                };
                session.submit_order_commands(&commands).unwrap();
            }
            Ok(None) => break,
            Err(error) => {
                failure = Some(error);
                break;
            }
        }
    }
    eprintln!(
        "UNION_OUTER_ERROR {failure:?} decisions={decisions:?} failed={:?} frontier={:?}",
        session.failed_event,
        session.clock.frontier()
    );
    let failed = session
        .failed_event
        .expect("the actual failed event must be retained");
    let event = session.economic[&failed].clone();
    eprintln!("UNION_FAILED_ACTION {:?} event={event:?}", event.action);
    let order = session.order_execution.as_ref().unwrap();
    let id = order.next_event;
    let frontier = session.clock.frontier().unwrap();
    let action = OrderActionV1::Decision {
        decision_id: event.event_id,
    };
    let (actor, phase) = action.actor_phase();
    let node = ClockEventV1 {
        id: EventIdV1(id),
        source: SourceIdV1((1 << 63) | id),
        source_sequence: 0,
        actor,
        times: crate::account::carry::orders::metadata::event_times(&event),
        at: ClockInstantV1 {
            ts: frontier.ts,
            microstep: frontier.microstep + 1,
        },
        phase,
        causes: vec![EventIdV1(event.event_id)],
    };
    let exact = session
        .clock
        .clone()
        .schedule_generated_batch(ActorV1::Client, &[node]);
    eprintln!("UNION_PRECISE_CLOCK_ERROR {exact:?} next_event={id}");
    assert_eq!(
        failure,
        Some(FinancialErrorV1::InvalidInput(
            "generated order causal batch"
        ))
    );
    assert_eq!(decisions, vec![22, 22, 25, 28]);
    assert_eq!(session.account.original_nonzero_fill_count(), Some(1));
    assert_eq!(exact, Err(ClockErrorV1::CapacityExceeded));
}
