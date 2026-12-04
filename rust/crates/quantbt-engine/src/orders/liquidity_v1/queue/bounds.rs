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
