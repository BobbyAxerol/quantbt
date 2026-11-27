use quantbt_domain::commands::LegacyCommandTapeV4;
use quantbt_domain::ids::TimestampNs;
use quantbt_engine::StaticOutputProfile;
use quantbt_engine::session::causal_clock::{
    ActorV1, ClockConfigV1, ClockEventV1, ClockInstantV1, ClockPhaseV1, EventIdV1, EventTimesV1,
    PhasePolicyIdV1, SourceIdV1,
};
use quantbt_engine::{
    CODE_WIDTH, CallerStateV1, FullMarketData, FullSession, FullStepResult, RuntimeErrorCodeV1,
    VALUE_WIDTH,
};
use std::sync::Arc;
use std::time::Instant;

fn market() -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            vec![0, 1, 2, 3, 4],
            vec![100.; 5],
            vec![110.; 5],
            vec![90.; 5],
            vec![100.; 5],
            vec![100.; 5],
            vec![0., 0., 0.001, 0., 0.],
            vec![false, false, true, false, false],
            1,
        )
        .unwrap(),
    )
}
fn session(market: Arc<FullMarketData>) -> FullSession {
    FullSession::new(
        market,
        vec![1.],
        vec![5.],
        vec![0.0004],
        20_000.,
        0.005,
        0.,
        true,
    )
    .unwrap()
}
fn run(engine: &mut FullSession, bar: usize, place: bool) -> FullStepResult {
    if place {
        let mut codes = [0; CODE_WIDTH];
        codes[2] = 1;
        codes[3] = 0;
        codes[6] = 123;
        codes[7] = -1;
        codes[8] = -1;
        codes[9] = -1;
        codes[10] = -1;
        engine.step(bar, &codes, &[2., 0., 0.], &[-1], 1).unwrap()
    } else {
        engine.step(bar, &[], &[], &[], 0).unwrap()
    }
}

#[test]
fn cancel_is_local_and_reset_expires_old_tokens() {
    let tape = market();
    let mut a = session(tape.clone());
    let mut b = session(tape);
    run(&mut a, 0, false);
    run(&mut a, 1, true);
    let before = a.equity;
    let token = a.cancellation_handle();
    token.cancel();
    assert!(a.step(2, &[], &[], &[], 0).is_err());
    let status = a.runtime_status();
    assert_eq!(status.committed_bar, Some(1));
    assert_eq!(status.next_bar, 2);
    assert_eq!(status.failure.unwrap().code, RuntimeErrorCodeV1::Canceled);
    assert_eq!(a.equity, before);
    assert_eq!(a.positions, vec![2.]);
    run(&mut b, 0, false);
    a.reset();
    token.cancel();
    run(&mut a, 0, false);
    assert!(a.runtime_status().ready);
}

#[test]
fn deadline_does_not_create_phantom_bar_or_reset_account() {
    let mut engine = session(market());
    run(&mut engine, 0, false);
    engine.set_deadline(Some(Instant::now()));
    assert!(engine.step(1, &[], &[], &[], 0).is_err());
    assert_eq!(
        engine.runtime_status().failure.unwrap().code,
        RuntimeErrorCodeV1::Deadline
    );
    assert_eq!(engine.next_bar(), 1);
    assert_eq!(engine.equity, 20_000.);
}

#[test]
fn structural_validation_never_overflows_or_poisons_pristine_account() {
    let mut engine = session(market());
    assert!(engine.step(0, &[], &[], &[], usize::MAX).is_err());
    assert!(engine.runtime_status().ready);
    run(&mut engine, 0, false);
    assert!(
        engine
            .step(1, &[0; CODE_WIDTH], &[0.; VALUE_WIDTH], &[], 1)
            .is_err()
    );
    assert!(engine.runtime_status().ready);
}

#[test]
fn failed_output_keeps_committed_fill_and_disallows_retry() {
    let mut engine = session(market());
    run(&mut engine, 0, false);
    run(&mut engine, 1, true);
    let before = engine.equity;
    let failure = engine.mark_output_incomplete("mandatory chunk flush failed".to_owned());
    assert_eq!(failure.committed_bar, Some(1));
    assert_eq!(failure.code, RuntimeErrorCodeV1::OutputIncomplete);
    assert!(engine.step(2, &[], &[], &[], 0).is_err());
    assert_eq!(engine.equity, before);
    assert_eq!(engine.positions, vec![2.]);
    assert!(
        engine
            .checkpoint_session(CallerStateV1::new("stateless.v1".into(), vec![]).unwrap())
            .is_err()
    );
}

#[test]
fn tentative_step_is_not_durable_until_explicit_commit() {
    let mut engine = session(market());
    run(&mut engine, 0, false);
    engine.begin_bar_transaction(1).unwrap();
    run(&mut engine, 1, true);
    assert_eq!(engine.runtime_status().committed_bar, Some(0));
    assert!(
        engine
            .checkpoint_session(CallerStateV1::new("stateless.v1".into(), vec![]).unwrap())
            .is_err()
    );
    engine.retry_bar_transaction().unwrap();
    assert_eq!(engine.positions, vec![0.]);
    run(&mut engine, 1, true);
    engine.commit_bar_transaction().unwrap();
    assert_eq!(engine.runtime_status().committed_bar, Some(1));
    assert!(engine.retry_bar_transaction().is_err());
}

#[test]
fn fresh_resume_preserves_inventory_funding_and_driver_bytes_at_every_boundary() {
    for cut in 0..5 {
        let tape = market();
        let mut one = session(tape.clone());
        for bar in 0..=cut {
            run(&mut one, bar, bar == 1);
        }
        let caller =
            CallerStateV1::new("certified.test_driver.v1".into(), vec![cut as u8, 17, 99]).unwrap();
        let snap = one.checkpoint_session(caller.clone()).unwrap();
        assert!(snap.durable_bytes().unwrap().starts_with(b"QBTSC003"));
        let mut resumed = session(tape);
        assert_eq!(
            resumed.restore_session(&snap, caller.schema()).unwrap(),
            caller
        );
        for bar in cut + 1..5 {
            let a = run(&mut one, bar, bar == 1);
            let b = run(&mut resumed, bar, bar == 1);
            assert_eq!(
                (a.equity, a.fee, a.funding, a.turnover),
                (b.equity, b.fee, b.funding, b.turnover)
            );
            assert_eq!(a.positions, b.positions);
            assert_eq!(a.fills, b.fills);
            assert_eq!(a.events, b.events);
        }
        assert_eq!(one.equity, resumed.equity);
        assert_eq!(
            one.runtime_status().committed_bar,
            resumed.runtime_status().committed_bar
        );
    }
}

#[test]
fn restore_refuses_wrong_market_codec_economics_and_nonpristine_target() {
    let tape = market();
    let mut original = session(tape.clone());
    run(&mut original, 0, false);
    let snap = original
        .checkpoint_session(CallerStateV1::new("test.v1".into(), vec![]).unwrap())
        .unwrap();
    assert!(session(market()).restore_session(&snap, "test.v1").is_err());
    let mut target = session(tape.clone());
    assert!(target.restore_session(&snap, "wrong.v1").is_err());
    target.fee_rates[0] = 0.001;
    assert!(target.restore_session(&snap, "test.v1").is_err());
    let mut target = session(tape);
    run(&mut target, 0, false);
    assert!(target.restore_session(&snap, "test.v1").is_err());
    assert!(CallerStateV1::new("".into(), vec![]).is_err());
}

fn clock_config() -> ClockConfigV1 {
    ClockConfigV1 {
        phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
        max_events: 64,
        max_causes_per_event: 8,
        max_events_per_timestamp: 16,
        max_microstep: 16,
    }
}
fn event(id: u64, ts: i64) -> ClockEventV1 {
    ClockEventV1 {
        id: EventIdV1(id),
        source: SourceIdV1(1),
        source_sequence: id,
        actor: ActorV1::Exchange,
        times: EventTimesV1 {
            economic: TimestampNs(ts),
            available: TimestampNs(ts),
            received: TimestampNs(ts + 2),
        },
        at: ClockInstantV1 {
            ts: TimestampNs(ts),
            microstep: 0,
        },
        phase: ClockPhaseV1::Execution,
        causes: vec![],
    }
}

#[test]
fn same_owner_checkpoint_retains_pending_events_and_transaction_retry_restores_clock() {
    let tape = market();
    let mut original = session(tape.clone());
    original.configure_causal_clock(clock_config()).unwrap();
    original
        .admit_causal_events(&[event(1, 10), event(2, 12)])
        .unwrap();
    original.seal_causal_inputs(TimestampNs(100)).unwrap();
    run(&mut original, 0, false);
    assert_eq!(
        original.next_causal_event().unwrap().unwrap().id,
        EventIdV1(1)
    );
    let snap = original
        .checkpoint_session(CallerStateV1::new("test.v1".into(), vec![42]).unwrap())
        .unwrap();
    let mut resumed = session(tape);
    resumed.configure_causal_clock(clock_config()).unwrap();
    resumed.restore_session(&snap, "test.v1").unwrap();
    original.begin_bar_transaction(1).unwrap();
    assert_eq!(
        original.next_causal_event().unwrap().unwrap().id,
        EventIdV1(2)
    );
    run(&mut original, 1, true);
    original.retry_bar_transaction().unwrap();
    assert_eq!(
        original.next_causal_event().unwrap(),
        resumed.next_causal_event().unwrap()
    );
    let a = run(&mut original, 1, true);
    original.commit_bar_transaction().unwrap();
    let b = run(&mut resumed, 1, true);
    assert_eq!(a.equity, b.equity);
    assert_eq!(original.causal_clock(), resumed.causal_clock());
    original.reset();
    assert_eq!(original.causal_clock().unwrap().pending_len(), 0);
    assert!(original.causal_clock().unwrap().frontier().is_none());
}

#[test]
fn post_commit_reducer_failure_preserves_financial_facts_and_poisons_static_and_dynamic() {
    let tape = Arc::new(
        FullMarketData::new(
            vec![0, 2, 1, 3],
            vec![100.; 4],
            vec![100.; 4],
            vec![100.; 4],
            vec![100.; 4],
            vec![100.; 4],
            vec![0.; 4],
            vec![false; 4],
            1,
        )
        .unwrap(),
    );
    let mut codes = [0; CODE_WIDTH];
    codes[2] = 1;
    codes[6] = 123;
    codes[7..11].fill(-1);
    let commands = LegacyCommandTapeV4 {
        offsets_by_bar: &[0, 0, 1, 1, 1],
        codes: &codes,
        values: &[2., 0., 0.],
        expiry: &[-1],
        n_bars: 4,
    }
    .translate(1)
    .unwrap();
    for dynamic in [false, true] {
        let mut engine = session(tape.clone());
        let result = if dynamic {
            engine
                .run_typed_dynamic_output_v1(StaticOutputProfile::Audit, |bar, _, out| {
                    out.extend_from_slice(commands.commands_at(bar));
                    Ok(())
                })
                .map(|_| ())
        } else {
            engine.run_typed_audit_v1(&commands).map(|_| ())
        };
        assert!(result.is_err());
        assert_eq!(engine.runtime_status().committed_bar, Some(2));
        assert_eq!(
            engine.runtime_status().failure.unwrap().code,
            RuntimeErrorCodeV1::OutputIncomplete
        );
        assert_eq!(engine.positions, vec![2.]);
        assert_eq!(engine.equity, 19_999.92);
        assert!(
            engine
                .checkpoint_session(CallerStateV1::new("test.v1".into(), vec![]).unwrap())
                .is_err()
        );
        assert!(engine.step(3, &[], &[], &[], 0).is_err());
    }
}

#[test]
fn command_provider_failure_or_panic_does_not_authorize_resume_or_retry() {
    for panic in [false, true] {
        let mut engine = session(market());
        let result = engine.run_typed_dynamic_output_v1(StaticOutputProfile::Score, |_, _, _| {
            if panic {
                panic!("fault at provider boundary");
            }
            Err("fault at provider boundary".to_owned())
        });
        assert!(result.is_err());
        assert!(!engine.runtime_status().ready);
        assert_eq!(engine.runtime_status().committed_bar, Some(0));
        assert_eq!(engine.equity, 20_000.);
    }
}

#[test]
fn checkpoint_restore_preserves_target_lifetime_and_operational_deadline() {
    let tape = market();
    let mut original = session(tape.clone());
    run(&mut original, 0, false);
    let snap = original
        .checkpoint_session(CallerStateV1::new("test.v1".into(), vec![]).unwrap())
        .unwrap();
    let mut target = session(tape);
    for _ in 0..5 {
        target.reset();
    }
    let end = Instant::now() + std::time::Duration::from_secs(60);
    target.set_deadline(Some(end));
    target.restore_session(&snap, "test.v1").unwrap();
    assert_eq!(target.session_reset_count(), 5);
    assert_eq!(target.runtime_status().epoch, 6);
    assert_eq!(target.deadline(), Some(end));
    run(&mut target, 1, false);
}

#[test]
fn nonfinite_account_seed_parameters_fail_before_session_creation() {
    for bad in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert!(
            FullSession::new(
                market(),
                vec![1.],
                vec![bad],
                vec![0.],
                20_000.,
                0.,
                0.,
                false
            )
            .is_err()
        );
        assert!(
            FullSession::new(
                market(),
                vec![bad],
                vec![1.],
                vec![0.],
                20_000.,
                0.,
                0.,
                false
            )
            .is_err()
        );
        assert!(
            FullSession::new(
                market(),
                vec![1.],
                vec![1.],
                vec![bad],
                20_000.,
                0.,
                0.,
                false
            )
            .is_err()
        );
        assert!(
            FullSession::new(market(), vec![1.], vec![1.], vec![0.], bad, 0., 0., false).is_err()
        );
    }
}
