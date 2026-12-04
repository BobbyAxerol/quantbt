//! Opt-in input lifetime on the existing chronological driver/account owner.
use crate::{FullPreparedMarketCore, FullReactiveSessionCore};
use numpy::PyReadonlyArray1;
use pyo3::{exceptions::PyValueError, prelude::*, types::PyDict};
use quantbt_engine::session::input_stream::{BarInputPolicyV1, BarStreamWorkV1};
use quantbt_engine::{ChronologicalOHLCV1, ChronologicalPreparationV1};
use std::sync::Arc;

mod checkpoint;
mod inspection;
mod market;
pub(crate) use checkpoint::EMPTY_CALLER;
pub(crate) use checkpoint::{export, restore};
pub(crate) use inspection::inspect_bar_input_checkpoint_v1;
pub(crate) use market::columns;
pub(crate) const SCHEMA: &str = "quantbt.native_event.bar_input_status.v1";

pub(crate) fn require_unarmed(owner: &FullReactiveSessionCore) -> PyResult<()> {
    if owner.bar_input.is_some() {
        return Err(PyValueError::new_err(
            "bar input owner configuration is immutable; reset before reconfiguration",
        ));
    }
    Ok(())
}

fn work<'py>(py: Python<'py>, value: BarStreamWorkV1) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    out.set_item("committed_bars", value.committed_bars)?;
    out.set_item("scored_bars", value.scored_bars)?;
    out.set_item("original_nonzero_fills", value.original_nonzero_fills)?;
    out.set_item(
        "committed_batch_submitted_commands",
        value.committed_batch_submitted_commands,
    )?;
    Ok(out)
}
pub(crate) fn status<'py>(
    owner: &FullReactiveSessionCore,
    py: Python<'py>,
) -> PyResult<Bound<'py, PyDict>> {
    let input = owner
        .bar_input
        .as_ref()
        .ok_or_else(|| PyValueError::new_err("bar input owner is not armed"))?;
    owner
        .inner
        .validate_bar_input_stream_v1(input)
        .map_err(PyValueError::new_err)?;
    let out = PyDict::new(py);
    out.set_item("schema", SCHEMA)?;
    out.set_item(
        "root_identity",
        crate::financial_stream::hex(&input.root_identity()),
    )?;
    out.set_item(
        "input_identity",
        crate::financial_stream::hex(&input.current_input_identity()),
    )?;
    out.set_item("generation", input.generation())?;
    out.set_item("market_range", input.market_range())?;
    out.set_item("source_bars", owner.inner.market.n_bars)?;
    out.set_item("source_symbols", owner.inner.market.n_symbols)?;
    out.set_item(
        "committed_through",
        owner.inner.runtime_status().committed_bar,
    )?;
    out.set_item("finalized", input.finalized())?;
    out.set_item("cumulative_work", work(py, input.cumulative_work())?)?;
    out.set_item(
        "physical_suffix_work",
        work(py, input.physical_suffix_work())?,
    )?;
    if let Some(value) = input.inherited_work() {
        out.set_item("inherited_work", work(py, value)?)?;
    } else {
        out.set_item("inherited_work", py.None())?;
    }
    if let Some(receipt) = input.last_receipt() {
        let row = PyDict::new(py);
        row.set_item("generation", receipt.generation)?;
        row.set_item("previous_range", receipt.previous_range)?;
        row.set_item("market_range", receipt.range)?;
        row.set_item("source_bars_added", receipt.source_bars_added)?;
        row.set_item("admitted_bars_added", receipt.admitted_bars_added)?;
        row.set_item("committed_through", receipt.committed_through)?;
        row.set_item(
            "input_identity",
            crate::financial_stream::hex(&receipt.input_identity),
        )?;
        out.set_item("last_admission", row)?;
    } else {
        out.set_item("last_admission", py.None())?;
    }
    Ok(out)
}

pub(crate) fn begin(
    owner: &mut FullReactiveSessionCore,
    maximum_bars: usize,
    maximum_market_cells: usize,
) -> PyResult<()> {
    if owner.bar_input.is_some() {
        return Err(PyValueError::new_err("bar input owner is already armed"));
    }
    let input = owner
        .inner
        .begin_bar_input_stream_v1(BarInputPolicyV1 {
            maximum_bars,
            maximum_market_cells,
        })
        .map_err(PyValueError::new_err)?;
    owner.bar_input = Some(input);
    Ok(())
}
#[allow(clippy::too_many_arguments)]
pub(crate) fn append(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
    prepared: Py<FullPreparedMarketCore>,
    opening_ns: PyReadonlyArray1<'_, i64>,
    path: &str,
    minimum_notionals: PyReadonlyArray1<'_, f64>,
    bundle_fingerprint: &str,
    end: usize,
    capacity: Option<PyReadonlyArray1<'_, f64>>,
    expected_generation: u64,
) -> PyResult<()> {
    use quantbt_domain::{
        generated_chronology_contracts as v4, generated_close_ingress_contracts as v5,
    };
    let close = bundle_fingerprint == v5::CLOSE_INGRESS_BUNDLE_FINGERPRINT;
    if !close && bundle_fingerprint != v4::CHRONOLOGY_BUNDLE_FINGERPRINT {
        return Err(PyValueError::new_err(
            "bar input chronology fingerprint mismatch",
        ));
    }
    let path =
        crate::session_chronology::configuration_path(path, v4::CHRONOLOGY_BUNDLE_FINGERPRINT)?;
    let profile = ChronologicalOHLCV1::new(opening_ns.as_slice()?.to_vec(), path);
    let profile = if close {
        profile.with_close_ingress()
    } else {
        profile
    };
    let prepared = ChronologicalPreparationV1::new(
        Arc::clone(&prepared.borrow(py).inner),
        owner.inner.market_range().0,
        end,
        profile,
        minimum_notionals.as_slice()?.to_vec(),
        owner.inner.slippage,
    )
    .map_err(PyValueError::new_err)?;
    let capacity = capacity
        .map(|v| v.as_slice().map(|v| Arc::<[f64]>::from(v.to_vec())))
        .transpose()?;
    let input = owner
        .bar_input
        .as_mut()
        .ok_or_else(|| PyValueError::new_err("bar input owner is not armed"))?;
    owner
        .inner
        .append_bar_inputs_v1(input, &prepared, capacity, expected_generation)
        .map_err(PyValueError::new_err)?;
    Ok(())
}
pub(crate) fn finalize(owner: &mut FullReactiveSessionCore) -> PyResult<()> {
    let input = owner
        .bar_input
        .as_mut()
        .ok_or_else(|| PyValueError::new_err("bar input owner is not armed"))?;
    owner
        .inner
        .finalize_bar_inputs_v1(input)
        .map_err(PyValueError::new_err)
}

#[pyfunction]
pub(crate) fn event_bar_input_descriptor_v1(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let out = PyDict::new(py);
    out.set_item("schema", "quantbt.native_event.bar_input_descriptor.v1")?;
    out.set_item("status_schema", SCHEMA)?;
    out.set_item("checkpoint_magic", "QBTBS001")?;
    out.set_item("driver_schema", checkpoint::DRIVER_SCHEMA)?;
    out.set_item(
        "inspection_schema",
        "quantbt.native_event.bar_input_inspection.v1",
    )?;
    out.set_item("account_authority", "FullSession")?;
    out.set_item("caller_max_bytes", 1_048_576)?;
    out.set_item("driver_max_bytes", 4_194_304)?;
    out.set_item("packet_body_max_bytes", 33_554_432)?;
    out.set_item("scoped_cancel", true)?;
    out.set_item("chunk_finalizes_outcomes", false)?;
    out.set_item("default_promotion", false)?;
    Ok(out)
}
