//! Optional owned facts from the actual completed/failed native owner. This is
//! not a trade/PnL reducer, checkpoint, account replay or action-close oracle.
use crate::{
    financial_audit_account::FinancialAccountPagesV1, financial_audit_carry::FinancialCarryPagesV1,
    financial_audit_request::FinancialAuditPlanV1,
};
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyBytes, PyDict},
};
use quantbt_engine::{
    account::{
        carry::{CarryAuditCaptureV1, CarryAuditSnapshotV1, CarrySessionV1},
        native_currency::{FinancialAccountV1, FinancialAuditCaptureV1, FinancialAuditSnapshotV1},
    },
    orders::execution_v1::package_output::PackageExecutionOutputV1,
};
use std::sync::Arc;

type AccountCapture = Result<Arc<FinancialAuditSnapshotV1>, String>;
type CarryCapture = Result<Arc<CarryAuditSnapshotV1>, String>;
pub(crate) type WorkingOrderHandoffTuple<'py> = (
    Bound<'py, PyBytes>,
    Vec<u64>,
    Vec<u64>,
    Vec<(u64, Option<u64>, Option<u32>)>,
);
pub(crate) type FundingHandoffTuple<'py> = (Bound<'py, PyBytes>, Vec<(u64, u32)>);
pub(crate) type ProductLifecycleHandoffTuple<'py> = (Bound<'py, PyBytes>, Vec<(u64, Vec<u32>)>);
pub(crate) type FundingFixingAnchorsV1 = (u64, u64, i64, Vec<(u64, u64)>);

#[derive(Clone)]
pub(crate) struct FinancialAuditObservationV1 {
    account: AccountCapture,
    revised: Option<AccountCapture>,
    carry: Option<CarryCapture>,
    clock: Option<Result<Arc<quantbt_engine::account::carry::FinancialExecutionClockV2>, String>>,
}

pub(crate) struct FinancialAuditOutputV1 {
    revised: Option<Box<FinancialAuditOutputV1>>,
    plan: FinancialAuditPlanV1,
    request_status: &'static str,
    observed: FinancialAuditObservationV1,
    account: Result<FinancialAccountPagesV1, String>,
    carry: Option<Result<FinancialCarryPagesV1, String>>,
}

impl FinancialAuditPlanV1 {
    pub(crate) fn observe_account(
        self,
        account: &FinancialAccountV1,
    ) -> FinancialAuditObservationV1 {
        let captured = account
            .capture_audit_snapshot(self.as_of, self.budget)
            .map_err(|e| e.to_string())
            .and_then(|capture| match capture {
                FinancialAuditCaptureV1::Complete(snapshot) => Ok(Arc::new(snapshot)),
                FinancialAuditCaptureV1::Omitted { .. } => {
                    Err("requested financial audit was omitted by retention".into())
                }
            });
        FinancialAuditObservationV1 {
            account: captured,
            revised: account
                .capture_revised_audit_snapshot_v1(self.as_of, self.budget)
                .map_err(|e| e.to_string())
                .map(|capture| {
                    capture.map(|capture| match capture {
                        FinancialAuditCaptureV1::Complete(snapshot) => Ok(Arc::new(snapshot)),
                        FinancialAuditCaptureV1::Omitted { .. } => {
                            Err("revised audit omitted".into())
                        }
                    })
                })
                .unwrap_or_else(|e| Some(Err(e))),
            carry: None,
            clock: None,
        }
    }

    pub(crate) fn observe_session(
        self,
        session: &CarrySessionV1,
        recorded_stream: bool,
    ) -> FinancialAuditObservationV1 {
        let mut captured = self.observe_account(session.account());
        captured.carry = Some(
            session
                .capture_audit_dependencies(self.as_of, self.maximum_auxiliary_rows)
                .map_err(|e| e.to_string())
                .and_then(|capture| match capture {
                    CarryAuditCaptureV1::Complete(snapshot) => Ok(Arc::new(snapshot)),
                    CarryAuditCaptureV1::Omitted { .. } => {
                        Err("requested carry audit was omitted by retention".into())
                    }
                }),
        );
        let remaining = captured
            .carry
            .as_ref()
            .and_then(|value| value.as_ref().ok())
            .map_or(0, |value| {
                self.maximum_auxiliary_rows.saturating_sub(value.rows())
            });
        let clock = if self.modeled_working_handoff {
            session.capture_execution_clock_with_modeled_working_v1(self.as_of, remaining)
        } else if self.modeled_terminal_handoff {
            session.capture_execution_clock_with_modeled_handoff_v1(self.as_of, remaining)
        } else if self.modeled_action_receipts {
            session.capture_execution_clock_with_modeled_receipts_v1(self.as_of, remaining)
        } else if recorded_stream {
            session.capture_execution_clock_with_recorded_stream_v1(
                self.opening_at,
                self.as_of,
                remaining,
            )
        } else {
            session.capture_execution_clock_v2(self.as_of, remaining)
        };
        captured.clock = Some(clock.map_err(|error| error.to_string()).and_then(|value| {
            value
                .map(Arc::new)
                .ok_or_else(|| "actual financial clock omitted by retention".into())
        }));
        captured
    }
}

impl FinancialAuditOutputV1 {
    pub(crate) fn capture(
        plan: FinancialAuditPlanV1,
        observed: FinancialAuditObservationV1,
        packages: Option<&[PackageExecutionOutputV1]>,
        request_status: &'static str,
    ) -> Self {
        let revised = observed.revised.clone().map(|account| {
            Box::new(Self::capture(
                plan,
                FinancialAuditObservationV1 {
                    account,
                    revised: None,
                    carry: None,
                    clock: None,
                },
                None,
                request_status,
            ))
        });
        let account = observed.account.clone().and_then(|snapshot| {
            FinancialAccountPagesV1::capture(snapshot).map_err(|e| e.to_string())
        });
        let carry = observed.carry.clone().map(|result| result.and_then(|snapshot| {
            if packages.is_none() && snapshot.execution_links().is_some() {
                return Err("configured native order output is unavailable; no empty membership substitute".into());
            }
            FinancialCarryPagesV1::capture(snapshot, packages.unwrap_or(&[]), plan.maximum_auxiliary_rows).map_err(|e| e.to_string())
        }));
        Self {
            revised,
            plan,
            observed,
            account,
            carry,
            request_status,
        }
    }

    pub(crate) fn complete(&self) -> bool {
        self.account.is_ok() && self.carry.as_ref().is_none_or(Result::is_ok)
    }

    pub(crate) fn revised(&self) -> Option<&Self> {
        self.revised.as_deref()
    }

    fn expiry_state_only(&self) -> bool {
        self.request_status == "UNPRICEABLE"
            && self.complete()
            && self
                .observed
                .clock
                .as_ref()
                .and_then(|value| value.as_ref().ok())
                .is_some_and(|clock| {
                    clock.complete_owner
                        && clock
                            .product_lifecycle
                            .as_ref()
                            .is_some_and(|row| row.has_unbooked_expiry())
                })
    }

    fn action_clock(&self) -> Option<&quantbt_engine::account::carry::FinancialExecutionClockV2> {
        self.observed
            .clock
            .as_ref()?
            .as_ref()
            .ok()
            .map(Arc::as_ref)
            .filter(|clock| {
                clock.complete_owner
                    && (self.request_status == "COMPLETE" || self.expiry_state_only())
            })
    }

    pub(crate) fn actual_clock_metadata_v2<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.observed
            .clock
            .as_ref()
            .map(|value| {
                crate::financial_clock::metadata(
                    py,
                    value,
                    self.request_status,
                    self.plan.maximum_auxiliary_rows,
                    self.expiry_state_only(),
                )
            })
            .transpose()
    }

    pub(crate) fn action_receipt_frontier_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.action_clock().map_or(Ok(None), |clock| {
            crate::financial_clock::action_receipt_frontier_v1(py, clock)
        })
    }

    pub(crate) fn terminal_order_feedback_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<(Bound<'py, pyo3::types::PyBytes>, Vec<u64>)> {
        let clock = self.action_clock()?;
        let feedback = clock.terminal_order_feedback.as_ref()?;
        Some((
            pyo3::types::PyBytes::new(py, &feedback.encode()?),
            feedback.pending_event_ids().collect(),
        ))
    }

    pub(crate) fn working_order_handoff_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<WorkingOrderHandoffTuple<'py>> {
        let clock = self.action_clock()?;
        if let Some(handoff) = clock.modeled_working_order_handoff.as_ref() {
            return Some((
                pyo3::types::PyBytes::new(py, &handoff.encode()?),
                handoff.book.feedback.pending_event_ids().collect(),
                handoff.working_ids().collect(),
                handoff.scheduled_owners(),
            ));
        }
        let handoff = clock.working_order_handoff.as_ref()?;
        Some((
            pyo3::types::PyBytes::new(py, &handoff.encode()?),
            handoff.feedback.pending_event_ids().collect(),
            handoff.working_ids().collect(),
            handoff.scheduled_owners(),
        ))
    }

    pub(crate) fn correction_handoff_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<Bound<'py, pyo3::types::PyBytes>> {
        let clock = self.action_clock()?;
        Some(pyo3::types::PyBytes::new(
            py,
            &clock.correction_handoff.as_ref()?.encode()?,
        ))
    }

    pub(crate) fn funding_handoff_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<FundingHandoffTuple<'py>> {
        let clock = self.action_clock()?;
        let handoff = clock.funding_handoff.as_ref()?;
        Some((
            pyo3::types::PyBytes::new(py, &handoff.encode()?),
            handoff.scheduled_owners()?,
        ))
    }

    pub(crate) fn funding_fixing_anchors_v1(&self) -> Option<FundingFixingAnchorsV1> {
        let clock = self.action_clock()?;
        Some((
            clock.account_owner,
            clock.account_generation,
            clock.observed_at,
            clock.funding_fixing_anchors.clone()?,
        ))
    }

    pub(crate) fn product_lifecycle_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<ProductLifecycleHandoffTuple<'py>> {
        let clock = self.action_clock()?;
        let handoff = clock.product_lifecycle.as_ref()?;
        Some((
            pyo3::types::PyBytes::new(py, &handoff.encode()?),
            handoff.scheduled_owners(),
        ))
    }

    pub(crate) fn terminal_correction_orders_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<(Bound<'py, pyo3::types::PyBytes>, Vec<u64>)> {
        let clock = self.action_clock()?;
        let handoff = clock.terminal_correction_orders.as_ref()?;
        Some((
            pyo3::types::PyBytes::new(py, &handoff.encode()?),
            handoff.feedback.pending_event_ids().collect(),
        ))
    }

    pub(crate) fn actual_clock_page_v2<'py>(
        &self,
        py: Python<'py>,
        section: &Bound<'py, PyAny>,
        start: &Bound<'py, PyAny>,
        limit: &Bound<'py, PyAny>,
        cells: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let (section, start, limit, cells) = crate::financial_audit_request::page_arguments(
            section, start, limit, cells, self.plan,
        )?;
        let value = self
            .observed
            .clock
            .as_ref()
            .ok_or_else(|| PyValueError::new_err("actual financial clock not captured"))?
            .as_ref()
            .map_err(|reason| PyValueError::new_err(reason.clone()))?;
        crate::financial_clock::page(py, value, &section, start, limit, cells)
    }

    pub(crate) fn failure_reason(&self) -> String {
        [
            self.account.as_ref().err().map(|s| format!("account: {s}")),
            self.revised
                .as_ref()
                .filter(|r| !r.complete())
                .map(|r| format!("revised: {}", r.failure_reason())),
            self.carry
                .as_ref()
                .and_then(|c| c.as_ref().err())
                .map(|s| format!("carry/package: {s}")),
        ]
        .into_iter()
        .flatten()
        .collect::<Vec<_>>()
        .join("; ")
    }

    pub(crate) fn metadata<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let output = PyDict::new(py);
        output.set_item("schema", "quantbt.financial-audit.v1")?;
        output.set_item("schema_version", 1_u32)?;
        output.set_item(
            "capture_status",
            if self.complete() {
                "COMPLETE"
            } else {
                "PARTIAL"
            },
        )?;
        output.set_item("financial_status", self.request_status)?;
        output.set_item(
            "scope",
            "retained_committed_facts_only_not_action_completion",
        )?;
        output.set_item("declared_opening_at", self.plan.opening_at)?;
        output.set_item("requested_as_of", self.plan.as_of)?;
        output.set_item("profile_revision", self.plan.profile_revision)?;
        let limits = PyDict::new(py);
        limits.set_item("page_rows", self.plan.page_rows)?;
        limits.set_item("maximum_page_cells", self.plan.maximum_page_cells)?;
        output.set_item("page_limits", limits)?;
        let groups = PyDict::new(py);
        let sections = PyDict::new(py);
        for (group, state, error) in [
            (
                "account",
                if self.account.is_ok() {
                    "COMPLETE"
                } else {
                    "FAILED"
                },
                self.account.as_ref().err(),
            ),
            (
                "carry_package",
                match &self.carry {
                    None => "NOT_APPLICABLE",
                    Some(Ok(_)) => "COMPLETE",
                    Some(Err(_)) => "FAILED",
                },
                self.carry.as_ref().and_then(|c| c.as_ref().err()),
            ),
        ] {
            let value = PyDict::new(py);
            value.set_item("status", state)?;
            value.set_item("reason", error)?;
            groups.set_item(group, value)?;
        }
        if let Ok(snapshot) = &self.observed.account {
            output.set_item("account_owner", snapshot.owner())?;
            output.set_item("account_generation", snapshot.generation())?;
            output.set_item(
                "last_committed_operation",
                snapshot.last_committed_operation(),
            )?;
            output.set_item("last_available_at", snapshot.last_available_at())?;
            output.set_item(
                "original_nonzero_fill_count",
                snapshot.original_nonzero_fill_count(),
            )?;
        }
        if let Ok(account) = &self.account {
            for (name, rows) in account.sections() {
                sections.set_item(name, rows)?;
            }
        }
        if let Some(Ok(carry)) = &self.carry {
            for (name, rows) in carry.sections() {
                sections.set_item(name, rows)?;
            }
        }
        if let Some(Ok(carry)) = &self.observed.carry {
            output.set_item("carry_account_owner", carry.account_owner())?;
            output.set_item("carry_account_generation", carry.account_generation())?;
        }
        output.set_item("groups", groups)?;
        output.set_item("sections", sections)?;
        Ok(output)
    }

    pub(crate) fn page<'py>(
        &self,
        py: Python<'py>,
        section: &Bound<'py, PyAny>,
        start: &Bound<'py, PyAny>,
        limit: &Bound<'py, PyAny>,
        maximum_cells: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let (section, start, limit, maximum_cells) =
            crate::financial_audit_request::page_arguments(
                section,
                start,
                limit,
                maximum_cells,
                self.plan,
            )?;
        let error = |reason: &str| {
            PyValueError::new_err(format!("financial audit page unavailable: {reason}"))
        };
        let output = if section.starts_with("account.") {
            self.account.as_ref().map_err(|e| error(e))?.page(
                py,
                &section,
                start,
                limit,
                maximum_cells - 3,
            )?
        } else if section.starts_with("carry.") || section.starts_with("package.") {
            self.carry
                .as_ref()
                .ok_or_else(|| error("no carry owner"))?
                .as_ref()
                .map_err(|e| error(e))?
                .page(py, &section, start, limit, maximum_cells - 3)?
        } else {
            return Err(error("unknown section"));
        };
        let (owner, generation) = match &self.observed.account {
            Ok(account) => (account.owner(), account.generation()),
            Err(_) => {
                let carry = self
                    .observed
                    .carry
                    .as_ref()
                    .ok_or_else(|| error("no source identity"))?
                    .as_ref()
                    .map_err(|e| error(e))?;
                (carry.account_owner(), carry.account_generation())
            }
        };
        output.set_item("schema", "quantbt.financial-audit-page.v1")?;
        if output.contains("version")? {
            output.del_item("version")?;
        }
        output.set_item("schema_version", 1_u32)?;
        output.set_item("account_owner", owner)?;
        output.set_item("account_generation", generation)?;
        output.set_item("observed_at", self.plan.as_of)?;
        Ok(output)
    }
}

#[cfg(test)]
#[path = "financial_audit_tests.rs"]
mod tests;
