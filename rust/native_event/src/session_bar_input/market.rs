//! Explicit cold input projection. Copies never alias native immutable storage.
use super::*;
use numpy::PyArray1;

pub(crate) fn columns<'py>(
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
    let market = &owner.inner.market;
    let out = PyDict::new(py);
    out.set_item("schema", "quantbt.native_event.bar_input_columns.v1")?;
    out.set_item("market_range", input.market_range())?;
    out.set_item("source_bars", market.n_bars)?;
    out.set_item("source_symbols", market.n_symbols)?;
    out.set_item(
        "timestamps_ns",
        PyArray1::from_vec(py, market.timestamps_ns.to_vec()),
    )?;
    for (name, values) in [
        ("opens", &market.opens),
        ("highs", &market.highs),
        ("lows", &market.lows),
        ("closes", &market.closes),
        ("volumes", &market.volumes),
        ("funding", &market.funding),
    ] {
        out.set_item(name, PyArray1::from_vec(py, values.to_vec()))?;
    }
    out.set_item(
        "funding_mask",
        PyArray1::from_vec(py, market.funding_mask.to_vec()),
    )?;
    let profile = owner
        .inner
        .chronological_profile()
        .ok_or_else(|| PyValueError::new_err("missing bar input chronology"))?;
    out.set_item(
        "opening_ns",
        PyArray1::from_vec(py, profile.opening_ns().to_vec()),
    )?;
    out.set_item(
        "path",
        match profile.path() {
            quantbt_engine::ModeledPathV1::OHLC => "OHLC",
            quantbt_engine::ModeledPathV1::OLHC => "OLHC",
        },
    )?;
    out.set_item("contract_code", profile.contract_code())?;
    if let Some(capacity) = input.capacity_inputs() {
        out.set_item("capacity", PyArray1::from_vec(py, capacity.to_vec()))?;
    } else {
        out.set_item("capacity", py.None())?;
    }
    out.set_item("maximum_bars", input.policy().maximum_bars)?;
    out.set_item("maximum_market_cells", input.policy().maximum_market_cells)?;
    Ok(out)
}
