#[path = "q121_order_session/mod.rs"]
mod fixtures;
use fixtures::*;
use quantbt_domain::ids::TimestampNs;
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
    session::causal_clock::EventTimesV1,
};

fn fact(id: u64, at: i64, lots: i64, ticks: i64) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 10,
        economic_at: at,
        available_at: at,
        definition_revision: 1,
        revision: 0,
        kind: FinancialOperationKindV1::SpotFill {
            account: A,
            base: BASE,
            quote: QUOTE,
            base_count: lots * 100,
            price: quantum("0.01").amount(ticks).unwrap(),
        },
        fees: vec![],
        reservation: None,
    }
}

fn report(id: u64, at: i64, received: i64, cumulative: bool, quantity: u64) -> ExecutionReportV1 {
    ExecutionReportV1 {
        order: OrderIdV1(10),
        id: ReportIdV1(id),
        revision: ReportRevisionV1(0),
        order_revision: OrderRevisionIdV1(1),
        times: EventTimesV1 {
            economic: TimestampNs(at),
            available: TimestampNs(at),
            received: TimestampNs(received),
        },
        economic_ordinal: None,
        value: if cumulative {
            ExecutionValueV1::Cumulative {
                sequence: id,
                quantity,
            }
        } else {
            ExecutionValueV1::Incremental {
                fill: FillIdV1(id),
                quantity,
                price_count: 1000,
            }
        },
    }
}

fn observation(
    id: u64,
    report: ExecutionReportV1,
    operation: Option<FinancialOperationV1>,
    admission: ReportAdmissionV1,
) -> CarryEventV1 {
    let mut row = event(
        id,
        report.times.economic.0,
        OrderActionV1::ObservedReport {
            report,
            admission,
            operation,
        },
    );
    row.available_at = report.times.available.0;
    row.received_at = report.times.received.0;
    row
}

fn correction_group_event(id: u64, price: i64, fee: i64, through: u64) -> CarryEventV1 {
    let members = [(100, 0, 2, price, fee), (101, 1, 0, 1000, 2)]
        .into_iter()
        .map(|(prior, offset, lots, ticks, fee)| {
            let at = 10 + offset as i64;
            let mut report = report(prior, at, 29, true, 2);
            report.id = ReportIdV1(110 + offset);
            report.revision = ReportRevisionV1(1);
            report.times.available = TimestampNs(20);
            let root = 1000 + offset;
            let mut replacement = fact(root, at, lots, ticks);
            replacement.available_at = 20;
            replacement.revision = 1;
            replacement.fees.push(FinancialFeeV1 {
                currency: QUOTE,
                count: fee,
                source_id: 17,
            });
            let operation = FinancialOperationV1 {
                operation_id: 1200 + offset,
                source_event_id: root,
                revision: 1,
                available_at: 20,
                kind: FinancialOperationKindV1::Correction {
                    target: root,
                    replacement: Box::new(replacement),
                },
                ..fact(root, at, 0, ticks)
            };
            RecordedCorrectionMemberV1 {
                report,
                previous: ReportIdV1(prior),
                operation,
            }
        })
        .collect();
    let mut row = event(
        id,
        11,
        OrderActionV1::ObservedCorrectionGroup(RecordedCorrectionGroupV1 {
            frontier: CumulativeCorrectionFrontierV1 {
                through: ReportIdV1(through),
                quantity: 2,
            },
            members,
        }),
    );
    row.available_at = 20;
    row.received_at = 29;
    row
}

fn correction_group_session(
    accepted: i64,
    cash: i64,
    corrections: Vec<CarryEventV1>,
    retention: FinancialRetentionV1,
) -> CarrySessionV1 {
    let mut p = profile();
    p.report_mode = ReportModeV1::Cumulative;
    let events = [
        event(
            2,
            1,
            OrderActionV1::Submit(place(10, accepted, OrderTimeInForceV1::Gtc)),
        ),
        observation(
            3,
            report(100, 10, 12, true, 1),
            Some(fact(1000, 10, 1, 1000)),
            ReportAdmissionV1::Original,
        ),
        observation(
            4,
            report(101, 11, 13, true, 2),
            Some(fact(1001, 11, 1, 1000)),
            ReportAdmissionV1::Original,
        ),
    ];
    custom_session(
        events.into_iter().chain(corrections).collect(),
        retention,
        p,
        binding(),
        cash,
    )
}

#[test]
fn recorded_group_commits_one_order_transition_with_the_actual_root_and_reserve() {
    for (total, cash, reserved) in [(2, 98194, 0), (3, 97194, 1000)] {
        let mut s = correction_group_session(
            total,
            100000,
            vec![
                correction_group_event(7, 900, 4, 101),
                correction_group_event(8, 900, 4, 101),
            ],
            FinancialRetentionV1::Audit,
        );
        s.enable_durable_checkpoints_v1().unwrap();
        s.advance_through(20).unwrap();
        let state = s.account().state();
        assert_eq!(state.balances[&(A, QUOTE)].available, cash);
        assert_eq!(state.balances[&(A, QUOTE)].reserved, reserved);
        assert_eq!(state.balances[&(A, BASE)].available, 200);
        let receipt = reports(&s)
            .into_iter()
            .filter(|r| r.kind == OrderReportKindV1::Corrected)
            .collect::<Vec<_>>();
        let [receipt] = receipt.as_slice() else {
            panic!("expected one actual group receipt");
        };
        assert_eq!(
            (
                receipt.filled_count,
                receipt.working_count,
                receipt.fill_delta_lots
            ),
            (2, total - 2, 0)
        );
        assert_eq!(receipt.fill_price_ticks, None);
        assert_eq!(receipt.fees, [(QUOTE, 6)]);
        assert_eq!(receipt.received_at, 29);
        let clock = s.capture_execution_clock_v2(20, 1000).unwrap().unwrap();
        let relevant = clock
            .roots
            .iter()
            .filter(|root| root.kind == "Correction")
            .map(|root| (root.operation_id, root.event_id, root.binding))
            .collect::<Vec<_>>();
        assert_eq!(
            relevant,
            [
                (1200, Some(7), "RECORDED_REPORT"),
                (1201, Some(7), "RECORDED_REPORT")
            ]
        );
        assert_eq!(s.account().original_nonzero_fill_count(), Some(2));
        let caller =
            quantbt_engine::session::CallerStateV1::new("group.v1".into(), vec![9]).unwrap();
        let packet = s.durable_checkpoint_v1(caller).unwrap();
        let mut target = correction_group_session(
            total,
            100000,
            vec![
                correction_group_event(7, 900, 4, 101),
                correction_group_event(8, 900, 4, 101),
            ],
            FinancialRetentionV1::Audit,
        );
        target
            .restore_durable_checkpoint_v1(&packet, "group.v1")
            .unwrap();
        target.advance_through(29).unwrap();
        assert_eq!(target.account().state(), state);
        assert_eq!(target.account().original_nonzero_fill_count(), Some(2));
        assert_eq!(reports(&target), reports(&s));
    }
}

#[test]
fn recorded_group_rejects_bad_source_price_or_cash_without_committing_either_root() {
    for (cash, ticks, fee, through) in [
        (100000, 900, 4, 701),
        (100000, 1100, 4, 101),
        (3000, 900, 350, 101),
    ] {
        let mut s = correction_group_session(
            3,
            cash,
            vec![correction_group_event(7, ticks, fee, through)],
            FinancialRetentionV1::Audit,
        );
        s.advance_through(19).unwrap();
        let before = s.account().state().clone();
        let rows = reports(&s);
        assert!(s.advance_through(20).is_err());
        assert_eq!(s.account().state(), &before);
        assert_eq!(s.account().original_nonzero_fill_count(), Some(2));
        assert_eq!(reports(&s), rows);
    }
}

#[test]
fn cumulative_one_two_three_retry_and_repeated_total_post_only_three_actual_units() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut p = profile();
        p.report_mode = ReportModeV1::Cumulative;
        let third = report(102, 12, 14, true, 3);
        let mut repeated_total = report(103, 12, 15, true, 3);
        repeated_total.times.available = TimestampNs(13);
        let mut s = custom_session(
            vec![
                event(
                    2,
                    1,
                    OrderActionV1::Submit(place(10, 3, OrderTimeInForceV1::Gtc)),
                ),
                observation(
                    3,
                    report(100, 10, 12, true, 1),
                    Some(fact(1000, 10, 1, 1000)),
                    ReportAdmissionV1::Original,
                ),
                observation(
                    4,
                    report(101, 11, 13, true, 2),
                    Some(fact(1001, 11, 1, 1000)),
                    ReportAdmissionV1::Original,
                ),
                observation(
                    5,
                    third,
                    Some(fact(1002, 12, 1, 1000)),
                    ReportAdmissionV1::Original,
                ),
                observation(
                    6,
                    third,
                    Some(fact(1002, 12, 1, 1000)),
                    ReportAdmissionV1::Original,
                ),
                observation(7, repeated_total, None, ReportAdmissionV1::Original),
            ],
            retention,
            p,
            binding(),
            100000,
        );
        s.advance_through(30).unwrap();
        assert_eq!(s.account().state().balances[&(A, BASE)].available, 300);
        assert_eq!(s.account().state().balances[&(A, QUOTE)].available, 97000);
        assert!(s.account().state().reservations.is_empty());
        let rows = reports(&s);
        assert_eq!(
            rows.iter()
                .filter(|row| row.kind == OrderReportKindV1::Filled)
                .map(|row| row.fill_delta_lots)
                .collect::<Vec<_>>(),
            vec![1, 1, 1]
        );
        assert_eq!(
            rows.iter()
                .filter(|row| row.kind == OrderReportKindV1::Reconciled)
                .count(),
            1
        );
        assert_eq!(rows.last().unwrap().filled_count, 3);
    }
}

#[test]
fn cancel_ack_overtakes_fill_details_without_leaking_quantity_then_terminal_correction_restates_money()
 {
    let original = fact(1000, 10, 3, 1000);
    let original_report = report(100, 10, 30, false, 3);
    let mut corrected_report = original_report;
    corrected_report.id = ReportIdV1(101);
    corrected_report.revision = ReportRevisionV1(1);
    corrected_report.times.available = TimestampNs(40);
    corrected_report.times.received = TimestampNs(42);
    corrected_report.value = ExecutionValueV1::Incremental {
        fill: FillIdV1(100),
        quantity: 2,
        price_count: 900,
    };
    let mut replacement = fact(1000, 10, 2, 900);
    replacement.revision = 1;
    replacement.available_at = 40;
    let correction = FinancialOperationV1 {
        operation_id: 1001,
        source_event_id: 1000,
        causation_id: None,
        correlation_id: 10,
        economic_at: 10,
        available_at: 40,
        definition_revision: 1,
        revision: 1,
        kind: FinancialOperationKindV1::Correction {
            target: 1000,
            replacement: Box::new(replacement),
        },
        fees: vec![],
        reservation: None,
    };
    let mut s = session(
        vec![
            event(
                2,
                1,
                OrderActionV1::Submit(place(10, 10, OrderTimeInForceV1::Gtc)),
            ),
            observation(
                3,
                original_report,
                Some(original),
                ReportAdmissionV1::Original,
            ),
            event(
                4,
                20,
                OrderActionV1::Submit(OrderCommandV1 {
                    command_id: 20,
                    kind: OrderCommandKindV1::Cancel { order_id: 10 },
                }),
            ),
            event(5, 27, OrderActionV1::Decision { decision_id: 27 }),
            observation(
                6,
                corrected_report,
                Some(correction),
                ReportAdmissionV1::AuthorizedCorrection {
                    previous: ReportIdV1(100),
                },
            ),
        ],
        FinancialRetentionV1::Audit,
    );
    s.enable_order_callbacks().unwrap();
    let mut at27 = None;
    while let Some(view) = s.advance_to_order_decision(50).unwrap() {
        if view.received_at == 27 {
            at27 = Some(view.clone());
        }
        s.submit_order_commands(&[]).unwrap();
    }
    let early = at27.unwrap();
    let ack = early
        .received_reports
        .iter()
        .find(|row| row.kind == OrderReportKindV1::Canceled)
        .unwrap();
    assert!(ack.known_quantities.is_none());
    assert!(
        early
            .known_balances
            .iter()
            .all(|(_, c, v)| *c != BASE || v[0] == 0)
    );
    assert_eq!(s.account().state().balances[&(A, BASE)].available, 200);
    assert_eq!(s.account().state().balances[&(A, QUOTE)].available, 98200);
    assert!(s.account().state().reservations.is_empty());
    let corrected = reports(&s)
        .into_iter()
        .find(|row| row.kind == OrderReportKindV1::Corrected)
        .unwrap();
    assert_eq!(
        (
            corrected.actual_fill_lots,
            corrected.fill_delta_lots,
            corrected.terminal_unfilled_count
        ),
        (2, -1, 8)
    );
    // Historical client decision is not rewritten after the correction.
    assert!(
        early
            .received_reports
            .iter()
            .all(|row| row.kind != OrderReportKindV1::Corrected)
    );
}

#[test]
fn quantity_notice_without_financial_detail_stops_without_phantom_cash_or_inventory() {
    let mut p = profile();
    p.report_mode = ReportModeV1::Cumulative;
    let mut s = custom_session(
        vec![
            event(
                2,
                1,
                OrderActionV1::Submit(place(10, 3, OrderTimeInForceV1::Gtc)),
            ),
            observation(
                3,
                report(100, 10, 12, true, 1),
                None,
                ReportAdmissionV1::Original,
            ),
        ],
        FinancialRetentionV1::Audit,
        p,
        binding(),
        100000,
    );
    assert!(s.advance_through(30).is_err());
    assert_eq!(s.account().state().balances[&(A, QUOTE)].available, 97000);
    assert_eq!(s.account().state().balances[&(A, QUOTE)].reserved, 3000);
    assert!(!s.account().state().balances.contains_key(&(A, BASE)));
    assert!(
        reports(&s)
            .iter()
            .all(|row| row.kind != OrderReportKindV1::Filled)
    );
}

#[test]
fn financial_quantity_mismatch_is_not_silently_accepted_as_the_reported_order_fill() {
    let mut s = session(
        vec![
            event(
                2,
                1,
                OrderActionV1::Submit(place(10, 3, OrderTimeInForceV1::Gtc)),
            ),
            observation(
                3,
                report(100, 10, 12, false, 1),
                Some(fact(1000, 10, 2, 1000)),
                ReportAdmissionV1::Original,
            ),
        ],
        FinancialRetentionV1::Audit,
    );
    assert!(s.advance_through(30).is_err());
    assert!(!s.account().state().balances.contains_key(&(A, BASE)));
    assert_eq!(s.account().state().balances[&(A, QUOTE)].reserved, 3000);
}

#[test]
fn synthetic_matcher_emits_cumulative_notices_without_changing_actual_fill_deltas() {
    let mut p = profile();
    p.report_mode = ReportModeV1::Cumulative;
    let mut s = custom_session(
        vec![
            event(
                2,
                1,
                OrderActionV1::Submit(place(10, 3, OrderTimeInForceV1::Gtc)),
            ),
            opportunity(3, 10, 1),
            opportunity(4, 11, 2),
        ],
        FinancialRetentionV1::Audit,
        p,
        binding(),
        100000,
    );
    s.advance_through(30).unwrap();
    let rows = reports(&s);
    let fills: Vec<_> = rows
        .iter()
        .filter(|row| row.kind == OrderReportKindV1::Filled)
        .collect();
    assert_eq!(
        fills.iter().map(|row| row.filled_count).collect::<Vec<_>>(),
        vec![1, 3]
    );
    assert_eq!(
        fills
            .iter()
            .map(|row| row.fill_delta_lots)
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    assert_eq!(s.account().state().balances[&(A, BASE)].available, 300);
    assert_eq!(s.account().state().balances[&(A, QUOTE)].available, 97000);
}

#[path = "order_raw_correction/mod.rs"]
mod raw_correction_authority;
