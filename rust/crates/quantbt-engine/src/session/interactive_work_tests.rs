use super::*;
use crate::session::{CODE_WIDTH, CallerStateV1, FullMarketData, FullStepResult, VALUE_WIDTH};
use quantbt_domain::commands::CommandTapeV5;
use quantbt_domain::execution_work::ExecutionWorkProbeV1;
use std::sync::Arc;

fn session() -> FullSession {
    let market = FullMarketData::new(
        vec![0, 1, 2, 3],
        vec![100.0; 4],
        vec![100.0; 4],
        vec![100.0; 4],
        vec![100.0; 4],
        vec![1_000.0; 4],
        vec![0.0; 4],
        vec![false; 4],
        1,
    )
    .unwrap();
    FullSession::new(
        Arc::new(market),
        vec![1.0],
        vec![5.0],
        vec![0.001],
        10_000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap()
}

fn step(engine: &mut FullSession, bar: usize, side: i64, qty: f64) -> FullStepResult {
    if qty == 0.0 {
        return engine.step(bar, &[], &[], &[], 0).unwrap();
    }
    let mut codes = [0; CODE_WIDTH];
    codes[2] = side;
    codes[6] = bar as i64 + 1;
    for slot in [7, 8, 9, 10] {
        codes[slot] = -1;
    }
    engine
        .step(bar, &codes, &[qty, 0.0, 0.0], &[-1], 1)
        .unwrap()
}

fn attach(engine: &mut FullSession) {
    engine.start_interactive_execution_work([0x61; 32]).unwrap();
}

fn snapshot(engine: &FullSession) -> InteractiveWorkSnapshotV1 {
    engine.interactive_execution_work_snapshot().unwrap()
}

fn assert_equal(left: &FullStepResult, right: &FullStepResult) {
    let scalars = |value: &FullStepResult| {
        [
            value.equity,
            value.fee,
            value.turnover,
            value.funding,
            value.initial_margin,
            value.maintenance_margin,
        ]
        .map(f64::to_bits)
    };
    let bits = |values: &[Vec<f64>]| {
        values
            .iter()
            .map(|row| row.iter().map(|value| value.to_bits()).collect::<Vec<_>>())
            .collect::<Vec<_>>()
    };
    assert_eq!(scalars(left), scalars(right));
    assert_eq!(
        left.positions
            .iter()
            .map(|v| v.to_bits())
            .collect::<Vec<_>>(),
        right
            .positions
            .iter()
            .map(|v| v.to_bits())
            .collect::<Vec<_>>()
    );
    assert_eq!(bits(&left.fills), bits(&right.fills));
    assert_eq!(bits(&left.active_orders), bits(&right.active_orders));
    assert_eq!(left.events, right.events);
    assert_eq!(
        (
            left.liquidated,
            left.liquidation_bar,
            left.liquidation_reason,
            left.rejected_count,
            left.canceled_count,
            left.canceled_event_count,
            left.fill_count,
            left.event_count,
            left.replace_count
        ),
        (
            right.liquidated,
            right.liquidation_bar,
            right.liquidation_reason,
            right.rejected_count,
            right.canceled_count,
            right.canceled_event_count,
            right.fill_count,
            right.event_count,
            right.replace_count
        )
    );
}

#[test]
fn attachment_and_passive_getter_are_zero_execution() {
    let mut engine = session();
    assert!(engine.interactive_execution_work_snapshot().is_none());
    attach(&mut engine);
    let original = snapshot(&engine);
    assert_eq!(original.account_starts, Some(0));
    assert_eq!(original.execution_attempts, Some(0));
    assert_eq!(snapshot(&engine), original);
    let finished = engine.finish_interactive_execution_work(true).unwrap();
    assert!(finished.physical_capture_complete);
    assert_eq!(finished.committed_steps, Some(0));
    assert_eq!(finished.request_fingerprint, [0x61; 32]);
    assert_eq!(original.status, "ACTIVE");
    assert!(engine.finish_interactive_execution_work(true).is_err());
}

#[test]
fn actual_interactive_commands_fills_and_commits_preserve_every_output_field() {
    let (mut off, mut on) = (session(), session());
    attach(&mut on);
    for (bar, side, qty) in [(0, 1, 0.0), (1, 1, 1.0), (2, -1, 1.0), (3, 1, 0.0)] {
        assert_equal(
            &step(&mut on, bar, side, qty),
            &step(&mut off, bar, side, qty),
        );
    }
    let value = on.finish_interactive_execution_work(true).unwrap();
    assert_eq!(
        (
            value.account_starts,
            value.execution_attempts,
            value.successful_attempts,
            value.committed_steps,
            value.commands,
            value.committed_fills
        ),
        (Some(1), Some(4), Some(4), Some(4), Some(2), Some(2))
    );
    assert_eq!(value.last_committed_bar, Some(3));
    assert!(value.physical_capture_complete);
    assert!((on.equity - 9_999.8).abs() < 1e-9);
    assert_eq!(on.positions, vec![0.0]);
}

#[test]
fn structural_preflight_failure_is_not_an_execution_attempt_or_account_start() {
    let mut engine = session();
    attach(&mut engine);
    let original = snapshot(&engine);
    assert!(engine.step(1, &[], &[], &[], 0).is_err());
    assert!(
        engine
            .step(0, &[0; CODE_WIDTH], &[0.0; VALUE_WIDTH], &[], 1)
            .is_err()
    );
    assert_eq!(snapshot(&engine), original);
    step(&mut engine, 0, 1, 0.0);
    assert_eq!(snapshot(&engine).execution_attempts, Some(1));
}

#[test]
fn absolute_window_start_does_not_invent_preceding_execution_steps() {
    let mut engine = session();
    attach(&mut engine);
    engine.begin_fresh_at(2).unwrap();
    step(&mut engine, 2, 1, 1.0);
    let value = engine.finish_interactive_execution_work(true).unwrap();
    assert_eq!(value.account_starts, Some(1));
    assert_eq!(value.execution_attempts, Some(1));
    assert_eq!(value.committed_steps, Some(1));
    assert_eq!(value.last_committed_bar, Some(2));
    assert!(value.physical_capture_complete);
}

#[test]
fn business_reject_is_a_real_command_but_not_a_fill() {
    let mut engine = session();
    attach(&mut engine);
    step(&mut engine, 0, 1, 0.0);
    let result = step(&mut engine, 1, 1, 100_000.0);
    assert_eq!(result.rejected_count, 1);
    let value = engine.finish_interactive_execution_work(true).unwrap();
    assert_eq!(value.commands, Some(1));
    assert_eq!(value.committed_fills, Some(0));
    assert_eq!(engine.equity, 10_000.0);
}

#[test]
fn retry_preserves_physical_submissions_but_commits_only_the_final_fill() {
    let (mut engine, mut reference) = (session(), session());
    attach(&mut engine);
    step(&mut engine, 0, 1, 0.0);
    step(&mut reference, 0, 1, 0.0);
    engine.begin_bar_transaction(1).unwrap();
    step(&mut engine, 1, 1, 1.0);
    let pending = snapshot(&engine);
    assert_eq!(pending.committed_fills, Some(0));
    assert_eq!(pending.pending_fills, Some(1));
    assert!(engine.finish_interactive_execution_work(true).is_err());
    assert_eq!(snapshot(&engine), pending);
    engine.retry_bar_transaction().unwrap();
    assert_eq!(snapshot(&engine).pending_fills, Some(0));
    assert_eq!(snapshot(&engine).commands, Some(1));
    assert_equal(
        &step(&mut engine, 1, 1, 1.0),
        &step(&mut reference, 1, 1, 1.0),
    );
    engine.commit_bar_transaction().unwrap();
    let value = engine.finish_interactive_execution_work(true).unwrap();
    assert_eq!(
        (
            value.execution_attempts,
            value.successful_attempts,
            value.committed_steps,
            value.commands,
            value.committed_fills,
            value.pending_fills
        ),
        (Some(3), Some(3), Some(2), Some(2), Some(1), Some(0))
    );
    assert_eq!(engine.equity.to_bits(), reference.equity.to_bits());
    assert_eq!(engine.positions, reference.positions);
    assert_eq!(pending.pending_fills, Some(1));
}

#[test]
fn abort_does_not_erase_physical_commands_or_publish_tentative_fills() {
    let (mut engine, mut reference) = (session(), session());
    attach(&mut engine);
    step(&mut engine, 0, 1, 0.0);
    step(&mut reference, 0, 1, 0.0);
    engine.begin_bar_transaction(1).unwrap();
    step(&mut engine, 1, 1, 1.0);
    engine.abort_bar_transaction().unwrap();
    let aborted = snapshot(&engine);
    assert!(!aborted.transaction_active);
    assert_eq!(aborted.commands, Some(1));
    assert_eq!(aborted.committed_fills, Some(0));
    assert_eq!(aborted.pending_fills, Some(0));
    assert_eq!(engine.equity, reference.equity);
    assert_equal(
        &step(&mut engine, 1, 1, 1.0),
        &step(&mut reference, 1, 1, 1.0),
    );
    assert_eq!(snapshot(&engine).committed_fills, Some(1));
    assert_eq!(snapshot(&engine).commands, Some(2));
}

#[test]
fn failed_finish_keeps_pending_transaction_distinct_from_complete_capture() {
    let mut engine = session();
    attach(&mut engine);
    engine.begin_bar_transaction(0).unwrap();
    step(&mut engine, 0, 1, 1.0);
    let value = engine.finish_interactive_execution_work(false).unwrap();
    assert_eq!(value.status, "FAILED");
    assert!(!value.physical_capture_complete);
    assert_eq!(value.committed_fills, Some(0));
    assert_eq!(value.pending_fills, Some(1));
    engine.abort_bar_transaction().unwrap();
    assert_eq!(snapshot(&engine), value);
    assert_eq!(engine.positions, vec![0.0]);
}

#[test]
fn reset_drops_only_live_observer_and_next_fixture_is_fresh_equivalent() {
    let (mut engine, mut fresh) = (session(), session());
    attach(&mut engine);
    step(&mut engine, 0, 1, 1.0);
    let prior = engine.finish_interactive_execution_work(true).unwrap();
    engine.reset();
    assert!(engine.interactive_execution_work_snapshot().is_none());
    attach(&mut engine);
    for (bar, side, qty) in [(0, 1, 0.0), (1, 1, 1.0), (2, -1, 1.0)] {
        assert_equal(
            &step(&mut engine, bar, side, qty),
            &step(&mut fresh, bar, side, qty),
        );
    }
    let current = snapshot(&engine);
    assert_eq!(current.committed_fills, Some(2));
    assert_eq!(prior.committed_fills, Some(1));
    assert_eq!(prior.committed_steps, Some(1));
}

#[test]
fn typed_metric_and_interactive_observers_never_overlap_or_change_units() {
    let mut engine = session();
    attach(&mut engine);
    assert!(
        engine
            .start_execution_work(ExecutionWorkProbeV1::new(), [0x62; 32])
            .is_err()
    );
    let before = snapshot(&engine);
    let tape = CommandTapeV5::new(vec![0; 5], vec![]).unwrap();
    assert!(engine.run_typed_score(&tape).is_err());
    assert_eq!(snapshot(&engine), before);
    engine.reset();
    engine
        .start_execution_work(ExecutionWorkProbeV1::new(), [0x62; 32])
        .unwrap();
    assert!(engine.start_interactive_execution_work([0x61; 32]).is_err());
}

#[test]
fn counter_overflow_and_uncertain_attempt_never_become_complete_known_work() {
    let mut value = InteractiveExecutionWorkV1::new([0x61; 32]);
    value.value.commands = Some(u64::MAX);
    value.enter();
    value.command();
    value.completed(0, false);
    let snapshot = value.finish(false).unwrap();
    assert_eq!(snapshot.commands, None);
    assert!(snapshot.uncertain_step);
    assert!(!snapshot.physical_capture_complete);
    assert_eq!(snapshot.execution_attempts, Some(1));
    assert_eq!(snapshot.committed_steps, Some(0));
}

#[test]
fn restored_account_cannot_be_silently_relabeled_as_a_fresh_work_invocation() {
    let mut source = session();
    step(&mut source, 0, 1, 1.0);
    let checkpoint = source
        .checkpoint_session(CallerStateV1::new("fixture-v1".into(), vec![1]).unwrap())
        .unwrap();
    let mut target = FullSession::new(
        Arc::clone(&source.market),
        vec![1.0],
        vec![5.0],
        vec![0.001],
        10_000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    attach(&mut target);
    let before = snapshot(&target);
    assert!(target.restore_session(&checkpoint, "fixture-v1").is_err());
    assert_eq!(snapshot(&target), before);
    assert_eq!(target.positions, vec![0.0]);
    assert_eq!(target.equity, 10_000.0);
}

#[test]
fn finished_snapshot_is_frozen_without_blocking_later_financial_execution() {
    let mut engine = session();
    attach(&mut engine);
    step(&mut engine, 0, 1, 1.0);
    let closed = engine.finish_interactive_execution_work(true).unwrap();
    step(&mut engine, 1, -1, 1.0);
    assert_eq!(snapshot(&engine), closed);
    assert_eq!(engine.positions, vec![0.0]);
    assert!((engine.equity - 9_999.8).abs() < 1e-9);
}
