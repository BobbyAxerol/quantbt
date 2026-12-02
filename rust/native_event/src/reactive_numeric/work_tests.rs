use super::*;
use crate::reactive_numeric::*;
use pyo3::types::PyModule;
use std::ffi::CString;

fn model(py: Python<'_>, source: &str) -> Py<PyAny> {
    let code = CString::new(source).unwrap();
    let module = PyModule::from_code(
        py,
        code.as_c_str(),
        c"q121_reactive_work_fixture.py",
        c"q121_reactive_work_fixture",
    )
    .unwrap();
    module
        .getattr("Strategy")
        .unwrap()
        .call0()
        .unwrap()
        .unbind()
}

fn runner(py: Python<'_>, scalar_metrics: bool) -> ReactiveNumericRunnerCore {
    let stamps = (0..6)
        .map(|bar| 1_735_689_600_000_000_000_i64 + bar * 3_600_000_000_000)
        .collect();
    let market = FullMarketData::new(
        stamps,
        vec![100.0; 6],
        vec![100.0; 6],
        vec![100.0; 6],
        vec![100.0; 6],
        vec![1_000.0; 6],
        vec![0.0; 6],
        vec![false; 6],
        1,
    )
    .unwrap();
    ReactiveNumericRunnerCore::create_from_parts(
        py,
        Arc::new(market),
        vec![1.0],
        vec![5.0],
        vec![0.001],
        vec![0.001],
        vec![0.0],
        vec![0.0],
        1_000.0,
        0.005,
        0.0,
        false,
        MARKET_CLOSE,
        ACCOUNT_EQUITY,
        true,
        false,
        false,
        false,
        true,
        true,
        8,
        128,
        ReactiveRetentionProfileV1 {
            scalar_metrics,
            ..ReactiveRetentionProfileV1::default()
        },
    )
    .unwrap()
}

fn batch(py: Python<'_>, scalar_metrics: bool) -> ReactiveCandidateBatchRunnerCore {
    let candidates = (0..2)
        .map(|_| CandidateRuntimeState {
            core: runner(py, scalar_metrics),
            active: true,
            plan: WakePlanInternal::default(),
            previous: ReusableWakeObservationV1::with_symbols(1),
            current_observation: ReusableWakeObservationV1::with_symbols(1),
            has_previous_observation: false,
            current: full::FullStepResult::default(),
            wake_reason_mask: WAKE_INITIAL,
            error_code: 0,
        })
        .collect::<Vec<_>>();
    let writers = candidates
        .iter()
        .map(|candidate| candidate.core.writer.clone_ref(py))
        .collect();
    ReactiveCandidateBatchRunnerCore {
        physical_work: None,
        candidates,
        context: Py::new(py, ReactiveCandidateBatchContextV1::new_internal(1)).unwrap(),
        writer: Py::new(py, ReactiveCandidateCommandBatchV1::new_internal(writers)).unwrap(),
        started: false,
        poisoned: false,
        run_count: 0,
        last_callback_name: String::new(),
        last_callback_bar: -1,
    }
}

fn uint(value: &Bound<'_, PyDict>, key: &str) -> Option<u64> {
    value.get_item(key).unwrap().unwrap().extract().unwrap()
}

fn text(value: &Bound<'_, PyDict>, key: &str) -> String {
    value.get_item(key).unwrap().unwrap().extract().unwrap()
}

fn inner<'py>(value: &Bound<'py, PyDict>) -> Bound<'py, PyDict> {
    value
        .get_item("physical")
        .unwrap()
        .unwrap()
        .cast_into::<PyDict>()
        .unwrap()
}

const SCORING_FIELDS: [&str; 11] = [
    "schema",
    "request_fingerprint",
    "role",
    "status",
    "candidate_index",
    "shared_callback_owner",
    "scoring_status",
    "owner_invalid_reason",
    "receipt",
    "scored_bars",
    "six_counter_complete",
];
const RECEIPT_FIELDS: [&str; 9] = [
    "entered_marks",
    "completed_marks",
    "bar_samples",
    "daily_samples",
    "finalization_attempts",
    "finalized",
    "selected_population",
    "selected_samples",
    "invalid_reason",
];

fn assert_fields(value: &Bound<'_, PyDict>, fields: &[&str]) {
    let keys = value
        .keys()
        .iter()
        .map(|key| key.extract::<String>().unwrap())
        .collect::<Vec<_>>();
    assert_eq!(
        keys,
        fields
            .iter()
            .map(|key| (*key).to_owned())
            .collect::<Vec<_>>()
    );
}

fn receipt<'py>(value: &Bound<'py, PyDict>) -> Bound<'py, PyDict> {
    let result = value
        .get_item("receipt")
        .unwrap()
        .unwrap()
        .cast_into::<PyDict>()
        .unwrap();
    assert_fields(&result, &RECEIPT_FIELDS);
    result
}

fn scoring_shape(value: &Bound<'_, PyDict>, batch: bool) {
    let mut fields = SCORING_FIELDS.to_vec();
    if batch {
        fields.push("candidate_work");
    }
    assert_fields(value, &fields);
    assert_eq!(text(value, "schema"), "quantbt.reactive.reducer_work.v1");
    assert!(value.get_item("scored_bars").unwrap().unwrap().is_none());
    let complete = value.get_item("six_counter_complete").unwrap().unwrap();
    assert!(complete.is_exact_instance_of::<pyo3::types::PyBool>());
    assert!(!complete.extract::<bool>().unwrap());
}

fn json(py: Python<'_>, value: &Bound<'_, PyDict>) -> String {
    py.import("json")
        .unwrap()
        .call_method1("dumps", (value,))
        .unwrap()
        .extract()
        .unwrap()
}

fn assert_finance(left: &ReactiveRunData, right: &ReactiveRunData) {
    for (a, b) in [
        (&left.equity, &right.equity),
        (&left.positions, &right.positions),
        (&left.fees, &right.fees),
        (&left.turnover, &right.turnover),
        (&left.funding, &right.funding),
        (&left.initial_margin, &right.initial_margin),
        (&left.maintenance_margin, &right.maintenance_margin),
        (&left.fill_qty, &right.fill_qty),
        (&left.fill_price, &right.fill_price),
        (&left.fill_fee, &right.fill_fee),
        (&left.command_qty, &right.command_qty),
        (&left.command_price, &right.command_price),
        (&left.command_trigger, &right.command_trigger),
        (&left.final_positions, &right.final_positions),
    ] {
        assert_eq!(
            a.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
            b.iter().map(|v| v.to_bits()).collect::<Vec<_>>()
        );
    }
    assert_eq!(left.final_equity.to_bits(), right.final_equity.to_bits());
    assert_eq!(left.fill_bar, right.fill_bar);
    assert_eq!(left.fill_order_id, right.fill_order_id);
    assert_eq!(left.event_kind, right.event_kind);
    assert_eq!(left.command_action, right.command_action);
    assert_eq!(
        (
            left.fill_count,
            left.rejected_count,
            left.canceled_count,
            left.bars_processed
        ),
        (
            right.fill_count,
            right.rejected_count,
            right.canceled_count,
            right.bars_processed
        )
    );
    assert_eq!(
        left.score_snapshot.is_some(),
        right.score_snapshot.is_some()
    );
    if let (Some(a), Some(b)) = (&left.score_snapshot, &right.score_snapshot) {
        let bits = |value: &ReactiveScoreSnapshotV1| {
            [
                value.initial_capital,
                value.final_equity,
                value.total_return_pct,
                value.cagr_pct,
                value.sharpe,
                value.sortino,
                value.calmar,
                value.omega,
                value.max_drawdown_pct,
                value.avg_drawdown_pct,
                value.profit_factor,
                value.long_hitrate_pct,
                value.short_hitrate_pct,
                value.avg_win_pct,
                value.avg_loss_pct,
                value.expectancy_pct,
                value.max_initial_margin,
                value.max_maintenance_margin,
            ]
            .map(f64::to_bits)
        };
        assert_eq!(bits(a), bits(b));
        assert_eq!(
            (a.max_dd_duration_days, a.avg_dd_duration_days, a.num_trades),
            (b.max_dd_duration_days, b.avg_dd_duration_days, b.num_trades)
        );
    }
}

#[test]
fn whole_batch_callback_failure_retains_each_account_and_one_dispatch_prefix() {
    Python::initialize();
    Python::attach(|py| {
        let mut value = batch(py, true);
        value
            .start_physical_work(&"70".repeat(32), &["71".repeat(32), "72".repeat(32)])
            .unwrap();
        let source = format!(
            "{}\nclass Base(Strategy): pass\nclass Strategy(Base):\n    def on_wake_batch(self, context, out):\n        if context.bar_index == 1: raise LookupError('literal batch failure')\n        return Plans(context.candidate_ids, context.bar_index)\n",
            BATCH
        );
        let error = match value.run(py, model(py, &source), "held_for_session") {
            Err(error) => error,
            Ok(_) => panic!("raising batch callback unexpectedly succeeded"),
        };
        assert!(error.is_instance_of::<pyo3::exceptions::PyLookupError>(py));
        let root = value.physical_work_snapshot(py).unwrap().unwrap();
        assert_eq!(uint(&root, "python_callback_dispatches"), Some(2));
        assert_eq!(text(&root, "status"), "FAILED");
        let scoring = value.scoring_work_snapshot(py).unwrap().unwrap();
        assert_eq!(text(&scoring, "status"), "FAILED");
        assert_eq!(
            text(&scoring, "scoring_status"),
            "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
        );
        for candidate in &value.candidates {
            let work = candidate.core.physical_work_snapshot(py).unwrap().unwrap();
            assert_eq!(text(&work, "status"), "FAILED");
            assert_eq!(uint(&work, "metric_observations_completed"), Some(2));
            assert_eq!(uint(&inner(&work), "committed_steps"), Some(2));
            let scoring = candidate.core.scoring_work_snapshot(py).unwrap().unwrap();
            assert_eq!(text(&scoring, "scoring_status"), "PREFIX");
            assert_eq!(uint(&receipt(&scoring), "completed_marks"), Some(2));
            assert_eq!(uint(&receipt(&scoring), "finalization_attempts"), Some(0));
        }
    });
}

const EVERY_BAR: &str = "\nclass Strategy:\n    def on_bar_close(self, context, out):\n        if context.bar_index == 0: out.market(0, 'buy', 1.0)\n        if context.bar_index == 2: out.market(0, 'sell', 1.0)\n";
const SPARSE: &str = "\nclass Plan:\n    def as_native_wire(self):\n        return (None, None, False, False, False, False, (), (), (), ())\nclass Strategy:\n    def on_wake(self, context, out):\n        return Plan()\n";
const BLOCK: &str = "\nclass Plan:\n    def __init__(self, stop): self.stop = stop\n    def as_native_payload(self):\n        return {'schema': 'quantbt-block-plan-v1', 'stop_bar': self.stop, 'invalidate_on_fill': False, 'invalidate_on_reject': False, 'invalidate_on_margin_change': False}\nclass Strategy:\n    def next_block(self, context, start_bar, max_stop_bar, out):\n        return Plan(max_stop_bar)\n";
const BATCH: &str = "\nclass Plans:\n    def __init__(self, ids, bar): self.ids, self.bar = ids, bar\n    def as_native_wire(self):\n        return [(int(i), (self.bar+1 if self.bar < 5 else None, None, False, False, False, False, (), (), (), ())) for i in self.ids]\nclass Strategy:\n    def on_wake_batch(self, context, out):\n        return Plans(context.candidate_ids, context.bar_index)\n";

#[test]
fn single_real_dispatch_and_metric_observations_match_financial_capture_off() {
    Python::initialize();
    Python::attach(|py| {
        for scalar in [false, true] {
            let (mut off, mut on) = (runner(py, scalar), runner(py, scalar));
            assert!(off.scoring_work_snapshot(py).unwrap().is_none());
            on.begin_physical_work_capture(&"61".repeat(32)).unwrap();
            let initial = on.physical_work_snapshot(py).unwrap().unwrap();
            assert_eq!(uint(&inner(&initial), "account_starts"), Some(0));
            let initial_scoring = on.scoring_work_snapshot(py).unwrap().unwrap();
            scoring_shape(&initial_scoring, false);
            assert_eq!(
                text(&initial_scoring, "scoring_status"),
                if scalar {
                    "NOT_OBSERVED"
                } else {
                    "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
                }
            );
            assert!(
                initial_scoring
                    .get_item("receipt")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            let a = off
                .run(py, model(py, EVERY_BAR), "held_for_session")
                .unwrap();
            let b = on
                .run(py, model(py, EVERY_BAR), "held_for_session")
                .unwrap();
            assert_finance(
                a.borrow(py).data.as_ref().unwrap(),
                b.borrow(py).data.as_ref().unwrap(),
            );
            let work = on.physical_work_snapshot(py).unwrap().unwrap();
            let physical_json = json(py, &work);
            let scoring = on.scoring_work_snapshot(py).unwrap().unwrap();
            scoring_shape(&scoring, false);
            assert_eq!(
                json(py, &scoring),
                json(
                    py,
                    &b.borrow(py).scoring_work_snapshot(py).unwrap().unwrap()
                )
            );
            assert_eq!(
                text(&scoring, "scoring_status"),
                if scalar {
                    "FINALIZED"
                } else {
                    "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
                }
            );
            if scalar {
                let value = receipt(&scoring);
                assert_eq!(uint(&value, "finalization_attempts"), Some(1));
                assert_eq!(text(&value, "selected_population"), "bar_returns");
            }
            let scoring_json = json(py, &scoring);
            scoring.set_item("status", "FORGED").unwrap();
            if scalar {
                receipt(&scoring).set_item("completed_marks", 999).unwrap();
            }
            assert_eq!(
                json(py, &on.scoring_work_snapshot(py).unwrap().unwrap()),
                scoring_json
            );
            assert_eq!(
                json(py, &on.physical_work_snapshot(py).unwrap().unwrap()),
                physical_json
            );
            assert_eq!(text(&work, "status"), "COMPLETE");
            let receipt = on.physical_work.as_ref().unwrap().score_receipt();
            assert_eq!(receipt.is_some(), scalar);
            if let Some(receipt) = receipt {
                assert_eq!(receipt.completed_marks, 6);
                assert_eq!(receipt.selected_samples, Some(6));
                assert!(receipt.finalized);
            }
            assert_eq!(uint(&work, "python_callback_dispatches"), Some(6));
            assert_eq!(
                uint(&work, "metric_observations_completed"),
                scalar.then_some(6)
            );
            let physical = inner(&work);
            assert_eq!(uint(&physical, "committed_steps"), Some(6));
            assert_eq!(uint(&physical, "commands"), Some(2));
            assert_eq!(uint(&physical, "committed_fills"), Some(2));
            assert!((on.inner.equity - 999.8).abs() < 1e-9);
            let old = b.borrow(py).physical_work_snapshot(py).unwrap().unwrap();
            assert!(
                a.borrow_mut(py)
                    .consume(py)
                    .unwrap()
                    .bind(py)
                    .get_item("physical_work")
                    .unwrap()
                    .is_none()
            );
            let consumed = b.borrow_mut(py).consume(py).unwrap();
            assert!(
                consumed
                    .bind(py)
                    .get_item("physical_work")
                    .unwrap()
                    .is_some()
            );
            assert!(
                consumed
                    .bind(py)
                    .get_item("scoring_work")
                    .unwrap()
                    .is_none()
            );
            assert!(consumed.bind(py).get_item("receipt").unwrap().is_none());
            assert!(b.borrow(py).consumed());
            on.reset(py).unwrap();
            assert!(on.physical_work_snapshot(py).unwrap().is_none());
            assert!(on.scoring_work_snapshot(py).unwrap().is_none());
            assert_eq!(
                json(
                    py,
                    &b.borrow(py).scoring_work_snapshot(py).unwrap().unwrap()
                ),
                scoring_json
            );
            on.begin_physical_work_capture(&"60".repeat(32)).unwrap();
            assert_eq!(
                text(
                    &on.scoring_work_snapshot(py).unwrap().unwrap(),
                    "request_fingerprint"
                ),
                "60".repeat(32)
            );
            assert_eq!(
                json(
                    py,
                    &b.borrow(py).scoring_work_snapshot(py).unwrap().unwrap()
                ),
                scoring_json
            );
            assert_eq!(text(&initial_scoring, "status"), "ACTIVE");
            assert_eq!(
                uint(
                    &b.borrow(py).physical_work_snapshot(py).unwrap().unwrap(),
                    "python_callback_dispatches"
                ),
                Some(6)
            );
            assert_eq!(uint(&old, "python_callback_dispatches"), Some(6));
            assert_eq!(uint(&inner(&initial), "account_starts"), Some(0));
        }
    });
}

#[test]
fn sparse_and_block_gap_execution_is_not_replaced_by_callback_or_padded_path_counts() {
    Python::initialize();
    Python::attach(|py| {
        for (source, block) in [(SPARSE, false), (BLOCK, true)] {
            let (mut off, mut on) = (runner(py, true), runner(py, true));
            on.begin_physical_work_capture(&"62".repeat(32)).unwrap();
            let a = if block {
                off.run_block(py, model(py, source), "release_between_callbacks")
            } else {
                off.run_sparse(py, model(py, source), "release_between_callbacks")
            }
            .unwrap();
            let b = if block {
                on.run_block(py, model(py, source), "release_between_callbacks")
            } else {
                on.run_sparse(py, model(py, source), "release_between_callbacks")
            }
            .unwrap();
            assert_finance(
                a.borrow(py).data.as_ref().unwrap(),
                b.borrow(py).data.as_ref().unwrap(),
            );
            let value = on.physical_work_snapshot(py).unwrap().unwrap();
            let scoring = on.scoring_work_snapshot(py).unwrap().unwrap();
            assert_eq!(text(&scoring, "scoring_status"), "FINALIZED");
            assert_eq!(uint(&receipt(&scoring), "completed_marks"), Some(6));
            assert_eq!(uint(&receipt(&scoring), "selected_samples"), Some(6));
            assert_eq!(uint(&value, "python_callback_dispatches"), Some(1));
            assert_eq!(uint(&value, "metric_observations_entered"), Some(6));
            assert_eq!(uint(&value, "metric_observations_completed"), Some(6));
            assert_eq!(uint(&inner(&value), "execution_attempts"), Some(6));
            assert_eq!(uint(&inner(&value), "commands"), Some(0));
        }
    });
}

#[test]
fn raised_callback_retains_original_type_and_committed_prefix_after_local_output_drop() {
    Python::initialize();
    Python::attach(|py| {
        let mut value = runner(py, true);
        value.begin_physical_work_capture(&"63".repeat(32)).unwrap();
        let strategy = model(
            py,
            "\nclass Strategy:\n    def on_bar_close(self, context, out):\n        out.market(0, 'buy', 1.0)\n        if context.bar_index == 1: raise LookupError('literal callback failure')\n",
        );
        let error = match value.run(py, strategy, "held_for_session") {
            Err(error) => error,
            Ok(_) => panic!("literal raising callback unexpectedly succeeded"),
        };
        assert!(error.is_instance_of::<pyo3::exceptions::PyLookupError>(py));
        let work = value.physical_work_snapshot(py).unwrap().unwrap();
        assert_eq!(text(&work, "status"), "FAILED");
        assert_eq!(uint(&work, "python_callback_dispatches"), Some(2));
        assert_eq!(uint(&work, "metric_observations_completed"), Some(2));
        assert_eq!(uint(&inner(&work), "committed_steps"), Some(2));
        assert_eq!(uint(&inner(&work), "commands"), Some(1));
        assert_eq!(uint(&inner(&work), "committed_fills"), Some(1));
        assert!(value.poisoned);
        let scoring = value.scoring_work_snapshot(py).unwrap().unwrap();
        assert_eq!(text(&scoring, "status"), "FAILED");
        assert_eq!(text(&scoring, "scoring_status"), "PREFIX");
        assert_eq!(uint(&receipt(&scoring), "completed_marks"), Some(2));
        assert_eq!(uint(&receipt(&scoring), "finalization_attempts"), Some(0));
        assert!(
            receipt(&scoring)
                .get_item("selected_samples")
                .unwrap()
                .unwrap()
                .is_none()
        );
        let scoring_json = json(py, &scoring);
        assert_eq!(
            json(py, &value.scoring_work_snapshot(py).unwrap().unwrap()),
            scoring_json
        );
        value.reset(py).unwrap();
        assert!(value.scoring_work_snapshot(py).unwrap().is_none());
        assert_eq!(json(py, &scoring), scoring_json);
        assert_eq!(uint(&work, "python_callback_dispatches"), Some(2));
    });
}

#[test]
fn pre_execution_rejection_has_zero_actual_work_and_cannot_reuse_a_terminal_capture() {
    Python::initialize();
    Python::attach(|py| {
        let mut value = runner(py, true);
        value.begin_physical_work_capture(&"64".repeat(32)).unwrap();
        assert!(
            value
                .run_window(py, model(py, EVERY_BAR), 5, Some(4), "held_for_session")
                .is_err()
        );
        let work = value.physical_work_snapshot(py).unwrap().unwrap();
        assert_eq!(uint(&work, "python_callback_dispatches"), Some(0));
        let scoring = value.scoring_work_snapshot(py).unwrap().unwrap();
        assert_eq!(text(&scoring, "status"), "FAILED");
        assert_eq!(text(&scoring, "scoring_status"), "NOT_OBSERVED");
        assert!(scoring.get_item("receipt").unwrap().unwrap().is_none());
        assert_eq!(uint(&inner(&work), "account_starts"), Some(0));
        assert_eq!(value.run_count, 0);
        assert!(
            value
                .run(py, model(py, EVERY_BAR), "held_for_session")
                .is_err()
        );
        value.reset(py).unwrap();
        value.begin_physical_work_capture(&"65".repeat(32)).unwrap();
        assert!(
            value
                .run(py, model(py, EVERY_BAR), "held_for_session")
                .is_ok()
        );
    });
}

#[test]
fn one_batch_dispatch_has_one_owner_and_never_multiplies_by_candidate_count() {
    Python::initialize();
    Python::attach(|py| {
        let mut value = batch(py, true);
        assert!(value.scoring_work_snapshot(py).unwrap().is_none());
        value
            .start_physical_work(&"66".repeat(32), &["67".repeat(32), "68".repeat(32)])
            .unwrap();
        let output = value.run(py, model(py, BATCH), "held_for_session").unwrap();
        let work = value.physical_work_snapshot(py).unwrap().unwrap();
        let physical_json = json(py, &work);
        let scoring = value.scoring_work_snapshot(py).unwrap().unwrap();
        scoring_shape(&scoring, true);
        assert_eq!(text(&scoring, "role"), "SHARED_BATCH_CALLBACK_OWNER");
        assert_eq!(
            text(&scoring, "scoring_status"),
            "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
        );
        assert!(scoring.get_item("receipt").unwrap().unwrap().is_none());
        let parts = scoring
            .get_item("candidate_work")
            .unwrap()
            .unwrap()
            .cast_into::<PyList>()
            .unwrap();
        assert_eq!(parts.len(), 2);
        for (index, part) in parts.iter().enumerate() {
            let part = part.cast_into::<PyDict>().unwrap();
            scoring_shape(&part, false);
            assert_eq!(text(&part, "role"), "BATCH_PARTICIPANT");
            assert_eq!(text(&part, "scoring_status"), "FINALIZED");
            assert_eq!(uint(&part, "candidate_index"), Some(index as u64));
            assert_eq!(text(&part, "shared_callback_owner"), "66".repeat(32));
            assert_eq!(
                text(&part, "request_fingerprint"),
                if index == 0 {
                    "67".repeat(32)
                } else {
                    "68".repeat(32)
                }
            );
            assert_eq!(uint(&receipt(&part), "completed_marks"), Some(6));
        }
        let scoring_json = json(py, &scoring);
        assert_eq!(
            json(
                py,
                &output
                    .borrow(py)
                    .scoring_work_snapshot(py)
                    .unwrap()
                    .unwrap()
            ),
            scoring_json
        );
        receipt(&parts.get_item(0).unwrap().cast_into::<PyDict>().unwrap())
            .set_item("completed_marks", 999)
            .unwrap();
        assert_eq!(
            json(py, &value.scoring_work_snapshot(py).unwrap().unwrap()),
            scoring_json
        );
        assert_eq!(
            json(py, &value.physical_work_snapshot(py).unwrap().unwrap()),
            physical_json
        );
        assert_eq!(uint(&work, "python_callback_dispatches"), Some(6));
        assert_eq!(uint(&work, "metric_observations_completed"), None);
        let data = output.borrow(py);
        assert_eq!(
            data.data
                .as_ref()
                .unwrap()
                .iter()
                .map(|v| v.python_callback_calls)
                .sum::<usize>(),
            12
        );
        for candidate in &value.candidates {
            let part = candidate.core.physical_work_snapshot(py).unwrap().unwrap();
            assert_eq!(uint(&part, "python_callback_dispatches"), None);
            assert_eq!(
                text(&part, "callback_unavailable_reason"),
                "SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE"
            );
            assert_eq!(uint(&part, "metric_observations_completed"), Some(6));
            assert_eq!(uint(&inner(&part), "committed_steps"), Some(6));
        }
        drop(data);
        let consumed = output.borrow_mut(py).consume(py).unwrap();
        assert!(
            consumed
                .bind(py)
                .get_item("scoring_work")
                .unwrap()
                .is_none()
        );
        value.reset(py).unwrap();
        assert!(value.physical_work_snapshot(py).unwrap().is_none());
        assert!(value.scoring_work_snapshot(py).unwrap().is_none());
        assert!(output.borrow(py).consumed());
        assert_eq!(
            json(
                py,
                &output
                    .borrow(py)
                    .scoring_work_snapshot(py)
                    .unwrap()
                    .unwrap()
            ),
            scoring_json
        );
        assert_eq!(
            uint(
                &output
                    .borrow(py)
                    .physical_work_snapshot(py)
                    .unwrap()
                    .unwrap(),
                "python_callback_dispatches"
            ),
            Some(6)
        );
    });
}

#[test]
fn batch_candidate_local_failure_preserves_its_shorter_measured_prefix() {
    Python::initialize();
    Python::attach(|py| {
        let mut value = batch(py, true);
        value
            .start_physical_work(&"69".repeat(32), &["6a".repeat(32), "6b".repeat(32)])
            .unwrap();
        let source = format!(
            "{}\nclass Base(Strategy): pass\nclass Strategy(Base):\n    def on_wake_batch(self, context, out):\n        if context.bar_index == 0: out.fail_candidate(1, 1)\n        return Plans(context.candidate_ids, context.bar_index)\n",
            BATCH
        );
        let output = value
            .run(py, model(py, &source), "held_for_session")
            .unwrap();
        assert_eq!(output.borrow(py).candidate_error_codes, vec![0, 1]);
        let good = value.candidates[0]
            .core
            .physical_work_snapshot(py)
            .unwrap()
            .unwrap();
        let failed = value.candidates[1]
            .core
            .physical_work_snapshot(py)
            .unwrap()
            .unwrap();
        assert_eq!(text(&good, "status"), "COMPLETE");
        assert_eq!(text(&failed, "status"), "FAILED");
        assert_eq!(uint(&good, "metric_observations_completed"), Some(6));
        assert_eq!(uint(&failed, "metric_observations_completed"), Some(1));
        assert_eq!(uint(&inner(&failed), "committed_steps"), Some(1));
        for (index, candidate) in value.candidates.iter().enumerate() {
            let scoring = candidate.core.scoring_work_snapshot(py).unwrap().unwrap();
            assert_eq!(
                text(&scoring, "status"),
                if index == 0 { "COMPLETE" } else { "FAILED" }
            );
            assert_eq!(text(&scoring, "scoring_status"), "FINALIZED");
            assert_eq!(
                uint(&receipt(&scoring), "completed_marks"),
                Some(if index == 0 { 6 } else { 1 })
            );
        }
    });
}

#[test]
fn invalid_batch_identity_roster_is_rejected_before_any_owner_is_attached() {
    Python::initialize();
    Python::attach(|py| {
        let mut value = batch(py, false);
        for values in [vec!["6a".repeat(32)], vec!["6a".repeat(32), "X".repeat(64)]] {
            assert!(
                value
                    .start_physical_work(&"69".repeat(32), &values)
                    .is_err()
            );
            assert!(value.physical_work.is_none());
            assert!(
                value.candidates.iter().all(|v| v
                    .core
                    .inner
                    .interactive_execution_work_snapshot()
                    .is_none())
            );
        }
    });
}

#[test]
fn observation_failure_overflow_and_poison_never_become_fabricated_success() {
    let work = ReactiveWorkV1::single([1; 32], true);
    work.enter_observation(31);
    work.complete_observation(31, false, None);
    assert_eq!(work.lock().observations_entered, Some(1));
    assert_eq!(work.lock().observations_completed, Some(0));
    assert!(work.lock().observation_failed);
    work.lock().callbacks = Some(u64::MAX);
    work.callback();
    assert_eq!(work.lock().callbacks, None);
    let shared = work.clone();
    let _ = std::panic::catch_unwind(|| {
        let _guard = shared.0.lock().unwrap();
        panic!("literal work-lock fault");
    });
    assert_eq!(work.lock().invalid_reason, Some("WORK_LOCK_POISONED"));
}

#[test]
fn duplicate_observation_completion_is_detected_and_terminal_state_is_frozen() {
    let work = ReactiveWorkV1::single([2; 32], true);
    work.enter_observation(31);
    work.complete_observation(31, true, None);
    work.complete_observation(31, true, None);
    assert_eq!(work.lock().observations_completed, Some(1));
    assert_eq!(
        work.lock().invalid_reason,
        Some("OBSERVATION_COMPLETION_MISMATCH")
    );
    work.finish(false, None, None);
    work.callback();
    work.enter_observation(32);
    work.complete_observation(32, true, None);
    assert_eq!(work.lock().callbacks, Some(0));
    assert_eq!(work.lock().observations_completed, Some(1));
}

#[test]
fn reducer_receipt_prefix_survives_shared_owner_drop_without_finalization() {
    let mut reducer =
        crate::reactive_score::ReactiveOnlineScoreV1::new(1000., 1, 365, 8760., 0, 2).unwrap();
    reducer.enable_work_capture();
    let owner = ReactiveWorkV1::single([3; 32], true);
    reducer.observe(0, 1000., &[0.], 0., 0.).unwrap();
    owner.record_score_receipt(reducer.work_snapshot());
    assert!(reducer.observe(1, f64::NAN, &[0.], 0., 0.).is_err());
    owner.record_score_receipt(reducer.work_snapshot());
    owner.finish(false, None, None);
    let retained = owner.clone();
    drop(reducer);
    drop(owner);
    let saved_receipt = retained.score_receipt().unwrap();
    assert_eq!(
        (saved_receipt.entered_marks, saved_receipt.completed_marks),
        (2, 1)
    );
    assert!(!saved_receipt.finalized);
    assert_eq!(saved_receipt.selected_population, None);
    Python::initialize();
    Python::attach(|py| {
        let value = retained.scoring_payload(py).unwrap();
        scoring_shape(&value, false);
        assert_eq!(text(&value, "status"), "FAILED");
        assert_eq!(text(&value, "scoring_status"), "PREFIX");
        let payload = value
            .get_item("receipt")
            .unwrap()
            .unwrap()
            .cast_into::<PyDict>()
            .unwrap();
        assert_fields(&payload, &RECEIPT_FIELDS);
        assert_eq!(uint(&payload, "entered_marks"), Some(2));
        assert_eq!(uint(&payload, "completed_marks"), Some(1));
        assert_eq!(uint(&payload, "bar_samples"), Some(1));
        assert_eq!(uint(&payload, "finalization_attempts"), Some(0));
        assert!(
            payload
                .get_item("selected_samples")
                .unwrap()
                .unwrap()
                .is_none()
        );
        payload.set_item("completed_marks", 900).unwrap();
        assert_eq!(retained.score_receipt(), Some(saved_receipt));
        assert_eq!(
            uint(
                &receipt(&retained.scoring_payload(py).unwrap()),
                "completed_marks"
            ),
            Some(1)
        );
    });
}

#[test]
fn callback_only_and_scoring_disabled_owners_do_not_gain_score_receipts() {
    Python::initialize();
    Python::attach(|py| {
        for (owner, status) in [
            (
                ReactiveWorkV1::single([4; 32], false),
                "NOT_APPLICABLE_SCALAR_METRICS_DISABLED",
            ),
            (
                ReactiveWorkV1::participant([6; 32], false, 0, [5; 32]),
                "NOT_APPLICABLE_SCALAR_METRICS_DISABLED",
            ),
            (
                ReactiveWorkV1::batch([5; 32]),
                "NOT_APPLICABLE_CALLBACK_ONLY_OWNER",
            ),
        ] {
            owner.record_score_receipt(Some(ReducerWorkReceiptV1::default()));
            assert!(owner.score_receipt().is_none());
            for complete in [false, true] {
                if complete {
                    owner.finish(true, None, None);
                }
                let value = owner.scoring_payload(py).unwrap();
                scoring_shape(&value, false);
                assert_eq!(text(&value, "scoring_status"), status);
                assert!(value.get_item("receipt").unwrap().unwrap().is_none());
            }
        }
    });
}

#[test]
fn reducer_getter_preserves_exact_uint64_fields_and_detached_prefix() {
    Python::initialize();
    Python::attach(|py| {
        let owner = ReactiveWorkV1::single([0x81; 32], true);
        let original = ReducerWorkReceiptV1 {
            entered_marks: u64::MAX,
            completed_marks: u64::MAX,
            bar_samples: u64::MAX,
            daily_samples: u64::MAX,
            ..Default::default()
        };
        owner.record_score_receipt(Some(original));
        let value = owner.scoring_payload(py).unwrap();
        scoring_shape(&value, false);
        assert_eq!(text(&value, "request_fingerprint"), "81".repeat(32));
        assert_eq!(text(&value, "role"), "SINGLE_RUN");
        assert_eq!(text(&value, "scoring_status"), "PREFIX");
        assert!(
            value
                .get_item("candidate_index")
                .unwrap()
                .unwrap()
                .is_none()
        );
        assert!(
            value
                .get_item("shared_callback_owner")
                .unwrap()
                .unwrap()
                .is_none()
        );
        let prefix = receipt(&value);
        for (key, expected) in [
            ("entered_marks", u64::MAX),
            ("completed_marks", u64::MAX),
            ("bar_samples", u64::MAX),
            ("daily_samples", u64::MAX),
            ("finalization_attempts", 0),
        ] {
            let count = prefix.get_item(key).unwrap().unwrap();
            assert!(count.is_exact_instance_of::<pyo3::types::PyInt>());
            assert_eq!(count.extract::<u64>().unwrap(), expected);
        }
        assert!(
            prefix
                .get_item("finalized")
                .unwrap()
                .unwrap()
                .is_exact_instance_of::<pyo3::types::PyBool>()
        );
        let before = json(py, &value);
        prefix.set_item("entered_marks", true).unwrap();
        value.set_item("schema", "forged").unwrap();
        assert_eq!(json(py, &owner.scoring_payload(py).unwrap()), before);
        assert_eq!(owner.score_receipt(), Some(original));
    });
}

#[test]
fn reducer_getter_distinguishes_not_observed_and_invalid_owner_or_receipt() {
    Python::initialize();
    Python::attach(|py| {
        let owner = ReactiveWorkV1::single([0x82; 32], true);
        let initial = owner.scoring_payload(py).unwrap();
        assert_eq!(text(&initial, "scoring_status"), "NOT_OBSERVED");
        assert!(initial.get_item("receipt").unwrap().unwrap().is_none());
        owner.record_score_receipt(Some(ReducerWorkReceiptV1::default()));
        assert!(
            owner
                .scoring_payload(py)
                .unwrap()
                .get_item("receipt")
                .unwrap()
                .unwrap()
                .is_none()
        );
        let invalid = ReducerWorkReceiptV1 {
            entered_marks: 2,
            completed_marks: 1,
            bar_samples: 1,
            invalid_reason: Some("COUNTER_OVERFLOW"),
            ..Default::default()
        };
        owner.record_score_receipt(Some(invalid));
        let value = owner.scoring_payload(py).unwrap();
        assert_eq!(text(&value, "scoring_status"), "INVALID");
        assert_eq!(text(&receipt(&value), "invalid_reason"), "COUNTER_OVERFLOW");
        assert_eq!(uint(&receipt(&value), "completed_marks"), Some(1));
        owner.lock().invalid_reason = Some("OBSERVATION_COMPLETION_MISMATCH");
        let value = owner.scoring_payload(py).unwrap();
        assert_eq!(
            text(&value, "owner_invalid_reason"),
            "OBSERVATION_COMPLETION_MISMATCH"
        );
        assert_eq!(owner.score_receipt(), Some(invalid));
        let missing = ReactiveWorkV1::single([0x83; 32], true);
        missing.enter_observation(0);
        let value = missing.scoring_payload(py).unwrap();
        assert_eq!(text(&value, "scoring_status"), "INVALID");
        assert!(value.get_item("receipt").unwrap().unwrap().is_none());
        let poisoned = ReactiveWorkV1::single([0x84; 32], true);
        let shared = poisoned.clone();
        let _ = std::panic::catch_unwind(|| {
            let _guard = shared.0.lock().unwrap();
            panic!("literal reducer getter lock fault");
        });
        let value = poisoned.scoring_payload(py).unwrap();
        assert_eq!(text(&value, "scoring_status"), "INVALID");
        assert_eq!(text(&value, "owner_invalid_reason"), "WORK_LOCK_POISONED");
        assert!(value.get_item("receipt").unwrap().unwrap().is_none());
    });
}

#[test]
fn reducer_getter_rejects_unknown_protocol_values_and_unbounded_reasons() {
    Python::initialize();
    Python::attach(|py| {
        let owner = ReactiveWorkV1::single([0x85; 32], true);
        owner.lock().role = "UNKNOWN";
        assert!(owner.scoring_payload(py).is_err());
        owner.lock().role = "SINGLE_RUN";
        owner.lock().status = "UNKNOWN";
        assert!(owner.scoring_payload(py).is_err());
        owner.lock().status = "ACTIVE";
        const LONG_REASON: &str = concat!(
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        );
        for reason in [
            "",
            "lowercase",
            "BAD REASON",
            "BAD\nREASON",
            "\u{e9}",
            LONG_REASON,
        ] {
            owner.lock().invalid_reason = Some(reason);
            assert!(owner.scoring_payload(py).is_err());
            owner.lock().invalid_reason = None;
            owner.record_score_receipt(Some(ReducerWorkReceiptV1 {
                invalid_reason: Some(reason),
                ..Default::default()
            }));
            assert!(owner.scoring_payload(py).is_err());
        }
        owner.record_score_receipt(Some(ReducerWorkReceiptV1 {
            selected_population: Some("account_pnl"),
            ..Default::default()
        }));
        assert!(owner.scoring_payload(py).is_err());
        let disabled = ReactiveWorkV1::single([0x86; 32], false);
        disabled.lock().score_receipt = Some(ReducerWorkReceiptV1::default());
        assert!(disabled.scoring_payload(py).is_err());
        let participant = ReactiveWorkV1::participant([0x87; 32], true, 0, [0x88; 32]);
        participant.lock().shared_callback_owner = None;
        assert!(participant.scoring_payload(py).is_err());
    });
}

#[test]
fn reducer_getter_marks_inconsistent_terminal_receipts_invalid_without_repair() {
    Python::initialize();
    Python::attach(|py| {
        let owner = ReactiveWorkV1::single([0x89; 32], true);
        let valid = ReducerWorkReceiptV1 {
            entered_marks: 5,
            completed_marks: 5,
            bar_samples: 5,
            daily_samples: 2,
            finalization_attempts: 1,
            finalized: true,
            selected_population: Some("daily_returns"),
            selected_samples: Some(2),
            invalid_reason: None,
        };
        for invalid in [
            ReducerWorkReceiptV1 {
                finalization_attempts: 2,
                ..valid
            },
            ReducerWorkReceiptV1 {
                finalization_attempts: 0,
                ..valid
            },
            ReducerWorkReceiptV1 {
                completed_marks: 4,
                ..valid
            },
            ReducerWorkReceiptV1 {
                completed_marks: 6,
                ..valid
            },
            ReducerWorkReceiptV1 {
                selected_samples: Some(5),
                ..valid
            },
            ReducerWorkReceiptV1 {
                selected_samples: None,
                ..valid
            },
            ReducerWorkReceiptV1 {
                selected_population: None,
                ..valid
            },
            ReducerWorkReceiptV1 {
                finalized: false,
                ..valid
            },
        ] {
            owner.record_score_receipt(Some(invalid));
            let value = owner.scoring_payload(py).unwrap();
            assert_eq!(text(&value, "scoring_status"), "INVALID");
            assert_eq!(
                uint(&receipt(&value), "entered_marks"),
                Some(invalid.entered_marks)
            );
            assert_eq!(
                uint(&receipt(&value), "completed_marks"),
                Some(invalid.completed_marks)
            );
            assert_eq!(
                uint(&receipt(&value), "finalization_attempts"),
                Some(invalid.finalization_attempts)
            );
            assert_eq!(
                uint(&receipt(&value), "selected_samples"),
                invalid.selected_samples
            );
            assert_eq!(owner.score_receipt(), Some(invalid));
        }
        owner.record_score_receipt(Some(valid));
        owner.finish(false, None, None);
        let value = owner.scoring_payload(py).unwrap();
        assert_eq!(text(&value, "status"), "FAILED");
        assert_eq!(text(&value, "scoring_status"), "FINALIZED");
        assert_eq!(owner.score_receipt(), Some(valid));
    });
}

#[test]
fn reducer_getter_selects_real_bar_and_daily_populations_without_scored_bars() {
    Python::initialize();
    Python::attach(|py| {
        for (stamps, population, samples) in [
            (vec![0, 1, 2], "bar_returns", 3),
            (
                vec![
                    0,
                    1,
                    86_400_000_000_000,
                    86_400_000_000_001,
                    172_800_000_000_000,
                ],
                "daily_returns",
                2,
            ),
        ] {
            let mut reducer = crate::reactive_score::ReactiveOnlineScoreV1::new(
                1000.,
                1,
                365,
                8760.,
                0,
                3 * 86_400_000_000_000,
            )
            .unwrap();
            reducer.enable_work_capture();
            let owner = ReactiveWorkV1::single([0x90; 32], true);
            for &stamp in &stamps {
                reducer.observe(stamp, 1000., &[0.], 0., 0.).unwrap();
            }
            owner.record_score_receipt(reducer.work_snapshot());
            let prefix = owner.scoring_payload(py).unwrap();
            assert_eq!(text(&prefix, "scoring_status"), "PREFIX");
            assert_eq!(uint(&receipt(&prefix), "finalization_attempts"), Some(0));
            assert!(
                receipt(&prefix)
                    .get_item("selected_population")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            reducer.finish();
            owner.record_score_receipt(reducer.work_snapshot());
            owner.finish(true, None, None);
            drop(reducer);
            let value = owner.scoring_payload(py).unwrap();
            scoring_shape(&value, false);
            assert_eq!(text(&value, "scoring_status"), "FINALIZED");
            assert_eq!(text(&receipt(&value), "selected_population"), population);
            assert_eq!(uint(&receipt(&value), "selected_samples"), Some(samples));
            assert_eq!(
                uint(&receipt(&value), "completed_marks"),
                Some(stamps.len() as u64)
            );
            assert_eq!(
                uint(&receipt(&value), "bar_samples"),
                Some(stamps.len() as u64)
            );
            assert_eq!(uint(&receipt(&value), "finalization_attempts"), Some(1));
            assert_eq!(uint(&receipt(&prefix), "finalization_attempts"), Some(0));
        }
    });
}

#[test]
fn batch_reducer_getter_enforces_order_custody_and_its_separate_size_bound() {
    Python::initialize();
    Python::attach(|py| {
        const REASON: &str = concat!(
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        );
        let root = ReactiveWorkV1::batch([0x91; 32]);
        root.lock().invalid_reason = Some(REASON);
        let owners = (0..64)
            .map(|index| {
                let owner = ReactiveWorkV1::participant([0x92; 32], true, index, [0x91; 32]);
                owner.lock().invalid_reason = Some(REASON);
                owner.record_score_receipt(Some(ReducerWorkReceiptV1 {
                    entered_marks: u64::MAX,
                    completed_marks: u64::MAX,
                    bar_samples: u64::MAX,
                    daily_samples: u64::MAX,
                    finalization_attempts: u64::MAX,
                    finalized: true,
                    selected_population: Some("daily_returns"),
                    selected_samples: Some(u64::MAX),
                    invalid_reason: Some(REASON),
                }));
                owner
            })
            .collect::<Vec<_>>();
        let value = root
            .batch_scoring_payload(py, owners.iter().map(Some))
            .unwrap();
        scoring_shape(&value, true);
        let parts = value
            .get_item("candidate_work")
            .unwrap()
            .unwrap()
            .cast_into::<PyList>()
            .unwrap();
        assert_eq!(parts.len(), 64);
        for (index, part) in parts.iter().enumerate() {
            assert_eq!(
                uint(&part.cast_into::<PyDict>().unwrap(), "candidate_index"),
                Some(index as u64)
            );
        }
        assert!(json(py, &value).len() < 128 * 1024);
        let oversized = (0..65)
            .map(|index| ReactiveWorkV1::participant([index as u8; 32], true, index, [0x91; 32]))
            .collect::<Vec<_>>();
        assert!(
            root.batch_scoring_payload(py, oversized.iter().map(Some))
                .is_err()
        );
        assert!(
            root.batch_scoring_payload(py, [Some(&owners[1]), Some(&owners[0])].into_iter())
                .is_err()
        );
        assert!(root.batch_scoring_payload(py, [None].into_iter()).is_err());
        owners[0].lock().shared_callback_owner = Some([0x93; 32]);
        assert!(
            root.batch_scoring_payload(py, owners.iter().map(Some))
                .is_err()
        );
        assert_eq!(text(&root.payload(py, None).unwrap(), "schema"), SCHEMA);
        let mut output = ReactiveCandidateBatchRunOutputCore {
            data: None,
            physical_work: Some(root),
            participant_work: None,
            candidate_ids: vec![0],
            candidate_error_codes: vec![0],
            batch_callback_count: 0,
            batch_callback_bar: Vec::new(),
            batch_callback_candidate_count: Vec::new(),
        };
        assert!(output.scoring_work_snapshot(py).is_err());
        output.participant_work = Some(Vec::new());
        assert!(output.scoring_work_snapshot(py).is_err());
        assert!(output.physical_work_snapshot(py).unwrap().is_some());
    });
}

#[test]
fn reducer_schema_marker_and_all_four_python_getters_are_exported() {
    Python::initialize();
    Python::attach(|py| {
        let module = PyModule::new(py, "_quantbt_native").unwrap();
        crate::_quantbt_native(&module).unwrap();
        assert_eq!(
            module
                .getattr("REACTIVE_REDUCER_WORK_SCHEMA_V1")
                .unwrap()
                .extract::<String>()
                .unwrap(),
            REDUCER_SCHEMA
        );
        assert_eq!(
            module
                .getattr("REACTIVE_PHYSICAL_WORK_SCHEMA_V1")
                .unwrap()
                .extract::<String>()
                .unwrap(),
            SCHEMA
        );
        for name in [
            "ReactiveNumericRunnerCore",
            "ReactiveNumericRunOutputV1",
            "ReactiveCandidateBatchRunnerCore",
            "ReactiveCandidateBatchRunOutputV1",
        ] {
            assert!(
                module
                    .getattr(name)
                    .unwrap()
                    .hasattr("scoring_work_snapshot")
                    .unwrap()
            );
        }
        let owner = Py::new(py, runner(py, true)).unwrap();
        assert!(
            owner
                .bind(py)
                .call_method0("scoring_work_snapshot")
                .unwrap()
                .is_none()
        );
        let output = Py::new(
            py,
            ReactiveNumericRunOutputCore::from_data(ReactiveRunData::default()),
        )
        .unwrap();
        assert!(
            output
                .bind(py)
                .call_method0("scoring_work_snapshot")
                .unwrap()
                .is_none()
        );
        let batch_owner = Py::new(py, batch(py, true)).unwrap();
        assert!(
            batch_owner
                .bind(py)
                .call_method0("scoring_work_snapshot")
                .unwrap()
                .is_none()
        );
        let batch_output = Py::new(
            py,
            ReactiveCandidateBatchRunOutputCore {
                data: None,
                physical_work: None,
                participant_work: None,
                candidate_ids: Vec::new(),
                candidate_error_codes: Vec::new(),
                batch_callback_count: 0,
                batch_callback_bar: Vec::new(),
                batch_callback_candidate_count: Vec::new(),
            },
        )
        .unwrap();
        assert!(
            batch_output
                .bind(py)
                .call_method0("scoring_work_snapshot")
                .unwrap()
                .is_none()
        );
    });
}
