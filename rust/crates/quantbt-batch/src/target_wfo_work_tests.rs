//! Synthetic producer/transport tests: no market, account, or execution engine.

use std::panic::{AssertUnwindSafe, catch_unwind};

use super::*;

fn identity(audit: bool) -> TargetWfoWorkIdentityV1 {
    TargetWfoWorkIdentityV1 {
        runtime_id: 7,
        runtime_generation: 3,
        plan_fingerprint: [1; 32],
        intent_fingerprint: [2; 32],
        audit,
        route: ExecutionWorkRouteV1::DirectTarget,
    }
}

fn observed(row: &mut TargetWfoRowWorkV1, succeeded: bool) {
    observed_route(row, ExecutionWorkRouteV1::DirectTarget, succeeded);
}

fn observed_route(row: &mut TargetWfoRowWorkV1, route: ExecutionWorkRouteV1, succeeded: bool) {
    row.bind_request([3; 32]);
    {
        let mut run = row.probe().begin(route, [3; 32]).unwrap();
        let probe = run.probe();
        probe.record_account_start();
        probe.enter_scoring_bar(0);
        probe.complete_scoring_bar(0, true);
        probe.enter_scoring_bar(1);
        probe.record_commands(3);
        probe.record_fills(2);
        if succeeded {
            probe.complete_scoring_bar(1, false);
        }
        run.finish(succeeded);
    }
    let snapshot = row.snapshot();
    row.native(snapshot);
}

#[test]
fn known_nonexecutions_retain_the_full_roster_without_native_requests() {
    let capture = TargetWfoWorkCaptureV1::new(3).unwrap();
    let call = capture
        .begin(identity(false), vec![(11, 20), (22, 20), (33, 20)])
        .unwrap();
    for (ordinal, outcome) in [
        TargetWfoWorkOutcomeV1::ConstructionFailed,
        TargetWfoWorkOutcomeV1::QueuedCanceled,
        TargetWfoWorkOutcomeV1::DeadlineExceeded,
    ]
    .into_iter()
    .enumerate()
    {
        call.row(ordinal).nonexecution(outcome);
    }
    call.map_outputs([(11, 20), (22, 20), (33, 20)].into_iter());
    let snapshot = call.finish(true);
    assert!(snapshot.capture_complete);
    assert_eq!(snapshot.received_rows(), 3);
    assert!(snapshot.rows.iter().all(|row| {
        row.request_fingerprint.is_none()
            && row.native_work.is_none()
            && row.outcome.unwrap().nonexecution()
    }));
}

#[test]
fn physical_ordinals_survive_candidate_sorted_output_mapping() {
    let capture = TargetWfoWorkCaptureV1::new(4).unwrap();
    let call = capture
        .begin(
            identity(false),
            vec![(22, 20), (11, 20), (22, 10), (11, 10)],
        )
        .unwrap();
    for ordinal in 0..4 {
        observed(&mut call.row(ordinal), true);
    }
    call.map_outputs([(11, 10), (11, 20), (22, 10), (22, 20)].into_iter());
    let snapshot = call.finish(true);
    assert!(snapshot.capture_complete);
    assert_eq!(
        snapshot
            .rows
            .iter()
            .map(|row| row.output_ordinal)
            .collect::<Vec<_>>(),
        vec![Some(3), Some(1), Some(2), Some(0)]
    );
    assert!(
        snapshot
            .rows
            .iter()
            .all(|row| row.native_work.as_ref().unwrap().account_starts == Some(1))
    );
}

#[test]
fn repeated_score_and_selected_audit_are_distinct_physical_invocations() {
    let score_capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    let score_call = score_capture
        .begin(identity(false), vec![(22, 20)])
        .unwrap();
    observed(&mut score_call.row(0), true);
    score_call.map_outputs([(22, 20)].into_iter());
    let score = score_call.finish(true);
    let audit_capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    let audit_call = audit_capture.begin(identity(true), vec![(22, 20)]).unwrap();
    observed(&mut audit_call.row(0), true);
    audit_call.map_outputs([(22, 20)].into_iter());
    let audit = audit_call.finish(true);
    assert_ne!(score.call_id, audit.call_id);
    assert!(!score.identity.audit && audit.identity.audit);
    assert_eq!(score.rows[0].native_work, audit.rows[0].native_work);
    assert_eq!(score_capture.snapshot().unwrap(), score);
    assert!(
        score_capture
            .begin(identity(false), vec![(22, 20)])
            .is_err()
    );
}

#[test]
fn failed_account_keeps_committed_work_and_incomplete_bar_frontier() {
    let capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    let call = capture.begin(identity(false), vec![(11, 20)]).unwrap();
    observed(&mut call.row(0), false);
    let snapshot = call.finish(false);
    let probe = snapshot.rows[0].native_work.as_ref().unwrap();
    assert!(snapshot.capture_complete);
    assert_eq!(probe.status, ExecutionWorkStatusV1::Failed);
    assert_eq!(
        (probe.account_starts, probe.commands, probe.fills),
        (Some(1), Some(3), Some(2))
    );
    assert_eq!(
        (probe.last_entered_bar, probe.last_completed_bar),
        (Some(1), Some(0))
    );
    assert_eq!(
        (probe.entered_scoring_bars, probe.scored_bars),
        (Some(2), Some(1))
    );
    assert_eq!(snapshot.rows[0].output_ordinal, None);
}

#[test]
fn abandoned_batch_preserves_received_prefix_and_unknown_tail() {
    let capture = TargetWfoWorkCaptureV1::new(3).unwrap();
    {
        let call = capture
            .begin(identity(false), vec![(11, 20), (22, 20), (33, 20)])
            .unwrap();
        observed(&mut call.row(0), true);
        call.row(1)
            .nonexecution(TargetWfoWorkOutcomeV1::ConstructionFailed);
    }
    let snapshot = capture.snapshot().unwrap();
    assert_eq!(snapshot.call_status, "ABANDONED");
    assert_eq!(snapshot.received_rows(), 2);
    assert!(!snapshot.capture_complete);
    assert_eq!(
        snapshot.rows[0].native_work.as_ref().unwrap().fills,
        Some(2)
    );
    assert!(!snapshot.rows[2].received);
    assert!(snapshot.rows[2].native_work.is_none() && snapshot.rows[2].outcome.is_none());
}

#[test]
fn unwind_retains_started_native_prefix_without_exposing_unstarted_rows() {
    let capture = TargetWfoWorkCaptureV1::new(2).unwrap();
    let result = catch_unwind(AssertUnwindSafe(|| {
        let call = capture
            .begin(identity(false), vec![(11, 20), (22, 20)])
            .unwrap();
        let mut row = call.row(0);
        row.bind_request([3; 32]);
        let mut run = row
            .probe()
            .begin(ExecutionWorkRouteV1::DirectTarget, [3; 32])
            .unwrap();
        run.probe().record_account_start();
        run.probe().enter_scoring_bar(0);
        run.probe().record_commands(4);
        run.probe().record_fills(2);
        panic!("synthetic owner unwind");
    }));
    assert!(result.is_err());
    let snapshot = capture.snapshot().unwrap();
    assert_eq!(snapshot.call_status, "UNWOUND");
    let probe = snapshot.rows[0].native_work.as_ref().unwrap();
    assert_eq!(probe.status, ExecutionWorkStatusV1::Unwound);
    assert_eq!(
        (probe.account_starts, probe.commands, probe.fills),
        (Some(1), Some(4), Some(2))
    );
    assert!(!probe.capture_complete && !snapshot.capture_complete);
    assert!(!snapshot.rows[1].received && snapshot.rows[1].native_work.is_none());
}

#[test]
fn one_capture_allows_only_one_concurrent_invocation_owner() {
    let capture = std::sync::Arc::new(TargetWfoWorkCaptureV1::new(1).unwrap());
    let barrier = std::sync::Arc::new(std::sync::Barrier::new(2));
    let threads = (0..2)
        .map(|_| {
            let capture = capture.clone();
            let barrier = barrier.clone();
            std::thread::spawn(move || {
                let call = capture.begin(identity(false), vec![(11, 20)]);
                let admitted = call.is_ok();
                barrier.wait();
                if let Ok(call) = call {
                    call.finish(false);
                }
                admitted
            })
        })
        .collect::<Vec<_>>();
    assert_eq!(
        threads
            .into_iter()
            .map(|thread| thread.join().unwrap())
            .filter(|admitted| *admitted)
            .count(),
        1
    );
    assert_eq!(capture.snapshot().unwrap().rows.len(), 1);
}

#[test]
fn checked_overflow_keeps_other_known_native_counts() {
    let capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    let call = capture.begin(identity(false), vec![(11, 20)]).unwrap();
    {
        let mut row = call.row(0);
        row.bind_request([3; 32]);
        let mut run = row
            .probe()
            .begin(ExecutionWorkRouteV1::DirectTarget, [3; 32])
            .unwrap();
        run.probe().record_account_start();
        run.probe().record_commands(u64::MAX);
        run.probe().record_commands(1);
        run.probe().record_fills(2);
        run.finish(false);
    }
    let snapshot = call.finish(false);
    let probe = snapshot.rows[0].native_work.as_ref().unwrap();
    assert_eq!(probe.commands, None);
    assert_eq!(probe.fills, Some(2));
    assert!(!snapshot.capture_complete);
}

#[test]
fn capacity_and_duplicate_roster_fail_before_any_publication() {
    let capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    assert!(
        capture
            .begin(identity(false), vec![(11, 20), (22, 20)])
            .is_err()
    );
    assert!(capture.snapshot().is_err());
    let duplicate = TargetWfoWorkCaptureV1::new(2).unwrap();
    assert!(
        duplicate
            .begin(identity(false), vec![(11, 20), (11, 20)])
            .is_err()
    );
    assert!(duplicate.snapshot().is_err());
}

#[test]
fn duplicate_publication_invalidates_without_overwriting_the_first_prefix() {
    let capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    let call = capture.begin(identity(false), vec![(11, 20)]).unwrap();
    observed(&mut call.row(0), false);
    call.row(0)
        .nonexecution(TargetWfoWorkOutcomeV1::QueuedCanceled);
    let snapshot = call.finish(false);
    assert_eq!(snapshot.invalid_reason, Some("DUPLICATE_ROW_PUBLICATION"));
    assert_eq!(
        snapshot.rows[0].outcome,
        Some(TargetWfoWorkOutcomeV1::NativeFailed)
    );
    assert_eq!(
        snapshot.rows[0].native_work.as_ref().unwrap().fills,
        Some(2)
    );
    assert!(!snapshot.capture_complete);
}

#[test]
fn missing_output_mapping_cannot_certify_a_returned_batch() {
    let capture = TargetWfoWorkCaptureV1::new(1).unwrap();
    let call = capture.begin(identity(false), vec![(11, 20)]).unwrap();
    observed(&mut call.row(0), true);
    let snapshot = call.finish(true);
    assert!(!snapshot.capture_complete);
    assert!(
        snapshot.rows[0]
            .native_work
            .as_ref()
            .unwrap()
            .capture_complete
    );
}

#[test]
fn detached_worker_sinks_preserve_generic_route_units_and_release_state() {
    let capture = TargetWfoWorkCaptureV1::new(2).unwrap();
    let mut request = identity(false);
    request.route = ExecutionWorkRouteV1::GenericExecution;
    let call = capture.begin(request, vec![(22, 20), (11, 20)]).unwrap();
    let handles = (0..2)
        .map(|ordinal| {
            let sink = call.sink();
            std::thread::spawn(move || {
                observed_route(
                    &mut sink.row(ordinal),
                    ExecutionWorkRouteV1::GenericExecution,
                    true,
                )
            })
        })
        .collect::<Vec<_>>();
    for handle in handles {
        handle.join().unwrap();
    }
    call.map_outputs([(11, 20), (22, 20)].into_iter());
    let snapshot = call.finish(true);
    assert!(snapshot.capture_complete);
    assert_eq!(Arc::strong_count(&capture.state), 1);
    for row in &snapshot.rows {
        let probe = row.native_work.as_ref().unwrap();
        assert_eq!(
            probe.scoring_unit,
            Some(ExecutionWorkRouteV1::GenericExecution.scoring_unit())
        );
        assert_eq!((probe.commands, probe.fills), (Some(3), Some(2)));
    }
}

#[test]
fn late_worker_publication_cannot_reopen_a_frozen_unknown_tail() {
    let capture = TargetWfoWorkCaptureV1::new(2).unwrap();
    let call = capture
        .begin(identity(false), vec![(11, 20), (22, 20)])
        .unwrap();
    let sink = call.sink();
    observed(&mut call.row(0), true);
    let snapshot = call.finish(false);
    sink.row(1)
        .nonexecution(TargetWfoWorkOutcomeV1::QueuedCanceled);
    assert_eq!(capture.snapshot().unwrap(), snapshot);
    assert!(!snapshot.rows[1].received && !snapshot.capture_complete);
}
