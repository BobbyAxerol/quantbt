//! Check a recorded prefix using retained authority before publishing a restore.
use super::{binding::validate_recorded_limit, super::{quantities::reduction_fits, revised_reductions::validate_spot_reduction_postings}};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::{OrderActionV1, OrderReportKindV1}, lifecycle_v1::ReportAdmissionV1},
};
use std::collections::{BTreeMap, BTreeSet};

impl CarrySessionV1 {
    pub(in crate::account::carry) fn validate_recorded_stream_checkpoint(&self) -> FinancialResult<()> {
        let Some(owner) = &self.order_execution else { return Ok(()); };
        let mut reductions = BTreeMap::new();
        let mut filled = BTreeSet::new();
        let mut after_filled = BTreeSet::new();
        // Public report IDs follow commit order. The original fill or amend
        // that exhausted the accepted quantity must not validate against itself.
        for entry in owner.reports.values() {
            let report = &entry.report;
            if filled.contains(&report.order_id) {
                after_filled.insert((report.order_id, entry.cause));
            } else if matches!(report.kind, OrderReportKindV1::Filled | OrderReportKindV1::Amended
                | OrderReportKindV1::Corrected | OrderReportKindV1::Reconciled)
                && report.accepted_count > 0 && report.filled_count == report.accepted_count
                && report.working_count == 0
            {
                filled.insert(report.order_id);
            }
        }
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
            let retained = order.lifecycle.report_history().iter()
                .find(|row| row.report.id == report.id)
                .ok_or(FinancialErrorV1::InvalidInput("recorded checkpoint lacks the original report"))?;
            super::validate_recorded_revision_frontier(order, &retained.report)?;
            if matches!(admission, ReportAdmissionV1::Original)
                && after_filled.contains(&(report.order.0, event.event_id))
            {
                super::validate_recorded_filled_frontier(order, &retained.report)?;
            }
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
                    FinancialOperationKindV1::SpotFill { base_count, .. } if base_count < 0 => {}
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
        let roots = self.owned_reduction_roots();
        validate_spot_reduction_postings(&self.account, &roots,
            "recorded spot reduce-only checkpoint execution exceeded owned base")?;
        self.validate_revised_reduce_only_checkpoint()
    }
}
