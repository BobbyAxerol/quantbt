//! An ordinary modeled IOC or FOK owns one match attempt at arrival.

use crate::{account::{carry::*, native_currency::*}, orders::execution_v1::*};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn is_immediate(tif: OrderTimeInForceV1) -> bool {
    matches!(tif, OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok)
}

impl CarrySessionV1 {
    pub(super) fn immediate_match_arrival(
        &self,
        state: &OrderExecutionStateV1,
        event: &CarryEventV1,
    ) -> FinancialResult<Option<NativeOrderV1>> {
        let action = event.causes.first().and_then(|id| self.economic.get(id));
        let order_id = match action.map(|source| &source.action) {
            Some(CarryActionV1::Order(OrderActionV1::CommandArrival(OrderCommandV1 {
                kind: OrderCommandKindV1::Place(place), ..
            }))) if is_immediate(place.tif) => Some(place.order_id),
            Some(CarryActionV1::Order(OrderActionV1::BusinessResponse { response_event_id })) =>
                state.business_plan.as_ref().and_then(|plan| plan.responses.iter()
                    .find(|response| response.event_id == *response_event_id
                        && response.outcome == OrderBusinessOutcomeV1::PlaceAccepted))
                    .map(|response| response.order_id),
            _ => None,
        };
        let Some(order_id) = order_id else { return Ok(None); };
        let (_, order) = self.order_snapshot(order_id)?;
        Ok((is_immediate(order.place.tif) && order.lifecycle.lifecycle().is_working()).then_some(order))
    }

    pub(in crate::account::carry) fn validate_modeled_immediate_checkpoint(&self) -> FinancialResult<()> {
        let Some(state) = &self.order_execution else { return Ok(()); };
        if state.liquidity.is_some() {
            return Ok(());
        }
        let immediate: BTreeMap<_, _> = state.orders.iter()
            .filter(|(_, order)| is_immediate(order.place.tif))
            .map(|(_, order)| (order.place.order_id, order.lifecycle.lifecycle().is_working()))
            .collect();
        if immediate.is_empty() {
            return Ok(());
        }
        let mut arrivals = BTreeMap::new();
        let mut working_arrivals = BTreeSet::new();
        for entry in state.reports.values() {
            let report = &entry.report;
            let Some(&working) = immediate.get(&report.order_id) else { continue; };
            if report.kind == OrderReportKindV1::Accepted {
                arrivals.insert(report.order_id, report.available_at);
                if working {
                    working_arrivals.insert(entry.cause);
                }
            } else if report.kind == OrderReportKindV1::Filled
                && self.economic.get(&entry.cause).is_some_and(|event|
                    matches!(event.action, CarryActionV1::Order(OrderActionV1::Match { .. })))
                && arrivals.get(&report.order_id) != Some(&report.available_at)
            {
                return Err(FinancialErrorV1::InvalidInput("modeled immediate fill after its arrival timestamp"));
            }
        }
        if !working_arrivals.is_empty() {
            for event in self.economic.values() {
                if matches!(event.action, CarryActionV1::Order(OrderActionV1::Match { .. }))
                    && self.clock.registered_dispatch_v1(event.event_id).is_some_and(|(_, dispatch)| dispatch.is_none())
                    && let Some(cause) = event.causes.first()
                {
                    working_arrivals.remove(cause);
                }
            }
        }
        if !working_arrivals.is_empty() {
            return Err(FinancialErrorV1::InvalidInput("modeled immediate order outlived its arrival match"));
        }
        Ok(())
    }
}
