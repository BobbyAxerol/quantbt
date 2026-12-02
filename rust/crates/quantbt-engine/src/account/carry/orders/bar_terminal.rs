//! A declared cancel can contradict a private, already committed BAR fill.
use super::{metadata::event_times, reports::report_times};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
    session::causal_clock::{ActorV1, ClockEventV1, ClockPhaseV1, EventIdV1},
};
use quantbt_domain::ids::TimestampNs;

pub(in crate::account::carry) const BUSINESS_PENDING_REQUIRED: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("business response requires locally admitted pending command");

impl CarrySessionV1 {
    // The existing failure ID is durable. While unpoisoned it must name this
    // precise modeled contradiction; legacy readers refuse any such packet.
    pub(in crate::account::carry) fn bar_terminal_publication(&self, id: u64) -> Option<i64> {
        if self.poisoned
            || !self.order_callbacks
            || self.mode != FinancialAdmissionV1::ModelProposal
        {
            return None;
        }
        let order = self.order_execution.as_ref()?;
        if order.liquidity.as_ref()?.spec().fidelity != LiquidityFidelityV1::BarConditional {
            return None;
        }
        let authored = self.economic.get(&id)?;
        let CarryActionV1::Order(OrderActionV1::BusinessResponse { response_event_id }) =
            authored.action
        else {
            return None;
        };
        let response = order.business_plan.as_ref()?.responses.iter().find(|row| {
            row.event_id == response_event_id
                && row.outcome == OrderBusinessOutcomeV1::CancelAccepted
        })?;
        let (failure_node, Some(failure_dispatch)) = self.clock.registered_dispatch_v1(id)? else {
            return None;
        };
        if (
            response.event_id,
            response.source_id,
            response.source_sequence,
        ) != (id, authored.source_id, authored.source_sequence)
            || (
                response.economic_at,
                response.available_at,
                response.received_at,
                response.microstep,
            ) != (
                authored.economic_at,
                authored.available_at,
                authored.received_at,
                authored.microstep,
            )
            || response.effective_at != authored.available_at
            || !authored.fees.is_empty()
            || failure_node.actor != ActorV1::Exchange
            || failure_node.phase != ClockPhaseV1::Execution
            || failure_node.source.0 != authored.source_id
            || failure_node.source_sequence != authored.source_sequence
            || failure_node.times != event_times(authored)
            || failure_node.at.microstep != authored.microstep
            || failure_node.at.ts.0 != response.effective_at
            || order.business_pending.contains(&response.command_id)
            || order.business_resolved.contains(&response.command_id)
        {
            return None;
        }
        let command = &order.commands.get(&response.command_id)?.command;
        if !matches!(command.kind, OrderCommandKindV1::Cancel { order_id } if order_id == response.order_id)
        {
            return None;
        }
        let (_, native_order) = self.order_snapshot(response.order_id).ok()?;
        if native_order.place.revision_id != response.revision_id {
            return None;
        }
        let matching_order = |report: &OrderReportV1| {
            report.order_id == response.order_id
                && report.revision_id == response.revision_id
                && report.account == Some(native_order.place.account)
                && report.symbol == Some(native_order.place.symbol)
        };
        let held_at_effect = |pending: &PendingOrderReportV1| {
            self.clock
                .registered_dispatch_v1(pending.feedback_event_id)
                .is_some_and(|(node, serial)| {
                    node.actor == ActorV1::Client
                        && node.phase == ClockPhaseV1::Feedback
                        && node.causes.as_slice() == [EventIdV1(pending.cause)]
                        && node.times == report_times(&pending.report)
                        && self.economic.get(&node.id.0).is_some_and(|event| {
                            event.action
                                == CarryActionV1::Order(OrderActionV1::Feedback {
                                    report_id: pending.report.report_id,
                                })
                                && event_times(event) == node.times
                                && event.microstep == node.at.microstep
                        })
                        && node.at.ts.0 == pending.report.received_at
                        && pending.report.received_at > response.effective_at
                        && serial.is_none_or(|serial| serial > failure_dispatch)
                })
        };
        let rejection = order.reports.values().find(|pending| {
            let report = &pending.report;
            matching_order(report)
                && report.command_id == response.command_id
                && report.kind == OrderReportKindV1::Rejected
                && report.reason == Some("ORDER_NOT_WORKING")
                && pending.effects.balances.is_empty()
                && pending.effects.positions.is_empty()
                && held_at_effect(pending)
                && self.economic.get(&pending.cause).is_some_and(|event| {
                    matches!(&event.action, CarryActionV1::Order(OrderActionV1::CommandArrival(row)) if row == command)
                })
                && self.clock.registered_dispatch_v1(pending.cause).is_some_and(|(_, serial)| {
                    serial.is_some_and(|serial| serial < failure_dispatch)
                })
        })?;
        let pending = order
            .reports
            .get(&rejection.report.execution_detail_watermark?)?;
        let fill = &pending.report;
        if !matching_order(fill)
            || fill.kind != OrderReportKindV1::Filled
            || fill.fill_delta_lots <= 0
            || fill.working_count != 0
            || fill.terminal_unfilled_count != 0
            || fill.filled_count != fill.accepted_count
            || fill.actual_fill_lots != native_order.actual_fill_lots
            || !held_at_effect(pending)
        {
            return None;
        }
        let (matching_node, Some(serial)) = self.clock.registered_dispatch_v1(pending.cause)?
        else {
            return None;
        };
        if serial >= failure_dispatch
            || !matches!(
                self.economic.get(&pending.cause)?.action,
                CarryActionV1::Order(OrderActionV1::LiquidityMatch { symbol }) if symbol == native_order.place.symbol
            )
        {
            return None;
        }
        let [source_id] = matching_node.causes.as_slice() else {
            return None;
        };
        let bar = self.economic.get(&source_id.0)?;
        if !self.modeled_delayed_bar(bar)
            || bar.available_at != fill.available_at
            || bar.received_at <= response.effective_at
        {
            return None;
        }
        self.bar_failure_receipt(
            &native_order.place,
            response.effective_at,
            failure_dispatch,
            response
                .received_at
                .max(bar.received_at)
                .max(rejection.report.received_at)
                .max(fill.received_at),
        )
        .ok()
    }

    pub(in crate::account::carry) fn validate_bar_terminal_history(&self) -> bool {
        let Some(id) = self.failed_event else {
            // Clearing the failure stamp in a rehashed packet must not turn
            // an already-dispatched contradiction into a runnable session.
            return self
                .order_execution
                .as_ref()
                .and_then(|order| order.business_plan.as_ref())
                .is_none_or(|plan| {
                    plan.responses
                        .iter()
                        .all(|response| self.bar_terminal_publication(response.event_id).is_none())
                });
        };
        let Some(publication) = self.bar_terminal_publication(id) else {
            return false;
        };
        let Some((failure, Some(failure_dispatch))) = self.clock.registered_dispatch_v1(id) else {
            return false;
        };
        self.frontier
            .is_some_and(|at| at >= failure.at.ts.0 && at < publication)
            && self.clock.dispatched_events_v2().all(|(serial, node)| {
                serial <= failure_dispatch
                    || (node.at.ts.0 < publication && self.is_bar_terminal_projection(node))
            })
    }

    /// Final output requires the public horizon of an admitted modeled cancel.
    /// This guard uses the common BAR/response schedule for either order outcome.
    pub fn require_bar_cancel_publication_for_finalization(
        &self,
        horizon: i64,
    ) -> FinancialResult<()> {
        if !self.order_callbacks || self.mode != FinancialAdmissionV1::ModelProposal {
            return Ok(());
        }
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        let Some(plan) = &order.business_plan else {
            return Ok(());
        };
        if order
            .liquidity
            .as_ref()
            .is_none_or(|book| book.spec().fidelity != LiquidityFidelityV1::BarConditional)
        {
            return Ok(());
        }
        for response in &plan.responses {
            if response.outcome != OrderBusinessOutcomeV1::CancelAccepted
                || response.effective_at > horizon
            {
                continue;
            }
            let Some((_, Some(effect_dispatch))) =
                self.clock.registered_dispatch_v1(response.event_id)
            else {
                continue;
            };
            let Ok((_, order)) = self.order_snapshot(response.order_id) else {
                continue;
            };
            let held_until = self.bar_failure_receipt(
                &order.place,
                response.effective_at,
                effect_dispatch,
                response.effective_at,
            )?;
            if held_until > response.effective_at && held_until.max(response.received_at) > horizon
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "finalization requires the declared BAR cancel publication",
                ));
            }
        }
        Ok(())
    }

    fn is_bar_terminal_projection(&self, node: &ClockEventV1) -> bool {
        node.actor == ActorV1::Client
            && self.economic.get(&node.id.0).is_some_and(|event| {
                matches!(
                    event.action,
                    CarryActionV1::Order(
                        OrderActionV1::Decision { .. }
                            | OrderActionV1::Feedback { .. }
                            | OrderActionV1::AccountFeedback { .. }
                            | OrderActionV1::LiquidityFeedback { .. }
                            | OrderActionV1::BarLiquidityFeedback { .. }
                            | OrderActionV1::BarLiquidityFeedbackV2 { .. }
                    )
                )
            })
    }

    pub(super) fn advance_pending_bar_terminal(
        &mut self,
        horizon: i64,
        publication: i64,
        delivery: OrderFeedbackDeliveryV1,
    ) -> FinancialResult<Option<OrderDecisionViewV1>> {
        // Nothing at or after the fault can re-enter native transaction dispatch.
        // Earlier client receipts can still project already-committed evidence.
        let through = TimestampNs(horizon.min(publication - 1));
        let projection = if delivery == OrderFeedbackDeliveryV1::SealedBatch {
            delivery
        } else {
            OrderFeedbackDeliveryV1::Sequential
        };
        let mut local_decision_at = None;
        loop {
            let ready = self
                .clock
                .first_ready_matching(through, |node| self.is_bar_terminal_projection(node));
            if let Some(at) = local_decision_at
                && ready.is_none_or(|(_, next)| next != at)
            {
                return self.order_decision_view().map(Some);
            }
            let Some((id, at)) = ready else {
                break;
            };
            let node = self
                .clock
                .dispatch_ready(id)
                .map_err(|_| FinancialErrorV1::InvalidInput("order clock dispatch"))?;
            let event = self.economic[&node.id.0].clone();
            self.project_order_feedback(&event, projection)?;
            self.frontier = Some(at.0);
            self.frame.as_of = at.0;
            if self
                .order_execution
                .as_ref()
                .is_some_and(|order| order.paused_for_callback)
            {
                if delivery != OrderFeedbackDeliveryV1::SealedBatch {
                    return self.order_decision_view().map(Some);
                }
                local_decision_at = Some(at);
            }
        }
        if horizon >= publication {
            self.poisoned = true;
            return Err(BUSINESS_PENDING_REQUIRED);
        }
        self.frontier = Some(horizon);
        self.frame.as_of = horizon;
        Ok(None)
    }
}
