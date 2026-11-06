//! Publication retains committed facts; reception only projects their deltas.

use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, received_v1::ReceivedFinancialFactV1},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;
use std::collections::BTreeMap;

impl CarrySessionV1 {
    /// Call with the final report BEFORE committing its financial transaction.
    /// No intervening clock/report publication is permitted before publish.
    /// This probes only clock metadata, never clones or projects the account.
    pub(super) fn preflight_order_report(
        &self,
        cause: u64,
        report: &OrderReportV1,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let mut report = report.clone();
        if !order.prepare_report_metadata(cause, &mut report)? {
            return Ok(());
        }
        let id = order.next_event;
        id.checked_add(1)
            .filter(|end| *end < (1 << 58))
            .ok_or(FinancialErrorV1::Capacity)?;
        let frontier = self.clock.frontier().ok_or(FinancialErrorV1::InvalidInput(
            "missing order clock frontier",
        ))?;
        let at = TimestampNs(report.received_at);
        if at < frontier.ts {
            return Err(FinancialErrorV1::InvalidInput(
                "retrograde generated order event",
            ));
        }
        let microstep = if at == frontier.ts {
            frontier
                .microstep
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?
        } else {
            0
        };
        let node = ClockEventV1 {
            id: EventIdV1(id),
            source: SourceIdV1((1 << 63) | id),
            source_sequence: 0,
            actor: ActorV1::Client,
            times: report_times(&report),
            at: ClockInstantV1 { ts: at, microstep },
            phase: ClockPhaseV1::Feedback,
            causes: vec![EventIdV1(cause)],
        };
        self.clock
            .clone()
            .schedule_generated_batch(ActorV1::Exchange, &[node])
            .map_err(|_| FinancialErrorV1::InvalidInput("generated order causal batch"))
    }

    /// Effects must be returned by the successful native financial commit.
    /// A zero report ID allocates the next ID; explicit IDs support exact retry.
    /// Delta/watermark fields are outputs and are always assigned by this owner.
    pub(super) fn publish_order_report(
        &mut self,
        cause: u64,
        mut report: OrderReportV1,
        effects: FinancialEffectsV1,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let new = order.prepare_report_metadata(cause, &mut report)?;
        if !new {
            return if order.reports[&report.report_id].effects == effects {
                Ok(())
            } else {
                Err(FinancialErrorV1::DuplicateConflict)
            };
        }
        validate_effect_account(&report, &effects)?;
        let next_report = order.next_report + 1;
        let next_generation = order.generation + 1;
        let feedback_event_id = order.next_event;
        self.preflight_order_report(cause, &report)?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            cause,
            vec![(
                OrderActionV1::Feedback {
                    report_id: report.report_id,
                },
                report_times(&report),
            )],
        )?;
        let order = self
            .order_execution
            .as_mut()
            .expect("configured order owner");
        if let Some(binding) = report.symbol.and_then(|symbol| order.bindings.get(&symbol)) {
            order
                .report_definitions
                .insert(report.report_id, binding.definition_revision);
        }
        order
            .report_ids_by_order
            .entry(report.order_id)
            .or_default()
            .push(report.report_id);
        order.reports.insert(
            report.report_id,
            PendingOrderReportV1 {
                report,
                effects,
                cause,
                feedback_event_id,
                delivered: false,
            },
        );
        order.next_report = next_report;
        order.generation = next_generation;
        Ok(())
    }

    pub(super) fn receive_order_report(
        &mut self,
        report_id: u64,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let pending = order
            .reports
            .get(&report_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown order report"))?;
        if pending.feedback_event_id != event.event_id
            || self.economic.get(&event.event_id) != Some(event)
            || event.action != CarryActionV1::Order(OrderActionV1::Feedback { report_id })
            || event.economic_at != pending.report.economic_at
            || event.available_at != pending.report.available_at
            || event.received_at != pending.report.received_at
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if pending.delivered {
            return Ok(());
        }
        let frontier = self.clock.frontier().ok_or(FinancialErrorV1::InvalidInput(
            "missing order receive frontier",
        ))?;
        if frontier.ts.0 != event.received_at || frontier.microstep != event.microstep {
            return Err(FinancialErrorV1::InvalidInput("order receive frontier"));
        }
        let observation = [ObservationV1 {
            id: EventIdV1(event.event_id),
            times: report_times(&pending.report),
            revision: event.revision,
            corrects: None,
        }];
        if self
            .clock
            .known_observations(ActorV1::Client, &observation)
            .next()
            .is_none()
        {
            return Err(FinancialErrorV1::InvalidInput("undispatched order receipt"));
        }
        let generation = order
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        let fact = ReceivedFinancialFactV1 {
            report_id,
            economic_at: pending.report.economic_at,
            available_at: pending.report.available_at,
            received_at: pending.report.received_at,
            effects: pending.effects.clone(),
        };
        let order = self
            .order_execution
            .as_mut()
            .expect("configured order owner");
        // ReceivedProjection stages touched keys and validates bounds atomically.
        if !order.received.deliver(fact, event.received_at)? {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        order
            .reports
            .get_mut(&report_id)
            .expect("pending report")
            .delivered = true;
        order.received_report_ids.push(report_id);
        order.generation = generation;
        Ok(())
    }
}

impl OrderExecutionStateV1 {
    /// Immutable economic audit, never embed this unmasked record in a decision.
    pub fn order_report(&self, report_id: u64) -> Option<&OrderReportV1> {
        self.reports.get(&report_id).map(|pending| &pending.report)
    }

    /// Owned receive-order snapshot. Earlier decision snapshots stay immutable;
    /// a new snapshot may unmask an ack after its execution prefix is delivered.
    pub fn received_reports_snapshot(&self) -> Vec<ReceivedOrderReportV1> {
        let mut prefixes = BTreeMap::new();
        for (&order_id, ids) in &self.report_ids_by_order {
            let mut prefix = None;
            for id in ids {
                let pending = &self.reports[id];
                if matches!(
                    pending.report.kind,
                    OrderReportKindV1::Filled | OrderReportKindV1::Corrected
                ) {
                    if !pending.delivered {
                        break;
                    }
                    prefix = Some(*id);
                }
            }
            prefixes.insert(order_id, prefix);
        }
        self.received_report_ids
            .iter()
            .map(|id| {
                let report = &self.reports[id].report;
                let complete = bound_identity(report)
                    && report.execution_detail_watermark.is_none_or(|watermark| {
                        prefixes[&report.order_id].is_some_and(|id| id >= watermark)
                    });
                ReceivedOrderReportV1 {
                    report_id: report.report_id,
                    order_id: report.order_id,
                    task_id: report.task_id,
                    command_id: report.command_id,
                    revision_id: report.revision_id,
                    kind: report.kind,
                    economic_at: report.economic_at,
                    available_at: report.available_at,
                    received_at: report.received_at,
                    symbol: report.symbol,
                    account: report.account,
                    side: report.side,
                    known_quantities: complete.then_some(OrderReportQuantitiesV1 {
                        accepted_count: report.accepted_count,
                        filled_count: report.filled_count,
                        working_count: report.working_count,
                        terminal_unfilled_count: report.terminal_unfilled_count,
                        actual_fill_lots: report.actual_fill_lots,
                    }),
                    fill_delta_lots: report.fill_delta_lots,
                    execution_detail_watermark: report.execution_detail_watermark,
                    fill_price_ticks: report.fill_price_ticks,
                    liquidity_role: report.liquidity_role,
                    fees: report.fees.clone(),
                    reason: report.reason,
                }
            })
            .collect()
    }

    fn prepare_report_metadata(
        &self,
        cause: u64,
        report: &mut OrderReportV1,
    ) -> FinancialResult<bool> {
        if report.report_id == 0 {
            report.report_id = self.next_report;
        }
        if let Some(old) = self.reports.get(&report.report_id) {
            report.fill_delta_lots = old.report.fill_delta_lots;
            report.execution_detail_watermark = old.report.execution_detail_watermark;
            return if old.report == *report && old.cause == cause {
                Ok(false)
            } else {
                Err(FinancialErrorV1::DuplicateConflict)
            };
        }
        if report.report_id != self.next_report {
            return Err(FinancialErrorV1::InvalidInput("order report ID sequence"));
        }
        self.next_report
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        let ids = self.report_ids_by_order.get(&report.order_id);
        if self.reports.len() + self.account_reports.len()
            >= self.profile.maximum_orders * self.profile.maximum_reports_per_order
            || ids.is_some_and(|ids| ids.len() >= self.profile.maximum_reports_per_order)
        {
            return Err(FinancialErrorV1::Capacity);
        }
        if report.order_id > i64::MAX as u64
            || report.available_at < report.economic_at
            || report.received_at < report.available_at
            || report.side.is_some_and(|side| !matches!(side, -1 | 1))
            || report.symbol.is_some_and(|symbol| {
                !self.bindings.contains_key(&symbol) && report.kind != OrderReportKindV1::Rejected
            })
            || report.fees.len() > 16
            || [
                report.accepted_count,
                report.filled_count,
                report.working_count,
                report.terminal_unfilled_count,
                report.actual_fill_lots,
            ]
            .iter()
            .any(|n| *n < 0)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order report identity/time/quantity",
            ));
        }
        let previous = ids
            .into_iter()
            .flatten()
            .rev()
            .map(|id| &self.reports[id].report)
            .find(|old| bound_identity(old));
        if !bound_identity(report) {
            if report.kind != OrderReportKindV1::Rejected
                || report.actual_fill_lots != 0
                || report.accepted_count != 0
                || report.filled_count != 0
                || report.working_count != 0
                || report.terminal_unfilled_count != 0
            {
                return Err(FinancialErrorV1::InvalidInput("unbound order report"));
            }
            report.fill_delta_lots = 0;
            report.execution_detail_watermark = None;
        } else {
            if previous.is_some_and(|old| {
                old.task_id != report.task_id
                    || old.account != report.account
                    || old.symbol != report.symbol
                    || old.side != report.side
            }) {
                return Err(FinancialErrorV1::InvalidInput(
                    "changed order report identity",
                ));
            }
            report.fill_delta_lots = report
                .actual_fill_lots
                .checked_sub(previous.map_or(0, |old| old.actual_fill_lots))
                .ok_or(FinancialErrorV1::Overflow)?;
            report.execution_detail_watermark = if matches!(
                report.kind,
                OrderReportKindV1::Filled | OrderReportKindV1::Corrected
            ) {
                Some(report.report_id)
            } else {
                previous.and_then(|old| old.execution_detail_watermark)
            };
        }
        if !matches!(
            report.kind,
            OrderReportKindV1::Filled | OrderReportKindV1::Corrected
        ) && (report.fill_delta_lots != 0
            || report.fill_price_ticks.is_some()
            || report.liquidity_role.is_some()
            || !report.fees.is_empty())
            || matches!(
                report.kind,
                OrderReportKindV1::Filled | OrderReportKindV1::Corrected
            ) && report.fill_price_ticks.is_none_or(|price| price <= 0)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order execution detail attribution",
            ));
        }
        Ok(true)
    }
}

fn bound_identity(report: &OrderReportV1) -> bool {
    report.task_id.is_some()
        && report.account.is_some()
        && report.symbol.is_some()
        && report.side.is_some()
}

fn report_times(report: &OrderReportV1) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(report.economic_at),
        available: TimestampNs(report.available_at),
        received: TimestampNs(report.received_at),
    }
}

fn validate_effect_account(
    report: &OrderReportV1,
    effects: &FinancialEffectsV1,
) -> FinancialResult<()> {
    if !effects.balances.is_empty() || !effects.positions.is_empty() {
        let account = report
            .account
            .ok_or(FinancialErrorV1::InvalidInput("unbound financial report"))?;
        if effects
            .balances
            .iter()
            .any(|effect| effect.key.0 != account)
            || effects
                .positions
                .iter()
                .any(|effect| effect.key.0 != account)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order financial report account",
            ));
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "reports_tests.rs"]
mod tests;
