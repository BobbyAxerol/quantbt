//! Literal owner/clock/financial controls. Authored NOT_RUN; no source-lane execution.
use super::*;
#[path = "test_support.rs"]
mod support;
use support::*;

#[test]
fn current_five_not_received_two_is_latched_in_observation_before_any_wake() {
    let mut s = session_with_risk(
        2,
        vec![
            opportunity(3, 5, 1, 3),
            event(
                4,
                5,
                OrderActionV1::Submit(place(30, 1, 3, OrderTimeInForceV1::Ioc)),
            ),
            opportunity(9, 10, -1, 5),
            observation(10, 10, 100),
        ],
    );
    s.advance_through(9).unwrap();
    assert_eq!(position(&s), 5);
    assert_eq!(
        s.order_execution.as_ref().unwrap().received.positions[&(A, I)],
        2
    );
    s.clock.seal_through(TimestampNs(10)).unwrap();
    loop {
        let node = s.clock.pop_next().unwrap().expect("observation node");
        let done = node.id.0 == 10;
        s.dispatch_node(&node).unwrap();
        if done {
            break;
        }
    }
    let latched = output(&s, 10).close_all.remove(0);
    assert_eq!(latched.status, CloseAllStatusV1::Triggered);
    assert_eq!(
        (latched.position_snapshot_lots, latched.latched_lots),
        (Some(5), Some(5))
    );
    assert_eq!(latched.child_order_id, None);
    assert_eq!(output(&s, 10).commands.len(), 1);
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(position(&s), 0);
    assert_eq!(out.close_all[0].status, CloseAllStatusV1::Filled);
    assert_eq!(out.close_all[0].filled_lots, 5);
    assert_eq!(out.original_fill_count, 2);
    assert_eq!(s.account().state().balances[&(A, C)].available, 99992);
}

#[test]
fn immediate_no_liquidity_has_no_working_demand_fill_or_fee_and_keeps_full_remainder() {
    let mut s = session(5, vec![observation(10, 10, 100)]);
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    let task = &out.close_all[0];
    assert_eq!(task.status, CloseAllStatusV1::Canceled);
    assert_eq!(task.reason, Some("NO_IMMEDIATE_LIQUIDITY"));
    assert_eq!(
        (
            task.filled_lots,
            task.working_lots,
            task.terminal_unfilled_lots
        ),
        (0, 0, 5)
    );
    assert_eq!(out.orders[0].quantities.working, 0);
    assert_eq!(out.commands.len(), 1);
    assert_eq!(out.original_fill_count, 0);
    assert_eq!(task.cancel_command_id, None);
    assert_eq!(position(&s), 5);
    assert_eq!(s.account().state().balances[&(A, C)].available, 100000);
    assert!(s.account().state().reservations.is_empty());
}

#[test]
fn immediate_zero_capacity_is_terminal_without_future_retry() {
    let mut s = session(
        5,
        vec![
            opportunity(9, 10, -1, 0),
            observation(10, 10, 100),
            opportunity(11, 20, -1, 10),
            observation(12, 20, 90),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.close_all[0].status, CloseAllStatusV1::Canceled);
    assert_eq!(out.close_all[0].reason, Some("NO_TRADABLE_REMAINDER"));
    assert_eq!(
        (
            out.close_all[0].filled_lots,
            out.close_all[0].working_lots,
            out.close_all[0].terminal_unfilled_lots
        ),
        (0, 0, 5)
    );
    assert_eq!(out.orders.len(), 1);
    assert_eq!(out.original_fill_count, 0);
    assert_eq!(position(&s), 5);
    assert_eq!(s.account().state().balances[&(A, C)].available, 100000);
}

#[test]
fn pretrigger_reduction_changes_native_snapshot_not_original_inventory() {
    let mut s = session(
        5,
        vec![
            opportunity(3, 5, -1, 2),
            event(
                4,
                5,
                OrderActionV1::Submit(place(30, -1, 2, OrderTimeInForceV1::Ioc)),
            ),
            opportunity(9, 10, -1, 3),
            observation(10, 10, 100),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.close_all[0].position_snapshot_lots, Some(3));
    assert_eq!(
        (out.close_all[0].latched_lots, out.close_all[0].filled_lots),
        (Some(3), 3)
    );
    assert_eq!(position(&s), 0);
    assert_eq!(s.account().state().balances[&(A, C)].available, 99995);
}

#[test]
fn partial_ioc_retains_remainder_and_later_addition_does_not_enlarge_or_retry_child() {
    let mut s = session_with_risk(
        5,
        vec![
            opportunity(9, 10, -1, 2),
            observation(10, 10, 100),
            opportunity(11, 20, 1, 3),
            event(
                12,
                20,
                OrderActionV1::Submit(place(40, 1, 3, OrderTimeInForceV1::Ioc)),
            ),
            observation(13, 25, 90),
            opportunity(14, 25, -1, 10),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    let task = &out.close_all[0];
    assert_eq!(
        (
            task.latched_lots,
            task.filled_lots,
            task.terminal_unfilled_lots
        ),
        (Some(5), 2, 3)
    );
    assert_eq!(task.status, CloseAllStatusV1::Canceled);
    assert_eq!(task.working_lots, 0);
    assert_eq!(position(&s), 6);
    assert_eq!(out.commands.len(), 2);
    assert_eq!(out.original_fill_count, 2);
    assert_eq!(s.account().state().balances[&(A, C)].available, 99995);
}

#[test]
fn flat_and_wrong_side_have_explicit_no_opposite_position_without_child_or_money() {
    for lots in [0, -5] {
        let mut s = session(
            lots,
            vec![opportunity(9, 10, -1, 5), observation(10, 10, 100)],
        );
        s.advance_through(100).unwrap();
        let out = output(&s, 100);
        assert_eq!(
            out.close_all[0].status,
            CloseAllStatusV1::NoOppositePosition
        );
        assert_eq!(out.close_all[0].reason, Some("NO_OPPOSITE_POSITION"));
        assert_eq!(out.close_all[0].child_order_id, None);
        assert!(out.orders.is_empty() && out.commands.is_empty());
        assert_eq!(out.original_fill_count, 0);
        assert_eq!(position(&s), lots);
        assert_eq!(s.account().state().balances[&(A, C)].available, 100000);
    }
}

#[test]
fn prearm_is_not_replayed_and_observation_at_deadline_cannot_trigger() {
    let mut s = session(
        5,
        vec![
            observation(8, 9, 90),
            observation(9, 15, 110),
            observation(10, 30, 90),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.close_all[0].status, CloseAllStatusV1::Expired);
    assert_eq!(out.close_all[0].reason, Some("DEADLINE_BEFORE_TRIGGER"));
    assert_eq!(out.close_all[0].trigger, None);
    assert!(out.orders.is_empty());
}

#[test]
fn duplicate_observation_is_not_a_second_close_or_fee() {
    let seen = observation(10, 10, 100);
    let mut s = session(
        5,
        vec![
            opportunity(9, 10, -1, 10),
            seen.clone(),
            seen,
            observation(11, 11, 90),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.orders.len(), 1);
    assert_eq!(out.commands.len(), 1);
    assert_eq!(out.close_all[0].filled_lots, 5);
    assert_eq!(s.account().state().balances[&(A, C)].available, 99995);
}

#[test]
fn pending_working_and_cancel_pending_exit_reject_trigger_without_auto_cancel() {
    for submit_latency in [0, 20] {
        let mut b = bundle(vec![
            event(
                3,
                5,
                OrderActionV1::Submit(place(30, -1, 2, OrderTimeInForceV1::Gtc)),
            ),
            observation(10, 10, 100),
        ]);
        if submit_latency > 0 {
            for e in &mut b.events {
                match &mut e.action {
                    CarryActionV1::Order(OrderActionV1::Configure { profile, .. }) => {
                        profile.submit_latency_ns = submit_latency
                    }
                    CarryActionV1::Order(OrderActionV1::ConfigureCloseAll(specs)) => {
                        specs[0].submit_at = 2
                    }
                    CarryActionV1::Order(OrderActionV1::AlgorithmObservation { .. }) => {
                        e.economic_at = 22;
                        e.available_at = 22;
                        e.received_at = 22;
                    }
                    _ => (),
                }
            }
        }
        let mut s =
            CarrySessionV1::new(request(5, FinancialRetentionV1::Audit), b.clone()).unwrap();
        s.advance_through(100).unwrap();
        let out = output(&s, 100);
        assert_eq!(
            out.close_all[0].reason,
            Some("COMPETING_REDUCING_COMMITMENT")
        );
        assert_eq!(out.close_all[0].child_order_id, None);
        assert_eq!(out.commands.len(), 1);
        assert_eq!(position(&s), 5);
        b.events.push(event(
            11,
            9,
            OrderActionV1::Submit(OrderCommandV1 {
                command_id: 31,
                kind: OrderCommandKindV1::Cancel { order_id: 30 },
            }),
        ));
        if submit_latency == 0 {
            let mut s = CarrySessionV1::new(request(5, FinancialRetentionV1::Audit), b).unwrap();
            s.advance_through(10).unwrap();
            assert_eq!(
                output(&s, 10).close_all[0].reason,
                Some("COMPETING_REDUCING_COMMITMENT")
            );
            assert_eq!(output(&s, 10).commands.len(), 2);
        }
    }
}

#[test]
fn new_reducing_place_and_amend_are_guarded_while_additions_remain_allowed() {
    let mut s = session(
        5,
        vec![
            opportunity(3, 5, -1, 2),
            event(
                4,
                5,
                OrderActionV1::Submit(place(30, -1, 2, OrderTimeInForceV1::Ioc)),
            ),
            observation(10, 10, 100),
        ],
    );
    s.advance_through(9).unwrap();
    // Inspect the exact transition boundary before the IOC arrival consumes it.
    s.clock.seal_through(TimestampNs(10)).unwrap();
    loop {
        let n = s.clock.pop_next().unwrap().unwrap();
        let done = n.id.0 == 10;
        s.dispatch_node(&n).unwrap();
        if done {
            break;
        }
    }
    let order = s.order_execution.as_ref().unwrap();
    assert_eq!(
        order
            .close_all_command_guard(&place(40, -1, 1, OrderTimeInForceV1::Ioc))
            .unwrap(),
        Some("CLOSE_ALL_COMPETING_REDUCING_COMMITMENT")
    );
    assert_eq!(
        order
            .close_all_command_guard(&place(41, 1, 3, OrderTimeInForceV1::Ioc))
            .unwrap(),
        None
    );
    assert_eq!(
        order
            .close_all_command_guard(&OrderCommandV1 {
                command_id: 42,
                kind: OrderCommandKindV1::Amend {
                    order_id: 30,
                    revision_id: 2,
                    total: OrderDemandV1::Lots(3),
                    price_ticks: None
                }
            })
            .unwrap(),
        Some("CLOSE_ALL_COMPETING_REDUCING_COMMITMENT")
    );
    let mut external = place(700, -1, 1, OrderTimeInForceV1::Ioc);
    external.command_id = 500;
    assert!(s.guard_close_all_external_commands(&[external]).is_err());
    let mut external = place(50, 1, 3, OrderTimeInForceV1::Ioc);
    external.command_id = 7001;
    assert!(s.guard_close_all_external_commands(&[external]).is_err());
}

#[test]
fn same_timestamp_new_reducing_placement_is_rejected_without_borrowing_mandate() {
    let mut s = session(
        5,
        vec![
            opportunity(9, 10, -1, 10),
            observation(10, 10, 100),
            event(
                11,
                10,
                OrderActionV1::Submit(place(40, -1, 5, OrderTimeInForceV1::Ioc)),
            ),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.close_all[0].filled_lots, 5);
    assert_eq!(out.orders.len(), 1);
    assert_eq!(out.rejected_count, 1);
    assert_eq!(
        out.commands
            .iter()
            .find(|c| c.command.command_id == 40)
            .unwrap()
            .early_rejection,
        Some("CLOSE_ALL_COMPETING_REDUCING_COMMITMENT")
    );
    assert_eq!(position(&s), 0);
    assert_eq!(s.account().state().balances[&(A, C)].available, 99995);
}

#[test]
fn same_timestamp_addition_after_trigger_does_not_enlarge_latched_child() {
    let mut s = session_with_risk(
        5,
        vec![
            opportunity(8, 10, 1, 3),
            opportunity(9, 10, -1, 10),
            observation(10, 10, 100),
            event(
                11,
                10,
                OrderActionV1::Submit(place(40, 1, 3, OrderTimeInForceV1::Ioc)),
            ),
        ],
    );
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.close_all[0].latched_lots, Some(5));
    assert_eq!(out.close_all[0].filled_lots, 5);
    assert_eq!(position(&s), 3);
    assert_eq!(out.orders.len(), 2);
    assert_eq!(s.account().state().balances[&(A, C)].available, 99992);
}

#[test]
fn child_admission_does_not_relax_minimum_or_clip_latched_target() {
    let mut b = bundle(vec![opportunity(9, 10, -1, 10), observation(10, 10, 100)]);
    for event in &mut b.events {
        if let CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) =
            &mut event.action
        {
            instruments[0].minimum_lots = 6;
        }
    }
    let mut s = CarrySessionV1::new(request(5, FinancialRetentionV1::Audit), b).unwrap();
    s.advance_through(100).unwrap();
    let out = output(&s, 100);
    assert_eq!(out.close_all[0].status, CloseAllStatusV1::Rejected);
    assert_eq!(out.close_all[0].reason, Some("QUANTITY_MINIMUM"));
    assert_eq!(out.close_all[0].latched_lots, Some(5));
    assert_eq!(
        (
            out.close_all[0].filled_lots,
            out.close_all[0].terminal_unfilled_lots
        ),
        (0, 5)
    );
    assert_eq!(position(&s), 5);
    assert_eq!(s.account().state().balances[&(A, C)].available, 100000);
}

#[test]
fn child_clock_capacity_failure_publishes_no_partial_child_command_or_financial_fact() {
    let mut b = bundle(vec![observation(10, 10, 100)]);
    b.maximum_events = 7;
    let mut s = CarrySessionV1::new(request(5, FinancialRetentionV1::Audit), b).unwrap();
    s.advance_through(9).unwrap();
    let before = s.account().state().clone();
    let count = s.account().operation_count();
    assert!(s.advance_through(10).is_err());
    let out = output(&s, 10);
    assert!(out.orders.is_empty() && out.commands.is_empty());
    assert_eq!(out.close_all[0].child_order_id, None);
    assert_eq!(s.account().state(), &before);
    assert_eq!(s.account().operation_count(), count);
}

#[test]
fn score_compact_and_audit_keep_identical_required_state_and_financial_results() {
    let mut results = Vec::new();
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut s = CarrySessionV1::new(
            request(5, retention),
            bundle(vec![opportunity(9, 10, -1, 2), observation(10, 10, 100)]),
        )
        .unwrap();
        s.advance_through(100).unwrap();
        let out = output(&s, 100);
        results.push((
            out.close_all,
            s.account().state().clone(),
            out.original_fill_count,
        ));
    }
    assert_eq!(results[0], results[1]);
    assert_eq!(results[1], results[2]);
}

#[path = "ingress_tests.rs"]
mod ingress_tests;
