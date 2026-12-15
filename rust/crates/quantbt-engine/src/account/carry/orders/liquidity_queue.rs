//! Queue eligibility and deferred print execution; money stays in the shared
//! financial journal. Source qualification never captures a second book.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{budget_v1::OrderQuoteBudgetModeV1, execution_v1::*, liquidity_v1::*},
};

impl CarrySessionV1 {
    pub(super) fn rest_liquidity_order(
        &mut self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
    ) -> FinancialResult<()> {
        let queue = self.queue_for_order(event, order, false)?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .liquidity_queue = queue;
        Ok(())
    }

    pub(super) fn queue_at_admission(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        new_priority: bool,
    ) -> FinancialResult<QueueStateV1> {
        let projected = self.queue_for_order(event, order, new_priority)?;
        let state = self.order_execution.as_ref().expect("orders");
        let queue = &state.liquidity_queue;
        let id = order.place.order_id;
        if !projected.has_order(id) || (!new_priority && queue.has_order(id)) {
            return Ok(projected);
        }
        // A previously hidden level can first appear at the same clock as
        // this admission. Its older resting orders have no estimate yet.
        // Let the scheduled match install the missing slots in exchange
        // sequence, after the preflight above. Drop lost priority immediately
        // so a qualified print cannot reach the replaced revision.
        let waiting = state
            .indexes
            .active_priority_iter()
            .filter_map(|handle| state.orders.get(handle))
            .take_while(|other| new_priority || other.sequence < order.sequence)
            .any(|other| {
                other.place.order_id != id
                    && other.place.symbol == order.place.symbol
                    && other.place.side == order.place.side
                    && other.place.style == order.place.style
                    && !queue.has_order(other.place.order_id)
            });
        if waiting {
            let mut deferred = queue.clone();
            deferred.cancel(id, event.available_at)?;
            return Ok(deferred);
        }
        Ok(projected)
    }

    fn queue_for_order(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        new_priority: bool,
    ) -> FinancialResult<QueueStateV1> {
        let state = self.order_execution.as_ref().expect("orders");
        let mut queue = state.liquidity_queue.clone();
        if state
            .liquidity
            .as_ref()
            .is_some_and(|book| book.spec().fidelity.is_bar_model())
        {
            return Ok(queue);
        }
        let old = state
            .liquidity_queue
            .orders()?
            .into_iter()
            .find(|row| row.order_id == order.place.order_id);
        if !order.lifecycle.lifecycle().is_working() {
            queue.cancel(order.place.order_id, event.available_at)?;
            return Ok(queue);
        }
        let OrderStyleV1::Limit { price_ticks } = order.place.style else {
            return Ok(queue);
        };
        if new_priority && self.book_would_take(order, event.available_at)? {
            queue.cancel(order.place.order_id, event.available_at)?;
            return Ok(queue);
        }
        let lots = self.funded_demand_lots(
            order,
            price_ticks,
            OrderLiquidityRoleV1::Maker,
            if order.place.reduce_only {
                self.reducible_order_lots(order)?
            } else {
                i64::MAX
            },
        )?;
        if !new_priority
            && let Some(ref old) = old
            && old.price_ticks == price_ticks
            && lots > 0
            && lots <= old.remaining_lots
        {
            if lots != old.remaining_lots {
                queue.amend(
                    order.place.order_id,
                    price_ticks,
                    lots,
                    0,
                    event.available_at,
                )?;
            }
            return Ok(queue);
        }
        let book = state.liquidity.as_ref().expect("book");
        let Some(source) = book
            .symbol_view(order.place.symbol)
            .filter(|source| source.valid)
        else {
            if old.is_some() {
                queue.cancel(order.place.order_id, event.available_at)?;
            }
            return Ok(queue);
        };
        let Some(level) = book
            .snapshots_at(event.available_at)
            .into_iter()
            .find(|row| {
                row.symbol == order.place.symbol
                    && row.side == order.place.side
                    && row.price_ticks == price_ticks
                    && row.valid
            })
        else {
            if old.is_some() {
                queue.cancel(order.place.order_id, event.available_at)?;
            }
            return Ok(queue);
        };
        if lots == 0 {
            queue.cancel(order.place.order_id, event.available_at)?;
            return Ok(queue);
        }
        if new_priority || old.is_none() {
            // The accepted lifecycle decides priority. A new revision can
            // project to the same maker lots, and taker execution can detach
            // its working remainder from a previously seen queue slot.
            queue.rest_admitted_order(QueueRestV1 {
                order_id: order.place.order_id,
                symbol: order.place.symbol,
                epoch: source.epoch,
                side: order.place.side,
                price_ticks,
                lots,
                external_displayed_lots: level.displayed_lots,
                known_at: event.available_at,
            })?;
        } else {
            queue.amend(
                order.place.order_id,
                price_ticks,
                lots,
                level.displayed_lots,
                event.available_at,
            )?;
        }
        Ok(queue)
    }

    // A sibling fill can change the affordable maker lots on another
    // symbol sharing this account and quote currency. Compare committed
    // volume only. A failed preview must never move another order in FIFO.
    pub(super) fn queue_fee_volumes(&self) -> Vec<(BalanceKeyV1, i64)> {
        self.order_execution
            .as_ref()
            .expect("orders")
            .fee_rules
            .iter()
            .map(|(&key, (_, volume))| (key, volume.count()))
            .collect()
    }

    pub(super) fn refresh_fee_queues(
        &mut self,
        event: &CarryEventV1,
        mut before: Vec<(BalanceKeyV1, i64)>,
    ) -> FinancialResult<()> {
        let state = self.order_execution.as_ref().expect("orders");
        before.retain(|(key, count)| state.fee_rules[key].1.count() != *count);
        if before.is_empty() {
            return Ok(());
        }
        // Only after closing the source cursor may a larger lot estimate
        // rejoin at the back. Previously qualified prints retain their cutoff.
        for handle in state.indexes.active_priority_handles() {
            let state = self.order_execution.as_ref().expect("orders");
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            if !matches!(order.quote_budget, Some(budget) if budget.mode == OrderQuoteBudgetModeV1::FeeInclusive)
                || !matches!(order.place.style, OrderStyleV1::Limit { .. })
                || state.liquidity_arrivals.contains(&order.place.order_id)
                || !order.lifecycle.lifecycle().is_working()
            {
                continue;
            }
            let key = (
                order.place.account,
                self.order_quote_currency(self.order_binding(order)?)?,
            );
            if before.iter().any(|(scope, _)| *scope == key) {
                self.rest_liquidity_order(event, &order.clone())?;
            }
        }
        Ok(())
    }

    pub(super) fn execute_liquidity_print(
        &mut self,
        event: &CarryEventV1,
        source_event_id: u64,
    ) -> FinancialResult<()> {
        let state = self.order_execution.as_mut().expect("orders");
        let Some(print) = state.liquidity_prints.remove(&source_event_id) else {
            return Ok(());
        };
        let valid = state
            .liquidity
            .as_ref()
            .expect("book")
            .symbol_view(print.symbol())
            .is_some_and(|source| source.valid && source.epoch == print.epoch());
        if !valid {
            return Ok(());
        }
        let before = self.queue_fee_volumes();
        self.match_liquidity_print(event, &print)?;
        self.refresh_fee_queues(event, before)
    }

    fn match_liquidity_print(
        &mut self,
        event: &CarryEventV1,
        print: &QualifiedQueueTradeV1,
    ) -> FinancialResult<()> {
        let state = self.order_execution.as_mut().expect("orders");
        let mut queue = std::mem::take(&mut state.liquidity_queue);
        let result = (|| {
            let mut cursor = queue.begin_qualified_trade(
                self.order_execution
                    .as_ref()
                    .expect("orders")
                    .liquidity
                    .as_ref()
                    .expect("book"),
                print,
                event.available_at,
            )?;
            while !cursor.is_closed() {
                let plan = queue.preview_step(
                    self.order_execution
                        .as_ref()
                        .expect("orders")
                        .liquidity
                        .as_ref()
                        .expect("book"),
                    &cursor,
                )?;
                let after = plan.cursor().clone();
                let mut terminal_grant = None;
                if let Some(grant) = plan.grant().copied() {
                    let (handle, order) = self.order_snapshot(grant.order_id)?;
                    if !order.lifecycle.lifecycle().is_working() {
                        queue.cancel(grant.order_id, event.available_at)?;
                        continue;
                    }
                    let cap = self.funded_demand_lots(
                        &order,
                        grant.price_ticks,
                        OrderLiquidityRoleV1::Maker,
                        if order.place.reduce_only {
                            grant.lots.min(self.reducible_order_lots(&order)?)
                        } else {
                            grant.lots
                        },
                    )?;
                    if cap != grant.lots {
                        if cap == 0 {
                            self.terminate_order(
                                event,
                                order.place.order_id,
                                "NO_TRADABLE_REMAINDER",
                            )?;
                            queue.cancel(grant.order_id, event.available_at)?;
                        } else {
                            // Stage the smaller eligible own remainder before
                            // re-preview: never debit print volume not filled.
                            queue.amend(
                                grant.order_id,
                                grant.price_ticks,
                                cap,
                                0,
                                event.available_at,
                            )?;
                        }
                        continue;
                    }
                    let filled = self.fill_depth_order(
                        event,
                        handle,
                        order,
                        &[BookLevelV1 {
                            side: -grant.side,
                            price_ticks: grant.price_ticks,
                            lots: grant.lots,
                        }],
                        OrderLiquidityRoleV1::Maker,
                        false,
                    )?;
                    if !filled {
                        // Rejected money/risk never advances the print. Remove
                        // only this actual canceled own order, then re-preview.
                        queue.cancel(grant.order_id, event.available_at)?;
                        continue;
                    }
                    if !self
                        .order_snapshot(grant.order_id)?
                        .1
                        .lifecycle
                        .lifecycle()
                        .is_working()
                    {
                        terminal_grant = Some(grant.order_id);
                    }
                }
                queue.commit_step(
                    self.order_execution
                        .as_ref()
                        .expect("orders")
                        .liquidity
                        .as_ref()
                        .expect("book"),
                    plan,
                    || Ok(()),
                )?;
                // This visit owns the queue locally. Release any canceled
                // leaves only after consuming the volume that actually filled.
                if let Some(id) = terminal_grant {
                    queue.cancel(id, event.available_at)?;
                }
                cursor = after;
            }
            Ok(())
        })();
        self.order_execution
            .as_mut()
            .expect("orders")
            .liquidity_queue = queue;
        result
    }
}
