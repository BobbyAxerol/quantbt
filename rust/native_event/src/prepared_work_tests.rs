use super::*;
use execution::target::{
    DirectTargetKindV1, DirectTargetRequestV1, InvalidTargetPolicyV1, PortfolioAdmissionPolicyV1,
    SharedPortfolioTargetRequestV1, TARGET_TIMING_CLOSE_TARGET_V2_SAME_CLOSE,
};
use execution::{
    AccountModelV1, ExecutionContractV1, InstrumentTableV1, NativeExecutionTemplateV1,
    NativeOutputProfileV1,
};
use pyo3::types::PyList;
use quantbt_domain::commands::CommandTapeV5;
use quantbt_domain::execution_work::{ExecutionWorkSnapshotV1, ExecutionWorkStatusV1};
use quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE;
use quantbt_engine::FullMarketData;

fn template(timestamps: &[i64]) -> Arc<NativeExecutionTemplateV1> {
    let bars = timestamps.len();
    Arc::new(
        NativeExecutionTemplateV1::new(
            Arc::new(
                FullMarketData::new(
                    timestamps.to_vec(),
                    vec![100.0; bars],
                    vec![100.0; bars],
                    vec![100.0; bars],
                    vec![100.0; bars],
                    vec![1_000.0; bars],
                    vec![0.0; bars],
                    vec![false; bars],
                    1,
                )
                .unwrap(),
            ),
            InstrumentTableV1::sequential(vec![1.0], vec![1.0], vec![0.001]).unwrap(),
            AccountModelV1::new(1_000.0, 0.005, 0.0, false).unwrap(),
            ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE).unwrap(),
        )
        .unwrap(),
    )
}

fn target_request(shared: bool, timestamps: &[i64]) -> PreparedRequestCore {
    let template = template(timestamps);
    let bars = timestamps.len();
    let targets = (0..bars).map(|bar| (bar % 2) as f64).collect();
    if shared {
        PreparedRequestCore::SharedPortfolio(Arc::new(
            SharedPortfolioTargetRequestV1::from_template(
                template,
                targets,
                DirectTargetKindV1::Units,
                TARGET_TIMING_CLOSE_TARGET_V2_SAME_CLOSE,
                InvalidTargetPolicyV1::RejectRun,
                vec![true; bars],
                vec![false; bars],
                vec![0.0],
                vec![0.0],
                vec![0.0],
                vec![1.0],
                PortfolioAdmissionPolicyV1::SequentialLegacy,
                NativeOutputProfileV1::Score,
            )
            .unwrap(),
        ))
    } else {
        PreparedRequestCore::DirectTarget(Arc::new(
            DirectTargetRequestV1::from_template(
                template,
                targets,
                DirectTargetKindV1::Units,
                TARGET_TIMING_CLOSE_TARGET_V2_SAME_CLOSE,
                InvalidTargetPolicyV1::RejectRun,
                vec![true; bars],
                vec![false; bars],
                vec![0.0],
                vec![0.0],
                vec![0.0],
                vec![1.0],
                NativeOutputProfileV1::Score,
            )
            .unwrap(),
        ))
    }
}

fn unowned_request(intrabar: bool) -> PreparedRequestCore {
    let template = template(&[0, 1, 2]);
    if !intrabar {
        return PreparedRequestCore::Execution(Arc::new(
            execution::NativeExecutionRequestV1::from_template(
                template,
                NativeOutputProfileV1::Score,
                execution::WorkloadPayloadV1::CommandTape(
                    CommandTapeV5::new(vec![0; 4], Vec::new()).unwrap(),
                ),
            )
            .unwrap(),
        ));
    }
    use execution::intrabar::*;
    PreparedRequestCore::Intrabar(Arc::new(
        IntrabarRequestV1::new(
            template.market().clone(),
            IntrabarIntentV1::new(
                vec![0; 3],
                vec![0.0; 3],
                vec![f64::NAN; 3],
                vec![f64::NAN; 3],
                vec![f64::NAN; 3],
                vec![false; 3],
                vec![false; 3],
                INTRABAR_LEVEL_ABSOLUTE_PRICE,
            )
            .unwrap(),
            IntrabarAccountConfigV1 {
                initial_capital: 1_000.0,
                leverage: 1.0,
                maintenance_ratio: 0.005,
                margin_buffer: 0.0,
                contract_size: 1.0,
                fee_rate: 0.001,
                slippage_rate: 0.0,
                sizing_mode: INTRABAR_SIZING_UNITS,
                fixed_notional: 0.0,
                equity_fraction: 1.0,
                risk_fraction: 0.0,
                qty_step: 0.0,
                min_qty: 0.0,
                min_notional: 0.0,
                tick_size: 0.0,
            },
            IntrabarContractConfigV1 {
                bar_timestamp_semantics: INTRABAR_BAR_TIMESTAMP_CLOSE,
                same_bar_policy: INTRABAR_SAME_BAR_CONSERVATIVE,
                take_profit_gap_policy: INTRABAR_TP_LIMIT_CONSERVATIVE,
                close_on_last_bar: false,
            },
            None,
            IntrabarOutputProfileV1::Score,
            0,
        )
        .unwrap(),
    ))
}

fn binding(
    runtime: &PreparedRuntimeState,
    request: PreparedRequestCore,
    candidate_id: u64,
    estimated_cost: u64,
) -> PreparedBinding {
    let (workload, fingerprint) = match &request {
        PreparedRequestCore::DirectTarget(request) => {
            (PreparedWorkloadKind::TargetUnits, request.fingerprint_hex())
        }
        PreparedRequestCore::SharedPortfolio(request) => (
            PreparedWorkloadKind::PortfolioTarget,
            request.fingerprint_hex(),
        ),
        PreparedRequestCore::Execution(request) => (
            PreparedWorkloadKind::StaticCommand,
            request.fingerprint_hex(),
        ),
        PreparedRequestCore::Intrabar(request) => {
            (PreparedWorkloadKind::Intrabar, request.fingerprint_hex())
        }
    };
    PreparedBinding {
        request,
        workload,
        candidate_id,
        fold_id: 2,
        scenario_id: 3,
        estimated_cost,
        runtime_id: runtime.runtime_id,
        runtime_generation: runtime.generation.load(Ordering::Acquire),
        request_fingerprint: fingerprint,
    }
}

fn channel_runtime() -> (Arc<PreparedRuntimeState>, Receiver<WorkerMessage>) {
    let (sender, receiver) = mpsc::channel();
    let runtime = Arc::new(PreparedRuntimeState {
        runtime_id: NEXT_RUNTIME_ID.fetch_add(1, Ordering::Relaxed),
        generation: AtomicU64::new(1),
        workers: 1,
        max_metric_rows: 8,
        max_error_rows: 4,
        sender: Mutex::new(Some(sender)),
        worker_handles: Mutex::new(Vec::new()),
        active: AtomicBool::new(false),
        canceled: AtomicBool::new(false),
        closed: AtomicBool::new(false),
        poisoned: AtomicBool::new(false),
        native_entry_calls: AtomicU64::new(0),
        failed_rows: AtomicU64::new(0),
        worker_pool_creations: AtomicU64::new(0),
        poison_recoveries: AtomicU64::new(0),
        score_batches: AtomicU64::new(0),
    });
    (runtime, receiver)
}

fn capture(bindings: &[PreparedBinding]) -> (NativeActualWorkCaptureCore, CaptureCall) {
    let capture = NativeActualWorkCaptureCore::new(bindings.len().max(1)).unwrap();
    let call = capture
        .begin(
            bindings
                .iter()
                .enumerate()
                .map(|(ordinal, binding)| binding.work_identity(ordinal))
                .collect(),
        )
        .unwrap();
    (capture, call)
}

macro_rules! field {
    ($dict:expr, $key:expr, $kind:ty) => {
        $dict
            .get_item($key)
            .unwrap()
            .unwrap()
            .extract::<$kind>()
            .unwrap()
    };
}

fn inspect(batch: &NativeActualWorkBatchCore, check: impl FnOnce(&Bound<'_, PyDict>)) {
    Python::initialize();
    Python::attach(|py| check(&batch.as_dict(py).unwrap()));
}

fn work_rows<'py>(payload: &Bound<'py, PyDict>) -> Vec<Bound<'py, PyDict>> {
    payload
        .get_item("rows")
        .unwrap()
        .unwrap()
        .cast_into::<PyList>()
        .unwrap()
        .iter()
        .map(|row| row.cast_into::<PyDict>().unwrap())
        .collect()
}

fn assert_frozen_equal(left: &NativeActualWorkBatchCore, right: &NativeActualWorkBatchCore) {
    Python::initialize();
    Python::attach(|py| {
        assert!(
            left.as_dict(py)
                .unwrap()
                .eq(right.as_dict(py).unwrap())
                .unwrap()
        );
    });
}

fn assert_unknown(row: &Bound<'_, PyDict>) {
    assert!(!field!(row, "received", bool));
    assert_eq!(field!(row, "capture_status", String), "UNRECEIVED");
    assert_eq!(field!(row, "native_status", Option<String>), None);
    assert_eq!(field!(row, "outcome", Option<String>), None);
    assert_eq!(field!(row, "output_ordinal", Option<usize>), None);
    for key in [
        "account_starts",
        "entered_scoring_bars",
        "scored_bars",
        "opening_baseline_observations",
        "commands",
        "fills",
        "last_entered_bar",
        "last_completed_bar",
    ] {
        assert_eq!(field!(row, key, Option<u64>), None, "{key}");
    }
}

fn run_one(
    state: &PreparedRuntimeState,
    binding: PreparedBinding,
    ticket: WorkCaptureTicket,
    execute: impl FnOnce(
        &PreparedBinding,
        Option<&mut ExecutionWorkProbeV1>,
    ) -> Result<PreparedRow, String>,
) -> WorkerOutcome {
    let (response, receiver) = mpsc::channel();
    run_worker_task(
        WorkerTask {
            input_ordinal: 0,
            binding,
            response,
            work_capture: Some(ticket.clone()),
        },
        state,
        execute,
    );
    receive_outcomes(&receiver, 1, Some(&ticket))
        .unwrap()
        .pop()
        .unwrap()
}

fn execute_with_probe(
    binding: &PreparedBinding,
    probe: Option<&mut ExecutionWorkProbeV1>,
) -> Result<PreparedRow, String> {
    match probe {
        Some(probe) => binding.execute_observed(probe),
        None => binding.execute(),
    }
}

fn complete_snapshot(binding: &PreparedBinding) -> ExecutionWorkSnapshotV1 {
    let mut probe = ExecutionWorkProbeV1::new();
    binding.execute_observed(&mut probe).unwrap();
    probe.snapshot()
}

#[test]
fn prepared_observed_target_rows_match_default_scores_and_fingerprints() {
    let (runtime, _receiver) = channel_runtime();
    for shared in [false, true] {
        let binding = binding(&runtime, target_request(shared, &[0, 1, 2]), 7, 1);
        let expected = binding.execute().unwrap();
        let mut probe = ExecutionWorkProbeV1::new();
        let observed = binding.execute_observed(&mut probe).unwrap();
        assert_eq!(format!("{expected:?}"), format!("{observed:?}"));
        let work = probe.snapshot();
        assert_eq!(work.status, ExecutionWorkStatusV1::Complete);
        assert_eq!(work.route, binding.work_route());
        assert_eq!(work.account_starts, Some(1));
        assert_eq!(work.entered_scoring_bars, Some(3));
        assert_eq!(work.scored_bars, Some(3));
        assert!(work.capture_complete);
    }
}

#[test]
fn prepared_active_guard_resets_on_error_and_parent_unwind() {
    let active = AtomicBool::new(true);
    let fail = || -> Result<(), &'static str> {
        let _guard = ActiveBatchGuard(&active);
        Err("parent failure")
    };
    assert_eq!(fail(), Err("parent failure"));
    assert!(!active.load(Ordering::Acquire));
    active.store(true, Ordering::Release);
    assert!(
        panic::catch_unwind(AssertUnwindSafe(|| {
            let _guard = ActiveBatchGuard(&active);
            panic!("synthetic parent panic");
        }))
        .is_err()
    );
    assert!(!active.load(Ordering::Acquire));
}

#[test]
fn prepared_cost_sort_and_duplicate_candidates_keep_dispatch_ordinals() {
    let (runtime, receiver) = channel_runtime();
    let request = target_request(false, &[0, 1, 2]);
    let bindings = vec![
        binding(&runtime, request.clone(), 7, 1),
        binding(&runtime, request.clone(), 7, 3),
        binding(&runtime, request, 1, 2),
    ];
    let (capsule, call) = capture(&bindings);
    let ticket = call.ticket();
    let worker_state = runtime.clone();
    let worker = thread::spawn(move || {
        let mut tasks = Vec::new();
        for _ in 0..3 {
            let WorkerMessage::Execute(task) = receiver.recv().unwrap() else {
                panic!("expected prepared task");
            };
            tasks.push(task);
        }
        let dispatch = tasks
            .iter()
            .map(|task| task.input_ordinal)
            .collect::<Vec<_>>();
        for task in tasks.into_iter().rev() {
            run_worker_task(task, &worker_state, execute_with_probe);
        }
        dispatch
    });
    let mut matrix = execute_batch(runtime.clone(), bindings, Some(ticket)).unwrap();
    assert_eq!(worker.join().unwrap(), vec![1, 2, 0]);
    assert_eq!(
        matrix
            .rows
            .iter()
            .map(|row| row.candidate_id)
            .collect::<Vec<_>>(),
        vec![1, 7, 7]
    );
    assert!(matrix.errors.is_empty());
    matrix.actual_work = Some(call.finish(true));
    let matrix = NativePreparedEvaluationMatrixCore { inner: matrix };
    let work = matrix.actual_work_v1().unwrap();
    assert_frozen_equal(&work, &capsule.snapshot().unwrap());
    inspect(&work, |payload| {
        assert_eq!(
            field!(payload, "schema", String),
            "quantbt.execution.actual_work_capture.v1"
        );
        assert_eq!(
            field!(payload, "probe_schema", String),
            "quantbt.execution.actual_work.v1"
        );
        assert_eq!(field!(payload, "received_rows", usize), 3);
        assert!(field!(payload, "capture_complete", bool));
        let rows = work_rows(payload);
        assert_eq!(
            rows.iter()
                .map(|row| field!(row, "input_ordinal", usize))
                .collect::<Vec<_>>(),
            vec![0, 1, 2]
        );
        assert_eq!(
            rows.iter()
                .map(|row| field!(row, "output_ordinal", Option<usize>))
                .collect::<Vec<_>>(),
            vec![Some(1), Some(2), Some(0)]
        );
        assert_eq!(field!(rows[0], "candidate_id", u64), 7);
        assert_eq!(field!(rows[1], "candidate_id", u64), 7);
        for row in rows {
            assert_eq!(field!(row, "runtime_id", u64), runtime.runtime_id);
            assert_eq!(field!(row, "runtime_generation", u64), 1);
            assert_eq!(field!(row, "fold_id", u32), 2);
            assert_eq!(field!(row, "scenario_id", u32), 3);
            assert_eq!(field!(row, "native_status", String), "COMPLETE");
            assert_eq!(field!(row, "account_starts", u64), 1);
        }
    });
    runtime.close().unwrap();
}

#[test]
fn prepared_queued_cancellation_has_no_native_probe_or_account_start() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 5, 1);
    let (capsule, call) = capture(std::slice::from_ref(&binding));
    runtime.canceled.store(true, Ordering::Release);
    let outcome = run_one(&runtime, binding, call.ticket(), |_, _| {
        panic!("queued cancellation must not enter native execution");
    });
    assert_eq!(outcome.row.status, STATUS_CANCELED);
    assert!(outcome.error.is_none());
    assert_eq!(runtime.native_entry_calls.load(Ordering::Relaxed), 0);
    call.ticket().map_output(0, 0);
    let batch = call.finish(true);
    assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
    inspect(&batch, |payload| {
        let rows = work_rows(payload);
        let row = &rows[0];
        assert_eq!(field!(row, "outcome", String), "QUEUED_CANCELED");
        assert_eq!(field!(row, "native_status", Option<String>), None);
        assert_eq!(field!(row, "account_starts", Option<u64>), Some(0));
        assert_eq!(field!(row, "scored_bars", Option<u64>), Some(0));
        assert!(field!(row, "capture_complete", bool));
    });
}

#[test]
fn prepared_mixed_native_routes_keep_distinct_units_and_exact_work() {
    let runtime = PreparedRuntimeState::new(1, 8, 4).unwrap();
    let bindings = vec![
        binding(&runtime, target_request(false, &[0, 1, 2]), 1, 1),
        binding(&runtime, unowned_request(false), 2, 1),
        binding(&runtime, unowned_request(true), 3, 1),
        binding(&runtime, target_request(true, &[0, 1, 2]), 4, 1),
    ];
    let expected: Vec<_> = bindings
        .iter()
        .map(|binding| binding.execute().unwrap())
        .collect();
    let (capsule, call) = capture(&bindings);
    let matrix = execute_batch(runtime.clone(), bindings, Some(call.ticket())).unwrap();
    assert!(matrix.rows.iter().all(|row| row.status == STATUS_SUCCESS));
    assert!(matrix.errors.is_empty());
    assert_eq!(format!("{:?}", matrix.rows), format!("{expected:?}"));
    let batch = call.finish(true);
    assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
    inspect(&batch, |payload| {
        assert!(field!(payload, "capture_complete", bool));
        let rows = work_rows(payload);
        for index in [0, 3] {
            assert_eq!(field!(rows[index], "native_status", String), "COMPLETE");
            assert_eq!(field!(rows[index], "account_starts", u64), 1);
        }
        for index in [1, 2] {
            let row = &rows[index];
            let route = if index == 1 {
                ExecutionWorkRouteV1::GenericExecution
            } else {
                ExecutionWorkRouteV1::Intrabar
            };
            assert_eq!(field!(row, "capture_status", String), "COMPLETE");
            assert_eq!(field!(row, "scoring_unit", String), route.scoring_unit());
            assert_eq!(
                field!(row, "native_status", Option<String>),
                Some("COMPLETE".to_owned())
            );
            assert_eq!(field!(row, "account_starts", Option<u64>), Some(1));
            assert_eq!(field!(row, "scored_bars", Option<u64>), Some(3));
            assert_eq!(field!(row, "commands", Option<u64>), Some(0));
            assert_eq!(field!(row, "fills", Option<u64>), Some(0));
            assert_eq!(field!(row, "output_ordinal", Option<usize>), Some(index));
        }
    });
    runtime.close().unwrap();
}

#[test]
fn prepared_target_native_errors_retain_original_error_and_started_prefix() {
    let (runtime, _receiver) = channel_runtime();
    for shared in [false, true] {
        let binding = binding(&runtime, target_request(shared, &[0, 1, -1, 3]), 5, 1);
        let original_error = binding.execute().unwrap_err();
        let (_capsule, call) = capture(std::slice::from_ref(&binding));
        let outcome = run_one(&runtime, binding, call.ticket(), execute_with_probe);
        assert_eq!(outcome.row.status, STATUS_FAILED);
        assert_eq!(outcome.error, Some(original_error));
        inspect(&call.finish(true), |payload| {
            let rows = work_rows(payload);
            let row = &rows[0];
            assert_eq!(field!(row, "outcome", String), "ROW_FAILED");
            assert_eq!(field!(row, "native_status", String), "FAILED");
            assert_eq!(field!(row, "account_starts", u64), 1);
            assert_eq!(field!(row, "entered_scoring_bars", u64), 3);
            assert_eq!(field!(row, "scored_bars", u64), 2);
            assert_eq!(field!(row, "last_entered_bar", usize), 2);
            assert_eq!(field!(row, "last_completed_bar", usize), 1);
        });
    }
}

#[test]
fn prepared_target_adapter_failure_preserves_native_complete_snapshot() {
    let (runtime, _receiver) = channel_runtime();
    for shared in [false, true] {
        let binding = binding(&runtime, target_request(shared, &[0, 1, 2]), 5, 1);
        let (_capsule, call) = capture(std::slice::from_ref(&binding));
        let outcome = run_one(&runtime, binding, call.ticket(), |binding, probe| {
            let probe = probe.unwrap();
            let (mut score, report_trades, terminal) = match &binding.request {
                PreparedRequestCore::DirectTarget(request) => {
                    let result = request.execute_observed(probe)?;
                    (
                        result.output.score().clone(),
                        result.report_trade_count,
                        result.terminal_fingerprint_hex(),
                    )
                }
                PreparedRequestCore::SharedPortfolio(request) => {
                    let result = request.execute_observed(probe)?;
                    (
                        result.output.score().clone(),
                        result.output.score().event_count.max(0) as u64,
                        result.terminal_fingerprint_hex(),
                    )
                }
                _ => unreachable!(),
            };
            score.metric_contract.annualization_factor = 252.0;
            row_from_score(
                binding,
                &score,
                report_trades,
                binding.request_fingerprint.clone(),
                terminal,
            )
        });
        assert_eq!(outcome.row.status, STATUS_FAILED);
        assert_eq!(
            outcome.error.as_deref(),
            Some(
                "prepared native score supports the crypto-daily MetricContractV2 only, got annualization_factor=252"
            )
        );
        inspect(&call.finish(true), |payload| {
            let rows = work_rows(payload);
            let row = &rows[0];
            assert_eq!(field!(row, "outcome", String), "ROW_FAILED");
            assert_eq!(field!(row, "native_status", String), "COMPLETE");
            assert!(field!(row, "native_capture_complete", bool));
            assert_eq!(field!(row, "account_starts", u64), 1);
            assert_eq!(field!(row, "scored_bars", u64), 3);
        });
    }
}

#[test]
fn prepared_worker_panic_keeps_original_unwound_probe_and_legacy_error() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 5, 1);
    let (_capsule, call) = capture(std::slice::from_ref(&binding));
    let outcome = run_one(&runtime, binding, call.ticket(), |binding, probe| {
        let PreparedRequestCore::DirectTarget(request) = &binding.request else {
            unreachable!();
        };
        let mut run = probe
            .unwrap()
            .begin(ExecutionWorkRouteV1::DirectTarget, request.fingerprint())
            .unwrap();
        run.probe().record_account_start();
        run.probe().enter_scoring_bar(0);
        run.probe().complete_scoring_bar(0, true);
        run.probe().enter_scoring_bar(1);
        panic!("synthetic native worker panic");
    });
    assert_eq!(outcome.row.status, STATUS_FAILED);
    assert_eq!(
        outcome.error.as_deref(),
        Some("InternalInvariantFailure: native prepared worker panicked")
    );
    assert!(runtime.poisoned.load(Ordering::Acquire));
    inspect(&call.finish(true), |payload| {
        let rows = work_rows(payload);
        let row = &rows[0];
        assert_eq!(field!(row, "outcome", String), "ROW_PANICKED");
        assert_eq!(field!(row, "native_status", String), "UNWOUND");
        assert!(!field!(row, "native_capture_complete", bool));
        assert_eq!(field!(row, "account_starts", u64), 1);
        assert_eq!(field!(row, "entered_scoring_bars", u64), 2);
        assert_eq!(field!(row, "scored_bars", u64), 1);
    });
}

#[test]
fn prepared_post_native_panic_does_not_relabel_complete_probe_as_unwound() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(true, &[0, 1, 2]), 5, 1);
    let (_capsule, call) = capture(std::slice::from_ref(&binding));
    let outcome = run_one(&runtime, binding, call.ticket(), |binding, probe| {
        binding.execute_observed(probe.unwrap())?;
        panic!("synthetic row adapter panic");
    });
    assert_eq!(outcome.row.status, STATUS_FAILED);
    inspect(&call.finish(true), |payload| {
        let rows = work_rows(payload);
        assert_eq!(field!(rows[0], "outcome", String), "ROW_PANICKED");
        assert_eq!(field!(rows[0], "native_status", String), "COMPLETE");
        assert!(field!(rows[0], "native_capture_complete", bool));
        assert_eq!(field!(rows[0], "scored_bars", u64), 3);
    });
}

#[test]
fn prepared_receive_failure_freezes_received_prefix_not_unreturned_publications() {
    let (runtime, _queue) = channel_runtime();
    let first = binding(&runtime, target_request(false, &[0, 1, 2]), 9, 1);
    let second = first.clone();
    let (capsule, call) = capture(&[first.clone(), second]);
    let ticket = call.ticket();
    let original = complete_snapshot(&first);
    ticket.record(0, Some(original.clone()), "ROW_COMPLETE");
    ticket.record(1, Some(original.clone()), "ROW_COMPLETE");
    let (sender, receiver) = mpsc::channel();
    assert!(
        sender
            .send(WorkerOutcome {
                input_ordinal: 0,
                row: PreparedRow::empty(&first, STATUS_SUCCESS),
                error: None,
            })
            .is_ok()
    );
    drop(sender);
    let error = receive_outcomes(&receiver, 2, Some(&ticket)).err().unwrap();
    assert_eq!(
        error,
        "prepared evaluation worker exited before returning a row"
    );
    let batch = call.finish(false);
    inspect(&batch, |payload| {
        assert_eq!(field!(payload, "call_status", String), "FAILED");
        assert_eq!(field!(payload, "expected_rows", usize), 2);
        assert_eq!(field!(payload, "received_rows", usize), 1);
        let rows = work_rows(payload);
        assert_eq!(field!(rows[0], "native_status", String), "COMPLETE");
        assert_eq!(field!(rows[0], "account_starts", u64), 1);
        assert_eq!(field!(rows[0], "output_ordinal", Option<usize>), None);
        assert_unknown(&rows[1]);
    });
    ticket.received(1);
    ticket.record(1, Some(original), "LATE_PUBLICATION");
    ticket.map_output(1, 0);
    assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
}

#[test]
fn prepared_send_failure_keeps_full_roster_unknown_without_output_mapping() {
    let (runtime, receiver) = channel_runtime();
    drop(receiver);
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let bindings = vec![binding.clone(), binding];
    let (capsule, call) = capture(&bindings);
    let error = execute_batch(runtime.clone(), bindings, Some(call.ticket()))
        .err()
        .unwrap();
    assert_eq!(error, "prepared evaluation worker pool is unavailable");
    let batch = call.finish(false);
    inspect(&batch, |payload| {
        assert_eq!(field!(payload, "call_status", String), "FAILED");
        assert_eq!(field!(payload, "expected_rows", usize), 2);
        assert_eq!(field!(payload, "received_rows", usize), 0);
        for row in work_rows(payload) {
            assert_unknown(&row);
        }
    });
    assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
    assert_eq!(runtime.native_entry_calls.load(Ordering::Relaxed), 0);
    assert_eq!(runtime.score_batches.load(Ordering::Relaxed), 0);
    runtime.close().unwrap();
}

#[test]
fn prepared_recovery_failure_retains_receipts_before_returning_original_error() {
    let (runtime, receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let (capsule, call) = capture(std::slice::from_ref(&binding));
    let poisoned_runtime = runtime.clone();
    assert!(
        thread::spawn(move || {
            let _guard = poisoned_runtime.worker_handles.lock().unwrap();
            panic!("synthetic recovery lock poisoning");
        })
        .join()
        .is_err()
    );
    runtime.poisoned.store(true, Ordering::Release);
    let worker_runtime = runtime.clone();
    let worker = thread::spawn(move || {
        let WorkerMessage::Execute(task) = receiver.recv().unwrap() else {
            panic!("expected prepared task");
        };
        run_worker_task(task, &worker_runtime, execute_with_probe);
    });
    let error = execute_batch(runtime.clone(), vec![binding], Some(call.ticket()))
        .err()
        .unwrap();
    worker.join().unwrap();
    assert_eq!(
        error,
        "prepared evaluation worker recovery failed; runtime closed: prepared runtime worker lock poisoned"
    );
    assert!(runtime.closed.load(Ordering::Acquire));
    assert_eq!(runtime.native_entry_calls.load(Ordering::Relaxed), 1);
    let batch = call.finish(false);
    assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
    inspect(&batch, |payload| {
        assert_eq!(field!(payload, "call_status", String), "FAILED");
        assert_eq!(field!(payload, "received_rows", usize), 1);
        let rows = work_rows(payload);
        assert_eq!(field!(rows[0], "native_status", String), "COMPLETE");
        assert_eq!(field!(rows[0], "scored_bars", u64), 3);
        assert_eq!(field!(rows[0], "output_ordinal", Option<usize>), None);
    });
}

#[test]
fn prepared_frozen_matrix_survives_identical_reuse_runtime_reset_and_close() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let (capsule, call) = capture(std::slice::from_ref(&binding));
    let outcome = run_one(&runtime, binding.clone(), call.ticket(), execute_with_probe);
    call.ticket().map_output(0, 0);
    let batch = call.finish(true);
    let matrix = NativePreparedEvaluationMatrixCore {
        inner: PreparedEvaluationMatrix {
            rows: vec![outcome.row],
            errors: Vec::new(),
            actual_work: Some(batch.clone()),
        },
    };
    let (second_capsule, second_call) = capture(std::slice::from_ref(&binding));
    run_one(
        &runtime,
        binding.clone(),
        second_call.ticket(),
        execute_with_probe,
    );
    second_call.ticket().map_output(0, 0);
    let second_batch = second_call.finish(true);
    inspect(&batch, |first| {
        inspect(&second_batch, |second| {
            assert_ne!(
                field!(first, "call_id", u64),
                field!(second, "call_id", u64)
            );
        });
    });
    assert_frozen_equal(&second_batch, &second_capsule.snapshot().unwrap());
    let owner = NativePreparedEvaluationRuntimeCore {
        inner: runtime.clone(),
    };
    owner.reset().unwrap();
    let (_stale_capsule, stale_call) = capture(std::slice::from_ref(&binding));
    let error = execute_batch(runtime.clone(), vec![binding], Some(stale_call.ticket()))
        .err()
        .unwrap();
    assert_eq!(
        error,
        "prepared evaluation binding belongs to an earlier runtime generation"
    );
    let _ = stale_call.finish(false);
    owner.close().unwrap();
    assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
    assert_frozen_equal(&batch, &matrix.actual_work_v1().unwrap());
    assert_eq!(runtime.native_entry_calls.load(Ordering::Relaxed), 2);
}

#[test]
fn prepared_default_batch_has_no_work_and_matches_captured_score_rows() {
    let runtime = PreparedRuntimeState::new(1, 8, 4).unwrap();
    let bindings = vec![
        binding(&runtime, target_request(false, &[0, 1, 2]), 2, 1),
        binding(&runtime, target_request(true, &[0, 1, 2]), 1, 2),
    ];
    let expected = execute_batch(runtime.clone(), bindings.clone(), None).unwrap();
    assert!(expected.actual_work.is_none());
    let (_capsule, call) = capture(&bindings);
    let observed = execute_batch(runtime.clone(), bindings, Some(call.ticket())).unwrap();
    let _batch = call.finish(true);
    assert_eq!(
        format!("{:?}", expected.rows),
        format!("{:?}", observed.rows)
    );
    assert_eq!(expected.errors, observed.errors);
    runtime.close().unwrap();
}

#[test]
fn prepared_capture_capacity_precedes_dispatch_without_masking_legacy_preflight() {
    let (runtime, receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let identity = binding.work_identity(0);
    let owner = NativePreparedEvaluationRuntimeCore {
        inner: runtime.clone(),
    };
    Python::initialize();
    Python::attach(|py| {
        let binding = Py::new(py, NativePreparedEvaluationBindingCore { inner: binding }).unwrap();
        let capsule = Py::new(py, NativeActualWorkCaptureCore::new(1).unwrap()).unwrap();
        let error = owner
            .execute_score(
                py,
                vec![binding.borrow(py), binding.borrow(py)],
                Some(capsule.borrow(py)),
            )
            .err()
            .unwrap();
        assert!(error.to_string().contains("within max_rows"));
        assert!(!runtime.active.load(Ordering::Acquire));
        let call = capsule.borrow(py).begin(vec![identity]).unwrap();
        let _ = call.finish(false);
        let error = owner
            .execute_score(py, Vec::new(), Some(capsule.borrow(py)))
            .err()
            .unwrap();
        assert!(
            error
                .to_string()
                .contains("prepared evaluation requires at least one binding")
        );
        let error = owner
            .execute_score(
                py,
                (0..9).map(|_| binding.borrow(py)).collect(),
                Some(capsule.borrow(py)),
            )
            .err()
            .unwrap();
        assert!(
            error
                .to_string()
                .contains("runtime budget exceeded: 9 metric rows requested, limit=8")
        );
        runtime.closed.store(true, Ordering::Release);
        let error = owner
            .execute_score(py, vec![binding.borrow(py)], Some(capsule.borrow(py)))
            .err()
            .unwrap();
        assert!(
            error
                .to_string()
                .contains("prepared evaluation runtime is closed")
        );
    });
    assert_eq!(runtime.native_entry_calls.load(Ordering::Relaxed), 0);
    assert_eq!(runtime.score_batches.load(Ordering::Relaxed), 0);
    assert!(matches!(
        receiver.try_recv(),
        Err(mpsc::TryRecvError::Empty)
    ));
}

#[test]
fn prepared_known_active_batch_error_finishes_capture_as_failed() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let owner = NativePreparedEvaluationRuntimeCore {
        inner: runtime.clone(),
    };
    runtime.active.store(true, Ordering::Release);
    Python::initialize();
    let batch = Python::attach(|py| {
        let binding = Py::new(py, NativePreparedEvaluationBindingCore { inner: binding }).unwrap();
        let capsule = Py::new(py, NativeActualWorkCaptureCore::new(1).unwrap()).unwrap();
        let error = owner
            .execute_score(py, vec![binding.borrow(py)], Some(capsule.borrow(py)))
            .err()
            .unwrap();
        assert!(
            error
                .to_string()
                .contains("prepared evaluation runtime already has an active batch")
        );

        capsule.borrow(py).snapshot().unwrap()
    });
    assert!(runtime.active.load(Ordering::Acquire));
    runtime.active.store(false, Ordering::Release);
    inspect(&batch, |payload| {
        assert_eq!(field!(payload, "call_status", String), "FAILED");
        assert_eq!(field!(payload, "received_rows", usize), 0);
        assert_unknown(&work_rows(payload)[0]);
    });
    assert_eq!(runtime.native_entry_calls.load(Ordering::Relaxed), 0);
    runtime.close().unwrap();
}

#[test]
fn prepared_python_allocation_failure_preserves_error_and_has_no_returned_mapping() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let (capsule, call) = capture(std::slice::from_ref(&binding));
    let outcome = run_one(&runtime, binding, call.ticket(), execute_with_probe);
    call.ticket().map_output(0, 0);
    runtime.active.store(true, Ordering::Release);
    Python::initialize();
    Python::attach(|py| {
        let result = {
            let _guard = ActiveBatchGuard(&runtime.active);
            allocate_prepared_matrix(
                py,
                PreparedEvaluationMatrix {
                    rows: vec![outcome.row],
                    errors: Vec::new(),
                    actual_work: None,
                },
                Some(call),
                |_, _| {
                    assert!(capsule.snapshot().is_err());
                    assert!(runtime.active.load(Ordering::Acquire));
                    Err(pyo3::exceptions::PyMemoryError::new_err(
                        "synthetic final matrix allocation failure",
                    ))
                },
            )
        };
        let error = result.err().unwrap();
        assert!(error.is_instance_of::<pyo3::exceptions::PyMemoryError>(py));
        assert_eq!(
            error.value(py).str().unwrap().to_str().unwrap(),
            "synthetic final matrix allocation failure"
        );
    });
    assert!(!runtime.active.load(Ordering::Acquire));
    inspect(&capsule.snapshot().unwrap(), |payload| {
        assert_eq!(field!(payload, "call_status", String), "FAILED");
        let rows = work_rows(payload);
        assert_eq!(field!(rows[0], "native_status", String), "COMPLETE");
        assert_eq!(field!(rows[0], "account_starts", u64), 1);
        assert_eq!(field!(rows[0], "output_ordinal", Option<usize>), None);
    });
}

#[test]
fn prepared_matrix_is_allocated_while_active_before_capture_freezes_success() {
    let (runtime, _receiver) = channel_runtime();
    let binding = binding(&runtime, target_request(false, &[0, 1, 2]), 4, 1);
    let (capsule, call) = capture(std::slice::from_ref(&binding));
    let outcome = run_one(&runtime, binding, call.ticket(), execute_with_probe);
    call.ticket().map_output(0, 0);
    runtime.active.store(true, Ordering::Release);
    Python::initialize();
    Python::attach(|py| {
        let matrix = {
            let _guard = ActiveBatchGuard(&runtime.active);
            allocate_prepared_matrix(
                py,
                PreparedEvaluationMatrix {
                    rows: vec![outcome.row],
                    errors: Vec::new(),
                    actual_work: None,
                },
                Some(call),
                |py, value| {
                    assert!(capsule.snapshot().is_err());
                    assert!(runtime.active.load(Ordering::Acquire));
                    Py::new(py, value)
                },
            )
            .unwrap()
        };
        assert!(!runtime.active.load(Ordering::Acquire));
        let batch = matrix.borrow(py).actual_work_v1().unwrap();
        assert_frozen_equal(&batch, &capsule.snapshot().unwrap());
        inspect(&batch, |payload| {
            assert_eq!(field!(payload, "call_status", String), "COMPLETE");
            assert!(field!(payload, "capture_complete", bool));
            assert_eq!(
                field!(work_rows(payload)[0], "output_ordinal", Option<usize>),
                Some(0)
            );
        });
    });
}
