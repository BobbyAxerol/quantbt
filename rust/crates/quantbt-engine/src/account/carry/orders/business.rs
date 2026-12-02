//! Identified modeled business responses over the canonical command lifecycle.
use super::{emission::empty_effects, metadata::*};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
};

#[cfg(test)]
#[path = "business_tests.rs"]
mod tests;

impl CarrySessionV1 {
    pub(super) fn configure_business_responses(
        &mut self,
        plan: &OrderBusinessResponsePlanV1,
        at: i64,
    ) -> FinancialResult<()> {
        plan.validate()?;
        let order = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if order.business_plan.is_some()
            || !order.commands.is_empty()
            || plan.responses.iter().any(|row| row.effective_at < at)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "business response configuration frontier",
            ));
        }
        let generation = order
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        order.business_plan = Some(plan.clone());
        order.generation = generation;
        Ok(())
    }

    /// Called only after unchanged local lot/price/risk/funds preflight passed.
    /// A selected place remains Submitted, so matching cannot see it as working.
    pub(super) fn defer_business_response(
        &mut self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
    ) -> FinancialResult<bool> {
        if matches!(
            event.action,
            CarryActionV1::Order(OrderActionV1::BusinessResponse { .. })
        ) {
            return Ok(false);
        }
        let order = self.order_execution.as_ref().expect("orders");
        let Some(response) = order.business_plan.as_ref().and_then(|plan| {
            plan.responses
                .iter()
                .find(|row| row.command_id == command.command_id)
        }) else {
            return Ok(false);
        };
        if let Some(mandate) = self
            .economic
            .get(&response.event_id)
            .and_then(|reply| self.maintenance_source(reply, command.command_id))
        {
            if self.maintenance_source(event, command.command_id) != Some(mandate) {
                return Err(FinancialErrorV1::InvalidInput(
                    "maintenance business response requires its native mandate",
                ));
            }
        }
        let (order_id, revision, compatible) = match command.kind {
            OrderCommandKindV1::Place(ref place) => (
                place.order_id,
                place.revision_id,
                matches!(
                    response.outcome,
                    OrderBusinessOutcomeV1::PlaceAccepted
                        | OrderBusinessOutcomeV1::PlaceRejected
                        | OrderBusinessOutcomeV1::PlaceRateLimited
                ),
            ),
            OrderCommandKindV1::Cancel { order_id } => {
                let revision = order
                    .aliases
                    .resolve(order_id as i64)
                    .and_then(|handle| order.orders.get(handle))
                    .map(|row| row.place.revision_id);
                (
                    order_id,
                    revision.ok_or(FinancialErrorV1::InvalidInput("business response order"))?,
                    matches!(
                        response.outcome,
                        OrderBusinessOutcomeV1::CancelRejected
                            | OrderBusinessOutcomeV1::CancelAccepted
                    ),
                )
            }
            OrderCommandKindV1::Amend {
                order_id,
                revision_id,
                ..
            } => (
                order_id,
                revision_id,
                matches!(
                    response.outcome,
                    OrderBusinessOutcomeV1::AmendAccepted | OrderBusinessOutcomeV1::AmendRejected
                ),
            ),
        };
        if !compatible
            || response.order_id != order_id
            || response.revision_id != revision
            || response.effective_at <= event.available_at
            || response.economic_at < order.commands[&command.command_id].requested_at
        {
            return Err(FinancialErrorV1::InvalidInput(
                "business response command identity/frontier",
            ));
        }
        let order = self.order_execution.as_mut().expect("orders");
        if !order.business_pending.contains(&command.command_id) {
            let generation = order
                .generation
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
            order.business_pending.insert(command.command_id);
            order.generation = generation;
        }
        Ok(true)
    }

    pub(super) fn order_business_response(
        &mut self,
        event: &CarryEventV1,
        response_event_id: u64,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let response = order
            .business_plan
            .as_ref()
            .and_then(|plan| {
                plan.responses
                    .iter()
                    .find(|row| row.event_id == response_event_id)
            })
            .ok_or(FinancialErrorV1::InvalidInput("unknown business response"))?
            .clone();
        if event.event_id != response.event_id
            || event.source_id != response.source_id
            || event.source_sequence != response.source_sequence
            || event.economic_at != response.economic_at
            || event.available_at != response.available_at
            || event.received_at != response.received_at
            || event.microstep != response.microstep
            || !event.fees.is_empty()
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if order.business_resolved.contains(&response.command_id) {
            return Ok(());
        }
        let maintenance = self
            .maintenance_source(event, response.command_id)
            .is_some();
        let command = order.commands.get(&response.command_id);
        let amend = matches!(
            response.outcome,
            OrderBusinessOutcomeV1::AmendAccepted | OrderBusinessOutcomeV1::AmendRejected
        );
        if amend
            && !matches!(command.map(|row| &row.command.kind),
            Some(OrderCommandKindV1::Amend { order_id, revision_id, .. })
                if *order_id == response.order_id && *revision_id == response.revision_id)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "business amendment response command or requested revision mismatch",
            ));
        }
        if !order.business_pending.contains(&response.command_id) {
            if (maintenance && command.is_none())
                || ((amend || maintenance)
                    && order.reports.values().any(|row| {
                        row.report.command_id == response.command_id
                            && row.report.kind == OrderReportKindV1::Rejected
                    }))
            {
                // An authored answer cannot revive a command refused by local admission.
                return Ok(());
            }
            return Err(FinancialErrorV1::InvalidInput(
                "business response requires locally admitted pending command",
            ));
        }
        let command = command
            .ok_or(FinancialErrorV1::InvalidInput(
                "unknown business response command",
            ))?
            .command
            .clone();
        let (handle, mut next) = self.order_snapshot(response.order_id)?;
        if !amend && next.place.revision_id != response.revision_id {
            return Err(FinancialErrorV1::InvalidInput(
                "business response revision mismatch",
            ));
        }
        let mut effective = event.clone();
        effective.economic_at = response.effective_at;
        let (accepted, rejection_reason) = match response.outcome {
            OrderBusinessOutcomeV1::PlaceAccepted => (Some(OrderReportKindV1::Accepted), None),
            OrderBusinessOutcomeV1::CancelAccepted => (Some(OrderReportKindV1::Canceled), None),
            OrderBusinessOutcomeV1::AmendAccepted => (Some(OrderReportKindV1::Amended), None),
            OrderBusinessOutcomeV1::PlaceRejected => {
                (None, Some("DECLARED_MODELED_PLACE_REJECTED"))
            }
            OrderBusinessOutcomeV1::PlaceRateLimited => {
                (None, Some("DECLARED_MODELED_PLACE_RATE_LIMITED"))
            }
            OrderBusinessOutcomeV1::CancelRejected => {
                (None, Some("DECLARED_MODELED_CANCEL_REJECTED"))
            }
            OrderBusinessOutcomeV1::AmendRejected => {
                (None, Some("DECLARED_MODELED_AMEND_REJECTED"))
            }
        };
        if let Some(expected) = accepted {
            self.order_command_arrival(&effective, &command)?;
            if !self
                .order_execution
                .as_ref()
                .expect("orders")
                .reports
                .values()
                .any(|row| {
                    row.cause == event.event_id
                        && row.report.command_id == command.command_id
                        && (row.report.kind == expected
                            || ((amend || maintenance)
                                && row.report.kind == OrderReportKindV1::Rejected))
                })
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "declared acceptance failed native admission",
                ));
            }
        } else {
            if matches!(
                response.outcome,
                OrderBusinessOutcomeV1::PlaceRejected | OrderBusinessOutcomeV1::PlaceRateLimited
            ) && (next.actual_fill_lots != 0
                || next.reservation_id.is_some()
                || next.lifecycle.lifecycle().is_working())
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "business place rejection conflicts with committed acceptance/fill",
                ));
            }
            next.lifecycle
                .resolve(CommandResolutionV1 {
                    command: CommandIdV1(command.command_id),
                    times: event_times(&effective),
                    economic_ordinal: Some(self.order_ordinal()?),
                    decision: CommandDecisionV1::Reject(RejectionReasonV1::Admission(2)),
                })
                .map_err(order_error)?;
            let report = self.base_order_report(
                &effective,
                Some(&next),
                response.order_id,
                command.command_id,
                OrderReportKindV1::Rejected,
                rejection_reason,
            )?;
            self.preflight_order_report(event.event_id, &report)?;
            // An amend or cancel rejection preserves the accepted terms and reserve.
            self.install_order(handle, next)?;
            self.publish_order_report(event.event_id, report, empty_effects())?;
        }
        let order = self.order_execution.as_mut().expect("orders");
        let generation = order
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        order.business_pending.remove(&response.command_id);
        order.business_resolved.insert(response.command_id);
        order.generation = generation;
        Ok(())
    }
}
