//! Capability metadata for existing financial/product authority, no new bridge.
use pyo3::{prelude::*, types::PyDict};
#[pyfunction]
pub(crate) fn financial_product_fill_revision_descriptor_v1(
    py: Python<'_>,
) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.financial-product-fill-revision.v1")?;
    d.set_item("schema_version", 1)?;
    d.set_item("authority", "FinancialAccountV1+CarrySessionV1")?;
    d.set_item("independent_instrument_and_fee_corrections", true)?;
    d.set_item("managed_price_quantity_before_first_settlement", true)?;
    d.set_item("managed_unchanged_kind_fee_revision_after_settlement", true)?;
    d.set_item("dependent_managed_price_quantity_after_settlement", false)?;
    d.set_item("pending_claim_remeasurement", false)?;
    d.set_item("raw_and_terminal_recorded_order_paths", true)?;
    d.set_item("corrected_basis", "same_financial_preview_no_second_book")?;
    d.set_item(
        "funding_rights",
        "retain_observed_then_known_revision_for_later_boundaries",
    )?;
    Ok(d)
}
