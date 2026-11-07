//! Financial variant of the existing feedback binding. Committed facts cannot
//! enter legacy tentative-bar retry, abort, checkpoint or dirty-strategy replay.
use crate::{financial_output::FinancialReplayOutputCore, order_output::OrderDecisionCore};
use pyo3::{
    exceptions::{PyRuntimeError, PyValueError},
    prelude::*,
};
use quantbt_engine::account::{carry::CarrySessionV1, native_currency::*, risk::*};

pub(super) struct FinancialFeedbackOwner {
    session: CarrySessionV1,
    horizon: i64,
    final_risk: Option<RiskRequestV1>,
    done: bool,
    failed: bool,
}

impl FinancialFeedbackOwner {
    pub fn new(request: &Bound<'_, PyAny>) -> PyResult<Self> {
        let (native, carry, final_risk, orders, observations) = crate::financial_replay::lower_request(request)?;
        if !orders {
            return Err(PyValueError::new_err(
                "financial feedback requires an order_bundle",
            ));
        }
        let horizon = native.valuation.as_of;
        let mut session = CarrySessionV1::new(
            native,
            carry.ok_or_else(|| PyValueError::new_err("missing order causal bundle"))?,
        )
        .map_err(|error| PyValueError::new_err(error.to_string()))?;
        if let Some(plan) = observations {
            session.enable_observations(plan).map_err(|e| PyValueError::new_err(e.to_string()))?;
        }
        session
            .enable_order_callbacks()
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(Self {
            session,
            horizon,
            final_risk,
            done: false,
            failed: false,
        })
    }

    pub fn advance(&mut self, py: Python<'_>) -> PyResult<Option<OrderDecisionCore>> {
        if self.done || self.failed {
            return Err(PyRuntimeError::new_err(
                "financial feedback is complete or failed; no replay/retry",
            ));
        }
        match py.detach(|| self.session.advance_to_order_decision(self.horizon)) {
            Ok(Some(view)) => Ok(Some(OrderDecisionCore::adapt(&view))),
            Ok(None) => {
                self.done = true;
                Ok(None)
            }
            Err(error) => {
                self.failed = true;
                Err(self.error_with_partial(py, error))
            }
        }
    }

    pub fn submit(&mut self, py: Python<'_>, commands: &Bound<'_, PyAny>) -> PyResult<()> {
        if self.done || self.failed {
            return Err(PyRuntimeError::new_err(
                "financial feedback is complete or failed",
            ));
        }
        let maximum = self
            .session
            .order_execution()
            .ok_or_else(|| PyRuntimeError::new_err("order owner has not configured"))?
            .profile()
            .maximum_commands_per_callback;
        let commands = match crate::order_request::callback_commands(commands, maximum) {
            Ok(commands) => commands,
            Err(error) => {
                self.stop_failed_callback();
                return Err(error);
            }
        };
        match py.detach(|| self.session.submit_order_commands(&commands)) {
            Ok(()) => Ok(()),
            Err(error) => {
                self.stop_failed_callback();
                Err(self.error_with_partial(py, error))
            }
        }
    }

    pub fn fail_callback(&mut self) -> PyResult<()> {
        if self.done || self.failed {
            return Err(PyRuntimeError::new_err(
                "financial feedback cannot retry a failed callback",
            ));
        }
        self.session
            .fail_order_callback()
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        self.failed = true;
        Ok(())
    }

    pub fn result(&mut self, py: Python<'_>) -> PyResult<FinancialReplayOutputCore> {
        if !self.done && !self.failed {
            return Err(PyRuntimeError::new_err(
                "actual financial result is unavailable to an active client callback",
            ));
        }
        if self.done {
            self.session.finish_observations(self.horizon)
                .map_err(|error| self.error_with_partial(py, error))?;
        }
        let valuation = if self.done {
            Some(
                self.session
                    .valuation()
                    .map_err(|error| self.error_with_partial(py, error))?,
            )
        } else {
            None
        };
        let mut output = FinancialReplayOutputCore::adapt(
            self.session.account(),
            valuation.as_ref(),
            self.session.account().operation_count(),
            None,
            if self.failed {
                "INCOMPLETE"
            } else if valuation.as_ref().is_some_and(|v| v.nav.is_some()) {
                "COMPLETE"
            } else {
                "UNPRICEABLE"
            },
        );
        output.observations = self.session.observation_history().cloned();
        output.attach_carry(
            self.session
                .finish_report_checked()
                .map_err(|error| self.error_with_partial(py, error))?,
            self.session
                .liquidity_ladder()
                .map_err(|error| self.error_with_partial(py, error))?,
        );
        if self.done {
            if let Some(request) = &self.final_risk {
                output.financial_risk = Some(
                    assess_risk_v1(
                        self.session.account(),
                        request,
                        &self
                            .session
                            .liquidity_ladder()
                            .map_err(|error| self.error_with_partial(py, error))?,
                    )
                    .map_err(|error| self.error_with_partial(py, error))?,
                );
            }
        }
        Ok(output)
    }

    fn error_with_partial(&self, py: Python<'_>, error: FinancialErrorV1) -> PyErr {
        let error = PyValueError::new_err(format!("financial order session: {error}"));
        let mut partial = FinancialReplayOutputCore::adapt(
            self.session.account(),
            None,
            self.session.account().operation_count(),
            None,
            "INCOMPLETE",
        );
        partial.observations = self.session.observation_history().cloned();
        // Error artifacts keep actual committed financial facts. Reporting
        // failures do not authorize a second strategy or execution run.
        if let Ok(ladder) = self.session.liquidity_ladder() {
            partial.attach_carry(self.session.finish_report(), ladder);
        }
        if let Ok(partial) = Py::new(py, partial) {
            let _ = error
                .value(py)
                .setattr("quantbt_financial_partial", partial);
        }
        error
    }

    fn stop_failed_callback(&mut self) {
        let _ = self.session.fail_order_callback();
        self.failed = true;
    }
}
