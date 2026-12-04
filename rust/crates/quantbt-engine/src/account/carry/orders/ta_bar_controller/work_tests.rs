//! Source-only controls; compilation and execution require separate admission.
use super::*;
use quantbt_domain::ids::TimestampNs;

#[test]
fn event_only_session_has_no_controller_work_sidecar() {
    let mut s = session(vec![], 100_000_000_000, false);
    assert!(s.bar_controller_actual_work_snapshot().is_none());
    s.advance_through(1).unwrap();
    assert!(s.bar_controller_actual_work_snapshot().is_none());
    assert!(!s.actual_work_snapshot().bar_controller_contract);
}

#[test]
fn configured_before_future_open_has_bound_identity_and_known_zero_work() {
    let mut s = session(vec![open(10, 0, 10000, 0, 0)], 100_000_000_000, true);
    s.advance_through(1).unwrap();
    let legacy = s.actual_work_snapshot();
    let clock = s.clock.clone();
    let state = s.account.state().clone();
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(work.schema_version, 1);
    assert_eq!(
        work.unit,
        "native_bar_controller_completed_ohlc_range_phases_v1"
    );
    assert_eq!(work.account_owner, legacy.account_owner);
    assert_eq!(work.account_generation, legacy.account_generation);
    assert!(work.request_declares_controller && work.configured && work.controller_state_present);
    assert_eq!(work.policy_id, Some(POLICY));
    assert_eq!(work.policy_account, Some(A.0));
    assert_eq!(work.symbol, Some(2));
    assert_eq!(work.instrument, Some(I.0));
    assert_eq!(
        (work.open_dispatch_attempts, work.range_dispatch_attempts),
        (Some(0), Some(0))
    );
    assert_eq!(
        (
            work.opened_bar_phases,
            work.started_range_phases,
            work.completed_range_phases
        ),
        (Some(0), Some(0), Some(0))
    );
    assert_eq!(
        (
            work.duplicate_open_dispatches,
            work.duplicate_range_dispatches
        ),
        (Some(0), Some(0))
    );
    assert_eq!(
        (
            work.last_open_bar_id,
            work.last_range_bar_id,
            work.last_completed_bar_id
        ),
        (None, None, None)
    );
    assert_eq!((work.failed_event, work.uncertain_event), (None, None));
    assert!(work.capture_complete);
    let again = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(again.completed_range_phases, Some(0));
    assert_eq!(s.actual_work_snapshot(), legacy);
    assert_eq!(s.clock, clock);
    assert_eq!(s.account.state(), &state);
}

#[test]
fn flat_open_and_range_complete_one_phase_without_commands_or_fills() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 9900, 10200, 0),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    let opened = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (opened.open_dispatch_attempts, opened.opened_bar_phases),
        (Some(1), Some(1))
    );
    assert_eq!(
        (
            opened.range_dispatch_attempts,
            opened.started_range_phases,
            opened.completed_range_phases
        ),
        (Some(0), Some(0), Some(0))
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (work.open_dispatch_attempts, work.range_dispatch_attempts),
        (Some(1), Some(1))
    );
    assert_eq!(
        (
            work.opened_bar_phases,
            work.started_range_phases,
            work.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(
        (
            work.last_open_bar_id,
            work.last_range_bar_id,
            work.last_completed_bar_id
        ),
        (Some(0), Some(0), Some(0))
    );
    assert!(work.capture_complete);
    assert_eq!(s.actual_work_snapshot().commands.total(), Some(0));
    assert_eq!(s.actual_work_snapshot().original_nonzero_fills, Some(0));
    assert_eq!(lots(&s), 0);
}

#[test]
fn deferred_range_ioc_completes_at_terminal_processing_not_staging() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 1, 1000),
            range(11, 0, 10000, 12500, 8500, 10000, 200),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    assert_eq!(lots(&s), 1000);
    let at = BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1;
    s.clock.seal_through(TimestampNs(at)).unwrap();
    let node = s.clock.pop_next().unwrap().unwrap();
    assert_eq!(node.id.0, 11);
    s.dispatch_node(&node).unwrap();
    let staged = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (
            staged.range_dispatch_attempts,
            staged.started_range_phases,
            staged.completed_range_phases
        ),
        (Some(1), Some(1), Some(0))
    );
    assert_eq!(staged.last_range_bar_id, Some(0));
    assert_eq!(staged.last_completed_bar_id, None);
    assert!(
        s.bar_controller_snapshot()
            .unwrap()
            .pending_order_id
            .is_some()
    );
    assert_eq!(lots(&s), 1000);
    assert_eq!(s.actual_work_snapshot().commands.bar_controller, Some(2));
    // Drain the same admitted frontier through the ordinary dispatch boundary.
    while let Some(node) = s.clock.pop_next().unwrap() {
        s.dispatch_node(&node).unwrap();
    }
    let completed = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (
            completed.started_range_phases,
            completed.completed_range_phases
        ),
        (Some(1), Some(1))
    );
    assert_eq!(completed.last_completed_bar_id, Some(0));
    assert!(completed.capture_complete);
    assert!(
        s.bar_controller_snapshot()
            .unwrap()
            .pending_order_id
            .is_none()
    );
    assert_eq!(lots(&s), 800);
    assert_eq!(s.actual_work_snapshot().original_nonzero_fills, Some(2));
    s.advance_through(at).unwrap();
    assert_eq!(
        s.bar_controller_actual_work_snapshot()
            .unwrap()
            .completed_range_phases,
        Some(1)
    );
}

#[test]
fn identical_dispatch_retries_add_attempts_but_not_unique_phases() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 0, 0),
            open(12, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 9900, 10200, 0),
            range(13, 0, 10000, 10500, 9900, 10200, 0),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    let opened = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (
            opened.open_dispatch_attempts,
            opened.opened_bar_phases,
            opened.duplicate_open_dispatches
        ),
        (Some(2), Some(1), Some(1))
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (work.open_dispatch_attempts, work.range_dispatch_attempts),
        (Some(2), Some(2))
    );
    assert_eq!(
        (
            work.opened_bar_phases,
            work.started_range_phases,
            work.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(
        (
            work.duplicate_open_dispatches,
            work.duplicate_range_dispatches
        ),
        (Some(1), Some(1))
    );
    assert_eq!(
        (
            work.last_open_bar_id,
            work.last_range_bar_id,
            work.last_completed_bar_id
        ),
        (Some(0), Some(0), Some(0))
    );
    assert!(work.capture_complete);
    assert_eq!(s.actual_work_snapshot().commands.total(), Some(0));
}

#[test]
fn invalid_range_retains_dispatch_attempt_and_completed_prefix_without_installation() {
    let mut first = session(
        vec![
            open(10, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 0, 10200, 0),
        ],
        100_000_000_000,
        true,
    );
    assert_eq!(
        first.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1),
        Err(FinancialErrorV1::InvalidInput(
            "bar controller range OHLC/capacity"
        ))
    );
    let uninstalled = first.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (
            uninstalled.range_dispatch_attempts,
            uninstalled.started_range_phases,
            uninstalled.completed_range_phases
        ),
        (Some(1), Some(0), Some(0))
    );
    assert_eq!(
        (
            uninstalled.last_range_bar_id,
            uninstalled.last_completed_bar_id
        ),
        (None, None)
    );
    assert_eq!(
        (uninstalled.failed_event, uninstalled.uncertain_event),
        (Some(11), None)
    );
    let hour = BAR_HOUR_NS_V1 as u64;
    let mut s = session(
        vec![
            open(10, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 9900, 10200, 0),
            open(12, hour, 10000, 0, 0),
            range(13, hour, 10000, 10500, 0, 10200, 0),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_OPEN_DELAY_NS_V1)
        .unwrap();
    let prefix = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (
            prefix.range_dispatch_attempts,
            prefix.started_range_phases,
            prefix.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(
        s.advance_through(2 * BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1),
        Err(FinancialErrorV1::InvalidInput(
            "bar controller range OHLC/capacity"
        ))
    );
    let failed = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        failed.range_dispatch_attempts,
        Some(prefix.range_dispatch_attempts.unwrap() + 1)
    );
    assert_eq!(failed.started_range_phases, prefix.started_range_phases);
    assert_eq!(failed.completed_range_phases, prefix.completed_range_phases);
    assert_eq!(
        (failed.open_dispatch_attempts, failed.opened_bar_phases),
        (Some(2), Some(2))
    );
    assert_eq!(failed.last_open_bar_id, Some(hour));
    assert_eq!(
        (failed.last_range_bar_id, failed.last_completed_bar_id),
        (Some(0), Some(0))
    );
    assert_eq!(failed.failed_event, Some(13));
    assert_eq!(failed.uncertain_event, None);
    assert!(failed.configured && failed.controller_state_present);
    assert_eq!(s.actual_work_snapshot().commands.total(), Some(0));
}

#[test]
fn score_and_audit_retention_observe_the_same_controller_work() {
    let tape = vec![
        open(10, 0, 10000, 1, 1000),
        range(11, 0, 10000, 12500, 8500, 10000, 200),
    ];
    let mut audit = session_with_retention(
        tape.clone(),
        100_000_000_000,
        true,
        FinancialRetentionV1::Audit,
    );
    let mut score =
        session_with_retention(tape, 100_000_000_000, true, FinancialRetentionV1::Score);
    let at = BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1;
    audit.advance_through(at).unwrap();
    score.advance_through(at).unwrap();
    let a = audit.bar_controller_actual_work_snapshot().unwrap();
    let b = score.bar_controller_actual_work_snapshot().unwrap();
    assert_ne!(a.account_owner, b.account_owner);
    assert_eq!(
        (a.open_dispatch_attempts, a.range_dispatch_attempts),
        (Some(1), Some(1))
    );
    assert_eq!(
        (a.open_dispatch_attempts, a.range_dispatch_attempts),
        (b.open_dispatch_attempts, b.range_dispatch_attempts)
    );
    assert_eq!(
        (
            a.opened_bar_phases,
            a.started_range_phases,
            a.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(
        (
            a.opened_bar_phases,
            a.started_range_phases,
            a.completed_range_phases
        ),
        (
            b.opened_bar_phases,
            b.started_range_phases,
            b.completed_range_phases
        )
    );
    assert_eq!(
        (a.duplicate_open_dispatches, a.duplicate_range_dispatches),
        (b.duplicate_open_dispatches, b.duplicate_range_dispatches)
    );
    assert_eq!(
        (
            a.last_open_bar_id,
            a.last_range_bar_id,
            a.last_completed_bar_id
        ),
        (
            b.last_open_bar_id,
            b.last_range_bar_id,
            b.last_completed_bar_id
        )
    );
    assert_eq!(
        (a.policy_id, a.policy_account, a.symbol, a.instrument),
        (b.policy_id, b.policy_account, b.symbol, b.instrument)
    );
    assert!(a.capture_complete && b.capture_complete);
    assert_eq!(audit.account.state(), score.account.state());
    assert_eq!(
        audit.actual_work_snapshot().commands,
        score.actual_work_snapshot().commands
    );
    assert_eq!(
        audit.actual_work_snapshot().original_nonzero_fills,
        score.actual_work_snapshot().original_nonzero_fills
    );
    let retained = audit.bar_controller_snapshot().unwrap();
    let omitted = score.bar_controller_snapshot().unwrap();
    assert!(retained.audit_available && !retained.audit.is_empty());
    assert!(!omitted.audit_available && omitted.audit.is_empty());
    assert!(omitted.audit_dropped > 0);
}

#[test]
fn checkpoint_inherits_prefix_under_new_owner_and_isolates_future_suffix() {
    let hour = BAR_HOUR_NS_V1 as u64;
    let mut s = session(
        vec![
            open(10, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 9900, 10200, 0),
            open(12, hour, 10200, 0, 0),
            range(13, hour, 10200, 10600, 10000, 10300, 0),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let prefix = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(prefix.completed_range_phases, Some(1));
    let mut fork = s.checkpoint().unwrap();
    let inherited = fork.bar_controller_actual_work_snapshot().unwrap();
    assert_ne!(inherited.account_owner, prefix.account_owner);
    let fork_legacy = fork.actual_work_snapshot();
    assert_eq!(inherited.account_owner, fork_legacy.account_owner);
    assert_eq!(inherited.account_generation, fork_legacy.account_generation);
    assert_eq!(
        (
            inherited.open_dispatch_attempts,
            inherited.range_dispatch_attempts
        ),
        (Some(1), Some(1))
    );
    assert_eq!(
        (
            inherited.opened_bar_phases,
            inherited.started_range_phases,
            inherited.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(inherited.last_completed_bar_id, Some(0));
    fork.advance_through(2 * BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let suffix = fork.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(suffix.account_owner, inherited.account_owner);
    assert_eq!(
        (
            suffix.open_dispatch_attempts,
            suffix.range_dispatch_attempts
        ),
        (Some(2), Some(2))
    );
    assert_eq!(
        (
            suffix.opened_bar_phases,
            suffix.started_range_phases,
            suffix.completed_range_phases
        ),
        (Some(2), Some(2), Some(2))
    );
    assert_eq!(
        (
            suffix.last_open_bar_id,
            suffix.last_range_bar_id,
            suffix.last_completed_bar_id
        ),
        (Some(hour), Some(hour), Some(hour))
    );
    let parent = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(parent.account_owner, prefix.account_owner);
    assert_eq!(parent.account_generation, prefix.account_generation);
    assert_eq!(
        (
            parent.open_dispatch_attempts,
            parent.range_dispatch_attempts
        ),
        (Some(1), Some(1))
    );
    assert_eq!(
        (
            parent.opened_bar_phases,
            parent.started_range_phases,
            parent.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(parent.last_completed_bar_id, Some(0));
    assert!(parent.capture_complete && inherited.capture_complete && suffix.capture_complete);
}

#[test]
fn ordinary_post_install_failure_keeps_installed_work_and_does_not_claim_completion() {
    let mut s = session(vec![open(10, 0, 10000, 0, 0)], 100_000_000_000, true);
    s.advance_through(1).unwrap();
    s.frame.instrument_marks[0] = None;
    assert!(s.advance_through(BAR_OPEN_DELAY_NS_V1).is_err());
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(work.open_dispatch_attempts, Some(1));
    assert_eq!(work.opened_bar_phases, Some(1));
    assert_eq!(work.completed_range_phases, Some(0));
    assert!(work.configured && work.controller_state_present && work.capture_complete);
    assert_eq!(work.failed_event, Some(10));
    assert_eq!(work.uncertain_event, None);
    assert_eq!(s.actual_work_snapshot().original_nonzero_fills, Some(0));
}

#[test]
fn panic_losing_taken_controller_state_preserves_external_counter_prefix_but_not_completeness() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 9900, 10200, 0),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let saved = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(saved.completed_range_phases, Some(1));
    let failed = s.guarded_dispatch(900, |session| -> FinancialResult<()> {
        let _taken = session.bar_controller.take();
        panic!("registered controller custody fault");
    });
    assert_eq!(failed, Err(FinancialErrorV1::CommittedOutputIncomplete));
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(work.open_dispatch_attempts, saved.open_dispatch_attempts);
    assert_eq!(work.completed_range_phases, saved.completed_range_phases);
    assert!(work.configured && !work.controller_state_present && !work.capture_complete);
    assert_eq!(work.failed_event, Some(900));
    assert_eq!(work.uncertain_event, Some(900));
}

#[test]
fn zero_fill_rejected_range_ioc_still_completes_the_unique_range() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 1, 1),
            range(11, 0, 10000, 12500, 8500, 10000, 1),
        ],
        100_000_000_000,
        true,
    );
    // Declare a two-lot minimum before any fixture event is dispatched.
    if let CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) =
        &mut s.economic.get_mut(&1).unwrap().action
    {
        instruments[0].minimum_lots = 2;
    }
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    assert_eq!(lots(&s), 1); // A legal 1000-lot demand received a one-lot partial fill.
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (work.started_range_phases, work.completed_range_phases),
        (Some(1), Some(1))
    );
    assert_eq!(work.last_completed_bar_id, Some(0));
    assert_eq!(lots(&s), 1); // The one-lot close demand is below the declared minimum.
    assert_eq!(s.actual_work_snapshot().commands.bar_controller, Some(2));
    assert_eq!(s.actual_work_snapshot().original_nonzero_fills, Some(1));
    assert!(
        s.bar_controller_snapshot()
            .unwrap()
            .pending_order_id
            .is_none()
    );
    assert!(s.bar_controller_snapshot().unwrap().residual_exit_latched);
    assert!(work.capture_complete);
}

#[test]
fn positioned_zero_capacity_range_completes_processing_without_an_exit_submission() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 1, 1000),
            range(11, 0, 10000, 12500, 8500, 10000, 0),
        ],
        100_000_000_000,
        true,
    );
    s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(
        (
            work.opened_bar_phases,
            work.started_range_phases,
            work.completed_range_phases
        ),
        (Some(1), Some(1), Some(1))
    );
    assert_eq!(lots(&s), 1000);
    assert_eq!(s.actual_work_snapshot().commands.bar_controller, Some(1));
    assert_eq!(s.actual_work_snapshot().original_nonzero_fills, Some(1));
    assert!(s.bar_controller_snapshot().unwrap().residual_exit_latched);
    assert!(work.capture_complete);
}

#[test]
fn conflicting_retry_records_attempt_not_duplicate_or_another_range() {
    let mut s = session(
        vec![
            open(10, 0, 10000, 0, 0),
            range(11, 0, 10000, 10500, 9900, 10200, 0),
            range(12, 0, 10000, 10600, 9900, 10200, 0),
        ],
        100_000_000_000,
        true,
    );
    assert_eq!(
        s.advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    let work = s.bar_controller_actual_work_snapshot().unwrap();
    assert_eq!(work.range_dispatch_attempts, Some(2));
    assert_eq!(work.duplicate_range_dispatches, Some(0));
    assert_eq!(
        (work.started_range_phases, work.completed_range_phases),
        (Some(1), Some(1))
    );
    assert_eq!(work.failed_event, Some(12));
    assert_eq!(work.uncertain_event, None);
    assert!(work.capture_complete);
}
