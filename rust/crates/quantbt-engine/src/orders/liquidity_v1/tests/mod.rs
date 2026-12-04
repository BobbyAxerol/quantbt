use super::*;
use crate::account::native_currency::FinancialErrorV1;

mod book_oracles;
mod cursor_oracles;
mod modeled_bar_path;
mod qualified_oracles;
mod queue_oracles;
mod retained_bounds;
mod transactions;

fn spec() -> LiquiditySpecV1 {
    LiquiditySpecV1 {
        revision: 1,
        model_id: 9,
        fidelity: LiquidityFidelityV1::ObservedL2,
        maximum_levels: 2,
        maximum_age_ns: 10,
        participation_ppm: None,
    }
}

fn level(side: i8, price_ticks: i64, lots: i64) -> BookLevelV1 {
    BookLevelV1 {
        side,
        price_ticks,
        lots,
    }
}

fn event(
    sequence: u64,
    kind: LiquidityEventKindV1,
    levels: Vec<BookLevelV1>,
) -> LiquidityBookEventV1 {
    LiquidityBookEventV1 {
        symbol: 7,
        epoch: 1,
        sequence,
        previous_sequence: None,
        kind,
        levels,
    }
}

pub(super) fn seeded() -> LiquidityStateV1 {
    let mut book = LiquidityStateV1::new(spec()).unwrap();
    book.apply(
        &event(
            10,
            LiquidityEventKindV1::Snapshot { reset: true },
            vec![level(1, 99, 8), level(-1, 101, 10), level(-1, 102, 4)],
        ),
        100,
    )
    .unwrap();
    book
}

fn ask(book: &LiquidityStateV1, price: i64) -> (i64, i64, i64) {
    let view = book
        .snapshots()
        .into_iter()
        .find(|v| v.side == -1 && v.price_ticks == price)
        .unwrap();
    (view.displayed_lots, view.consumed_lots, view.available_lots)
}

pub(super) fn print(sequence: u64, trade_id: u64, lots: i64) -> LiquidityBookEventV1 {
    event(
        sequence,
        LiquidityEventKindV1::Trade {
            trade_id,
            aggressor_side: 1,
            price_ticks: 101,
            lots,
        },
        vec![],
    )
}

pub(super) fn rest(order_id: u64, lots: i64, external: i64) -> QueueRestV1 {
    QueueRestV1 {
        order_id,
        symbol: 7,
        epoch: 1,
        side: -1,
        price_ticks: 101,
        lots,
        external_displayed_lots: external,
        known_at: 100,
    }
}
