//! Cold diagnostics for legacy bindings over the authoritative session runtime.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_engine::FullSession;

pub(crate) fn status_payload<'py>(
    py: Python<'py>,
    session: &FullSession,
) -> PyResult<Bound<'py, PyDict>> {
    let status = session.runtime_status();
    let payload = PyDict::new(py);
    payload.set_item("schema", "quantbt.session_runtime_status.v1")?;
    payload.set_item("epoch", status.epoch)?;
    payload.set_item("committed_bar", status.committed_bar)?;
    payload.set_item("next_bar", status.next_bar)?;
    payload.set_item("pending_orders", status.pending_orders)?;
    payload.set_item("tentative_bar", status.tentative_bar)?;
    payload.set_item("uncertain_bar", status.uncertain_bar)?;
    payload.set_item("ready", status.ready)?;
    payload.set_item("poisoned", status.failure.is_some())?;
    payload.set_item(
        "financial_state_at_committed_boundary",
        status.uncertain_bar.is_none() && status.tentative_bar.is_none(),
    )?;
    payload.set_item("equity", session.equity)?;
    payload.set_item("positions", session.positions.clone())?;
    payload.set_item("liquidated", session.liquidated)?;
    payload.set_item(
        "failure",
        status.failure.as_ref().map(|failure| failure.to_string()),
    )?;
    payload.set_item(
        "failure_code",
        status
            .failure
            .as_ref()
            .map(|failure| format!("{:?}", failure.code)),
    )?;
    payload.set_item(
        "failure_committed_bar",
        status
            .failure
            .as_ref()
            .and_then(|failure| failure.committed_bar),
    )?;
    Ok(payload)
}

pub(crate) fn step_error(py: Python<'_>, session: &FullSession, message: String) -> PyErr {
    let error = PyValueError::new_err(message);
    // Diagnostics must not replace the original error if their allocation fails.
    // Structural errors also retain their truthful, non-poisoned session status.
    if let Ok(payload) = status_payload(py, session) {
        let _ = error
            .value(py)
            .setattr("quantbt_session_diagnostics", payload);
    }
    error
}
