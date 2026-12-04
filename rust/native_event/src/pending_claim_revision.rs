//! Versioned supplied-claim authority; not automatic fill repricing.
use pyo3::{prelude::*, types::PyDict};
#[pyfunction]
pub(crate) fn financial_product_claim_revision_descriptor_v2(
    py: Python<'_>,
) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("schema", "quantbt.financial-product-claim-revision.v2")?;
    d.set_item("schema_version", 2)?;
    d.set_item("authority", "FinancialAccountV1+CarrySessionV1")?;
    d.set_item("supplied_revised_total_is_authority", true)?;
    d.set_item("partial_and_paid_claim_remeasurement", true)?;
    d.set_item("receivable_payable_sign_reversal", true)?;
    d.set_item("available_cash_mutation", false)?;
    d.set_item("generated_fills", false)?;
    d.set_item("native_realization_same_currency_only", true)?;
    d.set_item("foreign_claims_retain_native_vectors", true)?;
    d.set_item("dependent_fill_price_quantity_restatement", false)?;
    d.set_item("mixed_legacy_adjustment_lineage", false)?;
    d.set_item("original_payments_immutable", true)?;
    d.set_item("product_trace_action_code", 8)?;
    Ok(d)
}
