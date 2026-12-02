use super::*;
use crate::session::ModeledPathV1::{OHLC, OLHC};

fn modeled_book() -> LiquidityStateV1 {
    LiquidityStateV1::new(LiquiditySpecV1 {
        fidelity: LiquidityFidelityV1::ModeledBarPathV1,
        participation_ppm: Some(333_333),
        ..spec()
    })
    .unwrap()
}

fn source(sequence: u64, open_at: i64) -> LiquidityBookEventV1 {
    event(
        sequence,
        LiquidityEventKindV1::ModeledBarPathV1 {
            path: OHLC,
            open_ticks: 100,
            high_ticks: 110,
            low_ticks: 90,
            close_ticks: 100,
            volume_lots: 11,
            open_at,
        },
        vec![],
    )
}

fn debit(book_side: i8, price_ticks: i64, lots: i64) -> LiquidityConsumptionV1 {
    LiquidityConsumptionV1 {
        symbol: 7,
        book_side,
        price_ticks,
        lots,
    }
}

#[test]
fn one_floor_cap_for_both_sides_and_no_executable_close_quote() {
    let mut book = modeled_book();
    assert_eq!(
        book.apply(&source(1, 90), 100),
        Ok(LiquidityApplyV1::Applied)
    );
    assert_eq!(book.modeled_bar_path_available(7, 1, 1, 100), Ok(3));
    for side in [-1, 1] {
        assert!(book.levels_for(7, side, None, 100).unwrap().is_empty());
        assert!(book.consume(7, side, 100, 1).is_err());
    }
    let rows = book.snapshots_at(100);
    assert_eq!(rows.len(), 2);
    assert!(rows.iter().all(|row| !row.valid && row.displayed_lots == 3));

    let original = book.clone();
    let debits = [debit(-1, 95, 2), debit(1, 105, 1)];
    let plan = book
        .preview_modeled_bar_path_consumption(&debits, 7, 1, 1, 100)
        .unwrap();
    assert_eq!(plan.consumptions(), debits.as_slice());
    assert_eq!(
        book.commit_consumption(plan.clone(), || Err::<(), _>(FinancialErrorV1::Capacity)),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(book, original);
    assert_eq!(book.commit_consumption(plan.clone(), || Ok(())), Ok(()));
    assert_eq!(book.modeled_bar_path_available(7, 1, 1, 100), Ok(0));
    assert_eq!(book.counters().consumptions, 2);
    assert_eq!(book.counters().lots_consumed, 3);
    assert_eq!(
        book.commit_consumption(plan, || Ok(())),
        Err(FinancialErrorV1::StalePreview)
    );
}

#[test]
fn path_preview_refuses_other_identity_time_range_or_remaining_capacity() {
    let mut book = modeled_book();
    book.apply(&source(4, 90), 100).unwrap();
    let original = book.clone();
    for (symbol, epoch, sequence, at) in [
        (8, 1, 4, 100),
        (7, 2, 4, 100),
        (7, 1, 3, 100),
        (7, 1, 5, 100),
        (7, 1, 4, 99),
        (7, 1, 4, 101),
    ] {
        assert!(
            book.modeled_bar_path_available(symbol, epoch, sequence, at)
                .is_err()
        );
        assert!(
            book.preview_modeled_bar_path_consumption(&[], symbol, epoch, sequence, at)
                .is_err()
        );
    }
    for last in [
        LiquidityConsumptionV1 {
            symbol: 8,
            ..debit(1, 105, 1)
        },
        debit(1, 111, 1),
        debit(1, 89, 1),
        debit(1, 105, 2),
        debit(0, 105, 1),
        debit(1, 105, 0),
    ] {
        assert!(
            book.preview_modeled_bar_path_consumption(&[debit(-1, 95, 2), last], 7, 1, 4, 100)
                .is_err()
        );
    }
    assert_eq!(book, original);
}

#[test]
fn identical_retries_share_consumption_and_old_interval_replay_is_inert() {
    let mut book = modeled_book();
    let bar = source(1, 90);
    book.apply(&bar, 100).unwrap();
    let plan = book
        .preview_modeled_bar_path_consumption(&[debit(1, 110, 2)], 7, 1, 1, 100)
        .unwrap();
    book.commit_consumption(plan, || Ok(())).unwrap();
    assert_eq!(book.apply(&bar, 100), Ok(LiquidityApplyV1::Duplicate));
    assert_eq!(
        book.apply(&source(2, 90), 100),
        Ok(LiquidityApplyV1::Duplicate)
    );
    for sequence in [1, 2] {
        assert_eq!(book.modeled_bar_path_available(7, 1, sequence, 100), Ok(1));
    }

    book.apply(&source(3, 100), 110).unwrap();
    let at_next_minute = book.clone();
    assert_eq!(
        book.apply(&source(4, 90), 100),
        Ok(LiquidityApplyV1::Duplicate)
    );
    assert_eq!(book, at_next_minute);
    assert!(book.modeled_bar_path_available(7, 1, 1, 110).is_err());
    assert_eq!(book.modeled_bar_path_available(7, 1, 3, 110), Ok(3));
}

#[test]
fn changed_intraminute_fact_or_close_clock_conflicts() {
    let mut book = modeled_book();
    let bar = source(1, 90);
    book.apply(&bar, 100).unwrap();
    let mut changed_path = source(2, 90);
    if let LiquidityEventKindV1::ModeledBarPathV1 { path, .. } = &mut changed_path.kind {
        *path = OLHC;
    }
    let mut changed_high = source(2, 90);
    if let LiquidityEventKindV1::ModeledBarPathV1 { high_ticks, .. } = &mut changed_high.kind {
        *high_ticks = 111;
    }
    for (retry, close) in [
        (changed_path, 100),
        (changed_high, 100),
        (bar, 101),
        (source(2, 90), 99),
    ] {
        let mut candidate = book.clone();
        assert_eq!(
            candidate.apply(&retry, close),
            Err(FinancialErrorV1::DuplicateConflict)
        );
        assert!(!candidate.symbol_view(7).unwrap().valid);
        assert!(candidate.modeled_bar_path_available(7, 1, 1, 100).is_err());
    }
}

#[test]
fn profile_and_envelope_gate_preserve_close_only_capacity() {
    let close = event(
        1,
        LiquidityEventKindV1::Bar {
            price_ticks: 100,
            volume_lots: 3,
            open_at: 90,
        },
        vec![],
    );
    let mut modeled = modeled_book();
    assert!(modeled.apply(&close, 100).is_err());
    let mut invalid = source(1, 90);
    if let LiquidityEventKindV1::ModeledBarPathV1 { high_ticks, .. } = &mut invalid.kind {
        *high_ticks = 99;
    }
    assert!(modeled.apply(&invalid, 100).is_err());
    assert!(modeled.apply(&source(1, 90), 90).is_err());
    assert!(modeled.symbol_view(7).is_none());

    let mut normal = LiquidityStateV1::new(LiquiditySpecV1 {
        fidelity: LiquidityFidelityV1::BarConditional,
        participation_ppm: Some(1_000_000),
        ..spec()
    })
    .unwrap();
    assert!(normal.apply(&source(1, 90), 100).is_err());
    normal.apply(&close, 100).unwrap();
    assert!(normal.modeled_bar_path_available(7, 1, 1, 100).is_err());
    assert!(
        normal
            .preview_modeled_bar_path_consumption(&[debit(1, 100, 1)], 7, 1, 1, 100)
            .is_err()
    );
    assert_eq!(
        normal.levels_for(7, 1, None, 100).unwrap(),
        vec![level(-1, 100, 3)]
    );
}
