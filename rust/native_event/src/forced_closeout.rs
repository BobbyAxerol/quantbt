//! Exact additive closeout negotiation and detached actual system-order facts.
use crate::FullReactiveSessionCore;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use quantbt_engine::session::chronology::{ForcedCloseoutWitnessV1, SYSTEM_ORDER_ID_BASE_V1};

pub(crate) const STEP_SCHEMA: &str = "quantbt.native_event.chronology_closeout_step.v1";
pub(crate) const OUTCOME_SCHEMA: &str = "quantbt.native_event.executed_closeout_outcomes.v1";

#[pyfunction]
pub(crate) fn event_forced_closeout_descriptor_v1(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item(
        "schema",
        "quantbt.native_event.forced_closeout_descriptor.v1",
    )?;
    d.set_item("contract", "liquidation_closeout_v1")?;
    d.set_item("authority", "FullSession")?;
    d.set_item("step_schema", STEP_SCHEMA)?;
    d.set_item("outcome_schema", OUTCOME_SCHEMA)?;
    d.set_item("system_order_id_base", SYSTEM_ORDER_ID_BASE_V1)?;
    d.set_item("max_system_orders", 16_384)?;
    d.set_item("default_legacy_unchanged", true)?;
    d.set_item("fill_reason_code", 13)?;
    Ok(d)
}

pub(crate) fn validate(w: &ForcedCloseoutWitnessV1, symbols: usize) -> PyResult<()> {
    if !w.complete
        || w.orders.is_empty()
        || w.orders.len() > 16_384
        || !w.additional_fee_rate.is_finite()
        || !(0.0..1.0).contains(&w.additional_fee_rate)
        || !w.equity_after_fills.is_finite()
        || !w.insolvency_writeoff.is_finite()
        || !w.residual_equity.is_finite()
        || w.insolvency_writeoff != (-w.equity_after_fills).max(0.0)
        || w.residual_equity != w.equity_after_fills + w.insolvency_writeoff
    {
        return Err(PyValueError::new_err(
            "native closeout requires complete finite actual-fill/residual witness",
        ));
    }
    for (index, o) in w.orders.iter().enumerate() {
        if o.order_id != SYSTEM_ORDER_ID_BASE_V1 + index as i64
            || o.owner < 0
            || o.symbol >= symbols
            || !matches!(o.side, -1 | 1)
            || [o.quantity, o.price, o.turnover]
                .iter()
                .any(|v| !v.is_finite() || *v <= 0.0)
            || [o.ordinary_fee, o.additional_fee]
                .iter()
                .any(|v| !v.is_finite() || *v < 0.0)
            || o.additional_fee != o.turnover * w.additional_fee_rate
        {
            return Err(PyValueError::new_err(
                "invalid native forced system-order witness",
            ));
        }
    }
    Ok(())
}

pub(crate) fn encode<'py>(
    py: Python<'py>,
    w: &ForcedCloseoutWitnessV1,
) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.native_event.forced_closeout.v1")?;
    d.set_item("bar", w.bar)?;
    d.set_item("additional_fee_rate", w.additional_fee_rate)?;
    d.set_item("equity_after_fills", w.equity_after_fills)?;
    d.set_item("insolvency_writeoff", w.insolvency_writeoff)?;
    d.set_item("residual_equity", w.residual_equity)?;
    d.set_item("complete", w.complete)?;
    d.set_item(
        "orders",
        PyTuple::new(
            py,
            w.orders.iter().map(|o| {
                (
                    o.order_id,
                    o.owner,
                    o.symbol,
                    i64::from(o.side),
                    o.quantity,
                    o.price,
                    o.ordinary_fee,
                    o.additional_fee,
                    o.turnover,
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
        .forced_closeout_witness_v1()
        .map(|w| encode(py, w).map(Bound::unbind))
        .transpose()
}
