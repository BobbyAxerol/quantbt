//! Opt-in work transport for the existing reusable execution owner.
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use std::panic::{self, AssertUnwindSafe};

use crate::NativeExecutionRunnerCore;
use crate::execution_work_capture::{NativeActualWorkCaptureCore, WorkIdentity, run_direct};
use quantbt_domain::execution_work::ExecutionWorkRouteV1;
use quantbt_execution::NativeExecutionResultV1;

pub(crate) fn execute<R>(
    owner: &mut NativeExecutionRunnerCore,
    py: Python<'_>,
    capture: Option<&NativeActualWorkCaptureCore>,
    adapt: impl FnOnce(NativeExecutionResultV1) -> PyResult<R>,
) -> PyResult<R> {
    if let Some(runner) = owner.runner.as_mut() {
        runner.invalidate_order_ambiguity_snapshot();
    }
    if capture.is_none() {
        return adapt(owner.execute_result(py)?);
    }
    let mut runner = owner.take_runner()?;
    let request = owner.request.clone();
    let fingerprint = request.fingerprint_hex();
    let mut dispatched = false;
    let mut counted = false;
    let result = panic::catch_unwind(AssertUnwindSafe(|| {
        run_direct(
            py,
            capture,
            || WorkIdentity::direct(fingerprint, ExecutionWorkRouteV1::GenericExecution),
            |probe| {
                dispatched = true;
                let result = match probe {
                    Some(probe) => runner.execute_request_observed(&request, probe),
                    None => runner.execute_request(&request),
                }?;
                // Synthetic unit faults only, after the real native return.
                #[cfg(test)]
                let result = tests::inject_native_result(result)?;
                Ok(result)
            },
            |value| {
                counted = true;
                owner.boundary_calls = owner
                    .boundary_calls
                    .checked_add(1)
                    .ok_or_else(|| PyRuntimeError::new_err("boundary call overflow"))?;
                adapt(value)
            },
        )
    }));
    let result = match result {
        Ok(result) => result,
        Err(payload) => {
            // The default path restores the owner before adapting a committed
            // result; preserve that distinction from a native execution panic.
            if counted {
                owner.restore_runner(runner);
            }
            panic::resume_unwind(payload)
        }
    };
    // Capsule preflight can fail before dispatch; do not lose the reusable owner
    // or charge an execution. Native errors still count the original boundary.
    owner.restore_runner(runner);
    if dispatched && !counted {
        owner.boundary_calls = owner
            .boundary_calls
            .checked_add(1)
            .ok_or_else(|| PyRuntimeError::new_err("boundary call overflow"))?;
    }
    result
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION", 1_u32)
}

#[cfg(test)]
#[path = "execution_runner_work_tests.rs"]
mod tests;
