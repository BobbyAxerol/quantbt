//! Check a recorded prefix using retained authority before publishing a restore.
use super::{binding::validate_recorded_limit, super::quantities::reduction_fits};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::OrderActionV1, lifecycle_v1::ReportAdmissionV1},
};
use std::collections::BTreeMap;

impl CarrySessionV1 {
    pub(in crate::account::carry) fn validate_recorded_stream_checkpoint(&self) -> FinancialResult<()> {
        let Some(owner) = &self.order_execution else { return Ok(()); };
        let mut reductions = BTreeMap::new();
        let mut spot_reductions = BTreeMap::new();
        for event in self.economic.values() {
            let CarryActionV1::Order(OrderActionV1::ObservedReport {
                report, admission, operation: Some(operation),
            }) = &event.action else { continue; };
            // The link is published only after the order and financial fact
            // commit. A future report or an exact retry contributes no fill.
            let key = (report.order.0, report.id.0);
            let Some(Some((committed, _))) = owner.execution_operations.get(&key) else { continue; };
            if *committed != operation.operation_id { continue; }
            let order = i64::try_from(report.order.0).ok()
                .and_then(|id| owner.aliases.resolve(id))
                .and_then(|handle| owner.orders.get(handle))
                .ok_or(FinancialErrorV1::InvalidInput("recorded checkpoint lacks the original order"))?;
            let fact = match &operation.kind {
                FinancialOperationKindV1::Correction { replacement, .. } => replacement,
                _ => operation,
            };
            let (lots, ticks) = self.recorded_lots(self.order_binding(order)?, order, fact)?;
            if lots == 0 { continue; }
            validate_recorded_limit(order, report, ticks)?;
            if order.place.reduce_only && matches!(admission, ReportAdmissionV1::Original) {
                match fact.kind {
                    FinancialOperationKindV1::PositionFill { account, instrument, lots, .. } => {
                        reductions.insert(*committed, ((account, instrument), lots));
                    }
                    FinancialOperationKindV1::SpotFill { account, base, base_count, .. } if base_count < 0 => {
                        spot_reductions.insert(*committed, (account, base));
                    }
                    _ => return Err(FinancialErrorV1::InvalidInput("recorded checkpoint lacks an owned inventory reduction")),
                }
            }
        }
        for posting in &self.account.position_postings {
            if let Some((key, lots)) = reductions.remove(&posting.operation_id)
                && (posting.key != key || !reduction_fits(posting.before.lots, lots)
                    || posting.before.lots.checked_add(lots) != Some(posting.after.lots))
            {
                return Err(FinancialErrorV1::InvalidInput("recorded reduce-only checkpoint execution exceeded the owned position"));
            }
        }
        if !reductions.is_empty() {
            return Err(FinancialErrorV1::InvalidInput("recorded reduce-only checkpoint execution lacks its position posting"));
        }
        for posting in &self.account.postings {
            if spot_reductions.get(&posting.operation_id) == Some(&(posting.account, posting.currency))
                && posting.bucket == BalanceBucketV1::Available && (posting.before_count < 0 || posting.after_count < 0)
            {
                return Err(FinancialErrorV1::InvalidInput("recorded spot reduce-only checkpoint execution exceeded owned base"));
            }
        }
        self.validate_revised_reduce_only_checkpoint()
    }
}
