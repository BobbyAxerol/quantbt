//! Explicit modeled rights; old supplied TOTAL authority remains distinct.
use pyo3::{prelude::*, types::PyDict};
#[pyfunction]
pub(crate) fn financial_product_model_restatement_descriptor_v3(
    py: Python<'_>,
) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.financial-product-model-restatement.v3")?;
    d.set_item("schema_version", 3)?;
    d.set_item("authority", "FinancialAccountV1+CarrySessionV1")?;
    d.set_item("explicit_correction_authorization", true)?;
    d.set_item("dependent_fill_price_quantity_restatement", true)?;
    d.set_item("atomic_claim_and_fill_commit", true)?;
    d.set_item("original_payments_immutable", true)?;
    d.set_item("original_funding_rights_immutable", true)?;
    d.set_item("supplied_totals_take_precedence", true)?;
    d.set_item("official_original_fixings_only", true)?;
    d.set_item("generated_fills", false)?;
    d.set_item("available_cash_from_claim_revision", false)?;
    d.set_item("mixed_legacy_adjustment_lineage", false)?;
    d.set_item("product_trace_action_code", 9)?;
    Ok(d)
}
