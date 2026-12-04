use super::*;

fn grant(
    queue: &mut QueueStateV1,
    book: &mut LiquidityStateV1,
    sequence: u64,
    id: u64,
    lots: i64,
    at: i64,
) -> Vec<(u64, i64)> {
    let event = print(sequence, id, lots);
    book.apply(&event, at).unwrap();
    let plan = queue.preview_trade(book, &event, at).unwrap();
    let result = plan.grants().iter().map(|g| (g.order_id, g.lots)).collect();
    queue.commit_trade(book, plan, || Ok(())).unwrap();
    result
}

#[test]
fn hand_external_first_own_fifo_one_global_print_budget() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 4, 5)).unwrap();
    queue.rest(rest(2, 4, 5)).unwrap();
    assert_eq!(grant(&mut queue, &mut book, 11, 10, 7, 101), vec![(1, 2)]);
    let views = queue.orders().unwrap();
    assert_eq!(
        (views[0].remaining_lots, views[0].external_ahead_lots),
        (2, 0)
    );
    assert_eq!(
        (views[1].own_ahead_lots, views[1].external_ahead_lots),
        (2, 0)
    );
    assert_eq!(
        grant(&mut queue, &mut book, 12, 11, 3, 102),
        vec![(1, 2), (2, 1)]
    );
    assert_eq!(queue.counters().external_lots_removed, 5);
    assert_eq!(queue.counters().lots_granted, 5); // 7+3 print lots = 5 external + 5 own.
    assert_eq!(ask(&book, 101), (10, 0, 10)); // Print is NOT a second source depth delta.
}

#[test]
fn new_order_lower_quote_and_unattributed_cancels_do_not_improve_ahead() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 4, 5)).unwrap();
    queue.rest(rest(2, 4, 1)).unwrap();
    let views = queue.orders().unwrap();
    assert_eq!(
        (views[0].external_ahead_lots, views[1].external_ahead_lots),
        (5, 5)
    );
    assert!(grant(&mut queue, &mut book, 11, 1, 4, 101).is_empty());
    assert_eq!(queue.orders().unwrap()[0].external_ahead_lots, 1);
}

#[test]
fn displayed_increment_does_not_jump_ahead_of_senior_own_order() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 2)).unwrap();
    queue.rest(rest(2, 2, 5)).unwrap();
    let views = queue.orders().unwrap();
    assert_eq!(
        (views[0].external_ahead_lots, views[1].external_ahead_lots),
        (2, 5)
    );
    assert_eq!(grant(&mut queue, &mut book, 11, 1, 5, 101), vec![(1, 2)]);
    assert_eq!(queue.orders().unwrap()[0].external_ahead_lots, 2);
}

#[test]
fn same_print_under_new_sequence_or_after_new_rest_cannot_refill() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 0)).unwrap();
    assert_eq!(grant(&mut queue, &mut book, 11, 123, 10, 101), vec![(1, 2)]);
    let mut later = rest(2, 8, 0);
    later.known_at = 102;
    queue.rest(later).unwrap();
    let repeated = print(12, 123, 10);
    assert_eq!(
        book.apply(&repeated, 102).unwrap(),
        LiquidityApplyV1::Duplicate
    );
    let plan = queue.preview_trade(&book, &repeated, 102).unwrap();
    assert!(plan.duplicate());
    assert!(plan.grants().is_empty());
    queue.commit_trade(&book, plan, || Ok(())).unwrap();
    assert_eq!(queue.orders().unwrap()[0].remaining_lots, 8);
    assert_eq!(queue.counters().trades, 1);
}

#[test]
fn amend_reduce_preserves_priority_increase_loses_and_cancel_is_effective_only() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 5, 0)).unwrap();
    queue.rest(rest(2, 5, 0)).unwrap();
    let priority = queue.orders().unwrap()[0].priority;
    assert!(!queue.amend(1, 101, 3, 0, 100).unwrap());
    assert_eq!(queue.orders().unwrap()[0].priority, priority);
    assert!(queue.amend(1, 101, 4, 0, 100).unwrap());
    assert_eq!(
        queue
            .orders()
            .unwrap()
            .iter()
            .map(|v| v.order_id)
            .collect::<Vec<_>>(),
        vec![2, 1]
    );
    // Pending cancellation is deliberately no mutation; a late fill remains possible.
    assert_eq!(grant(&mut queue, &mut book, 11, 1, 2, 101), vec![(2, 2)]);
    assert!(queue.cancel(2, 102).unwrap());
    assert!(!queue.cancel(2, 102).unwrap());
    assert_eq!(queue.orders().unwrap()[0].order_id, 1);
}

#[test]
fn gap_reset_reestimates_external_but_preserves_own_and_reset_retry_never_refills() {
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 3, 10)).unwrap();
    queue.rest(rest(2, 4, 10)).unwrap();
    let priorities = queue
        .orders()
        .unwrap()
        .iter()
        .map(|v| v.priority)
        .collect::<Vec<_>>();
    queue.invalidate(7, 101).unwrap();
    assert!(queue.orders().unwrap().iter().all(|v| !v.valid));
    let before = queue.clone();
    assert!(queue.reset_symbol(7, 1, &[level(-1, 101, 2)], 102).is_err());
    assert!(queue.reset_symbol(7, 2, &[], 102).is_err());
    assert_eq!(queue, before);
    queue.reset_symbol(7, 2, &[level(-1, 101, 2)], 102).unwrap();
    let views = queue.orders().unwrap();
    assert_eq!(
        views.iter().map(|v| v.priority).collect::<Vec<_>>(),
        priorities
    );
    assert!(
        views
            .iter()
            .all(|v| v.external_ahead_lots == 2 && v.epoch == 2 && v.valid)
    );
    let before_retry = queue.clone();
    queue.reset_symbol(7, 2, &[level(-1, 101, 2)], 102).unwrap();
    assert_eq!(queue, before_retry);
}

#[test]
fn trade_wrong_direction_wrong_price_stale_frontier_and_future_order_are_not_grants() {
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 5, 0)).unwrap();
    let mut book = seeded();
    let opposite = event(
        11,
        LiquidityEventKindV1::Trade {
            trade_id: 1,
            aggressor_side: -1,
            price_ticks: 101,
            lots: 5,
        },
        vec![],
    );
    book.apply(&opposite, 101).unwrap();
    let plan = queue.preview_trade(&book, &opposite, 101).unwrap();
    assert!(plan.grants().is_empty());
    queue.commit_trade(&book, plan, || Ok(())).unwrap();
    let other_price = event(
        12,
        LiquidityEventKindV1::Trade {
            trade_id: 2,
            aggressor_side: 1,
            price_ticks: 102,
            lots: 5,
        },
        vec![],
    );
    book.apply(&other_price, 102).unwrap();
    assert!(queue.preview_trade(&book, &opposite, 101).is_err());
    assert!(
        queue
            .preview_trade(&book, &other_price, 102)
            .unwrap()
            .grants()
            .is_empty()
    );
    let mut future = rest(2, 5, 0);
    future.known_at = 200;
    queue.rest(future).unwrap();
    assert!(queue.preview_trade(&book, &other_price, 102).is_err());
}

#[test]
fn queue_invalid_quantities_overflow_and_retrograde_are_atomic() {
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, i64::MAX, 0)).unwrap();
    let before = queue.clone();
    assert_eq!(queue.rest(rest(2, 1, 0)), Err(FinancialErrorV1::Overflow));
    assert_eq!(queue, before);
    assert!(queue.amend(1, 101, 0, 0, 100).is_err());
    assert!(queue.cancel(1, 99).is_err());
    assert_eq!(queue, before);
}
