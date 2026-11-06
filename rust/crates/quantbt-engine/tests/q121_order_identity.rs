#[path = "q121_order_session/mod.rs"]
mod fixtures;
use fixtures::*;
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

fn input(retry_at: i64) -> CarryBundleV1 {
    let mut retry = opportunity(5, retry_at, 3);
    if let CarryActionV1::Order(OrderActionV1::Opportunity(ref mut value)) = retry.action {
        value.liquidity_id = 3;
    }
    CarryBundleV1 {
        version: 1,
        maximum_events: 128,
        max_events_per_timestamp: 32,
        max_microstep: 32,
        events: vec![
            event(
                1,
                0,
                OrderActionV1::Configure {
                    profile: profile(),
                    instruments: vec![binding()],
                    risk: None,
                },
            ),
            event(
                2,
                1,
                OrderActionV1::Submit(place(10, 10, OrderTimeInForceV1::Gtc)),
            ),
            opportunity(3, 10, 3),
            opportunity(4, 12, 1),
            retry,
        ],
    }
}

#[test]
fn replaced_old_liquidity_identity_with_changed_clock_rejects_before_account_creation() {
    assert!(matches!(
        CarrySessionV1::new(request(100000, FinancialRetentionV1::Audit), input(14)),
        Err(FinancialErrorV1::InvalidInput(
            "conflicting liquidity source identity"
        ))
    ));
}

#[test]
fn exact_liquidity_retry_keeps_original_budget_and_original_fill_count() {
    let mut session =
        CarrySessionV1::new(request(100000, FinancialRetentionV1::Audit), input(10)).unwrap();
    session.advance_through(30).unwrap();
    assert_eq!(
        session.account().state().balances[&(A, BASE)].available,
        400
    );
    assert_eq!(
        session
            .finish_report_checked()
            .unwrap()
            .order_execution
            .unwrap()
            .original_fill_count,
        2
    );
}

#[test]
fn exact_retry_at_a_late_microstep_does_not_restore_superseded_liquidity() {
    let mut bundle = input(10);
    for row in &mut bundle.events {
        if row.event_id == 4 {
            row.economic_at = 10;
            row.available_at = 10;
            row.received_at = 10;
            row.microstep = 3;
        } else if row.event_id == 5 {
            row.microstep = 5;
        }
    }
    let mut session =
        CarrySessionV1::new(request(100000, FinancialRetentionV1::Audit), bundle).unwrap();
    session.advance_through(30).unwrap();
    assert_eq!(
        session.account().state().balances[&(A, BASE)].available,
        400
    );
    assert_eq!(
        session
            .finish_report_checked()
            .unwrap()
            .order_execution
            .unwrap()
            .original_fill_count,
        2
    );
}

#[test]
fn repeated_outer_event_id_does_not_mark_original_opportunity_as_a_retry() {
    let mut bundle = input(10);
    bundle.events.push(bundle.events[2].clone());
    let mut session =
        CarrySessionV1::new(request(100000, FinancialRetentionV1::Audit), bundle).unwrap();
    session.advance_through(30).unwrap();
    assert_eq!(
        session.account().state().balances[&(A, BASE)].available,
        400
    );
}

#[test]
fn delayed_available_opportunity_creates_a_match_at_execution_frontier() {
    let mut delayed = opportunity(4, 10, 3);
    delayed.available_at = 12;
    delayed.received_at = 12;
    let mut session = session(
        vec![
            event(
                2,
                11,
                OrderActionV1::Submit(place(10, 10, OrderTimeInForceV1::Gtc)),
            ),
            delayed,
        ],
        FinancialRetentionV1::Audit,
    );
    session.advance_through(30).unwrap();
    let fill = reports(&session)
        .into_iter()
        .find(|row| row.kind == OrderReportKindV1::Filled)
        .unwrap();
    assert_eq!(
        (fill.economic_at, fill.available_at, fill.received_at),
        (12, 12, 14)
    );
    assert_eq!(
        session.account().state().balances[&(A, BASE)].available,
        300
    );
}
