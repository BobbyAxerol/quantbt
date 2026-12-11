//! The privileged driver transports bytes; strategies keep received-only views.
use super::*;
use pyo3::types::{PyBytes, PyDict};
use quantbt_engine::{CallerStateV1, decode_checkpoint_caller_v1, encode_checkpoint_caller_v1};
const DRIVER_SCHEMA: &str = "quantbt.native_financial_feedback_driver.v1";

#[derive(serde::Serialize, serde::Deserialize)]
struct DriverState {
    horizon: i64,
    risk: Option<RiskRequestV1>,
    audit: Option<Vec<u8>>,
    done: bool,
    recorded_reports: bool,
    recorded_algorithms: bool,
    callback_submissions: Option<u64>,
    audit_was_captured: bool,
    user: CallerStateV1,
}
fn error(e: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(format!("financial checkpoint: {e}"))
}
impl FinancialFeedbackOwner {
    fn audit_identity(&self) -> PyResult<Option<Vec<u8>>> {
        self.audit
            .map(|p| {
                encode_checkpoint_caller_v1(
                    "quantbt.financial_audit_configuration.v1".into(),
                    &(
                        p.opening_at,
                        p.as_of,
                        p.profile_revision,
                        p.budget.maximum_operations(),
                        p.budget.maximum_cash_postings(),
                        p.budget.maximum_position_postings(),
                        p.budget.maximum_state_cells(),
                        p.maximum_auxiliary_rows,
                        p.page_rows,
                        p.maximum_page_cells,
                    ),
                )
                .map(|s| s.bytes().to_vec())
                .map_err(error)
            })
            .transpose()
    }
    pub(crate) fn enable_durable_checkpoints_v1(&mut self) -> PyResult<()> {
        if self.stream.is_some() {
            return Err(error("V2 stream requires its own checkpoint envelope"));
        }
        if self.done || self.failed {
            return Err(error("requires a pristine driver"));
        }
        self.session.enable_durable_checkpoints_v1().map_err(error)
    }
    pub(crate) fn durable_checkpoint_v1<'py>(
        &self,
        py: Python<'py>,
        user: CallerStateV1,
    ) -> PyResult<Bound<'py, PyBytes>> {
        if self.stream.is_some() {
            return Err(error("V2 stream requires its own checkpoint envelope"));
        }
        if self.failed {
            return Err(error("failed financial execution cannot resume"));
        }
        let driver = DriverState {
            horizon: self.horizon,
            risk: self.final_risk.clone(),
            audit: self.audit_identity()?,
            done: self.done,
            recorded_reports: self.recorded_reports,
            recorded_algorithms: self.recorded_algorithms,
            callback_submissions: self.callback_submissions,
            audit_was_captured: self.audit_observation.get().is_some(),
            user,
        };
        let caller = encode_checkpoint_caller_v1(DRIVER_SCHEMA.into(), &driver).map_err(error)?;
        let bytes = self.session.durable_checkpoint_v1(caller).map_err(error)?;
        Ok(PyBytes::new(py, &bytes))
    }
    pub(crate) fn restore_durable_checkpoint_v1<'py>(
        &mut self,
        py: Python<'py>,
        bytes: &[u8],
        schema: &str,
    ) -> PyResult<Bound<'py, PyBytes>> {
        if self.stream.is_some() {
            return Err(error("V2 stream requires its own checkpoint envelope"));
        }
        if self.done
            || self.failed
            || self.callback_submissions != Some(0)
            || self.audit_observation.get().is_some()
        {
            return Err(error("restore target driver is not pristine"));
        }
        let checkpoint = self
            .session
            .decode_durable_checkpoint_v1(bytes, DRIVER_SCHEMA)
            .map_err(error)?;
        let state: DriverState =
            decode_checkpoint_caller_v1(checkpoint.caller_state()).map_err(error)?;
        let user = CallerStateV1::new(state.user.schema().to_owned(), state.user.bytes().to_vec())
            .map_err(error)?;
        if user.schema() != schema
            || state.horizon != self.horizon
            || state.risk != self.final_risk
            || state.audit != self.audit_identity()?
            || state.recorded_reports != self.recorded_reports
            || state.recorded_algorithms != self.recorded_algorithms
            || state.done && checkpoint.frontier() != Some(self.horizon)
            || state.audit_was_captured && !state.done
        {
            return Err(error("driver/caller configuration mismatch"));
        }
        // All fallible driver checks precede the single native install. Audit
        // observations are detached again under the fresh owner when requested;
        // this never replays financial operations or calls a strategy.
        self.session
            .restore_financial_checkpoint_v1(checkpoint, DRIVER_SCHEMA)
            .map_err(error)?;
        self.done = state.done;
        self.callback_submissions = state.callback_submissions;
        self.callback_work_baseline = state.callback_submissions;
        Ok(PyBytes::new(py, user.bytes()))
    }
    pub(crate) fn pending_decision_v1(&self) -> PyResult<Option<OrderDecisionCore>> {
        if self.failed {
            return Err(error("failed driver"));
        }
        self.session
            .pending_order_decision_v1()
            .map_err(error)?
            .as_ref()
            .map(OrderDecisionCore::adapt)
            .transpose()
    }
    pub(crate) fn continuation_work_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Bound<'py, PyDict>> {
        if !self.done && !self.failed {
            return Err(PyRuntimeError::new_err(
                "continuation work is unavailable to an active financial client",
            ));
        }
        self.guard_failed_callback_publication()?;
        let d = PyDict::new(py);
        d.set_item("schema", "quantbt.financial_continuation_work.v1")?;
        let inherited = self.session.inherited_continuation_work_v1();
        d.set_item("restored", inherited.is_some())?;
        d.set_item("inherited_operations", inherited.map(|w| w.operations))?;
        d.set_item(
            "inherited_nonzero_fills",
            inherited.and_then(|w| w.nonzero_fills),
        )?;
        let commands = PyDict::new(py);
        if let Some(work) = inherited {
            macro_rules! field {($($f:ident),*)=>{$(commands.set_item(stringify!($f),work.commands.$f)?;)*};}
            field!(
                static_external,
                callback,
                algorithm,
                package,
                bar_controller,
                atomic_package
            );
        }
        d.set_item("inherited_commands", commands)?;
        d.set_item(
            "inherited_controller",
            inherited
                .and_then(|w| w.controller)
                .map(crate::financial_controller_work::FinancialBarControllerWorkCoreV1::new),
        )?;
        d.set_item(
            "parent_packet_sha256",
            inherited.map(|w| {
                w.packet_sha256
                    .iter()
                    .map(|b| format!("{b:02x}"))
                    .collect::<String>()
            }),
        )?;
        d.set_item("cumulative", Py::new(py, self.actual_work_snapshot())?)?;
        let callbacks = self
            .callback_submissions
            .and_then(|c| self.callback_work_baseline.and_then(|b| c.checked_sub(b)));
        let suffix = crate::financial_work::FinancialActualWorkCore::new(
            self.session.suffix_actual_work_snapshot_v1(),
        )
        .with_controller_work(self.session.suffix_bar_controller_work_v1())
        .replace_callback_ingress(callbacks);
        d.set_item("physical_suffix", Py::new(py, suffix)?)?;
        d.set_item(
            "audit_cache_policy",
            "recapture_retained_facts_under_fresh_owner_no_financial_replay",
        )?;
        Ok(d)
    }
}
