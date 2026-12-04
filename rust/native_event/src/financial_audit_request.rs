//! Cold input/page contracts for explicitly requested retained financial facts.
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyInt, PyString},
};
use quantbt_engine::account::native_currency::FinancialAuditBudgetV1;

pub(crate) const CAPABILITY: &str = "financial_outcome_audit_v1";

#[derive(Clone, Copy, Debug)]
pub(crate) struct FinancialAuditPlanV1 {
    pub opening_at: i64,
    pub as_of: i64,
    pub profile_revision: u64,
    pub budget: FinancialAuditBudgetV1,
    pub maximum_auxiliary_rows: usize,
    pub page_rows: usize,
    pub maximum_page_cells: usize,
    pub modeled_action_receipts: bool,
    pub modeled_terminal_handoff: bool,
    pub modeled_working_handoff: bool,
}

fn error(message: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(format!("financial audit: {message}"))
}

pub(crate) fn request_v2(request: &Bound<'_, PyAny>) -> PyResult<bool> {
    // Old compatible core readers have no audited class. Ordinary V1 requests
    // must not gain a dependency on the new module merely to run unchanged.
    let module = request.py().import("quantbt.core.financial_transport")?;
    if let Ok(class) = module.getattr("FinancialAuditedReplayRequestV2") {
        if request.get_type().is(&class) {
            return Ok(true);
        }
        if request.is_instance(&class)? {
            return Err(error(
                "expected exact FinancialAuditedReplayRequestV2; no audit subclass",
            ));
        }
    }
    if request.hasattr("audit_plan")? {
        return Err(error(
            "expected exact FinancialAuditedReplayRequestV2; no audit downcast",
        ));
    }
    Ok(false)
}

pub(crate) fn validate_component(request: &Bound<'_, PyAny>) -> PyResult<bool> {
    if !request_v2(request)? {
        return Ok(false);
    }
    request
        .py()
        .import("quantbt.core.financial_audit")?
        .getattr("required_capabilities")?
        .call1((request,))?;
    Ok(true)
}

pub(crate) fn integer(value: &Bound<'_, PyAny>) -> PyResult<usize> {
    if !value.is_exact_instance_of::<PyInt>() {
        return Err(error("expected exact Python integer"));
    }
    value
        .extract()
        .map_err(|_| error("integer is outside native capacity"))
}

fn integer_attr(value: &Bound<'_, PyAny>, name: &str) -> PyResult<usize> {
    integer(&value.getattr(name)?)
}

pub(crate) fn lower(request: &Bound<'_, PyAny>) -> PyResult<Option<FinancialAuditPlanV1>> {
    if !request_v2(request)? {
        return Ok(None);
    }
    let plan = request.getattr("audit_plan")?;
    let opening_at: i64 = plan.getattr("opening_at")?.extract()?;
    let as_of: i64 = request.getattr("as_of")?.extract()?;
    let budget = FinancialAuditBudgetV1::new(
        integer_attr(&plan, "maximum_operations")?,
        integer_attr(&plan, "maximum_cash_postings")?,
        integer_attr(&plan, "maximum_position_postings")?,
        integer_attr(&plan, "maximum_state_cells")?,
    )
    .map_err(error)?;
    let result = FinancialAuditPlanV1 {
        opening_at,
        as_of,
        profile_revision: request.getattr("profile_revision")?.extract()?,
        budget,
        maximum_auxiliary_rows: integer_attr(&plan, "maximum_auxiliary_rows")?,
        page_rows: integer_attr(&plan, "page_rows")?,
        maximum_page_cells: integer_attr(&plan, "maximum_page_cells")?,
        modeled_action_receipts: false,
        modeled_terminal_handoff: false,
        modeled_working_handoff: false,
    };
    if opening_at > as_of
        || result.maximum_auxiliary_rows == 0
        || !(1..=64).contains(&result.page_rows)
        || !(1..=4096).contains(&result.maximum_page_cells)
    {
        return Err(error("invalid audit horizon/capacity"));
    }
    Ok(Some(result))
}

pub(crate) fn page_arguments(
    section: &Bound<'_, PyAny>,
    start: &Bound<'_, PyAny>,
    limit: &Bound<'_, PyAny>,
    maximum_cells: &Bound<'_, PyAny>,
    plan: FinancialAuditPlanV1,
) -> PyResult<(String, usize, usize, usize)> {
    if !section.is_exact_instance_of::<PyString>() {
        return Err(error("expected exact section string"));
    }
    let (start, limit, cells) = (integer(start)?, integer(limit)?, integer(maximum_cells)?);
    if limit == 0 || limit > plan.page_rows || cells <= 3 || cells > plan.maximum_page_cells {
        return Err(error(
            "page limits exceed configured audit plan or identity header",
        ));
    }
    Ok((section.extract()?, start, limit, cells))
}

#[cfg(test)]
#[path = "financial_audit_request_tests.rs"]
mod tests;
