//! Financial variant of the existing feedback binding. Committed facts cannot
//! enter legacy tentative-bar retry, abort, checkpoint or dirty-strategy replay.
use crate::{
    financial_output::FinancialReplayOutputCore, financial_stream::ImportedFinancialBoundaryV1,
    order_output::OrderDecisionCore,
};
use pyo3::{
    exceptions::{PyRuntimeError, PyValueError},
    prelude::*,
    types::PyDict,
};
use quantbt_engine::account::{
    carry::{
        CarrySessionV1, ImportedFxBoundaryV1, ImportedProductBoundaryV1, OrderFeedbackDeliveryV1,
    },
    native_currency::*,
    risk::*,
};
use quantbt_engine::{
    account::carry::CarryActionV1,
    orders::execution_v1::{OrderActionV1, OrderCommandKindV1, OrderDemandV1},
};
mod checkpoint;
mod stream;

pub(super) const SEQUENTIAL_FEEDBACK: &str = "SEQUENTIAL_FEEDBACK";
pub(super) const SEALED_BATCH_FEEDBACK: &str = "SEALED_BATCH_FEEDBACK";

pub(super) fn delivery_policy(mode: Option<&str>) -> PyResult<OrderFeedbackDeliveryV1> {
    match mode {
        None => Ok(OrderFeedbackDeliveryV1::Legacy),
        Some(SEQUENTIAL_FEEDBACK) => Ok(OrderFeedbackDeliveryV1::Sequential),
        Some(SEALED_BATCH_FEEDBACK) => Ok(OrderFeedbackDeliveryV1::SealedBatch),
        Some(_) => Err(PyValueError::new_err("unknown financial feedback policy")),
    }
}

pub(super) struct FinancialFeedbackOwner {
    stream: Option<crate::financial_stream::FinancialStreamDriverV2>,
    root_driver_policy: Option<[u8; 32]>,
    audit: Option<crate::financial_audit_request::FinancialAuditPlanV1>,
    audit_observation: std::sync::OnceLock<crate::financial_audit::FinancialAuditObservationV1>,
    callback_submissions: Option<u64>,
    callback_work_baseline: Option<u64>,
    session: CarrySessionV1,
    feedback_delivery: OrderFeedbackDeliveryV1,
    horizon: i64,
    final_risk: Option<RiskRequestV1>,
    committed_stream_risk: bool,
    recorded_order_risk: bool,
    joint_order_risk: bool,
    done: bool,
    failed: bool,
    recorded_reports: bool,
    recorded_algorithms: bool,
}

impl FinancialFeedbackOwner {
    fn qualify_capital_resource_read(&self) -> PyResult<()> {
        if self.done
            || self.failed
            || !self.committed_stream_risk
            || self.feedback_delivery != OrderFeedbackDeliveryV1::Sequential
            || self.stream.as_ref().is_none_or(|stream| {
                stream.metadata.execution_source != "native" || stream.imported.is_some()
            })
        {
            return Err(PyRuntimeError::new_err(
                "capital resources require the active native committed-risk stream",
            ));
        }
        Ok(())
    }

    pub(super) fn received_nav_at_pending_decision(
        &self,
        py: Python<'_>,
        expected_decision_id: u64,
        expected_event_id: u64,
    ) -> PyResult<Option<f64>> {
        self.qualify_capital_resource_read()?;
        py.detach(|| {
            self.session
                .received_nav_at_pending_decision_v1(expected_decision_id, expected_event_id)
        })
        .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    /// Controller-only committed snapshot, separate from the delivered client view.
    pub(super) fn capital_resources_at_pending_decision<'py>(
        &self,
        py: Python<'py>,
        expected_decision_id: u64,
        expected_event_id: u64,
        include_received: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        self.qualify_capital_resource_read()?;
        let snapshot = py
            .detach(|| {
                self.session.capital_resources_at_pending_decision_v1(
                    expected_decision_id,
                    expected_event_id,
                    include_received,
                )
            })
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        let working_orders: Vec<_> = snapshot
            .working_orders
            .into_iter()
            .map(|row| {
                (
                    row.order_id,
                    row.revision_id,
                    row.symbol,
                    row.working_lots,
                    row.reduce_only,
                    row.reservation_id,
                    row.reserved_count,
                )
            })
            .collect();
        let out = PyDict::new(py);
        let schema = if include_received {
            "quantbt.mac.capital_resources.v2"
        } else {
            "quantbt.mac.capital_resources.v1"
        };
        out.set_item("schema", schema)?;
        out.set_item("decision_id", snapshot.decision_id)?;
        out.set_item("event_id", snapshot.event_id)?;
        out.set_item("received_at", snapshot.received_at)?;
        out.set_item("microstep", snapshot.microstep)?;
        out.set_item("account", snapshot.account)?;
        out.set_item("currency", 0)?;
        out.set_item("account_generation", snapshot.account_generation)?;
        out.set_item(
            "last_committed_operation",
            snapshot.last_committed_operation,
        )?;
        out.set_item("last_available_at", snapshot.last_available_at)?;
        out.set_item("balances", snapshot.balances.to_vec())?;
        out.set_item("positions", snapshot.positions)?;
        out.set_item("working_orders", working_orders)?;
        out.set_item("nav", snapshot.nav)?;
        out.set_item("eligible_collateral", snapshot.eligible_collateral)?;
        out.set_item("initial_margin", snapshot.initial_margin)?;
        out.set_item("maintenance_margin", snapshot.maintenance_margin)?;
        out.set_item("completion_headroom", snapshot.completion_headroom)?;
        out.set_item(
            "risk_status",
            if snapshot.nav.is_some()
                && snapshot.eligible_collateral.is_some()
                && snapshot.completion_headroom.is_some()
            {
                "QUALIFIED"
            } else {
                "UNAVAILABLE"
            },
        )?;
        if let Some(known) = snapshot.received {
            let received = PyDict::new(py);
            received.set_item("exposed_instruments", known.exposed_instruments)?;
            received.set_item("unacknowledged_orders", known.unacknowledged_orders)?;
            received.set_item("nav", known.nav)?;
            received.set_item("margin", known.margin)?;
            received.set_item("headroom", known.headroom)?;
            out.set_item("received_policy", received)?;
        }
        Ok(out)
    }

    pub(super) fn binance_ioc_receipt_sha256(
        &self,
        maintenance_event_id: u64,
    ) -> PyResult<Option<String>> {
        if self.stream.is_none() {
            return Err(PyRuntimeError::new_err(
                "Binance IOC receipt requires a financial input stream",
            ));
        }
        self.session
            .binance_ioc_receipt_sha256_v1(maintenance_event_id)
            .map(|receipt| receipt.map(|bytes| crate::financial_stream::hex(&bytes)))
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    pub fn new(
        request: &Bound<'_, PyAny>,
        feedback_delivery: OrderFeedbackDeliveryV1,
    ) -> PyResult<Self> {
        Self::new_owner(request, None, None, feedback_delivery)
    }

    fn new_owner(
        request: &Bound<'_, PyAny>,
        stream_source: Option<&str>,
        imported: Option<&ImportedFinancialBoundaryV1>,
        feedback_delivery: OrderFeedbackDeliveryV1,
    ) -> PyResult<Self> {
        #[cfg(feature = "runtime-profiling")]
        quantbt_engine::runtime_profile::reset();
        let crate::financial_replay::LoweredFinancialRequestV1 {
            financial: native,
            mut carry,
            risk: final_risk,
            committed_stream_risk,
            recorded_order_risk,
            joint_order_risk,
            has_orders: orders,
            observations,
            audit,
        } = crate::financial_replay::lower_request(
            request,
            imported.and_then(|boundary| boundary.working_book()),
            stream_source.is_some(),
        )?;
        if feedback_delivery == OrderFeedbackDeliveryV1::Legacy
            && carry.as_ref().is_some_and(|bundle| bundle.events.iter().any(|event| {
                matches!(&event.action, CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec))
                    if spec.fidelity.is_modeled_path())
            }))
        {
            return Err(PyValueError::new_err("modeled BAR path requires explicit causal feedback delivery"));
        }
        if let Some(boundary) = imported {
            stream::validate_receipt_only(
                audit.as_ref(),
                carry.as_ref(),
                &native.operations,
                boundary,
            )?;
            let bundle = carry
                .as_mut()
                .ok_or_else(|| PyValueError::new_err("missing order causal bundle"))?;
            boundary
                .attach_receipts(bundle, &native.operations)
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
            boundary
                .validate_inputs(
                    &native.operations,
                    carry
                        .as_ref()
                        .map_or(&[], |bundle| bundle.events.as_slice()),
                )
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
        }
        if committed_stream_risk
            && (stream_source != Some("native")
                || final_risk.is_none()
                || !carry.as_ref().is_some_and(|bundle| {
                    bundle.events.iter().any(|event| {
                        matches!(
                            &event.action,
                            CarryActionV1::Order(OrderActionV1::ConfigureRiskObservationsV2(_))
                        )
                    })
                }))
        {
            return Err(PyValueError::new_err(
                "committed risk reporting requires a native stream with live V2 order risk and an explicit report",
            ));
        }
        if recorded_order_risk && stream_source.is_some_and(|source| source != "recorded_reports") {
            return Err(PyValueError::new_err(
                "recorded order risk requires the recorded_reports stream source",
            ));
        }
        if !orders
            && (stream_source.is_none() || feedback_delivery != OrderFeedbackDeliveryV1::Legacy)
        {
            return Err(PyValueError::new_err(
                "financial feedback requires an order_bundle",
            ));
        }
        let horizon = native.valuation.as_of;
        let recorded_reports = recorded_order_risk
            || carry.as_ref().is_some_and(|bundle| {
                bundle.events.iter().any(|row| {
                    matches!(
                        &row.action,
                        CarryActionV1::Order(
                            OrderActionV1::ObservedReport { .. }
                                | OrderActionV1::ObservedCorrectionGroup(_)
                                | OrderActionV1::ObservedCorrectionBatch(_)
                        )
                    )
                })
            });
        let recorded_algorithms = recorded_reports
            && carry.as_ref().is_some_and(|bundle| {
                bundle.events.iter().any(|row| {
                    matches!(
                        &row.action,
                        CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(_))
                    )
                })
            });
        let (recorded_reports, recorded_algorithms) = if let Some(source) = stream_source {
            stream::check_source(carry.as_ref(), source)?;
            let recorded = source == "recorded_reports";
            (
                recorded,
                recorded
                    && carry.as_ref().is_some_and(|bundle| {
                        bundle.events.iter().any(|row| {
                            matches!(
                                &row.action,
                                CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(_))
                            )
                        })
                    }),
            )
        } else {
            (recorded_reports, recorded_algorithms)
        };
        let observation_configuration = if stream_source.is_some() {
            Some(stream::observation_hash(&observations)?)
        } else {
            None
        };
        let root_driver_policy = stream_source
            .map(|source| {
                stream::policy_identity(
                    &final_risk,
                    &audit,
                    observation_configuration,
                    (orders, recorded_algorithms),
                    source,
                    committed_stream_risk,
                    feedback_delivery,
                )
            })
            .transpose()?;
        let carry = carry.ok_or_else(|| PyValueError::new_err("missing order causal bundle"))?;
        let mut session = match imported.and_then(|boundary| boundary.fx.as_ref()) {
            Some(boundary) => CarrySessionV1::new_importing_fx(native, carry, boundary),
            None => CarrySessionV1::new(native, carry),
        }
        .map_err(|error| PyValueError::new_err(error.to_string()))?;
        if let Some(boundary) = imported {
            boundary
                .products
                .activate_claims(&mut session)
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
            session
                .bind_spent_identities(std::sync::Arc::clone(&boundary.spent))
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
        }
        if let Some(plan) = observations {
            session
                .enable_budgeted_observations(plan)
                .map_err(|e| PyValueError::new_err(e.to_string()))?;
        }
        if orders {
            session
                .enable_order_callbacks()
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
        }
        Ok(Self {
            stream: None,
            root_driver_policy,
            audit,
            audit_observation: std::sync::OnceLock::new(),
            callback_submissions: Some(0),
            callback_work_baseline: Some(0),
            session,
            feedback_delivery,
            horizon,
            final_risk,
            committed_stream_risk,
            recorded_order_risk,
            joint_order_risk,
            done: false,
            failed: false,
            recorded_reports,
            recorded_algorithms,
        })
    }

    pub fn advance(&mut self, py: Python<'_>) -> PyResult<Option<OrderDecisionCore>> {
        if self.done || self.failed {
            return Err(PyRuntimeError::new_err(
                "financial feedback is complete or failed; no replay/retry",
            ));
        }
        let advanced = py.detach(|| match &self.stream {
            Some(stream) => self
                .session
                .advance_financial_input_stream_with_feedback_v2(
                    &stream.input,
                    self.horizon,
                    self.feedback_delivery,
                ),
            None => self
                .session
                .advance_to_order_decision_with_feedback(self.horizon, self.feedback_delivery),
        });
        match advanced {
            Ok(Some(view)) => OrderDecisionCore::adapt(&view).map(Some),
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
        // Observe the submitted tuple before decoding or boundary rejection.
        // A non-tuple has no certified element cardinality, never a guessed 0.
        self.callback_submissions =
            crate::financial_work::observe_callback_tuple(self.callback_submissions, commands);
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
        if self.recorded_reports
            && commands.iter().any(|command| match &command.kind {
                OrderCommandKindV1::Place(intent) => {
                    !matches!(intent.demand, OrderDemandV1::Lots(_))
                }
                OrderCommandKindV1::Amend { total, .. } => !matches!(total, OrderDemandV1::Lots(_)),
                OrderCommandKindV1::Cancel { .. } => false,
            })
        {
            self.stop_failed_callback();
            return Err(PyValueError::new_err(
                "recorded reports require lots-based callback commands; no funds reserved",
            ));
        }
        if self.recorded_algorithms
            && !crate::order_request::recorded_algorithm_callbacks_permitted(&commands)
        {
            self.stop_failed_callback();
            return Err(PyValueError::new_err(
                "recorded algorithm v2 callback requires GTC/GTD lots without post-only; no funds reserved",
            ));
        }
        if let Some(boundary) = self
            .stream
            .as_ref()
            .and_then(|stream| stream.imported.as_ref())
        {
            if !commands.is_empty() && self.audit.is_some_and(|plan| plan.modeled_terminal_handoff)
            {
                return Err(PyValueError::new_err(
                    "imported modeled terminal owner accepts only already-booked client receipts",
                ));
            }
            boundary
                .products
                .validate_callback(&self.session, &commands)
                .map_err(|error| PyValueError::new_err(error.to_string()))?;
        }
        match py.detach(|| self.session.submit_order_commands(&commands)) {
            Ok(()) => Ok(()),
            Err(error) => {
                let private = self.session.modeled_suffix_callback_partial_is_private();
                self.stop_failed_callback();
                Err(if private {
                    PyValueError::new_err(format!("financial order session: {error}"))
                } else {
                    self.error_with_partial(py, error)
                })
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
        self.guard_failed_callback_publication()?;
        if self.done
            && self
                .stream
                .as_ref()
                .is_none_or(|stream| stream.metadata.finalized)
        {
            self.check_bar_finalization()?;
            self.session
                .finish_observations(self.horizon)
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
        output.modeled_bar_path_fills = self
            .session
            .modeled_bar_path_fills_v1()
            .map_err(|error| self.error_with_partial(py, error))?;
        output.modeled_bar_funding_episodes =
            self.session.modeled_bar_funding_episodes_v1(self.horizon);
        output.attach_carry(
            self.session
                .finish_report_checked()
                .map_err(|error| self.error_with_partial(py, error))?,
            self.session
                .liquidity_ladder()
                .map_err(|error| self.error_with_partial(py, error))?,
        );
        if self.done
            && let Some(request) = &self.final_risk
        {
            let committed =
                self.committed_stream_risk || self.recorded_order_risk || self.joint_order_risk;
            let risk = if committed {
                self.session.assess_committed_order_risk_v2(request)
            } else {
                assess_risk_v1(
                    self.session.account(),
                    request,
                    &self
                        .session
                        .liquidity_ladder()
                        .map_err(|error| self.error_with_partial(py, error))?,
                )
            };
            output.financial_risk = Some(risk.map_err(|error| self.error_with_partial(py, error))?);
            output.financial_risk_uses_committed_prices = committed;
        }
        #[cfg(feature = "runtime-profiling")]
        quantbt_engine::runtime_profile::dump();
        output.actual_work = self.actual_work_snapshot();
        output.stream_observation = self.stream_observation_v2();
        if let Some((plan, observed)) = self.audit_observation()
            && let Err(reason) = output.attach_audit(plan, observed)
        {
            // A failed callback's original error stays primary in the
            // frontend. Its incomplete owner still exposes retained facts.
            if self.done && !self.failed {
                let error = PyValueError::new_err(format!(
                    "financial audit required output failed after committed execution: {reason}"
                ));
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_audit_error", reason);
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_partial", Py::new(py, output)?);
                return Err(error);
            }
        }
        Ok(output)
    }

    fn check_bar_finalization(&self) -> PyResult<()> {
        if self.feedback_delivery == OrderFeedbackDeliveryV1::Legacy {
            return Ok(());
        }
        self.session
            .require_bar_cancel_publication_for_finalization(self.horizon)
            .map_err(|error| PyValueError::new_err(error.to_string()))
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
        partial.modeled_bar_path_fills = self.session.modeled_bar_path_fills_v1().ok().flatten();
        partial.modeled_bar_funding_episodes =
            self.session.modeled_bar_funding_episodes_v1(self.horizon);
        partial.actual_work = self.actual_work_snapshot();
        partial.stream_observation = self.stream_observation_v2();
        // Error artifacts keep actual committed financial facts. Reporting
        // failures do not authorize a second strategy or execution run.
        if let Ok(ladder) = self.session.liquidity_ladder() {
            partial.attach_carry(self.session.finish_report(), ladder);
        }
        if let Some((plan, observed)) = self.audit_observation()
            && let Err(reason) = partial.attach_audit(plan, observed)
        {
            let _ = error
                .value(py)
                .setattr("quantbt_financial_audit_error", reason);
        }
        partial.actual_work = self.actual_work_snapshot();
        if let Ok(partial) = Py::new(py, partial) {
            let _ = error
                .value(py)
                .setattr("quantbt_financial_partial", partial);
        }
        error
    }

    fn audit_observation(
        &self,
    ) -> Option<(
        crate::financial_audit_request::FinancialAuditPlanV1,
        crate::financial_audit::FinancialAuditObservationV1,
    )> {
        if !self.done && !self.failed {
            return None;
        }
        let recorded_stream = self
            .stream
            .as_ref()
            .is_some_and(|stream| stream.metadata.execution_source == "recorded_reports");
        self.audit.map(|plan| {
            (
                plan,
                self.audit_observation
                    .get_or_init(|| plan.observe_session(&self.session, recorded_stream))
                    .clone(),
            )
        })
    }

    fn stop_failed_callback(&mut self) {
        let _ = self.session.fail_order_callback();
        self.failed = true;
    }

    fn guard_failed_callback_publication(&self) -> PyResult<()> {
        if self
            .session
            .order_execution()
            .is_some_and(|order| order.callback_failed())
            && self.session.modeled_suffix_callback_partial_is_private()
        {
            return Err(PyRuntimeError::new_err(
                "failed callback partial requires the modeled BAR publication",
            ));
        }
        Ok(())
    }

    pub fn actual_work_snapshot(&self) -> crate::financial_work::FinancialActualWorkCore {
        crate::financial_work::FinancialActualWorkCore::new(self.session.actual_work_snapshot())
            .with_controller_work(self.session.bar_controller_actual_work_snapshot())
            .replace_callback_ingress(self.callback_submissions)
    }

    pub fn completed_actual_work_snapshot(
        &self,
    ) -> PyResult<crate::financial_work::FinancialActualWorkCore> {
        if !work_snapshot_readable(self.done, self.failed) {
            return Err(PyRuntimeError::new_err(
                "actual work is unavailable to an active financial client",
            ));
        }
        self.guard_failed_callback_publication()?;
        Ok(self.actual_work_snapshot())
    }
}

fn work_snapshot_readable(done: bool, failed: bool) -> bool {
    done || failed
}

#[cfg(test)]
mod work_rights_tests {
    use super::*;

    #[test]
    fn work_snapshot_never_reveals_active_unreceived_execution_facts() {
        assert!(!work_snapshot_readable(false, false));
        assert!(work_snapshot_readable(true, false));
        assert!(work_snapshot_readable(false, true));
        assert!(work_snapshot_readable(true, true));
    }
}
