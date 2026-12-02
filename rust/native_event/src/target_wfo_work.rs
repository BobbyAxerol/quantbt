//! Cold-path Python transport for the target-WFO invocation capture.

use std::sync::Arc;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyModule};
use quantbt_batch::target_wfo_work::{
    MAX_TARGET_WFO_WORK_ROWS, TARGET_WFO_WORK_SCHEMA_V1, TargetWfoWorkCaptureV1,
    TargetWfoWorkOutcomeV1, TargetWfoWorkSnapshotV1,
};
use quantbt_domain::execution_work::{
    EXECUTION_WORK_SCHEMA_V1, ExecutionWorkRouteV1, ExecutionWorkSnapshotV1, ExecutionWorkStatusV1,
};

#[pyclass(name = "NativeTargetWfoWorkCaptureV1", module = "_quantbt_native")]
pub(crate) struct NativeTargetWfoWorkCaptureCore {
    pub(crate) inner: TargetWfoWorkCaptureV1,
}

#[pymethods]
impl NativeTargetWfoWorkCaptureCore {
    #[new]
    #[pyo3(signature = (max_rows=MAX_TARGET_WFO_WORK_ROWS))]
    fn new(max_rows: usize) -> PyResult<Self> {
        Ok(Self {
            inner: TargetWfoWorkCaptureV1::new(max_rows).map_err(PyValueError::new_err)?,
        })
    }

    #[getter]
    fn max_rows(&self) -> usize {
        self.inner.max_rows()
    }

    fn snapshot(&self) -> PyResult<NativeTargetWfoWorkSnapshotCore> {
        Ok(NativeTargetWfoWorkSnapshotCore {
            inner: self.inner.snapshot().map_err(PyValueError::new_err)?,
        })
    }
}

#[pyclass(
    frozen,
    from_py_object,
    name = "NativeTargetWfoWorkSnapshotV1",
    module = "_quantbt_native"
)]
#[derive(Clone)]
pub(crate) struct NativeTargetWfoWorkSnapshotCore {
    pub(crate) inner: Arc<TargetWfoWorkSnapshotV1>,
}

fn route_name(route: ExecutionWorkRouteV1) -> &'static str {
    match route {
        ExecutionWorkRouteV1::DirectTarget => "DIRECT_TARGET",
        ExecutionWorkRouteV1::SharedPortfolioTarget => "SHARED_PORTFOLIO_TARGET",
        ExecutionWorkRouteV1::GenericExecution => "GENERIC_EXECUTION",
        ExecutionWorkRouteV1::Intrabar => "INTRABAR",
    }
}

fn outcome_name(outcome: TargetWfoWorkOutcomeV1) -> &'static str {
    match outcome {
        TargetWfoWorkOutcomeV1::QueuedCanceled => "QUEUED_CANCELED",
        TargetWfoWorkOutcomeV1::DeadlineExceeded => "DEADLINE_EXCEEDED",
        TargetWfoWorkOutcomeV1::BudgetExceeded => "BUDGET_EXCEEDED",
        TargetWfoWorkOutcomeV1::ConstructionFailed => "CONSTRUCTION_FAILED",
        TargetWfoWorkOutcomeV1::NativeSuccess => "NATIVE_SUCCESS",
        TargetWfoWorkOutcomeV1::NativeFailed => "NATIVE_FAILED",
        TargetWfoWorkOutcomeV1::NativeUnwound => "NATIVE_UNWOUND",
        TargetWfoWorkOutcomeV1::NativeAbandoned => "NATIVE_ABANDONED",
    }
}

fn probe_dict<'py>(
    py: Python<'py>,
    probe: &ExecutionWorkSnapshotV1,
) -> PyResult<Bound<'py, PyDict>> {
    let value = PyDict::new(py);
    value.set_item("schema", probe.schema)?;
    value.set_item("route", probe.route.map(route_name))?;
    value.set_item(
        "request_fingerprint",
        super::hex_fingerprint(&probe.request_fingerprint),
    )?;
    value.set_item("scoring_unit", probe.scoring_unit)?;
    value.set_item(
        "status",
        match probe.status {
            ExecutionWorkStatusV1::Ready => "READY",
            ExecutionWorkStatusV1::Active => "ACTIVE",
            ExecutionWorkStatusV1::Complete => "COMPLETE",
            ExecutionWorkStatusV1::Failed => "FAILED",
            ExecutionWorkStatusV1::Unwound => "UNWOUND",
            ExecutionWorkStatusV1::Abandoned => "ABANDONED",
        },
    )?;
    value.set_item("account_starts", probe.account_starts)?;
    value.set_item("entered_scoring_bars", probe.entered_scoring_bars)?;
    value.set_item("scored_bars", probe.scored_bars)?;
    value.set_item(
        "opening_baseline_observations",
        probe.opening_baseline_observations,
    )?;
    value.set_item("commands", probe.commands)?;
    value.set_item("fills", probe.fills)?;
    value.set_item("last_entered_bar", probe.last_entered_bar)?;
    value.set_item("last_completed_bar", probe.last_completed_bar)?;
    value.set_item("progress_valid", probe.progress_valid)?;
    value.set_item("capture_complete", probe.capture_complete)?;
    Ok(value)
}

#[pymethods]
impl NativeTargetWfoWorkSnapshotCore {
    #[getter]
    fn call_id(&self) -> u64 {
        self.inner.call_id
    }

    fn as_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        snapshot_dict(py, &self.inner, TARGET_WFO_WORK_SCHEMA_V1)
    }
}

pub(crate) fn snapshot_dict<'py>(
    py: Python<'py>,
    snapshot: &TargetWfoWorkSnapshotV1,
    schema: &str,
) -> PyResult<Bound<'py, PyDict>> {
    let identity = &snapshot.identity;
    let value = PyDict::new(py);
    value.set_item("schema", schema)?;
    value.set_item("probe_schema", EXECUTION_WORK_SCHEMA_V1)?;
    value.set_item("call_id", snapshot.call_id)?;
    value.set_item("call_status", snapshot.call_status)?;
    value.set_item("runtime_id", identity.runtime_id)?;
    value.set_item("runtime_generation", identity.runtime_generation)?;
    value.set_item(
        "plan_fingerprint",
        super::hex_fingerprint(&identity.plan_fingerprint),
    )?;
    value.set_item(
        "intent_fingerprint",
        super::hex_fingerprint(&identity.intent_fingerprint),
    )?;
    value.set_item("retention", if identity.audit { "audit" } else { "score" })?;
    value.set_item("route", route_name(identity.route))?;
    value.set_item("capture_complete", snapshot.capture_complete)?;
    value.set_item(
        "capture_status",
        if snapshot.invalid_reason.is_some() {
            "INVALID"
        } else if snapshot.capture_complete {
            "COMPLETE"
        } else {
            "INCOMPLETE"
        },
    )?;
    value.set_item("invalid_reason", snapshot.invalid_reason)?;
    value.set_item("expected_rows", snapshot.rows.len())?;
    value.set_item("received_rows", snapshot.received_rows())?;
    let rows = PyList::empty(py);
    for row in &snapshot.rows {
        let item = PyDict::new(py);
        item.set_item("input_ordinal", row.input_ordinal)?;
        item.set_item("output_ordinal", row.output_ordinal)?;
        item.set_item("candidate_id", row.candidate_id)?;
        item.set_item("fold_id", row.fold_id)?;
        item.set_item("scenario_id", row.scenario_id)?;
        item.set_item(
            "request_fingerprint",
            row.request_fingerprint
                .map(|hash| super::hex_fingerprint(&hash)),
        )?;
        item.set_item("received", row.received)?;
        item.set_item("outcome", row.outcome.map(outcome_name))?;
        item.set_item(
            "native_work",
            row.native_work
                .as_ref()
                .map(|probe| probe_dict(py, probe))
                .transpose()?,
        )?;
        rows.append(item)?;
    }
    value.set_item("rows", rows)?;
    Ok(value)
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<NativeTargetWfoWorkCaptureCore>()?;
    module.add_class::<NativeTargetWfoWorkSnapshotCore>()?;
    module.add("TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION", 1_u16)?;
    Ok(())
}
