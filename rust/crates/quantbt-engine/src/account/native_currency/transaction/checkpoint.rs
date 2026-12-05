//! Structural and retained-posting checks. Validation never applies a fill.
use super::*;
impl FinancialAccountV1 {
    pub(crate) fn validate_durable_checkpoint(&self) -> FinancialResult<()> {
        let invalid = || FinancialErrorV1::InvalidInput("invalid durable financial account");
        if self.poisoned
            || self.owner == 0
            || self.history.len() > self.plan.maximum_operations
            || self.applied.len() != self.history.len()
            || self
                .history
                .iter()
                .any(|op| self.applied.get(&op.operation_id) != Some(op))
            || self.source_applied
                != self
                    .history
                    .iter()
                    .map(|op| ((op.source_event_id, op.revision), op.operation_id))
                    .collect()
            || self.last_committed != self.history.last().map(|op| op.operation_id)
            || self.last_available_at != self.history.last().map(|op| op.available_at)
            || self
                .history
                .windows(2)
                .any(|p| p[0].available_at > p[1].available_at)
            || self
                .original_nonzero_fill_count
                .is_some_and(|n| count_original_nonzero_fills(Some(0), &self.history) != Some(n))
        {
            return Err(invalid());
        }
        // Reuse opening-state validation for the terminal book; this creates
        // only an empty validation owner and never replays account operations.
        self.validate_position_book(&self.opening)?;
        let _validated = Self::new(Arc::clone(&self.plan), self.state.clone(), self.retention)?;
        let observed = self.last_available_at.unwrap_or(i64::MIN);
        let _audit = self.capture_audit_snapshot(
            observed,
            super::super::FinancialAuditBudgetV1::new(1_048_576, 1_048_576, 1_048_576, 8_388_608)?,
        )?;
        if let Some(revised) = &self.revised_audit {
            if revised.revised_audit.is_some() || revised.plan != self.plan {
                return Err(invalid());
            }
            revised.validate_durable_checkpoint()?;
        }
        Ok(())
    }
}
