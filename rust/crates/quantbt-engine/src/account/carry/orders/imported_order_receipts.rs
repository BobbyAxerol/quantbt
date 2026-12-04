//! The delayed actor view of terminal orders across a detached owner.
use super::reports::{bound_identity, received_order_report, validate_effect_account};
use crate::{
    account::{carry::*, native_currency::*},
    checkpoint_codec,
    orders::{execution_v1::*, lifecycle_v1::LifecycleV1},
};
use std::collections::{BTreeMap, BTreeSet};

const MAX_ROWS: usize = 4096;
const MAX_BYTES: usize = 2 * 1024 * 1024;

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("terminal order receipts differ from the sealed predecessor")
}

fn execution_detail(kind: OrderReportKindV1) -> bool {
    matches!(
        kind,
        OrderReportKindV1::Filled | OrderReportKindV1::Corrected
    )
}

impl TerminalOrderFeedbackV1 {
    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
        let value: Self = checkpoint_codec::decode(bytes).map_err(|_| invalid())?;
        value.validate()?;
        Ok(value)
    }

    pub fn encode(&self) -> Option<Vec<u8>> {
        let bytes = checkpoint_codec::encode(self).ok()?;
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn pending_event_ids(&self) -> impl Iterator<Item = u64> + '_ {
        self.pending_rows().map(|row| row.predecessor_event)
    }

    pub(super) fn pending_rows(&self) -> impl Iterator<Item = &TerminalOrderFeedbackRowV1> {
        self.rows
            .iter()
            .filter(|row| row.report.received_at > self.observed_at)
    }

    pub(super) fn validate(&self) -> FinancialResult<()> {
        self.validate_context(&BTreeSet::new(), false)
    }

    pub(super) fn validate_context(
        &self,
        working: &BTreeSet<u64>,
        awaiting_first_feedback: bool,
    ) -> FinancialResult<()> {
        if (self.rows.is_empty() && !awaiting_first_feedback) || self.rows.len() > MAX_ROWS {
            return Err(invalid());
        }
        let mut known = BTreeMap::new();
        let mut pending = BTreeSet::new();
        let mut latest: BTreeMap<u64, &OrderReportV1> = BTreeMap::new();
        let mut previous = 0;
        for row in &self.rows {
            let report = &row.report;
            if report.report_id <= previous
                || report.report_id >= (1 << 63) - 1
                || !bound_identity(report)
                || report.economic_at > report.available_at
                || report.available_at > self.observed_at
                || report.available_at > report.received_at
            {
                return Err(invalid());
            }
            previous = report.report_id;
            let older = latest.insert(report.order_id, report);
            if older.is_some_and(|old| {
                (old.account, old.symbol, old.side, old.task_id)
                    != (report.account, report.symbol, report.side, report.task_id)
            }) {
                return Err(invalid());
            }
            let watermark = if execution_detail(report.kind) {
                Some(report.report_id)
            } else {
                older.and_then(|old| old.execution_detail_watermark)
            };
            if report.execution_detail_watermark != watermark {
                return Err(invalid());
            }
            validate_effect_account(report, &row.effects)?;
            if report.received_at <= self.observed_at {
                if !row.effects.balances.is_empty() || !row.effects.positions.is_empty() {
                    return Err(invalid());
                }
                known.insert(report.report_id, report.received_at);
            } else if !pending.insert(row.predecessor_event) {
                return Err(invalid());
            }
        }
        let mut last_receive = i64::MIN;
        for id in &self.known_report_ids {
            let received = known.remove(id).ok_or_else(invalid)?;
            if received < last_receive {
                return Err(invalid());
            }
            last_receive = received;
        }
        if !known.is_empty()
            || latest
                .values()
                .any(|row| (row.working_count != 0) != working.contains(&row.order_id))
        {
            return Err(invalid());
        }
        Ok(())
    }
}

impl CarrySessionV1 {
    pub(in crate::account::carry) fn inherited_terminal_order_feedback(
        &self,
    ) -> Option<&TerminalOrderFeedbackV1> {
        match &self.economic.get(&IMPORTED_RECEIPT_SETUP_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ImportTerminalOrderReceiptsV1 {
                order_reports,
                ..
            }) => Some(order_reports),
            CarryActionV1::Order(OrderActionV1::ImportWorkingOrdersV1 { handoff, .. }) => {
                Some(&handoff.feedback)
            }
            CarryActionV1::Order(OrderActionV1::ImportModeledWorkingOrdersV1 {
                handoff, ..
            }) => Some(&handoff.book.feedback),
            CarryActionV1::Order(OrderActionV1::ImportAccountReceiptsV2 {
                terminal,
                working,
                ..
            }) => terminal
                .as_ref()
                .or_else(|| working.as_ref().map(|handoff| &handoff.feedback)),
            _ => None,
        }
    }

    pub(in crate::account::carry) fn capture_terminal_order_feedback(
        &self,
        observed_at: i64,
        budget: usize,
        retain_delivered: bool,
    ) -> Option<TerminalOrderFeedbackV1> {
        let owner = self.order_execution.as_ref()?;
        if (!retain_delivered && !owner.reports.values().any(|row| !row.delivered))
            || owner.orders.iter().any(|(_, order)| {
                !matches!(order.lifecycle.lifecycle(), LifecycleV1::Terminal(_))
                    || order.lifecycle.pending_action().is_some()
                    || order.reservation_id.is_some()
            })
        {
            return None;
        }
        let packet = self.capture_order_feedback_context(observed_at, budget)?;
        packet.validate().ok()?;
        Some(packet)
    }

    pub(super) fn capture_order_feedback_context(
        &self,
        observed_at: i64,
        budget: usize,
    ) -> Option<TerminalOrderFeedbackV1> {
        let owner = self.order_execution.as_ref()?;
        let prior = self.inherited_terminal_order_feedback();
        let known_count = prior.map_or(0, |row| row.known_report_ids.len());
        if known_count.checked_add(owner.reports.len())? > budget.min(MAX_ROWS) {
            return None;
        }
        let mut rows = Vec::with_capacity(known_count + owner.reports.len());
        let mut known_report_ids =
            Vec::with_capacity(known_count + owner.received_report_ids.len());
        if let Some(prior) = prior {
            rows.extend(
                prior
                    .rows
                    .iter()
                    .filter(|row| row.report.received_at <= prior.observed_at)
                    .cloned(),
            );
            known_report_ids.extend_from_slice(&prior.known_report_ids);
        }
        rows.extend(
            owner
                .reports
                .values()
                .map(|row| TerminalOrderFeedbackRowV1 {
                    predecessor_event: row.feedback_event_id,
                    report: row.report.clone(),
                    effects: if row.delivered {
                        super::emission::empty_effects()
                    } else {
                        row.effects.clone()
                    },
                }),
        );
        rows.sort_unstable_by_key(|row| row.report.report_id);
        known_report_ids.extend_from_slice(&owner.received_report_ids);
        Some(TerminalOrderFeedbackV1 {
            observed_at,
            rows,
            known_report_ids,
        })
    }

    pub(super) fn guard_imported_terminal_order_ids(
        &self,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        let Some(prior) = self.inherited_terminal_order_feedback() else {
            return Ok(());
        };
        for command in commands {
            let order_id = match &command.kind {
                OrderCommandKindV1::Place(place) => place.order_id,
                OrderCommandKindV1::Cancel { order_id }
                | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
            };
            if prior.rows.iter().any(|row| row.report.order_id == order_id) {
                if !matches!(command.kind, OrderCommandKindV1::Place(_))
                    && self
                        .order_snapshot(order_id)
                        .is_ok_and(|(_, order)| order.lifecycle.lifecycle().is_working())
                {
                    continue;
                }
                return Err(FinancialErrorV1::InvalidInput(
                    "imported terminal order ID is already owned",
                ));
            }
        }
        Ok(())
    }

    pub(super) fn received_imported_order_reports(&self) -> Option<Vec<ReceivedOrderReportV1>> {
        let prior = self.inherited_terminal_order_feedback()?;
        let owner = self.order_execution.as_ref()?;
        let known = prior
            .rows
            .iter()
            .filter(|row| row.report.received_at <= prior.observed_at)
            .map(|row| (row.report.report_id, (&row.report, true)));
        let local = owner
            .reports
            .iter()
            .map(|(&id, row)| (id, (&row.report, row.delivered)));
        let reports: BTreeMap<_, _> = known.chain(local).collect();
        let mut prefixes = BTreeMap::new();
        let mut blocked = BTreeSet::new();
        for (&id, &(report, delivered)) in &reports {
            if execution_detail(report.kind) {
                if !delivered {
                    blocked.insert(report.order_id);
                } else if !blocked.contains(&report.order_id) {
                    prefixes.insert(report.order_id, id);
                }
            }
        }
        Some(
            prior
                .known_report_ids
                .iter()
                .chain(&owner.received_report_ids)
                .map(|id| {
                    let report = reports[id].0;
                    let complete = bound_identity(report)
                        && report.execution_detail_watermark.is_none_or(|watermark| {
                            prefixes
                                .get(&report.order_id)
                                .is_some_and(|&id| id >= watermark)
                        });
                    received_order_report(report, complete)
                })
                .collect(),
        )
    }
}
