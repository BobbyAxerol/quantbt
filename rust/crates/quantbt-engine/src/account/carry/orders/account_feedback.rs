//! Deliver non-order financial journal effects through the same actor clock.

use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, received_v1::ReceivedFinancialFactV1},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;

pub(super) struct AccountFeedbackPlanV1 {
    pub(super) node: ClockEventV1,
    report: ReceivedAccountReportV1,
    effects: FinancialEffectsV1,
}

impl CarrySessionV1 {
    /// Carry events supply their real receive clock. Direct recorded financial
    /// operations have no receive field, so this modeled order profile uses its
    /// explicitly declared feedback latency, never the current physical state.
    pub(in crate::account::carry) fn commit_account_effects(
        &mut self,
        source_event_id: u64,
        economic_at: i64,
        available_at: i64,
        received_at: Option<i64>,
        operations: &[FinancialOperationV1],
    ) -> FinancialResult<()> {
        #[cfg(feature = "runtime-profiling")]
        let _profile =
            crate::runtime_profile::Span::new("orders.account_commit_inclusive", operations.len());
        if let Some(plan) = self.spot_liability_plan(operations)? {
            self.commit_prepared_account_effects_v3(
                source_event_id,
                economic_at,
                available_at,
                received_at,
                &plan.operations,
                plan.preview,
            )?;
            self.consume_order_operations(plan.operations.len() - operations.len())?;
            let state = self.order_execution.as_mut().expect("staged orders");
            for (handle, id) in plan.tokens {
                state
                    .orders
                    .get_mut(handle)
                    .expect("staged order")
                    .reservation_id = id;
            }
            if let Some(queue) = plan.queue {
                state.liquidity_queue = queue;
            }
            return Ok(());
        }
        let preview = self
            .account
            .preview_batch(operations, self.mode, FinancialFaultV1::None)?;
        self.commit_prepared_account_effects_v3(
            source_event_id,
            economic_at,
            available_at,
            received_at,
            operations,
            preview,
        )
    }

    /// Shared delivery protocol for ordinary batches and an atomic V3 packet.
    pub(in crate::account::carry) fn commit_prepared_account_effects_v3(
        &mut self,
        source_event_id: u64,
        economic_at: i64,
        available_at: i64,
        received_at: Option<i64>,
        operations: &[FinancialOperationV1],
        preview: FinancialPreviewV1,
    ) -> FinancialResult<()> {
        if self.order_execution.is_none() {
            return self
                .account
                .commit(preview, FinancialFaultV1::None)
                .map(|_| ());
        }
        self.validate_revised_reduce_only(&preview, None)?;
        let feedback = self.prepare_account_feedback(
            source_event_id,
            economic_at,
            available_at,
            received_at,
            operations,
            &preview,
        )?;
        if let Some(feedback) = &feedback {
            self.clock
                .preflight_generated_batch(ActorV1::Exchange, std::slice::from_ref(&feedback.node))
                .map_err(|_| FinancialErrorV1::InvalidInput("account feedback causal batch"))?;
        }
        self.account.commit(preview, FinancialFaultV1::None)?;
        if let Some(feedback) = feedback {
            self.publish_account_feedback(feedback)?;
        }
        Ok(())
    }

    pub(super) fn prepare_account_feedback(
        &self,
        source_event_id: u64,
        economic_at: i64,
        available_at: i64,
        received_at: Option<i64>,
        operations: &[FinancialOperationV1],
        preview: &FinancialPreviewV1,
    ) -> FinancialResult<Option<AccountFeedbackPlanV1>> {
        let effects = preview.effects(&self.account)?;
        if effects.balances.is_empty() && effects.positions.is_empty() {
            // Funding and its fee can offset in Available while remaining
            // distinct booked facts with one client receive time.
            let funding = matches!(
                self.economic
                    .get(&source_event_id)
                    .map(|event| &event.action),
                Some(
                    CarryActionV1::FundingPayment { .. } | CarryActionV1::FundingCorrection { .. }
                )
            );
            let booked = matches!(operations, [cash, fee] if matches!(cash.kind,
                FinancialOperationKindV1::SettledCashflow { channel: SettledCashflowChannelV1::Funding, .. })
                && matches!(fee.kind, FinancialOperationKindV1::Fee { .. }));
            if !funding || !booked {
                return Ok(None);
            }
        }
        let order = self
            .order_execution
            .as_ref()
            .expect("configured order owner");
        let received_at = match received_at {
            Some(at) => at,
            None => available_at
                .checked_add(order.profile.feedback_latency_ns)
                .ok_or(FinancialErrorV1::Overflow)?,
        };
        let report_id = order.next_account_report;
        report_id.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
        order
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        if order.reports.len() + order.account_reports.len()
            >= order.profile.maximum_orders * order.profile.maximum_reports_per_order
        {
            return Err(FinancialErrorV1::Capacity);
        }
        if available_at < economic_at || received_at < available_at {
            return Err(FinancialErrorV1::InvalidInput("account feedback times"));
        }
        let feedback_event_id = order.next_event;
        feedback_event_id
            .checked_add(1)
            .filter(|id| *id < (1 << 58))
            .ok_or(FinancialErrorV1::Capacity)?;
        let times = EventTimesV1 {
            economic: TimestampNs(economic_at),
            available: TimestampNs(available_at),
            received: TimestampNs(received_at),
        };
        let frontier = self
            .clock
            .frontier()
            .ok_or(FinancialErrorV1::InvalidInput("account feedback frontier"))?;
        if times.received < frontier.ts {
            return Err(FinancialErrorV1::InvalidInput(
                "retrograde account feedback",
            ));
        }
        let microstep = if times.received == frontier.ts {
            frontier
                .microstep
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?
        } else {
            0
        };
        let node = ClockEventV1 {
            id: EventIdV1(feedback_event_id),
            source: SourceIdV1((1 << 63) | feedback_event_id),
            source_sequence: 0,
            actor: ActorV1::Client,
            times,
            at: ClockInstantV1 {
                ts: times.received,
                microstep,
            },
            phase: ClockPhaseV1::Feedback,
            causes: vec![EventIdV1(source_event_id)],
        };
        Ok(Some(AccountFeedbackPlanV1 {
            node,
            effects,
            report: ReceivedAccountReportV1 {
                report_id,
                source_event_id,
                operation_ids: operations.iter().map(|op| op.operation_id).collect(),
                economic_at,
                available_at,
                received_at,
            },
        }))
    }

    pub(super) fn publish_account_feedback(
        &mut self,
        plan: AccountFeedbackPlanV1,
    ) -> FinancialResult<()> {
        let report_id = plan.report.report_id;
        self.schedule_order_actions(
            ActorV1::Exchange,
            plan.report.source_event_id,
            vec![(
                OrderActionV1::AccountFeedback { report_id },
                plan.node.times,
            )],
        )?;
        let order = self
            .order_execution
            .as_mut()
            .expect("configured order owner");
        order.account_reports.insert(
            report_id,
            PendingAccountReportV1 {
                report: plan.report,
                effects: plan.effects,
                feedback_event_id: plan.node.id.0,
                delivered: false,
            },
        );
        order.next_account_report = report_id + 1;
        order.generation += 1;
        Ok(())
    }

    pub(super) fn receive_account_report(
        &mut self,
        report_id: u64,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let pending = order
            .account_reports
            .get(&report_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown account report"))?;
        if pending.feedback_event_id != event.event_id
            || self.economic.get(&event.event_id) != Some(event)
            || event.action != CarryActionV1::Order(OrderActionV1::AccountFeedback { report_id })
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
            "missing account receive frontier",
        ))?;
        if frontier.ts.0 != event.received_at || frontier.microstep != event.microstep {
            return Err(FinancialErrorV1::InvalidInput("account receive frontier"));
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
        if !order.received.deliver(fact, event.received_at)? {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        order
            .account_reports
            .get_mut(&report_id)
            .expect("account report")
            .delivered = true;
        order.received_account_report_ids.push(report_id);
        order.generation = generation;
        Ok(())
    }
}
