//! Optional output-only clock pages. The ordinary financial audit schema and
//! its required-output completeness remain unchanged.
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::account::carry::FinancialExecutionClockV2;
use std::sync::Arc;
const SCHEMA: &str = "quantbt.financial-actual-clock.v2";
const ACTION_RECEIPT_SCHEMA: &str = "quantbt.financial-action-receipt-frontier.v1";

pub(crate) fn action_receipt_frontier_v1<'py>(
    py: Python<'py>,
    clock: &FinancialExecutionClockV2,
) -> PyResult<Option<Bound<'py, PyDict>>> {
    let Some(receipts) = &clock.action_receipts else {
        return Ok(None);
    };
    let rows = PyList::empty(py);
    for r in receipts {
        rows.append((
            r.event_id,
            r.source_event_id,
            r.report_id,
            r.order_id,
            r.account,
            r.received_at,
            r.dispatch_ordinal,
        ))?;
    }
    let result = PyDict::new(py);
    result.set_item("schema", ACTION_RECEIPT_SCHEMA)?;
    result.set_item("account_owner", clock.account_owner)?;
    result.set_item("account_generation", clock.account_generation)?;
    result.set_item("observed_at", clock.observed_at)?;
    result.set_item("pending_events", clock.pending_events)?;
    result.set_item("rows", rows)?;
    Ok(Some(result))
}

#[pyfunction]
pub(crate) fn financial_action_receipt_descriptor_v1(
    py: Python<'_>,
) -> PyResult<Bound<'_, PyDict>> {
    let result = PyDict::new(py);
    result.set_item("schema", ACTION_RECEIPT_SCHEMA)?;
    result.set_item("authority", "CausalClock+OrderExecutionStateV1")?;
    result.set_item(
        "columns",
        [
            "event_id",
            "source_event_id",
            "report_id",
            "order_id",
            "account",
            "received_at",
            "dispatch_ordinal",
        ],
    )?;
    result.set_item("maximum_rows", 4096)?;
    Ok(result)
}

pub(crate) fn metadata<'py>(
    py: Python<'py>,
    value: &Result<Arc<FinancialExecutionClockV2>, String>,
    status: &str,
    maximum_rows: usize,
    expiry_state_only: bool,
) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", SCHEMA)?;
    d.set_item("schema_version", 2)?;
    d.set_item("financial_status", status)?;
    if expiry_state_only {
        d.set_item("expiry_state_only", true)?;
    }
    let s = match value {
        Ok(s) => s,
        Err(reason) => {
            d.set_item("capture_status", "UNAVAILABLE")?;
            d.set_item("reason", reason)?;
            return Ok(d);
        }
    };
    d.set_item(
        "capture_status",
        if s.complete_owner {
            "COMPLETE"
        } else {
            "PARTIAL"
        },
    )?;
    d.set_item(
        "reason",
        if s.complete_owner {
            None
        } else {
            Some("financial owner failed")
        },
    )?;
    d.set_item("account_owner", s.account_owner)?;
    d.set_item("account_generation", s.account_generation)?;
    d.set_item("last_committed_operation", s.last_committed_operation)?;
    d.set_item("last_available_at", s.last_available_at)?;
    d.set_item("observed_at", s.observed_at)?;
    d.set_item("registered_events", s.registered_events)?;
    d.set_item("pending_events", s.pending_events)?;
    d.set_item("dispatched_events", s.events.len())?;
    d.set_item("financial_roots", s.roots.len())?;
    d.set_item("root_mapping_complete", s.root_mapping_complete)?;
    d.set_item("maximum_auxiliary_rows", maximum_rows)?;
    d.set_item("charged_clock_rows", s.registered_events + s.roots.len())?;
    d.set_item("scope", "ACTUAL_EXECUTED_PREFIX_NOT_DECISION_REPLAY")?;
    d.set_item("phase_policy", "BoundaryFirstV1")?;
    Ok(d)
}

pub(crate) fn page<'py>(
    py: Python<'py>,
    s: &FinancialExecutionClockV2,
    section: &str,
    start: usize,
    limit: usize,
    cells: usize,
) -> PyResult<Bound<'py, PyDict>> {
    let (total, width) = match section {
        "events" => (s.events.len(), 13),
        "financial_roots" => (s.roots.len(), 5),
        _ => {
            return Err(PyValueError::new_err(
                "unknown actual financial clock section",
            ));
        }
    };
    if start > total {
        return Err(PyValueError::new_err(
            "actual financial clock page start exceeds population",
        ));
    }
    let count = limit.min((cells - 3) / width).min(total - start);
    if count == 0 && start < total {
        return Err(PyValueError::new_err(
            "actual financial clock page cell budget cannot fit one row",
        ));
    }
    let rows = PyList::empty(py);
    for index in start..start + count {
        let r = PyDict::new(py);
        if section == "events" {
            let e = &s.events[index];
            r.set_item("event_id", e.event_id)?;
            r.set_item("dispatch_ordinal", e.dispatch_ordinal)?;
            r.set_item("at_ns", e.at.ts.0)?;
            r.set_item("microstep", e.at.microstep)?;
            r.set_item("economic_at", e.times.economic.0)?;
            r.set_item("available_at", e.times.available.0)?;
            r.set_item("received_at", e.times.received.0)?;
            r.set_item("actor", format!("{:?}", e.actor))?;
            r.set_item("phase", format!("{:?}", e.phase))?;
            r.set_item("source_id", e.source_id)?;
            r.set_item("source_sequence", e.source_sequence)?;
            r.set_item("role", e.role)?;
            r.set_item("row", index)?;
        } else {
            let root = &s.roots[index];
            r.set_item("operation_id", root.operation_id)?;
            r.set_item("kind", root.kind)?;
            r.set_item("event_id", root.event_id)?;
            r.set_item("dispatch_ordinal", root.dispatch_ordinal)?;
            r.set_item("binding", root.binding)?;
        }
        rows.append(r)?;
    }
    let end = start + count;
    let d = PyDict::new(py);
    d.set_item("schema", SCHEMA)?;
    d.set_item("account_owner", s.account_owner)?;
    d.set_item("account_generation", s.account_generation)?;
    d.set_item("observed_at", s.observed_at)?;
    d.set_item("section", section)?;
    d.set_item("start", start)?;
    d.set_item("total_rows", total)?;
    d.set_item("next_start", if end < total { Some(end) } else { None })?;
    d.set_item("section_complete", end == total)?;
    d.set_item("rows", rows)?;
    Ok(d)
}

#[pyfunction]
pub(crate) fn financial_actual_clock_descriptor_v2(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", SCHEMA)?;
    d.set_item("schema_version", 2)?;
    d.set_item("authority", "CausalClock+FinancialAccountV1")?;
    d.set_item("actual_dispatch_order", true)?;
    d.set_item("original_financial_root_binding", true)?;
    d.set_item("timestamp_sort_inference", false)?;
    d.set_item("checkpoint_state_fields_added", false)?;
    d.set_item("matcher_rules_changed", false)?;
    d.set_item("optional_audit_budgeted_sidecar", true)?;
    Ok(d)
}
