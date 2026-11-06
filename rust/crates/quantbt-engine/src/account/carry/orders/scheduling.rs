use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;

impl CarrySessionV1 {
    /// Stage all event metadata in the existing clock once. Event IDs occupy a
    /// reserved namespace, so future external IDs cannot perturb earlier IDs.
    pub(super) fn schedule_order_actions(
        &mut self,
        by: ActorV1,
        cause: u64,
        actions: Vec<(OrderActionV1, EventTimesV1)>,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let start = order.next_event;
        let end = start
            .checked_add(actions.len() as u64)
            .filter(|end| *end < (1 << 58))
            .ok_or(FinancialErrorV1::Capacity)?;
        let frontier = self.clock.frontier().ok_or(FinancialErrorV1::InvalidInput(
            "missing order clock frontier",
        ))?;
        let mut events = Vec::with_capacity(actions.len());
        let mut nodes = Vec::with_capacity(actions.len());
        for (offset, (action, times)) in actions.into_iter().enumerate() {
            let id = start + offset as u64;
            let (actor, phase) = action.actor_phase();
            let at = times.known_at(actor);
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
            let source_id = (1 << 63) | id;
            nodes.push(ClockEventV1 {
                id: EventIdV1(id),
                source: SourceIdV1(source_id),
                source_sequence: 0,
                actor,
                times,
                at: ClockInstantV1 { ts: at, microstep },
                phase,
                causes: vec![EventIdV1(cause)],
            });
            events.push(CarryEventV1 {
                event_id: id,
                source_id,
                source_sequence: 0,
                economic_at: times.economic.0,
                available_at: times.available.0,
                received_at: times.received.0,
                microstep,
                revision: 0,
                causes: vec![cause],
                fees: Vec::new(),
                action: CarryActionV1::Order(action),
            });
        }
        self.clock
            .schedule_generated_batch(by, &nodes)
            .map_err(|_| FinancialErrorV1::InvalidInput("generated order causal batch"))?;
        for event in events {
            self.economic.insert(event.event_id, event);
        }
        self.order_execution
            .as_mut()
            .expect("configured order owner")
            .next_event = end;
        Ok(())
    }

    pub(super) fn stage_order_commands(
        &mut self,
        cause: u64,
        commands: &[OrderCommandV1],
        at: i64,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let prepared = order.prepare_submissions(commands, at)?;
        let mut actions = Vec::with_capacity(prepared.commands().len());
        for row in prepared.commands() {
            let latency = match row.command.kind {
                OrderCommandKindV1::Place(_) => order.profile.submit_latency_ns,
                OrderCommandKindV1::Cancel { .. } => order.profile.cancel_latency_ns,
                OrderCommandKindV1::Amend { .. } => order.profile.amend_latency_ns,
            };
            let effective = at.checked_add(latency).ok_or(FinancialErrorV1::Overflow)?;
            actions.push((
                OrderActionV1::CommandArrival(row.command.clone()),
                EventTimesV1 {
                    economic: TimestampNs(effective),
                    available: TimestampNs(effective),
                    received: TimestampNs(effective),
                },
            ));
        }
        self.schedule_order_actions(ActorV1::Client, cause, actions)?;
        self.order_execution
            .as_mut()
            .expect("configured order owner")
            .commit_submissions(prepared)?;
        Ok(())
    }
}
