//! Check a recorded prefix using retained authority before publishing a restore.
use super::{
    super::{
        emission::empty_effects, quantities::reduction_fits,
        revised_reductions::validate_spot_reduction_postings,
    },
    binding::{validate_recorded_after_confirmation, validate_recorded_limit},
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        execution_v1::{
            IMPORTED_RECEIPT_SETUP_ID, OrderActionV1, OrderReportKindV1,
            RECORDED_CORRECTION_GROUP_REASON,
        },
        lifecycle_v1::{ExecutionValueV1, LifecycleV1, ReportAdmissionV1, TerminalReasonV1},
    },
};
use std::collections::{BTreeMap, BTreeSet};

impl CarrySessionV1 {
    pub(in crate::account::carry) fn validate_recorded_confirmations(&self) -> FinancialResult<()> {
        let Some(owner) = &self.order_execution else {
            return Ok(());
        };
        let invalid = || FinancialErrorV1::InvalidInput("invalid durable cumulative confirmation");
        let invalid_restatement =
            || FinancialErrorV1::InvalidInput("invalid durable cumulative restatement");
        let mut pending = BTreeMap::new();
        let mut restatements = BTreeMap::new();
        let mut grouped = BTreeMap::new();
        let inherited = self.imported_working_orders();
        let predecessor_orders: BTreeMap<_, _> = inherited
            .into_iter()
            .flat_map(|handoff| &handoff.orders)
            .map(|order| (order.place.order_id, order.lifecycle.report_history()))
            .collect();
        for (_, order) in owner.orders.iter() {
            order
                .lifecycle
                .validate_cumulative_restatements()
                .map_err(|_| invalid_restatement())?;
            let history = order.lifecycle.report_history();
            let prefix = predecessor_orders
                .get(&order.place.order_id)
                .copied()
                .unwrap_or_default();
            if !history.starts_with(prefix) {
                return Err(invalid_restatement());
            }
            let closed = matches!(order.lifecycle.lifecycle(), LifecycleV1::Terminal(terminal)
                if matches!(terminal.reason, TerminalReasonV1::Canceled | TerminalReasonV1::Expired));
            let mut frontier = None;
            let mut last_confirmation = None;
            for (index, row) in history.iter().enumerate() {
                let local = index >= prefix.len();
                if local
                    && matches!(
                        row.admission,
                        ReportAdmissionV1::AuthorizedCumulativeGroup { .. }
                    )
                    && grouped
                        .insert((row.report.order.0, row.report.id.0), row)
                        .is_some()
                {
                    return Err(invalid_restatement());
                }
                if local
                    && matches!(
                        row.admission,
                        ReportAdmissionV1::AuthorizedCumulativeRestatement { .. }
                    )
                    && restatements
                        .insert((row.report.order.0, row.report.id.0), row)
                        .is_some()
                {
                    return Err(invalid_restatement());
                }
                let ExecutionValueV1::Cumulative { sequence, quantity } = row.report.value else {
                    if row.admission == ReportAdmissionV1::CumulativeConfirmation {
                        return Err(invalid());
                    }
                    continue;
                };
                if row.admission == ReportAdmissionV1::CumulativeConfirmation {
                    if quantity == 0
                        || row.report.revision.0 != 0
                        || frontier.is_none_or(|(prior, economic, available)| {
                            sequence <= prior
                                || row.report.times.economic < economic
                                || row.report.times.available < available
                        })
                        || local
                            && pending
                                .insert(
                                    (row.report.order.0, row.report.id.0),
                                    (&row.report, quantity, closed),
                                )
                                .is_some()
                    {
                        return Err(invalid());
                    }
                    last_confirmation = Some(&row.report);
                } else if row.admission == ReportAdmissionV1::Original
                    && owner
                        .execution_operations
                        .get(&(row.report.order.0, row.report.id.0))
                        .is_some_and(Option::is_some)
                {
                    validate_recorded_after_confirmation(&row.report, last_confirmation)?;
                }
                let economic = row.report.times.economic;
                let available = row.report.times.available;
                frontier = Some(frontier.map_or(
                    (sequence, economic, available),
                    |(old_sequence, old_economic, old_available)| {
                        (
                            sequence.max(old_sequence),
                            economic.max(old_economic),
                            available.max(old_available),
                        )
                    },
                ));
            }
        }
        if pending.is_empty() && restatements.is_empty() && grouped.is_empty() {
            return Ok(());
        }
        let mut previous: BTreeMap<_, _> = inherited
            .into_iter()
            .flat_map(|handoff| &handoff.feedback.rows)
            .map(|row| (row.report.order_id, &row.report))
            .collect();
        let mut batch_effect_accounts = BTreeSet::new();
        for entry in owner.reports.values() {
            if inherited.is_some() && entry.cause == IMPORTED_RECEIPT_SETUP_ID {
                continue;
            }
            let receipt = &entry.report;
            let prior = previous.insert(receipt.order_id, receipt);
            let Some(event) = self.economic.get(&entry.cause) else {
                continue;
            };
            let group = match &event.action {
                CarryActionV1::Order(OrderActionV1::ObservedCorrectionGroup(group))
                    if group.members.len() >= 2 =>
                {
                    Some(group)
                }
                CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(legs))
                    if legs.len() >= 2 =>
                {
                    let account = receipt.account.ok_or_else(invalid_restatement)?;
                    if !batch_effect_accounts.insert((entry.cause, account))
                        && (!entry.effects.balances.is_empty()
                            || !entry.effects.positions.is_empty())
                    {
                        return Err(invalid_restatement());
                    }
                    Some(
                        legs.iter()
                            .find(|leg| {
                                leg.members
                                    .first()
                                    .is_some_and(|member| member.report.order.0 == receipt.order_id)
                            })
                            .ok_or_else(invalid_restatement)?,
                    )
                }
                CarryActionV1::Order(
                    OrderActionV1::ObservedCorrectionGroup(_)
                    | OrderActionV1::ObservedCorrectionBatch(_),
                ) => {
                    return Err(invalid_restatement());
                }
                _ => None,
            };
            if let Some(group) = group {
                let first = group.members.first().ok_or_else(invalid_restatement)?;
                if receipt.kind != OrderReportKindV1::Corrected
                    || receipt.reason != Some(RECORDED_CORRECTION_GROUP_REASON)
                    || receipt.fill_price_ticks.is_some()
                    || receipt.order_id != first.report.order.0
                    || (
                        receipt.economic_at,
                        receipt.available_at,
                        receipt.received_at,
                    ) != (event.economic_at, event.available_at, event.received_at)
                    || u64::try_from(receipt.filled_count).ok() != Some(group.frontier.quantity)
                    || receipt.actual_fill_lots != receipt.filled_count
                    || prior.is_none_or(|prior| {
                        receipt.filled_count.checked_sub(prior.filled_count)
                            != Some(receipt.fill_delta_lots)
                    })
                {
                    return Err(invalid_restatement());
                }
                for member in &group.members {
                    let key = (member.report.order.0, member.report.id.0);
                    let Some(row) = grouped.remove(&key) else {
                        return Err(invalid_restatement());
                    };
                    let ReportAdmissionV1::AuthorizedCumulativeGroup {
                        previous,
                        first: group_first,
                        count,
                        frontier,
                    } = row.admission
                    else {
                        return Err(invalid_restatement());
                    };
                    let FinancialOperationKindV1::Correction { target, .. } = member.operation.kind
                    else {
                        return Err(invalid_restatement());
                    };
                    let mut source = member.report;
                    source.economic_ordinal = row.report.economic_ordinal;
                    let mut operation = member.operation.clone();
                    operation.causation_id = Some(event.event_id);
                    if previous != member.previous
                        || group_first != first.report.id
                        || usize::from(count) != group.members.len()
                        || frontier != group.frontier
                        || member.report.economic_ordinal.is_some()
                        || (member.operation.causation_id.is_some()
                            && (!matches!(
                                event.action,
                                CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(_))
                            ) || self.modeled_correction_authority_v3(&operation)?
                                != member.operation.causation_id))
                        || source != row.report
                        || owner.execution_operations.get(&key)
                            != Some(&Some((operation.operation_id, target)))
                        || !self
                            .recorded_financial_link((source.order.0, previous.0))
                            .is_some_and(|(_, root)| root == target)
                    {
                        return Err(invalid_restatement());
                    }
                    self.validate_execution_retry(key, Some(&operation))
                        .map_err(|_| invalid_restatement())?;
                }
                continue;
            }
            let CarryActionV1::Order(OrderActionV1::ObservedReport {
                report,
                admission,
                operation,
            }) = &event.action
            else {
                continue;
            };
            let key = (report.order.0, report.id.0);
            if let Some(row) = restatements.remove(&key) {
                let ReportAdmissionV1::AuthorizedCumulativeRestatement {
                    previous,
                    through_quantity,
                    ..
                } = row.admission
                else {
                    return Err(invalid_restatement());
                };
                let Some(operation) = operation else {
                    return Err(invalid_restatement());
                };
                let FinancialOperationKindV1::Correction { target, .. } = &operation.kind else {
                    return Err(invalid_restatement());
                };
                let mut source = *report;
                source.economic_ordinal = row.report.economic_ordinal;
                if *admission != row.admission
                    || source != row.report
                    || report.economic_ordinal.is_some()
                    || owner.execution_operations.get(&key)
                        != Some(&Some((operation.operation_id, *target)))
                    || !self
                        .recorded_financial_link((report.order.0, previous.0))
                        .is_some_and(|(_, root)| root == *target)
                    || (
                        receipt.economic_at,
                        receipt.available_at,
                        receipt.received_at,
                    ) != (
                        report.times.economic.0,
                        report.times.available.0,
                        report.times.received.0,
                    )
                    || receipt.order_id != report.order.0
                    || receipt.kind != OrderReportKindV1::Corrected
                    || u64::try_from(receipt.filled_count).ok() != Some(through_quantity)
                    || receipt.actual_fill_lots != receipt.filled_count
                    || prior.is_none_or(|before| {
                        receipt.filled_count.checked_sub(before.filled_count)
                            != Some(receipt.fill_delta_lots)
                    })
                {
                    return Err(invalid_restatement());
                }
                self.validate_execution_retry(key, Some(operation))
                    .map_err(|_| invalid_restatement())?;
            }
            let Some((marked, total, closed)) = pending.remove(&key) else {
                continue;
            };
            let mut source = *report;
            source.economic_ordinal = marked.economic_ordinal;
            let clocks = (
                receipt.economic_at,
                receipt.available_at,
                receipt.received_at,
            );
            if *admission != ReportAdmissionV1::Original
                || operation.is_some()
                || report.economic_ordinal.is_some()
                || source != *marked
                || clocks
                    != (
                        marked.times.economic.0,
                        marked.times.available.0,
                        marked.times.received.0,
                    )
                || owner.execution_operations.get(&key) != Some(&None)
                || receipt.order_id != report.order.0
                || receipt.revision_id != report.order_revision.0
                || receipt.kind != OrderReportKindV1::Reconciled
                || u64::try_from(receipt.filled_count).ok() != Some(total)
                // A late confirmation can repeat an already released
                // remainder. It cannot transfer it back to working lots.
                || receipt.working_count < 0
                || receipt.terminal_unfilled_count < 0
                || (receipt.terminal_unfilled_count != 0 && (!closed || receipt.working_count != 0))
                || receipt.accepted_count.checked_sub(receipt.filled_count)
                    .and_then(|remaining| remaining.checked_sub(receipt.terminal_unfilled_count))
                    != Some(receipt.working_count)
                || receipt.fill_delta_lots != 0
                || receipt.fill_price_ticks.is_some()
                || !receipt.fees.is_empty()
                || entry.effects != empty_effects()
                || prior.is_none_or(|prior| {
                    prior.revision_id != receipt.revision_id
                        || prior.filled_count != receipt.filled_count
                        || prior.accepted_count != receipt.accepted_count
                        || prior.working_count != receipt.working_count
                        || prior.terminal_unfilled_count != receipt.terminal_unfilled_count
                        || prior.actual_fill_lots != receipt.actual_fill_lots
                        || prior.execution_detail_watermark != receipt.execution_detail_watermark
                })
            {
                return Err(invalid());
            }
        }
        if !pending.is_empty() {
            return Err(invalid());
        }
        if !restatements.is_empty() || !grouped.is_empty() {
            return Err(invalid_restatement());
        }
        Ok(())
    }

    pub(in crate::account::carry) fn validate_recorded_stream_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let Some(owner) = &self.order_execution else {
            return Ok(());
        };
        // Check committed links only, including grouped corrections. Future
        // reports in the agenda are still subject to admission at dispatch.
        if self.imported_correction().is_some() {
            for (id, _) in owner.execution_operations.values().flatten() {
                let fact = self
                    .account
                    .applied
                    .get(id)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "recorded checkpoint lacks local financial operation",
                    ))?;
                self.validate_inherited_trade_identity(fact)?;
            }
        }
        let mut reductions = BTreeMap::new();
        let mut filled = BTreeSet::new();
        let mut after_filled = BTreeSet::new();
        // Public report IDs follow commit order. The original fill or amend
        // that exhausted the accepted quantity must not validate against itself.
        for entry in owner.reports.values() {
            let report = &entry.report;
            if filled.contains(&report.order_id) {
                after_filled.insert((report.order_id, entry.cause));
            } else if matches!(
                report.kind,
                OrderReportKindV1::Filled
                    | OrderReportKindV1::Amended
                    | OrderReportKindV1::Corrected
                    | OrderReportKindV1::Reconciled
            ) && report.accepted_count > 0
                && report.filled_count == report.accepted_count
                && report.working_count == 0
            {
                filled.insert(report.order_id);
            }
        }
        for event in self.economic.values() {
            let CarryActionV1::Order(OrderActionV1::ObservedReport {
                report,
                admission,
                operation: Some(operation),
            }) = &event.action
            else {
                continue;
            };
            // The link is published only after the order and financial fact
            // commit. A future report or an exact retry contributes no fill.
            let key = (report.order.0, report.id.0);
            let Some(Some((committed, _))) = owner.execution_operations.get(&key) else {
                continue;
            };
            if *committed != operation.operation_id {
                continue;
            }
            let order = i64::try_from(report.order.0)
                .ok()
                .and_then(|id| owner.aliases.resolve(id))
                .and_then(|handle| owner.orders.get(handle))
                .ok_or(FinancialErrorV1::InvalidInput(
                    "recorded checkpoint lacks the original order",
                ))?;
            let retained = order
                .lifecycle
                .report_history()
                .iter()
                .find(|row| row.report.id == report.id)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "recorded checkpoint lacks the original report",
                ))?;
            super::validate_recorded_revision_frontier(order, &retained.report)?;
            if matches!(admission, ReportAdmissionV1::Original)
                && after_filled.contains(&(report.order.0, event.event_id))
            {
                super::validate_recorded_filled_frontier(order, &retained.report)?;
            }
            self.validate_recorded_replacement(operation)?;
            let fact = match &operation.kind {
                FinancialOperationKindV1::Correction { replacement, .. } => replacement,
                _ => operation,
            };
            let (lots, ticks) = self.recorded_lots(self.order_binding(order)?, order, fact)?;
            if lots == 0 {
                continue;
            }
            validate_recorded_limit(order, report, ticks)?;
            if order.place.reduce_only && matches!(admission, ReportAdmissionV1::Original) {
                match fact.kind {
                    FinancialOperationKindV1::PositionFill {
                        account,
                        instrument,
                        lots,
                        ..
                    } => {
                        reductions.insert(*committed, ((account, instrument), lots));
                    }
                    FinancialOperationKindV1::SpotFill { base_count, .. } if base_count < 0 => {}
                    _ => {
                        return Err(FinancialErrorV1::InvalidInput(
                            "recorded checkpoint lacks an owned inventory reduction",
                        ));
                    }
                }
            }
        }
        for posting in &self.account.position_postings {
            if let Some((key, lots)) = reductions.remove(&posting.operation_id)
                && (posting.key != key
                    || !reduction_fits(posting.before.lots, lots)
                    || posting.before.lots.checked_add(lots) != Some(posting.after.lots))
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "recorded reduce-only checkpoint execution exceeded the owned position",
                ));
            }
        }
        if !reductions.is_empty() {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded reduce-only checkpoint execution lacks its position posting",
            ));
        }
        let roots = self.owned_reduction_roots();
        validate_spot_reduction_postings(
            &self.account,
            &roots,
            "recorded spot reduce-only checkpoint execution exceeded owned base",
        )?;
        self.validate_revised_reduce_only_checkpoint()?;
        self.account.validate_reduction_history(None, &roots)
    }
}
