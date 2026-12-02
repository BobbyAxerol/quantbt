//! Detached committed input frontier; never infer it from missing dispositions.
use crate::FullReactiveSessionCore;
use pyo3::prelude::*;
use pyo3::types::PyDict;

#[pyfunction]
pub(crate) fn event_command_ingress_descriptor_v1(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item(
        "schema",
        "quantbt.native_event.command_ingress_descriptor.v1",
    )?;
    d.set_item("witness_schema", "quantbt.native_event.command_ingress.v1")?;
    d.set_item("authority", "FullSession")?;
    d.set_item("legacy_wires_unchanged", true)?;
    Ok(d)
}

pub(crate) fn snapshot(owner: &FullReactiveSessionCore, py: Python<'_>) -> PyResult<Py<PyDict>> {
    let (bar, count, completed) = owner
        .inner
        .command_ingress_witness_v1()
        .map_err(pyo3::exceptions::PyValueError::new_err)?;
    let profile = owner.inner.chronological_profile().unwrap();
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.native_event.command_ingress.v1")?;
    d.set_item("bar_index", bar)?;
    d.set_item("contract_id", profile.contract_id())?;
    d.set_item("bundle_fingerprint", profile.bundle_fingerprint())?;
    d.set_item("submitted_command_count", count)?;
    d.set_item("ingress_completed", completed)?;
    Ok(d.unbind())
}
