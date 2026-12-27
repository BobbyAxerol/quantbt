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

#[test]
fn cold_queue_between_same_clock_prints_preserves_fifo_and_consumed_lots() {
    use crate::checkpoint_codec;
    use std::collections::BTreeMap;
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(481, 2, 10)).unwrap();
    queue.rest(rest(401, 3, 10)).unwrap();
    let mut pending = BTreeMap::new();
    for (seq, lots) in [(11, 11), (12, 3)] {
        let event = print(seq, seq, lots);
        book.apply(&event, 101).unwrap();
        pending.insert(seq, queue.qualify_trade(&book, &event, 101).unwrap());
    }
    let first = queue
        .begin_qualified_trade(&book, &pending.remove(&11).unwrap(), 101)
        .unwrap();
    let step = queue.preview_step(&book, &first).unwrap();
    let grant = step.grant().unwrap();
    assert_eq!((grant.order_id, grant.lots), (481, 1));
    assert!(step.cursor().is_closed());
    queue.commit_step(&book, step, || Ok(())).unwrap();

    let bytes = checkpoint_codec::encode(&(&book, &queue, &pending)).unwrap();
    let (mut cold_book, mut cold_queue, mut cold_pending): (
        LiquidityStateV1,
        QueueStateV1,
        BTreeMap<u64, QualifiedQueueTradeV1>,
    ) = checkpoint_codec::decode(&bytes).unwrap();
    rebind_durable_liquidity_v1(&mut cold_book, &mut cold_queue, &mut cold_pending).unwrap();
    assert_eq!(
        cold_queue.begin_qualified_trade(&cold_book, &pending[&12], 101),
        Err(FinancialErrorV1::StalePreview)
    );
    for (b, q, p) in [
        (&book, &mut queue, &pending),
        (&cold_book, &mut cold_queue, &cold_pending),
    ] {
        let mut cursor = q.begin_qualified_trade(b, &p[&12], 101).unwrap();
        for expected in [(481, 1), (401, 2)] {
            let step = q.preview_step(b, &cursor).unwrap();
            let grant = step.grant().unwrap();
            assert_eq!((grant.order_id, grant.lots), expected);
            cursor = step.cursor().clone();
            q.commit_step(b, step, || Ok(())).unwrap();
        }
        assert!(cursor.is_closed());
        assert!(
            q.begin_qualified_trade(b, &p[&12], 101)
                .unwrap()
                .is_closed()
        );
        assert_eq!(
            (
                q.counters().trades,
                q.counters().external_lots_removed,
                q.counters().lots_granted
            ),
            (2, 10, 4)
        );
        let remaining = q.orders().unwrap();
        assert_eq!(remaining.len(), 1);
        assert_eq!(
            (remaining[0].order_id, remaining[0].remaining_lots),
            (401, 1)
        );
    }
    assert_eq!(queue.orders().unwrap(), cold_queue.orders().unwrap());
}

#[test]
fn delayed_trade_keeps_only_the_economically_eligible_fifo_prefix_after_restore() {
    use crate::checkpoint_codec;
    use std::collections::BTreeMap;
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(51, 2, 10)).unwrap();
    let mut junior = rest(21, 3, 10);
    junior.known_at = 102;
    queue.rest(junior).unwrap();
    let delayed = print(11, 77, 15);
    book.apply(&delayed, 103).unwrap();
    let token = queue.qualify_trade_at(&book, &delayed, 101, 103).unwrap();
    assert_eq!(token.source_known_at(), 103);
    let bytes =
        checkpoint_codec::encode(&(&book, &queue, BTreeMap::from([(77u64, token)]))).unwrap();
    let (mut book, mut queue, mut pending): (
        LiquidityStateV1,
        QueueStateV1,
        BTreeMap<u64, QualifiedQueueTradeV1>,
    ) = checkpoint_codec::decode(&bytes).unwrap();
    rebind_durable_liquidity_v1(&mut book, &mut queue, &mut pending).unwrap();
    let cursor = queue
        .begin_qualified_trade(&book, &pending[&77], 103)
        .unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    let grant = step.grant().unwrap();
    assert_eq!((grant.order_id, grant.lots), (51, 2));
    assert!(step.cursor().is_closed());
    queue.commit_step(&book, step, || Ok(())).unwrap();
    assert_eq!(queue.orders().unwrap()[0].remaining_lots, 3);
    let next = print(12, 78, 1);
    book.apply(&next, 104).unwrap();
    let token = queue.qualify_trade_at(&book, &next, 102, 104).unwrap();
    let cursor = queue.begin_qualified_trade(&book, &token, 104).unwrap();
    let step = queue.preview_step(&book, &cursor).unwrap();
    let grant = step.grant().unwrap();
    assert_eq!((grant.order_id, grant.lots), (21, 1));
}

#[test]
fn delayed_trade_before_reset_does_not_even_reduce_external_ahead() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(51, 2, 1)).unwrap();
    queue.invalidate(7, 101).unwrap();
    let mut snapshot = event(
        11,
        LiquidityEventKindV1::Snapshot { reset: true },
        vec![level(-1, 101, 2)],
    );
    snapshot.epoch = 2;
    book.apply(&snapshot, 102).unwrap();
    queue.reset_symbol(7, 2, &snapshot.levels, 102).unwrap();
    for (seq, economic, amount, expected) in [(12, 101, 1, None), (13, 102, 3, Some(1))] {
        let mut e = print(seq, seq, amount);
        e.epoch = 2;
        book.apply(&e, 103).unwrap();
        let token = queue.qualify_trade_at(&book, &e, economic, 103).unwrap();
        let c = queue.begin_qualified_trade(&book, &token, 103).unwrap();
        let step = queue.preview_step(&book, &c).unwrap();
        assert_eq!(step.grant().map(|g| g.lots), expected);
        assert!(step.cursor().is_closed());
        queue.commit_step(&book, step, || Ok(())).unwrap();
        assert!(
            queue
                .begin_qualified_trade(&book, &token, 103)
                .unwrap()
                .is_closed()
        );
    }
    assert_eq!(queue.counters().external_lots_removed, 2);
    assert_eq!(queue.counters().lots_granted, 1);
}
