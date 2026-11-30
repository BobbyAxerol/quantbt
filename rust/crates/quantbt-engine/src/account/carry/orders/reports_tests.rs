//! Literal receive/projection controls, executed only by the main test owner.
#[path = "account_feedback_tests.rs"]
mod account_feedback_tests;
#[path = "union_diagnostic_tests.rs"]
mod union_diagnostic_tests;
use super::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::sync::Arc;

const ACCOUNT: AccountId = AccountId(0);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);

fn session(per_order: usize, events: usize, microsteps: u32) -> CarrySessionV1 {
    let q = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let currency = NativeCurrencySpecV1 {
        quantum: q,
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    let profile = OrderExecutionProfileV1 {
        report_mode: crate::orders::lifecycle_v1::ReportModeV1::Incremental,
        revision: 1,
        maximum_orders: 2,
        maximum_reports_per_order: per_order,
        maximum_commands_per_callback: 4,
        submit_latency_ns: 0,
        cancel_latency_ns: 0,
        amend_latency_ns: 0,
        feedback_latency_ns: 2,
    };
    let binding = OrderInstrumentBindingV1 {
        symbol: 0,
        definition_revision: 0,
        kind: OrderInstrumentKindV1::Spot {
            base: BASE,
            quote: QUOTE,
        },
        price_quantum: q,
        quantity_quantum: q,
        minimum_lots: 1,
        maximum_lots: 1000,
        minimum_quote_notional_count: 0,
        lower_price_ticks: None,
        upper_price_ticks: None,
        maker_fees: vec![],
        taker_fees: vec![],
    };
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![ACCOUNT],
            currencies: vec![currency.clone(), currency],
            instruments: vec![],
            maximum_operations: 64,
        }),
        opening: FinancialStateV1 {
            balances: [(
                (ACCOUNT, QUOTE),
                NativeBalanceV1 {
                    available: 1000,
                    ..Default::default()
                },
            )]
            .into_iter()
            .collect(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![],
        admission: FinancialAdmissionV1::ModelProposal,
        retention: FinancialRetentionV1::Audit,
        valuation: FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: QUOTE,
            fx_to_reporting: vec![],
            instrument_marks: vec![],
            collateral_haircuts: vec![],
            locked_collateral_eligible: vec![],
            profile_revision: 0,
        },
    };
    let input = [10, 22, 24]
        .into_iter()
        .enumerate()
        .map(|(index, at)| CarryEventV1 {
            event_id: index as u64 + 1,
            source_id: 1,
            source_sequence: index as u64,
            economic_at: at,
            available_at: at,
            received_at: at,
            microstep: 0,
            revision: 0,
            causes: vec![],
            fees: vec![],
            action: CarryActionV1::Order(OrderActionV1::Opportunity(OrderOpportunityV1 {
                liquidity_id: index as u64,
                symbol: 0,
                side: 1,
                price_ticks: 10,
                lots: 10,
                role: OrderLiquidityRoleV1::Taker,
                maximum_age_ns: 0,
            })),
        })
        .collect();
    let mut s = CarrySessionV1::new(
        request,
        CarryBundleV1 {
            version: 1,
            events: input,
            maximum_events: events,
            max_events_per_timestamp: 16,
            max_microstep: microsteps,
        },
    )
    .unwrap();
    s.order_execution =
        Some(OrderExecutionStateV1::new(profile, vec![binding], None, &s.account, 0).unwrap());
    s.clock.seal_through(TimestampNs(100)).unwrap();
    s
}

fn pop(s: &mut CarrySessionV1) -> CarryEventV1 {
    let node = s.clock.pop_next().unwrap().unwrap();
    s.economic[&node.id.0].clone()
}

fn empty_effects() -> FinancialEffectsV1 {
    FinancialEffectsV1 {
        balances: vec![],
        positions: vec![],
    }
}

fn report(
    id: u64,
    kind: OrderReportKindV1,
    economic: i64,
    received: i64,
    actual: i64,
) -> OrderReportV1 {
    let canceled = kind == OrderReportKindV1::Canceled;
    let filled = kind == OrderReportKindV1::Filled;
    OrderReportV1 {
        report_id: id,
        order_id: 7,
        task_id: Some(1),
        command_id: id,
        revision_id: 1,
        kind,
        economic_at: economic,
        available_at: economic,
        received_at: received,
        symbol: Some(0),
        account: Some(ACCOUNT),
        side: Some(1),
        accepted_count: 10,
        filled_count: actual,
        working_count: if canceled { 0 } else { 10 - actual },
        terminal_unfilled_count: if canceled { 10 - actual } else { 0 },
        actual_fill_lots: actual,
        fill_delta_lots: 0,
        execution_detail_watermark: None,
        fill_price_ticks: filled.then_some(10),
        liquidity_role: filled.then_some(OrderLiquidityRoleV1::Taker),
        fees: if filled { vec![(QUOTE, 1)] } else { vec![] },
        reason: None,
    }
}

fn rejection(id: u64, economic: i64, received: i64) -> OrderReportV1 {
    OrderReportV1 {
        task_id: None,
        symbol: None,
        account: None,
        side: None,
        accepted_count: 0,
        working_count: 0,
        reason: Some("UNKNOWN_ORDER"),
        ..report(id, OrderReportKindV1::Rejected, economic, received, 0)
    }
}

fn commit_fill(s: &mut CarrySessionV1, cause: u64, r: OrderReportV1, lots: i64) {
    let binding = s.order_execution.as_ref().unwrap().bindings[&0].clone();
    let mut op = crate::orders::execution_v1::financial::fill_operation(
        &binding,
        OrderLiquidityRoleV1::Taker,
        &s.account.plan,
        ACCOUNT,
        lots,
        10,
        (1 << 61) + r.report_id,
        r.economic_at,
    )
    .unwrap();
    op.fees = vec![FinancialFeeV1 {
        currency: QUOTE,
        count: 1,
        source_id: 0,
    }];
    let preview = s
        .account
        .preview_batch(
            &[op],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    s.preflight_order_report(cause, &r).unwrap();
    let (_, effects) = s
        .account
        .commit_observed(preview, FinancialFaultV1::None)
        .unwrap();
    s.publish_order_report(cause, r, effects).unwrap();
}

fn order(s: &CarrySessionV1) -> &OrderExecutionStateV1 {
    s.order_execution.as_ref().unwrap()
}

#[test]
fn committed_fill_is_not_client_known_until_explicit_receipt() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    let r = report(1, OrderReportKindV1::Filled, 10, 12, 3);
    let clock = s.clock.clone();
    s.preflight_order_report(cause.event_id, &r).unwrap();
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).next_report_id(), 1);
    assert_eq!(order(&s).generation, 0);
    commit_fill(&mut s, cause.event_id, r, 3);
    assert_eq!(s.account.state().balances[&(ACCOUNT, BASE)].available, 3);
    assert!(!order(&s).received.balances.contains_key(&(ACCOUNT, BASE)));
    assert!(order(&s).received_reports_snapshot().is_empty());
    let receipt = pop(&mut s);
    assert_eq!(receipt.received_at, 12);
    s.receive_order_report(1, &receipt).unwrap();
    assert_eq!(order(&s).received.balances[&(ACCOUNT, BASE)][0], 3);
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 969);
    let known = order(&s).received_reports_snapshot();
    assert_eq!(known[0].fill_delta_lots, 3);
    assert_eq!(known[0].known_quantities.unwrap().filled_count, 3);
    let generation = order(&s).generation;
    s.receive_order_report(1, &receipt).unwrap();
    assert_eq!(order(&s).generation, generation);
    assert_eq!(order(&s).received.delivered_count(), 1);
}

#[test]
fn cancel_ack_and_later_fill_detail_cannot_reveal_missing_fill_prefix() {
    let mut s = session(8, 64, 8);
    let first = pop(&mut s);
    commit_fill(
        &mut s,
        first.event_id,
        report(1, OrderReportKindV1::Filled, 10, 40, 3),
        3,
    );
    let second = pop(&mut s);
    commit_fill(
        &mut s,
        second.event_id,
        report(2, OrderReportKindV1::Filled, 22, 35, 5),
        2,
    );
    let cancel = pop(&mut s);
    s.publish_order_report(
        cancel.event_id,
        report(3, OrderReportKindV1::Canceled, 24, 26, 5),
        empty_effects(),
    )
    .unwrap();
    let ack = pop(&mut s);
    s.receive_order_report(3, &ack).unwrap();
    let frozen = order(&s).received_reports_snapshot();
    assert_eq!(frozen[0].kind, OrderReportKindV1::Canceled);
    assert_eq!(frozen[0].execution_detail_watermark, Some(2));
    assert_eq!(frozen[0].known_quantities, None);
    assert_eq!(frozen[0].fill_delta_lots, 0);
    assert!(frozen[0].fees.is_empty());
    assert_eq!(order(&s).order_report(3).unwrap().filled_count, 5);
    let later_fill = pop(&mut s);
    s.receive_order_report(2, &later_fill).unwrap();
    assert_eq!(order(&s).received.balances[&(ACCOUNT, BASE)][0], 2);
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 979);
    let partial = order(&s).received_reports_snapshot();
    assert_eq!(partial[1].fill_delta_lots, 2);
    assert!(partial.iter().all(|r| r.known_quantities.is_none()));
    let earlier_fill = pop(&mut s);
    s.receive_order_report(1, &earlier_fill).unwrap();
    assert_eq!(order(&s).received.balances[&(ACCOUNT, BASE)][0], 5);
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 948);
    let complete = order(&s).received_reports_snapshot();
    assert_eq!(
        complete
            .iter()
            .map(|r| r.fill_delta_lots)
            .collect::<Vec<_>>(),
        vec![0, 2, 3]
    );
    let quantities = complete[0].known_quantities.unwrap();
    assert_eq!(
        (
            quantities.filled_count,
            quantities.working_count,
            quantities.terminal_unfilled_count
        ),
        (5, 0, 5)
    );
    assert_eq!(frozen[0].known_quantities, None);
    assert!(partial.iter().all(|r| r.known_quantities.is_none()));
}

#[test]
fn publication_retries_are_noop_and_changed_content_conflicts() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    let r = rejection(1, 10, 12);
    s.publish_order_report(cause.event_id, r.clone(), empty_effects())
        .unwrap();
    let clock = s.clock.clone();
    let generation = order(&s).generation;
    s.publish_order_report(cause.event_id, r.clone(), empty_effects())
        .unwrap();
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).generation, generation);
    assert_eq!(order(&s).next_report_id(), 2);
    let mut changed = r;
    changed.reason = Some("CHANGED");
    assert_eq!(
        s.publish_order_report(cause.event_id, changed, empty_effects()),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).generation, generation);
}

#[test]
fn conflicting_effects_do_not_schedule_or_advance_report_identity() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    commit_fill(
        &mut s,
        cause.event_id,
        report(1, OrderReportKindV1::Filled, 10, 12, 3),
        3,
    );
    let audit = order(&s).order_report(1).unwrap().clone();
    let clock = s.clock.clone();
    let generation = order(&s).generation;
    assert_eq!(
        s.publish_order_report(cause.event_id, audit, empty_effects()),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).generation, generation);
    assert_eq!(order(&s).next_report_id(), 2);
}

#[test]
fn premature_or_conflicting_receipt_leaves_projection_untouched() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    let mut r = rejection(1, 10, 12);
    r.symbol = Some(999);
    s.publish_order_report(cause.event_id, r, empty_effects())
        .unwrap();
    let receipt = s.economic[&order(&s).reports[&1].feedback_event_id].clone();
    let projection = order(&s).received.clone();
    let generation = order(&s).generation;
    assert!(s.receive_order_report(1, &receipt).is_err());
    assert_eq!(order(&s).received, projection);
    assert_eq!(order(&s).generation, generation);
    let receipt = pop(&mut s);
    let mut wrong = receipt.clone();
    wrong.received_at += 1;
    assert_eq!(
        s.receive_order_report(1, &wrong),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(order(&s).received, projection);
    s.receive_order_report(1, &receipt).unwrap();
    let known = order(&s).received_reports_snapshot();
    assert_eq!(
        (
            known[0].task_id,
            known[0].account,
            known[0].symbol,
            known[0].side
        ),
        (None, None, Some(999), None)
    );
    assert_eq!(known[0].known_quantities, None);
}

#[test]
fn report_and_clock_limits_are_preflightable_and_atomic() {
    let mut s = session(1, 64, 8);
    let cause = pop(&mut s);
    s.publish_order_report(cause.event_id, rejection(1, 10, 12), empty_effects())
        .unwrap();
    let clock = s.clock.clone();
    let generation = order(&s).generation;
    let overflow = rejection(2, 10, 13);
    assert_eq!(
        s.preflight_order_report(cause.event_id, &overflow),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(
        s.publish_order_report(cause.event_id, overflow, empty_effects()),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).generation, generation);
    assert_eq!(order(&s).next_report_id(), 2);
    assert_eq!(s.account.operation_count(), 0);
    let mut full_clock = session(8, 3, 8);
    let cause = pop(&mut full_clock);
    let clock = full_clock.clock.clone();
    assert!(
        full_clock
            .preflight_order_report(cause.event_id, &rejection(1, 10, 12))
            .is_err()
    );
    assert!(
        full_clock
            .publish_order_report(cause.event_id, rejection(1, 10, 12), empty_effects())
            .is_err()
    );
    assert_eq!(full_clock.clock, clock);
    assert_eq!(order(&full_clock).next_report_id(), 1);
    assert!(order(&full_clock).reports.is_empty());
}

#[test]
fn global_report_bound_does_not_allow_unbounded_unknown_order_rejections() {
    let mut s = session(1, 64, 8);
    let cause = pop(&mut s);
    for (id, order_id) in [(1, 7), (2, 8)] {
        let mut r = rejection(id, 10, 12);
        r.order_id = order_id;
        s.publish_order_report(cause.event_id, r, empty_effects())
            .unwrap();
    }
    let mut r = rejection(3, 10, 12);
    r.order_id = 9;
    let clock = s.clock.clone();
    assert_eq!(
        s.preflight_order_report(cause.event_id, &r),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).reports.len(), 2);
    let receipt = pop(&mut s);
    let second = s.economic[&order(&s).reports[&2].feedback_event_id].clone();
    assert!(s.receive_order_report(2, &second).is_err());
    s.receive_order_report(1, &receipt).unwrap();
}

#[test]
fn same_time_microstep_and_generation_overflow_fail_before_mutation() {
    let mut s = session(8, 64, 0);
    let cause = pop(&mut s);
    let clock = s.clock.clone();
    assert!(
        s.publish_order_report(cause.event_id, rejection(1, 10, 10), empty_effects())
            .is_err()
    );
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).next_report_id(), 1);
    s.order_execution.as_mut().unwrap().generation = u64::MAX;
    assert_eq!(
        s.preflight_order_report(cause.event_id, &rejection(1, 10, 12)),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(s.clock, clock);
}

#[test]
fn financial_report_requires_real_account_metadata() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    commit_fill(
        &mut s,
        cause.event_id,
        report(1, OrderReportKindV1::Filled, 10, 12, 3),
        3,
    );
    let effects = order(&s).reports[&1].effects.clone();
    let clock = s.clock.clone();
    assert_eq!(
        s.publish_order_report(cause.event_id, rejection(2, 10, 14), effects),
        Err(FinancialErrorV1::InvalidInput("unbound financial report"))
    );
    assert_eq!(s.clock, clock);
    assert_eq!(order(&s).next_report_id(), 2);
}

fn preflight_packet_unchanged(
    s: &CarrySessionV1,
    cause: u64,
    reports: &[OrderReportV1],
) -> FinancialResult<()> {
    let clock = s.clock.clone();
    let counters = |s: &CarrySessionV1| {
        let order = order(s);
        (
            order.next_report,
            order.generation,
            order.next_event,
            order.next_operation,
            order.reports.len(),
            order.account_reports.len(),
            order.report_ids_by_order.len(),
            order.received_report_ids.len(),
            order.received.delivered_count(),
            s.economic.len(),
            s.account.operation_count(),
        )
    };
    let before = counters(s);
    let quote = s.account.state().balances[&(ACCOUNT, QUOTE)].clone();
    let base = s.account.state().balances.get(&(ACCOUNT, BASE)).cloned();
    let result = s.preflight_order_reports(cause, reports);
    assert_eq!(s.clock, clock);
    assert_eq!(counters(s), before);
    assert_eq!(s.account.state().balances[&(ACCOUNT, QUOTE)], quote);
    assert_eq!(
        s.account.state().balances.get(&(ACCOUNT, BASE)),
        base.as_ref()
    );
    result
}

#[test]
fn multi_level_report_metadata_matches_sequential_publication() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    s.publish_order_report(
        cause.event_id,
        report(1, OrderReportKindV1::Accepted, 10, 12, 0),
        empty_effects(),
    )
    .unwrap();
    let mut packet = [
        report(0, OrderReportKindV1::Filled, 10, 12, 3),
        report(3, OrderReportKindV1::Filled, 10, 14, 7),
        report(0, OrderReportKindV1::Filled, 10, 13, 10),
        report(5, OrderReportKindV1::Reconciled, 10, 15, 10),
    ];
    packet[1].fill_price_ticks = Some(11);
    packet[2].fill_price_ticks = Some(12);
    for row in &mut packet {
        row.fill_delta_lots = -999;
        row.execution_detail_watermark = Some(u64::MAX);
    }
    let input = packet.clone();
    let normalized: Vec<_> = {
        let mut cursor = OrderReportCursorV1::new(order(&s), cause.event_id, None);
        packet
            .iter()
            .map(|row| {
                let (new, normalized) = cursor.prepare(row).unwrap();
                assert!(new);
                normalized
            })
            .collect()
    };
    assert_eq!(
        normalized
            .iter()
            .map(|row| (
                row.report_id,
                row.fill_delta_lots,
                row.execution_detail_watermark
            ))
            .collect::<Vec<_>>(),
        vec![
            (2, 3, Some(2)),
            (3, 4, Some(3)),
            (4, 3, Some(4)),
            (5, 0, Some(4))
        ]
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Ok(())
    );
    assert_eq!(packet, input);
    // Report-only publication control; depth/financial packet proof is separate.
    for (raw, expected) in packet.into_iter().zip(normalized) {
        s.publish_order_report(cause.event_id, raw, empty_effects())
            .unwrap();
        assert_eq!(order(&s).order_report(expected.report_id), Some(&expected));
    }
    assert_eq!(order(&s).next_report, 6);
    assert_eq!(order(&s).generation, 5);
    assert_eq!(s.account.operation_count(), 0);
}

#[test]
fn packet_metadata_tracks_each_touched_order_and_skips_unbound_rejections() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    let mut second = report(0, OrderReportKindV1::Filled, 10, 12, 5);
    second.order_id = 8;
    let packet = [
        report(0, OrderReportKindV1::Filled, 10, 12, 2),
        second,
        rejection(0, 10, 12),
        report(0, OrderReportKindV1::Filled, 10, 12, 6),
        report(0, OrderReportKindV1::Canceled, 10, 12, 6),
    ];
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Ok(())
    );
    for raw in packet {
        s.publish_order_report(cause.event_id, raw, empty_effects())
            .unwrap();
    }
    let metadata: Vec<_> = (1..=5)
        .map(|id| {
            let row = order(&s).order_report(id).unwrap();
            (
                row.order_id,
                row.fill_delta_lots,
                row.execution_detail_watermark,
            )
        })
        .collect();
    assert_eq!(
        metadata,
        vec![
            (7, 2, Some(1)),
            (8, 5, Some(2)),
            (7, 0, None),
            (7, 4, Some(4)),
            (7, 0, Some(4)),
        ]
    );
}

#[test]
fn later_packet_metadata_failure_does_not_stage_a_partial_prefix() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    let first = report(0, OrderReportKindV1::Filled, 10, 12, 3);
    for (mut second, error) in [
        (
            report(3, OrderReportKindV1::Filled, 10, 12, 7),
            FinancialErrorV1::InvalidInput("order report ID sequence"),
        ),
        (
            report(0, OrderReportKindV1::Accepted, 10, 12, 7),
            FinancialErrorV1::InvalidInput("order execution detail attribution"),
        ),
        (
            report(0, OrderReportKindV1::Filled, 10, 12, 7),
            FinancialErrorV1::InvalidInput("changed order report identity"),
        ),
    ] {
        if error == FinancialErrorV1::InvalidInput("changed order report identity") {
            second.task_id = Some(999);
        }
        let packet = [first.clone(), second];
        assert_eq!(
            preflight_packet_unchanged(&s, cause.event_id, &packet),
            Err(error)
        );
        assert!(order(&s).reports.is_empty());
    }
}

#[test]
fn packet_counts_existing_and_staged_per_order_reports() {
    let mut s = session(2, 64, 8);
    let cause = pop(&mut s);
    s.publish_order_report(
        cause.event_id,
        report(1, OrderReportKindV1::Accepted, 10, 12, 0),
        empty_effects(),
    )
    .unwrap();
    let packet = [
        report(0, OrderReportKindV1::Filled, 10, 12, 3),
        report(0, OrderReportKindV1::Filled, 10, 12, 10),
    ];
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet[..1]),
        Ok(())
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(order(&s).report_ids_by_order[&7], vec![1]);
}

#[test]
fn packet_global_capacity_includes_account_reports_and_other_orders() {
    let mut s = session(2, 64, 8);
    let cause = pop(&mut s);
    // Seed one retained account fact without another financial transaction.
    let id = 1 << 63;
    s.order_execution.as_mut().unwrap().account_reports.insert(
        id,
        PendingAccountReportV1 {
            report: ReceivedAccountReportV1 {
                report_id: id,
                source_event_id: cause.event_id,
                operation_ids: vec![],
                economic_at: 10,
                available_at: 10,
                received_at: 12,
            },
            effects: empty_effects(),
            feedback_event_id: 0,
            delivered: false,
        },
    );
    let packet: Vec<_> = [7, 8, 7, 8]
        .into_iter()
        .map(|order_id| {
            let mut row = rejection(0, 10, 12);
            row.order_id = order_id;
            row
        })
        .collect();
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet[..3]),
        Ok(())
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(order(&s).account_reports.len(), 1);
    assert!(order(&s).reports.is_empty());
}

#[test]
fn packet_clock_probe_reserves_all_nodes_not_one_report_at_a_time() {
    let packet = [rejection(0, 10, 12), rejection(0, 10, 12)];
    for events in [4, 5] {
        let mut s = session(8, events, 8);
        let cause = pop(&mut s);
        assert_eq!(
            preflight_packet_unchanged(&s, cause.event_id, &packet[..1]),
            Ok(())
        );
        let expected = if events == 4 {
            Err(FinancialErrorV1::InvalidInput(
                "generated order causal batch",
            ))
        } else {
            Ok(())
        };
        assert_eq!(
            preflight_packet_unchanged(&s, cause.event_id, &packet),
            expected
        );
    }
}

#[test]
fn packet_clock_probe_counts_same_timestamp_nodes_without_advancing_microsteps() {
    let mut s = session(32, 64, 1);
    let cause = pop(&mut s);
    let packet = vec![rejection(0, 10, 10); 16];
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet[..15]),
        Ok(())
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Err(FinancialErrorV1::InvalidInput(
            "generated order causal batch"
        ))
    );
}

#[test]
fn packet_feedback_uses_real_receipt_times_frontier_microstep_and_cause() {
    let mut s = session(8, 64, 1);
    let cause = pop(&mut s);
    let packet = [rejection(0, 10, 12), rejection(0, 10, 10)];
    let start = order(&s).next_event;
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Ok(())
    );
    for raw in packet {
        s.publish_order_report(cause.event_id, raw, empty_effects())
            .unwrap();
    }
    for (offset, received, microstep) in [(0, 12, 0), (1, 10, 1)] {
        let event = &s.economic[&(start + offset)];
        assert_eq!(event.received_at, received);
        assert_eq!(event.available_at, 10);
        assert_eq!(event.economic_at, 10);
        assert_eq!(event.microstep, microstep);
        assert_eq!(event.causes, vec![cause.event_id]);
        assert_eq!(event.source_id, (1 << 63) | (start + offset));
        assert_eq!(event.source_sequence, 0);
        assert_eq!(
            order(&s).reports[&(offset + 1)].feedback_event_id,
            start + offset
        );
    }
    assert_eq!(order(&s).next_event, start + 2);
    let node = s.clock.pop_next().unwrap().unwrap();
    assert_eq!(node.id, EventIdV1(start + 1));
    assert_eq!(node.actor, ActorV1::Client);
    assert_eq!(node.phase, ClockPhaseV1::Feedback);
    assert_eq!(
        node.at,
        ClockInstantV1 {
            ts: TimestampNs(10),
            microstep: 1
        }
    );
}

#[test]
fn packet_second_node_microstep_or_undispatched_cause_failure_is_atomic() {
    let mut s = session(8, 64, 0);
    let cause = pop(&mut s);
    let packet = [rejection(0, 10, 12), rejection(0, 10, 10)];
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet[..1]),
        Ok(())
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Err(FinancialErrorV1::InvalidInput(
            "generated order causal batch"
        ))
    );
    assert_eq!(
        preflight_packet_unchanged(&s, 2, &packet[..1]),
        Err(FinancialErrorV1::InvalidInput(
            "generated order causal batch"
        ))
    );
}

#[test]
fn packet_later_report_and_generation_overflow_fail_before_publication() {
    for generation_overflow in [false, true] {
        let mut s = session(8, 64, 8);
        let cause = pop(&mut s);
        let state = s.order_execution.as_mut().unwrap();
        if generation_overflow {
            state.generation = u64::MAX - 1;
        } else {
            state.next_report = u64::MAX - 1;
        }
        let packet = [rejection(0, 10, 12), rejection(0, 10, 12)];
        assert_eq!(
            preflight_packet_unchanged(&s, cause.event_id, &packet[..1]),
            Ok(())
        );
        assert_eq!(
            preflight_packet_unchanged(&s, cause.event_id, &packet),
            Err(FinancialErrorV1::Overflow)
        );
    }
}

#[test]
fn packet_generated_event_namespace_exhaustion_counts_each_new_report() {
    let mut s = session(8, 64, 8);
    let cause = pop(&mut s);
    s.order_execution.as_mut().unwrap().next_event = (1 << 58) - 2;
    let packet = [rejection(0, 10, 12), rejection(0, 10, 12)];
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet[..1]),
        Ok(())
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Err(FinancialErrorV1::Capacity)
    );
    s.order_execution.as_mut().unwrap().next_event = u64::MAX;
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet[..1]),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn packet_retries_of_earlier_staged_reports_are_exact_and_do_not_rewind_metadata() {
    let mut s = session(3, 6, 8);
    let cause = pop(&mut s);
    let first = report(0, OrderReportKindV1::Filled, 10, 12, 3);
    let mut retry = first.clone();
    retry.report_id = 1;
    retry.fill_delta_lots = -999;
    retry.execution_detail_watermark = Some(u64::MAX);
    let packet = [
        first,
        report(2, OrderReportKindV1::Filled, 10, 12, 10),
        retry,
        report(0, OrderReportKindV1::Canceled, 10, 12, 10),
    ];
    let normalized: Vec<_> = {
        let mut cursor = OrderReportCursorV1::new(order(&s), cause.event_id, None);
        packet
            .iter()
            .map(|row| cursor.prepare(row).unwrap())
            .collect()
    };
    assert_eq!(
        normalized
            .iter()
            .map(|(new, row)| (
                *new,
                row.report_id,
                row.fill_delta_lots,
                row.execution_detail_watermark
            ))
            .collect::<Vec<_>>(),
        vec![
            (true, 1, 3, Some(1)),
            (true, 2, 7, Some(2)),
            (false, 1, 3, Some(1)),
            (true, 3, 0, Some(2))
        ]
    );
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &packet),
        Ok(())
    );
    let start = order(&s).next_event;
    for row in packet.iter().cloned() {
        s.publish_order_report(cause.event_id, row, empty_effects())
            .unwrap();
    }
    assert_eq!(order(&s).reports.len(), 3);
    assert_eq!(order(&s).next_report, 4);
    assert_eq!(order(&s).generation, 3);
    assert_eq!(order(&s).next_event, start + 3);
    assert_eq!(
        order(&s)
            .order_report(3)
            .unwrap()
            .execution_detail_watermark,
        Some(2)
    );
    let mut conflict = packet[2].clone();
    conflict.fill_price_ticks = Some(11);
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &[conflict]),
        Err(FinancialErrorV1::DuplicateConflict)
    );
}

#[test]
fn committed_retry_stays_noop_at_capacity_and_saturated_cursors() {
    let mut s = session(1, 4, 8);
    let cause = pop(&mut s);
    let raw = report(1, OrderReportKindV1::Filled, 10, 12, 3);
    s.publish_order_report(cause.event_id, raw.clone(), empty_effects())
        .unwrap();
    let state = s.order_execution.as_mut().unwrap();
    state.next_report = u64::MAX;
    state.generation = u64::MAX;
    state.next_event = u64::MAX;
    assert_eq!(
        preflight_packet_unchanged(&s, cause.event_id, &[raw.clone(), raw.clone()]),
        Ok(())
    );
    assert_eq!(
        preflight_packet_unchanged(&s, 2, std::slice::from_ref(&raw)),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    s.publish_order_report(cause.event_id, raw, empty_effects())
        .unwrap();
    assert_eq!(order(&s).reports.len(), 1);
    assert_eq!(order(&s).generation, u64::MAX);
    assert_eq!(preflight_packet_unchanged(&s, 999, &[]), Ok(()));
}
