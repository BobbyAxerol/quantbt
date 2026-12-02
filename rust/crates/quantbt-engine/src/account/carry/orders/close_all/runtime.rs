use super::super::scheduling::SubmissionActor;
use super::*;
use crate::orders::{
    algorithms_v1::TriggerSourceV1,
    lifecycle_v1::{LifecycleV1, TerminalReasonV1},
};
use std::collections::BTreeMap;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn configure_close_all(
        &mut self,
        event: &CarryEventV1,
        specs: &[CloseAllSpecV1],
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !order.close_all.is_empty()
            || !order.algorithms.is_empty()
            || !order.packages.is_empty()
            || self.bar_controller.is_some()
            || order.business_plan.is_some()
            || self.mode != FinancialAdmissionV1::ModelProposal
            || specs.is_empty()
            || specs.len() > CLOSE_ALL_MAXIMUM_TASKS_V1
        {
            return invalid("close-all configuration lifetime/capacity/execution authority");
        }
        let bindings = order.bindings.values().cloned().collect::<Vec<_>>();
        let mut states = BTreeMap::new();
        let mut actions = Vec::new();
        let mut tasks = std::collections::BTreeSet::new();
        let mut children = std::collections::BTreeSet::new();
        let mut commands = std::collections::BTreeSet::new();
        let mut positions = std::collections::BTreeSet::new();
        for spec in specs {
            validate_binding(spec, &order.profile, &bindings, &self.account.plan)?;
            let state = CloseAllStateV1::new(spec.clone(), order.profile.submit_latency_ns)?;
            if spec.starts_at < event.available_at
                || !tasks.insert(spec.task_id)
                || !positions.insert((spec.account, spec.instrument))
                || !children.insert(spec.order_id)
                || !commands.insert(spec.command_id_base)
                || !commands.insert(spec.command_id_base + 1)
                || order.aliases.resolve(spec.order_id as i64).is_some()
                || order.commands.contains_key(&spec.command_id_base)
                || order.commands.contains_key(&(spec.command_id_base + 1))
                || order
                    .orders
                    .iter()
                    .any(|(_, o)| o.place.task_id == spec.task_id)
                || spec.trigger_ticks % order.price_tick_multiples[&spec.symbol] != 0
            {
                return invalid("close-all time/grid/identity conflict");
            }
            for at in [state.output().arm_at, spec.deadline_at] {
                actions.push((
                    OrderActionV1::CloseAllWake {
                        policy_id: spec.policy_id,
                    },
                    times(at),
                ));
            }
            if states.insert(spec.policy_id, state).is_some() {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
        }
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        self.order_execution.as_mut().expect("orders").close_all = states;
        Ok(())
    }

    pub(in crate::account::carry::orders) fn close_all_observation(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
        source: TriggerSourceV1,
        price_ticks: i64,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if order.close_all.is_empty() {
            return Ok(());
        }
        let mut updates = BTreeMap::new();
        let mut actions = Vec::new();
        for (&id, state) in &order.close_all {
            if state.spec().symbol != symbol
                || !state.eligible(source, price_ticks, event.available_at)
            {
                continue;
            }
            let mut next = state.clone();
            let spec = state.spec();
            let position = self
                .account
                .state()
                .positions
                .get(&(spec.account, spec.instrument))
                .map_or(0, |p| p.lots);
            // Include earlier latches from this same observation before any
            // wake is published. Two mandates cannot borrow the same position.
            let competing = order.competing_close_all_exit(state)
                || updates.values().any(|other: &CloseAllStateV1| {
                    other.spec().account == spec.account
                        && other.spec().instrument == spec.instrument
                        && other.owns_active_commitment()
                });
            next.latch(
                CloseAllTriggerObservationV1 {
                    event_id: event.event_id,
                    source_id: event.source_id,
                    source_sequence: event.source_sequence,
                    revision: event.revision,
                    economic_at: event.economic_at,
                    available_at: event.available_at,
                    received_at: event.received_at,
                    source,
                    price_ticks,
                },
                position,
                competing,
            )?;
            if next.output().status == CloseAllStatusV1::Triggered {
                actions.push((
                    OrderActionV1::CloseAllWake { policy_id: id },
                    times(event.available_at),
                ));
            }
            updates.insert(id, next);
        }
        // No latch or child is visible if any transition overflows or clock
        // admission fails. Once installed, the snapshot never changes at wake.
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .close_all
            .extend(updates);
        Ok(())
    }

    pub(in crate::account::carry::orders) fn close_all_wake(
        &mut self,
        event: &CarryEventV1,
        policy_id: u64,
    ) -> FinancialResult<()> {
        let at = event.available_at;
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let mut next = order
            .close_all
            .get(&policy_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown close-all task"))?
            .clone();
        if next.output().status.is_terminal() {
            return Ok(());
        }
        let mut commands = Vec::new();
        if at >= next.spec().deadline_at {
            if next.output().child_order_id.is_some() && next.output().cancel_command_id.is_none() {
                commands.push(next.cancel_command());
                next.output.cancel_command_id = Some(next.spec().command_id_base + 1);
            } else if next.output().child_order_id.is_none() {
                next.transition(
                    CloseAllStatusV1::Expired,
                    Some("DEADLINE_BEFORE_TRIGGER"),
                    at,
                );
            }
        } else if next.output().status == CloseAllStatusV1::Triggered {
            let command = next
                .place_command()
                .ok_or(FinancialErrorV1::InvalidInput("unlatched close-all child"))?;
            commands.push(command);
            next.output.place_command_id = Some(next.spec().command_id_base);
            next.output.child_order_id = Some(next.spec().order_id);
            next.transition(CloseAllStatusV1::Submitted, None, at);
        } else if at >= next.output().arm_at && next.output().status == CloseAllStatusV1::Scheduled
        {
            next.transition(CloseAllStatusV1::Armed, None, at);
        }
        self.stage_actor_order_step(
            event.event_id,
            &commands,
            at,
            SubmissionActor {
                by: ActorV1::Native,
                local: true,
            },
            Vec::new(),
            CommandWorkOriginV1::Algorithm,
        )?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .close_all
            .insert(policy_id, next);
        Ok(())
    }

    pub(in crate::account::carry::orders) fn refresh_close_all(
        &mut self,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        let Some(order) = self.order_execution.as_ref() else {
            return Ok(());
        };
        if order.close_all.is_empty() {
            return Ok(());
        }
        let mut updates = Vec::new();
        for (&id, state) in &order.close_all {
            let Some(child) = state
                .output()
                .child_order_id
                .and_then(|id| order.aliases.resolve(id as i64))
                .and_then(|h| order.orders.get(h))
            else {
                continue;
            };
            let mut next = state.clone();
            let q = child.lifecycle.quantities();
            next.output.filled_lots = child.actual_fill_lots;
            next.output.working_lots =
                i64::try_from(q.working).map_err(|_| FinancialErrorV1::Overflow)?;
            next.output.terminal_unfilled_lots =
                i64::try_from(q.terminal_remainder).map_err(|_| FinancialErrorV1::Overflow)?;
            let latest = order
                .report_ids_by_order
                .get(&child.place.order_id)
                .and_then(|ids| ids.last())
                .and_then(|id| order.reports.get(id));
            let (status, reason, at) = match child.lifecycle.lifecycle() {
                LifecycleV1::Created | LifecycleV1::Submitted => {
                    (CloseAllStatusV1::Submitted, None, event.available_at)
                }
                LifecycleV1::Working => (CloseAllStatusV1::Working, None, event.available_at),
                LifecycleV1::PartiallyFilled => {
                    (CloseAllStatusV1::PartiallyFilled, None, event.available_at)
                }
                LifecycleV1::Terminal(t) => (
                    match t.reason {
                        TerminalReasonV1::Filled => CloseAllStatusV1::Filled,
                        TerminalReasonV1::Rejected => CloseAllStatusV1::Rejected,
                        TerminalReasonV1::Canceled => CloseAllStatusV1::Canceled,
                        TerminalReasonV1::Expired => CloseAllStatusV1::Expired,
                    },
                    latest.and_then(|r| r.report.reason),
                    t.times.available.0,
                ),
            };
            next.transition(status, reason, at);
            updates.push((id, next));
        }
        self.order_execution
            .as_mut()
            .expect("orders")
            .close_all
            .extend(updates);
        Ok(())
    }
}
