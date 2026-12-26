//! Current accounting vintage captured during the already required correction.
//! Appending committed facts copies journals; it never applies another account.
use super::{
    FinancialAuditBudgetV1, FinancialAuditCaptureV1,
    transaction::{FinancialAccountV1, FinancialStateV1},
    types::*,
};

pub(crate) struct RevisedAuditStageV1 {
    pub account: Box<FinancialAccountV1>,
    pub starts: [usize; 5],
}

impl FinancialAccountV1 {
    pub(crate) fn append_revised_facts(
        &mut self,
        state: &FinancialStateV1,
        operations: &[FinancialOperationV1],
        postings: &[NativePostingV1],
        positions: &[PositionPostingV1],
        flows: &[CapitalFlowV1],
        discrepancies: &[FinancialDiscrepancyV1],
    ) {
        self.state = state.clone();
        self.bases.clear(); // facts are copied here, not applied
        for operation in operations {
            self.applied
                .insert(operation.operation_id, operation.clone());
            self.source_applied.insert(
                (operation.source_event_id, operation.revision),
                operation.operation_id,
            );
            self.history.push(operation.clone());
            if operation
                .kind
                .position_fill()
                .is_some_and(|(_, _, _, lots, _)| lots != 0)
                || matches!(operation.kind, FinancialOperationKindV1::SpotFill { base_count, .. } if base_count != 0)
            {
                self.original_nonzero_fill_count = self
                    .original_nonzero_fill_count
                    .and_then(|n| n.checked_add(1));
            }
        }
        self.postings.extend_from_slice(postings);
        self.position_postings.extend_from_slice(positions);
        self.flows.extend_from_slice(flows);
        self.discrepancies.extend_from_slice(discrepancies);
        self.generation = self.history.len() as u64;
        self.last_committed = self.history.last().map(|o| o.operation_id);
        self.last_available_at = self.history.last().map(|o| o.available_at);
        self.posting_count = self.postings.len() as u64;
    }

    /// Separate revised lens; original capture is always the as-observed journal.
    pub fn capture_revised_audit_snapshot_v1(
        &self,
        observed_at: i64,
        budget: FinancialAuditBudgetV1,
    ) -> FinancialResult<Option<FinancialAuditCaptureV1>> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        self.revised_audit
            .as_ref()
            .map(|value| value.capture_audit_snapshot(observed_at, budget))
            .transpose()
    }
}
