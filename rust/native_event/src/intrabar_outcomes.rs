//! Cold, versioned export of the existing intrabar owner's recorded facts.
use numpy::{PyArray2, ndarray::Array2};
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_execution::intrabar::IntrabarExecutionResultV1;

pub(super) fn append_payload(
    py: Python<'_>,
    payload: &Bound<'_, PyDict>,
    result: &IntrabarExecutionResultV1,
) -> PyResult<()> {
    let Some(journal) = result.executed_outcomes.as_ref() else {
        return Ok(());
    };
    let header = PyDict::new(py);
    header.set_item("schema", "quantbt.intrabar.executed_outcomes.v1")?;
    header.set_item("initial_equity", journal.initial_equity)?;
    header.set_item("terminal_equity", result.final_equity)?;
    header.set_item("terminal_position", result.final_position)?;
    header.set_item("terminal_unrealized", journal.terminal_unrealized)?;
    header.set_item("total_realized", journal.total_realized)?;
    header.set_item("total_fee", result.total_fee)?;
    header.set_item("total_funding", result.total_funding)?;
    header.set_item("total_account_adjustment", journal.total_account_adjustment)?;
    header.set_item("fill_count", result.fill_count)?;
    header.set_item("event_count", journal.event_count)?;
    header.set_item("retained_rows", journal.rows.len())?;
    header.set_item("dropped_rows", journal.dropped_rows)?;
    header.set_item("invalid", journal.invalid)?;
    let mut integer = Vec::with_capacity(journal.rows.len() * 4);
    let mut financial = Vec::with_capacity(journal.rows.len() * 6);
    for fact in &journal.rows {
        let sequence = i64::try_from(fact.sequence).map_err(|_| {
            pyo3::exceptions::PyOverflowError::new_err("intrabar outcome sequence exceeds int64")
        })?;
        let bar = i64::try_from(fact.bar).map_err(|_| {
            pyo3::exceptions::PyOverflowError::new_err("intrabar outcome bar exceeds int64")
        })?;
        integer.extend_from_slice(&[sequence, bar, i64::from(fact.kind), fact.fill_index]);
        financial.extend_from_slice(&[
            fact.position_before,
            fact.position_after,
            fact.realized_delta,
            fact.fee,
            fact.funding_cost,
            fact.account_adjustment,
        ]);
    }
    let integer = Array2::from_shape_vec((journal.rows.len(), 4), integer)
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
    let financial = Array2::from_shape_vec((journal.rows.len(), 6), financial)
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
    payload.set_item("executed_outcome_facts_v1", header)?;
    payload.set_item(
        "executed_outcome_i64",
        PyArray2::from_owned_array(py, integer),
    )?;
    payload.set_item(
        "executed_outcome_f64",
        PyArray2::from_owned_array(py, financial),
    )?;
    Ok(())
}
