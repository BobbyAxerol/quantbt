//! Fresh physical result dictionaries, never shared mutable controller state.
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::orders::bar_controller_v1::{BarControllerSnapshotV1, BarOrderReasonV1};

pub(crate) fn report<'py>(
    py: Python<'py>,
    snapshot: &BarControllerSnapshotV1,
) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    out.set_item(
        "schema_version",
        if snapshot.audit_budget.is_some() {
            2
        } else {
            1
        },
    )?;
    if let Some(budget) = &snapshot.audit_budget {
        let budget_record = PyDict::new(py);
        budget_record.set_item("schema_version", 2)?;
        budget_record.set_item("maximum_rows", budget.maximum_rows)?;
        out.set_item("audit_budget", budget_record)?;
    }
    out.set_item("product", snapshot.product)?;
    out.set_item("policy_id", snapshot.config.policy_id)?;
    out.set_item("account", snapshot.config.account.0)?;
    out.set_item("symbol", snapshot.config.symbol)?;
    out.set_item("instrument", snapshot.config.instrument.0)?;
    out.set_item("budget_count", snapshot.config.budget_count)?;
    out.set_item("bar_id", snapshot.bar_id)?;
    out.set_item("actual_position_lots", snapshot.position_lots)?;
    out.set_item("average_entry", snapshot.average_entry)?;
    out.set_item("pending_order_id", snapshot.pending_order_id)?;
    out.set_item("residual_exit_latched", snapshot.residual_exit_latched)?;
    out.set_item("audit_dropped", snapshot.audit_dropped)?;
    out.set_item(
        "audit_detail_status",
        if snapshot.audit_available {
            "AVAILABLE"
        } else {
            "OMITTED_BY_RETENTION"
        },
    )?;
    out.set_item(
        "timing",
        "MODELED_RANGE_END_PLUS_1MS_OPEN_PLUS_2MS_NO_BACKDATE",
    )?;
    out.set_item(
        "entry_basis",
        "NATIVE_ACCOUNT_BINARY_AVERAGE_EXPLICIT_DECIMAL_GRID_PROJECTION",
    )?;
    let audit = PyList::empty(py);
    for row in &snapshot.audit {
        let value = PyDict::new(py);
        value.set_item("bar_id", row.bar_id)?;
        value.set_item("source_event_id", row.source_event_id)?;
        value.set_item("source_economic_at", row.source_economic_at)?;
        value.set_item("committed_at", row.committed_at)?;
        value.set_item("order_id", row.order_id)?;
        value.set_item(
            "reason",
            row.reason.map(|reason| match reason {
                BarOrderReasonV1::Entry => "ENTRY",
                BarOrderReasonV1::ReversalExit => "REVERSAL_EXIT",
                BarOrderReasonV1::ResidualExit => "RESIDUAL_EXIT",
                BarOrderReasonV1::Stop => "STOP",
                BarOrderReasonV1::TakeProfit => "TAKE_PROFIT",
            }),
        )?;
        value.set_item("requested_lots", row.requested_lots)?;
        value.set_item("actual_fill_lots", row.actual_fill_lots)?;
        value.set_item("actual_position_lots", row.position_lots)?;
        value.set_item("average_entry", row.average_entry)?;
        value.set_item("stop_ticks", row.stop_ticks)?;
        value.set_item("take_ticks", row.take_ticks)?;
        value.set_item("raw_stop_numerator", row.raw_stop_numerator)?;
        value.set_item("raw_take_numerator", row.raw_take_numerator)?;
        value.set_item("level_denominator", row.level_denominator)?;
        value.set_item("ambiguous", row.ambiguous)?;
        value.set_item("status", row.status)?;
        audit.append(value)?;
    }
    out.set_item("audit", audit)?;
    Ok(out)
}
