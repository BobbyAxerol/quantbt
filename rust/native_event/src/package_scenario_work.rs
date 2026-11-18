//! Optional per-request observation of the original serial package score loop.

use std::panic::{self, AssertUnwindSafe};

use numpy::PyArray1;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_domain::execution_work::{ExecutionWorkRouteV1, ExecutionWorkSnapshotV1};
use quantbt_execution::package::{
    PackageScenarioBatchOutputV2, PackageScenarioBatchV2, PackageScenarioWorkOutcomeV1,
};

use crate::execution_work_capture::{NativeActualWorkCaptureCore, WorkCaptureTicket, WorkIdentity};

pub(crate) const SCHEMA_VERSION: u32 = 1;

fn roster(fingerprints: Vec<String>) -> Result<Vec<WorkIdentity>, String> {
    fingerprints
        .into_iter()
        .enumerate()
        .map(|(ordinal, fingerprint)| {
            let scenario_id = u32::try_from(ordinal)
                .map_err(|_| "package scenario ordinal exceeds capture range".to_owned())?;
            let mut identity =
                WorkIdentity::direct(fingerprint, ExecutionWorkRouteV1::GenericExecution);
            identity.input_ordinal = ordinal;
            identity.scenario_id = Some(scenario_id);
            Ok(identity)
        })
        .collect()
}

fn publish(
    ticket: &WorkCaptureTicket,
    ordinal: usize,
    probe: ExecutionWorkSnapshotV1,
    outcome: PackageScenarioWorkOutcomeV1,
) {
    let outcome = match outcome {
        PackageScenarioWorkOutcomeV1::Success => "NATIVE_SUCCESS",
        PackageScenarioWorkOutcomeV1::Error => "NATIVE_ERROR",
        PackageScenarioWorkOutcomeV1::Panic => "NATIVE_PANIC",
    };
    ticket.record(ordinal, Some(probe), outcome);
    // This serial caller has received the original request outcome, not a row guess.
    ticket.received(ordinal);
}

fn run<R>(
    py: Python<'_>,
    capture: Option<&NativeActualWorkCaptureCore>,
    identities: impl FnOnce() -> Result<Vec<WorkIdentity>, String>,
    execute: impl FnOnce(Option<WorkCaptureTicket>) -> Result<PackageScenarioBatchOutputV2, String>
    + Send,
    adapt: impl FnOnce(PackageScenarioBatchOutputV2) -> PyResult<R>,
) -> PyResult<R> {
    let Some(capture) = capture else {
        return adapt(py.detach(|| execute(None)).map_err(PyValueError::new_err)?);
    };
    let call = capture
        .begin(identities().map_err(PyValueError::new_err)?)
        .map_err(PyValueError::new_err)?;
    let ticket = call.ticket();
    let worker_ticket = ticket.clone();
    let result =
        py.detach(|| panic::catch_unwind(AssertUnwindSafe(|| execute(Some(worker_ticket)))));
    match result {
        Ok(Ok(output)) => {
            let input_ordinals = output
                .rows
                .iter()
                .map(|row| row.scenario_id as usize)
                .collect::<Vec<_>>();
            let adapted = adapt(output);
            if adapted.is_ok() {
                for (output_ordinal, input_ordinal) in input_ordinals.into_iter().enumerate() {
                    ticket.map_output(input_ordinal, output_ordinal);
                }
            }
            let _ = call.finish(adapted.is_ok());
            adapted
        }
        Ok(Err(error)) => {
            let _ = call.finish(false);
            Err(PyValueError::new_err(error))
        }
        // The parent guard freezes UNWOUND while preserving every received prefix.
        Err(payload) => panic::resume_unwind(payload),
    }
}

pub(crate) fn execute(
    py: Python<'_>,
    batch: &PackageScenarioBatchV2,
    capture: Option<&NativeActualWorkCaptureCore>,
) -> PyResult<Py<PyDict>> {
    let owned = batch.clone();
    run(
        py,
        capture,
        || roster(batch.request_fingerprints()),
        move |ticket| match ticket {
            Some(ticket) => owned.score_observed(&mut |ordinal, probe, outcome| {
                publish(&ticket, ordinal, probe, outcome);
            }),
            None => owned.score(),
        },
        |output| payload(py, output),
    )
}

fn payload(py: Python<'_>, output: PackageScenarioBatchOutputV2) -> PyResult<Py<PyDict>> {
    let payload = PyDict::new(py);
    let rows = output.rows;
    payload.set_item(
        "scenario_id",
        PyArray1::from_vec(py, rows.iter().map(|row| row.scenario_id).collect()),
    )?;
    payload.set_item(
        "final_equity",
        PyArray1::from_vec(py, rows.iter().map(|row| row.final_equity).collect()),
    )?;
    payload.set_item(
        "total_fee",
        PyArray1::from_vec(py, rows.iter().map(|row| row.total_fee).collect()),
    )?;
    payload.set_item(
        "total_funding",
        PyArray1::from_vec(py, rows.iter().map(|row| row.total_funding).collect()),
    )?;
    payload.set_item(
        "total_turnover",
        PyArray1::from_vec(py, rows.iter().map(|row| row.total_turnover).collect()),
    )?;
    payload.set_item(
        "fill_count",
        PyArray1::from_vec(py, rows.iter().map(|row| row.fill_count).collect()),
    )?;
    payload.set_item(
        "rejected_count",
        PyArray1::from_vec(py, rows.iter().map(|row| row.rejected_count).collect()),
    )?;
    payload.set_item(
        "liquidated",
        PyArray1::from_vec(py, rows.iter().map(|row| row.liquidated).collect()),
    )?;
    payload.set_item(
        "package_count",
        PyArray1::from_vec(
            py,
            rows.iter().map(|row| row.package_count as u64).collect(),
        ),
    )?;
    payload.set_item(
        "accepted_package_count",
        PyArray1::from_vec(
            py,
            rows.iter()
                .map(|row| row.accepted_package_count as u64)
                .collect(),
        ),
    )?;
    payload.set_item(
        "residual_package_count",
        PyArray1::from_vec(
            py,
            rows.iter()
                .map(|row| row.residual_package_count as u64)
                .collect(),
        ),
    )?;
    payload.set_item(
        "residual_gross_notional_total",
        PyArray1::from_vec(
            py,
            rows.iter()
                .map(|row| row.residual_gross_notional_total)
                .collect(),
        ),
    )?;
    payload.set_item(
        "outstanding_residual_gross_notional_total",
        PyArray1::from_vec(
            py,
            rows.iter()
                .map(|row| row.outstanding_residual_gross_notional_total)
                .collect(),
        ),
    )?;
    let mut terminal_fingerprint = Vec::with_capacity(rows.len() * 32);
    let mut request_fingerprint = Vec::with_capacity(rows.len() * 32);
    for row in &rows {
        terminal_fingerprint.extend_from_slice(&row.terminal_fingerprint);
        request_fingerprint.extend_from_slice(&row.request_fingerprint);
    }
    payload.set_item(
        "terminal_fingerprint_bytes",
        PyArray1::from_vec(py, terminal_fingerprint),
    )?;
    payload.set_item(
        "request_fingerprint_bytes",
        PyArray1::from_vec(py, request_fingerprint),
    )?;
    payload.set_item("fingerprint_width", 32_usize)?;
    payload.set_item("worker_count", output.worker_count)?;
    payload.set_item("native_entry_calls", output.native_entry_calls)?;
    payload.set_item("market_copy_bytes", output.market_copy_bytes)?;
    Ok(payload.unbind())
}

#[cfg(test)]
#[path = "package_scenario_work_tests.rs"]
mod tests;
