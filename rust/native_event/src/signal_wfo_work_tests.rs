//! Authored FFI controls; execution requires a separate native-resource admission.

use super::*;
use pyo3::types::PyModule;
use quantbt_batch::target_wfo_work::{
    TargetWfoWorkIdentityV1, TargetWfoWorkOutcomeV1, TargetWfoWorkRowV1, TargetWfoWorkSnapshotV1,
};
use quantbt_domain::SymbolId;
use quantbt_domain::execution_work::{
    ExecutionWorkProbeV1, ExecutionWorkRouteV1, ExecutionWorkStatusV1,
};
use std::ffi::CString;

fn run_python<'py>(py: Python<'py>, scope: &Bound<'py, PyDict>, source: &str) {
    let source = CString::new(source).unwrap();
    py.run(source.as_c_str(), Some(scope), Some(scope)).unwrap();
}

fn module(py: Python<'_>) -> Bound<'_, PyModule> {
    let module = PyModule::new(py, "_quantbt_native_signal_work_test").unwrap();
    signal_wfo_work::register(&module).unwrap();
    target_wfo_work::register(&module).unwrap();
    module.add_class::<NativeWfoRuntimeCore>().unwrap();
    module.add_class::<NativeWfoMetricMatrixCore>().unwrap();
    module
        .add_class::<NativeWfoPreparedSignalBatchCore>()
        .unwrap();
    module
        .add_function(wrap_pyfunction!(capabilities, &module).unwrap())
        .unwrap();
    module
        .add_function(
            wrap_pyfunction!(financial_transport::q121_boundary_descriptor, &module).unwrap(),
        )
        .unwrap();
    module
}

fn runtime(budget: batch::RuntimeBudgetV1) -> NativeWfoRuntimeCore {
    let market = Arc::new(
        FullMarketData::new(
            vec![0, 1, 2, 3, 4],
            vec![100.0; 5],
            vec![103.0; 5],
            vec![99.0; 5],
            vec![100.0, 101.0, 102.0, 101.0, 100.0],
            vec![1.0; 5],
            vec![0.0; 5],
            vec![false; 5],
            1,
        )
        .unwrap(),
    );
    let program = Arc::new(
        strategy_ir::StrategyProgram::new(
            strategy_ir::STRATEGY_IR_VERSION,
            strategy_ir::StrategyKind::SignalTarget,
            SymbolId(0),
            strategy_ir::StrategyParameters {
                quantity: 1.0,
                threshold: 0.0,
                take_profit_pct: 0.0,
                stop_loss_pct: 0.0,
                dca_period: 1,
                max_levels: 1,
            },
            strategy_ir::ProgramLimits::default(),
        )
        .unwrap(),
    );
    let template = batch::BatchTemplate::new(
        market,
        program,
        Arc::from(vec![1.0]),
        Arc::from(vec![1.0]),
        Arc::from(vec![0.0]),
        10_000.0,
        0.005,
        0.0,
        false,
        2,
    )
    .unwrap();
    let folds = vec![
        batch::FoldPlan {
            fold_id: 10,
            warmup_start: 0,
            train_start: 0,
            train_end: 1,
            test_start: 1,
            test_end: 3,
        },
        batch::FoldPlan {
            fold_id: 20,
            warmup_start: 0,
            train_start: 0,
            train_end: 3,
            test_start: 3,
            test_end: 5,
        },
    ];
    let plan = batch::NativeWfoPlanV2::new(
        template,
        folds,
        batch::PreparedWfoIntentKindV2::StrategyIrSignal,
        batch::WfoOptimizerScheduleV1::FixedMatrix,
        budget,
    )
    .unwrap();
    NativeWfoRuntimeCore {
        inner: Arc::new(batch::NativeWfoRuntimeV2::new(Arc::new(plan)).unwrap()),
    }
}

const INPUTS: &str = r#"
import numpy as np
ids = np.array([303, 101, 202], dtype=np.uint64)
signals = np.array([[0, 1, -1, 0, 0], [0, 0, 0, 0, 0], [0, -1, -1, 0, 1]], dtype=np.float64)
cube = np.stack([signals, signals])
selected = np.array([303, 202], dtype=np.uint64)
shared = runtime.prepare_shared(ids, signals)
per_fold = runtime.prepare_per_fold(ids, cube)
cases = [
    ('score_shared', (ids, signals), False),
    ('score_per_fold', (ids, cube), False),
    ('score_prepared', (shared,), False),
    ('audit_shared', (ids, signals, selected, shared.intent_fingerprint), True),
    ('audit_per_fold', (ids, cube, selected, per_fold.intent_fingerprint), True),
    ('audit_prepared', (shared, selected, shared.intent_fingerprint), True),
]

def raises(kind, call, text=None):
    try:
        call()
    except kind as error:
        if text is not None:
            assert text in str(error), str(error)
        return error
    raise AssertionError('expected ' + kind.__name__)

def same_financial(left, right):
    left, right = left.as_dict(), right.as_dict()
    assert left.keys() == right.keys()
    assert 'actual_signal_work_v1' not in left and 'signal_actual_work' not in left
    assert 'actual_work_v1' not in left and 'target_actual_work' not in left
    for key in left:
        a, b = left[key], right[key]
        if isinstance(a, np.ndarray):
            assert a.dtype == b.dtype and a.shape == b.shape, key
            assert a.tobytes() == b.tobytes(), key
        else:
            assert a == b, key
"#;

fn with_runtime(source: &str) {
    Python::initialize();
    Python::attach(|py| {
        let scope = PyDict::new(py);
        scope.set_item("native", module(py)).unwrap();
        scope
            .set_item(
                "runtime",
                Py::new(py, runtime(batch::RuntimeBudgetV1::default())).unwrap(),
            )
            .unwrap();
        run_python(py, &scope, INPUTS);
        run_python(py, &scope, source);
    });
}

fn snapshot(route: ExecutionWorkRouteV1) -> Arc<TargetWfoWorkSnapshotV1> {
    let mut probe = ExecutionWorkProbeV1::new();
    let mut run = probe.begin(route, [0x31; 32]).unwrap();
    run.probe().record_account_start();
    run.probe().enter_scoring_bar(0);
    run.probe().complete_scoring_bar(0, true);
    run.finish(true);
    Arc::new(TargetWfoWorkSnapshotV1 {
        call_id: 41,
        call_status: "COMPLETE",
        identity: TargetWfoWorkIdentityV1 {
            runtime_id: 7,
            runtime_generation: 2,
            plan_fingerprint: [0x12; 32],
            intent_fingerprint: [0x23; 32],
            audit: false,
            route,
        },
        capture_complete: true,
        invalid_reason: None,
        rows: vec![TargetWfoWorkRowV1 {
            input_ordinal: 0,
            output_ordinal: Some(0),
            candidate_id: 303,
            fold_id: 10,
            scenario_id: 0,
            request_fingerprint: Some([0x31; 32]),
            received: true,
            outcome: Some(TargetWfoWorkOutcomeV1::NativeSuccess),
            native_work: Some(probe.snapshot()),
        }],
    })
}

#[test]
fn classes_marker_schema_frozen_output_and_financial_capabilities_are_separate() {
    Python::initialize();
    Python::attach(|py| {
        let scope = PyDict::new(py);
        scope.set_item("native", module(py)).unwrap();
        scope
            .set_item(
                "signal",
                Py::new(
                    py,
                    signal_wfo_work::NativeSignalWfoWorkSnapshotCore {
                        inner: snapshot(ExecutionWorkRouteV1::GenericExecution),
                    },
                )
                .unwrap(),
            )
            .unwrap();
        scope
            .set_item(
                "target",
                Py::new(
                    py,
                    target_wfo_work::NativeTargetWfoWorkSnapshotCore {
                        inner: snapshot(ExecutionWorkRouteV1::DirectTarget),
                    },
                )
                .unwrap(),
            )
            .unwrap();
        run_python(
            py,
            &scope,
            r#"
assert type(native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION) is int
assert native.SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION == 1
assert native.TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION == 1
assert native.capabilities()['native_wfo_signal_actual_work_v1'] is True
financial = native.q121_boundary_descriptor()['required_capabilities']
# Financial capabilities can grow independently of the WFO work schemas.
assert len(set(financial)) == len(financial)
assert financial[-2] == 'financial_outcome_audit_v1'
assert financial[-1] == 'financial_carry_trace_rows_v1'
assert 'order_account_close_all_v1' in financial
assert 'order_recorded_algorithms_v1' in financial
assert 'order_contingent_bracket_v1' in financial
assert 'financial_bar_controller_actual_work_v1' in financial
assert 'package_parent_control_v1' in financial
assert 'native_wfo_signal_actual_work_v1' not in financial
assert type(signal) is native.NativeSignalWfoWorkSnapshotV1
assert type(target) is native.NativeTargetWfoWorkSnapshotV1
for value in (signal, target):
    assert type(value).__module__ == '_quantbt_native'
    assert type(value.call_id) is int and value.call_id == 41
    try:
        value.call_id = 0
    except AttributeError:
        pass
    else:
        raise AssertionError('snapshot must be frozen')
original = signal.as_dict()
assert original['schema'] == 'quantbt.signal_wfo.actual_work_capture.v1'
assert original['route'] == 'GENERIC_EXECUTION'
assert original['rows'][0]['native_work']['scoring_unit'] == 'full_session_metric_calendar_steps_including_opening_v1'
assert target.as_dict()['schema'] == 'quantbt.target_wfo.actual_work_capture.v1'
assert target.as_dict()['route'] == 'DIRECT_TARGET'
assert target.as_dict()['rows'][0]['native_work']['scoring_unit'] == 'target_metric_calendar_steps_including_opening_v1'
assert original.keys() == target.as_dict().keys()
assert set(original) == {
    'schema', 'probe_schema', 'call_id', 'call_status', 'runtime_id',
    'runtime_generation', 'plan_fingerprint', 'intent_fingerprint', 'retention',
    'route', 'capture_complete', 'capture_status', 'invalid_reason',
    'expected_rows', 'received_rows', 'rows',
}
assert set(original['rows'][0]) == {
    'input_ordinal', 'output_ordinal', 'candidate_id', 'fold_id', 'scenario_id',
    'request_fingerprint', 'received', 'outcome', 'native_work',
}
original['rows'][0]['native_work']['account_starts'] = 999
original['rows'].append({})
assert len(signal.as_dict()['rows']) == 1
assert signal.as_dict()['rows'][0]['native_work']['account_starts'] == 1
for capacity in (0, 65537):
    try:
        native.NativeSignalWfoWorkCaptureV1(capacity)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid capture capacity accepted')
capsule = native.NativeSignalWfoWorkCaptureV1()
assert capsule.max_rows == 65536
assert type(capsule) is native.NativeSignalWfoWorkCaptureV1
try:
    capsule.snapshot()
except ValueError:
    pass
else:
    raise AssertionError('fresh capture cannot have a terminated snapshot')
"#,
        );
    });
}

#[test]
fn failed_and_unreceived_rows_preserve_partial_probe_attributes_without_inventing_work() {
    let mut work = (*snapshot(ExecutionWorkRouteV1::GenericExecution)).clone();
    work.call_status = "FAILED";
    work.capture_complete = false;
    let row = &mut work.rows[0];
    row.output_ordinal = None;
    row.outcome = Some(TargetWfoWorkOutcomeV1::NativeFailed);
    let probe = row.native_work.as_mut().unwrap();
    probe.status = ExecutionWorkStatusV1::Failed;
    probe.capture_complete = false;
    probe.entered_scoring_bars = Some(2);
    probe.last_entered_bar = Some(1);
    work.rows.push(TargetWfoWorkRowV1 {
        input_ordinal: 1,
        output_ordinal: None,
        candidate_id: 101,
        fold_id: 10,
        scenario_id: 0,
        request_fingerprint: None,
        received: false,
        outcome: None,
        native_work: None,
    });
    Python::initialize();
    Python::attach(|py| {
        let scope = PyDict::new(py);
        scope
            .set_item(
                "failed",
                Py::new(
                    py,
                    signal_wfo_work::NativeSignalWfoWorkSnapshotCore {
                        inner: Arc::new(work.clone()),
                    },
                )
                .unwrap(),
            )
            .unwrap();
        let probe = work.rows[0].native_work.as_mut().unwrap();
        probe.route = None;
        probe.scoring_unit = None;
        scope
            .set_item(
                "unknown_unit",
                Py::new(
                    py,
                    signal_wfo_work::NativeSignalWfoWorkSnapshotCore {
                        inner: Arc::new(work),
                    },
                )
                .unwrap(),
            )
            .unwrap();
        run_python(
            py,
            &scope,
            r#"
work = failed.as_dict()
assert work['call_status'] == 'FAILED' and work['capture_status'] == 'INCOMPLETE'
assert work['expected_rows'] == 2 and work['received_rows'] == 1
row, unknown = work['rows']
assert row['outcome'] == 'NATIVE_FAILED' and row['output_ordinal'] is None
probe = row['native_work']
assert probe['status'] == 'FAILED' and probe['capture_complete'] is False
assert probe['account_starts'] == 1
assert probe['entered_scoring_bars'] == 2 and probe['scored_bars'] == 1
assert probe['last_entered_bar'] == 1 and probe['last_completed_bar'] == 0
assert unknown['received'] is False
assert unknown['native_work'] is unknown['request_fingerprint'] is unknown['outcome'] is None
assert unknown_unit.as_dict()['rows'][0]['native_work']['scoring_unit'] is None
assert unknown_unit.as_dict()['rows'][0]['native_work']['route'] is None
"#,
        );
    });
}

#[test]
fn all_six_default_off_on_paths_preserve_financial_bits_and_typed_ownership() {
    Python::initialize();
    Python::attach(|py| {
        let scope = PyDict::new(py);
        scope.set_item("native", module(py)).unwrap();
        for name in ["runtime", "off_runtime", "on_runtime"] {
            scope
                .set_item(
                    name,
                    Py::new(py, runtime(batch::RuntimeBudgetV1::default())).unwrap(),
                )
                .unwrap();
        }
        run_python(py, &scope, INPUTS);
        run_python(
            py,
            &scope,
            r#"
assert shared.work_candidate_ids == [303, 101, 202]
assert per_fold.work_candidate_ids == [303, 101, 202]
exposed = shared.work_candidate_ids
exposed[0] = 999
assert shared.work_candidate_ids == [303, 101, 202]
assert type(on_runtime.work_runtime_id) is int and on_runtime.work_runtime_id > 0
assert type(on_runtime.generation) is int
assert len({runtime.work_runtime_id, off_runtime.work_runtime_id, on_runtime.work_runtime_id}) == 3
seen = set()
for method, args, audit in cases:
    default = getattr(runtime, method)(*args)
    off = getattr(off_runtime, method)(*args, work_capture=None)
    capsule = native.NativeSignalWfoWorkCaptureV1(6)
    on = getattr(on_runtime, method)(*args, work_capture=capsule)
    same_financial(default, off)
    same_financial(default, on)
    assert default.actual_signal_work_v1() is None
    assert off.actual_signal_work_v1() is None
    assert on.actual_work_v1() is None
    frozen = on.actual_signal_work_v1()
    assert type(frozen) is native.NativeSignalWfoWorkSnapshotV1
    work = frozen.as_dict()
    assert capsule.snapshot().as_dict() == work
    assert frozen.call_id == work['call_id'] and frozen.call_id not in seen
    seen.add(frozen.call_id)
    assert work['runtime_id'] == on_runtime.work_runtime_id
    assert work['runtime_generation'] == on_runtime.generation
    assert work['plan_fingerprint'] == on.plan_fingerprint
    assert work['intent_fingerprint'] == on.intent_fingerprint
    assert work['retention'] == ('audit' if audit else 'score')
    assert work['capture_complete'] is True and work['capture_status'] == 'COMPLETE'
    expected_ids = [303, 202] if audit else [303, 101, 202]
    assert [(r['candidate_id'], r['fold_id']) for r in work['rows']] == [
        (candidate, fold) for fold in (10, 20) for candidate in expected_ids
    ]
    assert work['received_rows'] == work['expected_rows'] == len(expected_ids) * 2
    for ordinal, row in enumerate(work['rows']):
        assert row['input_ordinal'] == ordinal and row['received'] is True
        out = row['output_ordinal']
        assert int(on.candidate_id[out]) == row['candidate_id']
        assert int(on.fold_id[out]) == row['fold_id']
        probe = row['native_work']
        assert probe['request_fingerprint'] == row['request_fingerprint'] == on.request_fingerprint[out]
        assert probe['route'] == work['route'] == 'GENERIC_EXECUTION'
        assert probe['scoring_unit'] == 'full_session_metric_calendar_steps_including_opening_v1'
        assert probe['account_starts'] == probe['opening_baseline_observations'] == 1
        assert probe['capture_complete'] is True and row['outcome'] == 'NATIVE_SUCCESS'
retained = frozen.as_dict()
generation, owner = on_runtime.generation, on_runtime.work_runtime_id
on_runtime.reset()
assert on_runtime.generation == generation + 1
assert on_runtime.work_runtime_id == owner
on_runtime.close()
assert frozen.as_dict() == retained and capsule.snapshot().as_dict() == retained
"#,
        );
    });
}

#[test]
fn wrong_or_used_capsules_and_positional_capture_fail_without_dispatch_mutation() {
    with_runtime(
        r#"
before = runtime.diagnostics()
for method, args, audit in cases:
    for wrong in (native.NativeTargetWfoWorkCaptureV1(), object()):
        raises(TypeError, lambda: getattr(runtime, method)(*args, work_capture=wrong))
        assert runtime.diagnostics() == before
    extra = () if method.endswith('prepared') else (None,)
    raises(TypeError, lambda: getattr(runtime, method)(*(args + extra + (native.NativeSignalWfoWorkCaptureV1(),))))
    assert runtime.diagnostics() == before
capsule = native.NativeSignalWfoWorkCaptureV1(6)
runtime.score_prepared(shared, work_capture=capsule)
frozen = capsule.snapshot().as_dict()
before = runtime.diagnostics()
for method, args, audit in cases:
    raises(ValueError, lambda: getattr(runtime, method)(*args, work_capture=capsule), 'fresh capture')
    assert runtime.diagnostics() == before
    assert capsule.snapshot().as_dict() == frozen
    raises(TypeError, lambda: getattr(runtime, method)(*args, work_capture=capsule.snapshot()))
    assert runtime.diagnostics() == before
"#,
    );
}

#[test]
fn malformed_sources_and_identity_failures_leave_capture_and_runtime_unmutated() {
    with_runtime(
        r#"
capsule = native.NativeSignalWfoWorkCaptureV1(6)
before = runtime.diagnostics()
invalid = [
    lambda: runtime.score_shared(ids, signals[:, :4].copy(), work_capture=capsule),
    lambda: runtime.score_per_fold(ids, cube[:1].copy(), work_capture=capsule),
    lambda: runtime.score_shared(ids, signals, np.ones((3, 3)), work_capture=capsule),
    lambda: runtime.score_shared(ids, np.full((3, 5), np.nan), work_capture=capsule),
    lambda: runtime.score_shared(np.array([303, 303, 202], dtype=np.uint64), signals, work_capture=capsule),
    lambda: runtime.audit_prepared(shared, selected, 'not-a-fingerprint', work_capture=capsule),
    lambda: runtime.audit_prepared(shared, selected, '00' * 32, work_capture=capsule),
    lambda: runtime.audit_prepared(shared, np.array([999], dtype=np.uint64), shared.intent_fingerprint, work_capture=capsule),
    lambda: runtime.score_prepared(shared, work_capture=native.NativeSignalWfoWorkCaptureV1(1)),
]
for call in invalid:
    raises(ValueError, call)
    assert runtime.diagnostics() == before
    raises(ValueError, capsule.snapshot)
raises(TypeError, lambda: runtime.score_prepared(object(), work_capture=capsule))
assert runtime.diagnostics() == before
runtime.score_prepared(shared, work_capture=capsule)
assert capsule.snapshot().as_dict()['capture_complete'] is True
"#,
    );
}

#[test]
fn failed_construction_preserves_original_errors_and_snapshot_before_adaptation() {
    with_runtime(
        r#"
parameters = np.array([[-1., 0, 0, 0]] * 3)
failed_source = runtime.prepare_shared(ids, signals, parameters)
capsule = native.NativeSignalWfoWorkCaptureV1(6)
output = runtime.score_prepared(failed_source, work_capture=capsule)
work = output.actual_signal_work_v1().as_dict()
assert output.errors and all('quantity > 0' in error for error in output.errors)
assert work['capture_complete'] is True
assert all(row['outcome'] == 'CONSTRUCTION_FAILED' for row in work['rows'])
assert all(row['native_work'] is None and row['request_fingerprint'] is None for row in work['rows'])
before = runtime.diagnostics()
original = output.errors
marker = RuntimeError('original public adaptation failure')
try:
    raise marker
except RuntimeError as error:
    assert error is marker
assert output.errors == original and capsule.snapshot().as_dict() == work
assert runtime.diagnostics() == before
assert type(output.audit) is bool and type(output.errors_dropped) is int
assert output.status.dtype == np.dtype('uint16')
assert output.error_slot.dtype == np.dtype('uint32')
"#,
    );
}

#[test]
fn queued_cancel_and_preexecution_budget_export_nonexecution_without_fake_probes() {
    Python::initialize();
    Python::attach(|py| {
        let scope = PyDict::new(py);
        scope.set_item("native", module(py)).unwrap();
        scope
            .set_item(
                "runtime",
                Py::new(py, runtime(batch::RuntimeBudgetV1::default())).unwrap(),
            )
            .unwrap();
        scope
            .set_item(
                "budget_runtime",
                Py::new(
                    py,
                    runtime(batch::RuntimeBudgetV1 {
                        max_commands: Some(0),
                        ..batch::RuntimeBudgetV1::default()
                    }),
                )
                .unwrap(),
            )
            .unwrap();
        run_python(py, &scope, INPUTS);
        run_python(
            py,
            &scope,
            r#"
runtime.cancel()
capsule = native.NativeSignalWfoWorkCaptureV1(6)
output = runtime.score_prepared(shared, work_capture=capsule)
work = output.actual_signal_work_v1().as_dict()
assert work['capture_complete'] is True
assert all(row['outcome'] == 'QUEUED_CANCELED' for row in work['rows'])
assert all(row['native_work'] is None and row['request_fingerprint'] is None for row in work['rows'])
runtime.clear_cancellation()
capsule = native.NativeSignalWfoWorkCaptureV1(6)
output = budget_runtime.score_prepared(shared, work_capture=capsule)
work = output.actual_signal_work_v1().as_dict()
assert work['capture_complete'] is True
budget_rows = [row for row in work['rows'] if row['outcome'] == 'BUDGET_EXCEEDED']
assert budget_rows
assert all(row['native_work'] is None and row['request_fingerprint'] is None for row in budget_rows)
assert capsule.snapshot().as_dict() == work
"#,
        );
    });
}

// Q121 snapshot owned-extraction compatibility witnesses.
#[test]
fn snapshot_clone_compatibility_signal_preserves_shared_arc_and_final_release() {
    use signal_wfo_work::NativeSignalWfoWorkSnapshotCore as Signal;
    use target_wfo_work::NativeTargetWfoWorkSnapshotCore as Target;
    Python::initialize();
    Python::attach(|py| {
        let payload = snapshot(ExecutionWorkRouteV1::GenericExecution);
        let weak = Arc::downgrade(&payload);
        let object = Py::new(
            py,
            Signal {
                inner: Arc::clone(&payload),
            },
        )
        .unwrap();
        let bound = object.bind(py);
        assert_eq!(Arc::strong_count(&payload), 2);
        let borrowed = bound.extract::<PyRef<'_, Signal>>().unwrap();
        let guarded = bound.extract::<PyClassGuard<'_, Signal>>().unwrap();
        assert!(Arc::ptr_eq(&payload, &borrowed.inner));
        assert!(Arc::ptr_eq(&payload, &guarded.inner));
        assert_eq!(Arc::strong_count(&payload), 2);
        let owned = bound.extract::<Signal>().unwrap();
        assert!(Arc::ptr_eq(&payload, &owned.inner));
        assert_eq!(Arc::strong_count(&payload), 3);
        assert_eq!(owned.inner.as_ref(), payload.as_ref());
        let same_python = bound.extract::<Py<Signal>>().unwrap();
        assert!(same_python.bind(py).is(bound));
        assert_eq!(Arc::strong_count(&payload), 3);
        drop(same_python);
        let other = Py::new(
            py,
            Target {
                inner: Arc::clone(&payload),
            },
        )
        .unwrap();
        assert!(
            other
                .bind(py)
                .extract::<Signal>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            other
                .bind(py)
                .extract::<PyRef<'_, Signal>>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            PyDict::new(py)
                .extract::<Signal>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            PyDict::new(py)
                .extract::<PyClassGuard<'_, Signal>>()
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
        projection.set_item("call_id", 999).unwrap();
        projection.set_item("rows", Vec::<u64>::new()).unwrap();
        assert_eq!(
            bound.getattr("call_id").unwrap().extract::<u64>().unwrap(),
            41
        );
        assert!(bound.setattr("call_id", 999).is_err());
        assert_eq!(owned.inner.rows.len(), 1);
        drop(other);
        drop(guarded);
        drop(borrowed);
        drop(payload);
        drop(object);
        assert_eq!(Arc::strong_count(&owned.inner), 1);
        assert_eq!(owned.inner.rows[0].candidate_id, 303);
        assert!(weak.upgrade().is_some());
        drop(owned);
        assert!(weak.upgrade().is_none());
        assert_eq!(
            projection
                .get_item("call_id")
                .unwrap()
                .unwrap()
                .extract::<u64>()
                .unwrap(),
            999
        );
    });
}

#[test]
fn snapshot_clone_compatibility_target_preserves_shared_arc_and_final_release() {
    use signal_wfo_work::NativeSignalWfoWorkSnapshotCore as Signal;
    use target_wfo_work::NativeTargetWfoWorkSnapshotCore as Target;
    Python::initialize();
    Python::attach(|py| {
        let payload = snapshot(ExecutionWorkRouteV1::DirectTarget);
        let weak = Arc::downgrade(&payload);
        let object = Py::new(
            py,
            Target {
                inner: Arc::clone(&payload),
            },
        )
        .unwrap();
        let bound = object.bind(py);
        let borrowed = bound.extract::<PyRef<'_, Target>>().unwrap();
        let guarded = bound.extract::<PyClassGuard<'_, Target>>().unwrap();
        assert!(Arc::ptr_eq(&payload, &borrowed.inner));
        assert!(Arc::ptr_eq(&payload, &guarded.inner));
        assert_eq!(Arc::strong_count(&payload), 2);
        let owned = bound.extract::<Target>().unwrap();
        assert!(Arc::ptr_eq(&payload, &owned.inner));
        assert_eq!(Arc::strong_count(&payload), 3);
        assert_eq!(owned.inner.as_ref(), payload.as_ref());
        let same_python = bound.extract::<Py<Target>>().unwrap();
        assert!(same_python.bind(py).is(bound));
        assert_eq!(Arc::strong_count(&payload), 3);
        drop(same_python);
        let other = Py::new(
            py,
            Signal {
                inner: Arc::clone(&payload),
            },
        )
        .unwrap();
        assert!(
            other
                .bind(py)
                .extract::<Target>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            other
                .bind(py)
                .extract::<PyClassGuard<'_, Target>>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            PyDict::new(py)
                .extract::<Target>()
                .map_err(PyErr::from)
                .err()
                .unwrap()
                .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
        );
        assert!(
            PyDict::new(py)
                .extract::<PyRef<'_, Target>>()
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
        projection.set_item("call_status", "INVENTED").unwrap();
        projection.set_item("rows", Vec::<u64>::new()).unwrap();
        assert_eq!(
            bound.getattr("call_id").unwrap().extract::<u64>().unwrap(),
            41
        );
        assert!(bound.setattr("call_id", 999).is_err());
        assert_eq!(owned.inner.rows.len(), 1);
        drop(other);
        drop(guarded);
        drop(borrowed);
        drop(payload);
        drop(object);
        assert_eq!(Arc::strong_count(&owned.inner), 1);
        assert_eq!(owned.inner.call_status, "COMPLETE");
        assert!(weak.upgrade().is_some());
        drop(owned);
        assert!(weak.upgrade().is_none());
        assert_eq!(
            projection
                .get_item("call_status")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "INVENTED"
        );
    });
}
