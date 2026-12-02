//! Original worker/fold runner observation; no alternate financial executor.

use super::tests::{native_wfo_batch, native_wfo_plan, template};
use super::*;

fn assert_row_bits(left: &WfoCandidateMetricRowV2, right: &WfoCandidateMetricRowV2) {
    assert_eq!(
        (
            left.candidate_id,
            left.fold_id,
            left.scenario_id,
            left.status
        ),
        (
            right.candidate_id,
            right.fold_id,
            right.scenario_id,
            right.status
        )
    );
    let values = |row: &WfoCandidateMetricRowV2| {
        [
            row.final_equity,
            row.fold_return,
            row.fold_sharpe,
            row.fold_sortino,
            row.max_drawdown,
            row.turnover,
            row.total_fee,
            row.total_funding,
            row.fill_rate,
        ]
        .map(f64::to_bits)
    };
    assert_eq!(values(left), values(right));
    assert_eq!(
        (
            left.fill_count,
            left.rejected_count,
            left.liquidated,
            left.request_fingerprint,
            left.terminal_fingerprint,
            left.error_slot
        ),
        (
            right.fill_count,
            right.rejected_count,
            right.liquidated,
            right.request_fingerprint,
            right.terminal_fingerprint,
            right.error_slot
        )
    );
}

fn plan_with_budget(budget: RuntimeBudgetV1) -> Arc<NativeWfoPlanV2> {
    Arc::new(
        NativeWfoPlanV2::new(
            template(),
            native_wfo_plan(1).folds().to_vec(),
            PreparedWfoIntentKindV2::StrategyIrSignal,
            WfoOptimizerScheduleV1::FixedMatrix,
            budget,
        )
        .unwrap(),
    )
}

#[test]
fn signal_wfo_observation_preserves_all_financial_bits_across_worker_plans() {
    for workers in [1, 3] {
        let off = NativeWfoRuntimeV2::new(native_wfo_plan(workers)).unwrap();
        let on = NativeWfoRuntimeV2::new(native_wfo_plan(workers)).unwrap();
        let batch = native_wfo_batch();
        let baseline = off.score(batch.clone()).unwrap();
        let capture = TargetWfoWorkCaptureV1::new(6).unwrap();
        let observed = on.score_observed(batch, &capture).unwrap();
        assert!(baseline.signal_actual_work.is_none());
        for (left, right) in baseline.rows.iter().zip(&observed.rows) {
            assert_row_bits(left, right);
        }
        assert_eq!(baseline.plan_fingerprint, observed.plan_fingerprint);
        assert_eq!(baseline.intent_fingerprint, observed.intent_fingerprint);
        assert_eq!(baseline.errors, observed.errors);
        assert_eq!(baseline.errors_dropped, observed.errors_dropped);
        assert_eq!(baseline.intent_ingest_bytes, observed.intent_ingest_bytes);
        let work = capture.snapshot().unwrap();
        assert!(work.capture_complete);
        assert_eq!(work.received_rows(), 6);
        assert_eq!(work.identity.route, ExecutionWorkRouteV1::GenericExecution);
        assert_eq!(work.identity.runtime_id, on.work_runtime_id().unwrap());
        assert_eq!(observed.signal_actual_work.as_ref().unwrap(), &work);
        for row in &work.rows {
            let physical = row.native_work.as_ref().unwrap();
            let output = &observed.rows[row.output_ordinal.unwrap()];
            assert_eq!(physical.account_starts, Some(1));
            assert_eq!(
                physical.scoring_unit,
                Some(ExecutionWorkRouteV1::GenericExecution.scoring_unit())
            );
            assert_eq!(
                (
                    physical.entered_scoring_bars,
                    physical.scored_bars,
                    physical.opening_baseline_observations
                ),
                (Some(2), Some(2), Some(1))
            );
            assert_eq!(physical.fills, Some(output.fill_count));
            assert_eq!(row.request_fingerprint, Some(output.request_fingerprint));
        }
        off.close().unwrap();
        on.close().unwrap();
    }
}

#[test]
fn signal_selected_audit_has_its_own_capture_and_actual_account_population() {
    let runtime = NativeWfoRuntimeV2::new(native_wfo_plan(1)).unwrap();
    let batch = native_wfo_batch();
    let score_capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    let score = runtime
        .score_observed(batch.clone(), &score_capture)
        .unwrap();
    let audit_capture = TargetWfoWorkCaptureV1::new(2).unwrap();
    let audit = runtime
        .audit_selected_observed(batch, &[202], score.intent_fingerprint, &audit_capture)
        .unwrap();
    let snapshot = audit_capture.snapshot().unwrap();
    assert!(snapshot.capture_complete && snapshot.identity.audit);
    assert_eq!(snapshot.received_rows(), 2);
    assert_ne!(snapshot.call_id, score_capture.snapshot().unwrap().call_id);
    for row in &audit.rows {
        let original = score
            .rows
            .iter()
            .find(|old| old.candidate_id == row.candidate_id && old.fold_id == row.fold_id)
            .unwrap();
        // Request identity includes retention; all economics and terminal state do not.
        let comparable = WfoCandidateMetricRowV2 {
            request_fingerprint: original.request_fingerprint,
            ..row.clone()
        };
        assert_row_bits(original, &comparable);
        assert_ne!(original.request_fingerprint, row.request_fingerprint);
        let captured = snapshot
            .rows
            .iter()
            .find(|work| work.candidate_id == row.candidate_id && work.fold_id == row.fold_id)
            .unwrap();
        assert_eq!(captured.request_fingerprint, Some(row.request_fingerprint));
        let score_work = score_capture.snapshot().unwrap();
        let source = score_work
            .rows
            .iter()
            .find(|work| work.candidate_id == row.candidate_id && work.fold_id == row.fold_id)
            .unwrap();
        assert_eq!(
            source.request_fingerprint,
            Some(original.request_fingerprint)
        );
    }
    runtime.close().unwrap();
}

#[test]
fn signal_cancel_reset_and_frozen_work_keep_nonexecution_distinct_from_accounts() {
    let runtime = NativeWfoRuntimeV2::new(native_wfo_plan(1)).unwrap();
    let batch = native_wfo_batch();
    runtime.cancel();
    let canceled_capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    let canceled = runtime
        .score_observed(batch.clone(), &canceled_capture)
        .unwrap();
    let old = canceled_capture.snapshot().unwrap();
    assert!(old.capture_complete);
    assert!(old.rows.iter().all(
        |r| r.outcome == Some(TargetWfoWorkOutcomeV1::QueuedCanceled)
            && r.request_fingerprint.is_none()
            && r.native_work.is_none()
    ));
    assert!(
        canceled
            .rows
            .iter()
            .all(|r| r.status == CandidateStatusCodeV2::RuntimeCanceled)
    );
    runtime.reset().unwrap();
    let recovery_capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    runtime.score_observed(batch, &recovery_capture).unwrap();
    assert_eq!(
        recovery_capture
            .snapshot()
            .unwrap()
            .identity
            .runtime_generation,
        old.identity.runtime_generation + 1
    );
    assert_eq!(old, canceled_capture.snapshot().unwrap());
    runtime.close().unwrap();
    assert!(recovery_capture.snapshot().unwrap().capture_complete);
}

#[test]
fn signal_capture_reuse_and_capacity_fail_before_any_worker_dispatch() {
    let runtime = NativeWfoRuntimeV2::new(native_wfo_plan(1)).unwrap();
    let batch = native_wfo_batch();
    let small = TargetWfoWorkCaptureV1::new(5).unwrap();
    let before = runtime.stats();
    assert!(runtime.score_observed(batch.clone(), &small).is_err());
    assert!(small.snapshot().is_err());
    assert_eq!(runtime.stats(), before);
    let capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    runtime.score_observed(batch.clone(), &capture).unwrap();
    let prior = runtime.stats();
    assert!(runtime.score_observed(batch, &capture).is_err());
    assert_eq!(runtime.stats(), prior);
    assert!(capture.snapshot().unwrap().capture_complete);
    runtime.close().unwrap();
}

#[test]
fn signal_preexecution_command_budget_failure_has_no_native_request_or_probe() {
    let budget = RuntimeBudgetV1 {
        max_commands: Some(0),
        ..native_wfo_plan(1).budget()
    };
    let runtime = NativeWfoRuntimeV2::new(plan_with_budget(budget)).unwrap();
    let capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    runtime
        .score_observed(native_wfo_batch(), &capture)
        .unwrap();
    let work = capture.snapshot().unwrap();
    assert!(work.capture_complete);
    assert!(
        work.rows
            .iter()
            .any(|r| r.outcome == Some(TargetWfoWorkOutcomeV1::BudgetExceeded))
    );
    for row in &work.rows {
        if row.outcome == Some(TargetWfoWorkOutcomeV1::BudgetExceeded) {
            assert!(row.request_fingerprint.is_none() && row.native_work.is_none());
        }
    }
    runtime.close().unwrap();
}

#[test]
fn signal_expired_deadline_keeps_all_queued_rows_known_without_account_starts() {
    let budget = RuntimeBudgetV1 {
        max_wall_time_ms: Some(0),
        ..native_wfo_plan(1).budget()
    };
    let runtime = NativeWfoRuntimeV2::new(plan_with_budget(budget)).unwrap();
    let capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    runtime
        .score_observed(native_wfo_batch(), &capture)
        .unwrap();
    let work = capture.snapshot().unwrap();
    assert!(
        work.capture_complete
            && work.rows.iter().all(|r| r.outcome
                == Some(TargetWfoWorkOutcomeV1::DeadlineExceeded)
                && r.native_work.is_none())
    );
    runtime.close().unwrap();
}

#[test]
fn signal_worker_poison_is_construction_failure_not_a_fake_started_account() {
    let runtime = NativeWfoRuntimeV2::new(native_wfo_plan(1)).unwrap();
    runtime.inject_poison_for_test(1);
    let capture = TargetWfoWorkCaptureV1::new(6).unwrap();
    let failed = runtime
        .score_observed(native_wfo_batch(), &capture)
        .unwrap();
    let work = capture.snapshot().unwrap();
    assert!(work.capture_complete);
    assert_eq!(
        work.rows
            .iter()
            .filter(|r| r.outcome == Some(TargetWfoWorkOutcomeV1::ConstructionFailed))
            .count(),
        1
    );
    assert_eq!(
        failed
            .rows
            .iter()
            .filter(|r| r.status == CandidateStatusCodeV2::InternalInvariantFailure)
            .count(),
        1
    );
    runtime.reset().unwrap();
    let next = TargetWfoWorkCaptureV1::new(6).unwrap();
    runtime.score_observed(native_wfo_batch(), &next).unwrap();
    assert!(next.snapshot().unwrap().capture_complete);
    runtime.close().unwrap();
}

#[test]
fn signal_lifecycle_admission_rejects_mutation_while_any_activity_is_owned() {
    let runtime = NativeWfoRuntimeV2::new(native_wfo_plan(1)).unwrap();
    let batch = native_wfo_batch();
    let before = runtime.stats();
    let generation = runtime.generation();
    {
        let _activity = WfoActivityLease::acquire(&runtime.running, "busy").unwrap();
        assert!(runtime.reset().is_err());
        assert!(runtime.close().is_err());
        let capture = TargetWfoWorkCaptureV1::new(6).unwrap();
        assert!(runtime.score_observed(batch.clone(), &capture).is_err());
        assert!(capture.snapshot().is_err());
        assert_eq!(runtime.generation(), generation);
        assert_eq!(runtime.stats(), before);
        assert!(!runtime.closed());
    }
    runtime.reset().unwrap();
    assert_eq!(runtime.generation(), generation + 1);
    runtime.close().unwrap();
    assert!(runtime.score(batch).is_err());
}

#[test]
fn signal_lazy_work_identity_is_stable_under_concurrent_readers() {
    let runtime = Arc::new(NativeWfoRuntimeV2::new(native_wfo_plan(1)).unwrap());
    let barrier = Arc::new(std::sync::Barrier::new(4));
    let threads = (0..4)
        .map(|_| {
            let runtime = runtime.clone();
            let barrier = barrier.clone();
            std::thread::spawn(move || {
                barrier.wait();
                runtime.work_runtime_id().unwrap()
            })
        })
        .collect::<Vec<_>>();
    let values = threads
        .into_iter()
        .map(|thread| thread.join().unwrap())
        .collect::<Vec<_>>();
    assert!(values.iter().all(|id| *id == values[0] && *id != 0));
    runtime.close().unwrap();
}
