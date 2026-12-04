use super::*;

fn debit(price: i64, lots: i64) -> LiquidityConsumptionV1 {
    LiquidityConsumptionV1 {
        symbol: 7,
        book_side: -1,
        price_ticks: price,
        lots,
    }
}

#[test]
fn failed_multilevel_preview_and_failed_journal_consume_nothing() {
    let mut book = seeded();
    let before = book.clone();
    assert!(
        book.preview_consumption(&[debit(101, 10), debit(102, 5)], 100)
            .is_err()
    );
    assert_eq!(book, before); // Fourteen available lots cannot satisfy fifteen.
    let plan = book
        .preview_consumption(&[debit(101, 10), debit(102, 4)], 100)
        .unwrap();
    assert_eq!(book, before);
    assert_eq!(
        book.commit_consumption(plan, || Err::<(), _>(FinancialErrorV1::InjectedPrecommit)),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(book, before);
    let plan = book
        .preview_consumption(&[debit(101, 10), debit(102, 4)], 100)
        .unwrap();
    book.commit_consumption(plan, || Ok(())).unwrap();
    assert_eq!((ask(&book, 101), ask(&book, 102)), ((10, 10, 0), (4, 4, 0)));
}

#[test]
fn stale_and_equal_generation_divergent_branch_reject_before_journal() {
    let mut a = seeded();
    let mut b = a.clone();
    a.consume(7, -1, 101, 1).unwrap();
    b.consume(7, -1, 102, 1).unwrap();
    assert_eq!(a.generation(), b.generation());
    let plan = a.preview_consumption(&[debit(101, 1)], 100).unwrap();
    assert_eq!(
        b.commit_consumption(plan, || -> Result<(), FinancialErrorV1> {
            panic!("stale plan must not call money");
        }),
        Err(FinancialErrorV1::StalePreview)
    );
    let plan = a.preview_consumption(&[debit(101, 1)], 100).unwrap();
    a.consume(7, -1, 101, 1).unwrap();
    assert_eq!(
        a.commit_consumption(plan, || -> Result<(), FinancialErrorV1> {
            panic!("stale plan must not call money");
        }),
        Err(FinancialErrorV1::StalePreview)
    );
}

#[test]
fn shared_book_queue_commit_financial_failure_then_success() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 3, 2)).unwrap();
    let event = print(11, 9, 4);
    book.apply(&event, 101).unwrap();
    let before_book = book.clone();
    let before_queue = queue.clone();
    let book_plan = book.preview_consumption(&[debit(101, 2)], 101).unwrap();
    let queue_plan = queue.preview_trade(&book, &event, 101).unwrap();
    assert_eq!(queue_plan.grants()[0].lots, 2);
    assert_eq!(
        commit_liquidity_and_queue_v1(
            &mut book,
            book_plan,
            &mut queue,
            queue_plan,
            || Err::<(), _>(FinancialErrorV1::InjectedPrecommit)
        ),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(book, before_book);
    assert_eq!(queue, before_queue);
    let book_plan = book.preview_consumption(&[debit(101, 2)], 101).unwrap();
    let queue_plan = queue.preview_trade(&book, &event, 101).unwrap();
    commit_liquidity_and_queue_v1(&mut book, book_plan, &mut queue, queue_plan, || Ok(())).unwrap();
    assert_eq!(ask(&book, 101), (10, 2, 8));
    assert_eq!(queue.orders().unwrap()[0].remaining_lots, 1);
}

#[test]
fn queue_plan_failure_and_source_change_never_publish_grants() {
    let mut book = seeded();
    let mut queue = QueueStateV1::new();
    queue.rest(rest(1, 3, 0)).unwrap();
    let source_print = print(11, 9, 2);
    book.apply(&source_print, 101).unwrap();
    let before = queue.clone();
    let plan = queue.preview_trade(&book, &source_print, 101).unwrap();
    assert_eq!(
        queue.commit_trade(&book, plan, || Err::<(), _>(
            FinancialErrorV1::InjectedPrecommit
        )),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(queue, before);
    let plan = queue.preview_trade(&book, &source_print, 101).unwrap();
    book.apply(&event(12, LiquidityEventKindV1::Gap, vec![]), 102)
        .unwrap();
    assert_eq!(
        queue.commit_trade(&book, plan, || -> Result<(), FinancialErrorV1> {
            panic!("invalidated source must not call money");
        }),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(queue, before);
}
