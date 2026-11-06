use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

impl CarrySessionV1 {
    pub(in crate::account::carry) fn order_event(
        &mut self,
        event: &CarryEventV1,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        match action {
            OrderActionV1::Configure {
                profile,
                instruments,
                risk,
            } => {
                if self.order_execution.is_some() {
                    return Err(FinancialErrorV1::InvalidInput(
                        "order owner already configured",
                    ));
                }
                let order = OrderExecutionStateV1::new(
                    profile.clone(),
                    instruments.clone(),
                    risk.clone(),
                    &self.account,
                    event.available_at,
                )?;
                self.order_execution = Some(order);
            }
            OrderActionV1::Submit(command) => {
                let at = event.available_at.max(event.received_at);
                self.stage_order_commands(event.event_id, std::slice::from_ref(command), at)?;
            }
            OrderActionV1::Decision { decision_id } => {
                let order = self
                    .order_execution
                    .as_mut()
                    .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
                if order.callback_failed {
                    return Err(FinancialErrorV1::Poisoned);
                }
                order.last_decision =
                    Some((*decision_id, event.available_at.max(event.received_at)));
                order.last_decision_event = Some(event.event_id);
                order.paused_for_callback = self.order_callbacks;
            }
            OrderActionV1::CommandArrival(command) => self.order_command_arrival(event, command)?,
            OrderActionV1::Opportunity(opportunity) => {
                self.order_opportunity(event, opportunity)?
            }
            OrderActionV1::Match { liquidity_id } => self.order_match(event, *liquidity_id)?,
            OrderActionV1::Expire { order_id } => {
                self.terminate_order(event, *order_id, "GTD_EXPIRED")?
            }
            OrderActionV1::Feedback { report_id } => {
                self.receive_order_report(*report_id, event)?;
                if self.order_callbacks {
                    self.schedule_order_actions(
                        crate::session::causal_clock::ActorV1::Client,
                        event.event_id,
                        vec![(
                            OrderActionV1::Decision {
                                decision_id: event.event_id,
                            },
                            super::metadata::event_times(event),
                        )],
                    )?;
                }
            }
            // These branches are deliberately unpromoted until financial/
            // matching integration is completed and certified in this phase.
            OrderActionV1::ObservedReport { .. } => {
                return Err(FinancialErrorV1::InvalidInput(
                    "order execution branch not yet qualified",
                ));
            }
        }
        self.report.visited += 1;
        self.report.last_event = Some(event.event_id);
        Ok(())
    }
}
