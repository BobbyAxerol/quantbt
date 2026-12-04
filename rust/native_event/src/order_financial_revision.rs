//! Raw financial inputs may not bypass the existing native order authority.
use pyo3::{prelude::*, types::PyDict};
#[pyfunction]
pub(crate) fn order_financial_correction_authority_descriptor_v1(
    py: Python<'_>,
) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.order-financial-correction-authority.v1")?;
    d.set_item("schema_version", 1)?;
    d.set_item("authority", "OrderExecutionStateV1+FinancialAccountV1")?;
    d.set_item("raw_order_owned_fill_mutation", false)?;
    d.set_item(
        "order_owned_target_guard",
        "committed_execution_operation_and_root_ids",
    )?;
    d.set_item("refusal_stage", "before_financial_preview_or_mutation")?;
    d.set_item("independent_raw_financial_corrections", true)?;
    d.set_item(
        "authorized_report_path",
        "existing_recorded_order_reconciliation_v1",
    )?;
    Ok(d)
}
