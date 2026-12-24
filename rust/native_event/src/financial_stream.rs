//! Admission provenance, independent of financial mutation and outcome reduction.
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::account::{
    carry::{
        CarryActionV1, CarryBundleV1, CarryEventV1, FinancialInputReceiptV2,
        FinancialInputStreamV2, IMPORTED_CORRECTION_SETUP_ID, ImportedCorrectionHandoffV1,
        ImportedFundingBoundaryV3, ImportedFxBoundaryV1, ImportedProductBoundaryV1,
        ImportedProductLifecycleV1, validate_imported_opening_frontier,
    },
    native_currency::{
        FinancialErrorV1, FinancialOperationV1, FinancialPositionEffectV1, FinancialResult,
        SpentIdentitiesV1,
    },
};
use quantbt_engine::orders::execution_v1::{
    IMPORTED_RECEIPT_SETUP_ID, ImportedCashReceiptKindV1, ImportedCashReceiptV1,
    ImportedProductReceiptV1, ModeledWorkingOrderHandoffV1, OrderActionV1, TerminalOrderFeedbackV1,
    WorkingOrderHandoffV1,
};
use serde::{Deserialize, Serialize};

pub(crate) const DRIVER_SCHEMA: &str = "quantbt.native_financial_stream_driver.v2";
pub(crate) const MAX_ADMISSIONS: usize = 4096;
pub(crate) const MAX_BEFORE_BYTES: usize = 262_144;
pub(crate) fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(crate) struct AdmissionV2 {
    pub before_json: String,
    pub before_sha256: [u8; 32],
    pub generation: u64,
    pub input_identity: [u8; 32],
    pub horizon: i64,
    pub sealed_through: Option<i64>,
    pub financial_events: Option<usize>,
    pub carry_events: Option<usize>,
    pub duplicate_inputs: Option<usize>,
}
impl AdmissionV2 {
    pub fn complete(&mut self, receipt: &FinancialInputReceiptV2) {
        self.generation = receipt.generation;
        self.input_identity = receipt.input_identity;
        self.horizon = receipt.horizon;
        self.sealed_through = receipt.sealed_through;
        self.financial_events = Some(receipt.financial_events);
        self.carry_events = Some(receipt.carry_events);
        self.duplicate_inputs = Some(receipt.duplicate_inputs);
    }
    pub(crate) fn dictionary<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        out.set_item("before_json", &self.before_json)?;
        out.set_item("before_sha256", hex(&self.before_sha256))?;
        out.set_item("generation", self.generation)?;
        out.set_item("input_identity", hex(&self.input_identity))?;
        out.set_item("horizon", self.horizon)?;
        out.set_item("sealed_through", self.sealed_through)?;
        out.set_item("financial_events", self.financial_events)?;
        out.set_item("carry_events", self.carry_events)?;
        out.set_item("duplicate_inputs", self.duplicate_inputs)?;
        Ok(out)
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub(crate) struct StreamMetadataV2 {
    pub root_identity: [u8; 32],
    pub root_driver_policy: [u8; 32],
    pub execution_source: String,
    pub admissions: Vec<AdmissionV2>,
    pub finalized: bool,
}
impl StreamMetadataV2 {
    pub fn validate(&self, input: &FinancialInputStreamV2) -> PyResult<()> {
        if self.root_identity != input.root_identity()
            || self.admissions.is_empty()
            || self.admissions.len() > MAX_ADMISSIONS
            || input.generation().checked_add(1) != Some(self.admissions.len() as u64)
            || !matches!(
                self.execution_source.as_str(),
                "native" | "recorded_reports"
            )
        {
            return Err(PyValueError::new_err(
                "financial stream driver lineage differs from native owner",
            ));
        }
        for (generation, row) in self.admissions.iter().enumerate() {
            if row.generation != generation as u64
                || row.before_json.len() > MAX_BEFORE_BYTES
                || quantbt_engine::account::carry::financial_checkpoint_sha256_v2(
                    row.before_json.as_bytes(),
                ) != row.before_sha256
                || generation > 0 && row.horizon < self.admissions[generation - 1].horizon
            {
                return Err(PyValueError::new_err(
                    "financial stream admission chain integrity",
                ));
            }
        }
        let last = self.admissions.last().unwrap();
        let root = &self.admissions[0];
        if root.input_identity != input.root_input_identity()
            || root.horizon != input.root_horizon()
            || last.input_identity != input.current_input_identity()
            || last.horizon != input.horizon()
        {
            return Err(PyValueError::new_err(
                "financial stream admission/native input identity mismatch",
            ));
        }
        Ok(())
    }
    pub fn dictionary<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = PyDict::new(py);
        out.set_item("schema", "quantbt.financial_input_stream.v2")?;
        out.set_item("root_identity", hex(&self.root_identity))?;
        out.set_item("execution_source", &self.execution_source)?;
        out.set_item("finalized", self.finalized)?;
        let rows = PyList::empty(py);
        for row in &self.admissions {
            rows.append(row.dictionary(py)?)?;
        }
        out.set_item("admissions", rows)?;
        Ok(out)
    }
}
pub(crate) struct FinancialStreamDriverV2 {
    pub input: FinancialInputStreamV2,
    pub metadata: StreamMetadataV2,
    // Rebuilt from the supplied predecessor bound to the root admission's SHA.
    pub imported: Option<ImportedFinancialBoundaryV1>,
}

pub(crate) struct ImportedFinancialBoundaryV1 {
    pub opening_at: i64,
    pub products: ImportedProductBoundaryV1,
    pub fx: Option<ImportedFxBoundaryV1>,
    pub receipts: Vec<ImportedProductReceiptV1>,
    pub cash_receipts: Vec<ImportedCashReceiptV1>,
    pub position_receipts: std::collections::BTreeMap<u64, FinancialPositionEffectV1>,
    pub terminal_orders: Option<TerminalOrderFeedbackV1>,
    pub working_orders: Option<WorkingOrderHandoffV1>,
    pub modeled_working_orders: Option<ModeledWorkingOrderHandoffV1>,
    pub correction: Option<ImportedCorrectionHandoffV1>,
    pub funding: Option<ImportedFundingBoundaryV3>,
    pub product_lifecycle: Option<ImportedProductLifecycleV1>,
    /// Operation and source numbers already posted by the predecessors.
    pub spent: std::sync::Arc<SpentIdentitiesV1>,
}

impl ImportedFinancialBoundaryV1 {
    pub fn working_book(&self) -> Option<&WorkingOrderHandoffV1> {
        self.working_orders
            .as_ref()
            .or_else(|| self.modeled_working_orders.as_ref().map(|row| &row.book))
    }

    pub fn attach_receipts(
        &self,
        carry: &mut CarryBundleV1,
        operations: &[FinancialOperationV1],
    ) -> FinancialResult<()> {
        self.products
            .attach_dormant_claims(carry, self.opening_at)?;
        if let Some(funding) = &self.funding {
            funding.attach(carry, self.opening_at)?;
        }
        if let Some(lifecycle) = &self.product_lifecycle {
            lifecycle.attach(carry, self.opening_at)?;
        }
        if self.correction.is_some() && self.working_orders.is_none() {
            return Err(FinancialErrorV1::InvalidInput(
                "imported correction requires native working order state",
            ));
        }
        if self.receipts.is_empty()
            && self.cash_receipts.is_empty()
            && self.terminal_orders.is_none()
            && self.working_book().is_none()
        {
            return Ok(());
        }
        let mut configuration = carry.events.iter().filter(|event| {
            matches!(
                event.action,
                CarryActionV1::Order(OrderActionV1::Configure { .. })
            )
        });
        let setup = configuration.next().ok_or(FinancialErrorV1::InvalidInput(
            "imported receipt order setup",
        ))?;
        if configuration.next().is_some()
            || setup.available_at != self.opening_at
            || self.receipts.len() + self.cash_receipts.len() > 4096
            || !self.receipts.is_empty()
                && (!self.cash_receipts.is_empty()
                    || self.terminal_orders.is_some()
                    || self.working_book().is_some())
            || self.terminal_orders.is_some() && self.working_book().is_some()
            || self.modeled_working_orders.is_some()
                && (!self.position_receipts.is_empty() || self.working_orders.is_some())
        {
            return Err(FinancialErrorV1::InvalidInput(
                "imported receipt order setup",
            ));
        }
        if carry
            .events
            .iter()
            .any(|event| event.event_id == IMPORTED_RECEIPT_SETUP_ID)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if let Some(book) = self.working_book() {
            book.validate_new_submissions(&carry.events)?;
            book.validate_new_market_and_reports(&carry.events, operations)?;
        }
        let action = match (
            &self.terminal_orders,
            &self.working_orders,
            &self.modeled_working_orders,
        ) {
            (_, _, Some(handoff)) => {
                handoff.validate_new_inputs(&carry.events)?;
                OrderActionV1::ImportModeledWorkingOrdersV1 {
                    handoff: Box::new(handoff.clone()),
                    cash: self.cash_receipts.clone(),
                }
            }
            (terminal, working, None)
                if !self.position_receipts.is_empty()
                    || self.cash_receipts.iter().any(|row| {
                        matches!(
                            row.kind,
                            ImportedCashReceiptKindV1::PositionCorrection
                                | ImportedCashReceiptKindV1::PositionClaimCorrection
                        )
                    }) =>
            {
                OrderActionV1::ImportAccountReceiptsV2 {
                    cash: self.cash_receipts.clone(),
                    positions: self.position_receipts.clone(),
                    terminal: terminal.clone(),
                    working: working.clone().map(Box::new),
                }
            }
            (_, Some(handoff), None) => OrderActionV1::ImportWorkingOrdersV1 {
                handoff: Box::new(handoff.clone()),
                cash: self.cash_receipts.clone(),
            },
            (Some(order_reports), None, None) => OrderActionV1::ImportTerminalOrderReceiptsV1 {
                order_reports: order_reports.clone(),
                cash: self.cash_receipts.clone(),
            },
            (None, None, None) if self.cash_receipts.is_empty() => {
                OrderActionV1::ImportProductReceiptsV1(self.receipts.clone())
            }
            (None, None, None) => OrderActionV1::ImportCashReceiptsV1(self.cash_receipts.clone()),
        };
        carry.events.push(CarryEventV1 {
            event_id: IMPORTED_RECEIPT_SETUP_ID,
            source_id: (1 << 63) | IMPORTED_RECEIPT_SETUP_ID,
            source_sequence: 0,
            economic_at: self.opening_at,
            available_at: self.opening_at,
            received_at: self.opening_at,
            microstep: 0,
            revision: 0,
            causes: vec![setup.event_id],
            fees: Vec::new(),
            action: CarryActionV1::Order(action),
        });
        if let Some(book) = self.working_book() {
            carry.events.extend(book.inherited_inputs());
        }
        if let Some(handoff) = &self.modeled_working_orders {
            for event in handoff.inherited_business_events() {
                if carry
                    .events
                    .iter()
                    .any(|row| row.event_id == event.event_id)
                {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                carry.events.push(event);
            }
        }
        if let Some(handoff) = &self.correction {
            if carry
                .events
                .iter()
                .any(|event| event.event_id == IMPORTED_CORRECTION_SETUP_ID)
            {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            carry.events.push(CarryEventV1 {
                event_id: IMPORTED_CORRECTION_SETUP_ID,
                source_id: (1 << 63) | IMPORTED_CORRECTION_SETUP_ID,
                source_sequence: 0,
                economic_at: self.opening_at,
                available_at: self.opening_at,
                received_at: self.opening_at,
                microstep: 0,
                revision: 0,
                causes: vec![IMPORTED_RECEIPT_SETUP_ID],
                fees: Vec::new(),
                action: CarryActionV1::Order(OrderActionV1::ImportCorrectionHistoryV1(Box::new(
                    handoff.clone(),
                ))),
            });
        }
        Ok(())
    }

    pub fn validate_inputs(
        &self,
        financial: &[FinancialOperationV1],
        events: &[CarryEventV1],
    ) -> FinancialResult<()> {
        let history_start = self
            .funding
            .as_ref()
            .and_then(ImportedFundingBoundaryV3::history_start);
        validate_imported_opening_frontier(
            self.opening_at,
            history_start,
            financial.iter(),
            events.iter(),
        )?;
        if let Some(fx) = &self.fx {
            fx.validate_inputs(events.iter())?;
        }
        Ok(())
    }
}
#[derive(Clone)]
pub(crate) struct FinancialStreamObservationV2 {
    pub metadata: StreamMetadataV2,
    pub account_owner: u64,
    pub account_generation: u64,
    pub frontier: Option<i64>,
    pub chunk_complete: bool,
}
impl FinancialStreamObservationV2 {
    pub fn dictionary<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let out = self.metadata.dictionary(py)?;
        out.set_item("account_owner", self.account_owner)?;
        out.set_item("account_generation", self.account_generation)?;
        out.set_item("frontier", self.frontier)?;
        out.set_item("chunk_complete", self.chunk_complete)?;
        Ok(out)
    }
}
#[pyfunction]
pub(crate) fn financial_input_stream_descriptor_v2(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let out = PyDict::new(py);
    out.set_item("schema", "quantbt.financial_input_stream_descriptor.v2")?;
    out.set_item("checkpoint_magic", "QBTFC002")?;
    out.set_item("owner_metadata_max_bytes", 4_194_304)?;
    out.set_item("caller_max_bytes", 1_048_576)?;
    out.set_item("before_witness_max_bytes", MAX_BEFORE_BYTES)?;
    out.set_item("maximum_admissions", MAX_ADMISSIONS)?;
    out.set_item("root_binding", "BEFORE_ORIGINAL_EXECUTION")?;
    out.set_item("append_binding", "BEFORE_SUFFIX_ADMISSION")?;
    out.set_item("chunk_finalizes_observations", false)?;
    out.set_item("default_promotion", false)?;
    Ok(out)
}
