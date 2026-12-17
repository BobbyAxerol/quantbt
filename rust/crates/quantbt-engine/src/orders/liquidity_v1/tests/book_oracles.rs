use super::*;

#[test]
fn hand_overlay_unchanged_increase_clip_delete_readd() {
    let mut book = seeded();
    book.consume(7, -1, 101, 6).unwrap();
    assert_eq!(ask(&book, 101), (10, 6, 4));
    let same = event(
        20,
        LiquidityEventKindV1::Snapshot { reset: false },
        vec![level(1, 99, 8), level(-1, 101, 10), level(-1, 102, 4)],
    );
    book.apply(&same, 101).unwrap();
    assert_eq!(ask(&book, 101), (10, 6, 4));
    let before_retry = book.clone();
    assert_eq!(book.apply(&same, 999).unwrap(), LiquidityApplyV1::Duplicate);
    assert_eq!(book, before_retry);
    for (sequence, displayed, expected) in [
        (30, 13, (13, 6, 7)),
        (40, 3, (3, 3, 0)),
        (50, 0, (0, 0, 0)),
        (60, 5, (5, 0, 5)),
    ] {
        book.apply(
            &event(
                sequence,
                LiquidityEventKindV1::Absolute,
                vec![level(-1, 101, displayed)],
            ),
            102,
        )
        .unwrap();
        assert_eq!(ask(&book, 101), expected);
    }
}

#[test]
fn hand_delta_and_negative_or_overflow_leave_state_unchanged() {
    let mut book = seeded();
    book.consume(7, -1, 101, 7).unwrap();
    book.apply(
        &event(11, LiquidityEventKindV1::Delta, vec![level(-1, 101, -6)]),
        101,
    )
    .unwrap();
    assert_eq!(ask(&book, 101), (4, 4, 0));
    let before = book.clone();
    assert!(
        book.apply(
            &event(12, LiquidityEventKindV1::Delta, vec![level(-1, 101, -5)]),
            102
        )
        .is_err()
    );
    assert_eq!(book, before);
    assert_eq!(
        book.apply(
            &event(
                12,
                LiquidityEventKindV1::Delta,
                vec![level(-1, 101, i64::MAX)]
            ),
            102
        ),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(book, before);
}

#[test]
fn explicit_predecessor_not_numeric_contiguity_and_gap_requires_new_epoch_reset() {
    let mut book = seeded();
    let mut jump = event(
        500,
        LiquidityEventKindV1::Absolute,
        vec![level(-1, 101, 12)],
    );
    jump.previous_sequence = Some(10);
    assert_eq!(book.apply(&jump, 101).unwrap(), LiquidityApplyV1::Applied);
    let mut broken = event(
        501,
        LiquidityEventKindV1::Absolute,
        vec![level(-1, 101, 99)],
    );
    broken.previous_sequence = Some(499);
    assert_eq!(book.apply(&broken, 102).unwrap(), LiquidityApplyV1::Gap);
    assert!(book.levels_for(7, 1, None, 102).is_err());
    let mut retry = event(
        502,
        LiquidityEventKindV1::Snapshot { reset: false },
        vec![level(-1, 101, 99)],
    );
    assert_eq!(book.apply(&retry, 103).unwrap(), LiquidityApplyV1::Gap);
    retry.sequence = 503;
    retry.kind = LiquidityEventKindV1::Snapshot { reset: true };
    assert_eq!(book.apply(&retry, 104).unwrap(), LiquidityApplyV1::Gap);
    retry.epoch = 2;
    retry.sequence = 1;
    assert_eq!(book.apply(&retry, 105).unwrap(), LiquidityApplyV1::Applied);
    book.consume(7, -1, 101, 2).unwrap();
    assert_eq!(
        book.apply(&retry, 106).unwrap(),
        LiquidityApplyV1::Duplicate
    );
    assert_eq!(ask(&book, 101), (99, 2, 97));
    assert_eq!(book.counters().resets, 2);
}

#[test]
fn conflicting_identity_invalidates_but_does_not_rewrite_displayed_book() {
    let mut book = seeded();
    let changed = event(
        10,
        LiquidityEventKindV1::Snapshot { reset: true },
        vec![level(-1, 101, 500)],
    );
    assert_eq!(
        book.apply(&changed, 101),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(ask(&book, 101), (10, 0, 10));
    assert!(!book.symbol_view(7).unwrap().valid);
}

#[test]
fn sorted_limits_freshness_and_truncation_are_not_synthetic_depth() {
    let mut book = seeded();
    book.apply(
        &event(
            11,
            LiquidityEventKindV1::Absolute,
            vec![level(-1, 104, 30), level(-1, 103, 20), level(1, 98, 7)],
        ),
        101,
    )
    .unwrap();
    assert_eq!(
        book.levels_for(7, 1, None, 105).unwrap(),
        vec![level(-1, 101, 10), level(-1, 102, 4)]
    );
    assert_eq!(
        book.levels_for(7, 1, Some(101), 105).unwrap(),
        vec![level(-1, 101, 10)]
    );
    assert_eq!(
        book.levels_for(7, -1, Some(98), 105).unwrap(),
        vec![level(1, 99, 8), level(1, 98, 7)]
    );
    assert!(book.symbol_view(7).unwrap().truncated);
    assert!(book.consume(7, -1, 103, 1).is_err());
    book.apply(&print(12, 1, 1), 110).unwrap();
    assert!(book.levels_for(7, 1, None, 111).is_err());
    assert!(book.levels_for(7, 1, None, 99).is_err());
    assert!(
        book.snapshots_at(111)
            .iter()
            .filter(|v| v.side == -1)
            .all(|v| !v.valid)
    );
}

#[test]
fn crossed_locked_duplicate_levels_and_bad_sides_are_rejected_atomically() {
    let mut book = seeded();
    for levels in [
        vec![level(1, 101, 1)],
        vec![level(-1, 99, 1)],
        vec![level(0, 101, 1)],
    ] {
        let before = book.clone();
        assert!(
            book.apply(&event(11, LiquidityEventKindV1::Absolute, levels), 101)
                .is_err()
        );
        assert_eq!(book, before);
    }
    let before = book.clone();
    assert!(
        book.apply(
            &event(
                11,
                LiquidityEventKindV1::Snapshot { reset: false },
                vec![level(-1, 101, 1), level(-1, 101, 2)]
            ),
            101
        )
        .is_err()
    );
    assert_eq!(book, before);
}

#[test]
fn ordered_absolute_updates_preserve_remove_then_readd_overlay_semantics() {
    let mut book = seeded();
    book.consume(7, -1, 101, 6).unwrap();
    book.apply(
        &event(
            11,
            LiquidityEventKindV1::Absolute,
            vec![level(-1, 101, 0), level(-1, 101, 5)],
        ),
        101,
    )
    .unwrap();
    assert_eq!(ask(&book, 101), (5, 0, 5));
}

#[test]
fn bar_floor_shared_two_sides_and_close_only_visibility() {
    let mut profile = spec();
    profile.fidelity = LiquidityFidelityV1::BarConditional;
    profile.participation_ppm = Some(333_333);
    let mut book = LiquidityStateV1::new(profile).unwrap();
    let bar = event(
        1,
        LiquidityEventKindV1::Bar {
            price_ticks: 100,
            volume_lots: 11,
            open_at: 90,
        },
        vec![],
    );
    book.apply(&bar, 100).unwrap(); // floor(11 * 333333 / 1000000) = 3, not 4.
    assert!(book.levels_for(7, 1, None, 99).is_err());
    assert_eq!(
        book.levels_for(7, 1, None, 100).unwrap(),
        vec![level(-1, 100, 3)]
    );
    book.consume(7, -1, 100, 2).unwrap();
    assert_eq!(
        book.levels_for(7, -1, None, 100).unwrap(),
        vec![level(1, 100, 1)]
    );
    book.consume(7, 1, 100, 1).unwrap();
    assert!(book.levels_for(7, 1, None, 100).unwrap().is_empty());
    let metadata = book.symbol_view(7).unwrap().bar.unwrap();
    assert_eq!(
        (
            metadata.open_at,
            metadata.close_at,
            metadata.volume_lots,
            metadata.capacity_lots
        ),
        (90, 100, 11, 3)
    );
    let mut same_bar_new_sequence = bar.clone();
    same_bar_new_sequence.sequence = 50;
    assert_eq!(
        book.apply(&same_bar_new_sequence, 100).unwrap(),
        LiquidityApplyV1::Duplicate
    );
    assert_eq!(book.symbol_view(7).unwrap().bar.unwrap().available_lots, 0);
}

#[test]
fn spec_and_bar_zero_maximum_arithmetic() {
    let mut profile = spec();
    profile.maximum_levels = 0;
    assert!(LiquidityStateV1::new(profile).is_err());
    let mut profile = spec();
    profile.fidelity = LiquidityFidelityV1::ObservedL1;
    assert!(LiquidityStateV1::new(profile).is_err());
    for ppm in [None, Some(1_000_001)] {
        let mut profile = spec();
        profile.fidelity = LiquidityFidelityV1::BarConditional;
        profile.participation_ppm = ppm;
        assert!(LiquidityStateV1::new(profile).is_err());
    }
    for volume in [0, i64::MAX] {
        let mut profile = spec();
        profile.fidelity = LiquidityFidelityV1::BarConditional;
        profile.participation_ppm = Some(1_000_000);
        let mut book = LiquidityStateV1::new(profile).unwrap();
        book.apply(
            &event(
                1,
                LiquidityEventKindV1::Bar {
                    price_ticks: 100,
                    volume_lots: volume,
                    open_at: 0,
                },
                vec![],
            ),
            1,
        )
        .unwrap();
        assert_eq!(
            book.symbol_view(7).unwrap().bar.unwrap().capacity_lots,
            volume
        );
    }
}

#[test]
fn metamorphic_consumption_partition_and_independent_candidates() {
    for first in 0..=9 {
        let original = seeded();
        let mut split = original.clone();
        if first > 0 {
            split.consume(7, -1, 101, first).unwrap();
        }
        if first < 9 {
            split.consume(7, -1, 101, 9 - first).unwrap();
        }
        let mut whole = original.clone();
        whole.consume(7, -1, 101, 9).unwrap();
        assert_eq!(split.snapshots(), whole.snapshots());
        assert_eq!(ask(&original, 101), (10, 0, 10));
    }
}

#[test]
fn delayed_level_age_and_availability_stay_distinct_in_both_books() {
    let mut exchange = seeded();
    let mut client = seeded();
    let update = event(11, LiquidityEventKindV1::Absolute, vec![level(-1, 101, 3)]);
    exchange.apply_observed(&update, 101, 109).unwrap();
    client.receive(&update, 101, 109, 1).unwrap();
    for book in [&mut exchange, &mut client] {
        assert!(book.snapshots_at(108).is_empty());
        assert_eq!(book.symbol_view(7).unwrap().known_at, 109);
        assert_eq!(
            book.levels_for(7, 1, None, 110).unwrap(),
            vec![level(-1, 101, 3), level(-1, 102, 4)]
        );
        assert_eq!(
            book.levels_for(7, 1, None, 111).unwrap(),
            vec![level(-1, 101, 3)]
        );
        assert!(book.levels_for(7, -1, None, 111).is_err());
        assert_eq!(
            book.apply_observed(&update, 101, 112).unwrap(),
            LiquidityApplyV1::Duplicate
        );
        assert!(book.levels_for(7, 1, None, 112).is_err());
        assert!(book.snapshots_at(112).iter().all(|row| !row.valid));
    }
}

#[test]
fn expired_head_cannot_promote_a_price_outside_the_depth_cap() {
    let mut book = seeded();
    let update = event(
        11,
        LiquidityEventKindV1::Absolute,
        vec![level(-1, 102, 2), level(-1, 103, 8)],
    );
    book.apply_observed(&update, 107, 111).unwrap();
    assert_eq!(
        book.levels_for(7, 1, None, 111).unwrap(),
        vec![level(-1, 102, 2)]
    );
    assert_eq!(book.levels_for(7, 1, Some(101), 111).unwrap(), vec![]);
    let old = book.clone();
    assert!(book.apply_observed(&print(12, 1, 10), 113, 112).is_err());
    assert_eq!(book, old);
    assert!(!book.fresh(i64::MIN, i64::MAX).unwrap());
}
