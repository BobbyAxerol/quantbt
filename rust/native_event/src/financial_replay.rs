use crate::{financial_output::FinancialReplayOutputCore, financial_request, carry_request};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::native_currency::run_financial_replay_v1;
use quantbt_engine::account::carry::run_financial_carry_v1;

#[pyfunction]
pub(crate) fn run_financial_account_v1(
    py: Python<'_>,
    request: &Bound<'_, PyAny>,
) -> PyResult<FinancialReplayOutputCore> {
    let mut carry = carry_request::lower(request)?;
    let native_request = financial_request::lower(request)?;
    crate::product_request::merge(request,&native_request.valuation,&mut carry)?;
    let request = native_request;
    let output = py.detach(|| if let Some(bundle)=carry {
        run_financial_carry_v1(request,bundle).map(|(output,report,ladder)|(output,Some((report,ladder))))
            .map_err(|failure|(failure.financial,Some((failure.report,failure.ladder))))
    } else {
        run_financial_replay_v1(request).map(|output|(output,None)).map_err(|failure|(failure,None))
    });
    match output {
        Ok((output,carry)) => {
            let mut result = FinancialReplayOutputCore::adapt(
            &output.account,
            Some(&output.valuation),
            output.accepted_operations,
            Some(output.duplicate_operations),
            if output.valuation.nav.is_some() {
                "COMPLETE"
            } else {
                "UNPRICEABLE"
            },
            );
            if let Some((report,ladder))=carry {result.attach_carry(report,ladder);}
            Ok(result)
        },
        Err((failure,carry)) => {
            let error = PyValueError::new_err(failure.to_string());
            if let Some(account) = failure.account {
                let mut partial = FinancialReplayOutputCore::adapt(
                        &account,
                        None,
                        account.operation_count(),
                        None,
                        "INCOMPLETE",
                    );
                if let Some((report,ladder))=carry {partial.attach_carry(report,ladder);partial.lifecycle_status="CARRY_INCOMPLETE";}
                let partial=Py::new(py,partial)?;
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_partial", partial);
                let _ = error
                    .value(py)
                    .setattr("uncertain_operation", failure.uncertain_operation);
                let _ = error.value(py).setattr("failed_operation",failure.failed_operation);
            }
            Err(error)
        }
    }
}
