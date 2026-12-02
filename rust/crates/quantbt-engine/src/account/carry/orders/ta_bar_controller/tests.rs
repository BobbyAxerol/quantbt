//! Literal source controls. These tests require separate compilation/execution admission.
use super::*;
use crate::account::risk::*;
use crate::orders::lifecycle_v1::ReportModeV1;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::RoundingMode,
};
use std::{collections::BTreeMap, sync::Arc};

#[path = "budget_tests.rs"]
mod budget_tests;
#[path = "work_tests.rs"]
mod work_tests;

const A: AccountId = AccountId(0);
const I: InstrumentId = InstrumentId(0);
const POLICY: u64 = 777;

fn event(id: u64, economic: i64, available: i64, action: OrderActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id + 1000,
        source_sequence: 0,
        economic_at: economic,
        available_at: available,
        received_at: available,
        microstep: 0,
        revision: 1,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::Order(action),
    }
}

fn open(id: u64, bar: u64, price: i64, side: i8, capacity: i64) -> CarryEventV1 {
    let at = bar as i64;
    event(
        id,
        at,
        at + BAR_OPEN_DELAY_NS_V1,
        OrderActionV1::BarControllerOpen(BarOpenV1 {
            policy_id: POLICY,
            bar_id: bar,
            open_ticks: price,
            side,
            distance_numerator: if side == 0 { 0 } else { 1 },
            distance_denominator: if side == 0 { 1 } else { 10 },
            capacity_lots: capacity,
        }),
    )
}

fn range(id: u64, bar: u64, o: i64, h: i64, l: i64, c: i64, capacity: i64) -> CarryEventV1 {
    let at = bar as i64 + BAR_HOUR_NS_V1;
    event(
        id,
        at,
        at + BAR_RANGE_DELAY_NS_V1,
        OrderActionV1::BarControllerRange(BarRangeV1 {
            policy_id: POLICY,
            bar_id: bar,
            open_ticks: o,
            high_ticks: h,
            low_ticks: l,
            close_ticks: c,
            capacity_lots: capacity,
        }),
    )
}

fn session(events: Vec<CarryEventV1>, cash: i64, controller: bool) -> CarrySessionV1 {
    session_with_retention(events, cash, controller, FinancialRetentionV1::Audit)
}

fn session_with_retention(
    events: Vec<CarryEventV1>,
    cash: i64,
    controller: bool,
    retention: FinancialRetentionV1,
) -> CarrySessionV1 {
    session_with_budget(events, cash, controller, retention, None)
}

fn session_with_budget(
    mut events: Vec<CarryEventV1>,
    cash: i64,
    controller: bool,
    retention: FinancialRetentionV1,
    budget: Option<BarControllerAuditBudgetV2>,
) -> CarrySessionV1 {
    let price = |value| {
        Some(FinancialPriceV1 {
            value,
            economic_at: 0,
            available_at: 0,
            revision: 1,
            maximum_age_ns: 10 * BAR_HOUR_NS_V1,
        })
    };
    let frame = FinancialValuationFrameV1 {
        as_of: 0,
        reporting_currency: BAR_USD_V1,
        fx_to_reporting: vec![price(1.0); 3],
        instrument_marks: vec![price(100.0)],
        collateral_haircuts: vec![1.0; 3],
        locked_collateral_eligible: vec![false; 3],
        profile_revision: 1,
    };
    let risk = RiskRequestV1 {
        version: 1,
        frame: frame.clone(),
        profiles: vec![RiskProfileV1 {
            account: A,
            profile_id: 1,
            revision: 1,
            effective_at: 0,
            available_at: 0,
            maximum_age_ns: 10 * BAR_HOUR_NS_V1,
            method: RiskMethodV1::Gross,
            collateral: (0..3)
                .map(|id| RiskCollateralScheduleV1 {
                    currency: CurrencyId(id),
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
                maintenance_rate: 0.005,
                initial_floor: 0.0,
                maintenance_floor: 0.0,
                initial_addon: 0.0,
                maintenance_addon: 0.0,
            },
        }],
        scenarios: vec![],
        obligations: vec![],
        horizons: vec![],
        commitments: vec![],
        planner: None,
        factor_bands: vec![],
    };
    events.push(event(
        1,
        0,
        0,
        OrderActionV1::Configure {
            profile: OrderExecutionProfileV1 {
                revision: 1,
                maximum_orders: 64,
                maximum_reports_per_order: 64,
                maximum_commands_per_callback: 16,
                submit_latency_ns: 0,
                cancel_latency_ns: 0,
                amend_latency_ns: 0,
                feedback_latency_ns: 0,
                report_mode: ReportModeV1::Incremental,
            },
            instruments: vec![OrderInstrumentBindingV1 {
                symbol: 2,
                definition_revision: 1,
                kind: OrderInstrumentKindV1::Position { instrument: I },
                price_quantum: quantum("0.01").unwrap(),
                quantity_quantum: quantum("0.001").unwrap(),
                minimum_lots: 1,
                maximum_lots: 10_000,
                minimum_quote_notional_count: 0,
                lower_price_ticks: Some(1),
                upper_price_ticks: None,
                maker_fees: vec![],
                taker_fees: vec![],
            }],
            risk: Some(Box::new(risk)),
        },
    ));
    events.push(event(
        2,
        0,
        0,
        OrderActionV1::ConfigureRiskObservations(
            OrderRiskObservationSourceV1::CommittedCarryPricesV1,
        ),
    ));
    if controller {
        let config = BarControllerConfigV1 {
            policy_id: POLICY,
            account: A,
            symbol: 2,
            instrument: I,
            budget_count: 10_000_000_000,
            command_id_base: 2_000_000,
        };
        let action = match budget {
            Some(audit_budget) => OrderActionV1::ConfigureBarControllerV2 {
                config,
                audit_budget,
            },
            None => OrderActionV1::ConfigureBarController(config),
        };
        events.push(event(3, 1, 1, action));
    }
    let currency = NativeCurrencySpecV1 {
        quantum: quantum("0.00000001").unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A],
                currencies: vec![currency; 3],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: BAR_USD_V1,
                    quantity_quantum: quantum("0.001").unwrap(),
                    multiplier: "1".parse().unwrap(),
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                }],
                maximum_operations: 10000,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::from([(
                    (A, BAR_USD_V1),
                    NativeBalanceV1 {
                        available: cash,
                        ..Default::default()
                    },
                )]),
                positions: BTreeMap::new(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations: vec![],
            admission: FinancialAdmissionV1::ModelProposal,
            retention,
            valuation: frame,
        },
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 50_000,
            max_events_per_timestamp: 256,
            max_microstep: 64,
        },
    )
    .unwrap()
}

fn lots(s: &CarrySessionV1) -> i64 {
    s.account
        .state()
        .positions
        .get(&(A, I))
        .map_or(0, |v| v.lots)
}

#[test]
fn literal_levels_round_only_final_prices_after_native_binary_boundary() {
    let long = levels_from_native_average(100.06, 1, 3025, 100000).unwrap();
    let short = levels_from_native_average(100.06, -1, 3025, 100000).unwrap();
    assert_eq!((long.stop, long.take), (9704, 10612));
    assert_eq!((short.stop, short.take), (10308, 9400));
    let average = (2.0 * 100.01 + 100.02) / 3.0;
    assert_eq!(
        levels_from_native_average(average, 1, 3, 100).unwrap().stop,
        9702
    );
    assert_eq!(levels(10001, 1, 3, 100).unwrap().stop, 9701);
    assert!(levels(10000, -1, 1, 2).is_err());
}

#[test]
fn entry_is_next_open_actual_basis_and_terminal_exposure_is_not_flattened() {
    let mut s = session(vec![open(10, 0, 11000, 1, 1000)], 100_000_000_000, true);
    s.advance_through(BAR_OPEN_DELAY_NS_V1 - 1).unwrap();
    assert_eq!(lots(&s), 0);
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    assert_eq!(lots(&s), 909);
    let work = s.actual_work_snapshot();
    assert!(work.order_contract && work.bar_controller_contract);
    assert_eq!(work.commands.bar_controller, Some(1));
    assert_eq!(work.commands.total(), Some(1));
    assert_eq!(work.original_nonzero_fills, Some(1));
    let report = s.finish_report_checked().unwrap();
    let snapshot = report.bar_controller.unwrap();
    let row = snapshot.audit.last().unwrap();
    assert_eq!((row.stop_ticks, row.take_ticks), (Some(9900), Some(13200)));
    assert_eq!(row.committed_at, BAR_OPEN_DELAY_NS_V1);
    assert!(snapshot.audit_available);
    assert_eq!(snapshot.audit_dropped, 0);
    let mark = s.frame.instrument_marks[0].unwrap();
    assert_eq!(
        (mark.value, mark.economic_at, mark.available_at),
        (110.0, 0, BAR_OPEN_DELAY_NS_V1)
    );
    assert!(
        s.order_execution
            .as_ref()
            .unwrap()
            .current_liquidity
            .is_empty()
    );
}

#[test]
fn favorable_open_gap_then_stop_touch_uses_stop_at_range_availability() {
    let hour = BAR_HOUR_NS_V1 as u64;
    let mut s = session(
        vec![
            open(10, 0, 10000, 1, 1000),
            range(11, 0, 10000, 10500, 9900, 10200, 1000),
            open(12, hour, 12500, 0, 1000),
            range(13, hour, 12500, 13000, 8500, 12500, 1000),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(2 * BAR_HOUR_NS_V1).unwrap();
    assert_eq!(lots(&s), 1000);
    s.advance_through(2 * BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    assert_eq!(lots(&s), 0);
    let row = s
        .finish_report()
        .bar_controller
        .unwrap()
        .audit
        .pop()
        .unwrap();
    assert_eq!(row.reason, Some(BarOrderReasonV1::Stop));
    assert!(row.ambiguous);
    let owner = s.order_execution().unwrap();
    let fill = (1..owner.next_report_id())
        .filter_map(|id| owner.order_report(id))
        .filter(|r| r.kind == OrderReportKindV1::Filled)
        .last()
        .unwrap();
    assert_eq!(fill.fill_price_ticks, Some(9000));
    assert_eq!(fill.economic_at, 2 * BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1);
    let mark = s.frame.instrument_marks[0].unwrap();
    assert_eq!(
        (mark.value, mark.economic_at, mark.available_at),
        (
            125.0,
            2 * BAR_HOUR_NS_V1,
            2 * BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1
        )
    );
}

#[test]
fn partial_reversal_blocks_opposite_and_full_reversal_shares_one_capacity() {
    for (capacity, expected) in [(20, 980), (1500, -500)] {
        let mut s = session(
            vec![
                open(10, 0, 10000, 1, 1000),
                range(11, 0, 10000, 10500, 9900, 10000, 1000),
                open(12, BAR_HOUR_NS_V1 as u64, 10000, -1, capacity),
            ],
            100_000_000_000,
            true,
        );
        s.advance_through(BAR_HOUR_NS_V1 + BAR_OPEN_DELAY_NS_V1)
            .unwrap();
        assert_eq!(lots(&s), expected);
        assert!(s.account.state().reservations.is_empty());
    }
}

#[test]
fn partial_entry_exit_and_source_retries_never_replenish_capacity() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 1, 600),
            open(12, 0, 10000, 1, 600),
            range(11, 0, 10000, 12500, 8500, 10000, 200),
            range(13, 0, 10000, 12500, 8500, 10000, 200),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    assert_eq!(lots(&s), 400);
    let snapshot = s.finish_report().bar_controller.unwrap();
    assert!(snapshot.residual_exit_latched);
    assert_eq!(
        snapshot
            .audit
            .iter()
            .filter(|r| r.status == "IOC_COMMITTED")
            .count(),
        2
    );
}

#[test]
fn native_currency_shortfall_is_not_hidden_by_entry_budget() {
    let mut s = session(vec![open(10, 0, 10000, 1, 1000)], 0, true);
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    assert_eq!(lots(&s), 0);
    assert_eq!(s.account.state().balances[&(A, BAR_USD_V1)].available, 0);
    assert_eq!(
        s.finish_report()
            .bar_controller
            .unwrap()
            .audit
            .last()
            .unwrap()
            .status,
        "IOC_NO_FILL"
    );
}

#[test]
fn audit_capacity_rejects_before_controller_or_financial_mutation() {
    let events = (0..(BAR_AUDIT_LIMIT_V1 / 5 + 1))
        .map(|n| {
            open(
                100 + n as u64,
                n as u64 * BAR_HOUR_NS_V1 as u64,
                10000,
                0,
                0,
            )
        })
        .collect();
    let mut s = session(events, 100_000_000_000, true);
    assert_eq!(s.advance_through(1), Err(FinancialErrorV1::Capacity));
    assert!(s.bar_controller.is_none());
    assert_eq!(s.account.operation_count(), 0);
    assert_eq!(lots(&s), 0);
}

#[test]
fn non_audit_retention_is_explicitly_unavailable_not_truncated() {
    let mut s = session_with_retention(
        vec![open(10, 0, 10000, 1, 1000)],
        100_000_000_000,
        true,
        FinancialRetentionV1::Compact,
    );
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    let snapshot = s.finish_report_checked().unwrap().bar_controller.unwrap();
    assert!(!snapshot.audit_available);
    assert!(snapshot.audit.is_empty());
    assert_eq!(snapshot.audit_dropped, 3);
    assert_eq!(snapshot.position_lots, 1000);
}

#[test]
fn legacy_none_and_failure_reports_retain_controller_state_when_present() {
    let mut legacy = session(vec![], 100_000_000_000, false);
    legacy.advance_through(1).unwrap();
    assert!(
        legacy
            .finish_report_checked()
            .unwrap()
            .bar_controller
            .is_none()
    );
    let mut bad = range(11, 0, 10000, 12500, 8500, 10000, 1000);
    bad.available_at -= 1;
    bad.received_at -= 1;
    let mut s = session(
        vec![open(10, 0, 10000, 1, 1000), bad],
        100_000_000_000,
        true,
    );
    assert!(
        s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
            .is_err()
    );
    let report = s.finish_report();
    assert_eq!(report.bar_controller.unwrap().position_lots, 1000);
    assert_eq!(lots(&s), 1000);
}
