use super::super::tests::{print, rest, seeded};
use super::*;

#[test]
fn retained_order_ids_are_bounded_even_when_no_orders_are_active() {
    let mut queue = QueueStateV1::new();
    queue.seen_orders = (0..u64::try_from(MAXIMUM_RETAINED_IDENTITIES_V1).unwrap()).collect();
    let before = queue.clone();
    assert_eq!(
        queue.rest(rest(100_001, 1, 0)),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(queue, before);
}

#[test]
fn admitted_revision_gets_fresh_priority_and_public_rest_keeps_duplicate_guard() {
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 2, 0)).unwrap();
    queue.rest(rest(2, 2, 0)).unwrap();
    let mut book = seeded();
    let event = print(11, 50, 2);
    book.apply(&event, 101).unwrap();
    let print = queue.qualify_trade(&book, &event, 101).unwrap();
    let revision = QueueRestV1 {
        known_at: 101,
        ..rest(1, 2, 0)
    };
    queue.rest_admitted_order(revision.clone()).unwrap();
    assert_eq!(
        queue
            .orders()
            .unwrap()
            .into_iter()
            .map(|row| row.order_id)
            .collect::<Vec<_>>(),
        vec![2, 1]
    );
    let cursor = queue.begin_qualified_trade(&book, &print, 101).unwrap();
    let before = queue.clone();
    assert_eq!(
        queue.rest_admitted_order(revision.clone()),
        Err(FinancialErrorV1::InvalidInput(
            "finish active print before resting another order"
        ))
    );
    assert_eq!(queue, before);
    let plan = queue.preview_step(&book, &cursor).unwrap();
    assert_eq!(plan.grant().unwrap().order_id, 2);
    queue.commit_step(&book, plan, || Ok(())).unwrap();
    queue.cancel(1, 102).unwrap();
    let reentry = QueueRestV1 {
        known_at: 103,
        ..revision
    };
    let before = queue.clone();
    assert_eq!(
        queue.rest(reentry.clone()),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(queue, before);
    queue.rest_admitted_order(reentry).unwrap();
    let entries = queue.orders().unwrap();
    assert_eq!(entries.len(), 1);
    let entry = &entries[0];
    assert_eq!(
        (entry.order_id, entry.remaining_lots, entry.known_at),
        (1, 2, 103)
    );
}

#[test]
fn retained_print_cap_applies_to_both_apis_before_open_or_consumption() {
    let mut queue = QueueStateV1::new();
    for id in 0..u64::try_from(MAXIMUM_RETAINED_IDENTITIES_V1).unwrap() {
        queue.prints.insert(
            (7, 1, id),
            super::super::book::TradeFact {
                side: 1,
                price: 101,
                lots: 1,
            },
        );
    }
    let mut book = seeded();
    let event = print(11, 100_001, 1);
    book.apply(&event, 101).unwrap();
    let before = queue.clone();
    assert_eq!(
        queue.begin_trade(&book, &event, 101),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(
        queue.preview_trade(&book, &event, 101),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(queue, before);
    let duplicate = print(12, 1, 1);
    book.apply(&duplicate, 102).unwrap();
    assert!(
        queue
            .begin_trade(&book, &duplicate, 102)
            .unwrap()
            .is_closed()
    );
    assert_eq!(queue, before);
}

#[test]
fn queue_symbol_count_is_hard_bounded_and_rejects_without_mutation() {
    let mut queue = QueueStateV1::new();
    for symbol in 0..u32::try_from(MAXIMUM_SYMBOLS_V1).unwrap() {
        queue.sources.insert(
            symbol,
            Source {
                epoch: 1,
                known_at: 100,
                valid: true,
            },
        );
    }
    let before = queue.clone();
    let mut order = rest(1, 1, 0);
    order.symbol = 999;
    assert_eq!(queue.rest(order), Err(FinancialErrorV1::Capacity));
    assert_eq!(queue, before);
}
