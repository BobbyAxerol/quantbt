//! Original packet facts without a live account or original-root authority.
use super::*;
use pyo3::types::PyBytes;

#[pyfunction]
pub(crate) fn inspect_bar_input_checkpoint_v1<'py>(
    py: Python<'py>,
    checkpoint: &[u8],
    expected_sha256: &[u8],
) -> PyResult<Bound<'py, PyDict>> {
    let expected: [u8; 32] = expected_sha256
        .try_into()
        .map_err(|_| PyValueError::new_err("bar checkpoint requires full32byte SHA256"))?;
    let view = quantbt_engine::inspect_bar_input_stream_checkpoint_v1(checkpoint, expected)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let out = PyDict::new(py);
    out.set_item("schema", "quantbt.native_event.bar_input_inspection.v1")?;
    out.set_item(
        "original_root_prefix_verified",
        view.original_root_prefix_verified(),
    )?;
    out.set_item("financial_execution", false)?;
    if view.owner_schema() == checkpoint::DRIVER_SCHEMA {
        out.set_item(
            "driver_scalar_fields_valid",
            checkpoint::scalar_metadata_valid(view.owner_metadata()),
        )?;
    } else {
        out.set_item("driver_scalar_fields_valid", py.None())?;
    }
    let (equity, positions, liquidated, bar, reason) = view.account_values();
    out.set_item("equity", equity)?;
    out.set_item("positions", positions.to_vec())?;
    out.set_item("liquidated", liquidated)?;
    out.set_item("liquidation_bar", bar)?;
    out.set_item("liquidation_reason", reason)?;
    out.set_item("generation", view.generation())?;
    out.set_item("committed_through", view.committed_bar())?;
    out.set_item("market_range", view.market_range())?;
    out.set_item("source_bars", view.market().n_bars)?;
    out.set_item("source_symbols", view.market().n_symbols)?;
    out.set_item("finalized", view.input_finalized())?;
    out.set_item("caller_schema", view.caller_state().schema())?;
    out.set_item(
        "caller_state",
        PyBytes::new(py, view.caller_state().bytes()),
    )?;
    out.set_item("owner_metadata", PyBytes::new(py, view.owner_metadata()))?;
    out.set_item("cumulative_work", work(py, view.cumulative_work())?)?;
    out.set_item(
        "physical_suffix_work",
        work(py, view.physical_suffix_work())?,
    )?;
    if let Some(value) = view.inherited_work() {
        out.set_item("inherited_work", work(py, value)?)?;
    } else {
        out.set_item("inherited_work", py.None())?;
    }
    if let Some(value) = view.parent_packet_sha256() {
        out.set_item("parent_packet_sha256", crate::financial_stream::hex(&value))?;
    } else {
        out.set_item("parent_packet_sha256", py.None())?;
    }
    Ok(out)
}
