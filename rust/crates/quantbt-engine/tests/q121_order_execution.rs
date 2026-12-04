#[path = "q121_order_session/mod.rs"]
mod fixtures;
use fixtures::*;
use quantbt_engine::{account::native_currency::*, orders::execution_v1::*};

#[test]
fn two_orders_share_three_lots_and_cancel_releases_only_remaining_demand() {
    let mut s = session(
        vec![
            event(
                2,
                1,
                OrderActionV1::Submit(place(10, 2, OrderTimeInForceV1::Gtc)),
            ),
            event(
                3,
                2,
                OrderActionV1::Submit(place(11, 2, OrderTimeInForceV1::Gtc)),
            ),
            opportunity(4, 10, 3),
            event(
                5,
                20,
                OrderActionV1::Submit(OrderCommandV1 {
                    command_id: 20,
                    kind: OrderCommandKindV1::Cancel { order_id: 11 },
                }),
            ),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(10).unwrap();
    assert_eq!(s.account().state().balances[&(A, BASE)].available, 300);
    assert_eq!(s.account().state().balances[&(A, QUOTE)].reserved, 1000);
    s.advance_through(23).unwrap();
    assert_eq!(s.account().state().balances[&(A, QUOTE)].reserved, 1000);
    s.advance_through(30).unwrap();
    assert!(s.account().state().reservations.is_empty());
    assert_eq!(s.account().state().balances[&(A, QUOTE)].available, 97000);
    let records = reports(&s);
    let fills: Vec<_> = records
        .iter()
        .filter(|r| r.kind == OrderReportKindV1::Filled)
        .collect();
    assert_eq!(
        fills.iter().map(|r| r.fill_delta_lots).collect::<Vec<_>>(),
        vec![2, 1]
    );
    let cancel = records
        .iter()
        .find(|r| r.command_id == 20 && r.kind == OrderReportKindV1::Canceled)
        .unwrap();
    assert_eq!(
        (cancel.filled_count, cancel.terminal_unfilled_count),
        (1, 1)
    );
    assert_eq!((cancel.economic_at, cancel.received_at), (24, 26));
}

#[test]
fn failed_fok_does_not_consume_liquidity_needed_by_independent_fok() {
    let mut s = session(
        vec![
            opportunity(3, 10, 3),
            event(
                4,
                11,
                OrderActionV1::Submit(place(10, 4, OrderTimeInForceV1::Fok)),
            ),
            event(
                5,
                12,
                OrderActionV1::Submit(place(11, 3, OrderTimeInForceV1::Fok)),
            ),
        ],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(30).unwrap();
    assert_eq!(s.account().state().balances[&(A, BASE)].available, 300);
    let records = reports(&s);
    assert_eq!(
        records
            .iter()
            .filter(|r| r.kind == OrderReportKindV1::Filled && r.order_id == 11)
            .count(),
        1
    );
    assert_eq!(
        records
            .iter()
            .filter(|r| r.kind == OrderReportKindV1::Filled && r.order_id == 10)
            .count(),
        0
    );
    assert_eq!(
        records
            .iter()
            .filter(|r| r.reason == Some("FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"))
            .count(),
        1
    );
    assert!(s.account().state().reservations.is_empty());
}

#[test]
fn callback_fill_is_unknown_until_receipt_and_dirty_strategy_cannot_retry() {
    let mut s = session(
        vec![
            event(2, 1, OrderActionV1::Decision { decision_id: 2 }),
            opportunity(3, 10, 3),
            event(4, 11, OrderActionV1::Decision { decision_id: 4 }),
        ],
        FinancialRetentionV1::Score,
    );
    s.enable_order_callbacks().unwrap();
    let initial = s.advance_to_order_decision(30).unwrap().unwrap();
    assert!(initial.received_reports.is_empty());
    s.submit_order_commands(&[place(10, 10, OrderTimeInForceV1::Gtc)])
        .unwrap();
    let accepted = s.advance_to_order_decision(30).unwrap().unwrap();
    assert_eq!(accepted.received_at, 3);
    assert!(
        accepted
            .received_reports
            .iter()
            .all(|r| r.kind != OrderReportKindV1::Filled)
    );
    s.submit_order_commands(&[]).unwrap();
    let before = s.advance_to_order_decision(30).unwrap().unwrap();
    assert_eq!(before.received_at, 11);
    assert_eq!(s.account().state().balances[&(A, BASE)].available, 300);
    assert!(
        before
            .known_balances
            .iter()
            .all(|(_, currency, counts)| *currency != BASE || counts[0] == 0)
    );
    s.submit_order_commands(&[]).unwrap();
    let fill = s.advance_to_order_decision(30).unwrap().unwrap();
    assert_eq!(fill.received_at, 12);
    assert_eq!(
        fill.known_balances
            .iter()
            .find(|(_, currency, _)| *currency == BASE)
            .unwrap()
            .2[0],
        300
    );
    s.fail_order_callback().unwrap();
    assert!(
        s.submit_order_commands(&[place(20, 1, OrderTimeInForceV1::Gtc)])
            .is_err()
    );
    assert!(s.advance_to_order_decision(30).is_err());
    assert_eq!(s.account().state().balances[&(A, BASE)].available, 300);
    assert!(s.account().postings().is_empty());
}
