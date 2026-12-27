use super::*;
use std::sync::Arc;

#[test]
fn declared_depth_bound_is_finite_and_capacity_error_does_not_relax_it() {
    let mut profile = spec();
    profile.maximum_levels = MAXIMUM_LEVELS_V1;
    assert!(LiquidityStateV1::new(profile.clone()).is_ok());
    profile.maximum_levels += 1;
    assert_eq!(
        LiquidityStateV1::new(profile),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn retained_symbol_cap_rejects_new_symbol_without_mutating_existing_state() {
    let mut book = seeded();
    let sample = book.symbols.get(&7).unwrap().clone();
    for symbol in 0..u32::try_from(MAXIMUM_SYMBOLS_V1).unwrap() {
        book.symbols.insert(symbol, sample.clone());
    }
    let before = book.clone();
    let mut new = event(1, LiquidityEventKindV1::Snapshot { reset: true }, vec![]);
    new.symbol = 999;
    assert_eq!(book.apply(&new, 101), Err(FinancialErrorV1::Capacity));
    assert_eq!(book, before);
}

#[test]
fn retained_source_identity_cap_allows_retry_but_not_new_identity() {
    let mut book = seeded();
    let original = event(
        10,
        LiquidityEventKindV1::Snapshot { reset: true },
        vec![level(1, 99, 8), level(-1, 101, 10), level(-1, 102, 4)],
    );
    let fact = Arc::new(original.clone());
    for sequence in 0..u64::try_from(MAXIMUM_RETAINED_IDENTITIES_V1).unwrap() {
        book.identities.insert((7, 1, sequence), fact.clone());
    }
    let before = book.clone();
    assert_eq!(
        book.apply(&original, 999).unwrap(),
        LiquidityApplyV1::Duplicate
    );
    let next = event(
        100_001,
        LiquidityEventKindV1::Absolute,
        vec![level(-1, 101, 12)],
    );
    assert_eq!(book.apply(&next, 101), Err(FinancialErrorV1::Capacity));
    assert_eq!(book, before);
}

#[test]
fn retained_zero_tombstones_count_toward_level_capacity_and_cannot_be_pruned_to_refill() {
    let mut book = seeded();
    let levels = &mut book.symbols.get_mut(&7).unwrap().levels;
    levels.clear();
    for price in 1..=i64::try_from(MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1).unwrap() {
        levels.insert(
            (-1, price),
            super::super::book::Level {
                displayed: 0,
                consumed: 0,
                known_at: 100,
                observed_at: 100,
            },
        );
    }
    let before = book.clone();
    let next = event(
        11,
        LiquidityEventKindV1::Absolute,
        vec![level(-1, 65_537, 1)],
    );
    assert_eq!(book.apply(&next, 101), Err(FinancialErrorV1::Capacity));
    assert_eq!(book, before);
    book.apply(
        &event(11, LiquidityEventKindV1::Absolute, vec![level(-1, 100, 1)]),
        101,
    )
    .unwrap();
    assert_eq!(
        book.symbol_view(7).unwrap().retained_levels,
        MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1
    );
}
