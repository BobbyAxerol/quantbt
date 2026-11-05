use crate::{financial_output::FinancialReplayOutputCore, financial_request};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::native_currency::run_financial_replay_v1;

#[pyfunction]
pub(crate) fn run_financial_account_v1(
    py: Python<'_>,
    request: &Bound<'_, PyAny>,
) -> PyResult<FinancialReplayOutputCore> {
    let request = financial_request::lower(request)?;
    let output = py.detach(|| run_financial_replay_v1(request));
    match output {
        Ok(output) => Ok(FinancialReplayOutputCore::adapt(
            &output.account,
            Some(&output.valuation),
            output.accepted_operations,
            Some(output.duplicate_operations),
            if output.valuation.nav.is_some() {
                "COMPLETE"
            } else {
                "UNPRICEABLE"
            },
        )),
        Err(failure) => {
            let error = PyValueError::new_err(failure.to_string());
            if let Some(account) = failure.account {
                let partial = Py::new(
                    py,
                    FinancialReplayOutputCore::adapt(
                        &account,
                        None,
                        account.operation_count(),
                        None,
                        "INCOMPLETE",
                    ),
                )?;
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_partial", partial);
                let _ = error
                    .value(py)
                    .setattr("uncertain_operation", failure.uncertain_operation);
            }
            Err(error)
        }
    }
}
