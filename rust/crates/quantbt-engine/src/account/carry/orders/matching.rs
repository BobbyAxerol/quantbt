use super::{
    immediate::is_immediate,
    metadata::*,
    quantities::{eligible_at_price, price_eligible},
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
    session::causal_clock::ActorV1,
};

impl CarrySessionV1 {
    pub(super) fn order_opportunity(
        &mut self,
        event: &CarryEventV1,
        opportunity: &OrderOpportunityV1,
    ) -> FinancialResult<()> {
        // Cold source identity has already certified this exact repeated fact.
        // Even a late microstep retry must not restore a superseded budget.
        if self.liquidity_retries.contains(&event.event_id) {
            return Ok(());
        }
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let binding = state
            .bindings
            .get(&opportunity.symbol)
            .ok_or(FinancialErrorV1::InvalidInput("opportunity symbol"))?;
        if opportunity.lots < 0
            || opportunity.price_ticks <= 0
            || opportunity.price_ticks % state.price_tick_multiples[&opportunity.symbol] != 0
            || ![-1, 1].contains(&opportunity.side)
            || opportunity.maximum_age_ns < 0
            || binding
                .lower_price_ticks
                .is_some_and(|v| opportunity.price_ticks < v)
            || binding
                .upper_price_ticks
                .is_some_and(|v| opportunity.price_ticks > v)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled opportunity units/price/age",
            ));
        }
        let key = (opportunity.symbol, opportunity.side);
        if let Some(old) = state.current_liquidity.get(&key)
            && old.opportunity.liquidity_id == opportunity.liquidity_id
        {
            if old.opportunity != *opportunity || old.available_at != event.available_at {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            return Ok(()); // A retry cannot replenish consumed liquidity.
        }
        let mut match_times = event_times(event);
        // A synthetic match is a NEW action at the exchange-known frontier,
        // not a recorded execution at the source observation's older time.
        match_times.economic = match_times.available;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::Match {
                    liquidity_id: opportunity.liquidity_id,
                },
                match_times,
            )],
        )?;
        self.order_execution
            .as_mut()
            .expect("order owner")
            .current_liquidity
            .insert(
                key,
                OpportunityStateV1 {
                    opportunity: opportunity.clone(),
                    available_at: event.available_at,
                    remaining_lots: opportunity.lots,
                },
            );
        Ok(())
    }

    pub(super) fn order_match(
        &mut self,
        event: &CarryEventV1,
        liquidity_id: u64,
    ) -> FinancialResult<()> {
        // Firm package allocations are consumed only by the atomic workspace,
        // never by arrival-generated matches against the public shared book.
        if event.causes.iter().any(|cause| self.economic.get(cause).is_some_and(|source| {
            matches!(&source.action, CarryActionV1::Order(action) if action.package_atomic_parts().is_some_and(|(_,quote,_)|quote.is_some()))
        })) {
            return Ok(());
        }
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let arrival = self.immediate_match_arrival(state, event)?;
        let selected = if let Some(order) = arrival.as_ref() {
            let key = (order.place.symbol, order.place.side);
            let bound = event
                .causes
                .first()
                .and_then(|id| self.economic.get(id))
                .and_then(|source| match &source.action {
                    CarryActionV1::Order(OrderActionV1::CommandArrival(command)) => {
                        self.maintenance_quote(source, command.command_id)
                    }
                    _ => None,
                });
            // An opportunity may be replaced between arrival and this
            // execution microstep. Its old price and capacity cease to exist.
            state
                .current_liquidity
                .get(&key)
                .filter(|row| {
                    bound.is_none_or(|id| row.opportunity.liquidity_id == id)
                        && price_eligible(order, &row.opportunity)
                })
                .map(|row| (key, row))
        } else {
            state
                .current_liquidity
                .iter()
                .find(|(_, row)| row.opportunity.liquidity_id == liquidity_id)
                .map(|(&key, row)| (key, row))
        };
        let Some((key, opportunity)) = selected else {
            if let Some(order) = arrival {
                return self.terminate_order(
                    event,
                    order.place.order_id,
                    "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY",
                );
            }
            return Ok(());
        };
        let opportunity = opportunity.clone();
        let arrival_order_id = arrival.map(|order| order.place.order_id);
        let handles = state.indexes.active_priority_handles();
        for handle in handles {
            let Some(order) = self
                .order_execution
                .as_ref()
                .expect("order owner")
                .orders
                .get(handle)
                .cloned()
            else {
                continue;
            };
            let immediate = is_immediate(order.place.tif);
            // An observation or another order's arrival can dispatch a match
            // before this immediate order's own execution microstep.
            if (immediate && arrival_order_id != Some(order.place.order_id))
                || !price_eligible(&order, &opportunity.opportunity)
            {
                continue;
            }
            if self.pooled_mandate_changed(&order, event.available_at)? {
                self.terminate_order(event, order.place.order_id, "MAINTENANCE_MANDATE_CHANGED")?;
                continue;
            }
            if !opportunity.is_fresh_at(event.available_at)
                || (order.place.post_only
                    && opportunity.opportunity.role == OrderLiquidityRoleV1::Taker)
            {
                if immediate {
                    self.terminate_order(
                        event,
                        order.place.order_id,
                        "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY",
                    )?;
                }
                continue;
            }
            if opportunity.opportunity.role == OrderLiquidityRoleV1::Taker
                && self.would_self_trade(&order)?
            {
                self.terminate_order(event, order.place.order_id, "STP_CANCEL_TAKER")?;
                continue;
            }
            let remaining = self
                .order_execution
                .as_ref()
                .expect("order owner")
                .current_liquidity[&key]
                .remaining_lots;
            let binding = self.order_binding(&order)?;
            let whole = self.demand_lots(
                &order,
                opportunity.opportunity.price_ticks,
                opportunity.opportunity.role,
                binding.maximum_lots,
            )?;
            let reducible = if order.place.reduce_only {
                self.reducible_order_lots(&order)?
            } else {
                i64::MAX
            };
            let lots = self.funded_demand_lots(
                &order,
                opportunity.opportunity.price_ticks,
                opportunity.opportunity.role,
                remaining.min(reducible),
            )?;
            let fok_incomplete = matches!(order.place.tif, OrderTimeInForceV1::Fok)
                && (lots != whole
                    || whole == 0
                    || matches!(order.place.demand, OrderDemandV1::Lots(_) if whole as u64 != order.lifecycle.quantities().leaves));
            if fok_incomplete || lots == 0 {
                if immediate || reducible == 0 {
                    self.terminate_order(
                        event,
                        order.place.order_id,
                        if fok_incomplete {
                            "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
                        } else {
                            "NO_TRADABLE_REMAINDER"
                        },
                    )?;
                }
                continue;
            }
            self.fill_order_opportunity(
                event,
                handle,
                order,
                &opportunity.opportunity,
                lots,
                immediate,
            )?;
        }
        Ok(())
    }

    pub(super) fn would_self_trade(&self, order: &NativeOrderV1) -> FinancialResult<bool> {
        self.would_self_trade_at(order, None)
    }

    // A modeled path supplies an external execution price. An older own
    // order behind it cannot be the counterparty at this touch. At equality
    // we retain the conservative cancel-taker rule (no modeled queue).
    pub(super) fn would_self_trade_at(
        &self,
        order: &NativeOrderV1,
        external: Option<(i64, i64)>,
    ) -> FinancialResult<bool> {
        let state = self.order_execution.as_ref().expect("order owner");
        for other in state
            .indexes
            .active_priority_iter()
            .filter_map(|handle| state.orders.get(handle))
        {
            if other.place.order_id == order.place.order_id
                || other.place.symbol != order.place.symbol
                || other.place.account != order.place.account
                || other.place.side != -order.place.side
                || other.sequence >= order.sequence
            {
                continue;
            }
            if let Some((ticks, remaining)) = external {
                // Both sides must admit a payable lot at this touch. Lattice
                // dust stays live for a later price, but cannot self-trade here.
                let executable = |candidate: &NativeOrderV1| -> FinancialResult<bool> {
                    Ok(
                        eligible_at_price(candidate.place.style, candidate.place.side, ticks)
                            && self.demand_lots(
                                candidate,
                                ticks,
                                OrderLiquidityRoleV1::Taker,
                                remaining,
                            )? > 0,
                    )
                };
                if executable(other)? && executable(order)? {
                    return Ok(true);
                }
            } else if match (order.place.style, other.place.style) {
                (_, OrderStyleV1::Market) | (OrderStyleV1::Market, _) => true,
                (
                    OrderStyleV1::Limit { price_ticks: a },
                    OrderStyleV1::Limit { price_ticks: b },
                ) => {
                    if order.place.side == 1 {
                        a >= b
                    } else {
                        a <= b
                    }
                }
            } {
                return Ok(true);
            }
        }
        Ok(false)
    }
}

#[cfg(test)]
mod touch_priority_tests {
    use super::*;

    #[test]
    fn own_order_cannot_block_a_better_external_price() {
        for side in [-1, 1] {
            let limit = OrderStyleV1::Limit { price_ticks: 92 };
            assert!(eligible_at_price(OrderStyleV1::Market, side, 92));
            assert!(eligible_at_price(limit, side, 92));
            assert!(eligible_at_price(limit, side, 92 - i64::from(side)));
            assert!(!eligible_at_price(limit, side, 92 + i64::from(side)));
        }
    }
}
