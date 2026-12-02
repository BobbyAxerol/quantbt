use super::*;
use quantbt_domain::enums::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};
use quantbt_domain::execution_work::{
    ExecutionWorkSnapshotV1, ExecutionWorkStatusV1, FULL_SESSION_SCORING_WORK_UNIT_V1,
};

fn session(timestamps: Vec<i64>, lows: Vec<f64>) -> FullSession {
    let bars = timestamps.len();
    let market = FullMarketData::new(
        timestamps,
        vec![100.0; bars],
        vec![100.0; bars],
        lows,
        vec![100.0; bars],
        vec![1_000.0; bars],
        vec![0.0; bars],
        vec![false; bars],
        1,
    )
    .unwrap();
    let mut session = FullSession::new(
        Arc::new(market),
        vec![1.0],
        vec![5.0],
        vec![0.001],
        10_000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    session.reset();
    session
}

fn command(id: i64, side: Side, qty: f64) -> OrderCommandV5 {
    OrderCommandV5 {
        action: CommandAction::Place,
        symbol: Some(SymbolId(0)),
        side: Some(side),
        order_type: Some(OrderType::Market),
        tif: Some(TimeInForce::Gtc),
        reduce_only: false,
        external_id: ExternalOrderId(id),
        target_id: ExternalOrderId(-1),
        parent_id: ExternalOrderId(-1),
        group_id: -1,
        oco_id: -1,
        activation: Some(ActivationPolicy::Immediate),
        command_index: id as u32,
        qty,
        limit_price: 0.0,
        stop_price: 0.0,
        expire_bar: None,
    }
}

fn attach(session: &mut FullSession) {
    session
        .start_execution_work(ExecutionWorkProbeV1::new(), [0x61; 32])
        .unwrap();
}

fn finish(session: &mut FullSession, succeeded: bool) -> ExecutionWorkSnapshotV1 {
    let mut probe = session.take_execution_work().unwrap();
    assert_eq!(probe.snapshot().status, ExecutionWorkStatusV1::Active);
    probe.finish(succeeded);
    probe.snapshot()
}

fn assert_counts(
    snapshot: &ExecutionWorkSnapshotV1,
    counts: [u64; 5],
    last_entered: Option<usize>,
    last_completed: Option<usize>,
) {
    let [entered, completed, opening, commands, fills] = counts;
    assert_eq!(
        snapshot.route,
        Some(quantbt_domain::execution_work::ExecutionWorkRouteV1::GenericExecution)
    );
    assert_eq!(
        snapshot.scoring_unit,
        Some(FULL_SESSION_SCORING_WORK_UNIT_V1)
    );
    assert_eq!(snapshot.request_fingerprint, [0x61; 32]);
    assert_eq!(snapshot.account_starts, Some(1));
    assert_eq!(snapshot.entered_scoring_bars, Some(entered));
    assert_eq!(snapshot.scored_bars, Some(completed));
    assert_eq!(snapshot.opening_baseline_observations, Some(opening));
    assert_eq!(snapshot.commands, Some(commands));
    assert_eq!(snapshot.fills, Some(fills));
    assert_eq!(snapshot.last_entered_bar, last_entered);
    assert_eq!(snapshot.last_completed_bar, last_completed);
    assert!(snapshot.progress_valid);
}

fn static_tape() -> CommandTapeV5 {
    CommandTapeV5::new(
        vec![0, 1, 3, 4, 4],
        vec![
            command(1, Side::Buy, 1.0), // Ignored frozen bar-zero row.
            command(2, Side::Buy, 1.0),
            command(3, Side::Buy, 10_000.0), // Submitted, margin rejected.
            command(4, Side::Sell, 1.0),
        ],
    )
    .unwrap()
}

fn assert_complete_output_equal(left: &NativeExecutionOutputV1, right: &NativeExecutionOutputV1) {
    let (mut left, mut right) = (left.clone(), right.clone());
    if let (NativeExecutionOutputV1::Audit(left), NativeExecutionOutputV1::Audit(right)) =
        (&mut left, &mut right)
    {
        if let (Some(left), Some(right)) = (&mut left.terminal_state, &mut right.terminal_state) {
            for (left, right) in [
                (&mut left.qty, &mut right.qty),
                (&mut left.remaining_qty, &mut right.remaining_qty),
                (&mut left.price, &mut right.price),
                (&mut left.trigger, &mut right.trigger),
            ] {
                assert_eq!(
                    left.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
                    right.iter().map(|v| v.to_bits()).collect::<Vec<_>>()
                );
                left.fill(0.0);
                right.fill(0.0);
            }
        }
    }
    assert_eq!(left, right);
}

#[test]
fn static_off_on_counts_actual_submissions_across_output_retention() {
    for requirements in [
        OutputRequirementsV1::resolve(StaticOutputProfile::Score),
        OutputRequirementsV1::resolve(StaticOutputProfile::Compact),
        OutputRequirementsV1::resolve(StaticOutputProfile::Audit),
        OutputRequirementsV1::audit_with_detail_limit(1),
    ] {
        let mut off = session(vec![0, 1, 2, 3], vec![100.0; 4]);
        let mut on = session(vec![0, 1, 2, 3], vec![100.0; 4]);
        attach(&mut on);
        let tape = static_tape();
        assert_eq!(tape.command_count(), 4);
        let off_output = off
            .run_typed_output_with_requirements_v1(&tape, requirements)
            .unwrap();
        let on_output = on
            .run_typed_output_with_requirements_v1(&tape, requirements)
            .unwrap();
        assert_complete_output_equal(&off_output, &on_output);
        assert_eq!(on_output.score().fill_count, 2);
        assert_eq!(on_output.score().rejected_count, 1);
        assert!((on_output.score().final_equity - 9_999.8).abs() < 1e-9);
        assert_eq!(off.execution_work_snapshot(), None);
        let snapshot = finish(&mut on, true);
        assert_counts(&snapshot, [4, 4, 1, 3, 2], Some(3), Some(3));
        assert_eq!(snapshot.status, ExecutionWorkStatusV1::Complete);
        assert!(snapshot.capture_complete);
        if requirements.detail_row_limit == Some(1) {
            assert_eq!(on_output.detail_retention().retained_rows, 1);
            assert!(on_output.detail_retention().truncated());
        }
    }
}

#[test]
fn dynamic_off_on_counts_only_provider_rows_actually_submitted() {
    for requirements in [
        OutputRequirementsV1::resolve(StaticOutputProfile::Score),
        OutputRequirementsV1::resolve(StaticOutputProfile::Compact),
        OutputRequirementsV1::audit_with_detail_limit(1),
    ] {
        let mut outputs = Vec::new();
        for observed in [false, true] {
            let mut engine = session(vec![0, 1, 2, 3], vec![100.0; 4]);
            if observed {
                attach(&mut engine);
            }
            let output = engine
                .run_typed_dynamic_output_with_requirements_v1(requirements, |bar, _, commands| {
                    match bar {
                        1 => {
                            commands.push(command(1, Side::Buy, 1.0));
                            commands.push(command(2, Side::Buy, 10_000.0));
                        }
                        2 => {
                            // A planning proposal rejected before submission.
                            commands.push(command(3, Side::Buy, 2.0));
                            commands.clear();
                        }
                        3 => commands.push(command(4, Side::Sell, 1.0)),
                        _ => panic!("bar zero must not invoke the provider"),
                    }
                    Ok(())
                })
                .unwrap();
            assert_eq!(output.1, 3);
            assert_eq!(output.0.score().fill_count, 2);
            assert_eq!(output.0.score().rejected_count, 1);
            if observed {
                let snapshot = finish(&mut engine, true);
                assert_counts(&snapshot, [4, 4, 1, 3, 2], Some(3), Some(3));
                assert!(snapshot.capture_complete);
            }
            outputs.push(output);
        }
        assert_eq!(outputs[0], outputs[1]);
    }
}

#[test]
fn liquidation_does_not_invent_a_fill_and_visited_zero_bars_survive_truncated_audit() {
    let tape = CommandTapeV5::new(
        vec![0, 0, 1, 2, 3],
        vec![
            command(1, Side::Buy, 400.0),
            command(2, Side::Sell, 1.0),
            command(3, Side::Buy, 1.0),
        ],
    )
    .unwrap();
    for dynamic in [false, true] {
        let mut outputs = Vec::new();
        for observed in [false, true] {
            let mut engine = session(vec![0, 1, 2, 3], vec![100.0, 100.0, 1.0, 1.0]);
            if observed {
                attach(&mut engine);
            }
            let requirements = OutputRequirementsV1::audit_with_detail_limit(1);
            let output = if dynamic {
                engine
                    .run_typed_dynamic_output_with_requirements_v1(
                        requirements,
                        |bar, _, commands| {
                            commands.extend_from_slice(tape.commands_at(bar));
                            Ok(())
                        },
                    )
                    .unwrap()
                    .0
            } else {
                engine
                    .run_typed_output_with_requirements_v1(&tape, requirements)
                    .unwrap()
            };
            assert!(output.score().liquidated);
            assert_eq!(output.score().liquidation_bar, 2);
            assert_eq!(output.score().final_equity, 0.0);
            assert_eq!(output.score().fill_count, 1);
            assert_eq!(engine.positions, vec![0.0]);
            if observed {
                let snapshot = finish(&mut engine, true);
                // Only the entry commits a fill; generic liquidation zeros state.
                assert_counts(&snapshot, [4, 4, 1, 1, 1], Some(3), Some(3));
                assert!(snapshot.capture_complete);
            }
            outputs.push(output);
        }
        assert_complete_output_equal(&outputs[0], &outputs[1]);
    }
}

#[test]
fn provider_failure_keeps_entered_prefix_without_submitting_partial_proposals() {
    let mut errors = Vec::new();
    for observed in [false, true] {
        let mut engine = session(vec![0, 1, 2, 3], vec![100.0; 4]);
        if observed {
            attach(&mut engine);
        }
        let mut frozen = None;
        let error = engine
            .run_typed_dynamic_output_v1(StaticOutputProfile::Score, |bar, owner, commands| {
                commands.push(command(bar as i64, Side::Buy, 1.0));
                if bar == 2 {
                    frozen = owner.execution_work_snapshot();
                    return Err("provider fixture failure".to_owned());
                }
                Ok(())
            })
            .unwrap_err();
        assert_eq!(error, "provider fixture failure");
        assert_eq!(engine.positions, vec![1.0]);
        assert_eq!(engine.next_bar(), 2);
        if observed {
            let before_finish = frozen.unwrap();
            assert_counts(&before_finish, [3, 2, 1, 1, 1], Some(2), Some(1));
            let snapshot = finish(&mut engine, false);
            assert_counts(&snapshot, [3, 2, 1, 1, 1], Some(2), Some(1));
            assert_eq!(snapshot.status, ExecutionWorkStatusV1::Failed);
            assert!(snapshot.capture_complete);
            engine.reset();
            assert_eq!(engine.execution_work_snapshot(), None);
            assert_eq!(before_finish.status, ExecutionWorkStatusV1::Active);
            assert_counts(&before_finish, [3, 2, 1, 1, 1], Some(2), Some(1));
        }
        errors.push(error);
    }
    assert_eq!(errors[0], errors[1]);
}

#[test]
fn reducer_failure_does_not_claim_the_failed_observation_completed() {
    for dynamic in [false, true] {
        let mut errors = Vec::new();
        for observed in [false, true] {
            let mut engine = session(vec![0, 2, 1, 3], vec![100.0; 4]);
            if observed {
                attach(&mut engine);
            }
            let tape = static_tape();
            let error = if dynamic {
                engine
                    .run_typed_dynamic_output_v1(StaticOutputProfile::Score, |bar, _, commands| {
                        commands.extend_from_slice(tape.commands_at(bar));
                        Ok(())
                    })
                    .unwrap_err()
            } else {
                engine.run_typed_score_v1(&tape).unwrap_err()
            };
            assert_eq!(error, "native metric timestamps must be monotonic");
            assert_eq!(engine.positions, vec![0.0]);
            if observed {
                let snapshot = finish(&mut engine, false);
                assert_counts(&snapshot, [3, 2, 1, 3, 2], Some(2), Some(1));
                assert!(snapshot.capture_complete);
            }
            errors.push(error);
        }
        assert_eq!(errors[0], errors[1]);
    }
}

#[test]
fn step_failure_after_submission_keeps_prefix_without_inventing_fills() {
    let tape = CommandTapeV5::new(
        vec![0, 0, 3, 4, 4],
        vec![
            command(1, Side::Buy, 1.0),
            command(2, Side::Buy, 1.0),
            command(3, Side::Buy, 1.0),
            command(4, Side::Buy, 1.0),
        ],
    )
    .unwrap();
    let mut errors = Vec::new();
    for observed in [false, true] {
        let mut engine = session(vec![0, 1, 2, 3], vec![100.0; 4]);
        // Shape-valid market reaches the existing liquidity invariant failure.
        Arc::get_mut(&mut engine.market).unwrap().volumes[1] = -1.0;
        if observed {
            attach(&mut engine);
        }
        let error = engine.run_typed_score_v1(&tape).unwrap_err();
        assert_eq!(
            error,
            "bar liquidity volume must be finite and non-negative"
        );
        assert_eq!(engine.orders_len(), 3);
        assert_eq!(engine.positions, vec![0.0]);
        assert_eq!(engine.equity, 10_000.0);
        if observed {
            let snapshot = finish(&mut engine, false);
            assert_counts(&snapshot, [2, 1, 1, 3, 0], Some(1), Some(0));
            assert!(snapshot.capture_complete);
        }
        errors.push(error);
    }
    assert_eq!(errors[0], errors[1]);
}

#[test]
fn reset_clears_probe_and_detached_snapshot_does_not_follow_reuse() {
    let mut engine = session(vec![0, 1, 2, 3], vec![100.0; 4]);
    attach(&mut engine);
    let frozen = engine.execution_work_snapshot().unwrap();
    engine.run_typed_score_v1(&static_tape()).unwrap();
    let completed = engine.execution_work_snapshot().unwrap();
    assert_counts(&completed, [4, 4, 1, 3, 2], Some(3), Some(3));
    assert!(engine.run_typed_score_v1(&static_tape()).is_err());
    assert_eq!(engine.execution_work_snapshot(), Some(completed.clone()));
    engine.reset();
    assert_eq!(engine.execution_work_snapshot(), None);
    assert!(engine.take_execution_work().is_none());
    attach(&mut engine);
    let empty = CommandTapeV5::new(vec![0; 5], vec![]).unwrap();
    engine.run_typed_score_v1(&empty).unwrap();
    let reused = finish(&mut engine, true);
    assert_counts(&reused, [4, 4, 1, 0, 0], Some(3), Some(3));
    assert_counts(&frozen, [0, 0, 0, 0, 0], None, None);
    assert_counts(&completed, [4, 4, 1, 3, 2], Some(3), Some(3));
    assert_eq!(frozen.status, ExecutionWorkStatusV1::Active);
    assert_eq!(completed.status, ExecutionWorkStatusV1::Active);
}

#[test]
fn attachment_rejects_nonfresh_midrun_and_active_transaction_before_account_mutation() {
    let mut engine = session(vec![0, 1, 2, 3], vec![100.0; 4]);
    let mut stale = ExecutionWorkProbeV1::new();
    stale
        .start(
            quantbt_domain::execution_work::ExecutionWorkRouteV1::GenericExecution,
            [0; 32],
        )
        .unwrap();
    assert!(engine.start_execution_work(stale, [0x61; 32]).is_err());
    assert_eq!(engine.execution_work_snapshot(), None);
    assert_eq!(engine.next_bar(), 0);
    assert_eq!(engine.equity, 10_000.0);

    engine.begin_bar_transaction(0).unwrap();
    assert!(
        engine
            .start_execution_work(ExecutionWorkProbeV1::new(), [0x61; 32])
            .is_err()
    );
    assert_eq!(engine.execution_work_snapshot(), None);
    assert_eq!(engine.active_bar_transaction(), Some(0));
    engine.abort_bar_transaction().unwrap();
    engine.step(0, &[], &[], &[], 0).unwrap();
    assert!(
        engine
            .start_execution_work(ExecutionWorkProbeV1::new(), [0x61; 32])
            .is_err()
    );
    assert_eq!(engine.execution_work_snapshot(), None);
    assert_eq!(engine.next_bar(), 1);
    assert_eq!(engine.positions, vec![0.0]);
}

#[test]
fn attached_probe_cannot_count_speculative_or_interactive_steps() {
    let mut engine = session(vec![0, 1, 2, 3], vec![100.0; 4]);
    attach(&mut engine);
    let frozen = engine.execution_work_snapshot().unwrap();
    assert!(engine.step(0, &[], &[], &[], 0).is_err());
    engine.begin_bar_transaction(0).unwrap();
    assert!(engine.step(0, &[], &[], &[], 0).is_err());
    assert!(engine.run_typed_score_v1(&static_tape()).is_err());
    assert_eq!(engine.execution_work_snapshot(), Some(frozen.clone()));
    assert_eq!(engine.positions, vec![0.0]);
    assert_eq!(engine.equity, 10_000.0);
    engine.abort_bar_transaction().unwrap();
    engine.run_typed_score_v1(&static_tape()).unwrap();
    let snapshot = finish(&mut engine, true);
    assert_counts(&snapshot, [4, 4, 1, 3, 2], Some(3), Some(3));
    assert_counts(&frozen, [0, 0, 0, 0, 0], None, None);
}

#[test]
fn three_bar_typed_loops_observe_existing_opening_once_without_extra_bar() {
    for dynamic in [false, true] {
        let mut outputs = Vec::new();
        for observed in [false, true] {
            let mut engine = session(vec![0, 1, 2], vec![100.0; 3]);
            if observed {
                attach(&mut engine);
            }
            let output = if dynamic {
                engine
                    .run_typed_dynamic_output_v1(StaticOutputProfile::Score, |_, _, _| Ok(()))
                    .unwrap()
                    .0
            } else {
                let tape = CommandTapeV5::new(vec![0; 4], vec![]).unwrap();
                engine
                    .run_typed_output_v1(&tape, StaticOutputProfile::Score)
                    .unwrap()
            };
            if observed {
                let snapshot = finish(&mut engine, true);
                assert_counts(&snapshot, [3, 3, 1, 0, 0], Some(2), Some(2));
                assert!(snapshot.capture_complete);
            }
            outputs.push(output);
        }
        assert_eq!(outputs[0], outputs[1]);
    }
}

#[test]
fn provider_panic_preserves_prefix_without_submitting_its_partial_commands() {
    let mut errors = Vec::new();
    for observed in [false, true] {
        let mut engine = session(vec![0, 1, 2], vec![100.0; 3]);
        if observed {
            attach(&mut engine);
        }
        let error = engine
            .run_typed_dynamic_output_v1(StaticOutputProfile::Score, |bar, _, commands| {
                commands.push(command(bar as i64, Side::Buy, 1.0));
                if bar == 2 {
                    panic!("provider fixture panic");
                }
                Ok(())
            })
            .unwrap_err();
        assert_eq!(
            error,
            "native command provider panic contained; reset required"
        );
        assert_eq!(engine.positions, vec![1.0]);
        if observed {
            let snapshot = finish(&mut engine, false);
            assert_counts(&snapshot, [3, 2, 1, 1, 1], Some(2), Some(1));
            assert_eq!(snapshot.status, ExecutionWorkStatusV1::Failed);
            assert!(snapshot.capture_complete);
        }
        errors.push(error);
    }
    assert_eq!(errors[0], errors[1]);
}

#[test]
fn preexecution_validation_and_duplicate_attachment_do_not_invent_work() {
    let mut engine = session(vec![0, 1, 2], vec![100.0; 3]);
    attach(&mut engine);
    let frozen = engine.execution_work_snapshot().unwrap();
    assert!(
        engine
            .start_execution_work(ExecutionWorkProbeV1::new(), [0x62; 32])
            .is_err()
    );
    let wrong_bars = CommandTapeV5::new(vec![0; 3], vec![]).unwrap();
    assert_eq!(
        engine.run_typed_score_v1(&wrong_bars).unwrap_err(),
        "typed command tape bars do not match prepared market"
    );
    assert_eq!(engine.execution_work_snapshot(), Some(frozen));
    assert_eq!(engine.equity, 10_000.0);
    assert_eq!(engine.positions, vec![0.0]);
    let snapshot = finish(&mut engine, false);
    assert_counts(&snapshot, [0, 0, 0, 0, 0], None, None);
    assert!(snapshot.capture_complete);
}
