use super::*;
use std::panic::{AssertUnwindSafe, catch_unwind};

#[test]
fn owned_routes_keep_distinct_units_and_one_invocation_lifetime() {
    for (route, unit) in [
        (
            ExecutionWorkRouteV1::GenericExecution,
            FULL_SESSION_SCORING_WORK_UNIT_V1,
        ),
        (
            ExecutionWorkRouteV1::Intrabar,
            INTRABAR_SCORING_WORK_UNIT_V1,
        ),
    ] {
        let mut probe = ExecutionWorkProbeV1::new();
        assert!(probe.is_fresh());
        probe.start(route, [0x93; 32]).unwrap();
        assert!(!probe.is_fresh());
        assert!(probe.start(route, [0x94; 32]).is_err());
        probe.record_account_start();
        probe.enter_scoring_bar(0);
        probe.complete_scoring_bar(0, true);
        probe.finish(true);
        let frozen = probe.snapshot();
        assert_eq!(frozen.scoring_unit, Some(unit));
        assert_eq!(frozen.route, Some(route));
        assert_eq!(frozen.request_fingerprint, [0x93; 32]);
        assert_eq!(frozen.status, ExecutionWorkStatusV1::Complete);
        assert!(frozen.capture_complete);
        assert!(probe.begin(route, [0; 32]).is_err());
        assert_eq!(probe.snapshot(), frozen);
    }
    assert_ne!(
        FULL_SESSION_SCORING_WORK_UNIT_V1,
        TARGET_SCORING_WORK_UNIT_V1
    );
    assert_ne!(
        INTRABAR_SCORING_WORK_UNIT_V1,
        FULL_SESSION_SCORING_WORK_UNIT_V1
    );
}

fn ready_snapshot() -> ExecutionWorkSnapshotV1 {
    ExecutionWorkSnapshotV1 {
        schema: "quantbt.execution.actual_work.v1",
        route: None,
        scoring_unit: None,
        request_fingerprint: [0; 32],
        status: ExecutionWorkStatusV1::Ready,
        account_starts: Some(0),
        entered_scoring_bars: Some(0),
        scored_bars: Some(0),
        opening_baseline_observations: Some(0),
        commands: Some(0),
        fills: Some(0),
        last_entered_bar: None,
        last_completed_bar: None,
        progress_valid: true,
        capture_complete: false,
    }
}

fn bound_snapshot(
    route: ExecutionWorkRouteV1,
    request_fingerprint: [u8; 32],
    status: ExecutionWorkStatusV1,
) -> ExecutionWorkSnapshotV1 {
    ExecutionWorkSnapshotV1 {
        route: Some(route),
        scoring_unit: Some("target_metric_calendar_steps_including_opening_v1"),
        request_fingerprint,
        status,
        ..ready_snapshot()
    }
}

#[test]
fn new_and_default_are_ready_not_complete_measured_zero() {
    const NEW: ExecutionWorkProbeV1 = ExecutionWorkProbeV1::new();
    assert_eq!(EXECUTION_WORK_SCHEMA_V1, "quantbt.execution.actual_work.v1");
    assert_eq!(
        TARGET_SCORING_WORK_UNIT_V1,
        "target_metric_calendar_steps_including_opening_v1"
    );
    assert_eq!(NEW.snapshot(), ready_snapshot());
    assert_eq!(ExecutionWorkProbeV1::default().snapshot(), ready_snapshot());
}

#[test]
fn one_guard_binds_each_route_and_fingerprint_without_allowing_nested_begin() {
    for (route, other_route, fingerprint) in [
        (
            ExecutionWorkRouteV1::DirectTarget,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            [0x31; 32],
        ),
        (
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            ExecutionWorkRouteV1::DirectTarget,
            [0xa7; 32],
        ),
    ] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut run = probe.begin(route, fingerprint).unwrap();
        let expected = bound_snapshot(route, fingerprint, ExecutionWorkStatusV1::Active);
        assert_eq!(run.probe().snapshot(), expected);
        assert_eq!(
            run.probe().begin(other_route, [0xee; 32]).err(),
            Some("execution work requires a fresh invocation probe")
        );
        assert_eq!(run.probe().snapshot(), expected);
        run.finish(false);
        assert_eq!(
            probe.snapshot(),
            ExecutionWorkSnapshotV1 {
                status: ExecutionWorkStatusV1::Failed,
                capture_complete: true,
                ..expected
            }
        );
    }
}

#[test]
fn account_opening_and_executable_bar_progress_have_exact_snapshots() {
    for route in [
        ExecutionWorkRouteV1::DirectTarget,
        ExecutionWorkRouteV1::SharedPortfolioTarget,
    ] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut run = probe.begin(route, [0x42; 32]).unwrap();
        let mut expected = bound_snapshot(route, [0x42; 32], ExecutionWorkStatusV1::Active);

        run.probe().record_account_start();
        expected.account_starts = Some(1);
        assert_eq!(run.probe().snapshot(), expected);

        run.probe().enter_scoring_bar(0);
        expected.entered_scoring_bars = Some(1);
        expected.last_entered_bar = Some(0);
        assert_eq!(run.probe().snapshot(), expected);

        run.probe().complete_scoring_bar(0, true);
        expected.scored_bars = Some(1);
        expected.opening_baseline_observations = Some(1);
        expected.last_completed_bar = Some(0);
        assert_eq!(run.probe().snapshot(), expected);

        run.probe().enter_scoring_bar(1);
        expected.entered_scoring_bars = Some(2);
        expected.last_entered_bar = Some(1);
        assert_eq!(run.probe().snapshot(), expected);

        run.probe().record_commands(2);
        expected.commands = Some(2);
        assert_eq!(run.probe().snapshot(), expected);
        run.probe().record_commands(3);
        expected.commands = Some(5);
        assert_eq!(run.probe().snapshot(), expected);
        run.probe().record_fills(1);
        expected.fills = Some(1);
        assert_eq!(run.probe().snapshot(), expected);
        run.probe().record_fills(2);
        expected.fills = Some(3);
        assert_eq!(run.probe().snapshot(), expected);

        run.probe().record_commands(0);
        run.probe().record_fills(0);
        assert_eq!(run.probe().snapshot(), expected);

        run.probe().complete_scoring_bar(1, false);
        expected.scored_bars = Some(2);
        expected.last_completed_bar = Some(1);
        assert_eq!(run.probe().snapshot(), expected);

        run.finish(true);
        expected.status = ExecutionWorkStatusV1::Complete;
        expected.capture_complete = true;
        assert_eq!(probe.snapshot(), expected);
    }
}

#[test]
fn completed_opening_baseline_alone_is_one_scored_step() {
    let mut probe = ExecutionWorkProbeV1::new();
    let mut run = probe
        .begin(ExecutionWorkRouteV1::DirectTarget, [0x43; 32])
        .unwrap();
    run.probe().record_account_start();
    run.probe().enter_scoring_bar(0);
    run.probe().complete_scoring_bar(0, true);
    run.finish(true);
    assert_eq!(
        probe.snapshot(),
        ExecutionWorkSnapshotV1 {
            account_starts: Some(1),
            entered_scoring_bars: Some(1),
            scored_bars: Some(1),
            opening_baseline_observations: Some(1),
            last_entered_bar: Some(0),
            last_completed_bar: Some(0),
            capture_complete: true,
            ..bound_snapshot(
                ExecutionWorkRouteV1::DirectTarget,
                [0x43; 32],
                ExecutionWorkStatusV1::Complete,
            )
        }
    );
}

#[test]
fn zero_observations_cannot_qualify_success_even_after_account_start() {
    for started in [false, true] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut run = probe
            .begin(ExecutionWorkRouteV1::DirectTarget, [0x44; 32])
            .unwrap();
        if started {
            run.probe().record_account_start();
        }
        run.finish(true);
        assert_eq!(
            probe.snapshot(),
            ExecutionWorkSnapshotV1 {
                account_starts: Some(if started { 1 } else { 0 }),
                capture_complete: false,
                ..bound_snapshot(
                    ExecutionWorkRouteV1::DirectTarget,
                    [0x44; 32],
                    ExecutionWorkStatusV1::Complete,
                )
            }
        );
    }
}

#[test]
fn preflight_failure_is_complete_known_zero_not_success() {
    let mut probe = ExecutionWorkProbeV1::new();
    let run = probe
        .begin(ExecutionWorkRouteV1::SharedPortfolioTarget, [0x51; 32])
        .unwrap();
    let result: Result<(), &str> = Err("original preflight error");
    run.finish(result.is_ok());
    assert_eq!(result, Err("original preflight error"));
    assert_eq!(
        probe.snapshot(),
        ExecutionWorkSnapshotV1 {
            capture_complete: true,
            ..bound_snapshot(
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                [0x51; 32],
                ExecutionWorkStatusV1::Failed,
            )
        }
    );
}

#[test]
fn failure_after_start_keeps_zero_completed_work_and_opening_entry_distinct() {
    for entered in [false, true] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut run = probe
            .begin(ExecutionWorkRouteV1::DirectTarget, [0x52; 32])
            .unwrap();
        run.probe().record_account_start();
        if entered {
            run.probe().enter_scoring_bar(0);
        }
        run.finish(false);
        assert_eq!(
            probe.snapshot(),
            ExecutionWorkSnapshotV1 {
                account_starts: Some(1),
                entered_scoring_bars: Some(if entered { 1 } else { 0 }),
                last_entered_bar: if entered { Some(0) } else { None },
                capture_complete: true,
                ..bound_snapshot(
                    ExecutionWorkRouteV1::DirectTarget,
                    [0x52; 32],
                    ExecutionWorkStatusV1::Failed,
                )
            }
        );
    }
}

#[test]
fn failure_preserves_completed_prefix_and_fills_in_entered_incomplete_bar() {
    let mut probe = ExecutionWorkProbeV1::new();
    let mut run = probe
        .begin(ExecutionWorkRouteV1::SharedPortfolioTarget, [0x53; 32])
        .unwrap();
    run.probe().record_account_start();
    run.probe().enter_scoring_bar(0);
    run.probe().complete_scoring_bar(0, true);
    run.probe().enter_scoring_bar(1);
    run.probe().record_commands(3);
    run.probe().record_fills(2);
    run.probe().complete_scoring_bar(1, false);
    run.probe().enter_scoring_bar(2);
    run.probe().record_commands(2);
    run.probe().record_fills(1);
    let result: Result<(), &str> = Err("original post-commit observation error");
    run.finish(result.is_ok());
    assert_eq!(result, Err("original post-commit observation error"));
    assert_eq!(
        probe.snapshot(),
        ExecutionWorkSnapshotV1 {
            account_starts: Some(1),
            entered_scoring_bars: Some(3),
            scored_bars: Some(2),
            opening_baseline_observations: Some(1),
            commands: Some(5),
            fills: Some(3),
            last_entered_bar: Some(2),
            last_completed_bar: Some(1),
            capture_complete: true,
            ..bound_snapshot(
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                [0x53; 32],
                ExecutionWorkStatusV1::Failed,
            )
        }
    );
}

#[test]
fn unfinished_bar_cannot_qualify_success() {
    for bar in [0, 1] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut run = probe
            .begin(ExecutionWorkRouteV1::DirectTarget, [0x54; 32])
            .unwrap();
        run.probe().record_account_start();
        run.probe().enter_scoring_bar(0);
        if bar == 1 {
            run.probe().complete_scoring_bar(0, true);
            run.probe().enter_scoring_bar(1);
        }
        let mut expected = run.probe().snapshot();
        run.finish(true);
        expected.status = ExecutionWorkStatusV1::Complete;
        expected.capture_complete = false;
        assert_eq!(probe.snapshot(), expected);
    }
}

#[test]
fn panic_propagates_unchanged_while_guard_drop_captures_unwound_prefix() {
    for started in [false, true] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut expected = bound_snapshot(
            ExecutionWorkRouteV1::DirectTarget,
            [0x61; 32],
            ExecutionWorkStatusV1::Unwound,
        );
        let panic = catch_unwind(AssertUnwindSafe(|| {
            let mut run = probe
                .begin(ExecutionWorkRouteV1::DirectTarget, [0x61; 32])
                .unwrap();
            if started {
                run.probe().record_account_start();
                run.probe().enter_scoring_bar(0);
                run.probe().complete_scoring_bar(0, true);
                run.probe().enter_scoring_bar(1);
                run.probe().record_commands(3);
                run.probe().record_fills(2);
                expected.account_starts = Some(1);
                expected.entered_scoring_bars = Some(2);
                expected.scored_bars = Some(1);
                expected.opening_baseline_observations = Some(1);
                expected.commands = Some(3);
                expected.fills = Some(2);
                expected.last_entered_bar = Some(1);
                expected.last_completed_bar = Some(0);
            }
            std::panic::panic_any("original probe panic");
        }))
        .expect_err("the invocation panic must propagate through guard drop");
        assert_eq!(panic.downcast_ref::<&str>(), Some(&"original probe panic"));
        assert_eq!(probe.snapshot(), expected);
    }
}

#[test]
fn ordinary_drop_without_finish_is_abandoned_even_with_complete_bar_progress() {
    for stage in 0..=2 {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut expected = bound_snapshot(
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            [0x62; 32],
            ExecutionWorkStatusV1::Abandoned,
        );
        {
            let mut run = probe
                .begin(ExecutionWorkRouteV1::SharedPortfolioTarget, [0x62; 32])
                .unwrap();
            if stage > 0 {
                run.probe().record_account_start();
                run.probe().enter_scoring_bar(0);
                run.probe().complete_scoring_bar(0, true);
                expected.account_starts = Some(1);
                expected.entered_scoring_bars = Some(1);
                expected.scored_bars = Some(1);
                expected.opening_baseline_observations = Some(1);
                expected.last_entered_bar = Some(0);
                expected.last_completed_bar = Some(0);
            }
            if stage == 2 {
                run.probe().enter_scoring_bar(1);
                run.probe().record_commands(2);
                run.probe().record_fills(1);
                expected.entered_scoring_bars = Some(2);
                expected.commands = Some(2);
                expected.fills = Some(1);
                expected.last_entered_bar = Some(1);
            }
        }
        assert_eq!(probe.snapshot(), expected);
    }
}

#[test]
fn every_terminal_status_rejects_reuse_without_rebinding_or_mutation() {
    for status in [
        ExecutionWorkStatusV1::Complete,
        ExecutionWorkStatusV1::Failed,
        ExecutionWorkStatusV1::Unwound,
        ExecutionWorkStatusV1::Abandoned,
    ] {
        let mut probe = ExecutionWorkProbeV1::new();
        let outcome = catch_unwind(AssertUnwindSafe(|| {
            let mut run = probe
                .begin(ExecutionWorkRouteV1::DirectTarget, [0x71; 32])
                .unwrap();
            run.probe().record_account_start();
            run.probe().enter_scoring_bar(0);
            run.probe().complete_scoring_bar(0, true);
            match status {
                ExecutionWorkStatusV1::Complete => run.finish(true),
                ExecutionWorkStatusV1::Failed => run.finish(false),
                ExecutionWorkStatusV1::Unwound => panic!("reuse unwind fixture"),
                ExecutionWorkStatusV1::Abandoned => drop(run),
                _ => unreachable!(),
            }
        }));
        assert_eq!(outcome.is_err(), status == ExecutionWorkStatusV1::Unwound);
        let terminal = probe.snapshot();
        assert_eq!(terminal.status, status);
        for route in [
            ExecutionWorkRouteV1::DirectTarget,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
        ] {
            assert_eq!(
                probe.begin(route, [0xff; 32]).err(),
                Some("execution work requires a fresh invocation probe")
            );
            assert_eq!(probe.snapshot(), terminal);
        }
    }
}

#[test]
fn hooks_outside_active_guard_invalidate_capture_and_prevent_fresh_reuse() {
    let hooks: [fn(&mut ExecutionWorkProbeV1); 5] = [
        ExecutionWorkProbeV1::record_account_start,
        |probe| probe.enter_scoring_bar(0),
        |probe| probe.complete_scoring_bar(0, true),
        |probe| probe.record_commands(0),
        |probe| probe.record_fills(0),
    ];
    for hook in hooks {
        for terminal in [false, true] {
            let mut probe = ExecutionWorkProbeV1::new();
            if terminal {
                let mut run = probe
                    .begin(ExecutionWorkRouteV1::DirectTarget, [0x72; 32])
                    .unwrap();
                run.probe().record_account_start();
                run.probe().enter_scoring_bar(0);
                run.probe().complete_scoring_bar(0, true);
                run.finish(true);
                assert!(probe.snapshot().capture_complete);
            }
            hook(&mut probe);
            let invalid = probe.snapshot();
            assert!(!invalid.progress_valid);
            assert!(!invalid.capture_complete);
            assert!(
                probe
                    .begin(ExecutionWorkRouteV1::SharedPortfolioTarget, [0xfe; 32])
                    .is_err()
            );
            assert_eq!(probe.snapshot(), invalid);
        }
    }
}

#[test]
fn invalid_account_and_bar_sequences_cannot_be_repaired_into_complete_capture() {
    type InvalidSequence = (&'static str, fn(&mut ExecutionWorkProbeV1));
    let cases: [InvalidSequence; 10] = [
        ("bar before account start", |probe| {
            probe.enter_scoring_bar(0)
        }),
        ("duplicate account start", |probe| {
            probe.record_account_start();
            probe.record_account_start();
        }),
        ("skipped opening bar", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(1);
        }),
        ("completion without entry", |probe| {
            probe.record_account_start();
            probe.complete_scoring_bar(0, true);
        }),
        ("overlapping entries", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(0);
            probe.enter_scoring_bar(1);
        }),
        ("duplicate entry", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(0);
            probe.enter_scoring_bar(0);
        }),
        ("wrong completion bar", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(0);
            probe.complete_scoring_bar(1, false);
        }),
        ("duplicate completion", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(0);
            probe.complete_scoring_bar(0, true);
            probe.complete_scoring_bar(0, true);
        }),
        ("missing opening baseline flag", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(0);
            probe.complete_scoring_bar(0, false);
        }),
        ("baseline flag after opening", |probe| {
            probe.record_account_start();
            probe.enter_scoring_bar(0);
            probe.complete_scoring_bar(0, true);
            probe.enter_scoring_bar(1);
            probe.complete_scoring_bar(1, true);
        }),
    ];
    for (name, misuse) in cases {
        for succeeded in [false, true] {
            let mut probe = ExecutionWorkProbeV1::new();
            let mut run = probe
                .begin(ExecutionWorkRouteV1::DirectTarget, [0x73; 32])
                .unwrap();
            misuse(run.probe());
            assert!(!run.probe().snapshot().progress_valid, "{name}");
            run.probe().record_commands(1);
            run.probe().record_fills(1);
            assert!(!run.probe().snapshot().progress_valid, "{name}");
            run.finish(succeeded);
            let snapshot = probe.snapshot();
            assert!(!snapshot.progress_valid, "{name}");
            assert!(!snapshot.capture_complete, "{name}");
            assert_eq!(snapshot.commands, Some(1), "{name}");
            assert_eq!(snapshot.fills, Some(1), "{name}");
            assert_eq!(
                snapshot.status,
                if succeeded {
                    ExecutionWorkStatusV1::Complete
                } else {
                    ExecutionWorkStatusV1::Failed
                },
                "{name}"
            );
        }
    }
}

#[test]
fn u64_max_is_exact_and_overflow_only_nulls_affected_command_or_fill_counter() {
    for (overflow_commands, overflow_fills) in
        [(false, false), (true, false), (false, true), (true, true)]
    {
        for succeeded in [false, true] {
            let mut probe = ExecutionWorkProbeV1::new();
            let mut run = probe
                .begin(ExecutionWorkRouteV1::SharedPortfolioTarget, [0x81; 32])
                .unwrap();
            run.probe().record_account_start();
            run.probe().enter_scoring_bar(0);
            run.probe().complete_scoring_bar(0, true);
            run.probe().enter_scoring_bar(1);
            run.probe().record_commands(u64::MAX);
            run.probe().record_fills(u64::MAX);
            let mut expected = ExecutionWorkSnapshotV1 {
                account_starts: Some(1),
                entered_scoring_bars: Some(2),
                scored_bars: Some(1),
                opening_baseline_observations: Some(1),
                commands: Some(u64::MAX),
                fills: Some(u64::MAX),
                last_entered_bar: Some(1),
                last_completed_bar: Some(0),
                ..bound_snapshot(
                    ExecutionWorkRouteV1::SharedPortfolioTarget,
                    [0x81; 32],
                    ExecutionWorkStatusV1::Active,
                )
            };
            assert_eq!(run.probe().snapshot(), expected);
            run.probe().record_commands(0);
            run.probe().record_fills(0);
            assert_eq!(run.probe().snapshot(), expected);

            if overflow_commands {
                run.probe().record_commands(1);
                expected.commands = None;
                assert_eq!(run.probe().snapshot(), expected);
                run.probe().record_commands(0);
                run.probe().record_commands(7);
            }
            if overflow_fills {
                run.probe().record_fills(1);
                expected.fills = None;
                assert_eq!(run.probe().snapshot(), expected);
                run.probe().record_fills(0);
                run.probe().record_fills(7);
            }
            assert_eq!(run.probe().snapshot(), expected);
            run.probe().complete_scoring_bar(1, false);
            expected.scored_bars = Some(2);
            expected.last_completed_bar = Some(1);
            assert_eq!(run.probe().snapshot(), expected);
            run.finish(succeeded);
            expected.status = if succeeded {
                ExecutionWorkStatusV1::Complete
            } else {
                ExecutionWorkStatusV1::Failed
            };
            expected.capture_complete = !overflow_commands && !overflow_fills;
            assert_eq!(probe.snapshot(), expected);
        }
    }
}

#[test]
fn detached_snapshots_stay_unchanged_as_probe_progresses_and_terminalizes() {
    let mut probe = ExecutionWorkProbeV1::new();
    let ready = probe.snapshot();
    let mut run = probe
        .begin(ExecutionWorkRouteV1::DirectTarget, [0x91; 32])
        .unwrap();
    let active = run.probe().snapshot();
    run.probe().record_account_start();
    run.probe().enter_scoring_bar(0);
    let entered = run.probe().snapshot();
    run.probe().complete_scoring_bar(0, true);
    run.probe().enter_scoring_bar(1);
    run.probe().record_commands(3);
    run.probe().record_fills(2);
    run.probe().complete_scoring_bar(1, false);
    run.finish(true);
    let terminal = probe.snapshot();

    assert_eq!(ready, ready_snapshot());
    assert_eq!(
        active,
        bound_snapshot(
            ExecutionWorkRouteV1::DirectTarget,
            [0x91; 32],
            ExecutionWorkStatusV1::Active,
        )
    );
    assert_eq!(
        entered,
        ExecutionWorkSnapshotV1 {
            account_starts: Some(1),
            entered_scoring_bars: Some(1),
            last_entered_bar: Some(0),
            ..active.clone()
        }
    );
    assert_eq!(
        terminal,
        ExecutionWorkSnapshotV1 {
            status: ExecutionWorkStatusV1::Complete,
            account_starts: Some(1),
            entered_scoring_bars: Some(2),
            scored_bars: Some(2),
            opening_baseline_observations: Some(1),
            commands: Some(3),
            fills: Some(2),
            last_entered_bar: Some(1),
            last_completed_bar: Some(1),
            capture_complete: true,
            ..active
        }
    );

    let mut edited_copy = terminal.clone();
    edited_copy.request_fingerprint = [0xff; 32];
    edited_copy.commands = None;
    edited_copy.capture_complete = false;
    assert_ne!(edited_copy, terminal);
    assert_eq!(probe.snapshot(), terminal);
    probe.record_fills(1);
    assert!(!probe.snapshot().capture_complete);
    assert_eq!(terminal.fills, Some(2));
    assert!(terminal.capture_complete);
}
