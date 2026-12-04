//! Explicit negotiation and committed continuing-liquidation observations.
use crate::FullReactiveSessionCore;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use quantbt_engine::session::chronology::{
    CapacityCloseoutProgressV2, ChronologyPhaseV1, ChronologyPointV1, SYSTEM_ORDER_ID_BASE_V1,
};
pub(crate) const STEP_SCHEMA: &str = "quantbt.native_event.chronology_capacity_closeout_step.v2";
pub(crate) const OUTCOME_SCHEMA: &str =
    "quantbt.native_event.executed_capacity_closeout_outcomes.v2";
#[pyfunction]
pub(crate) fn event_capacity_closeout_descriptor_v2(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item(
        "schema",
        "quantbt.native_event.capacity_closeout_descriptor.v2",
    )?;
    d.set_item("contract", "liquidation_closeout_v2")?;
    d.set_item("authority", "FullSession")?;
    d.set_item("step_schema", STEP_SCHEMA)?;
    d.set_item("outcome_schema", OUTCOME_SCHEMA)?;
    d.set_item("system_order_id_base", SYSTEM_ORDER_ID_BASE_V1)?;
    d.set_item("max_system_orders", 16_384)?;
    d.set_item("shared_capacity_authority", "NativeOwnedExecutionV1")?;
    d.set_item("insolvency_after_actual_flat", true)?;
    d.set_item("default_legacy_unchanged", true)?;
    d.set_item("fill_reason_code", 13)?;
    Ok(d)
}
fn point(p: ChronologyPointV1) -> (i64, i8, f64, i64, i64) {
    let phase = match p.phase {
        ChronologyPhaseV1::Open => 0,
        ChronologyPhaseV1::Path => 1,
        ChronologyPhaseV1::Close => 2,
    };
    (phase, p.segment, p.fraction, p.opening_ns, p.closing_ns)
}
pub(crate) fn encode<'py>(
    py: Python<'py>,
    p: &CapacityCloseoutProgressV2,
) -> PyResult<Bound<'py, PyDict>> {
    let w = &p.witness;
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.native_event.capacity_closeout.v2")?;
    d.set_item("additional_fee_rate", p.additional_fee_rate)?;
    d.set_item("triggered_bar", w.triggered_bar)?;
    d.set_item("reason", w.reason)?;
    d.set_item("trigger_point", point(w.trigger_point))?;
    d.set_item("trigger_positions", &w.trigger_positions)?;
    d.set_item("trigger_prices", &w.trigger_prices)?;
    d.set_item("trigger_equity", w.trigger_equity)?;
    d.set_item("trigger_fill_count", w.trigger_fill_count)?;
    d.set_item("last_attempt_bar", w.last_attempt_bar)?;
    d.set_item("completed_bar", w.completed_bar)?;
    d.set_item("complete", w.completed_bar.is_some())?;
    d.set_item("equity_after_final_fills", w.equity_after_final_fills)?;
    d.set_item("insolvency_writeoff", w.insolvency_writeoff)?;
    d.set_item("current_equity", p.current_equity)?;
    d.set_item("remaining_positions", &p.remaining_positions)?;
    d.set_item(
        "orders",
        PyTuple::new(
            py,
            w.orders.iter().map(|r| {
                let e = &r.execution;
                (
                    r.bar,
                    (
                        e.order_id,
                        e.owner,
                        e.symbol,
                        i64::from(e.side),
                        e.quantity,
                        e.price,
                        e.ordinary_fee,
                        e.additional_fee,
                        e.turnover,
                    ),
                    point(r.point),
                )
            }),
        )?,
    )?;
    Ok(d)
}
pub(crate) fn witness(
    owner: &FullReactiveSessionCore,
    py: Python<'_>,
) -> PyResult<Option<Py<PyDict>>> {
    owner
        .inner
        .capacity_closeout_progress_v2()
        .map_err(PyValueError::new_err)?
        .map(|p| encode(py, &p).map(Bound::unbind))
        .transpose()
}
