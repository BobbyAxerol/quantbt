//! Explicit, detached capture of retained canonical account facts. This is not
//! a checkpoint, action-completion source or NAV-mark source. In particular,
//! pending CarrySession obligations outside FinancialStateV1 are not captured.
use super::{FinancialAccountV1, transaction::FinancialStateV1, types::*};
use std::{collections::BTreeMap, sync::Arc};

/// Positive row caps, not estimates or permission to truncate. Operation rows
/// include every recursive correction replacement. State cells charge each
/// opening/terminal map entry, each reservation resource, each operation fee,
/// reservation-use header/resource, Reserve resource, flow and discrepancy.
/// Fixed-size payloads are included in their enclosing row. The immutable plan
/// is shared by Arc rather than copied and is outside these copied-row caps.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FinancialAuditBudgetV1 {
    maximum_operations: usize,
    maximum_cash_postings: usize,
    maximum_position_postings: usize,
    maximum_state_cells: usize,
}

impl FinancialAuditBudgetV1 {
    pub fn new(
        maximum_operations: usize,
        maximum_cash_postings: usize,
        maximum_position_postings: usize,
        maximum_state_cells: usize,
    ) -> FinancialResult<Self> {
        if [
            maximum_operations,
            maximum_cash_postings,
            maximum_position_postings,
            maximum_state_cells,
        ]
        .contains(&0)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "financial audit budget must be positive",
            ));
        }
        Ok(Self {
            maximum_operations,
            maximum_cash_postings,
            maximum_position_postings,
            maximum_state_cells,
        })
    }

    pub const fn maximum_operations(&self) -> usize {
        self.maximum_operations
    }
    pub const fn maximum_cash_postings(&self) -> usize {
        self.maximum_cash_postings
    }
    pub const fn maximum_position_postings(&self) -> usize {
        self.maximum_position_postings
    }
    pub const fn maximum_state_cells(&self) -> usize {
        self.maximum_state_cells
    }
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct FinancialAuditCountsV1 {
    operation_rows: usize,
    cash_posting_rows: usize,
    position_posting_rows: usize,
    state_cells: usize,
}

impl FinancialAuditCountsV1 {
    pub const fn operation_rows(&self) -> usize {
        self.operation_rows
    }
    pub const fn cash_posting_rows(&self) -> usize {
        self.cash_posting_rows
    }
    pub const fn position_posting_rows(&self) -> usize {
        self.position_posting_rows
    }
    pub const fn state_cells(&self) -> usize {
        self.state_cells
    }
}

/// Omission is not a complete empty population, including on an empty account.
#[derive(Debug, PartialEq)]
#[expect(
    clippy::large_enum_variant,
    reason = "Keep the public capture variant and its inline owned snapshot."
)]
pub enum FinancialAuditCaptureV1 {
    Omitted {
        retention: FinancialRetentionV1,
    },
    /// Complete committed retained journal only, not the whole original
    /// request/horizon, successful account execution or action completion.
    /// A nonpoisoned owner after failure can capture its committed prefix;
    /// adapters must separately join the original failure and disposition.
    Complete(FinancialAuditSnapshotV1),
}

/// Owned immutable original facts, never restated operations or derived PnL.
/// Counts, units, rounding and realized attribution retain the native typed
/// conventions in the shared plan and original before/after postings.
#[derive(Debug, PartialEq)]
pub struct FinancialAuditSnapshotV1 {
    plan: SharedFinancialPlanV1,
    opening: FinancialStateV1,
    terminal: FinancialStateV1,
    operations: Vec<FinancialOperationV1>,
    cash_postings: Vec<NativePostingV1>,
    position_postings: Vec<PositionPostingV1>,
    flows: Vec<CapitalFlowV1>,
    discrepancies: Vec<FinancialDiscrepancyV1>,
    owner: u64,
    generation: u64,
    last_committed_operation: Option<u64>,
    last_available_at: Option<i64>,
    posting_count: u64,
    original_nonzero_fill_count: Option<u64>,
    observed_at: i64,
    counts: FinancialAuditCountsV1,
}

impl FinancialAuditSnapshotV1 {
    pub fn plan(&self) -> &SharedFinancialPlanV1 {
        &self.plan
    }
    pub fn opening_state(&self) -> &FinancialStateV1 {
        &self.opening
    }
    pub fn terminal_state(&self) -> &FinancialStateV1 {
        &self.terminal
    }
    pub fn operations(&self) -> &[FinancialOperationV1] {
        &self.operations
    }
    pub fn cash_postings(&self) -> &[NativePostingV1] {
        &self.cash_postings
    }
    pub fn position_postings(&self) -> &[PositionPostingV1] {
        &self.position_postings
    }
    pub fn flows(&self) -> &[CapitalFlowV1] {
        &self.flows
    }
    pub fn discrepancies(&self) -> &[FinancialDiscrepancyV1] {
        &self.discrepancies
    }
    pub const fn owner(&self) -> u64 {
        self.owner
    }
    pub const fn generation(&self) -> u64 {
        self.generation
    }
    pub const fn last_committed_operation(&self) -> Option<u64> {
        self.last_committed_operation
    }
    pub const fn last_available_at(&self) -> Option<i64> {
        self.last_available_at
    }
    pub const fn posting_count(&self) -> u64 {
        self.posting_count
    }
    pub const fn original_nonzero_fill_count(&self) -> Option<u64> {
        self.original_nonzero_fill_count
    }
    pub const fn observed_at(&self) -> i64 {
        self.observed_at
    }
    pub const fn counts(&self) -> FinancialAuditCountsV1 {
        self.counts
    }
}

impl FinancialAccountV1 {
    /// Capture only when explicitly requested. Nothing calls this on commit,
    /// observation, historical queries or default score/compact paths.
    /// observed_at must cover the entire committed knowledge frontier; this
    /// does not filter a later account into an earlier historical snapshot.
    /// Completeness covers retained committed facts, not request success or
    /// horizon completion. Uncommitted work and external carry obligations
    /// cannot be inferred from this account-only snapshot.
    pub fn capture_audit_snapshot(
        &self,
        observed_at: i64,
        budget: FinancialAuditBudgetV1,
    ) -> FinancialResult<FinancialAuditCaptureV1> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if self.last_available_at.is_some_and(|at| at > observed_at) {
            return Err(FinancialErrorV1::InvalidInput(
                "financial audit knowledge frontier",
            ));
        }
        if self.history.len() != self.applied.len()
            || self.history.len() != self.source_applied.len()
            || self.history.len() > self.plan.maximum_operations
            || self.last_committed != self.history.last().map(|op| op.operation_id)
            || self.last_available_at != self.history.last().map(|op| op.available_at)
        {
            return Err(inconsistent_history());
        }
        // All variable-size copy counts are checked before any clone or
        // validation scratch allocation. Omitted captures copy no rows.
        let counts = if self.retention == FinancialRetentionV1::Audit {
            Some(self.audit_capture_counts(budget)?)
        } else {
            None
        };
        let order = self.audit_history_order(observed_at)?;
        let Some(counts) = counts else {
            if !self.postings.is_empty() || !self.position_postings.is_empty() {
                return Err(inconsistent_history());
            }
            return Ok(FinancialAuditCaptureV1::Omitted {
                retention: self.retention,
            });
        };
        self.validate_audit_postings(&order)?;
        self.assert_reservations()?;
        self.assert_claims()?;
        Ok(FinancialAuditCaptureV1::Complete(
            FinancialAuditSnapshotV1 {
                plan: Arc::clone(&self.plan),
                opening: self.opening.clone(),
                terminal: self.state.clone(),
                operations: self.history.iter().map(copy_operation).collect(),
                cash_postings: self.postings.clone(),
                position_postings: self.position_postings.clone(),
                flows: self.flows.clone(),
                discrepancies: self.discrepancies.clone(),
                owner: self.owner,
                generation: self.generation,
                last_committed_operation: self.last_committed,
                last_available_at: self.last_available_at,
                posting_count: self.posting_count,
                original_nonzero_fill_count: self.original_nonzero_fill_count(),
                observed_at,
                counts,
            },
        ))
    }

    fn audit_capture_counts(
        &self,
        budget: FinancialAuditBudgetV1,
    ) -> FinancialResult<FinancialAuditCountsV1> {
        let mut counts = FinancialAuditCountsV1::default();
        charge(
            &mut counts.cash_posting_rows,
            self.postings.len(),
            budget.maximum_cash_postings,
        )?;
        charge(
            &mut counts.position_posting_rows,
            self.position_postings.len(),
            budget.maximum_position_postings,
        )?;
        for state in [&self.opening, &self.state] {
            for rows in [
                state.balances.len(),
                state.positions.len(),
                state.reservations.len(),
                state.transfer_claims.len(),
            ] {
                charge(&mut counts.state_cells, rows, budget.maximum_state_cells)?;
            }
            for reservation in state.reservations.values() {
                charge(
                    &mut counts.state_cells,
                    reservation.remaining.len(),
                    budget.maximum_state_cells,
                )?;
            }
        }
        charge(
            &mut counts.state_cells,
            self.flows.len(),
            budget.maximum_state_cells,
        )?;
        charge(
            &mut counts.state_cells,
            self.discrepancies.len(),
            budget.maximum_state_cells,
        )?;
        for original in &self.history {
            let mut operation = original;
            loop {
                charge(&mut counts.operation_rows, 1, budget.maximum_operations)?;
                charge(
                    &mut counts.state_cells,
                    operation.fees.len(),
                    budget.maximum_state_cells,
                )?;
                if let Some(use_) = &operation.reservation {
                    charge(&mut counts.state_cells, 1, budget.maximum_state_cells)?;
                    charge(
                        &mut counts.state_cells,
                        use_.required_remainder.len(),
                        budget.maximum_state_cells,
                    )?;
                }
                if let FinancialOperationKindV1::Reserve(reservation) = &operation.kind {
                    charge(
                        &mut counts.state_cells,
                        reservation.remaining.len(),
                        budget.maximum_state_cells,
                    )?;
                }
                match &operation.kind {
                    FinancialOperationKindV1::Correction { replacement, .. } => {
                        operation = replacement
                    }
                    _ => break,
                }
            }
        }
        Ok(counts)
    }

    fn audit_history_order(&self, observed_at: i64) -> FinancialResult<BTreeMap<u64, usize>> {
        let mut order = BTreeMap::new();
        let mut previous_at = None;
        for (index, original) in self.history.iter().enumerate() {
            if self.applied.get(&original.operation_id) != Some(original)
                || self
                    .source_applied
                    .get(&(original.source_event_id, original.revision))
                    != Some(&original.operation_id)
                || order.insert(original.operation_id, index).is_some()
                || previous_at.is_some_and(|at| at > original.available_at)
            {
                return Err(inconsistent_history());
            }
            let mut operation = original;
            loop {
                if operation.available_at < operation.economic_at
                    || operation.available_at > observed_at
                {
                    return Err(inconsistent_history());
                }
                match &operation.kind {
                    FinancialOperationKindV1::Correction { replacement, .. } => {
                        operation = replacement
                    }
                    _ => break,
                }
            }
            previous_at = Some(original.available_at);
        }
        Ok(order)
    }

    fn validate_audit_postings(&self, order: &BTreeMap<u64, usize>) -> FinancialResult<()> {
        if u64::try_from(self.postings.len()).map_err(|_| FinancialErrorV1::Overflow)?
            != self.posting_count
        {
            return Err(inconsistent_history());
        }
        // Link recorded before/after values only. No operation is applied and
        // no cash/PnL delta, basis, mark, return or metric is recomputed.
        let mut cash = BTreeMap::new();
        let mut previous_index = 0;
        for posting in &self.postings {
            let (operation, index) = self.audit_posting_origin(order, posting.operation_id)?;
            let key = (posting.account, posting.currency);
            self.validate_key(key)?;
            let bucket = bucket_index(posting.bucket);
            let before = cash.get(&(key, bucket)).copied().unwrap_or_else(|| {
                self.opening
                    .balances
                    .get(&key)
                    .copied()
                    .unwrap_or_default()
                    .fields()[bucket]
            });
            if index < previous_index
                || posting.source_event_id != operation.source_event_id
                || posting.economic_at != operation.economic_at
                || posting.available_at != operation.available_at
                || posting.definition_revision != operation.definition_revision
                || posting.before_count != before
                || posting.before_count == posting.after_count
            {
                return Err(inconsistent_history());
            }
            cash.insert((key, bucket), posting.after_count);
            previous_index = index;
        }
        for key in self
            .opening
            .balances
            .keys()
            .chain(self.state.balances.keys())
        {
            self.validate_key(*key)?;
            let opening = self
                .opening
                .balances
                .get(key)
                .copied()
                .unwrap_or_default()
                .fields();
            let terminal = self
                .state
                .balances
                .get(key)
                .copied()
                .unwrap_or_default()
                .fields();
            for bucket in 0..7 {
                if cash
                    .get(&(*key, bucket))
                    .copied()
                    .unwrap_or(opening[bucket])
                    != terminal[bucket]
                {
                    return Err(inconsistent_history());
                }
            }
        }
        for (&(key, bucket), &after) in &cash {
            if self
                .state
                .balances
                .get(&key)
                .copied()
                .unwrap_or_default()
                .fields()[bucket]
                != after
            {
                return Err(inconsistent_history());
            }
        }
        let mut positions: BTreeMap<PositionKeyV1, &PositionPostingV1> = BTreeMap::new();
        let mut position_members = BTreeMap::new();
        previous_index = 0;
        for posting in &self.position_postings {
            let (operation, index) = self.audit_posting_origin(order, posting.operation_id)?;
            self.validate_position(posting.key.0, posting.key.1)?;
            let before = positions.get(&posting.key).map_or_else(
                || {
                    self.opening
                        .positions
                        .get(&posting.key)
                        .copied()
                        .unwrap_or_default()
                },
                |previous| previous.after,
            );
            let scope_matches = match operation.kind {
                FinancialOperationKindV1::PositionFill {
                    account,
                    instrument,
                    ..
                }
                | FinancialOperationKindV1::PositionSettlement {
                    account,
                    instrument,
                    ..
                }
                | FinancialOperationKindV1::PendingSettlementRevisionV2 {
                    account,
                    instrument,
                    ..
                }
                | FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                    account,
                    instrument,
                    ..
                } => posting.key == (account, instrument),
                FinancialOperationKindV1::Correction { .. } => true,
                _ => false,
            };
            if index < previous_index
                || posting.source_event_id != operation.source_event_id
                || posting.economic_at != operation.economic_at
                || posting.available_at != operation.available_at
                || posting.before != before
                || !scope_matches
                || position_members
                    .insert((posting.operation_id, posting.key), ())
                    .is_some()
            {
                return Err(inconsistent_history());
            }
            positions.insert(posting.key, posting);
            previous_index = index;
        }
        for operation in &self.history {
            if let FinancialOperationKindV1::PositionFill {
                account,
                instrument,
                ..
            }
            | FinancialOperationKindV1::PositionSettlement {
                account,
                instrument,
                ..
            }
            | FinancialOperationKindV1::PendingSettlementRevisionV2 {
                account,
                instrument,
                ..
            }
            | FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                account,
                instrument,
                ..
            } = operation.kind
                && !position_members.contains_key(&(operation.operation_id, (account, instrument)))
            {
                return Err(inconsistent_history());
            }
        }
        for key in self
            .opening
            .positions
            .keys()
            .chain(self.state.positions.keys())
            .chain(positions.keys())
        {
            self.validate_position(key.0, key.1)?;
            let after = positions.get(key).map_or_else(
                || self.opening.positions.get(key).copied().unwrap_or_default(),
                |posting| posting.after,
            );
            if self.state.positions.get(key).copied().unwrap_or_default() != after {
                return Err(inconsistent_history());
            }
        }
        for flow in &self.flows {
            let (operation, _) = self.audit_posting_origin(order, flow.operation_id)?;
            if flow.economic_at != operation.economic_at {
                return Err(inconsistent_history());
            }
        }
        Ok(())
    }

    fn audit_posting_origin(
        &self,
        order: &BTreeMap<u64, usize>,
        operation_id: u64,
    ) -> FinancialResult<(&FinancialOperationV1, usize)> {
        let index = *order.get(&operation_id).ok_or_else(inconsistent_history)?;
        Ok((&self.history[index], index))
    }
}

fn inconsistent_history() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("incomplete canonical financial audit history")
}

fn charge(count: &mut usize, additional: usize, maximum: usize) -> FinancialResult<()> {
    *count = count
        .checked_add(additional)
        .ok_or(FinancialErrorV1::Overflow)?;
    if *count > maximum {
        return Err(FinancialErrorV1::Capacity);
    }
    Ok(())
}

fn bucket_index(bucket: BalanceBucketV1) -> usize {
    match bucket {
        BalanceBucketV1::Available => 0,
        BalanceBucketV1::Reserved => 1,
        BalanceBucketV1::Locked => 2,
        BalanceBucketV1::Principal => 3,
        BalanceBucketV1::Interest => 4,
        BalanceBucketV1::Receivable => 5,
        BalanceBucketV1::Payable => 6,
    }
}

// Correction payloads are chains in the native type. Copy iteratively so the
// capture traversal and copying do not recurse through user-sized payloads.
fn copy_operation(operation: &FinancialOperationV1) -> FinancialOperationV1 {
    let mut ancestors = Vec::new();
    let mut leaf = operation;
    while let FinancialOperationKindV1::Correction {
        target,
        replacement,
    } = &leaf.kind
    {
        ancestors.push((leaf, *target));
        leaf = replacement;
    }
    let mut copy = copy_operation_with_kind(leaf, leaf.kind.clone());
    for (original, target) in ancestors.into_iter().rev() {
        copy = copy_operation_with_kind(
            original,
            FinancialOperationKindV1::Correction {
                target,
                replacement: Box::new(copy),
            },
        );
    }
    copy
}

fn copy_operation_with_kind(
    original: &FinancialOperationV1,
    kind: FinancialOperationKindV1,
) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: original.operation_id,
        source_event_id: original.source_event_id,
        causation_id: original.causation_id,
        correlation_id: original.correlation_id,
        economic_at: original.economic_at,
        available_at: original.available_at,
        definition_revision: original.definition_revision,
        revision: original.revision,
        kind,
        fees: original.fees.clone(),
        reservation: original.reservation.clone(),
    }
}

#[cfg(test)]
#[path = "audit_snapshot_tests.rs"]
mod tests;
