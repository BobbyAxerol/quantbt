use super::*;

fn opened() -> (
    LiquidityStateV1,
    QueueStateV1,
    LiquidityBookEventV1,
    QueueTradeCursorV1,
) {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 5)).unwrap();
    queue.rest(rest(2, 3, 5)).unwrap();
    let event = print(11, 50, 9);
    book.apply(&event, 101).unwrap();
    let cursor = queue.begin_trade(&book, &event, 101).unwrap();
    (book, queue, event, cursor)
}

#[test]
fn hand_nine_print_lots_five_external_two_then_two_own() {
    let (book, mut queue, event, cursor) = opened();
    let before = queue.clone();
    let first = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (first.grant().unwrap().order_id, first.grant().unwrap().lots),
        (1, 2)
    );
    assert_eq!(first.cursor().remaining_lots(), 2); // 9 - 5 external - 2 own.
    assert!(!first.cursor().is_closed());
    assert_eq!(queue, before);
    queue.commit_step(&book, first, || Ok(())).unwrap();
    let cursor = queue.trade_cursor().unwrap().clone();
    assert_eq!(queue.begin_trade(&book, &event, 101).unwrap(), cursor);
    let committed_first = queue.clone();
    let rejected_second = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        queue.commit_step(&book, rejected_second, || Err::<(), _>(
            FinancialErrorV1::InjectedPrecommit
        )),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(queue, committed_first);
    let second = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (
            second.grant().unwrap().order_id,
            second.grant().unwrap().lots
        ),
        (2, 2)
    );
    assert!(second.cursor().is_closed());
    queue.commit_step(&book, second, || Ok(())).unwrap();
    assert!(queue.trade_cursor().is_none());
    assert_eq!(queue.orders().unwrap()[0].remaining_lots, 1);
    assert_eq!(
        (
            queue.counters().trades,
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (1, 5, 4)
    );
}

#[test]
fn rejected_first_cancel_repreview_preserves_unspent_print_and_charges_external_once() {
    let (book, mut queue, _, cursor) = opened();
    let before = queue.clone();
    let first = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        queue.commit_step(&book, first, || Err::<(), _>(
            FinancialErrorV1::InjectedPrecommit
        )),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(queue, before);
    assert_eq!(queue.trade_cursor(), Some(&cursor));
    queue.cancel(1, 101).unwrap();
    let retry = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(
        (retry.grant().unwrap().order_id, retry.grant().unwrap().lots),
        (2, 3)
    );
    assert!(retry.cursor().is_closed()); // No own orders: one leftover print lot is discarded.
    queue.commit_step(&book, retry, || Ok(())).unwrap();
    assert_eq!(
        (
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (5, 3)
    );
    assert!(queue.orders().unwrap().is_empty());
}

#[test]
fn rejection_after_first_commit_keeps_prior_progress_and_discards_terminal_residual() {
    let (book, mut queue, event, cursor) = opened();
    let first = queue.preview_step(&book, &cursor).unwrap();
    queue.commit_step(&book, first, || Ok(())).unwrap();
    let cursor = queue.trade_cursor().unwrap().clone();
    queue.cancel(2, 101).unwrap();
    let terminal = queue.preview_step(&book, &cursor).unwrap();
    assert!(terminal.grant().is_none());
    assert!(terminal.cursor().is_closed());
    queue.commit_step(&book, terminal, || Ok(())).unwrap();
    assert_eq!(
        (
            queue.counters().external_lots_removed,
            queue.counters().lots_granted
        ),
        (5, 2)
    );
    let mut late = rest(3, 10, 0);
    late.known_at = 101;
    queue.rest(late).unwrap();
    let closed = queue.begin_trade(&book, &event, 101).unwrap();
    assert!(closed.is_closed());
    let before = queue.clone();
    let retry = queue.preview_step(&book, &closed).unwrap();
    assert!(retry.duplicate());
    assert!(retry.grant().is_none());
    queue.commit_step(&book, retry, || Ok(())).unwrap();
    assert_eq!(queue, before);
    let old_all = queue.preview_trade(&book, &event, 101).unwrap();
    assert!(old_all.duplicate());
    assert!(old_all.grants().is_empty());
}

#[test]
fn active_cursor_blocks_all_grants_future_rest_priority_loss_and_later_command_clock() {
    let (book, mut queue, event, cursor) = opened();
    let before = queue.clone();
    assert!(queue.preview_trade(&book, &event, 101).is_err());
    assert!(queue.rest(rest(3, 1, 0)).is_err());
    assert!(queue.amend(1, 101, 3, 0, 101).is_err());
    assert!(queue.cancel(1, 102).is_err());
    assert_eq!(queue, before);
    let plan = queue.preview_step(&book, &cursor).unwrap();
    queue.cancel(1, 101).unwrap();
    assert_eq!(
        queue.commit_step(&book, plan, || -> Result<(), FinancialErrorV1> {
            panic!("stale step must not call money");
        }),
        Err(FinancialErrorV1::StalePreview)
    );
}

#[test]
fn all_grants_plan_becomes_stale_after_begin_and_closed_all_print_is_cursor_noop() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 0)).unwrap();
    let event = print(11, 1, 3);
    book.apply(&event, 101).unwrap();
    let all = queue.preview_trade(&book, &event, 101).unwrap();
    let cursor = queue.begin_trade(&book, &event, 101).unwrap();
    assert_eq!(
        queue.commit_trade(&book, all, || -> Result<(), FinancialErrorV1> {
            panic!("all plan predates active cursor");
        }),
        Err(FinancialErrorV1::StalePreview)
    );
    let step = queue.preview_step(&book, &cursor).unwrap();
    queue.commit_step(&book, step, || Ok(())).unwrap();
    let all = queue.preview_trade(&book, &event, 101).unwrap();
    queue.commit_trade(&book, all, || Ok(())).unwrap();
    assert!(queue.begin_trade(&book, &event, 101).unwrap().is_closed());
}

#[test]
fn no_orders_at_print_closes_without_late_reuse_and_gap_discards_active_residual() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    let event = print(11, 1, 10);
    book.apply(&event, 101).unwrap();
    let cursor = queue.begin_trade(&book, &event, 101).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    assert!(step.grant().is_none());
    assert!(step.cursor().is_closed());
    queue.commit_step(&book, step, || Ok(())).unwrap();
    let mut late = rest(1, 10, 0);
    late.known_at = 101;
    queue.rest(late).unwrap();
    assert!(queue.begin_trade(&book, &event, 101).unwrap().is_closed());
    let (book, mut queue, _, cursor) = opened();
    queue.invalidate(7, 102).unwrap();
    assert!(queue.trade_cursor().is_none());
    assert!(queue.preview_step(&book, &cursor).is_err());
    assert!(queue.orders().unwrap().iter().all(|order| !order.valid));
}

#[test]
fn current_source_identity_and_epoch_are_required_for_begin_and_every_step() {
    let (mut book, mut queue, _, cursor) = opened();
    let next = print(12, 51, 1);
    book.apply(&next, 102).unwrap();
    let before = queue.clone();
    assert!(queue.preview_step(&book, &cursor).is_err());
    assert!(queue.begin_trade(&book, &next, 102).is_err());
    assert_eq!(queue, before);
    queue.invalidate(7, 102).unwrap();
    assert!(queue.begin_trade(&book, &next, 102).is_err());
}
