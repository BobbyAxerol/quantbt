//! Queue eligibility and deferred print execution; money stays in the shared
//! financial journal. Source qualification never captures a second book.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{budget_v1::OrderQuoteBudgetModeV1, execution_v1::*, liquidity_v1::*},
};

use quantbt_domain::ids::{CurrencyId, OrderHandle};
use std::collections::{BTreeMap, BTreeSet};

// Ephemeral inputs for the duration of a single depth visit. No new
// checkpoint state: the journal and the order's reservation own capacity.
pub(super) struct MakerBacking {
    handle: OrderHandle,
    base_capacity: Option<i128>,
    filled_lots: i64,
    volume: Option<i64>,
}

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

    // A hold can change on another symbol without scheduling a depth walk
    // here. Project the net release/re-reserve, never the intermediate funds.
    // Return one staged queue so failed admission cannot move a peer in FIFO.
    pub(super) fn queue_at_reservation(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        new_priority: bool,
        preview: &FinancialPreviewV1,
    ) -> FinancialResult<QueueStateV1> {
        let mut queue = self.queue_at_admission(event, order, new_priority)?;
        let state = self.order_execution.as_ref().expect("orders");
        // Immediate orders settle through the sweep. Their transient holds
        // must not move standing orders when e.g. a FOK fails.
        if matches!(
            order.place.tif,
            OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
        ) || state
            .liquidity
            .as_ref()
            .is_none_or(|book| book.spec().fidelity.is_bar_model())
        {
            return Ok(queue);
        }
        let effects = preview.effects(&self.account)?;
        if effects.balances.is_empty() {
            return Ok(queue);
        }
        for handle in state.indexes.active_priority_iter() {
            let Some(peer) = state.orders.get(handle) else {
                continue;
            };
            let OrderStyleV1::Limit { price_ticks } = peer.place.style else {
                continue;
            };
            if peer.place.order_id == order.place.order_id
                || peer.place.account != order.place.account
                || !peer.place.reduce_only
                || peer.place.side != -1
                || state.liquidity_arrivals.contains(&peer.place.order_id)
                || !peer.lifecycle.lifecycle().is_working()
            {
                continue;
            }
            let Some(before) = self.queue_spot_capacity(peer, None)? else {
                continue;
            };
            if !effects
                .balances
                .iter()
                .any(|row| row.key == (peer.place.account, before.0))
            {
                continue;
            }
            let Some(after) = self.queue_spot_capacity(peer, Some((preview, &effects)))? else {
                continue;
            };
            if before == after {
                continue;
            }
            let role = OrderLiquidityRoleV1::Maker;
            let desired = self.demand_lots(peer, price_ticks, role, i64::MAX)?;
            let lots = self.funded_spot_demand(peer, price_ticks, role, desired, after)?;
            queue =
                self.queue_at_lots(event.available_at, peer, false, queue, price_ticks, lots)?;
        }
        Ok(queue)
    }

    fn queue_at_admission(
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

    // Project each intervening rule change before qualifying the next
    // print. A drop then recovery can change FIFO even at the same final fee.
    // This affects queue estimates alone, never reservations or client clocks.
    pub(in crate::account::carry) fn refresh_scheduled_makers(
        &mut self,
        after: i64,
        through: i64,
    ) -> FinancialResult<()> {
        let Some(state) = self.order_execution.as_ref() else {
            return Ok(());
        };
        if state.fee_rules.is_empty()
            || state
                .liquidity
                .as_ref()
                .is_none_or(|book| book.spec().fidelity.is_bar_model())
        {
            return Ok(());
        }
        let mut boundaries = BTreeMap::<i64, BTreeSet<_>>::new();
        for (scope, (rules, _)) in &state.fee_rules {
            for at in rules.schedule_changes(after, through) {
                boundaries.entry(at).or_default().insert(*scope);
            }
        }
        if boundaries.is_empty() {
            return Ok(());
        }
        let mut queue = state.liquidity_queue.clone();
        for (at, scopes) in boundaries {
            for handle in state.indexes.active_priority_iter() {
                let Some(order) = state.orders.get(handle) else {
                    continue;
                };
                let OrderStyleV1::Limit { price_ticks } = order.place.style else {
                    continue;
                };
                if !order.lifecycle.lifecycle().is_working()
                    || state.liquidity_arrivals.contains(&order.place.order_id)
                    || !(matches!(order.quote_budget, Some(b) if b.mode == OrderQuoteBudgetModeV1::FeeInclusive)
                        || order.place.reduce_only && order.place.side == -1)
                {
                    continue;
                }
                let mut binding = self.order_binding(order)?.clone();
                let scope = (order.place.account, self.order_quote_currency(&binding)?);
                if !scopes.contains(&scope) {
                    continue;
                }
                let (rules, volume) = &state.fee_rules[&scope];
                let role = OrderLiquidityRoleV1::Maker;
                let frontier = crate::orders::execution_v1::effective_rules::RuleFrontierV1 {
                    effective_at: at,
                    available_at: at,
                };
                binding.maker_fees = rules
                    .select(frontier, volume, role, &binding, &self.account.plan)?
                    .rules
                    .to_vec();
                let lots = self.maker_lots_at(order, price_ticks, &binding)?;
                queue = self.queue_at_lots(at, order, false, queue, price_ticks, lots)?;
            }
        }
        self.order_execution
            .as_mut()
            .expect("orders")
            .liquidity_queue = queue;
        Ok(())
    }

    fn maker_lots_at(
        &self,
        order: &NativeOrderV1,
        price_ticks: i64,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<i64> {
        let role = OrderLiquidityRoleV1::Maker;
        if let Some(capacity) = self.queue_spot_capacity(order, None)? {
            let desired =
                self.demand_lots_with_binding(order, binding, price_ticks, role, i64::MAX)?;
            self.funded_spot_demand_at(order, binding, price_ticks, role, desired, capacity)
        } else {
            let limit = if order.place.reduce_only {
                self.reducible_order_lots(order)?
            } else {
                i64::MAX
            };
            self.demand_lots_with_binding(order, binding, price_ticks, role, limit)
        }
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
        let lots = self.maker_lots_at(order, price_ticks, &self.effective_order_binding(order)?)?;
        self.queue_at_lots(
            event.available_at,
            order,
            new_priority,
            queue,
            price_ticks,
            lots,
        )
    }

    pub(super) fn queue_at_lots(
        &self,
        available_at: i64,
        order: &NativeOrderV1,
        new_priority: bool,
        mut queue: QueueStateV1,
        price_ticks: i64,
        lots: i64,
    ) -> FinancialResult<QueueStateV1> {
        let state = self.order_execution.as_ref().expect("orders");
        let old = queue
            .orders()?
            .into_iter()
            .find(|row| row.order_id == order.place.order_id);
        if !new_priority
            && let Some(ref old) = old
            && old.price_ticks == price_ticks
            && lots > 0
            && lots <= old.remaining_lots
        {
            if lots != old.remaining_lots {
                queue.amend(order.place.order_id, price_ticks, lots, 0, available_at)?;
            }
            return Ok(queue);
        }
        let book = state.liquidity.as_ref().expect("book");
        let Some(source) = book
            .symbol_view(order.place.symbol)
            .filter(|source| source.valid)
        else {
            if old.is_some() {
                queue.cancel(order.place.order_id, available_at)?;
            }
            return Ok(queue);
        };
        let Some(level) = book.snapshots_at(available_at).into_iter().find(|row| {
            row.symbol == order.place.symbol
                && row.side == order.place.side
                && row.price_ticks == price_ticks
                && row.valid
        }) else {
            if old.is_some() {
                queue.cancel(order.place.order_id, available_at)?;
            }
            return Ok(queue);
        };
        if lots == 0 {
            queue.cancel(order.place.order_id, available_at)?;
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
                known_at: available_at,
            })?;
        } else {
            queue.amend(
                order.place.order_id,
                price_ticks,
                lots,
                level.displayed_lots,
                available_at,
            )?;
        }
        Ok(queue)
    }

    fn maker_volume(&self, order: &NativeOrderV1) -> FinancialResult<Option<i64>> {
        let state = self.order_execution.as_ref().expect("orders");
        if state.fee_rules.is_empty() {
            return Ok(None);
        }
        let quote = self.order_quote_currency(self.order_binding(order)?)?;
        Ok(state
            .fee_rules
            .get(&(order.place.account, quote))
            .map(|(_, volume)| volume.count()))
    }

    pub(super) fn maker_backing(&self) -> FinancialResult<Vec<MakerBacking>> {
        let state = self.order_execution.as_ref().expect("orders");
        let mut before = Vec::new();
        for handle in state.indexes.active_priority_iter() {
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            let inclusive = matches!(order.quote_budget, Some(budget) if budget.mode == OrderQuoteBudgetModeV1::FeeInclusive);
            if !(inclusive || order.place.reduce_only && order.place.side == -1)
                || !matches!(order.place.style, OrderStyleV1::Limit { .. })
                || !order.lifecycle.lifecycle().is_working()
            {
                continue;
            }
            let base_capacity = self
                .spot_order_reduction_capacity(order, None)?
                .map(|(_, count)| count);
            // Per-fill rounding can reduce the next affordable bid even
            // with a fixed fee rate and unchanged wallet capacity.
            if base_capacity.is_some()
                || inclusive && (order.place.side == 1 || !state.fee_rules.is_empty())
            {
                before.push(MakerBacking {
                    handle,
                    base_capacity,
                    filled_lots: order.actual_fill_lots,
                    volume: self.maker_volume(order)?,
                });
            }
        }
        Ok(before)
    }

    // One clock may have several pending symbol sweeps against one wallet.
    // Visit arrivals only. A completed IOC no longer contributes, even if
    // its cancel receipt is still in flight.
    fn immediate_reservations(&self) -> impl Iterator<Item = (u32, &FinancialReservationV1)> {
        let state = self.order_execution.as_ref().expect("orders");
        state.liquidity_arrivals.iter().filter_map(|id| {
            let handle = state.aliases.resolve(i64::try_from(*id).ok()?)?;
            let order = state.orders.get(handle)?;
            if !matches!(
                order.place.tif,
                OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
            ) || !order.lifecycle.lifecycle().is_working()
            {
                return None;
            }
            let hold = self
                .account
                .state()
                .reservations
                .get(&order.reservation_id?)?;
            Some((order.place.symbol, hold))
        })
    }

    // Only for estimating FIFO size. A temporary lock is not a shrink
    // followed by a new increase. Never use this estimate to grant a print,
    // admit a command or spend inventory. Those use the actual reservations.
    pub(super) fn queue_spot_capacity(
        &self,
        order: &NativeOrderV1,
        projection: Option<(&FinancialPreviewV1, &FinancialEffectsV1)>,
    ) -> FinancialResult<Option<(CurrencyId, i128)>> {
        let capacity = self.spot_order_reduction_capacity(order, projection)?;
        let Some((base, _)) = capacity else {
            return Ok(None);
        };
        if order.place.side != -1 {
            return Ok(capacity);
        }
        let key = (order.place.account, base);
        let pending: i128 = self
            .immediate_reservations()
            .filter(|(_, hold)| hold.account == key.0 && Some(hold.id) != order.reservation_id)
            .flat_map(|(_, hold)| &hold.remaining)
            .filter(|amount| amount.currency == base)
            .map(|amount| i128::from(amount.count))
            .sum();
        if pending == 0 {
            return Ok(capacity);
        }
        // Exclude temporary claims before flooring at zero. Adding them
        // back to a clipped grant can manufacture a queue slot behind debt.
        self.spot_capacity_excluding_transient(order, projection, pending)
    }

    // A price-time estimate can outlive a momentarily exhausted grant.
    // Compare capacities after the owned-inventory cap, not nominal holds.
    pub(super) fn temporarily_limited_maker(&self, order: &NativeOrderV1) -> FinancialResult<bool> {
        if !order.place.reduce_only
            || order.place.side != -1
            || self
                .order_execution
                .as_ref()
                .expect("orders")
                .liquidity_arrivals
                .is_empty()
        {
            return Ok(false);
        }
        let Some((_, now)) = self.spot_order_reduction_capacity(order, None)? else {
            return Ok(false);
        };
        Ok(self
            .queue_spot_capacity(order, None)?
            .is_some_and(|(_, backed)| backed > now))
    }

    pub(super) fn immediate_holds(&self, symbol: u32) -> BTreeSet<BalanceKeyV1> {
        self.immediate_reservations()
            .filter(|(s, _)| *s == symbol)
            .flat_map(|(_, hold)| {
                hold.remaining
                    .iter()
                    .map(|row| (hold.account, row.currency))
            })
            .collect()
    }

    pub(super) fn deferred_spot_maker(
        &self,
        order: &NativeOrderV1,
        holds: &BTreeSet<BalanceKeyV1>,
    ) -> FinancialResult<bool> {
        Ok(!holds.is_empty()
            && order.place.reduce_only
            && order.place.side == -1
            && matches!(self.order_binding(order)?.kind, OrderInstrumentKindV1::Spot { base, .. }
                if holds.contains(&(order.place.account, base))))
    }

    pub(super) fn refresh_maker_queues(
        &mut self,
        event: &CarryEventV1,
        before: Vec<MakerBacking>,
        holds: &BTreeSet<BalanceKeyV1>,
    ) -> FinancialResult<()> {
        // Compare committed capacity, including this order's own hold. A
        // failed preview or a mere transfer to reserve cannot move a peer.
        // Growth joins the tail only after the current cursor has closed.
        for input in &before {
            let state = self.order_execution.as_ref().expect("orders");
            let Some(order) = state.orders.get(input.handle) else {
                continue;
            };
            if state.liquidity_arrivals.contains(&order.place.order_id)
                || !order.lifecycle.lifecycle().is_working()
            {
                continue;
            }
            let deferred = self.deferred_spot_maker(order, holds)?;
            // A tier change can strand even a wholly unfilled reservation.
            // Include outstanding immediate holds until their own sweep
            // settles. Release dead reservations before refreshing peers.
            if input.base_capacity.is_some()
                && (deferred && order.actual_fill_lots > 0
                    || self.maker_volume(order)? != input.volume)
                && state.liquidity_queue.has_order(order.place.order_id)
                && let Some(capacity) = self.queue_spot_capacity(order, None)?
                && self.spot_maker_exhausted(order, capacity, None)?
            {
                let id = order.place.order_id;
                let reason = if order.actual_fill_lots > 0 {
                    "REDUCE_ONLY_REMAINDER_CANCELED"
                } else {
                    "NO_TRADABLE_REMAINDER"
                };
                self.terminate_order(event, id, reason)?;
                self.order_execution
                    .as_mut()
                    .expect("orders")
                    .liquidity_queue
                    .cancel(id, event.available_at)?;
            }
        }
        for input in before {
            let state = self.order_execution.as_ref().expect("orders");
            let Some(order) = state.orders.get(input.handle) else {
                continue;
            };
            if state.liquidity_arrivals.contains(&order.place.order_id)
                || !order.lifecycle.lifecycle().is_working()
            {
                continue;
            }
            let deferred = self.deferred_spot_maker(order, holds)?;
            // Even a net-zero posting consumed a slot in this cursor.
            if deferred
                || order.actual_fill_lots != input.filled_lots
                || self.maker_volume(order)? != input.volume
                || self
                    .spot_order_reduction_capacity(order, None)?
                    .map(|(_, count)| count)
                    != input.base_capacity
            {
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
        let before = self.maker_backing()?;
        self.match_liquidity_print(event, &print)?;
        self.refresh_maker_queues(event, before, &BTreeSet::new())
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
            let mut limits = BTreeMap::new();
            while !cursor.is_closed() {
                let plan = queue.preview_funded_step(
                    self.order_execution
                        .as_ref()
                        .expect("orders")
                        .liquidity
                        .as_ref()
                        .expect("book"),
                    &cursor,
                    &limits,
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
                        if self.temporarily_limited_maker(&order)? {
                            // Re-preview from the unchanged print. Pass only
                            // genuinely unused volume to the next maker.
                            limits.insert(grant.order_id, cap);
                        } else if cap == 0 {
                            // A checkpoint from before the queue refresh can
                            // still have a slot for fee-inclusive quote dust.
                            // Drop only that slot and retry the same print.
                            let quote_dust = order.place.side == 1
                                && !order.place.reduce_only
                                && matches!(order.quote_budget, Some(budget) if budget.mode == OrderQuoteBudgetModeV1::FeeInclusive)
                                && self.demand_lots(
                                    &order,
                                    grant.price_ticks,
                                    OrderLiquidityRoleV1::Maker,
                                    i64::MAX,
                                )? == 0;
                            if !quote_dust {
                                self.terminate_order(
                                    event,
                                    order.place.order_id,
                                    "NO_TRADABLE_REMAINDER",
                                )?;
                            }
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
                    if let Some(limit) = limits.get_mut(&grant.order_id) {
                        *limit = 0;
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
