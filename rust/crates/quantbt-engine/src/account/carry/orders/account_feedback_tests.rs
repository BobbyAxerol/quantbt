use super::*;

fn income(id: u64, count: i64) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 1,
        economic_at: 10,
        available_at: 10,
        definition_revision: 0,
        revision: 0,
        kind: FinancialOperationKindV1::SettledCashflow {
            account: ACCOUNT,
            amount: ResourceAmountV1 {
                currency: QUOTE,
                count,
            },
            channel: SettledCashflowChannelV1::Income,
        },
        fees: vec![],
        reservation: None,
    }
}

#[test]
fn direct_cash_commits_once_and_is_unknown_until_modeled_receive_time() {
    let mut s = session(8, 64, 8);
    pop(&mut s);
    s.commit_account_effects(1, 10, 10, None, &[income(5, 10)])
        .unwrap();
    assert_eq!(
        s.account.state().balances[&(ACCOUNT, QUOTE)].available,
        1010
    );
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 1000);
    let id = 1 << 63;
    let premature = s.economic[&order(&s).account_reports[&id].feedback_event_id].clone();
    assert!(s.receive_account_report(id, &premature).is_err());
    assert_eq!(order(&s).received.delivered_count(), 0);
    let receipt = pop(&mut s);
    assert_eq!(receipt.received_at, 12);
    s.receive_account_report(id, &receipt).unwrap();
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 1010);
    let snapshot = order(&s).account_reports[&id].report.clone();
    assert_eq!(snapshot.source_event_id, 1);
    assert_eq!(snapshot.operation_ids, vec![5]);
    assert_eq!(
        (
            snapshot.economic_at,
            snapshot.available_at,
            snapshot.received_at
        ),
        (10, 10, 12)
    );
    s.receive_account_report(id, &receipt).unwrap();
    assert_eq!(order(&s).received.delivered_count(), 1);
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 1010);
}

#[test]
fn carry_receive_clock_is_not_replaced_by_profile_latency() {
    let mut s = session(8, 64, 8);
    pop(&mut s);
    s.commit_account_effects(1, 10, 10, Some(18), &[income(5, -10)])
        .unwrap();
    assert_eq!(s.account.state().balances[&(ACCOUNT, QUOTE)].available, 990);
    let receipt = pop(&mut s);
    assert_eq!(receipt.received_at, 18);
    s.receive_account_report(1 << 63, &receipt).unwrap();
    assert_eq!(order(&s).received.balances[&(ACCOUNT, QUOTE)][0], 990);
}

#[test]
fn account_and_order_reports_share_one_bounded_projection_capacity() {
    let mut s = session(1, 64, 8);
    let cause = pop(&mut s);
    s.publish_order_report(cause.event_id, rejection(1, 10, 12), empty_effects())
        .unwrap();
    s.commit_account_effects(1, 10, 10, None, &[income(5, 10)])
        .unwrap();
    let before = s.account.state().clone();
    let clock = s.clock.clone();
    assert_eq!(
        s.commit_account_effects(1, 10, 10, None, &[income(6, 20)]),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(s.account.state(), &before);
    assert_eq!(s.clock, clock);
    let mut next = rejection(2, 10, 12);
    next.order_id = 8;
    assert_eq!(
        s.preflight_order_report(cause.event_id, &next),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn generated_clock_failure_cannot_commit_unpublishable_cash() {
    let mut s = session(8, 3, 8);
    pop(&mut s);
    let before = s.account.state().clone();
    let clock = s.clock.clone();
    assert!(
        s.commit_account_effects(1, 10, 10, None, &[income(5, 10)])
            .is_err()
    );
    assert_eq!(s.account.state(), &before);
    assert_eq!(s.account.operation_count(), 0);
    assert_eq!(s.clock, clock);
    assert!(order(&s).account_reports.is_empty());
}

#[test]
fn receipt_content_conflict_is_atomic_and_duplicate_finance_has_no_second_receipt() {
    let mut s = session(8, 64, 8);
    pop(&mut s);
    s.commit_account_effects(1, 10, 10, None, &[income(5, 10)])
        .unwrap();
    s.commit_account_effects(1, 10, 10, None, &[income(5, 10)])
        .unwrap();
    assert_eq!(order(&s).account_reports.len(), 1);
    assert_eq!(
        s.account.state().balances[&(ACCOUNT, QUOTE)].available,
        1010
    );
    let receipt = pop(&mut s);
    let before = order(&s).received.clone();
    let mut changed = receipt.clone();
    changed.economic_at = 9;
    assert_eq!(
        s.receive_account_report(1 << 63, &changed),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(order(&s).received, before);
    s.receive_account_report(1 << 63, &receipt).unwrap();
    assert!(order(&s).received_reports_snapshot().is_empty());
    assert_eq!(order(&s).received_account_report_ids.len(), 1);
}
