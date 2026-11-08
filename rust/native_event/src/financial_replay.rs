use crate::{carry_request, financial_output::FinancialReplayOutputCore, financial_request};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::carry::run_observed_financial_carry_v1;
use quantbt_engine::account::native_currency::{run_observed_financial_replay_v1, FinancialObservationPlanV1};

pub(crate) fn lower_request(
    request: &Bound<'_, PyAny>,
) -> PyResult<(
    quantbt_engine::account::native_currency::FinancialReplayRequestV1,
    Option<quantbt_engine::account::carry::CarryBundleV1>,
    Option<quantbt_engine::account::risk::RiskRequestV1>,
    bool,
    Option<FinancialObservationPlanV1>,
)> {
    let component = crate::financial_transport::component(request)?;
    let request = &component;
    let mut carry = carry_request::lower(request)?;
    let native = financial_request::lower(request)?;
    crate::product_request::merge(request, &native.valuation, &mut carry)?;
    let risk = crate::risk_request::lower(request, &native.valuation, &native.plan)?;
    let initial = crate::order_request::initial_risk(request, &native)?;
    let has_orders = crate::order_request::merge(request, &native, initial.as_ref(), &mut carry)?;
    let observations = crate::financial_observations::lower(request, native.valuation.as_of)?;
    Ok((native, carry, risk, has_orders, observations))
}

#[pyfunction]
pub(crate) fn run_financial_account_v1(
    py: Python<'_>,
    request: &Bound<'_, PyAny>,
) -> PyResult<FinancialReplayOutputCore> {
    let (request, carry, risk_request, _, observations) = lower_request(request)?;
    let output = py.detach(|| {
        let executed = if let Some(bundle) = carry {
            run_observed_financial_carry_v1(request, bundle, observations)
                .map(|(output, report, ladder)| (output, Some((report, ladder))))
                .map_err(|failure| (failure.financial, Some((failure.report, failure.ladder))))
        } else {
            run_observed_financial_replay_v1(request, observations)
                .map(|output| (output, None))
                .map_err(|failure| (failure, None))
        };
        executed.map(|(output, carry)| {
            let ladder = carry
                .as_ref()
                .map_or(&[][..], |(_, ladder)| ladder.as_slice());
            let risk = risk_request.as_ref().map(|request| {
                quantbt_engine::account::risk::assess_risk_v1(&output.account, request, ladder)
            });
            (output, carry, risk)
        })
    });
    match output {
        Ok((output, carry, risk)) => {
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
            result.observations = output.observations;
            if let Some((report, ladder)) = carry {
                result.attach_carry(report, ladder);
            }
            match risk {
                Some(Ok(risk)) => result.financial_risk = Some(risk),
                Some(Err(error)) => {
                    let error = PyValueError::new_err(format!(
                        "risk assessment failed after financial replay: {error}"
                    ));
                    let _ = error
                        .value(py)
                        .setattr("quantbt_financial_partial", Py::new(py, result)?);
                    return Err(error);
                }
                None => (),
            }
            Ok(result)
        }
        Err((failure, carry)) => {
            let error = PyValueError::new_err(failure.to_string());
            if let Some(account) = failure.account {
                let mut partial = FinancialReplayOutputCore::adapt(
                    &account,
                    None,
                    account.operation_count(),
                    None,
                    "INCOMPLETE",
                );
                partial.observations = failure.observations;
                if let Some((report, ladder)) = carry {
                    partial.attach_carry(report, ladder);
                    partial.lifecycle_status = "CARRY_INCOMPLETE";
                }
                let partial = Py::new(py, partial)?;
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_partial", partial);
                let _ = error
                    .value(py)
                    .setattr("uncertain_operation", failure.uncertain_operation);
                let _ = error
                    .value(py)
                    .setattr("failed_operation", failure.failed_operation);
            }
            Err(error)
        }
    }
}
