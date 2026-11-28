//! Read-only task/actor quantities and chart-ready trace buffers, cold path only.
use super::{ArraySchema, readonly, schema};
use numpy::PyArray1;
use pyo3::prelude::*;
use quantbt_engine::orders::{algorithms_v1::*, execution_v1::*};
mod contingent;

#[derive(Clone)]
#[pyclass(frozen, skip_from_py_object, module = "_quantbt_native")]
pub struct AlgorithmExecutionCore {
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub audit_available: bool,
    #[pyo3(get)]
    pub locus: Vec<&'static str>,
    #[pyo3(get)]
    pub quantity_unit: Vec<&'static str>,
    #[pyo3(get)]
    pub policy_kind: Vec<&'static str>,
    #[pyo3(get)]
    pub known_status: Vec<String>,
    #[pyo3(get)]
    pub actual_status: Vec<&'static str>,
    #[pyo3(get)]
    pub reasons: Vec<Option<&'static str>>,
    #[pyo3(get)]
    pub trace_dropped: Vec<usize>,
    #[pyo3(get)]
    pub trace_kinds: Option<Vec<&'static str>>,
    #[pyo3(get)]
    pub trace_descriptions: Option<Vec<String>>,
    ids: Vec<u64>,
    times: Vec<i64>,
    time_valid: Vec<bool>,
    values: Vec<i64>,
    trace_ids: Vec<u64>,
    trace_id_valid: Vec<bool>,
    trace_values: Vec<i64>,
    trace_valid: Vec<bool>,
    child_ids: Vec<u64>,
    child_values: Vec<i64>,
    #[pyo3(get)]
    pub child_roles: Option<Vec<String>>,
    fill_brackets: Vec<(u64, FillBracketOutputV1)>,
}

impl AlgorithmExecutionCore {
    pub(super) fn adapt(rows: &[AlgorithmExecutionOutputV1]) -> Self {
        let audit = rows.first().is_some_and(|r| r.audit_available);
        let mut result = Self {
            schema_version: 1,
            audit_available: audit,
            locus: Vec::new(),
            quantity_unit: Vec::new(),
            policy_kind: Vec::new(),
            known_status: Vec::new(),
            actual_status: Vec::new(),
            reasons: Vec::new(),
            trace_dropped: Vec::new(),
            trace_kinds: audit.then(Vec::new),
            trace_descriptions: audit.then(Vec::new),
            ids: Vec::new(),
            times: Vec::new(),
            time_valid: Vec::new(),
            values: Vec::new(),
            trace_ids: Vec::new(),
            trace_id_valid: Vec::new(),
            trace_values: Vec::new(),
            trace_valid: Vec::new(),
            child_ids: Vec::new(),
            child_values: Vec::new(),
            child_roles: audit.then(Vec::new),
            fill_brackets: Vec::new(),
        };
        for row in rows {
            let k = &row.known;
            result.ids.extend([
                k.spec.policy_id,
                k.spec.profile_revision,
                k.spec.template.task_id,
                k.spec.template.order_id,
                k.spec.command_id_base,
                k.spec.template.revision_id,
            ]);
            result.policy_kind.push(match k.spec.policy {
                AlgorithmPolicyV1::Bbo { .. } => "bbo",
                AlgorithmPolicyV1::Chase { .. } => "chase",
                AlgorithmPolicyV1::Slicing { twap: true, .. } => "twap",
                AlgorithmPolicyV1::Slicing { twap: false, .. } => "visible_slicing",
                AlgorithmPolicyV1::Bracket { .. } => "bracket",
                AlgorithmPolicyV1::BracketHandoffV2 { .. } => "bracket_handoff_v2",
                AlgorithmPolicyV1::FillBracket { .. } => "bracket_actual_fill_v1",
                AlgorithmPolicyV1::Trailing { .. } => "trailing",
            });
            if let Some(state) = &k.fill_bracket {
                result.fill_brackets.push((k.spec.policy_id, state.clone()));
            }
            result.locus.push(match k.spec.locus {
                AlgorithmLocusV1::Client => "client",
                AlgorithmLocusV1::Native => "native_modeled",
            });
            result.quantity_unit.push(match k.original_target {
                OrderDemandV1::Lots(_) => "lots",
                OrderDemandV1::Quote {
                    mode: crate_mode, ..
                } => match crate_mode {
                    quantbt_engine::orders::budget_v1::OrderQuoteBudgetModeV1::TradeNotional => {
                        "quote_notional_count"
                    }
                    quantbt_engine::orders::budget_v1::OrderQuoteBudgetModeV1::FeeInclusive => {
                        "quote_fee_inclusive_count"
                    }
                },
            });
            result.times.extend([
                k.spec.starts_at,
                k.spec.submit_at,
                k.spec.deadline_at,
                k.known_at.unwrap_or(0),
                row.as_of,
            ]);
            result
                .time_valid
                .extend([true, true, true, k.known_at.is_some(), true]);
            result.known_status.push(format!("{:?}", k.status));
            result.actual_status.push(row.actual_status);
            result.reasons.push(k.reason);
            result.trace_dropped.push(k.trace_dropped);
            result.values.extend([
                k.original_target_count,
                k.filled_count,
                k.actual_fill_lots,
                k.working_count,
                k.pending_count,
                k.unreleased_count,
                k.terminal_unfilled_count,
                k.exit_fill_lots,
                k.open_protection_lots,
                k.virtual_protection_lots,
                k.exit_committed_lots,
                k.pending_protection_lots,
                row.actual_filled_count,
                row.actual_entry_fill_lots,
                row.actual_exit_fill_lots,
                row.actual_working_count,
                row.actual_pending_count,
                row.actual_unreleased_count,
                row.actual_terminal_unfilled_count,
                k.actions as i64,
            ]);
            if audit {
                for child in &k.children {
                    result.child_ids.extend([k.spec.policy_id, child.order_id]);
                    result.child_values.extend([
                        child.accepted_count,
                        child.filled_count,
                        child.actual_fill_lots,
                        child.working_count,
                        child.committed_count,
                    ]);
                    result
                        .child_roles
                        .as_mut()
                        .expect("audit")
                        .push(format!("{:?}", child.role));
                }
                for trace in &k.trace {
                    result.push_trace(k.spec.policy_id, trace);
                }
            }
        }
        result
    }

    fn push_trace(&mut self, policy_id: u64, row: &AlgorithmTraceV1) {
        let (mut command, mut report, mut price, mut aux, mut known_at, mut level, mut age) =
            (None, None, None, None, None, None, None);
        let kind = match &row.kind {
            AlgorithmTraceKindV1::Reference {
                price_ticks,
                known_at: k,
                level: l,
                age_ns,
                ..
            } => {
                price = Some(*price_ticks);
                known_at = Some(*k);
                level = Some(*l as i64);
                age = Some(*age_ns);
                "reference"
            }
            AlgorithmTraceKindV1::Command(cmd) => {
                command = Some(cmd.command_id);
                "command"
            }
            AlgorithmTraceKindV1::Report { report_id, .. } => {
                report = Some(*report_id);
                "report"
            }
            AlgorithmTraceKindV1::Observation { price_ticks, .. } => {
                price = Some(*price_ticks);
                "observation"
            }
            AlgorithmTraceKindV1::ProtectionEvaluation {
                price_ticks,
                observed_at,
                ..
            } => {
                price = Some(*price_ticks);
                known_at = Some(*observed_at);
                "protection_evaluation"
            }
            AlgorithmTraceKindV1::ProtectionActivated => "protection_activation",
            AlgorithmTraceKindV1::ProtectionRearmed { revision } => {
                aux = i64::try_from(*revision).ok();
                "protection_rearmed"
            }
            AlgorithmTraceKindV1::TrailingExtreme {
                price_ticks,
                stop_ticks,
            } => {
                price = Some(*price_ticks);
                aux = Some(*stop_ticks);
                "trailing_extreme"
            }
            AlgorithmTraceKindV1::Trigger { price_ticks, .. } => {
                price = Some(*price_ticks);
                "trigger"
            }
            AlgorithmTraceKindV1::CancelRequested { .. } => "cancel_request",
            AlgorithmTraceKindV1::Stopped { .. } => "stopped",
        };
        for value in [Some(policy_id), row.order_id, command, report] {
            self.trace_ids.push(value.unwrap_or(0));
            self.trace_id_valid.push(value.is_some());
        }
        for value in [Some(row.at), price, aux, known_at, level, age] {
            self.trace_values.push(value.unwrap_or(0));
            self.trace_valid.push(value.is_some());
        }
        self.trace_kinds.as_mut().expect("audit").push(kind);
        self.trace_descriptions
            .as_mut()
            .expect("audit")
            .push(format!("{:?}", row.kind));
    }
}

#[pymethods]
impl AlgorithmExecutionCore {
    fn contingent_bracket_states<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        if self.fill_brackets.is_empty() {
            return Ok(None);
        }
        contingent::states(py, &self.fill_brackets).map(Some)
    }
    #[getter]
    fn array_schema(&self) -> Vec<ArraySchema> {
        vec![
            schema(
                "task_ids",
                "uint64",
                &[
                    "policy_id",
                    "profile_revision",
                    "task_id",
                    "order_id_base",
                    "command_id_base",
                    "target_revision",
                ],
            ),
            schema(
                "task_times",
                "int64",
                &["starts_at", "submit_at", "deadline_at", "known_at", "as_of"],
            ),
            schema(
                "task_time_valid",
                "bool",
                &["starts_at", "submit_at", "deadline_at", "known_at", "as_of"],
            ),
            schema(
                "task_values",
                "int64",
                &[
                    "original_target_count",
                    "known_filled_count",
                    "known_entry_fill_lots",
                    "known_working_count",
                    "known_pending_count",
                    "known_unreleased_count",
                    "known_terminal_unfilled_count",
                    "known_exit_fill_lots",
                    "known_open_protection_lots",
                    "known_virtual_protection_lots",
                    "known_exit_committed_lots",
                    "known_pending_protection_lots",
                    "actual_filled_count",
                    "actual_entry_fill_lots",
                    "actual_exit_fill_lots",
                    "actual_working_count",
                    "actual_pending_count",
                    "actual_unreleased_count",
                    "actual_terminal_unfilled_count",
                    "action_count",
                ],
            ),
            schema(
                "trace_ids",
                "uint64",
                &["policy_id", "order_id", "command_id", "report_id"],
            ),
            schema(
                "trace_id_valid",
                "bool",
                &["policy_id", "order_id", "command_id", "report_id"],
            ),
            schema(
                "trace_values",
                "int64",
                &[
                    "at",
                    "price_ticks",
                    "auxiliary_ticks",
                    "source_known_at",
                    "reference_level",
                    "quote_age_ns",
                ],
            ),
            schema(
                "trace_valid",
                "bool",
                &[
                    "at",
                    "price_ticks",
                    "auxiliary_ticks",
                    "source_known_at",
                    "reference_level",
                    "quote_age_ns",
                ],
            ),
            schema("child_ids", "uint64", &["policy_id", "order_id"]),
            schema(
                "child_values",
                "int64",
                &[
                    "accepted_count",
                    "filled_count",
                    "actual_fill_lots",
                    "working_count",
                    "committed_count",
                ],
            ),
        ]
    }
    #[getter]
    fn task_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.ids.clone())
    }
    #[getter]
    fn task_times<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.times.clone())
    }
    #[getter]
    fn task_time_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.time_valid.clone())
    }
    #[getter]
    fn task_values<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.values.clone())
    }
    #[getter]
    fn trace_ids<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_ids.clone()))
    }
    #[getter]
    fn trace_id_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_id_valid.clone()))
    }
    #[getter]
    fn trace_values<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_values.clone()))
    }
    #[getter]
    fn trace_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_valid.clone()))
    }
    #[getter]
    fn child_ids<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.audit_available
            .then(|| readonly(py, self.child_ids.clone()))
    }
    #[getter]
    fn child_values<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.audit_available
            .then(|| readonly(py, self.child_values.clone()))
    }
}
