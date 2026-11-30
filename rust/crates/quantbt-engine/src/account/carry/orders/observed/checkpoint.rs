//! Check a recorded prefix using retained authority before publishing a restore.
use super::{
    binding::validate_recorded_limit,
    super::{emission::empty_effects, quantities::reduction_fits, revised_reductions::validate_spot_reduction_postings},
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        execution_v1::{OrderActionV1, OrderReportKindV1},
        lifecycle_v1::{ExecutionValueV1, LifecycleV1, ReportAdmissionV1, TerminalReasonV1},
    },
};
use std::collections::{BTreeMap, BTreeSet};

impl CarrySessionV1 {
    pub(in crate::account::carry) fn validate_recorded_confirmations(&self) -> FinancialResult<()> {
        let Some(owner) = &self.order_execution else { return Ok(()); };
        let invalid = || FinancialErrorV1::InvalidInput("invalid durable cumulative confirmation");
        let mut pending = BTreeMap::new();
        for (_, order) in owner.orders.iter() {
            let mut latest_sequence = None;
            for row in order.lifecycle.report_history() {
                let ExecutionValueV1::Cumulative { sequence, quantity } = row.report.value else {
                    if row.admission == ReportAdmissionV1::CumulativeConfirmation {
                        return Err(invalid());
                    }
                    continue;
                };
                if row.admission == ReportAdmissionV1::CumulativeConfirmation {
                    let LifecycleV1::Terminal(terminal) = order.lifecycle.lifecycle() else {
                        return Err(invalid());
                    };
                    if terminal.reason != TerminalReasonV1::Filled || quantity == 0
                        || row.report.times.economic < terminal.times.economic
                        || row.report.times.available < terminal.times.available
                        || row.report.revision.0 != 0
                        || latest_sequence.is_none_or(|prior| sequence <= prior)
                        || pending.insert((row.report.order.0, row.report.id.0), (&row.report, quantity)).is_some()
                    {
                        return Err(invalid());
                    }
                }
                latest_sequence = Some(latest_sequence.map_or(sequence, |previous: u64| previous.max(sequence)));
            }
        }
        if pending.is_empty() {
            return Ok(());
        }
        let mut previous = BTreeMap::new();
        for entry in owner.reports.values() {
            let receipt = &entry.report;
            let prior = previous.insert(receipt.order_id, receipt);
            let Some(event) = self.economic.get(&entry.cause) else { continue; };
            let CarryActionV1::Order(OrderActionV1::ObservedReport { report, admission, operation }) =
                &event.action else { continue; };
            let key = (report.order.0, report.id.0);
            let Some((marked, total)) = pending.remove(&key) else { continue; };
            let mut source = *report;
            source.economic_ordinal = marked.economic_ordinal;
            let clocks = (receipt.economic_at, receipt.available_at, receipt.received_at);
            if *admission != ReportAdmissionV1::Original || operation.is_some()
                || report.economic_ordinal.is_some() || source != *marked
                || clocks != (marked.times.economic.0, marked.times.available.0, marked.times.received.0)
                || owner.execution_operations.get(&key) != Some(&None)
                || receipt.order_id != report.order.0 || receipt.revision_id != report.order_revision.0
                || receipt.kind != OrderReportKindV1::Reconciled || receipt.filled_count as u64 != total
                || receipt.accepted_count != receipt.filled_count || receipt.working_count != 0
                || receipt.terminal_unfilled_count != 0 || receipt.fill_delta_lots != 0
                || receipt.fill_price_ticks.is_some() || !receipt.fees.is_empty() || entry.effects != empty_effects()
                || prior.is_none_or(|prior| prior.revision_id != receipt.revision_id
                    || prior.filled_count != receipt.filled_count || prior.accepted_count != receipt.accepted_count
                    || prior.working_count != 0 || prior.actual_fill_lots != receipt.actual_fill_lots
                    || prior.execution_detail_watermark != receipt.execution_detail_watermark)
            {
                return Err(invalid());
            }
        }
        if !pending.is_empty() {
            return Err(invalid());
        }
        Ok(())
    }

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
