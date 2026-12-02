//! Source-defined native witnesses; execution is admitted separately.
use super::*;
#[path = "atomic_test_support.rs"]
mod support;
use support::*;

fn command(action: PackageParentActionV1) -> PackageParentCommandV1 {
    PackageParentCommandV1 {
        command_id: 600,
        package_id: PACKAGE,
        account: ACCOUNT,
        expected_revision: 0,
        new_revision: 1,
        action,
    }
}
fn parent(action: PackageParentActionV1) -> PackageParentStateV1 {
    let mut p = PackageParentStateV1::new(10, PackagePolicyV1::ModeledRfq).unwrap();
    p.register(&command(action)).unwrap();
    p
}
fn configured(
    action: PackageParentActionV1,
    locus: AlgorithmLocusV1,
    submit: i64,
    duplicate: bool,
) -> CarrySessionV1 {
    parent_fixture(ParentFixture {
        command: command(action),
        locus,
        submit_latency: submit,
        duplicate,
        target_units: 10,
    })
}

#[test]
fn replacement_total_is_not_additional_and_preserves_original() {
    let mut p = parent(PackageParentActionV1::ReplaceTotal { target_units: 8 });
    assert!(p.apply(600, 5, false).unwrap());
    assert_eq!(
        (p.original_target_units, p.accepted_target_units, p.revision),
        (10, 8, 1)
    );
    assert_eq!(p.quantities(5, false).unwrap(), (3, 0));
    assert_eq!((p.known_revision, p.known_target_units), (0, 10));
}
#[test]
fn cancel_conserves_committed_and_terminal_unfilled_units() {
    let mut p = parent(PackageParentActionV1::Cancel);
    assert!(p.apply(600, 5, false).unwrap());
    assert_eq!(p.quantities(5, false).unwrap(), (0, 5));
    assert_eq!(p.accepted_target_units, 10);
}
#[test]
fn below_matched_is_business_rejection_without_revision_or_token_mutation() {
    let mut p = parent(PackageParentActionV1::ReplaceTotal { target_units: 4 });
    p.begin_attempt(1, 2, Some(77)).unwrap();
    assert!(!p.apply(600, 5, false).unwrap());
    assert_eq!(
        (p.revision, p.accepted_target_units, p.active_attempt),
        (0, 10, Some(1))
    );
    assert_eq!(p.commands[&600].reason, Some("PARENT_TOTAL_BELOW_MATCHED"));
}
#[test]
fn canceled_and_completed_parents_do_not_resurrect() {
    for canceled in [false, true] {
        let mut p = parent(PackageParentActionV1::ReplaceTotal { target_units: 20 });
        p.canceled = canceled;
        assert!(!p.apply(600, 5, !canceled).unwrap());
        assert_eq!((p.revision, p.accepted_target_units), (0, 10));
    }
}
#[test]
fn equal_to_matched_and_upward_total_have_exact_conservation() {
    for target in [5, 20] {
        let mut p = parent(PackageParentActionV1::ReplaceTotal {
            target_units: target,
        });
        assert!(p.apply(600, 5, false).unwrap());
        assert_eq!(p.quantities(5, false).unwrap(), (target - 5, 0));
    }
}
#[test]
fn registration_keeps_exact_retry_and_rejects_conflicting_payload() {
    let mut p = parent(PackageParentActionV1::Cancel);
    let mut c = command(PackageParentActionV1::Cancel);
    p.register(&c).unwrap();
    assert_eq!(p.commands.len(), 1);
    c.action = PackageParentActionV1::ReplaceTotal { target_units: 8 };
    assert_eq!(p.register(&c), Err(FinancialErrorV1::DuplicateConflict));
}
#[test]
fn invalid_successor_and_nonpositive_total_fail_before_registration() {
    let mut p = parent(PackageParentActionV1::Cancel);
    let before = p.clone();
    for (revision, target) in [(2, 8), (1, 0), (1, -1)] {
        let mut c = command(PackageParentActionV1::ReplaceTotal {
            target_units: target,
        });
        c.command_id = 601;
        c.new_revision = revision;
        assert!(p.register(&c).is_err());
        assert_eq!(p, before);
    }
}
#[test]
fn superseded_attempt_cannot_clear_new_token_and_keeps_old_receipt() {
    let mut p = parent(PackageParentActionV1::ReplaceTotal { target_units: 8 });
    p.begin_attempt(1, 2, Some(77)).unwrap();
    p.attempts.get_mut(&1).unwrap().committed = Some(true);
    assert!(p.apply(600, 2, false).unwrap());
    p.begin_attempt(2, 3, Some(78)).unwrap();
    assert!(!p.eligible_attempt(1));
    assert!(p.eligible_attempt(2));
    assert_eq!(p.attempts[&1].committed, Some(true));
    assert!(p.client_waiting());
    p.attempts.get_mut(&1).unwrap().delivered = true;
    assert!(!p.client_waiting());
}
#[test]
fn stale_revision_rejects_without_resetting_attempt_history() {
    let mut p = parent(PackageParentActionV1::ReplaceTotal { target_units: 8 });
    p.revision = 1;
    p.begin_attempt(9, 1, None).unwrap();
    assert!(!p.apply(600, 2, false).unwrap());
    assert_eq!(p.active_attempt, Some(9));
    assert_eq!(p.attempts.len(), 1);
    assert_eq!(p.commands[&600].reason, Some("PARENT_STALE_REVISION"));
}
#[test]
fn clone_isolation_and_invariant_failure_are_explicit() {
    let p = parent(PackageParentActionV1::Cancel);
    let mut next = p.clone();
    next.apply(600, 2, false).unwrap();
    assert!(!p.canceled);
    assert!(next.canceled);
    assert!(p.quantities(11, false).is_err());
    assert!(p.quantities(-1, false).is_err());
}
#[test]
fn native_receipts_do_not_generate_exchange_review_timers() {
    let mut s = configured(
        PackageParentActionV1::Cancel,
        AlgorithmLocusV1::Native,
        0,
        false,
    );
    s.advance_through(11).unwrap();
    let timers = orders(&s).package_timers.clone();
    s.advance_through(12).unwrap();
    assert_eq!(orders(&s).package_timers, timers);
    assert!(
        orders(&s).packages[&PACKAGE]
            .parent_control
            .as_ref()
            .unwrap()
            .attempts
            .values()
            .all(|a| a.delivered)
    );
    s.advance_through(25).unwrap();
    let timers = orders(&s).package_timers.clone();
    s.advance_through(26).unwrap();
    assert_eq!(orders(&s).package_timers, timers);
    assert!(
        orders(&s).packages[&PACKAGE]
            .parent_control
            .as_ref()
            .unwrap()
            .commands[&600]
            .delivered
    );
}

#[test]
fn actual_native_partial_cancel_preserves_money_and_quote_consumption() {
    let mut s = configured(
        PackageParentActionV1::Cancel,
        AlgorithmLocusV1::Native,
        0,
        false,
    );
    s.advance_through(19).unwrap();
    assert_eq!(orders(&s).packages[&PACKAGE].matched_units, 2);
    s.advance_through(23).unwrap();
    assert_eq!(orders(&s).packages[&PACKAGE].matched_units, 3);
    assert!(
        !orders(&s).packages[&PACKAGE]
            .parent_control
            .as_ref()
            .unwrap()
            .canceled
    );
    s.advance_through(24).unwrap();
    let financial = s.account.state().clone();
    s.advance_through(30).unwrap();
    assert_eq!(s.account.state(), &financial);
    let state = &orders(&s).packages[&PACKAGE];
    let p = state.parent_control.as_ref().unwrap();
    assert_eq!(
        (
            state.matched_units,
            p.revision,
            p.quantities(state.matched_units, state.stopped).unwrap()
        ),
        (3, 1, (0, 7))
    );
    assert!(p.commands[&600].delivered);
    assert_eq!(orders(&s).package_quotes[&79].remaining_units, 2);
}
#[test]
fn actual_native_total_replace_only_matches_remaining_target() {
    let mut s = configured(
        PackageParentActionV1::ReplaceTotal { target_units: 4 },
        AlgorithmLocusV1::Native,
        0,
        false,
    );
    s.advance_through(30).unwrap();
    let state = &orders(&s).packages[&PACKAGE];
    let p = state.parent_control.as_ref().unwrap();
    assert_eq!(state.matched_units, 4);
    assert_eq!(
        (
            p.original_target_units,
            p.accepted_target_units,
            p.quantities(4, state.stopped).unwrap()
        ),
        (10, 4, (0, 0))
    );
    assert_eq!(orders(&s).package_quotes[&79].remaining_units, 1);
}
#[test]
fn actual_below_filled_rejection_preserves_old_total() {
    let mut s = configured(
        PackageParentActionV1::ReplaceTotal { target_units: 2 },
        AlgorithmLocusV1::Native,
        0,
        false,
    );
    s.advance_through(30).unwrap();
    let state = &orders(&s).packages[&PACKAGE];
    let p = state.parent_control.as_ref().unwrap();
    assert_eq!(
        (state.matched_units, p.accepted_target_units, p.revision),
        (5, 10, 0)
    );
    assert_eq!(p.commands[&600].reason, Some("PARENT_TOTAL_BELOW_MATCHED"));
}
#[test]
fn actual_logical_retry_does_not_change_fills_fees_or_receipt_clocks() {
    let mut a = configured(
        PackageParentActionV1::Cancel,
        AlgorithmLocusV1::Native,
        0,
        false,
    );
    let mut b = configured(
        PackageParentActionV1::Cancel,
        AlgorithmLocusV1::Native,
        0,
        true,
    );
    a.advance_through(30).unwrap();
    b.advance_through(30).unwrap();
    assert_eq!(a.account.state(), b.account.state());
    let pa = orders(&a).packages[&PACKAGE]
        .parent_control
        .as_ref()
        .unwrap();
    let pb = orders(&b).packages[&PACKAGE]
        .parent_control
        .as_ref()
        .unwrap();
    assert_eq!(pa, pb);
    assert_eq!(pa.commands[&600].requested_at, Some(20));
}
#[test]
fn actual_client_queued_commit_after_cancel_is_superseded_without_quote_debit() {
    let mut s = configured(
        PackageParentActionV1::Cancel,
        AlgorithmLocusV1::Client,
        15,
        false,
    );
    s.advance_through(30).unwrap();
    let state = &orders(&s).packages[&PACKAGE];
    let p = state.parent_control.as_ref().unwrap();
    assert_eq!((state.matched_units, state.known_matched_units), (0, 0));
    assert!(p.canceled && p.known_canceled);
    assert_eq!(orders(&s).package_quotes[&QUOTE].remaining_units, 2);
    assert!(
        p.attempts
            .values()
            .all(|a| a.committed == Some(false) && a.delivered)
    );
    assert!(state.stopped);
    assert!(state.reason == Some("PARENT_CANCELED"));
}

#[test]
fn completed_physical_target_cannot_revive_before_its_client_feedback() {
    let mut s = parent_fixture(ParentFixture {
        command: command(PackageParentActionV1::ReplaceTotal { target_units: 4 }),
        locus: AlgorithmLocusV1::Client,
        submit_latency: 13,
        duplicate: false,
        target_units: 2,
    });
    s.advance_through(23).unwrap();
    let before = &orders(&s).packages[&PACKAGE];
    assert_eq!((before.matched_units, before.known_matched_units), (2, 0));
    s.advance_through(24).unwrap();
    let state = &orders(&s).packages[&PACKAGE];
    let p = state.parent_control.as_ref().unwrap();
    assert_eq!((p.accepted_target_units, p.revision), (2, 0));
    assert_eq!(p.commands[&600].reason, Some("PARENT_TERMINAL"));
    let financial = s.account.state().clone();
    s.advance_through(30).unwrap();
    let state = &orders(&s).packages[&PACKAGE];
    assert_eq!((state.matched_units, state.known_matched_units), (2, 2));
    assert_eq!(s.account.state(), &financial);
    assert_eq!(orders(&s).package_quotes[&79].remaining_units, 2);
    assert!(
        state
            .parent_control
            .as_ref()
            .unwrap()
            .attempts
            .values()
            .all(|a| a.delivered)
    );
}

#[test]
fn completed_target_rejection_does_not_depend_on_callers_terminal_flag() {
    let mut p = parent(PackageParentActionV1::ReplaceTotal { target_units: 20 });
    assert!(!p.apply(600, 10, false).unwrap());
    assert_eq!((p.accepted_target_units, p.revision), (10, 0));
}

#[test]
fn stopped_non_canceled_partial_has_terminal_not_eligible_remainder() {
    let p = parent(PackageParentActionV1::Cancel);
    assert!(!p.canceled);
    assert_eq!(p.quantities(3, true).unwrap(), (0, 7));
    assert_eq!(p.quantities(3, false).unwrap(), (7, 0));
}

#[test]
fn actual_deadline_remainder_is_consistent_across_retention_profiles() {
    let mut c = command(PackageParentActionV1::Cancel);
    c.expected_revision = 1;
    c.new_revision = 2;
    let mut s = parent_fixture(ParentFixture {
        command: c,
        locus: AlgorithmLocusV1::Native,
        submit_latency: 0,
        duplicate: false,
        target_units: 10,
    });
    s.advance_through(100).unwrap();
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let output = orders(&s).output(&s.account, retention, 100).unwrap();
        let state = &output.packages[0].state;
        let p = state.parent_control.as_ref().unwrap();
        assert!(state.stopped && !p.canceled);
        assert_eq!(
            p.quantities(state.matched_units, state.stopped).unwrap(),
            (0, 5)
        );
        assert_eq!(p.commands[&600].reason, Some("PARENT_STALE_REVISION"));
    }
}
