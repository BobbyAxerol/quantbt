//! Cold parent reconciliation uses real child orders, never a financial replay.
use super::*;
use crate::{
    account::native_currency::*,
    orders::{algorithms_v1::*, lifecycle_v1::*},
};

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct AlgorithmExecutionOutputV1 {
    pub known: AlgorithmOutputV1,
    pub as_of: i64,
    pub audit_available: bool,
    /// Parent demand units, except explicitly named *_lots fields.
    pub actual_filled_count: i64,
    pub actual_entry_fill_lots: i64,
    pub actual_exit_fill_lots: i64,
    pub actual_working_count: i64,
    pub actual_pending_count: i64,
    pub actual_unreleased_count: i64,
    pub actual_terminal_unfilled_count: i64,
    #[serde(with="crate::checkpoint_codec::labels::required") ]
    pub actual_status: crate::checkpoint_codec::labels::Label,
}

impl OrderExecutionStateV1 {
    pub(super) fn algorithm_output(
        &self,
        retention: FinancialRetentionV1,
        as_of: i64,
    ) -> FinancialResult<Vec<AlgorithmExecutionOutputV1>> {
        self.algorithms
            .values()
            .map(|state| {
                let mut known = state.output();
                let (mut filled, mut entry, mut exit, mut working, mut pending) =
                    (0_i64, 0_i64, 0_i64, 0_i64, 0_i64);
                for child in &known.children {
                    let Some(order) = self
                        .aliases
                        .resolve(child.order_id as i64)
                        .and_then(|handle| self.orders.get(handle))
                    else {
                        continue;
                    };
                    if child.role == AlgorithmChildRoleV1::Entry {
                        let q = order.lifecycle.quantities();
                        filled = filled
                            .checked_add(
                                i64::try_from(q.filled).map_err(|_| FinancialErrorV1::Overflow)?,
                            )
                            .ok_or(FinancialErrorV1::Overflow)?;
                        entry = entry
                            .checked_add(order.actual_fill_lots)
                            .ok_or(FinancialErrorV1::Overflow)?;
                        let w = i64::try_from(q.working).map_err(|_| FinancialErrorV1::Overflow)?;
                        if matches!(
                            order.lifecycle.pending_action(),
                            Some(PendingActionV1::Cancel(_) | PendingActionV1::Amend(_))
                        ) {
                            pending = pending.checked_add(w).ok_or(FinancialErrorV1::Overflow)?;
                        } else {
                            working = working.checked_add(w).ok_or(FinancialErrorV1::Overflow)?;
                        }
                        pending = pending
                            .checked_add(
                                i64::try_from(q.pending_submission)
                                    .map_err(|_| FinancialErrorV1::Overflow)?,
                            )
                            .ok_or(FinancialErrorV1::Overflow)?;
                    } else {
                        exit = exit
                            .checked_add(order.actual_fill_lots)
                            .ok_or(FinancialErrorV1::Overflow)?;
                    }
                }
                let target = known.original_target_count;
                let free = target
                    .checked_sub(filled)
                    .and_then(|v| v.checked_sub(working))
                    .and_then(|v| v.checked_sub(pending))
                    .ok_or(FinancialErrorV1::Overflow)?;
                let stopped = as_of >= known.spec.deadline_at
                    || known.status == AlgorithmStatusV1::Incomplete;
                let status = if free < 0 {
                    "OVER_TARGET"
                } else if filled == target {
                    "COMPLETE"
                } else if stopped && working == 0 && pending == 0 {
                    "INCOMPLETE"
                } else {
                    "CENSORED_OR_WORKING"
                };
                if retention != FinancialRetentionV1::Audit {
                    known.children.clear();
                    known.trace.clear();
                }
                Ok(AlgorithmExecutionOutputV1 {
                    known,
                    as_of,
                    audit_available: retention == FinancialRetentionV1::Audit,
                    actual_filled_count: filled,
                    actual_entry_fill_lots: entry,
                    actual_exit_fill_lots: exit,
                    actual_working_count: working,
                    actual_pending_count: pending,
                    actual_unreleased_count: if stopped { 0 } else { free.max(0) },
                    actual_terminal_unfilled_count: if stopped { free.max(0) } else { 0 },
                    actual_status: status,
                })
            })
            .collect()
    }
}
