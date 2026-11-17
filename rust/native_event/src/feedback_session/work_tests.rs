use super::*;
use quantbt_engine::FullMarketData;
use quantbt_engine::session::InteractiveWorkSnapshotV1;
use std::sync::Arc;

fn session() -> NativeFeedbackSessionCore {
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
    NativeFeedbackSessionCore::wrap(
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
        .unwrap(),
    )
}

fn buy(session: &mut NativeFeedbackSessionCore) -> FeedbackStepCore {
    let mut codes = [0; CODE_WIDTH];
    codes[2] = 1;
    codes[6] = 7;
    for slot in [7, 8, 9, 10] {
        codes[slot] = -1;
    }
    session
        .execute_step(&codes, &[1.0, 0.0, 0.0], &[-1])
        .unwrap()
}

fn baseline(session: &mut NativeFeedbackSessionCore) -> FeedbackStepCore {
    session.begin(0).unwrap();
    let output = buy(session);
    session.commit().unwrap();
    output
}

fn work(session: &NativeFeedbackSessionCore) -> InteractiveWorkSnapshotV1 {
    session
        .open_ref()
        .unwrap()
        .interactive_execution_work_snapshot()
        .unwrap()
}

fn snapshot<'py>(session: &NativeFeedbackSessionCore, py: Python<'py>) -> Bound<'py, PyDict> {
    session.physical_work_snapshot(py).unwrap().unwrap()
}

fn counts(value: &Bound<'_, PyDict>) -> [Option<u64>; 7] {
    [
        "account_starts",
        "execution_attempts",
        "successful_attempts",
        "committed_steps",
        "commands",
        "committed_fills",
        "pending_fills",
    ]
    .map(|key| value.get_item(key).unwrap().unwrap().extract().unwrap())
}

#[test]
fn capture_is_opt_in_and_snapshot_getters_never_advance() {
    Python::initialize();
    Python::attach(|py| {
        let mut session = session();
        assert!(matches!(
            session.session.as_ref(),
            Some(FeedbackOwner::Legacy(_))
        ));
        assert!(session.physical_work_snapshot(py).unwrap().is_none());
        assert_eq!(session.next_bar().unwrap(), 0);
        assert!(session.finish_physical_work_capture(py, true).is_err());
        assert!(session.physical_work_snapshot(py).unwrap().is_none());

        session
            .begin_physical_work_capture(&"61".repeat(32))
            .unwrap();
        let initial = work(&session);
        let first = snapshot(&session, py);
        assert_eq!(counts(&first), [Some(0); 7]);
        assert!(first.eq(snapshot(&session, py)).unwrap());
        assert_eq!(work(&session), initial);
        assert_eq!(session.next_bar().unwrap(), 0);
        assert!(
            session
                .open_ref()
                .unwrap()
                .active_bar_transaction()
                .is_none()
        );
        assert!(first.get_item("scored_bars").unwrap().unwrap().is_none());
        assert_eq!(
            first
                .get_item("scoring_status")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED"
        );
        assert!(
            !first
                .get_item("six_counter_complete")
                .unwrap()
                .unwrap()
                .extract::<bool>()
                .unwrap()
        );
        assert_eq!(
            first
                .get_item("request_fingerprint")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "61".repeat(32)
        );
        let finished = session.finish_physical_work_capture(py, true).unwrap();
        assert_eq!(counts(&finished), [Some(0); 7]);
        assert_eq!(initial.status, "ACTIVE");
        assert_eq!(work(&session).status, "COMPLETE");
    });
}

#[test]
fn baseline_suppresses_commands_and_execute_step_retry_commits_only_one_fill() {
    Python::initialize();
    Python::attach(|py| {
        let (mut captured, mut off) = (session(), session());
        captured
            .begin_physical_work_capture(&"61".repeat(32))
            .unwrap();
        let initial = baseline(&mut captured);
        assert_eq!(initial, baseline(&mut off));
        assert_eq!(initial.positions, vec![0.0]);
        assert!(initial.fill_qty.is_empty());
        assert!(initial.event_kind.is_empty());
        assert_eq!(
            counts(&snapshot(&captured, py)),
            [
                Some(1),
                Some(1),
                Some(1),
                Some(1),
                Some(0),
                Some(0),
                Some(0)
            ]
        );

        captured.begin(1).unwrap();
        let first = buy(&mut captured);
        assert_eq!(first.positions, vec![1.0]);
        assert_eq!(first.fill_qty, vec![1.0]);
        let tentative = work(&captured);
        assert_eq!(tentative.commands, Some(1));
        assert_eq!(tentative.committed_fills, Some(0));
        assert_eq!(tentative.pending_fills, Some(1));
        assert!(tentative.transaction_active);
        let pending_payload = snapshot(&captured, py);
        assert!(pending_payload.eq(snapshot(&captured, py)).unwrap());
        assert_eq!(captured.next_bar().unwrap(), 2);
        assert_eq!(work(&captured), tentative);
        assert!(captured.finish_physical_work_capture(py, true).is_err());
        assert_eq!(work(&captured), tentative);

        // Calling the binding again must take its automatic retry path.
        assert_eq!(buy(&mut captured), first);
        assert_eq!(work(&captured).commands, Some(2));
        assert_eq!(work(&captured).pending_fills, Some(1));
        assert_eq!(work(&captured).committed_fills, Some(0));
        captured.commit().unwrap();
        off.begin(1).unwrap();
        assert_eq!(buy(&mut off), first);
        off.commit().unwrap();
        assert_eq!(
            captured.open_ref().unwrap().equity.to_bits(),
            off.open_ref().unwrap().equity.to_bits()
        );
        assert_eq!(
            captured.open_ref().unwrap().positions,
            off.open_ref().unwrap().positions
        );
        assert_eq!(captured.next_bar().unwrap(), 2);
        let finished = captured.finish_physical_work_capture(py, true).unwrap();
        assert_eq!(
            counts(&finished),
            [
                Some(1),
                Some(3),
                Some(3),
                Some(2),
                Some(2),
                Some(1),
                Some(0)
            ]
        );
        let final_work = work(&captured);
        assert_eq!(final_work.last_committed_bar, Some(1));
        assert!(!final_work.transaction_active);
        assert!(final_work.physical_capture_complete);
        assert_eq!(tentative.pending_fills, Some(1));
        assert!(off.physical_work_snapshot(py).unwrap().is_none());
    });
}

#[test]
fn abort_retains_physical_commands_without_committing_tentative_fills() {
    Python::initialize();
    Python::attach(|py| {
        let mut session = session();
        session
            .begin_physical_work_capture(&"61".repeat(32))
            .unwrap();
        baseline(&mut session);
        session.begin(1).unwrap();
        buy(&mut session);
        let tentative = snapshot(&session, py);
        session.abort().unwrap();
        assert_eq!(session.next_bar().unwrap(), 1);
        assert_eq!(session.open_ref().unwrap().equity, 10_000.0);
        assert_eq!(session.open_ref().unwrap().positions, vec![0.0]);
        assert!(session.buffers.fills.qty.is_empty());
        let aborted = session.finish_physical_work_capture(py, true).unwrap();
        assert_eq!(
            counts(&aborted),
            [
                Some(1),
                Some(2),
                Some(2),
                Some(1),
                Some(1),
                Some(0),
                Some(0)
            ]
        );
        assert_eq!(work(&session).last_committed_bar, Some(0));
        assert!(!work(&session).transaction_active);
        assert_eq!(
            counts(&tentative),
            [
                Some(1),
                Some(2),
                Some(2),
                Some(1),
                Some(1),
                Some(0),
                Some(1)
            ]
        );
    });
}

#[test]
fn failed_finish_preserves_pending_work_after_abort_and_requires_reset() {
    Python::initialize();
    Python::attach(|py| {
        let mut session = session();
        session
            .begin_physical_work_capture(&"61".repeat(32))
            .unwrap();
        baseline(&mut session);
        session.begin(1).unwrap();
        buy(&mut session);
        let failed = session.finish_physical_work_capture(py, false).unwrap();
        let frozen = work(&session);
        assert_eq!(frozen.status, "FAILED");
        assert!(frozen.transaction_active);
        assert!(!frozen.physical_capture_complete);
        assert_eq!(
            counts(&failed),
            [
                Some(1),
                Some(2),
                Some(2),
                Some(1),
                Some(1),
                Some(0),
                Some(1)
            ]
        );
        session.abort().unwrap();
        assert_eq!(work(&session), frozen);
        assert!(failed.eq(snapshot(&session, py)).unwrap());
        assert_eq!(session.open_ref().unwrap().positions, vec![0.0]);
        assert!(
            session
                .begin_physical_work_capture(&"62".repeat(32))
                .is_err()
        );
        assert!(session.finish_physical_work_capture(py, false).is_err());
        assert_eq!(work(&session), frozen);
    });
}

#[test]
fn reset_and_close_clear_live_capture_without_changing_detached_snapshots() {
    Python::initialize();
    Python::attach(|py| {
        let mut session = session();
        session
            .begin_physical_work_capture(&"61".repeat(32))
            .unwrap();
        baseline(&mut session);
        session.begin(1).unwrap();
        buy(&mut session);
        let pending = snapshot(&session, py);
        let old = work(&session);
        session.reset().unwrap();
        assert!(session.physical_work_snapshot(py).unwrap().is_none());
        assert_eq!(session.next_bar().unwrap(), 0);
        assert_eq!(session.open_ref().unwrap().positions, vec![0.0]);
        assert_eq!(session.open_ref().unwrap().equity, 10_000.0);
        session
            .begin_physical_work_capture(&"62".repeat(32))
            .unwrap();
        assert_eq!(counts(&snapshot(&session, py)), [Some(0); 7]);
        baseline(&mut session);
        let finished = session.finish_physical_work_capture(py, true).unwrap();
        let frozen = work(&session);
        assert!(
            session
                .begin_physical_work_capture(&"63".repeat(32))
                .is_err()
        );
        session.begin(1).unwrap();
        buy(&mut session);
        session.commit().unwrap();
        assert_eq!(work(&session), frozen);
        assert!(finished.eq(snapshot(&session, py)).unwrap());
        finished.set_item("commands", 999).unwrap();
        assert_eq!(counts(&snapshot(&session, py))[4], Some(0));
        session.close();
        assert!(session.session.is_none());
        assert_eq!(
            counts(&pending),
            [
                Some(1),
                Some(2),
                Some(2),
                Some(1),
                Some(1),
                Some(0),
                Some(1)
            ]
        );
        assert_eq!(old.request_fingerprint, [0x61; 32]);
        assert_eq!(old.pending_fills, Some(1));
        assert_eq!(frozen.request_fingerprint, [0x62; 32]);
        assert_eq!(frozen.committed_fills, Some(0));
        assert_eq!(counts(&finished)[4], Some(999));
        let errors = [
            session
                .begin_physical_work_capture("not-a-fingerprint")
                .err()
                .unwrap(),
            session.physical_work_snapshot(py).err().unwrap(),
            session
                .finish_physical_work_capture(py, true)
                .err()
                .unwrap(),
            session
                .finish_physical_work_capture(py, false)
                .err()
                .unwrap(),
        ];
        for error in errors {
            assert!(error.is_instance_of::<PyRuntimeError>(py));
            assert_eq!(
                error.value(py).str().unwrap().to_str().unwrap(),
                "feedback session is closed"
            );
        }
    });
}

#[test]
fn identity_and_preflight_rejections_leave_the_existing_transaction_untouched() {
    Python::initialize();
    Python::attach(|py| {
        let mut session = session();
        for invalid in [
            "".to_owned(),
            "A1".repeat(32),
            "g1".repeat(32),
            "a".repeat(63),
        ] {
            let error = session.begin_physical_work_capture(&invalid).err().unwrap();
            assert!(error.is_instance_of::<PyValueError>(py));
            assert!(session.physical_work_snapshot(py).unwrap().is_none());
            assert_eq!(session.next_bar().unwrap(), 0);
        }
        session
            .begin_physical_work_capture(&"61".repeat(32))
            .unwrap();
        let attached = work(&session);
        assert!(
            session
                .begin_physical_work_capture(&"62".repeat(32))
                .is_err()
        );
        assert_eq!(work(&session), attached);
        assert!(session.begin(1).is_err());
        assert_eq!(work(&session), attached);
        session.begin(0).unwrap();
        let pending = work(&session);
        assert!(session.commit().is_err());
        assert!(session.execute_step(&[0; CODE_WIDTH], &[], &[-1]).is_err());
        assert!(session.finish_physical_work_capture(py, true).is_err());
        assert_eq!(work(&session), pending);
        assert_eq!(session.next_bar().unwrap(), 0);
        assert_eq!(
            session.open_ref().unwrap().active_bar_transaction(),
            Some(0)
        );
        session.abort().unwrap();
        let error = session.financial_actual_work_snapshot().err().unwrap();
        assert!(error.is_instance_of::<PyRuntimeError>(py));
        assert_eq!(
            error.value(py).str().unwrap().to_str().unwrap(),
            "financial work requires financial_request"
        );
        assert_eq!(work(&session), attached);
    });
}
