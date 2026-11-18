use super::*;
use crate::{NativeExecutionRunnerCore, native_request_output_payload};
use pyo3::exceptions::{PyRuntimeError, PyTypeError, PyValueError};
use pyo3::types::{PyBytes, PyDict, PyList, PyModule};
use quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE;
use quantbt_domain::ids::{ExternalOrderId, SymbolId};
use quantbt_domain::{
    ActivationPolicy, CommandAction, CommandTapeV5, OrderCommandV5, OrderType, Side, TimeInForce,
};
use quantbt_engine::FullMarketData;
use quantbt_execution::{
    AccountModelV1, ExecutionContractV1, InstrumentTableV1, NativeExecutionRequestV1,
    NativeOutputProfileV1, WorkloadPayloadV1,
};
use std::any::Any;
use std::cell::RefCell;
use std::ffi::CString;
use std::sync::Arc;

enum NativeResultFault {
    Error(String),
    Panic(Box<dyn Any + Send>),
}

thread_local! {
    static NATIVE_RESULT_FAULT: RefCell<Option<NativeResultFault>> = const { RefCell::new(None) };
}

struct NativeResultFaultGuard;

impl NativeResultFaultGuard {
    fn arm(fault: NativeResultFault) -> Self {
        let ready = NATIVE_RESULT_FAULT.with(|slot| slot.borrow().is_none());
        assert!(ready, "stale TEST-ONLY synthetic native-result fault");
        NATIVE_RESULT_FAULT.with(|slot| *slot.borrow_mut() = Some(fault));
        Self
    }

    fn assert_consumed(&self) {
        let ready = NATIVE_RESULT_FAULT.with(|slot| slot.borrow().is_none());
        assert!(
            ready,
            "TEST-ONLY synthetic native-result fault was not consumed"
        );
    }
}

impl Drop for NativeResultFaultGuard {
    fn drop(&mut self) {
        let pending = NATIVE_RESULT_FAULT.with(|slot| slot.borrow_mut().take());
        drop(pending);
    }
}

pub(super) fn inject_native_result(
    result: NativeExecutionResultV1,
) -> Result<NativeExecutionResultV1, String> {
    // Release the TLS borrow before returning an error or resuming the exact box.
    let fault = NATIVE_RESULT_FAULT.with(|slot| slot.borrow_mut().take());
    match fault {
        None => Ok(result),
        Some(NativeResultFault::Error(error)) => Err(error),
        Some(NativeResultFault::Panic(payload)) => panic::resume_unwind(payload),
    }
}

fn command(side: Side, index: u32) -> OrderCommandV5 {
    OrderCommandV5 {
        action: CommandAction::Place,
        symbol: Some(SymbolId(0)),
        side: Some(side),
        order_type: Some(OrderType::Market),
        tif: Some(TimeInForce::Gtc),
        reduce_only: index == 1,
        external_id: ExternalOrderId(101 + i64::from(index)),
        target_id: ExternalOrderId(-1),
        parent_id: ExternalOrderId(-1),
        group_id: -1,
        oco_id: -1,
        activation: Some(ActivationPolicy::Immediate),
        command_index: index,
        qty: 1.0,
        limit_price: 0.0,
        stop_price: 0.0,
        expire_bar: None,
    }
}

fn owner(profile: NativeOutputProfileV1) -> NativeExecutionRunnerCore {
    let market = Arc::new(
        FullMarketData::new(
            vec![0, 1, 2, 3, 4],
            vec![100.0; 5],
            vec![100.0; 5],
            vec![100.0; 5],
            vec![100.0; 5],
            vec![1_000.0; 5],
            vec![0.0; 5],
            vec![false; 5],
            1,
        )
        .unwrap(),
    );
    let tape = CommandTapeV5::new(
        vec![0, 0, 1, 1, 2, 2],
        vec![command(Side::Buy, 0), command(Side::Sell, 1)],
    )
    .unwrap();
    let request = NativeExecutionRequestV1::new(
        market,
        InstrumentTableV1::sequential(vec![1.0], vec![5.0], vec![1.0 / 128.0]).unwrap(),
        AccountModelV1::new(1_000.0, 0.005, 0.0, false).unwrap(),
        ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE).unwrap(),
        profile,
        WorkloadPayloadV1::CommandTape(tape),
    )
    .unwrap();
    let runner = request.new_runner().unwrap();
    NativeExecutionRunnerCore {
        request,
        runner: Some(runner),
        boundary_calls: 0,
        full_rebuilds: 0,
        closed: false,
    }
}

fn capsule(py: Python<'_>) -> Py<NativeActualWorkCaptureCore> {
    Py::new(py, NativeActualWorkCaptureCore::new(1).unwrap()).unwrap()
}

fn snapshot<'py>(py: Python<'py>, value: &Py<NativeActualWorkCaptureCore>) -> Bound<'py, PyDict> {
    value.borrow(py).snapshot().unwrap().as_dict(py).unwrap()
}

fn row<'py>(snapshot: &Bound<'py, PyDict>) -> Bound<'py, PyDict> {
    snapshot
        .get_item("rows")
        .unwrap()
        .unwrap()
        .cast_into::<PyList>()
        .unwrap()
        .get_item(0)
        .unwrap()
        .cast_into::<PyDict>()
        .unwrap()
}

fn integer(value: &Bound<'_, PyDict>, key: &str) -> u64 {
    value
        .get_item(key)
        .unwrap()
        .unwrap()
        .extract::<u64>()
        .unwrap()
}

fn money(value: &Bound<'_, PyDict>) {
    for (key, expected) in [
        ("final_equity", 998.4375),
        ("total_fee", 1.5625),
        ("total_turnover", 200.0),
        ("total_funding", 0.0),
    ] {
        assert_eq!(
            value
                .get_item(key)
                .unwrap()
                .unwrap()
                .extract::<f64>()
                .unwrap(),
            expected
        );
    }
    assert_eq!(integer(value, "fill_count"), 2);
    assert_eq!(
        value
            .get_item("final_positions")
            .unwrap()
            .unwrap()
            .extract::<Vec<f64>>()
            .unwrap(),
        vec![0.0]
    );
}

fn complete_work(py: Python<'_>, value: &Py<NativeActualWorkCaptureCore>, fingerprint: &str) {
    let snapshot = snapshot(py, value);
    assert_eq!(
        snapshot
            .get_item("call_status")
            .unwrap()
            .unwrap()
            .extract::<String>()
            .unwrap(),
        "COMPLETE"
    );
    let row = row(&snapshot);
    assert_eq!(
        row.get_item("request_fingerprint")
            .unwrap()
            .unwrap()
            .extract::<String>()
            .unwrap(),
        fingerprint
    );
    for (key, expected) in [
        ("account_starts", 1),
        ("opening_baseline_observations", 1),
        ("entered_scoring_bars", 5),
        ("scored_bars", 5),
        ("commands", 2),
        ("fills", 2),
        ("last_entered_bar", 4),
        ("last_completed_bar", 4),
        ("output_ordinal", 0),
    ] {
        assert_eq!(integer(&row, key), expected, "{key}");
    }
    assert_eq!(
        row.get_item("scoring_unit")
            .unwrap()
            .unwrap()
            .extract::<String>()
            .unwrap(),
        "full_session_metric_calendar_steps_including_opening_v1"
    );
}

fn synthetic_native_return_work(
    py: Python<'_>,
    value: &Py<NativeActualWorkCaptureCore>,
    fingerprint: &str,
    call_status: &str,
    outcome: &str,
) {
    let snapshot = snapshot(py, value);
    for (key, expected) in [("call_status", call_status), ("capture_status", "COMPLETE")] {
        assert_eq!(
            snapshot
                .get_item(key)
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            expected,
            "{key}"
        );
    }
    assert_eq!(integer(&snapshot, "received_rows"), 1);
    assert!(
        snapshot
            .get_item("capture_complete")
            .unwrap()
            .unwrap()
            .extract::<bool>()
            .unwrap()
    );
    let observed = row(&snapshot);
    // The executor succeeded before injection; this is not a real market failure.
    for (key, expected) in [
        ("request_fingerprint", fingerprint),
        ("outcome", outcome),
        ("native_status", "COMPLETE"),
        ("capture_status", "COMPLETE"),
        (
            "scoring_unit",
            "full_session_metric_calendar_steps_including_opening_v1",
        ),
    ] {
        assert_eq!(
            observed
                .get_item(key)
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            expected,
            "{key}"
        );
    }
    for (key, expected) in [
        ("input_ordinal", 0),
        ("account_starts", 1),
        ("opening_baseline_observations", 1),
        ("entered_scoring_bars", 5),
        ("scored_bars", 5),
        ("commands", 2),
        ("fills", 2),
        ("last_entered_bar", 4),
        ("last_completed_bar", 4),
    ] {
        assert_eq!(integer(&observed, key), expected, "{key}");
    }
    for key in [
        "received",
        "native_capture_complete",
        "progress_valid",
        "capture_complete",
    ] {
        assert!(
            observed
                .get_item(key)
                .unwrap()
                .unwrap()
                .extract::<bool>()
                .unwrap(),
            "{key}"
        );
    }
    for key in ["output_ordinal", "unavailable_reason"] {
        assert!(observed.get_item(key).unwrap().unwrap().is_none(), "{key}");
    }
}

fn freeze<'py>(py: Python<'py>, value: Bound<'py, PyDict>) -> Bound<'py, PyAny> {
    let code = CString::new("import numpy as np, struct\ndef freeze(v):\n if isinstance(v,np.ndarray): return ('array',v.dtype.str,v.shape,v.tobytes())\n if isinstance(v,float): return ('float',struct.pack('>d',v))\n if isinstance(v,(tuple,list)): return (type(v).__name__,tuple(map(freeze,v)))\n if isinstance(v,dict): return tuple((k,freeze(v[k])) for k in sorted(v))\n return (type(v).__name__,v)\n").unwrap();
    PyModule::from_code(py, &code, c"runner_work_test.py", c"runner_work_test")
        .unwrap()
        .getattr("freeze")
        .unwrap()
        .call1((value,))
        .unwrap()
}

#[test]
fn reusable_runner_default_and_capture_preserve_every_dictionary_field_and_bit() {
    Python::initialize();
    Python::attach(|py| {
        for profile in [NativeOutputProfileV1::Score, NativeOutputProfileV1::Audit] {
            let mut off = owner(profile);
            let mut on = owner(profile);
            let cap = capsule(py);
            let left = off.execute(py, None).unwrap();
            let right = on.execute(py, Some(cap.borrow(py))).unwrap();
            money(left.bind(py));
            money(right.bind(py));
            assert!(
                freeze(py, left.into_bound(py))
                    .eq(freeze(py, right.into_bound(py)))
                    .unwrap()
            );
            assert_eq!((off.boundary_calls, on.boundary_calls), (1, 1));
            complete_work(py, &cap, &on.fingerprint());
        }
    });
}

#[test]
fn reusable_runner_repeated_capture_has_fresh_probe_and_preserves_old_snapshot() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Audit);
        let first = capsule(py);
        let output = runner.execute(py, Some(first.borrow(py))).unwrap();
        let frozen_output = freeze(py, output.bind(py).clone());
        let frozen_work = snapshot(py, &first);
        runner.reset("account_and_orders", 0).unwrap();
        let second = capsule(py);
        money(
            runner
                .execute(py, Some(second.borrow(py)))
                .unwrap()
                .bind(py),
        );
        complete_work(py, &first, &runner.fingerprint());
        complete_work(py, &second, &runner.fingerprint());
        assert_ne!(
            integer(&frozen_work, "call_id"),
            integer(&snapshot(py, &second), "call_id")
        );
        assert!(frozen_work.eq(snapshot(py, &first)).unwrap());
        assert!(frozen_output.eq(freeze(py, output.into_bound(py))).unwrap());
        assert_eq!(runner.boundary_calls, 2);
        assert_eq!(runner.runner.as_ref().unwrap().explicit_reset_count(), 1);
    });
}

#[test]
fn reused_capsule_rejects_without_losing_runner_or_changing_execution_frontier() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        let cap = capsule(py);
        runner.execute(py, Some(cap.borrow(py))).unwrap();
        let before = runner.diagnostics(py).unwrap();
        let frozen = snapshot(py, &cap);
        let error = runner.execute(py, Some(cap.borrow(py))).unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert!(
            before
                .bind(py)
                .eq(runner.diagnostics(py).unwrap().bind(py))
                .unwrap()
        );
        assert!(frozen.eq(snapshot(py, &cap)).unwrap());
        let fresh = capsule(py);
        money(runner.execute(py, Some(fresh.borrow(py))).unwrap().bind(py));
        assert_eq!(runner.boundary_calls, 2);
    });
}

#[test]
fn closed_runner_rejects_before_capsule_activation_and_preserves_runtime_error() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        runner.close();
        let cap = capsule(py);
        for captured in [false, true] {
            let error = runner
                .execute(py, captured.then(|| cap.borrow(py)))
                .unwrap_err();
            assert!(error.is_instance_of::<PyRuntimeError>(py));
            assert!(
                error
                    .to_string()
                    .contains("native execution runner is closed")
            );
            assert_eq!(runner.boundary_calls, 0);
            assert!(cap.borrow(py).snapshot().is_err());
        }
    });
}

#[test]
fn adapter_failure_keeps_original_error_complete_native_prefix_and_recovery_owner() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        let cap = capsule(py);
        let original = PyTypeError::new_err("declared runner adaptation failure");
        let identity = original.value(py).as_ptr();
        let result: PyResult<()> = execute(&mut runner, py, Some(&cap.borrow(py)), |_value| {
            Err(original)
        });
        let error = result.unwrap_err();
        assert_eq!(error.value(py).as_ptr(), identity);
        let snapshot = snapshot(py, &cap);
        let observed = row(&snapshot);
        assert_eq!(integer(&observed, "account_starts"), 1);
        assert_eq!(integer(&observed, "scored_bars"), 5);
        assert_eq!(integer(&observed, "fills"), 2);
        assert!(
            observed
                .get_item("output_ordinal")
                .unwrap()
                .unwrap()
                .is_none()
        );
        assert_eq!(
            snapshot
                .get_item("call_status")
                .unwrap()
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "FAILED"
        );
        assert_eq!(runner.boundary_calls, 1);
        assert!(runner.runner.is_some());
        runner.reset("scenario_state", 0).unwrap();
        let next = capsule(py);
        money(runner.execute(py, Some(next.borrow(py))).unwrap().bind(py));
        assert_eq!(runner.boundary_calls, 2);
    });
}

#[test]
fn captured_typed_arrays_and_work_survive_buffer_release_rebuild_and_close() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Audit);
        let cap = capsule(py);
        let output = runner.execute_typed(py, Some(cap.borrow(py))).unwrap();
        let bytes = |name: &str| {
            output
                .bind(py)
                .getattr(name)
                .unwrap()
                .call_method0("tobytes")
                .unwrap()
                .cast::<PyBytes>()
                .unwrap()
                .as_bytes()
                .to_vec()
        };
        let fields = ["equity", "positions", "fees", "fill_bar", "fill_qty"];
        let before: Vec<_> = fields.iter().map(|name| bytes(*name)).collect();
        let work = snapshot(py, &cap);
        runner.reset("result_buffers", 0).unwrap();
        runner.reset("full_rebuild", 0).unwrap();
        runner.close();
        for (name, expected) in fields.iter().zip(before) {
            assert_eq!(bytes(*name), expected);
        }
        assert!(work.eq(snapshot(py, &cap)).unwrap());
        assert!(runner.closed());
        assert_eq!(runner.boundary_calls, 1);
    });
}

#[test]
fn captured_boundary_overflow_retains_financial_prefix_and_original_error_class() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        runner.boundary_calls = u64::MAX;
        let cap = capsule(py);
        let error = runner.execute(py, Some(cap.borrow(py))).unwrap_err();
        assert!(error.is_instance_of::<PyRuntimeError>(py));
        assert!(error.to_string().contains("boundary call overflow"));
        let observed = row(&snapshot(py, &cap));
        assert_eq!(integer(&observed, "account_starts"), 1);
        assert_eq!(integer(&observed, "commands"), 2);
        assert_eq!(integer(&observed, "fills"), 2);
        assert_eq!(runner.boundary_calls, u64::MAX);
        assert_eq!(runner.runner.as_ref().unwrap().run_count(), 1);
    });
}

#[test]
fn absent_capture_keeps_original_dictionary_adapter_and_immutable_fingerprint() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        let fingerprint = runner.fingerprint();
        let mut reference = owner(NativeOutputProfileV1::Score);
        let expected =
            native_request_output_payload(py, reference.execute_result(py).unwrap()).unwrap();
        let actual = runner.execute(py, None).unwrap();
        assert!(
            freeze(py, expected.into_bound(py))
                .eq(freeze(py, actual.into_bound(py)))
                .unwrap()
        );
        runner.close();
        assert_eq!(runner.fingerprint(), fingerprint);
    });
}

#[test]
fn adapter_panic_preserves_original_payload_and_committed_runner_owner() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        let cap = capsule(py);
        let token = Arc::new(71_u64);
        let original = token.clone();
        let failure = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let _: PyResult<()> = execute(&mut runner, py, Some(&cap.borrow(py)), |_value| {
                std::panic::panic_any(original)
            });
        }))
        .unwrap_err();
        assert!(Arc::ptr_eq(
            failure.downcast_ref::<Arc<u64>>().unwrap(),
            &token
        ));
        assert!(runner.runner.is_some());
        assert_eq!(runner.boundary_calls, 1);
        assert_eq!(runner.runner.as_ref().unwrap().run_count(), 1);
        let observed = row(&snapshot(py, &cap));
        assert_eq!(integer(&observed, "account_starts"), 1);
        assert_eq!(integer(&observed, "scored_bars"), 5);
        assert_eq!(integer(&observed, "fills"), 2);
        assert!(
            observed
                .get_item("output_ordinal")
                .unwrap()
                .unwrap()
                .is_none()
        );
    });
}

#[test]
fn synthetic_native_return_error_preserves_exact_error_probe_boundary_and_owner() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        let cap = capsule(py);
        assert!(cap.borrow(py).snapshot().is_err());
        let original = "TEST-ONLY synthetic native-result error after successful execution";
        let injection = NativeResultFaultGuard::arm(NativeResultFault::Error(original.to_owned()));
        let mut adaptations = 0;
        let result: PyResult<()> = execute(&mut runner, py, Some(&cap.borrow(py)), |_| {
            adaptations += 1;
            Ok(())
        });
        let error = result.unwrap_err();
        injection.assert_consumed();
        assert!(
            error
                .value(py)
                .get_type()
                .is(&py.get_type::<PyValueError>())
        );
        assert_eq!(error.value(py).str().unwrap().to_str().unwrap(), original);
        assert_eq!(adaptations, 0);
        assert_eq!(runner.boundary_calls, 1);
        assert_eq!(runner.full_rebuilds, 0);
        assert!(!runner.closed());
        assert_eq!(runner.runner.as_ref().unwrap().run_count(), 1);
        assert_eq!(runner.runner.as_ref().unwrap().explicit_reset_count(), 0);
        synthetic_native_return_work(py, &cap, &runner.fingerprint(), "FAILED", "NATIVE_ERROR");

        let frozen = snapshot(py, &cap);
        let before = runner.diagnostics(py).unwrap();
        let stale: PyResult<()> = execute(&mut runner, py, Some(&cap.borrow(py)), |_| {
            adaptations += 1;
            Ok(())
        });
        assert!(stale.unwrap_err().is_instance_of::<PyValueError>(py));
        assert_eq!(adaptations, 0);
        assert!(
            before
                .bind(py)
                .eq(runner.diagnostics(py).unwrap().bind(py))
                .unwrap()
        );
        assert!(frozen.eq(snapshot(py, &cap)).unwrap());

        runner.reset("scenario_state", 0).unwrap();
        let next = capsule(py);
        assert!(next.borrow(py).snapshot().is_err());
        money(runner.execute(py, Some(next.borrow(py))).unwrap().bind(py));
        complete_work(py, &next, &runner.fingerprint());
        assert_ne!(
            integer(&frozen, "call_id"),
            integer(&snapshot(py, &next), "call_id")
        );
        assert_eq!(runner.boundary_calls, 2);
        assert_eq!(runner.runner.as_ref().unwrap().run_count(), 2);
        assert_eq!(runner.runner.as_ref().unwrap().explicit_reset_count(), 1);
        assert!(frozen.eq(snapshot(py, &cap)).unwrap());
        injection.assert_consumed();
    });
}

#[test]
fn synthetic_native_return_panic_preserves_exact_box_probe_and_unavailable_owner() {
    Python::initialize();
    Python::attach(|py| {
        let mut runner = owner(NativeOutputProfileV1::Score);
        let cap = capsule(py);
        assert!(cap.borrow(py).snapshot().is_err());
        let token = Arc::new(83_u64);
        let original: Box<dyn Any + Send> = Box::new(Arc::clone(&token));
        let identity = original.downcast_ref::<Arc<u64>>().unwrap() as *const Arc<u64>;
        let injection = NativeResultFaultGuard::arm(NativeResultFault::Panic(original));
        let mut adaptations = 0;
        let payload = panic::catch_unwind(AssertUnwindSafe(|| {
            let _: PyResult<()> = execute(&mut runner, py, Some(&cap.borrow(py)), |_| {
                adaptations += 1;
                Ok(())
            });
        }))
        .unwrap_err();
        injection.assert_consumed();
        let received = payload.downcast_ref::<Arc<u64>>().unwrap();
        assert!(Arc::ptr_eq(received, &token));
        assert_eq!(received as *const Arc<u64>, identity);
        assert_eq!(adaptations, 0);
        assert!(runner.runner.is_none());
        assert!(!runner.closed());
        assert_eq!(runner.boundary_calls, 0);
        assert_eq!(runner.full_rebuilds, 0);
        synthetic_native_return_work(py, &cap, &runner.fingerprint(), "UNWOUND", "NATIVE_PANIC");

        let frozen = snapshot(py, &cap);
        let next = capsule(py);
        let unavailable: PyResult<()> = execute(&mut runner, py, Some(&next.borrow(py)), |_| {
            adaptations += 1;
            Ok(())
        });
        let error = unavailable.unwrap_err();
        assert!(
            error
                .value(py)
                .get_type()
                .is(&py.get_type::<PyRuntimeError>())
        );
        assert_eq!(
            error.value(py).str().unwrap().to_str().unwrap(),
            "native execution runner is unavailable"
        );
        assert_eq!(adaptations, 0);
        assert!(next.borrow(py).snapshot().is_err());
        for scope in ["scenario_state", "full_rebuild"] {
            let error = runner.reset(scope, 0).unwrap_err();
            assert!(error.is_instance_of::<PyRuntimeError>(py));
            assert_eq!(
                error.value(py).str().unwrap().to_str().unwrap(),
                "native execution runner is unavailable"
            );
        }
        assert!(runner.runner.is_none());
        assert_eq!(runner.boundary_calls, 0);
        assert_eq!(runner.full_rebuilds, 0);
        assert!(frozen.eq(snapshot(py, &cap)).unwrap());

        // Only a distinct owner executes next; the unavailable owner never retries.
        let mut independent = owner(NativeOutputProfileV1::Score);
        money(
            independent
                .execute(py, Some(next.borrow(py)))
                .unwrap()
                .bind(py),
        );
        complete_work(py, &next, &independent.fingerprint());
        assert_ne!(
            integer(&frozen, "call_id"),
            integer(&snapshot(py, &next), "call_id")
        );
        assert_eq!(independent.boundary_calls, 1);
        assert_eq!(independent.runner.as_ref().unwrap().run_count(), 1);
        assert!(runner.runner.is_none());
        assert_eq!(runner.boundary_calls, 0);
        assert!(frozen.eq(snapshot(py, &cap)).unwrap());
        injection.assert_consumed();
    });
}
