//! Negotiation only; actual sizing stays in the existing engine owner.
use pyo3::prelude::*;
use pyo3::types::PyDict;

#[pyfunction]
pub(crate) fn event_requested_quantity_descriptor_v2(py:Python<'_>)->PyResult<Bound<'_,PyDict>> {
    let d=PyDict::new(py);
    d.set_item("schema","quantbt.native_event.requested_quantity_descriptor.v2")?;
    d.set_item("authority","shared_native_numeric")?;
    d.set_item("rule","bounded_ulp_lot_floor_v2")?;
    d.set_item("max_quantized_count",9_007_199_254_740_991_i64)?;
    d.set_item("legacy_default_unchanged",true)?;
    d.set_item("surfaces",("owned_targets","ordered_intrabar"))?;
    Ok(d)
}
