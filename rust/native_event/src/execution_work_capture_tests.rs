use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::mpsc;

fn identity(ordinal: usize) -> WorkIdentity {
    WorkIdentity {
        input_ordinal: ordinal,
        request_fingerprint: "31".repeat(32),
        route: Some(ExecutionWorkRouteV1::DirectTarget),
        runtime_id: Some(17),
        runtime_generation: Some(4),
        candidate_id: Some(9),
        fold_id: Some(2),
        scenario_id: Some(3),
    }
}

fn capture(rows: usize) -> NativeActualWorkCaptureCore {
    NativeActualWorkCaptureCore::new(rows).unwrap()
}

fn complete_probe() -> ExecutionWorkSnapshotV1 {
    let mut probe = ExecutionWorkProbeV1::new();
    execute_fixture(Some(&mut probe)).unwrap();
    probe.snapshot()
}

// An authored probe fixture, not a financial request or Python endpoint.
fn execute_fixture(probe: Option<&mut ExecutionWorkProbeV1>) -> Result<usize, String> {
    if let Some(probe) = probe {
        let mut run = probe
            .begin(ExecutionWorkRouteV1::DirectTarget, [0x31; 32])
            .unwrap();
        run.probe().record_account_start();
        run.probe().enter_scoring_bar(0);
        run.probe().complete_scoring_bar(0, true);
        run.probe().enter_scoring_bar(1);
        run.probe().record_commands(5);
        run.probe().record_fills(3);
        run.probe().complete_scoring_bar(1, false);
        run.finish(true);
    }
    Ok(71)
}

fn publish(ticket: &WorkCaptureTicket, ordinal: usize) {
    ticket.record(ordinal, Some(complete_probe()), "NATIVE_SUCCESS");
    ticket.received(ordinal);
}

#[test]
fn finite_positive_capacity_and_failed_admission_leave_capsule_fresh() {
    assert!(NativeActualWorkCaptureCore::new(0).is_err());
    assert!(NativeActualWorkCaptureCore::new(65_537).is_err());
    assert!(NativeActualWorkCaptureCore::new(65_536).is_ok());
    let capsule = capture(1);
    assert!(capsule.begin(Vec::new()).is_err());
    assert!(capsule.begin(vec![identity(0), identity(1)]).is_err());
    assert!(capsule.snapshot().is_err());
    let call = capsule.begin(vec![identity(0)]).unwrap();
    assert!(capsule.begin(vec![identity(0)]).is_err());
    drop(call);
    assert!(capsule.begin(vec![identity(0)]).is_err());
    assert_eq!(capsule.snapshot().unwrap().call_status(), "ABANDONED");
}

#[test]
fn ordinal_roster_and_canonical_fingerprints_are_checked_before_binding() {
    let capsule = capture(2);
    assert!(capsule.begin(vec![identity(1)]).is_err());
    assert!(capsule.begin(vec![identity(0), identity(0)]).is_err());
    assert!(capsule.begin(vec![identity(0), identity(2)]).is_err());
    for bad in ["ab".repeat(31), "AB".repeat(32), "zz".repeat(32)] {
        let mut row = identity(0);
        row.request_fingerprint = bad;
        assert!(capsule.begin(vec![row]).is_err());
    }
    let call = capsule.begin(vec![identity(1), identity(0)]).unwrap();
    let batch = call.finish(false);
    assert_eq!(batch.inner.rows[0].identity, identity(0));
    assert_eq!(batch.inner.rows[1].identity, identity(1));
}

#[test]
fn checked_ids_are_unique_not_account_starts_and_overflow_never_wraps() {
    let first = capture(1).begin(vec![identity(0)]).unwrap().finish(false);
    let second = capture(1).begin(vec![identity(0)]).unwrap().finish(false);
    assert_ne!(first.call_id(), second.call_id());
    assert_ne!(first.call_id(), 0);
    assert_eq!(first.inner.rows[0].counts.account_starts, None);
    let local = AtomicU64::new(u64::MAX - 1);
    assert_eq!(allocate_call_id(&local).unwrap(), u64::MAX - 1);
    assert!(allocate_call_id(&local).is_err());
    assert_eq!(local.load(Ordering::Relaxed), u64::MAX);
    assert!(allocate_call_id(&AtomicU64::new(0)).is_err());
}

#[test]
fn ready_and_active_getters_deny_even_after_native_receipt() {
    let capsule = capture(1);
    assert!(capsule.snapshot().is_err());
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    publish(&ticket, 0);
    ticket.map_output(0, 0);
    assert!(capsule.snapshot().is_err());
    let batch = call.finish(true);
    assert_eq!(batch.call_status(), "COMPLETE");
    assert_eq!(batch.capture_status(), "COMPLETE");
    assert!(batch.capture_complete());
    assert_eq!(capsule.snapshot().unwrap().inner, batch.inner);
}

#[test]
fn direct_identity_and_native_binding_accept_each_qualified_route_without_prepared_state() {
    for route in [
        ExecutionWorkRouteV1::DirectTarget,
        ExecutionWorkRouteV1::SharedPortfolioTarget,
        ExecutionWorkRouteV1::GenericExecution,
        ExecutionWorkRouteV1::Intrabar,
    ] {
        let binding = WorkIdentity::direct("3f".repeat(32), route);
        assert_eq!(binding.input_ordinal, 0);
        assert_eq!(binding.runtime_id, None);
        assert_eq!(binding.runtime_generation, None);
        assert_eq!(binding.candidate_id, None);
        assert_eq!(binding.fold_id, None);
        assert_eq!(binding.scenario_id, None);
        let mut probe = ExecutionWorkProbeV1::new();
        probe.begin(route, [0x3f; 32]).unwrap().finish(false);
        let capsule = capture(1);
        let call = capsule.begin(vec![binding.clone()]).unwrap();
        let ticket = call.ticket();
        ticket.record(0, Some(probe.snapshot()), "NATIVE_ERROR");
        ticket.received(0);
        let batch = call.finish(false);
        assert_eq!(batch.inner.rows[0].identity, binding);
        assert_eq!(batch.inner.rows[0].counts.account_starts, Some(0));
        assert!(batch.capture_complete());
    }
}

#[test]
fn successful_call_without_explicit_output_mapping_is_incomplete() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    publish(&call.ticket(), 0);
    let batch = call.finish(true);
    assert_eq!(batch.call_status(), "COMPLETE");
    assert_eq!(batch.capture_status(), "INCOMPLETE");
    assert!(!batch.capture_complete());
    let row = &batch.inner.rows[0];
    assert_eq!(row.output_ordinal, None);
    assert_eq!(row.native_capture_complete, Some(true));
    assert_eq!(row.counts.scored_bars, Some(2));
    assert_eq!(row.unavailable_reason, Some("MISSING_OUTPUT_MAPPING"));
}

#[test]
fn duplicate_labels_keep_physical_ordinals_and_explicit_sorted_output_mapping() {
    let capsule = capture(3);
    let roster = vec![identity(2), identity(0), identity(1)];
    let call = capsule.begin(roster).unwrap();
    let ticket = call.ticket();
    for ordinal in [2, 0, 1] {
        publish(&ticket, ordinal);
    }
    for (input, output) in [(2, 0), (0, 1), (1, 2)] {
        ticket.map_output(input, output);
    }
    let batch = call.finish(true);
    assert!(batch.capture_complete());
    for (input, output) in [(0, 1), (1, 2), (2, 0)] {
        let row = &batch.inner.rows[input];
        assert_eq!(row.identity, identity(input));
        assert_eq!(row.output_ordinal, Some(output));
        assert_eq!(row.counts.fills, Some(3));
    }
}

#[test]
fn publication_is_not_receipt_and_unreceived_future_values_are_fully_masked() {
    let capsule = capture(3);
    let call = capsule
        .begin(vec![identity(0), identity(1), identity(2)])
        .unwrap();
    let ticket = call.ticket();
    publish(&ticket, 0);
    ticket.record(1, Some(complete_probe()), "NATIVE_SUCCESS");
    ticket.record(2, None, "QUEUED_CANCELED");
    let batch = call.finish(false);
    assert_eq!(batch.received_rows(), 1);
    assert_eq!(batch.inner.rows[0].counts.scored_bars, Some(2));
    for ordinal in [1, 2] {
        let row = &batch.inner.rows[ordinal];
        assert_eq!(row.identity, identity(ordinal));
        assert!(!row.received);
        assert_eq!(row.counts, WorkCounts::default());
        assert_eq!(row.outcome, None);
        assert_eq!(row.native_status, None);
        assert_eq!(row.native_capture_complete, None);
        assert_eq!(row.progress_valid, None);
        assert_eq!(row.scoring_unit, None);
        assert_eq!(row.output_ordinal, None);
        assert_eq!(row.capture_status, "UNRECEIVED");
        assert_eq!(row.unavailable_reason, Some("NOT_RECEIVED"));
    }
}

#[test]
fn queued_cancellation_is_received_nonexecution_not_an_unavailable_zero_guess() {
    let capsule = capture(2);
    let mut unknown = identity(1);
    unknown.route = None;
    let call = capsule.begin(vec![identity(0), unknown.clone()]).unwrap();
    let ticket = call.ticket();
    ticket.record(0, None, "QUEUED_CANCELED");
    ticket.received(0);
    ticket.record(1, None, "NATIVE_SUCCESS");
    ticket.received(1);
    let batch = call.finish(false);
    let canceled = &batch.inner.rows[0];
    assert_eq!(canceled.counts, WorkCounts::nonexecution());
    assert_eq!(canceled.native_status, None);
    assert_eq!(canceled.outcome, Some("QUEUED_CANCELED"));
    assert!(canceled.capture_complete);
    let unavailable = &batch.inner.rows[1];
    assert_eq!(unavailable.identity, unknown);
    assert_eq!(unavailable.counts, WorkCounts::default());
    assert_eq!(unavailable.unavailable_reason, Some("UNQUALIFIED_OWNER"));
    assert!(!unavailable.capture_complete);
    assert_eq!(batch.capture_status(), "INCOMPLETE");
}

#[test]
fn qualified_owner_missing_probe_is_unknown_not_score_slot_zero() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    ticket.record(0, None, "NATIVE_ERROR");
    ticket.received(0);
    let batch = call.finish(false);
    assert_eq!(batch.inner.rows[0].counts, WorkCounts::default());
    assert_eq!(
        batch.inner.rows[0].unavailable_reason,
        Some("NATIVE_PROBE_UNAVAILABLE")
    );
}

#[test]
fn native_failed_prefix_and_preflight_zero_survive_separate_call_failure() {
    for started in [false, true] {
        let mut probe = ExecutionWorkProbeV1::new();
        let mut run = probe
            .begin(ExecutionWorkRouteV1::DirectTarget, [0x31; 32])
            .unwrap();
        if started {
            run.probe().record_account_start();
            run.probe().enter_scoring_bar(0);
            run.probe().complete_scoring_bar(0, true);
            run.probe().enter_scoring_bar(1);
            run.probe().record_commands(8);
            run.probe().record_fills(2);
        }
        run.finish(false);
        let snapshot = probe.snapshot();
        let capsule = capture(1);
        let call = capsule.begin(vec![identity(0)]).unwrap();
        let ticket = call.ticket();
        ticket.record(0, Some(snapshot.clone()), "NATIVE_ERROR");
        ticket.received(0);
        let batch = call.finish(false);
        assert_eq!(batch.call_status(), "FAILED");
        assert_eq!(batch.inner.rows[0].native_status, Some("FAILED"));
        assert_eq!(
            batch.inner.rows[0].counts,
            WorkCounts::from_probe(&snapshot)
        );
        assert_eq!(
            batch.inner.rows[0].counts.account_starts,
            Some(u64::from(started))
        );
        assert!(batch.capture_complete());
    }
}

#[test]
fn malformed_probe_identity_schema_route_and_nonterminal_publications_invalidate() {
    let original = complete_probe();
    let mut malformed = Vec::new();
    let mut value = original.clone();
    value.request_fingerprint = [0x32; 32];
    malformed.push(value);
    let mut value = original.clone();
    value.route = Some(ExecutionWorkRouteV1::SharedPortfolioTarget);
    malformed.push(value);
    let mut value = original.clone();
    value.schema = "wrong.schema";
    malformed.push(value);
    let mut value = original.clone();
    value.scoring_unit = None;
    malformed.push(value);
    let mut value = original.clone();
    value.status = ExecutionWorkStatusV1::Active;
    malformed.push(value);
    let mut value = original.clone();
    value.status = ExecutionWorkStatusV1::Ready;
    malformed.push(value);
    let mut value = original.clone();
    value.fills = None;
    malformed.push(value);
    let mut value = original;
    value.status = ExecutionWorkStatusV1::Unwound;
    malformed.push(value);
    for probe in malformed {
        let capsule = capture(1);
        let call = capsule.begin(vec![identity(0)]).unwrap();
        let ticket = call.ticket();
        ticket.record(0, Some(probe), "NATIVE_SUCCESS");
        ticket.received(0);
        let batch = call.finish(false);
        assert_eq!(batch.capture_status(), "INVALID");
        assert_eq!(batch.inner.invalid_reason, Some("MALFORMED_PUBLICATION"));
        assert_eq!(batch.inner.rows[0].counts, WorkCounts::default());
        assert_eq!(batch.inner.rows[0].identity, identity(0));
    }
}

#[test]
fn malformed_cancellation_or_outcome_never_certifies_measured_nonexecution() {
    for (probe, outcome) in [
        (Some(complete_probe()), "QUEUED_CANCELED"),
        (None, ""),
        (None, "HAS SPACE"),
    ] {
        let capsule = capture(1);
        let call = capsule.begin(vec![identity(0)]).unwrap();
        let ticket = call.ticket();
        ticket.record(0, probe, outcome);
        ticket.received(0);
        let batch = call.finish(false);
        assert_eq!(batch.capture_status(), "INVALID");
        assert_eq!(batch.inner.rows[0].counts, WorkCounts::default());
    }
}

#[test]
fn duplicate_publication_and_receipt_keep_first_known_native_prefix() {
    for duplicate_receipt in [false, true] {
        let capsule = capture(1);
        let call = capsule.begin(vec![identity(0)]).unwrap();
        let ticket = call.ticket();
        ticket.record(0, Some(complete_probe()), "NATIVE_SUCCESS");
        if duplicate_receipt {
            ticket.received(0);
            ticket.received(0);
        } else {
            ticket.record(0, None, "QUEUED_CANCELED");
            ticket.received(0);
        }
        let batch = call.finish(false);
        assert_eq!(batch.capture_status(), "INVALID");
        assert_eq!(
            batch.inner.rows[0].counts,
            WorkCounts::from_probe(&complete_probe())
        );
        assert_eq!(batch.inner.rows[0].outcome, Some("NATIVE_SUCCESS"));
        assert!(!batch.inner.rows[0].capture_complete);
    }
}

#[test]
fn receipt_before_publication_and_out_of_range_events_are_invalid_without_panics() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    ticket.received(0);
    ticket.record(0, Some(complete_probe()), "NATIVE_SUCCESS");
    ticket.record(usize::MAX, None, "QUEUED_CANCELED");
    ticket.received(usize::MAX);
    let batch = call.finish(false);
    assert_eq!(batch.capture_status(), "INVALID");
    assert_eq!(batch.inner.rows[0].counts, WorkCounts::default());
    assert_eq!(batch.inner.rows[0].outcome, None);
}

#[test]
fn output_mapping_requires_receipt_and_unique_bounded_rows_and_positions() {
    for case in 0..5 {
        let capsule = capture(2);
        let call = capsule.begin(vec![identity(0), identity(1)]).unwrap();
        let ticket = call.ticket();
        if case == 0 {
            ticket.map_output(0, 0);
        }
        publish(&ticket, 0);
        publish(&ticket, 1);
        ticket.map_output(0, 0);
        match case {
            0 => (),
            1 => ticket.map_output(0, 1),
            2 => ticket.map_output(1, 0),
            3 => ticket.map_output(usize::MAX, 1),
            4 => ticket.map_output(1, usize::MAX),
            _ => unreachable!(),
        }
        let batch = call.finish(true);
        assert_eq!(batch.capture_status(), "INVALID");
        assert_eq!(batch.inner.rows[0].output_ordinal, Some(0));
        assert_eq!(batch.inner.rows[1].output_ordinal, None);
    }
}

#[test]
fn failed_transport_masks_even_known_output_mapping_but_retains_native_counters() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    publish(&ticket, 0);
    ticket.map_output(0, 0);
    let batch = call.finish(false);
    assert_eq!(batch.inner.rows[0].output_ordinal, None);
    assert_eq!(batch.inner.rows[0].counts.commands, Some(5));
    assert!(batch.capture_complete());
}

#[test]
fn probe_counter_overflow_retains_other_original_values_not_saturated_guesses() {
    let mut probe = ExecutionWorkProbeV1::new();
    let mut run = probe
        .begin(ExecutionWorkRouteV1::DirectTarget, [0x31; 32])
        .unwrap();
    run.probe().record_account_start();
    run.probe().record_commands(u64::MAX);
    run.probe().record_commands(1);
    run.probe().record_fills(11);
    run.finish(false);
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    ticket.record(0, Some(probe.snapshot()), "NATIVE_ERROR");
    ticket.received(0);
    let batch = call.finish(false);
    let row = &batch.inner.rows[0];
    assert_eq!(row.counts.account_starts, Some(1));
    assert_eq!(row.counts.commands, None);
    assert_eq!(row.counts.fills, Some(11));
    assert_eq!(row.native_capture_complete, Some(false));
    assert_eq!(batch.capture_status(), "INCOMPLETE");
}

#[test]
fn invalid_progress_retains_probe_prefix_without_certifying_capture() {
    let mut probe = complete_probe();
    probe.progress_valid = false;
    probe.capture_complete = false;
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    ticket.record(0, Some(probe.clone()), "NATIVE_ERROR");
    ticket.received(0);
    let batch = call.finish(false);
    assert_eq!(batch.capture_status(), "INVALID");
    assert_eq!(batch.inner.rows[0].counts, WorkCounts::from_probe(&probe));
    assert_eq!(batch.inner.rows[0].progress_valid, Some(false));
}

#[test]
fn poisoned_lock_recovers_best_effort_and_cannot_mask_a_known_prefix() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    publish(&ticket, 0);
    assert!(
        panic::catch_unwind(AssertUnwindSafe(|| {
            let _guard = capsule.shared.lock().unwrap();
            panic!("synthetic mutex poison");
        }))
        .is_err()
    );
    let batch = call.finish(false);
    assert_eq!(batch.capture_status(), "INVALID");
    assert_eq!(batch.inner.invalid_reason, Some("LOCK_POISONED"));
    assert_eq!(batch.inner.rows[0].counts.fills, Some(3));
    assert_eq!(capsule.snapshot().unwrap().inner, batch.inner);
}

#[test]
fn poisoned_fresh_capsule_rejects_begin_and_poison_after_freeze_cannot_rewrite_export() {
    let fresh = capture(1);
    let _ = panic::catch_unwind(AssertUnwindSafe(|| {
        let _guard = fresh.shared.lock().unwrap();
        panic!("poison fresh");
    }));
    assert!(fresh.begin(vec![identity(0)]).is_err());
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    publish(&call.ticket(), 0);
    let batch = call.finish(false);
    let _ = panic::catch_unwind(AssertUnwindSafe(|| {
        let _guard = capsule.shared.lock().unwrap();
        panic!("poison frozen");
    }));
    assert_eq!(capsule.snapshot().unwrap().inner, batch.inner);
    assert_eq!(batch.capture_status(), "COMPLETE");
}

#[test]
fn unfinished_parent_drop_freezes_abandoned_and_unwind_freezes_unwound() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    publish(&call.ticket(), 0);
    drop(call);
    let batch = capsule.snapshot().unwrap();
    assert_eq!(batch.call_status(), "ABANDONED");
    assert_eq!(batch.inner.rows[0].counts.scored_bars, Some(2));
    let capsule = capture(1);
    let _ = panic::catch_unwind(AssertUnwindSafe(|| {
        let call = capsule.begin(vec![identity(0)]).unwrap();
        publish(&call.ticket(), 0);
        panic!("synthetic parent unwind");
    }));
    let batch = capsule.snapshot().unwrap();
    assert_eq!(batch.call_status(), "UNWOUND");
    assert_eq!(batch.inner.rows[0].native_status, Some("COMPLETE"));
    assert_eq!(batch.inner.rows[0].counts.fills, Some(3));
}

#[test]
fn late_worker_publication_receipt_and_mapping_cannot_mutate_frozen_exports() {
    fn is_send<T: Send>() {}
    is_send::<WorkCaptureTicket>();
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    let (release, wait) = mpsc::channel();
    let worker = std::thread::spawn(move || {
        wait.recv().unwrap();
        publish(&ticket, 0);
        ticket.map_output(0, 0);
    });
    let batch = call.finish(false);
    let detached = batch.clone();
    release.send(()).unwrap();
    worker.join().unwrap();
    assert_eq!(capsule.snapshot().unwrap().inner, detached.inner);
    assert_eq!(batch.inner.rows[0].counts, WorkCounts::default());
    assert_eq!(batch.inner.rows[0].native_status, None);
}

#[test]
fn detached_batch_survives_capsule_ticket_and_reset_generation_lifetimes() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    publish(&ticket, 0);
    drop(capsule);
    let first = call.finish(false);
    let detached = first.clone();
    drop(first);
    let next = capture(1);
    let mut reset_identity = identity(0);
    reset_identity.runtime_generation = Some(5);
    let next_call = next.begin(vec![reset_identity.clone()]).unwrap();
    ticket.record(0, None, "QUEUED_CANCELED");
    ticket.received(0);
    drop(ticket);
    let second = next_call.finish(false);
    drop(next);
    assert_ne!(detached.call_id(), second.call_id());
    assert_eq!(detached.inner.rows[0].identity, identity(0));
    assert_eq!(detached.inner.rows[0].counts.fills, Some(3));
    assert_eq!(second.inner.rows[0].identity, reset_identity);
    assert_eq!(second.inner.rows[0].counts.fills, None);
}

#[test]
fn python_metadata_export_is_frozen_independent_and_versioned_without_route_claims() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let call = capsule.begin(vec![identity(0)]).unwrap();
        let ticket = call.ticket();
        publish(&ticket, 0);
        ticket.map_output(0, 0);
        let batch = call.finish(true);
        let frozen = Py::new(py, batch.clone()).unwrap();
        assert_eq!(
            frozen
                .bind(py)
                .get_type()
                .getattr("__module__")
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "_quantbt_native"
        );
        assert!(frozen.bind(py).setattr("call_id", 0).is_err());
        assert!(frozen.bind(py).setattr("capture_complete", false).is_err());
        let first = batch.as_dict(py).unwrap();
        first.set_item("call_status", "INVENTED").unwrap();
        let rows = first
            .get_item("rows")
            .unwrap()
            .unwrap()
            .cast_into::<PyList>()
            .unwrap();
        let row = rows.get_item(0).unwrap().cast_into::<PyDict>().unwrap();
        row.set_item("fills", 999).unwrap();
        row.set_item("candidate_id", 888).unwrap();
        rows.append(PyDict::new(py)).unwrap();
        let second = batch.as_dict(py).unwrap();
        assert_eq!(
            second
                .get_item("schema")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            CAPTURE_SCHEMA_V1
        );
        assert_eq!(
            second
                .get_item("probe_schema")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            EXECUTION_WORK_SCHEMA_V1
        );
        assert_eq!(batch.inner.rows[0].counts.fills, Some(3));
        assert_eq!(batch.inner.rows[0].identity.candidate_id, Some(9));
        assert_eq!(
            second
                .get_item("call_status")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "COMPLETE"
        );
        let second_rows = second
            .get_item("rows")
            .unwrap()
            .unwrap()
            .cast_into::<PyList>()
            .unwrap();
        assert_eq!(second_rows.len(), 1);
        let second_row = second_rows
            .get_item(0)
            .unwrap()
            .cast_into::<PyDict>()
            .unwrap();
        assert_eq!(
            second_row
                .get_item("fills")
                .unwrap()
                .unwrap()
                .extract::<u64>()
                .unwrap(),
            3
        );
        assert_eq!(
            second_row
                .get_item("output_ordinal")
                .unwrap()
                .unwrap()
                .extract::<usize>()
                .unwrap(),
            0
        );
        let module = PyModule::new(py, "synthetic_capture_metadata").unwrap();
        register(&module).unwrap();
        assert_eq!(
            module
                .getattr("EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION")
                .unwrap()
                .extract::<u32>()
                .unwrap(),
            1
        );
        let capture_type = module.getattr("NativeActualWorkCaptureCore").unwrap();
        let default_capture = capture_type.call0().unwrap();
        assert_eq!(
            default_capture
                .getattr("max_rows")
                .unwrap()
                .extract::<usize>()
                .unwrap(),
            1
        );
        assert!(capture_type.call1((0,)).is_err());
        assert!(capture_type.call1((65_537,)).is_err());
        assert!(module.getattr("NativeActualWorkBatchCore").is_ok());
        assert!(module.getattr("all_routes_supported").is_err());
    });
}

#[test]
fn direct_without_capture_is_lazy_and_preserves_legacy_error_and_adapter_flow() {
    Python::initialize();
    Python::attach(|py| {
        let result = run_direct(
            py,
            None,
            || panic!("uncaptured identity must remain lazy"),
            |probe| {
                assert!(probe.is_none());
                Ok(8_usize)
            },
            |value| Ok(value + 1),
        )
        .unwrap();
        assert_eq!(result, 9);
        let error = run_direct::<usize, usize>(
            py,
            None,
            || panic!("uncaptured identity must remain lazy"),
            |_| Err("legacy native error".into()),
            |_| panic!("adapter must not run"),
        )
        .unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert!(error.to_string().contains("legacy native error"));
    });
}

#[test]
fn direct_success_stays_active_through_adapter_then_publishes_output_mapping() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let calls = AtomicUsize::new(0);
        let result = run_direct(
            py,
            Some(&capsule),
            || identity(0),
            |probe| {
                calls.fetch_add(1, Ordering::Relaxed);
                execute_fixture(probe)
            },
            |value| {
                assert!(capsule.snapshot().is_err());
                Ok(value + 1)
            },
        )
        .unwrap();
        assert_eq!(result, 72);
        assert_eq!(calls.load(Ordering::Relaxed), 1);
        let batch = capsule.snapshot().unwrap();
        assert_eq!(batch.inner.rows[0].native_status, Some("COMPLETE"));
        assert_eq!(batch.inner.rows[0].output_ordinal, Some(0));
        assert!(batch.capture_complete());
        let rejected = run_direct(
            py,
            Some(&capsule),
            || identity(0),
            |_| {
                calls.fetch_add(1, Ordering::Relaxed);
                Ok(1_usize)
            },
            Ok,
        );
        assert!(rejected.is_err());
        assert_eq!(calls.load(Ordering::Relaxed), 1);
    });
}

#[test]
fn direct_native_error_retains_original_error_identity_and_probe_without_retry() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let calls = AtomicUsize::new(0);
        let error_text = "original native error ".repeat(4_096);
        let original = error_text.clone();
        let error = run_direct::<usize, usize>(
            py,
            Some(&capsule),
            || identity(0),
            |probe| {
                calls.fetch_add(1, Ordering::Relaxed);
                let mut run = probe
                    .unwrap()
                    .begin(ExecutionWorkRouteV1::DirectTarget, [0x31; 32])
                    .unwrap();
                run.probe().record_account_start();
                run.probe().record_commands(13);
                run.finish(false);
                Err(error_text)
            },
            |_| panic!("native error must skip adapter"),
        )
        .unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert_eq!(error.value(py).str().unwrap().to_str().unwrap(), original);
        assert_eq!(calls.load(Ordering::Relaxed), 1);
        let batch = capsule.snapshot().unwrap();
        assert_eq!(batch.call_status(), "FAILED");
        assert_eq!(batch.inner.rows[0].identity, identity(0));
        assert_eq!(batch.inner.rows[0].counts.commands, Some(13));
        assert_eq!(batch.inner.rows[0].native_status, Some("FAILED"));
        assert_eq!(batch.inner.rows[0].output_ordinal, None);
        assert!(
            batch
                .as_dict(py)
                .unwrap()
                .get_item("error_text")
                .unwrap()
                .is_none()
        );
    });
}

#[test]
fn direct_adapter_error_keeps_native_success_and_original_python_error() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let error = run_direct::<usize, usize>(
            py,
            Some(&capsule),
            || identity(0),
            execute_fixture,
            |_| {
                Err(pyo3::exceptions::PyTypeError::new_err(
                    "original adapter failure",
                ))
            },
        )
        .unwrap_err();
        assert!(error.is_instance_of::<pyo3::exceptions::PyTypeError>(py));
        assert!(error.to_string().contains("original adapter failure"));
        let batch = capsule.snapshot().unwrap();
        let row = &batch.inner.rows[0];
        assert_eq!(batch.call_status(), "FAILED");
        assert_eq!(row.native_status, Some("COMPLETE"));
        assert_eq!(row.outcome, Some("NATIVE_SUCCESS"));
        assert_eq!(row.counts, WorkCounts::from_probe(&complete_probe()));
        assert_eq!(row.output_ordinal, None);
    });
}

#[test]
fn direct_native_panic_resumes_identical_payload_with_received_unwound_prefix() {
    #[derive(Debug, PartialEq)]
    struct PanicMarker(u32);
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let calls = AtomicUsize::new(0);
        let marker = Arc::new(PanicMarker(71));
        let sent = Arc::clone(&marker);
        let result = panic::catch_unwind(AssertUnwindSafe(|| {
            let _ = run_direct::<usize, usize>(
                py,
                Some(&capsule),
                || identity(0),
                |probe| {
                    calls.fetch_add(1, Ordering::Relaxed);
                    let mut run = probe
                        .unwrap()
                        .begin(ExecutionWorkRouteV1::DirectTarget, [0x31; 32])
                        .unwrap();
                    run.probe().record_account_start();
                    run.probe().enter_scoring_bar(0);
                    run.probe().record_commands(19);
                    panic::panic_any(sent);
                },
                |_| panic!("native panic must skip adapter"),
            );
        }));
        let payload = result.unwrap_err();
        assert!(Arc::ptr_eq(
            payload.downcast_ref::<Arc<PanicMarker>>().unwrap(),
            &marker
        ));
        assert_eq!(calls.load(Ordering::Relaxed), 1);
        let batch = capsule.snapshot().unwrap();
        let row = &batch.inner.rows[0];
        assert_eq!(batch.call_status(), "UNWOUND");
        assert!(row.received);
        assert_eq!(row.native_status, Some("UNWOUND"));
        assert_eq!(row.outcome, Some("NATIVE_PANIC"));
        assert_eq!(row.counts.account_starts, Some(1));
        assert_eq!(row.counts.commands, Some(19));
        assert_eq!(row.counts.scored_bars, Some(0));
        assert_eq!(row.output_ordinal, None);
        assert!(!batch.capture_complete());
    });
}

#[test]
fn direct_adapter_panic_raii_retains_already_published_native_success() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let result = panic::catch_unwind(AssertUnwindSafe(|| {
            let _ = run_direct::<usize, usize>(
                py,
                Some(&capsule),
                || identity(0),
                execute_fixture,
                |_| panic!("original adapter panic"),
            );
        }));
        assert_eq!(
            result.unwrap_err().downcast_ref::<&str>(),
            Some(&"original adapter panic")
        );
        let batch = capsule.snapshot().unwrap();
        let row = &batch.inner.rows[0];
        assert_eq!(batch.call_status(), "UNWOUND");
        assert_eq!(row.native_status, Some("COMPLETE"));
        assert_eq!(row.outcome, Some("NATIVE_SUCCESS"));
        assert_eq!(row.counts.fills, Some(3));
        assert_eq!(row.output_ordinal, None);
    });
}

#[test]
fn direct_poisoned_telemetry_does_not_replace_original_native_error() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let error = run_direct::<usize, usize>(
            py,
            Some(&capsule),
            || identity(0),
            |probe| {
                let mut run = probe
                    .unwrap()
                    .begin(ExecutionWorkRouteV1::DirectTarget, [0x31; 32])
                    .unwrap();
                run.probe().record_commands(23);
                run.finish(false);
                let _ = panic::catch_unwind(AssertUnwindSafe(|| {
                    let _guard = capsule.shared.lock().unwrap();
                    panic!("synthetic telemetry poison");
                }));
                Err("original financial error".into())
            },
            |_| panic!("adapter must not run"),
        )
        .unwrap_err();
        assert!(error.to_string().contains("original financial error"));
        let batch = capsule.snapshot().unwrap();
        assert_eq!(batch.call_status(), "FAILED");
        assert_eq!(batch.capture_status(), "INVALID");
        assert_eq!(batch.inner.rows[0].counts.commands, Some(23));
    });
}

#[test]
fn unreceived_publication_faults_cannot_change_any_exported_batch_detail() {
    let baseline_capsule = capture(2);
    let baseline_call = baseline_capsule
        .begin(vec![identity(0), identity(1)])
        .unwrap();
    publish(&baseline_call.ticket(), 0);
    let baseline = baseline_call.finish(false);
    for fault in 0..4 {
        let capsule = capture(2);
        let call = capsule.begin(vec![identity(0), identity(1)]).unwrap();
        let ticket = call.ticket();
        publish(&ticket, 0);
        let mut probe = complete_probe();
        match fault {
            0 => {
                probe.progress_valid = false;
                probe.capture_complete = false;
                ticket.record(1, Some(probe), "ROW_FAILED");
            }
            1 => {
                probe.schema = "unknown";
                ticket.record(1, Some(probe), "ROW_FAILED");
            }
            2 => ticket.record(usize::MAX, Some(probe), "ROW_FAILED"),
            3 => {
                ticket.record(1, Some(probe), "ROW_COMPLETE");
                ticket.record(1, None, "QUEUED_CANCELED");
            }
            _ => unreachable!(),
        }
        let batch = call.finish(false);
        assert_eq!(batch.inner.call_status, baseline.inner.call_status);
        assert_eq!(batch.inner.capture_status, baseline.inner.capture_status);
        assert_eq!(
            batch.inner.capture_complete,
            baseline.inner.capture_complete
        );
        assert_eq!(batch.inner.invalid_reason, baseline.inner.invalid_reason);
        assert_eq!(batch.inner.received_rows, baseline.inner.received_rows);
        assert_eq!(batch.inner.rows, baseline.inner.rows);
    }
}

#[test]
fn publication_invalidity_becomes_visible_only_at_parent_receipt() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    let mut probe = complete_probe();
    probe.progress_valid = false;
    probe.capture_complete = false;
    ticket.record(0, Some(probe), "ROW_FAILED");
    assert_eq!(lock_state(&capsule.shared).invalid_reason, None);
    ticket.received(0);
    let batch = call.finish(false);
    assert_eq!(batch.inner.invalid_reason, Some("NATIVE_PROGRESS_INVALID"));
    assert_eq!(batch.inner.rows[0].counts.scored_bars, Some(2));
    assert_eq!(batch.capture_status(), "INVALID");
}

#[test]
fn a_later_unreceived_publication_cannot_rewrite_an_already_received_row() {
    let capsule = capture(1);
    let call = capsule.begin(vec![identity(0)]).unwrap();
    let ticket = call.ticket();
    publish(&ticket, 0);
    ticket.record(0, None, "QUEUED_CANCELED");
    ticket.map_output(0, 0);
    let batch = call.finish(true);
    assert!(batch.capture_complete());
    assert_eq!(batch.inner.invalid_reason, None);
    assert_eq!(batch.inner.rows[0].outcome, Some("NATIVE_SUCCESS"));
    assert_eq!(
        batch.inner.rows[0].counts,
        WorkCounts::from_probe(&complete_probe())
    );
}

// Q121 snapshot owned-extraction compatibility witnesses.
#[test]
fn snapshot_clone_compatibility_batch_preserves_shared_arc_and_final_release() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = capture(1);
        let call = capsule.begin(vec![identity(0)]).unwrap();
        let ticket = call.ticket();
        publish(&ticket, 0);
        ticket.map_output(0, 0);
        let batch = call.finish(true);
        drop(ticket);
        drop(capsule);
        let weak = Arc::downgrade(&batch.inner);
        assert_eq!(Arc::strong_count(&batch.inner), 1);
        let object = Py::new(py, batch.clone()).unwrap();
        let bound = object.bind(py);
        let borrowed = bound
            .extract::<PyRef<'_, NativeActualWorkBatchCore>>()
            .unwrap();
        let guarded = bound
            .extract::<PyClassGuard<'_, NativeActualWorkBatchCore>>()
            .unwrap();
        assert!(Arc::ptr_eq(&batch.inner, &borrowed.inner));
        assert!(Arc::ptr_eq(&batch.inner, &guarded.inner));
        assert_eq!(Arc::strong_count(&batch.inner), 2);
        let owned = bound.extract::<NativeActualWorkBatchCore>().unwrap();
        assert!(Arc::ptr_eq(&batch.inner, &owned.inner));
        assert_eq!(Arc::strong_count(&batch.inner), 3);
        assert_eq!(owned.inner, batch.inner);
        let same_python = bound.extract::<Py<NativeActualWorkBatchCore>>().unwrap();
        assert!(same_python.bind(py).is(bound));
        assert_eq!(Arc::strong_count(&batch.inner), 3);
        drop(same_python);
        let other = Py::new(py, capture(1)).unwrap();
        assert!(
            other
                .bind(py)
                .extract::<NativeActualWorkBatchCore>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            other
                .bind(py)
                .extract::<PyRef<'_, NativeActualWorkBatchCore>>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            PyDict::new(py)
                .extract::<NativeActualWorkBatchCore>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            PyDict::new(py)
                .extract::<PyClassGuard<'_, NativeActualWorkBatchCore>>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        let projection = bound
            .call_method0("as_dict")
            .unwrap()
            .cast_into::<PyDict>()
            .unwrap();
        projection.set_item("rows", Vec::<u64>::new()).unwrap();
        assert!(bound.setattr("capture_complete", false).is_err());
        assert_eq!(owned.inner.rows.len(), 1);
        assert_eq!(owned.inner.rows[0].counts.fills, Some(3));
        drop(other);
        drop(guarded);
        drop(borrowed);
        drop(batch);
        drop(object);
        assert_eq!(Arc::strong_count(&owned.inner), 1);
        assert!(weak.upgrade().is_some());
        assert_eq!(owned.inner.rows[0].counts.fills, Some(3));
        drop(owned);
        assert!(weak.upgrade().is_none());
        assert_eq!(
            projection.get_item("rows").unwrap().unwrap().len().unwrap(),
            0
        );
    });
}
