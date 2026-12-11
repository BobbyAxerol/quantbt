//! Immutable cold SoA package observations, never a second economic reducer.
use super::package_membership::PackageAuditMembershipV1;
use super::{ArraySchema, readonly, schema};
use numpy::PyArray1;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_engine::orders::{
    algorithms_v1::AlgorithmLocusV1, execution_v1::package_output::PackageExecutionOutputV1,
    packages_v1::*,
};

#[derive(Clone)]
#[pyclass(frozen, skip_from_py_object, module = "_quantbt_native")]
pub struct PackageExecutionCore {
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub audit_available: bool,
    #[pyo3(get)]
    pub policies: Vec<&'static str>,
    #[pyo3(get)]
    pub loci: Vec<&'static str>,
    #[pyo3(get)]
    pub reasons: Vec<Option<&'static str>>,
    #[pyo3(get)]
    pub adverse_status: Vec<&'static str>,
    #[pyo3(get)]
    pub leg_dispositions: Vec<&'static str>,
    #[pyo3(get)]
    pub leg_units: Vec<&'static str>,
    #[pyo3(get)]
    pub trace_kinds: Option<Vec<&'static str>>,
    #[pyo3(get)]
    pub trace_reasons: Option<Vec<Option<&'static str>>>,
    ids: Vec<u64>,
    values: Vec<i64>,
    flags: Vec<bool>,
    risk: Vec<f64>,
    risk_valid: Vec<bool>,
    leg_ids: Vec<u64>,
    leg_values: Vec<i64>,
    balance_ids: Vec<u64>,
    balances: Vec<i64>,
    trace_ids: Vec<u64>,
    trace_valid: Vec<bool>,
    trace_values: Vec<i64>,
    mandate_ids: Vec<u64>,
    mandate_values: Vec<f64>,
    mandate_clocks: Vec<i64>,
    mandate_valid: Vec<bool>,
    match_ids: Vec<u64>,
    match_valid: Vec<bool>,
    match_values: Vec<i64>,
    audit_membership: Option<PackageAuditMembershipV1>,
    parent_states: Vec<(u64, PackageParentStateV1, i64, i64, bool)>,
}
impl PackageExecutionCore {
    pub(super) fn adapt(rows: &[PackageExecutionOutputV1]) -> Self {
        let audit = rows.first().is_some_and(|r| r.audit);
        let mut o = Self {
            schema_version: 1,
            audit_available: audit,
            policies: vec![],
            loci: vec![],
            reasons: vec![],
            adverse_status: vec![],
            leg_dispositions: vec![],
            leg_units: vec![],
            trace_kinds: audit.then(Vec::new),
            trace_reasons: audit.then(Vec::new),
            ids: vec![],
            values: vec![],
            flags: vec![],
            risk: vec![],
            risk_valid: vec![],
            leg_ids: vec![],
            leg_values: vec![],
            balance_ids: vec![],
            balances: vec![],
            trace_ids: vec![],
            trace_valid: vec![],
            trace_values: vec![],
            mandate_ids: vec![],
            mandate_values: vec![],
            mandate_clocks: vec![],
            mandate_valid: vec![],
            match_ids: vec![],
            match_valid: vec![],
            match_values: vec![],
            audit_membership: None,
            parent_states: rows
                .iter()
                .filter_map(|r| {
                    r.state.parent_control.as_ref().map(|p| {
                        (
                            r.state.spec.package_id,
                            p.clone(),
                            r.state.matched_units,
                            r.state.known_matched_units,
                            r.state.stopped
                                || p.canceled
                                || r.state.matched_units == p.accepted_target_units,
                        )
                    })
                })
                .collect(),
        };
        for r in rows {
            let s = &r.state;
            let spec = &s.spec;
            o.ids.extend([
                spec.package_id,
                spec.profile_revision,
                u64::from(spec.account.0),
            ]);
            o.values.extend([
                spec.starts_at,
                spec.deadline_at,
                r.as_of,
                spec.target_units,
                s.matched_units,
                s.known_matched_units,
                s.steps as i64,
                s.trace_dropped as i64,
                s.actor_at.unwrap_or(0),
                s.physical_observed_at.unwrap_or(0),
                r.adverse.paths as i64,
                r.adverse.rejected as i64,
            ]);
            o.flags.extend([
                r.quantity_complete,
                r.lifecycle_complete,
                r.sweep_complete.unwrap_or(false),
                r.sweep_complete.is_some(),
                s.stopped,
                s.failed,
                s.pending_atomic,
                s.actor_at.is_some(),
                s.physical_observed_at.is_some(),
            ]);
            let stats = s.residual_statistics(r.as_of).ok().flatten();
            for v in [
                s.physical_actual_residual
                    .filter(|_| s.physical_valid_until.is_some_and(|end| r.as_of < end)),
                s.actual_residual,
                s.projected_residual,
                stats.map(|x| x.absolute_residual_time),
                stats.and_then(|x| x.peak_absolute_residual),
                stats.map(|x| x.unknown_duration_ns as f64 / 1e9),
                r.adverse.minimum,
                r.adverse.maximum,
            ] {
                o.risk.push(v.unwrap_or(0.0));
                o.risk_valid.push(v.is_some());
            }
            if let Some(h) = &spec.hedge {
                o.mandate_ids.extend([
                    h.factor.factor_id,
                    u64::from(h.factor.unit),
                    u64::from(h.risk_currency.0),
                ]);
                o.mandate_values
                    .extend([h.target, h.tolerance, h.exposure_per_lot]);
                o.mandate_clocks.extend([
                    h.factor.economic_at,
                    h.factor.available_at,
                    h.factor.maximum_age_ns,
                ]);
                o.mandate_valid.push(true);
            } else {
                o.mandate_ids.extend([0; 3]);
                o.mandate_values.extend([0.; 3]);
                o.mandate_clocks.extend([0; 3]);
                o.mandate_valid.push(false);
            }
            o.policies.push(match spec.policy {
                PackagePolicyV1::Sequential => "sequential",
                PackagePolicyV1::Concurrent => "concurrent_best_effort",
                PackagePolicyV1::HedgeAfterPrimary => "hedge_after_primary",
                PackagePolicyV1::SimAccountAtomic => "sim_account_atomic",
                PackagePolicyV1::ModeledNativeSpread => "modeled_native_spread",
                PackagePolicyV1::ModeledRfq => "modeled_rfq",
                PackagePolicyV1::SimAccountAtomicMultiCurrency => {
                    "sim_account_atomic_multi_currency"
                }
                PackagePolicyV1::SimAccountAtomicNetOutput => "sim_account_atomic_net_output",
            });
            o.loci.push(match spec.locus {
                AlgorithmLocusV1::Client => "client",
                AlgorithmLocusV1::Native => "native_modeled",
            });
            o.reasons.push(s.reason);
            o.adverse_status.push(r.adverse.status);
            for leg in &r.legs {
                let k = &s.nodes[&leg.node_id];
                o.leg_ids.extend([spec.package_id, leg.node_id]);
                o.leg_values.extend([
                    k.requested_count,
                    leg.filled,
                    leg.fill_lots,
                    leg.working,
                    leg.pending,
                    leg.terminal,
                    k.attempts as i64,
                    k.allocated_count,
                ]);
                o.leg_dispositions.push(k.disposition);
                o.leg_units.push(leg.demand_unit);
            }
            for (c, b) in &r.balances {
                o.balance_ids
                    .extend([spec.package_id, u64::from(spec.account.0), u64::from(c.0)]);
                o.balances.extend(b.fields());
            }
            for matched in &r.matches {
                o.match_ids.extend([
                    spec.package_id,
                    matched.source_event_id,
                    matched.quote_id.unwrap_or(0),
                ]);
                o.match_valid
                    .extend([true, true, matched.quote_id.is_some()]);
                o.match_values
                    .extend([matched.units, matched.economic_at, matched.available_at]);
            }
            if audit {
                for t in &s.trace {
                    for v in [Some(spec.package_id), t.node_id, t.order_id] {
                        o.trace_ids.push(v.unwrap_or(0));
                        o.trace_valid.push(v.is_some());
                    }
                    o.trace_values.extend([t.at, t.count]);
                    o.trace_kinds.as_mut().expect("audit").push(t.kind);
                    o.trace_reasons.as_mut().expect("audit").push(t.reason);
                }
            }
        }
        o
    }

    #[cfg(test)]
    pub(super) fn adapt_with_audit_membership(rows: &[PackageExecutionOutputV1]) -> Self {
        let mut output = Self::adapt(rows);
        output.audit_membership = PackageAuditMembershipV1::capture(rows);
        output
    }
}
#[pymethods]
impl PackageExecutionCore {
    fn get_parent_control_output(&self) -> PyResult<Option<super::PackageParentControlCore>> {
        if self.parent_states.is_empty() {
            return Ok(None);
        }
        super::PackageParentControlCore::adapt(&self.parent_states).map(Some)
    }
    /// Explicit cold read; deliberately not a raw-codec property.
    fn audit_membership_v1<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.audit_membership
            .as_ref()
            .map(|membership| membership.to_pydict(py))
            .transpose()
    }

    #[getter]
    fn array_schema(&self) -> Vec<ArraySchema> {
        vec![
            schema(
                "package_ids",
                "uint64",
                &["package_id", "profile_revision", "account"],
            ),
            schema(
                "package_values",
                "int64",
                &[
                    "starts_at",
                    "deadline_at",
                    "as_of",
                    "target_units",
                    "actual_matched_units",
                    "known_matched_units",
                    "steps",
                    "trace_dropped",
                    "actor_at",
                    "physical_observed_at",
                    "adverse_completion_paths",
                    "rejected_completion_paths",
                ],
            ),
            schema(
                "package_flags",
                "bool",
                &[
                    "quantity_complete",
                    "lifecycle_complete",
                    "sweep_complete",
                    "sweep_specified",
                    "stopped",
                    "failed",
                    "pending_atomic",
                    "actor_at_valid",
                    "physical_observed_at_valid",
                ],
            ),
            schema(
                "package_risk",
                "float64",
                &[
                    "actual_residual",
                    "actor_known_residual",
                    "projected_residual",
                    "absolute_residual_seconds",
                    "peak_residual",
                    "unknown_seconds",
                    "adverse_residual_min",
                    "adverse_residual_max",
                ],
            ),
            schema(
                "package_risk_valid",
                "bool",
                &[
                    "actual_residual",
                    "actor_known_residual",
                    "projected_residual",
                    "absolute_residual_seconds",
                    "peak_residual",
                    "unknown_seconds",
                    "adverse_residual_min",
                    "adverse_residual_max",
                ],
            ),
            schema("leg_ids", "uint64", &["package_id", "node_id"]),
            schema(
                "leg_values",
                "int64",
                &[
                    "requested_count",
                    "actual_filled_count",
                    "actual_fill_lots",
                    "working_count",
                    "pending_count",
                    "terminal_count",
                    "attempts",
                    "allocated_resource_count",
                ],
            ),
            schema(
                "balance_ids",
                "uint64",
                &["package_id", "account", "currency"],
            ),
            schema(
                "balance_counts",
                "int64",
                &[
                    "available",
                    "reserved",
                    "locked",
                    "principal",
                    "interest",
                    "receivable",
                    "payable",
                ],
            ),
            schema(
                "trace_ids",
                "uint64",
                &["package_id", "node_id", "order_id"],
            ),
            schema(
                "trace_valid",
                "bool",
                &["package_id", "node_id", "order_id"],
            ),
            schema("trace_values", "int64", &["at", "count"]),
            schema(
                "mandate_ids",
                "uint64",
                &["factor_id", "factor_unit_code", "risk_currency"],
            ),
            schema(
                "mandate_values",
                "float64",
                &["target", "tolerance", "exposure_per_lot"],
            ),
            schema(
                "mandate_clocks",
                "int64",
                &[
                    "factor_economic_at",
                    "factor_available_at",
                    "maximum_age_ns",
                ],
            ),
            schema("mandate_valid", "bool", &["has_hedge_mandate"]),
            schema(
                "match_ids",
                "uint64",
                &["package_id", "source_event_id", "quote_id"],
            ),
            schema(
                "match_valid",
                "bool",
                &["package_id", "source_event_id", "quote_id"],
            ),
            schema(
                "match_values",
                "int64",
                &["actual_units", "economic_at", "available_at"],
            ),
        ]
    }
    #[getter]
    fn package_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.ids.clone())
    }
    #[getter]
    fn mandate_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.mandate_ids.clone())
    }
    #[getter]
    fn mandate_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<f64>> {
        readonly(py, self.mandate_values.clone())
    }
    #[getter]
    fn mandate_clocks<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.mandate_clocks.clone())
    }
    #[getter]
    fn mandate_valid<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.mandate_valid.clone())
    }
    #[getter]
    fn match_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.match_ids.clone())
    }
    #[getter]
    fn match_valid<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.match_valid.clone())
    }
    #[getter]
    fn match_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.match_values.clone())
    }
    #[getter]
    fn package_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.values.clone())
    }
    #[getter]
    fn package_flags<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.flags.clone())
    }
    #[getter]
    fn package_risk<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<f64>> {
        readonly(py, self.risk.clone())
    }
    #[getter]
    fn package_risk_valid<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<bool>> {
        readonly(py, self.risk_valid.clone())
    }
    #[getter]
    fn leg_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.leg_ids.clone())
    }
    #[getter]
    fn leg_values<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.leg_values.clone())
    }
    #[getter]
    fn balance_ids<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<u64>> {
        readonly(py, self.balance_ids.clone())
    }
    #[getter]
    fn balance_counts<'p>(&self, py: Python<'p>) -> Bound<'p, PyArray1<i64>> {
        readonly(py, self.balances.clone())
    }
    #[getter]
    fn trace_ids<'p>(&self, py: Python<'p>) -> Option<Bound<'p, PyArray1<u64>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_ids.clone()))
    }
    #[getter]
    fn trace_valid<'p>(&self, py: Python<'p>) -> Option<Bound<'p, PyArray1<bool>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_valid.clone()))
    }
    #[getter]
    fn trace_values<'p>(&self, py: Python<'p>) -> Option<Bound<'p, PyArray1<i64>>> {
        self.audit_available
            .then(|| readonly(py, self.trace_values.clone()))
    }
}

#[cfg(test)]
pub(super) fn audit_membership_test_rows() -> Vec<PackageExecutionOutputV1> {
    use quantbt_domain::ids::{AccountId, CurrencyId};
    use quantbt_engine::{
        account::carry::CarryActionV1, orders::execution_v1::package_output::PackageAdverseV1,
    };

    let high = (1_u64 << 53) + 1;
    let mut state = PackageStateV1::new(PackageSpecV1 {
        package_id: u64::MAX,
        profile_revision: high,
        account: AccountId(u32::MAX),
        starts_at: 0,
        deadline_at: 2_000,
        policy: PackagePolicyV1::Concurrent,
        nodes: [u64::MAX, high]
            .into_iter()
            .map(|node_id| PackageLegV1 {
                node_id,
                after: vec![],
                not_before: 0,
                resource: None,
                recovery: false,
                action: PackageLegActionV1::Financial {
                    action: Box::new(CarryActionV1::Borrow {
                        account: AccountId(u32::MAX),
                        currency: CurrencyId(0),
                        count: 1,
                    }),
                    fees: vec![],
                    reference_node: None,
                },
            })
            .collect(),
        locus: AlgorithmLocusV1::Client,
        maximum_steps: 8,
        maximum_attempts: 2,
        retry_delay_ns: 1,
        recovery_policy: PackageRecoveryV1::Abandon,
        hedge: None,
        target_units: 1,
        net_limit_count: None,
        net_currency: None,
        fees_included: false,
        sweep_currency: None,
        risk_recovery: false,
    })
    .unwrap();
    state.actor_at = Some(900);
    state.physical_observed_at = Some(100);
    state.physical_valid_until = Some(1_500);
    state.reason = Some("LATE_RECEIPT");
    state.stopped = true;
    state.failed = true;
    state.pending_atomic = true;
    let node = state.nodes.get_mut(&high).unwrap();
    node.orders = vec![u64::MAX, high, u64::MAX, 0];
    node.event_ids = vec![high + 1, u64::MAX, 0, high + 1];
    node.received_reports = [u64::MAX, high, 0].into_iter().collect();
    node.received_account_reports = [u64::MAX, high + 2, 1].into_iter().collect();
    node.disposition = "SUBMITTED";
    node.reason = Some("WAITING_RECEIPT");
    node.last_at = Some(900);
    node.physical_disposition = "APPLIED";
    node.physical_at = Some(100);
    let first = PackageExecutionOutputV1 {
        matches: vec![],
        adverse: PackageAdverseV1::unavailable("NOT_REQUESTED"),
        state,
        as_of: 1_000,
        audit: true,
        // Membership must not depend on aggregate legs, balances or trace rows.
        legs: vec![],
        quantity_complete: false,
        lifecycle_complete: false,
        sweep_complete: None,
        balances: vec![],
    };
    let mut second = first.clone();
    second.state.spec.package_id = high;
    second.state.actor_at = None;
    second.state.physical_observed_at = None;
    second.state.physical_valid_until = None;
    second.state.reason = None;
    vec![first, second]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn legacy_adapt_omits_membership_even_when_audit_is_available() {
        let rows = audit_membership_test_rows();
        let legacy = PackageExecutionCore::adapt(&rows);
        assert!(legacy.audit_available);
        assert!(legacy.audit_membership.is_none());
        let captured = PackageExecutionCore::adapt_with_audit_membership(&rows);
        assert!(captured.audit_membership.is_some());
        assert_eq!(legacy.array_schema(), captured.array_schema());
        macro_rules! unchanged {
            ($($field:ident),+ $(,)?) => {
                $(assert_eq!(legacy.$field, captured.$field, stringify!($field));)+
            };
        }
        unchanged!(
            schema_version,
            audit_available,
            policies,
            loci,
            reasons,
            adverse_status,
            leg_dispositions,
            leg_units,
            trace_kinds,
            trace_reasons,
            ids,
            values,
            flags,
            risk,
            risk_valid,
            leg_ids,
            leg_values,
            balance_ids,
            balances,
            trace_ids,
            trace_valid,
            trace_values,
            mandate_ids,
            mandate_values,
            mandate_clocks,
            mandate_valid,
            match_ids,
            match_valid,
            match_values,
        );
    }

    #[test]
    fn explicit_capture_distinguishes_empty_from_omitted_and_rejects_mixed_retention() {
        assert!(PackageExecutionCore::adapt(&[]).audit_membership.is_none());
        assert!(
            PackageExecutionCore::adapt_with_audit_membership(&[])
                .audit_membership
                .is_some()
        );
        let mut rows = audit_membership_test_rows();
        rows[1].audit = false;
        assert!(
            PackageExecutionCore::adapt_with_audit_membership(&rows)
                .audit_membership
                .is_none()
        );
        rows[0].audit = false;
        assert!(
            PackageExecutionCore::adapt_with_audit_membership(&rows)
                .audit_membership
                .is_none()
        );
    }
}
