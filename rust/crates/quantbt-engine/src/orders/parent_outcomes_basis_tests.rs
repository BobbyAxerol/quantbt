use super::*;

fn captured() -> ParentOutcomeStoreV1 {
    let mut store = ParentOutcomeStoreV1::new(64);
    store.set_fill_basis_capture(true).unwrap();
    store
}

#[test]
fn disabled_basis_keeps_the_flag_only_owner_without_a_basis_column() {
    let mut store = ParentOutcomeStoreV1::new(64);
    let index = store.register(1, &[]).unwrap();
    store.observe_actual_fill(index, true, 2.0, 100.0).unwrap();
    assert!(store.lookup(1).unwrap().full_fill_reached);
    assert!(!store.fill_basis_enabled());
    assert!(store.fill_basis.is_none());
    assert!(store.fill_basis(1).is_none());
    assert!(store.snapshot().unwrap().fill_basis.is_none());
}

#[test]
fn actual_fills_produce_first_price_quantity_and_vwap_not_requested_demand() {
    let mut store = captured();
    let index = store.register(1, &[2]).unwrap();
    let opening = store.fill_basis(1).unwrap();
    assert_eq!(opening.quantity, 0.0);
    assert_eq!(opening.fill_count, 0);
    assert_eq!(opening.first_price, None);
    assert_eq!(opening.average_fill_price(), None);
    store.observe_actual_fill(index, false, 4.0, 100.0).unwrap();
    assert!(!store.lookup(1).unwrap().full_fill_reached);
    store.observe_actual_fill(index, true, 6.0, 110.0).unwrap();
    let basis = store.fill_basis(1).unwrap();
    assert_eq!(basis.quantity, 10.0);
    assert_eq!(basis.first_price, Some(100.0));
    assert_eq!(basis.price_quantity_sum, 1060.0);
    assert_eq!(basis.average_fill_price(), Some(106.0));
    assert_eq!(basis.fill_count, 2);
    assert_eq!(store.fill_basis(2), Some(basis));
    assert_eq!(opening.first_price, None);
}

#[test]
fn invalid_actual_fill_and_flag_only_updates_leave_basis_and_flags_unchanged() {
    let mut store = captured();
    let index = store.register(1, &[]).unwrap();
    for bad in [0.0, -1.0, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let before = store.snapshot().unwrap();
        assert!(store.observe_actual_fill(index, true, bad, 100.0).is_err());
        assert!(store.observe_actual_fill(index, true, 2.0, bad).is_err());
        assert_eq!(store.snapshot().unwrap(), before);
    }
    let before = store.snapshot().unwrap();
    assert!(
        store
            .observe_actual_fill(index, false, f64::MAX, 2.0)
            .is_err()
    );
    assert!(store.observe_fill(index, true).is_err());
    assert!(
        store
            .observe_actual_fill(Some(64), false, 2.0, 100.0)
            .is_err()
    );
    assert_eq!(store.snapshot().unwrap(), before);
}

#[test]
fn terminal_unfilled_and_clipped_terminal_fill_remain_distinct() {
    let mut store = captured();
    let no_fill = store.register(1, &[]).unwrap();
    store.mark_terminal(no_fill).unwrap();
    assert_eq!(store.fill_basis(1).unwrap().average_fill_price(), None);
    let clipped = store.register(2, &[]).unwrap();
    store
        .observe_actual_fill(clipped, false, 7.0, 110.0)
        .unwrap();
    store.mark_terminal(clipped).unwrap();
    assert!(!store.lookup(2).unwrap().full_fill_reached);
    assert!(store.lookup(2).unwrap().terminal);
    assert_eq!(store.fill_basis(2).unwrap().quantity, 7.0);
    assert_eq!(
        store.fill_basis(2).unwrap().average_fill_price(),
        Some(110.0)
    );
}

#[test]
fn replacement_and_reused_primary_get_new_basis_without_rewriting_old_aliases() {
    let mut store = captured();
    let original = store.register(1, &[2, 3]).unwrap();
    store
        .observe_actual_fill(original, false, 4.0, 100.0)
        .unwrap();
    let old = store.fill_basis(3).unwrap();
    let replacement = store.register(4, &[1, 2]).unwrap();
    assert_eq!(store.fill_basis(1).unwrap().fill_count, 0);
    assert_eq!(store.fill_basis(3), Some(old));
    store
        .observe_actual_fill(replacement, true, 6.0, 110.0)
        .unwrap();
    assert_eq!(store.fill_basis(1).unwrap().quantity, 6.0);
    assert_eq!(store.fill_basis(3), Some(old));
    assert_eq!(store.fill_basis_for_revision(original.unwrap()), Some(old));
    store.register(4, &[1, 2]).unwrap();
    assert_eq!(store.fill_basis(4).unwrap().first_price, None);
    assert_eq!(store.fill_basis(3), Some(old));
}

#[test]
fn retry_abort_and_commit_restore_basis_alongside_revision_and_flags() {
    let mut store = captured();
    let first = store.register(1, &[2]).unwrap();
    store.observe_actual_fill(first, false, 4.0, 100.0).unwrap();
    let before = store.snapshot().unwrap();
    store.begin().unwrap();
    for _ in 0..2 {
        store.observe_actual_fill(first, true, 6.0, 110.0).unwrap();
        let next = store.register(3, &[1, 2]).unwrap();
        store.observe_actual_fill(next, false, 2.0, 120.0).unwrap();
        assert_eq!(store.fill_basis(1).unwrap().quantity, 2.0);
        assert!(store.snapshot().is_err());
        store.retry().unwrap();
        assert_eq!(store.fill_basis(1).unwrap().quantity, 4.0);
        assert!(store.fill_basis(3).is_none());
    }
    store.abort().unwrap();
    assert_eq!(store.snapshot().unwrap(), before);
    store.begin().unwrap();
    store.observe_actual_fill(first, true, 6.0, 110.0).unwrap();
    store.commit().unwrap();
    assert_eq!(
        store.fill_basis(1).unwrap().average_fill_price(),
        Some(106.0)
    );
}

#[test]
fn snapshots_are_detached_and_restore_requires_the_same_capture_profile() {
    let mut store = captured();
    let index = store.register(1, &[]).unwrap();
    store.observe_actual_fill(index, false, 4.0, 100.0).unwrap();
    let snapshot = store.snapshot().unwrap();
    store.observe_actual_fill(index, true, 6.0, 110.0).unwrap();
    let mut restored = captured();
    restored.restore_snapshot(&snapshot).unwrap();
    assert_eq!(restored.fill_basis(1).unwrap().quantity, 4.0);
    assert_eq!(store.fill_basis(1).unwrap().quantity, 10.0);
    let mut disabled = ParentOutcomeStoreV1::new(64);
    let before = disabled.snapshot().unwrap();
    assert!(disabled.restore_snapshot(&snapshot).is_err());
    assert_eq!(disabled.snapshot().unwrap(), before);
    let mut invalid = snapshot.clone();
    invalid.fill_basis.as_mut().unwrap().clear();
    let before = restored.snapshot().unwrap();
    assert!(restored.restore_snapshot(&invalid).is_err());
    invalid = snapshot.clone();
    invalid.fill_basis.as_mut().unwrap()[0] = BasisBitsV1::default();
    assert!(restored.restore_snapshot(&invalid).is_err());
    assert_eq!(restored.snapshot().unwrap(), before);
}

#[test]
fn clear_preserves_opt_in_and_safe_capacity_release_has_no_stale_basis() {
    let mut store = captured();
    for id in 0..16 {
        let index = store.register(id, &[]).unwrap();
        store.observe_actual_fill(index, true, 1.0, 100.0).unwrap();
    }
    assert!(store.set_fill_basis_capture(false).is_err());
    store.begin().unwrap();
    assert!(store.set_fill_basis_capture(true).is_err());
    store.clear();
    assert!(store.fill_basis_enabled());
    assert!(store.fill_basis(0).is_none());
    store.release_excess_capacity(0);
    assert_eq!(store.record_capacity(), 0);
    assert!(store.fill_basis.as_ref().unwrap().is_empty());
    store.set_fill_basis_capture(false).unwrap();
    assert!(store.fill_basis.is_none());
    store.set_fill_basis_capture(true).unwrap();
    let index = store.register(0, &[]).unwrap();
    store.observe_actual_fill(index, true, 2.0, 120.0).unwrap();
    assert_eq!(store.fill_basis(0).unwrap().quantity, 2.0);
    assert_eq!(store.fill_basis(0).unwrap().first_price, Some(120.0));
}
