//! An ordinary modeled IOC or FOK owns one match attempt at arrival.

use super::quantities::price_eligible;
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn is_immediate(tif: OrderTimeInForceV1) -> bool {
    matches!(tif, OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok)
}

impl CarrySessionV1 {
    pub(super) fn modeled_immediate_fee_role(
        &self,
        order: &NativeOrderV1,
        at: i64,
    ) -> Option<OrderLiquidityRoleV1> {
        let state = self.order_execution.as_ref()?;
        if self.mode != FinancialAdmissionV1::ModelProposal
            || state.liquidity.is_some()
            || state.business_plan.is_some()
            || !is_immediate(order.place.tif)
            || !matches!(order.place.demand, OrderDemandV1::Lots(_))
        {
            return None;
        }
        // The arrival attempt can only use the currently selected side.
        // Execution still revalidates that opportunity and its fee schedule.
        state
            .current_liquidity
            .get(&(order.place.symbol, order.place.side))
            .filter(|row| {
                row.remaining_lots > 0
                    && row.is_fresh_at(at)
                    && price_eligible(order, &row.opportunity)
            })
            .map(|row| row.opportunity.role)
    }

    pub(super) fn immediate_match_arrival(
        &self,
        state: &OrderExecutionStateV1,
        event: &CarryEventV1,
    ) -> FinancialResult<Option<NativeOrderV1>> {
        let action = event.causes.first().and_then(|id| self.economic.get(id));
        let order_id = match action.map(|source| &source.action) {
            Some(CarryActionV1::Order(OrderActionV1::CommandArrival(OrderCommandV1 {
                kind: OrderCommandKindV1::Place(place),
                ..
            }))) if is_immediate(place.tif) => Some(place.order_id),
            Some(CarryActionV1::Order(OrderActionV1::BusinessResponse { response_event_id })) => {
                state
                    .business_plan
                    .as_ref()
                    .and_then(|plan| {
                        plan.responses.iter().find(|response| {
                            response.event_id == *response_event_id
                                && response.outcome == OrderBusinessOutcomeV1::PlaceAccepted
                        })
                    })
                    .map(|response| response.order_id)
            }
            _ => None,
        };
        let Some(order_id) = order_id else {
            return Ok(None);
        };
        let (_, order) = self.order_snapshot(order_id)?;
        Ok(
            (is_immediate(order.place.tif) && order.lifecycle.lifecycle().is_working())
                .then_some(order),
        )
    }

    pub(in crate::account::carry) fn validate_modeled_immediate_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let Some(state) = &self.order_execution else {
            return Ok(());
        };
        if state.liquidity.is_some() {
            return Ok(());
        }
        let immediate: BTreeMap<_, _> = state
            .orders
            .iter()
            .filter(|(_, order)| is_immediate(order.place.tif))
            .map(|(_, order)| {
                (
                    order.place.order_id,
                    order.lifecycle.lifecycle().is_working(),
                )
            })
            .collect();
        if immediate.is_empty() {
            return Ok(());
        }
        let mut arrivals = BTreeMap::new();
        let mut working_arrivals = BTreeSet::new();
        for entry in state.reports.values() {
            let report = &entry.report;
            let Some(&working) = immediate.get(&report.order_id) else {
                continue;
            };
            if report.kind == OrderReportKindV1::Accepted {
                arrivals.insert(report.order_id, (report.available_at, entry.cause));
                if working {
                    working_arrivals.insert(entry.cause);
                }
            } else if matches!(
                report.kind,
                OrderReportKindV1::Filled | OrderReportKindV1::Canceled
            ) && let Some(event) = self.economic.get(&entry.cause)
                && matches!(
                    event.action,
                    CarryActionV1::Order(OrderActionV1::Match { .. })
                )
            {
                let Some(&(at, cause)) = arrivals.get(&report.order_id) else {
                    return Err(FinancialErrorV1::InvalidInput(
                        "modeled immediate match lacks an accepted arrival",
                    ));
                };
                if at != report.available_at {
                    let message = if report.kind == OrderReportKindV1::Filled {
                        "modeled immediate fill after its arrival timestamp"
                    } else {
                        "modeled immediate cancellation after its arrival timestamp"
                    };
                    return Err(FinancialErrorV1::InvalidInput(message));
                }
                if event.causes.first() != Some(&cause)
                    && !self.is_legacy_bar_child_match(event, cause, report.order_id)
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "modeled immediate resolution used a different arrival match",
                    ));
                }
            }
        }
        if !working_arrivals.is_empty() {
            for event in self.economic.values() {
                if matches!(
                    event.action,
                    CarryActionV1::Order(OrderActionV1::Match { .. })
                ) && self
                    .clock
                    .registered_dispatch_v1(event.event_id)
                    .is_some_and(|(_, dispatch)| dispatch.is_none())
                    && let Some(cause) = event.causes.first()
                {
                    working_arrivals.remove(cause);
                }
            }
        }
        if !working_arrivals.is_empty() {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled immediate order outlived its arrival match",
            ));
        }
        Ok(())
    }

    fn is_legacy_bar_child_match(
        &self,
        execution: &CarryEventV1,
        arrival_id: u64,
        order_id: u64,
    ) -> bool {
        // The bar controller jointly staged its private opportunity and one
        // child arrival. Older packets can use that sibling execution at the
        // same microstep, with no other orders or authorable liquidity.
        if self.bar_controller.is_none() {
            return false;
        }
        let Some(arrival) = self.economic.get(&arrival_id) else {
            return false;
        };
        let Some(quote) = execution
            .causes
            .first()
            .and_then(|id| self.economic.get(id))
        else {
            return false;
        };
        let CarryActionV1::Order(OrderActionV1::CommandArrival(OrderCommandV1 {
            kind: OrderCommandKindV1::Place(place),
            ..
        })) = &arrival.action
        else {
            return false;
        };
        let CarryActionV1::Order(OrderActionV1::Opportunity(opportunity)) = &quote.action else {
            return false;
        };
        const GENERATED_SOURCE: u64 = 1 << 63;
        arrival.source_id & GENERATED_SOURCE != 0
            && quote.source_id & GENERATED_SOURCE != 0
            && place.order_id == order_id
            && opportunity.liquidity_id == order_id
            && opportunity.symbol == place.symbol
            && opportunity.side == place.side
            && quote.causes == arrival.causes
            && !arrival.causes.is_empty()
            && quote.available_at == arrival.available_at
            && quote.microstep == arrival.microstep
            && arrival.microstep.checked_add(1) == Some(execution.microstep)
    }
}
