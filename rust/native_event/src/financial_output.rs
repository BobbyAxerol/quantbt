//! Cold-path typed SoA adaptation; no Python audit dictionaries per posting.
use crate::financial_audit::{
    FundingHandoffTuple, ProductLifecycleHandoffTuple, WorkingOrderHandoffTuple,
};
use numpy::{Element, PyArray1, PyArrayMethods};
use pyo3::prelude::*;
use quantbt_engine::account::carry::{
    CarryReportV1, LiquidityPointV1, ModeledBarFundingEpisodeV1, ModeledBarFundingVisitV1,
};
use quantbt_engine::account::native_currency::*;

fn readonly<'py, T: Element>(py: Python<'py>, values: Vec<T>) -> Bound<'py, PyArray1<T>> {
    let result = PyArray1::from_vec(py, values);
    drop(result.readwrite().make_nonwriteable());
    result
}

#[pyclass(frozen, module = "_quantbt_native")]
pub struct FinancialReplayOutputCore {
    pub(crate) stream_observation: Option<crate::financial_stream::FinancialStreamObservationV2>,
    pub(crate) audit_facts: Option<std::sync::Arc<crate::financial_audit::FinancialAuditOutputV1>>,
    pub(crate) actual_work: crate::financial_work::FinancialActualWorkCore,
    pub(crate) observations: Option<FinancialObservationHistoryV1>,
    bar_controller_snapshot:
        Option<quantbt_engine::orders::bar_controller_v1::BarControllerSnapshotV1>,
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub nav: Option<f64>,
    #[pyo3(get)]
    pub collateral_adjusted_value: Option<f64>,
    #[pyo3(get)]
    pub accepted_operations: usize,
    #[pyo3(get)]
    pub duplicate_operations: Option<usize>,
    #[pyo3(get)]
    pub posting_count: u64,
    #[pyo3(get)]
    pub audit_posting_rows: usize,
    #[pyo3(get)]
    pub last_committed_operation: Option<u64>,
    #[pyo3(get)]
    pub status: &'static str,
    #[pyo3(get)]
    pub valuation_issues: Vec<String>,
    #[pyo3(get)]
    pub risk_discrepancies: Vec<String>,
    balance_keys: Vec<u32>,
    balance_counts: Vec<i64>,
    position_keys: Vec<u32>,
    position_sides: Vec<u8>,
    position_lots: Vec<i64>,
    position_basis: Vec<f64>,
    posting_metadata: Vec<i64>,
    posting_counts: Vec<i64>,
    capital_flows: Vec<i64>,
    account_ids: Vec<u32>,
    account_nav: Vec<f64>,
    account_nav_valid: Vec<bool>,
    position_posting_keys: Vec<i64>,
    position_posting_lots: Vec<i64>,
    position_posting_basis: Vec<f64>,
    reservation_metadata: Vec<i64>,
    reservation_metadata_u64: Vec<u64>,
    reservation_resources: Vec<i64>,
    position_realized_counts: Vec<i64>,
    liquidity_counts: Vec<i64>,
    transfer_claims: Vec<i64>,
    #[pyo3(get)]
    pub carry_visited: usize,
    #[pyo3(get)]
    pub carry_trace_rows_v1: usize,
    #[pyo3(get)]
    pub carry_observations: usize,
    #[pyo3(get)]
    pub carry_shortfalls: usize,
    #[pyo3(get)]
    pub carry_rejected: usize,
    #[pyo3(get)]
    pub carry_pending_events: usize,
    #[pyo3(get)]
    pub lifecycle_status: &'static str,
    #[pyo3(get)]
    pub carry_outstanding: Vec<String>,
    carry_trace: Vec<i64>,
    fx_validity_metadata: Vec<i64>,
    fx_validity_ids: Vec<u64>,
    carry_liquidity: Vec<i64>,
    pub(crate) product_trace_meta: Vec<i64>,
    pub(crate) product_trace_basis: Vec<f64>,
    pub(crate) product_claims: Vec<i64>,
    pub(crate) product_basis_keys: Vec<u32>,
    pub(crate) product_trade_basis: Vec<f64>,
    pub(crate) product_risk_meta: Vec<i64>,
    pub(crate) product_risk_values: Vec<f64>,
    pub(crate) product_risk_valid: Vec<bool>,
    pub(crate) product_scenario_ids: Vec<u64>,
    pub(crate) product_scenario_values: Vec<f64>,
    pub(crate) product_scenario_valid: Vec<bool>,
    #[pyo3(get)]
    pub product_status: Vec<String>,
    pub(crate) product_profile_meta: Vec<i64>,
    pub(crate) product_profile_strike: Vec<f64>,
    #[pyo3(get)]
    pub product_risk_as_of: Option<i64>,
    #[pyo3(get)]
    pub product_risk_event_id: Option<u64>,
    #[pyo3(get)]
    pub product_risk_base_nav: Option<f64>,
    pub(crate) financial_risk: Option<quantbt_engine::account::risk::RiskReportV1>,
    pub(crate) financial_risk_uses_committed_prices: bool,
    pub(crate) order_execution:
        Option<quantbt_engine::orders::execution_v1::OrderExecutionOutputV1>,
    pub(crate) modeled_bar_path_fills:
        Option<Vec<quantbt_engine::account::carry::ModeledBarPathFillV1>>,
    pub(crate) modeled_bar_funding_episodes:
        FinancialResult<Option<Vec<ModeledBarFundingEpisodeV1>>>,
}

impl FinancialReplayOutputCore {
    pub(crate) fn attach_audit(
        &mut self,
        plan: crate::financial_audit_request::FinancialAuditPlanV1,
        observed: crate::financial_audit::FinancialAuditObservationV1,
    ) -> Result<(), String> {
        let packages = self
            .order_execution
            .as_ref()
            .map(|orders| orders.packages.as_slice());
        let facts = crate::financial_audit::FinancialAuditOutputV1::capture(
            plan,
            observed,
            packages,
            self.status,
        );
        let failure = (!facts.complete()).then(|| facts.failure_reason());
        self.audit_facts = Some(std::sync::Arc::new(facts));
        failure.map_or(Ok(()), Err)
    }
    pub(crate) fn adapt(
        account: &FinancialAccountV1,
        valuation: Option<&FinancialValuationV1>,
        accepted: usize,
        duplicates: Option<usize>,
        status: &'static str,
    ) -> Self {
        let mut result = Self {
            stream_observation: None,
            audit_facts: None,
            actual_work: crate::financial_work::FinancialActualWorkCore::new(
                quantbt_engine::account::carry::FinancialWorkSnapshotV1::account_only(account),
            ),
            observations: None,
            bar_controller_snapshot: None,
            schema_version: 1,
            nav: valuation.and_then(|v| v.nav),
            collateral_adjusted_value: valuation.and_then(|v| v.collateral_adjusted_value),
            accepted_operations: accepted,
            duplicate_operations: duplicates,
            posting_count: account.posting_count(),
            audit_posting_rows: account.postings().len(),
            last_committed_operation: account.last_committed_operation(),
            status,
            valuation_issues: valuation.map_or_else(Vec::new, |v| {
                v.issues.iter().map(|v| format!("{v:?}")).collect()
            }),
            risk_discrepancies: account
                .discrepancies()
                .iter()
                .map(|v| format!("{v:?}"))
                .collect(),
            balance_keys: Vec::new(),
            balance_counts: Vec::new(),
            position_keys: Vec::new(),
            position_sides: Vec::new(),
            position_lots: Vec::new(),
            position_basis: Vec::new(),
            posting_metadata: Vec::new(),
            posting_counts: Vec::new(),
            capital_flows: Vec::new(),
            account_ids: Vec::new(),
            account_nav: Vec::new(),
            account_nav_valid: Vec::new(),
            position_posting_keys: Vec::new(),
            position_posting_lots: Vec::new(),
            position_posting_basis: Vec::new(),
            reservation_metadata: Vec::new(),
            reservation_metadata_u64: Vec::new(),
            reservation_resources: Vec::new(),
            position_realized_counts: Vec::new(),
            liquidity_counts: Vec::new(),
            transfer_claims: Vec::new(),
            carry_visited: 0,
            carry_trace_rows_v1: 0,
            carry_observations: 0,
            carry_shortfalls: 0,
            carry_rejected: 0,
            carry_pending_events: 0,
            lifecycle_status: "NOT_REQUESTED",
            carry_outstanding: Vec::new(),
            carry_trace: Vec::new(),
            carry_liquidity: Vec::new(),
            fx_validity_metadata: Vec::new(),
            fx_validity_ids: Vec::new(),
            product_trace_meta: vec![],
            product_trace_basis: vec![],
            product_claims: vec![],
            product_basis_keys: vec![],
            product_trade_basis: vec![],
            product_risk_meta: vec![],
            product_risk_values: vec![],
            product_risk_valid: vec![],
            product_scenario_ids: vec![],
            product_scenario_values: vec![],
            product_scenario_valid: vec![],
            product_status: vec![],
            product_risk_as_of: None,
            product_risk_event_id: None,
            product_risk_base_nav: None,
            product_profile_meta: vec![],
            product_profile_strike: vec![],
            financial_risk: None,
            financial_risk_uses_committed_prices: false,
            order_execution: None,
            modeled_bar_path_fills: None,
            modeled_bar_funding_episodes: Ok(None),
        };
        if let Some(valuation) = valuation {
            for (id, nav) in &valuation.accounts {
                result.account_ids.push(id.0);
                result.account_nav.push(nav.unwrap_or(0.0));
                result.account_nav_valid.push(nav.is_some());
            }
        }
        for (key, balance) in &account.state().balances {
            result.balance_keys.extend([key.0.0, u32::from(key.1.0)]);
            result.balance_counts.extend(balance.fields());
            if let Ok(liquidity) = account.liquidity(*key) {
                result.liquidity_counts.extend([
                    liquidity.available_balance,
                    liquidity.spendable_count,
                    liquidity.reserved_count,
                    liquidity.locked_count,
                    liquidity.borrow_capacity_count,
                ]);
            }
        }
        let hedge = account.has_hedge_positions();
        for (key, position) in &account.state().positions {
            let (account_id, instrument, side) = split_position_key_v1(*key)
                .expect("native account contains validated position keys");
            result.position_keys.extend([account_id.0, instrument.0]);
            if hedge {
                result.position_sides.push(match side {
                    PositionSideV1::Net => 0,
                    PositionSideV1::Long => 1,
                    PositionSideV1::Short => 2,
                });
            }
            result.position_lots.push(position.lots);
            result.position_basis.push(position.average_entry);
            result
                .position_realized_counts
                .push(position.realized_native_count);
        }
        for reservation in account.state().reservations.values() {
            result.reservation_metadata_u64.extend([
                reservation.id,
                u64::from(reservation.account.0),
                reservation.parent_id,
                reservation.package_id,
            ]);
            result.reservation_metadata.extend([
                reservation.id as i64,
                i64::from(reservation.account.0),
                reservation.parent_id as i64,
                reservation.package_id as i64,
            ]);
            for amount in &reservation.remaining {
                result.reservation_resources.extend([
                    reservation.id as i64,
                    i64::from(amount.currency.0),
                    amount.count,
                ]);
            }
        }
        for claim in account.state().transfer_claims.values() {
            result.transfer_claims.extend([
                claim.claim_id as i64,
                i64::from(claim.from.0),
                i64::from(claim.to.0),
                i64::from(claim.amount.currency.0),
                claim.amount.count,
            ]);
        }
        for posting in account.postings() {
            result.posting_metadata.extend([
                posting.operation_id as i64,
                posting.source_event_id as i64,
                posting.economic_at,
                posting.available_at,
                i64::from(posting.account.0),
                i64::from(posting.currency.0),
                posting.bucket as i64,
            ]);
            result
                .posting_counts
                .extend([posting.before_count, posting.after_count]);
        }
        for flow in account.flows() {
            result.capital_flows.extend([
                flow.operation_id as i64,
                flow.economic_at,
                flow.from.map_or(-1, |v| i64::from(v.0)),
                flow.to.map_or(-1, |v| i64::from(v.0)),
                i64::from(flow.amount.currency.0),
                flow.amount.count,
            ]);
        }
        for posting in account.position_postings() {
            result.position_posting_keys.extend([
                posting.operation_id as i64,
                posting.source_event_id as i64,
                posting.economic_at,
                posting.available_at,
                i64::from(posting.key.0.0),
                i64::from(posting.key.1.0),
            ]);
            result
                .position_posting_lots
                .extend([posting.before.lots, posting.after.lots]);
            result
                .position_posting_basis
                .extend([posting.before.average_entry, posting.after.average_entry]);
        }
        result
    }

    pub(crate) fn attach_carry(&mut self, report: CarryReportV1, ladder: Vec<LiquidityPointV1>) {
        self.actual_work = self
            .actual_work
            .clone()
            .with_controller_work(report.bar_controller_work);
        if let Some(value) = report.command_work {
            self.actual_work = self.actual_work.clone().with_carry_commands(
                value,
                report.work_order_contract,
                report.work_bar_controller_contract,
            );
        }
        self.bar_controller_snapshot = report.bar_controller.clone();
        for row in &report.fx_validity {
            self.fx_validity_ids.extend([
                u64::from(row.asset.0),
                row.event_id,
                row.source_id,
                row.source_sequence,
            ]);
            self.fx_validity_metadata.extend([
                row.economic_at,
                row.available_at,
                row.received_at,
                i64::from(row.revision),
                row.invalid_reason.map_or(0, |reason| reason as i64),
            ]);
        }
        self.order_execution = report.order_execution.clone();
        self.attach_product(&report.product_state, &report.product_trace);
        self.carry_visited = report.visited;
        self.carry_trace_rows_v1 = report.trace.len();
        self.carry_observations = report.observations;
        self.carry_shortfalls = report.shortfalls;
        self.carry_rejected = report.rejected;
        self.carry_pending_events = report.pending_events;
        self.lifecycle_status = if report.outstanding.is_empty() && report.pending_events == 0 {
            "NO_OUTSTANDING_OBLIGATIONS"
        } else {
            "OUTSTANDING_OR_CENSORED"
        };
        self.carry_outstanding = report.outstanding;
        for row in report.trace {
            self.carry_trace.extend([
                row.event_id as i64,
                row.economic_at,
                row.available_at,
                row.account.map_or(-1, |a| i64::from(a.0)),
                row.currency.map_or(-1, |c| i64::from(c.0)),
                row.eligible_count,
                row.amount_count,
                row.requested_count,
                row.disposition as i64,
            ]);
        }
        for row in ladder {
            self.carry_liquidity.extend([
                i64::from(row.account.0),
                i64::from(row.currency.0),
                row.available,
                row.reserved,
                row.locked,
                row.receivable,
                row.principal,
                row.interest,
                i64::from(row.recalled),
                row.due_shortfall,
            ]);
        }
    }
}

#[pymethods]
impl FinancialReplayOutputCore {
    fn financial_stream_metadata_v2<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.stream_observation
            .as_ref()
            .map(|value| value.dictionary(py))
            .transpose()
    }
    fn financial_revised_audit_metadata_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.audit_facts
            .as_ref()
            .and_then(|facts| facts.revised())
            .map(|facts| facts.metadata(py))
            .transpose()
    }
    fn financial_revised_audit_page_v1<'py>(
        &self,
        py: Python<'py>,
        section: &Bound<'py, PyAny>,
        start: &Bound<'py, PyAny>,
        limit: &Bound<'py, PyAny>,
        maximum_cells: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, pyo3::types::PyDict>> {
        self.audit_facts
            .as_ref()
            .and_then(|facts| facts.revised())
            .ok_or_else(|| {
                pyo3::exceptions::PyValueError::new_err("revised financial audit unavailable")
            })?
            .page(py, section, start, limit, maximum_cells)
    }
    fn financial_audit_metadata_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.audit_facts
            .as_ref()
            .map(|facts| facts.metadata(py))
            .transpose()
    }
    fn financial_actual_clock_metadata_v2<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.audit_facts
            .as_ref()
            .map_or(Ok(None), |facts| facts.actual_clock_metadata_v2(py))
    }
    fn financial_action_receipt_frontier_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.audit_facts
            .as_ref()
            .map_or(Ok(None), |facts| facts.action_receipt_frontier_v1(py))
    }
    fn financial_terminal_order_feedback_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<(Bound<'py, pyo3::types::PyBytes>, Vec<u64>)> {
        self.audit_facts.as_ref()?.terminal_order_feedback_v1(py)
    }
    fn financial_working_order_handoff_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<WorkingOrderHandoffTuple<'py>> {
        self.audit_facts.as_ref()?.working_order_handoff_v1(py)
    }
    fn financial_imported_correction_handoff_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<Bound<'py, pyo3::types::PyBytes>> {
        self.audit_facts.as_ref()?.correction_handoff_v1(py)
    }
    fn financial_imported_funding_handoff_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<FundingHandoffTuple<'py>> {
        self.audit_facts.as_ref()?.funding_handoff_v1(py)
    }
    fn financial_funding_fixing_anchors_v1(
        &self,
    ) -> Option<crate::financial_audit::FundingFixingAnchorsV1> {
        self.audit_facts.as_ref()?.funding_fixing_anchors_v1()
    }
    fn financial_imported_product_lifecycle_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<ProductLifecycleHandoffTuple<'py>> {
        self.audit_facts.as_ref()?.product_lifecycle_v1(py)
    }
    fn financial_terminal_correction_orders_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> Option<(Bound<'py, pyo3::types::PyBytes>, Vec<u64>)> {
        self.audit_facts.as_ref()?.terminal_correction_orders_v1(py)
    }
    fn financial_actual_clock_page_v2<'py>(
        &self,
        py: Python<'py>,
        section: &Bound<'py, PyAny>,
        start: &Bound<'py, PyAny>,
        limit: &Bound<'py, PyAny>,
        maximum_cells: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, pyo3::types::PyDict>> {
        self.audit_facts
            .as_ref()
            .ok_or_else(|| {
                pyo3::exceptions::PyValueError::new_err("financial audit was not requested")
            })?
            .actual_clock_page_v2(py, section, start, limit, maximum_cells)
    }
    fn financial_audit_page_v1<'py>(
        &self,
        py: Python<'py>,
        section: &Bound<'py, PyAny>,
        start: &Bound<'py, PyAny>,
        limit: &Bound<'py, PyAny>,
        maximum_cells: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, pyo3::types::PyDict>> {
        self.audit_facts
            .as_ref()
            .ok_or_else(|| {
                pyo3::exceptions::PyValueError::new_err("financial audit was not requested")
            })?
            .page(py, section, start, limit, maximum_cells)
    }
    #[getter]
    fn actual_work(&self) -> crate::financial_work::FinancialActualWorkCore {
        self.actual_work.clone()
    }
    #[getter]
    fn bar_controller<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.bar_controller_snapshot
            .as_ref()
            .map(|value| crate::bar_controller_output::report(py, value))
            .transpose()
    }
    #[getter]
    fn observation_history(
        &self,
    ) -> Option<crate::financial_observations::FinancialObservationOutputCore> {
        self.observations
            .as_ref()
            .map(crate::financial_observations::FinancialObservationOutputCore::adapt)
    }
    #[getter]
    fn order_execution(&self) -> PyResult<Option<crate::order_output::OrderExecutionOutputCore>> {
        self.order_execution
            .as_ref()
            .map(crate::order_output::OrderExecutionOutputCore::adapt)
            .transpose()
    }
    fn modeled_bar_path_fills_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        use pyo3::types::{PyDict, PyList};
        use quantbt_engine::session::ModeledPathV1;
        let Some(fills) = &self.modeled_bar_path_fills else {
            return Ok(None);
        };
        let rows = PyList::empty(py);
        for fill in fills {
            let row = PyDict::new(py);
            row.set_item("report_id", fill.report_id)?;
            row.set_item("operation_id", fill.operation_id)?;
            row.set_item("source_event_id", fill.source_event_id)?;
            row.set_item("source_id", fill.source_id)?;
            row.set_item("source_sequence", fill.source_sequence)?;
            row.set_item("bar_open_at", fill.bar_open_at)?;
            row.set_item("bar_close_at", fill.bar_close_at)?;
            row.set_item(
                "path",
                match fill.path {
                    ModeledPathV1::OHLC => "OHLC",
                    ModeledPathV1::OLHC => "OLHC",
                },
            )?;
            row.set_item("segment", fill.segment)?;
            row.set_item("distance_ticks", fill.distance_ticks)?;
            row.set_item("price_ticks", fill.price_ticks)?;
            if let Some(at) = fill.modeled_arrival_at {
                row.set_item("modeled_arrival_at", at)?;
            }
            if let Some(protection) = fill.protection {
                let proof = PyDict::new(py);
                proof.set_item(
                    "authorization_report_id",
                    protection.authorization_report_id,
                )?;
                proof.set_item("command_event_id", protection.command_event_id)?;
                proof.set_item("revision_id", protection.revision_id)?;
                if let Some((event, cursor, price)) = protection.trigger {
                    proof.set_item("trigger_event_id", event)?;
                    proof.set_item("trigger_segment", cursor.segment)?;
                    proof.set_item("trigger_distance_ticks", cursor.distance_ticks)?;
                    proof.set_item("trigger_price_ticks", price)?;
                }
                row.set_item("protection", proof)?;
            }
            if let Some(maintenance) = fill.maintenance {
                let proof = PyDict::new(py);
                proof.set_item("mandate_event_id", maintenance.mandate_event_id)?;
                proof.set_item("quote_event_id", maintenance.quote_event_id)?;
                proof.set_item("quote_source_id", maintenance.quote_source_id)?;
                proof.set_item("quote_source_sequence", maintenance.quote_source_sequence)?;
                proof.set_item("quote_available_at", maintenance.quote_available_at)?;
                proof.set_item("quote_received_at", maintenance.quote_received_at)?;
                if maintenance.priority != 0 {
                    proof.set_item("priority", maintenance.priority)?;
                }
                row.set_item("maintenance", proof)?;
            }
            rows.append(row)?;
        }
        let result = PyDict::new(py);
        result.set_item("schema", "quantbt.modeled_bar_path_fills.v1")?;
        result.set_item("evidence_class", "modeled_path")?;
        result.set_item("rows", rows)?;
        Ok(Some(result))
    }

    fn modeled_bar_funding_episodes_v1<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        use pyo3::types::{PyDict, PyList};

        let Some(episodes) = self
            .modeled_bar_funding_episodes
            .as_ref()
            .map_err(|error| {
                pyo3::exceptions::PyValueError::new_err(format!(
                    "BAR1M funding episode custody: {error}"
                ))
            })?
        else {
            return Ok(None);
        };
        let visit_object = |visit: &ModeledBarFundingVisitV1| -> PyResult<Bound<'py, PyDict>> {
            let item = PyDict::new(py);
            item.set_item("source_event_id", visit.source_event_id)?;
            item.set_item("source_id", visit.source_id)?;
            item.set_item("source_sequence", visit.source_sequence)?;
            item.set_item("source_economic_at", visit.source_economic_at)?;
            item.set_item("source_available_at", visit.source_available_at)?;
            item.set_item("source_received_at", visit.source_received_at)?;
            item.set_item("visit_event_id", visit.visit_event_id)?;
            item.set_item("visit_dispatch", visit.visit_dispatch)?;
            item.set_item("booked_at", visit.booked_at)?;
            item.set_item("received_at", visit.received_at)?;
            Ok(item)
        };
        let rows = PyList::empty(py);
        for episode in episodes {
            let item = PyDict::new(py);
            item.set_item("payment_event_id", episode.payment_event_id)?;
            item.set_item("revision", episode.revision)?;
            item.set_item("account", episode.account.0)?;
            item.set_item("instrument", episode.instrument.0)?;
            item.set_item(
                "position_side",
                match episode.position_side {
                    PositionSideV1::Net => "net",
                    PositionSideV1::Long => "long",
                    PositionSideV1::Short => "short",
                },
            )?;
            item.set_item("settlement_currency", episode.settlement_currency.0)?;
            item.set_item("opening_operation_id", episode.opening_operation_id)?;
            item.set_item("eligible_lots", episode.eligible_lots)?;
            item.set_item("requested_lots", episode.requested_lots)?;
            item.set_item("amount_count", episode.amount_count)?;
            item.set_item("cash_operation_id", episode.cash_operation_id)?;
            item.set_item("account_report_id", episode.account_report_id)?;
            item.set_item("fixing", visit_object(&episode.fixing)?)?;
            item.set_item("settlement", visit_object(&episode.settlement)?)?;
            rows.append(item)?;
        }
        let result = PyDict::new(py);
        result.set_item("schema", "quantbt.modeled_bar_funding_episodes.v1")?;
        result.set_item("evidence_class", "modeled_path")?;
        result.set_item("rows", rows)?;
        Ok(Some(result))
    }

    #[getter]
    fn carry_trace<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.carry_trace.clone())
    }
    #[getter]
    fn fx_validity_metadata<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.fx_validity_metadata.clone())
    }
    #[getter]
    fn fx_validity_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.fx_validity_ids.clone())
    }
    #[getter]
    fn fx_validity_schema(&self) -> Vec<(&'static str, &'static str, Vec<&'static str>)> {
        vec![
            (
                "fx_validity_ids",
                "uint64",
                vec!["asset", "event_id", "source_id", "source_sequence"],
            ),
            (
                "fx_validity_metadata",
                "int64",
                vec![
                    "economic_at",
                    "available_at",
                    "received_at",
                    "revision",
                    "invalid_reason",
                ],
            ),
        ]
    }
    #[getter]
    fn product_trace_metadata<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.product_trace_meta.clone())
    }
    #[getter]
    fn product_trace_basis<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.product_trace_basis.clone())
    }
    #[getter]
    fn product_pending_claims<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.product_claims.clone())
    }
    #[getter]
    fn product_basis_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.product_basis_keys.clone())
    }
    #[getter]
    fn product_trade_basis<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.product_trade_basis.clone())
    }
    #[getter]
    fn product_risk_metadata<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.product_risk_meta.clone())
    }
    #[getter]
    fn product_risk_values<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.product_risk_values.clone())
    }
    #[getter]
    fn product_risk_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.product_risk_valid.clone())
    }
    #[getter]
    fn product_profile_metadata<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.product_profile_meta.clone())
    }
    #[getter]
    fn product_profile_strike<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.product_profile_strike.clone())
    }
    #[getter]
    fn product_scenario_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.product_scenario_ids.clone())
    }
    #[getter]
    fn product_scenario_values<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.product_scenario_values.clone())
    }
    #[getter]
    fn product_scenario_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.product_scenario_valid.clone())
    }
    #[getter]
    fn carry_liquidity<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.carry_liquidity.clone())
    }
    #[getter]
    fn balance_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.balance_keys.clone())
    }
    #[getter]
    fn balance_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.balance_counts.clone())
    }
    #[getter]
    fn position_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.position_keys.clone())
    }
    #[getter]
    fn position_sides<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u8>> {
        readonly(py, self.position_sides.clone())
    }

    #[getter]
    fn position_lots<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.position_lots.clone())
    }
    #[getter]
    fn position_basis<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.position_basis.clone())
    }
    #[getter]
    fn posting_metadata<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.posting_metadata.clone())
    }
    #[getter]
    fn posting_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.posting_counts.clone())
    }
    #[getter]
    fn capital_flows<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.capital_flows.clone())
    }
    #[getter]
    fn account_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.account_ids.clone())
    }
    #[getter]
    fn account_nav<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.account_nav.clone())
    }
    #[getter]
    fn account_nav_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.account_nav_valid.clone())
    }
    #[getter]
    fn position_posting_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.position_posting_keys.clone())
    }
    #[getter]
    fn position_posting_lots<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.position_posting_lots.clone())
    }
    #[getter]
    fn position_posting_basis<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(py, self.position_posting_basis.clone())
    }
    #[getter]
    fn reservation_metadata<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray1<i64>>> {
        if self
            .reservation_metadata_u64
            .iter()
            .any(|id| *id > i64::MAX as u64)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "legacy signed reservation metadata cannot represent these IDs; use reservation_metadata_u64",
            ));
        }
        Ok(readonly(py, self.reservation_metadata.clone()))
    }
    #[getter]
    fn reservation_metadata_u64<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.reservation_metadata_u64.clone())
    }
    #[getter]
    fn reservation_resources<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.reservation_resources.clone())
    }
    #[getter]
    fn position_realized_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.position_realized_counts.clone())
    }
    #[getter]
    fn liquidity_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.liquidity_counts.clone())
    }
    fn risk_summary<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, pyo3::types::PyDict>>> {
        self.financial_risk
            .as_ref()
            .map(|risk| {
                let report = crate::risk_output::report(py, risk)?;
                if self.financial_risk_uses_committed_prices {
                    report.set_item("actual_price_basis", "committed_carry_prices_v2")?;
                }
                Ok(report)
            })
            .transpose()
    }
    #[getter]
    fn risk_unit_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(
            py,
            self.financial_risk.as_ref().map_or_else(Vec::new, |r| {
                r.actual.units.iter().map(|u| u.account.0).collect()
            }),
        )
    }
    #[getter]
    fn risk_unit_values<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<f64>> {
        readonly(
            py,
            self.financial_risk.as_ref().map_or_else(Vec::new, |r| {
                r.actual
                    .units
                    .iter()
                    .flat_map(crate::risk_output::unit_values)
                    .map(|v| v.unwrap_or(0.0))
                    .collect()
            }),
        )
    }
    #[getter]
    fn risk_unit_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(
            py,
            self.financial_risk.as_ref().map_or_else(Vec::new, |r| {
                r.actual
                    .units
                    .iter()
                    .flat_map(crate::risk_output::unit_values)
                    .map(|v| v.is_some())
                    .collect()
            }),
        )
    }
    #[getter]
    fn withdrawable_status(&self) -> &'static str {
        "UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE"
    }
    #[getter]
    fn available_margin_status(&self) -> &'static str {
        "UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE"
    }
    #[getter]
    fn transfer_claims<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.transfer_claims.clone())
    }
}
