use super::*;

#[test]
fn same_time_two_qualified_prints_survive_later_valid_source_updates() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 5)).unwrap();
    queue.rest(rest(2, 3, 5)).unwrap();
    let first = print(11, 50, 7);
    book.apply(&first, 101).unwrap();
    let before = queue.clone();
    let a = queue.qualify_trade(&book, &first, 101).unwrap();
    assert_eq!(queue, before); // Qualification is not consumption or admission.
    let second = print(12, 51, 2);
    book.apply(&second, 101).unwrap();
    let b = queue.qualify_trade(&book, &second, 101).unwrap();
    book.apply(
        &event(13, LiquidityEventKindV1::Absolute, vec![level(-1, 101, 10)]),
        101,
    )
    .unwrap();
    assert!(queue.begin_trade(&book, &first, 101).is_err());
    let cursor = queue.begin_qualified_trade(&book, &a, 101).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (step.grant().unwrap().order_id, step.grant().unwrap().lots),
        (1, 2)
    );
    queue.commit_step(&book, step, || Ok(())).unwrap();
    let cursor = queue.begin_qualified_trade(&book, &b, 101).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (step.grant().unwrap().order_id, step.grant().unwrap().lots),
        (2, 2)
    );
    queue.commit_step(&book, step, || Ok(())).unwrap();
    assert_eq!(queue.orders().unwrap()[0].remaining_lots, 1);
    assert_eq!(
        (
            queue.counters().trades,
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (2, 5, 4)
    );
    assert!(
        queue
            .begin_qualified_trade(&book, &a, 101)
            .unwrap()
            .is_closed()
    );
}

#[test]
fn qualified_cursor_repreview_survives_same_time_update_between_committed_steps() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 5)).unwrap();
    queue.rest(rest(2, 3, 5)).unwrap();
    let source = print(11, 50, 9);
    book.apply(&source, 101).unwrap();
    let token = queue.qualify_trade(&book, &source, 101).unwrap();
    let cursor = queue.begin_qualified_trade(&book, &token, 101).unwrap();
    let first = queue.preview_step(&book, &cursor).unwrap();
    queue.commit_step(&book, first, || Ok(())).unwrap();
    let cursor = queue.trade_cursor().unwrap().clone();
    assert_eq!(cursor.remaining_lots(), 2);
    book.apply(
        &event(12, LiquidityEventKindV1::Absolute, vec![level(-1, 101, 11)]),
        101,
    )
    .unwrap();
    let second = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (
            second.grant().unwrap().order_id,
            second.grant().unwrap().lots
        ),
        (2, 2)
    );
    queue.commit_step(&book, second, || Ok(())).unwrap();
    assert_eq!(
        (
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (5, 4)
    );
}

#[test]
fn cancel_before_deferred_execution_and_rejection_use_execution_not_source_clock() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 5)).unwrap();
    queue.rest(rest(2, 3, 5)).unwrap();
    let source = print(11, 50, 9);
    book.apply(&source, 101).unwrap();
    let token = queue.qualify_trade(&book, &source, 101).unwrap();
    queue.cancel(1, 102).unwrap();
    let cursor = queue.begin_qualified_trade(&book, &token, 102).unwrap();
    assert_eq!((cursor.source_known_at(), cursor.known_at()), (101, 102));
    let before = queue.clone();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (step.grant().unwrap().order_id, step.grant().unwrap().lots),
        (2, 3)
    );
    assert_eq!(
        queue.commit_step(&book, step, || Err::<(), _>(
            FinancialErrorV1::InjectedPrecommit
        )),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(queue, before);
    assert!(queue.cancel(2, 101).is_err());
    queue.cancel(2, 102).unwrap();
    let terminal = queue.preview_step(&book, &cursor).unwrap();
    assert!(terminal.grant().is_none());
    assert!(terminal.cursor().is_closed());
    queue.commit_step(&book, terminal, || Ok(())).unwrap();
    assert_eq!(
        (
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (0, 0)
    );
}

#[test]
fn same_time_new_own_order_is_excluded_and_cannot_reuse_terminal_residual() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 0)).unwrap();
    let source = print(11, 50, 10);
    book.apply(&source, 101).unwrap();
    let token = queue.qualify_trade(&book, &source, 101).unwrap();
    let mut late = rest(2, 5, 0);
    late.known_at = 101;
    queue.rest(late).unwrap();
    let cursor = queue.begin_qualified_trade(&book, &token, 101).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (step.grant().unwrap().order_id, step.grant().unwrap().lots),
        (1, 2)
    );
    assert!(step.cursor().is_closed()); // Eight residual lots cannot reach the late order.
    queue.commit_step(&book, step, || Ok(())).unwrap();
    assert_eq!(queue.orders().unwrap()[0].remaining_lots, 5);
    let before = queue.clone();
    assert!(
        queue
            .begin_qualified_trade(&book, &token, 102)
            .unwrap()
            .is_closed()
    );
    assert_eq!(queue, before);
}

#[test]
fn only_late_orders_do_not_receive_old_print_external_progress() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    let source = print(11, 50, 10);
    book.apply(&source, 101).unwrap();
    let token = queue.qualify_trade(&book, &source, 101).unwrap();
    let mut late = rest(1, 5, 5);
    late.known_at = 101;
    queue.rest(late).unwrap();
    let cursor = queue.begin_qualified_trade(&book, &token, 101).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert!(step.grant().is_none());
    queue.commit_step(&book, step, || Ok(())).unwrap();
    let order = &queue.orders().unwrap()[0];
    assert_eq!((order.remaining_lots, order.external_ahead_lots), (5, 5));
    assert_eq!(queue.counters().external_lots_removed, 0);
    let before_retry = queue.clone();
    assert!(
        queue
            .begin_qualified_trade(&book, &token, 101)
            .unwrap()
            .is_closed()
    );
    assert_eq!(queue, before_retry);
    let fresh = print(12, 51, 5);
    book.apply(&fresh, 102).unwrap();
    let fresh_token = queue.qualify_trade(&book, &fresh, 102).unwrap();
    let cursor = queue
        .begin_qualified_trade(&book, &fresh_token, 102)
        .unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert!(step.grant().is_none()); // Only the fresh print removes the five ahead.
    queue.commit_step(&book, step, || Ok(())).unwrap();
    let order = &queue.orders().unwrap()[0];
    assert_eq!((order.remaining_lots, order.external_ahead_lots), (5, 0));
    assert_eq!(
        (
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (5, 0)
    );
}

#[test]
fn qualification_is_current_only_and_foreign_gap_reset_tokens_reject_atomically() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 0)).unwrap();
    let source = print(11, 50, 2);
    book.apply(&source, 101).unwrap();
    let token = queue.qualify_trade(&book, &source, 101).unwrap();
    assert_eq!(
        (token.symbol(), token.epoch(), token.source_known_at()),
        (7, 1, 101)
    );
    let mut foreign = seeded();
    foreign.apply(&source, 101).unwrap();
    let before = queue.clone();
    assert_eq!(
        queue.begin_qualified_trade(&foreign, &token, 101),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(queue, before);
    book.apply(
        &event(12, LiquidityEventKindV1::Absolute, vec![level(-1, 101, 12)]),
        101,
    )
    .unwrap();
    assert!(queue.qualify_trade(&book, &source, 101).is_err());
    book.apply(&event(13, LiquidityEventKindV1::Gap, vec![]), 102)
        .unwrap();
    assert!(queue.begin_qualified_trade(&book, &token, 102).is_err());
    let mut reset = event(
        1,
        LiquidityEventKindV1::Snapshot { reset: true },
        vec![level(-1, 101, 12)],
    );
    reset.epoch = 2;
    book.apply(&reset, 103).unwrap();
    assert!(queue.begin_qualified_trade(&book, &token, 103).is_err());
    assert_eq!(queue, before);
}

#[test]
fn qualified_execution_checks_source_and_current_frontiers_and_age() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 0)).unwrap();
    let source = print(11, 50, 2);
    book.apply(&source, 101).unwrap();
    let token = queue.qualify_trade(&book, &source, 101).unwrap();
    let before = queue.clone();
    assert!(queue.begin_qualified_trade(&book, &token, 100).is_err());
    assert!(queue.begin_qualified_trade(&book, &token, 112).is_err());
    book.apply(
        &event(12, LiquidityEventKindV1::Absolute, vec![level(-1, 101, 12)]),
        104,
    )
    .unwrap();
    assert!(queue.begin_qualified_trade(&book, &token, 103).is_err());
    assert_eq!(queue, before);
    let cursor = queue.begin_qualified_trade(&book, &token, 104).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(step.grant().unwrap().lots, 2);
}
