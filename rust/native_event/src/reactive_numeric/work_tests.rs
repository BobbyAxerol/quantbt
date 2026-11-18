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
        for candidate in &value.candidates {
            let work = candidate.core.physical_work_snapshot(py).unwrap().unwrap();
            assert_eq!(text(&work, "status"), "FAILED");
            assert_eq!(uint(&work, "metric_observations_completed"), Some(2));
            assert_eq!(uint(&inner(&work), "committed_steps"), Some(2));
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
            on.begin_physical_work_capture(&"61".repeat(32)).unwrap();
            let initial = on.physical_work_snapshot(py).unwrap().unwrap();
            assert_eq!(uint(&inner(&initial), "account_starts"), Some(0));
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
            assert!(
                b.borrow_mut(py)
                    .consume(py)
                    .unwrap()
                    .bind(py)
                    .get_item("physical_work")
                    .unwrap()
                    .is_some()
            );
            on.reset(py).unwrap();
            assert!(on.physical_work_snapshot(py).unwrap().is_none());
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
        value.reset(py).unwrap();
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
        value
            .start_physical_work(&"66".repeat(32), &["67".repeat(32), "68".repeat(32)])
            .unwrap();
        let output = value.run(py, model(py, BATCH), "held_for_session").unwrap();
        let work = value.physical_work_snapshot(py).unwrap().unwrap();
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
        output.borrow_mut(py).consume(py).unwrap();
        value.reset(py).unwrap();
        assert!(value.physical_work_snapshot(py).unwrap().is_none());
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
    let receipt = retained.score_receipt().unwrap();
    assert_eq!((receipt.entered_marks, receipt.completed_marks), (2, 1));
    assert!(!receipt.finalized);
    assert_eq!(receipt.selected_population, None);
}

#[test]
fn callback_only_and_scoring_disabled_owners_do_not_gain_score_receipts() {
    let receipt = Some(crate::reactive_score::work::ReducerWorkReceiptV1::default());
    for owner in [
        ReactiveWorkV1::single([4; 32], false),
        ReactiveWorkV1::batch([5; 32]),
    ] {
        owner.record_score_receipt(receipt);
        assert!(owner.score_receipt().is_none());
    }
}
