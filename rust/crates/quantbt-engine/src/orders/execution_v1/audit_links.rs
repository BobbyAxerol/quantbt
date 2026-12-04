//! Explicit capture of the native report-to-financial-operation authority.
use super::OrderExecutionStateV1;
use crate::account::native_currency::{
    FinancialAccountV1, FinancialCorrectionLineageV1, FinancialErrorV1, FinancialOperationKindV1,
    FinancialResult,
};
use std::collections::BTreeMap;

/// Exact native keys and values. A retained None is not an absent key. The
/// second ID in Some is the original financial source/root used by corrections,
/// not an inferred report ID, posting ID or FinancialOperation source_event_id.
pub type ExecutionOperationLinksV1 = BTreeMap<(u64, u64), Option<(u64, u64)>>;

#[derive(Debug, PartialEq, Eq)]
pub struct OrderExecutionAuditLinksV1 {
    owner: u64,
    generation: u64,
    links: ExecutionOperationLinksV1,
}

impl OrderExecutionAuditLinksV1 {
    pub const fn owner(&self) -> u64 {
        self.owner
    }
    pub const fn generation(&self) -> u64 {
        self.generation
    }
    pub fn links(&self) -> &ExecutionOperationLinksV1 {
        &self.links
    }
}

impl OrderExecutionStateV1 {
    pub(crate) fn audit_link_rows(&self) -> usize {
        self.execution_operations.len()
    }

    /// Read-only, detached copy of this map only. No report scan, ID arithmetic,
    /// account replay or default output materialization. The enclosing carry
    /// owner supplies retention, poison and knowledge-frontier authorization.
    pub(crate) fn capture_audit_links(
        &self,
        account: &FinancialAccountV1,
        max_rows: usize,
        inherited: Option<&FinancialCorrectionLineageV1>,
    ) -> FinancialResult<OrderExecutionAuditLinksV1> {
        if account.poisoned() || self.callback_failed() {
            return Err(FinancialErrorV1::Poisoned);
        }
        if self.owner != account.owner {
            return Err(FinancialErrorV1::StalePreview);
        }
        if max_rows == 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "execution audit budget must be positive",
            ));
        }
        if self.audit_link_rows() > max_rows {
            return Err(FinancialErrorV1::Capacity);
        }
        // Point-join only existing canonical identities. Report IDs in this
        // map can be source IDs, not the generated public report-book IDs.
        for &(operation_id, source_id) in self.execution_operations.values().flatten() {
            let operation = account
                .applied
                .get(&operation_id)
                .ok_or_else(invalid_link)?;
            let source = account
                .applied
                .get(&source_id)
                .or_else(|| inherited.and_then(|lineage| lineage.operation(source_id)))
                .ok_or_else(invalid_link)?;
            if operation.operation_id != operation_id
                || source.operation_id != source_id
                || matches!(source.kind, FinancialOperationKindV1::Correction { .. })
            {
                return Err(invalid_link());
            }
            match &operation.kind {
                FinancialOperationKindV1::Correction {
                    target,
                    replacement,
                } if *target == source_id && replacement.operation_id == source_id => {}
                FinancialOperationKindV1::Correction { .. } => return Err(invalid_link()),
                _ if operation_id != source_id => return Err(invalid_link()),
                _ => {}
            }
        }
        Ok(OrderExecutionAuditLinksV1 {
            owner: self.owner,
            generation: self.generation,
            links: self.execution_operations.clone(),
        })
    }
}

fn invalid_link() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("incomplete canonical execution operation link")
}
