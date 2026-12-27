//! Native reconstruction and causal source projections over the shared order
//! owner. A received book is a source-only view, never a second execution book.
use super::{depth_definition::DepthPriceRules, metadata::*};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
    session::causal_clock::ActorV1,
};

impl CarrySessionV1 {
    pub(super) fn configure_liquidity(&mut self, spec: &LiquiditySpecV1) -> FinancialResult<()> {
        if spec.fidelity.is_modeled_path() && !self.order_callbacks {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled BAR path requires the feedback order owner",
            ));
        }
        let state = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if state.liquidity.is_some()
            || !state.commands.is_empty()
            || !state.current_liquidity.is_empty()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "liquidity configuration lifetime",
            ));
        }
        if state.risk.as_ref().is_some_and(|request| {
            request.profiles.iter().any(|profile| {
                profile.method.is_okx_options()
                    && (!profile.method.uses_okx_working_credit()
                        || !matches!(
                            spec.fidelity,
                            LiquidityFidelityV1::Synthetic
                                | LiquidityFidelityV1::ObservedL1
                                | LiquidityFidelityV1::ObservedL2
                        ))
            })
        }) {
            return Err(FinancialErrorV1::InvalidInput(
                "OKX account requires qualified working credit depth",
            ));
        }
        let book = LiquidityStateV1::new(spec.clone())?;
        state.received_liquidity = Some(LiquidityStateV1::new(spec.clone())?);
        state.liquidity = Some(book);
        Ok(())
    }

    pub(super) fn process_liquidity(
        &mut self,
        event: &CarryEventV1,
        row: &LiquidityBookEventV1,
    ) -> FinancialResult<()> {
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let binding = state
            .bindings
            .get(&row.symbol)
            .ok_or(FinancialErrorV1::InvalidInput("liquidity symbol binding"))?;
        let mut book = state
            .liquidity
            .clone()
            .ok_or(FinancialErrorV1::InvalidInput("liquidity not configured"))?;
        let generation = book.generation();
        let mut applied = book.apply_observed(row, event.economic_at, event.available_at)?;
        // An exact retransmission of depth has no second match or client
        // publication. Otherwise a retry can overtake the original receipt
        // and refresh a stale price. Bar publication owns its own lifecycle.
        // A repeated trade ID on a *new* sequence still advances the
        // source chain. Never drop its predecessor link.
        if applied == LiquidityApplyV1::Duplicate
            && book.generation() == generation
            && !book.spec().fidelity.is_bar_model()
        {
            return Ok(());
        }
        if applied == LiquidityApplyV1::Applied
            && state.depth_predates_rules(row, event.economic_at)
        {
            // Retain the source sequence, but never offer its displayed
            // quantity under a different price regime. Recovery needs
            // another explicit reset in a higher epoch.
            book.invalidate_symbol_at(row.symbol, event.available_at)?;
            applied = LiquidityApplyV1::Gap;
        }
        if applied == LiquidityApplyV1::Applied {
            DepthPriceRules::new(binding, state.price_tick_multiples[&row.symbol])
                .validate_source(row)?;
        }
        let mut queue = state.liquidity_queue.clone();
        if applied == LiquidityApplyV1::Gap {
            queue.invalidate(row.symbol, event.available_at)?;
        }
        if applied == LiquidityApplyV1::Applied
            && matches!(row.kind, LiquidityEventKindV1::Snapshot { reset: true })
        {
            // A delayed reset may restore continuity without proving any
            // executable size. Do not seed a queue from an expired estimate.
            let estimates = if book.fresh(event.economic_at, event.available_at)? {
                row.levels.as_slice()
            } else {
                &[]
            };
            // A reset may not manufacture zero ahead at a truncated/unknown
            // working price. Such orders remain invalid until supported.
            for order in queue
                .orders()?
                .into_iter()
                .filter(|order| order.symbol == row.symbol)
            {
                if !estimates
                    .iter()
                    .any(|level| level.side == order.side && level.price_ticks == order.price_ticks)
                {
                    // Drop the unsupported estimate, NOT the real order/reserve.
                    queue.cancel(order.order_id, event.available_at)?;
                }
            }
            queue.reset_symbol(row.symbol, row.epoch, estimates, event.available_at)?;
        }
        let print = if applied == LiquidityApplyV1::Applied
            && matches!(row.kind, LiquidityEventKindV1::Trade { .. })
        {
            Some(queue.qualify_trade_at(&book, row, event.economic_at, event.available_at)?)
        } else {
            None
        };
        let mut times = event_times(event);
        times.economic = times.available;
        let modeled_path = matches!(row.kind, LiquidityEventKindV1::ModeledBarPathV1 { .. });
        let apply_match = !modeled_path || applied == LiquidityApplyV1::Applied;
        let publication = if self.modeled_delayed_bar(event) {
            Some((
                self.nominal_model_receipt(event)?,
                if apply_match && self.modeled_path_suffix_bounds().is_some() {
                    // The receipt stores a set. Plan order assigns account roles.
                    let mut accounts = self.account.plan.accounts.to_vec();
                    accounts.sort_unstable();
                    accounts
                } else if apply_match {
                    self.bar_exposed_accounts(row.symbol, event.available_at)
                } else {
                    Vec::new()
                },
            ))
        } else {
            None
        };
        let feedback = if let Some((_, accounts)) = &publication {
            OrderActionV1::BarLiquidityFeedbackV2 {
                source_event_id: event.event_id,
                exposed_accounts: accounts.clone(),
            }
        } else {
            OrderActionV1::LiquidityFeedback {
                source_event_id: event.event_id,
            }
        };
        if modeled_path && let Some((until, _)) = &publication {
            times.received.0 = *until;
        }
        let mut actions = vec![(feedback, event_times(event))];
        if apply_match {
            let action = if print.is_some() {
                OrderActionV1::LiquidityPrint {
                    source_event_id: event.event_id,
                }
            } else {
                OrderActionV1::LiquidityMatch { symbol: row.symbol }
            };
            actions.push((action, times));
        }
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        if let Some((until, accounts)) = publication {
            self.bar_publication
                .hold_bar(event.available_at, until, row.symbol, &accounts);
        }
        let state = self.order_execution.as_mut().expect("orders");
        state.liquidity = Some(book);
        state.liquidity_queue = queue;
        if let Some(print) = print {
            state.liquidity_prints.insert(event.event_id, print);
        }
        Ok(())
    }

    pub(super) fn receive_liquidity(
        &mut self,
        event: &CarryEventV1,
        source_event_id: u64,
    ) -> FinancialResult<()> {
        let source = self
            .economic
            .get(&source_event_id)
            .ok_or(FinancialErrorV1::InvalidInput("liquidity source event"))?;
        let CarryActionV1::Order(OrderActionV1::Liquidity(row)) = &source.action else {
            return Err(FinancialErrorV1::InvalidInput(
                "liquidity receipt source kind",
            ));
        };
        if (source.economic_at, source.available_at, source.received_at)
            != (event.economic_at, event.available_at, event.received_at)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        let source_dispatch = self
            .clock
            .registered_dispatch_v1(source_event_id)
            .and_then(|(_, ordinal)| ordinal)
            .ok_or(FinancialErrorV1::InvalidInput(
                "undispatched liquidity source",
            ))?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .received_liquidity
            .as_mut()
            .expect("book projection")
            .receive(
                row,
                source.economic_at,
                source.available_at,
                source_dispatch,
            )
    }

    pub(super) fn book_would_take(&self, order: &NativeOrderV1, at: i64) -> FinancialResult<bool> {
        let Some(book) = self
            .order_execution
            .as_ref()
            .and_then(|state| state.liquidity.as_ref())
        else {
            return Ok(false);
        };
        Ok(book
            .levels_for(order.place.symbol, order.place.side, limit(order), at)
            .is_ok_and(|rows| !rows.is_empty()))
    }

    pub(super) fn match_liquidity(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
    ) -> FinancialResult<()> {
        if self.modeled_bar_path_enabled() {
            if self.modeled_path_suffix_bounds().is_some() {
                return self.schedule_modeled_path_suffix(event, symbol);
            }
            return self.match_modeled_bar_path(event, symbol);
        }
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let before = self.maker_backing()?;
        let holds = self.immediate_holds(symbol);
        let handles = state.indexes.active_priority_handles();
        let synthetic_stp = self.synthetic_stp_accounts().is_some();
        for handle in handles {
            let Some(order) = self
                .order_execution
                .as_ref()
                .expect("orders")
                .orders
                .get(handle)
                .cloned()
            else {
                continue;
            };
            if order.place.symbol != symbol {
                continue;
            }
            let changed = self.pooled_mandate_changed(&order, event.available_at)?;
            let state = self.order_execution.as_mut().expect("orders");
            let arrival = state.liquidity_arrivals.remove(&order.place.order_id);
            if changed {
                self.terminate_order(event, order.place.order_id, "MAINTENANCE_MANDATE_CHANGED")?;
                continue;
            }
            let bar = state
                .liquidity
                .as_ref()
                .expect("book")
                .symbol_view(symbol)
                .and_then(|source| source.bar);
            if let Some(bar) = &bar {
                if state
                    .liquidity_arrived_at
                    .get(&order.place.order_id)
                    .is_none_or(|at| *at >= bar.close_at)
                {
                    if matches!(
                        order.place.tif,
                        OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
                    ) {
                        self.terminate_order(
                            event,
                            order.place.order_id,
                            "ORDER_NOT_ELIGIBLE_BEFORE_BAR_CLOSE",
                        )?;
                    }
                    continue;
                }
            } else if matches!(order.place.style, OrderStyleV1::Limit { .. }) && !arrival {
                if !self.deferred_spot_maker(&order, &holds)? {
                    self.rest_liquidity_order(event, &order)?;
                }
                continue;
            }
            let levels = self
                .order_execution
                .as_ref()
                .expect("orders")
                .liquidity
                .as_ref()
                .expect("book")
                .levels_for(symbol, order.place.side, limit(&order), event.available_at);
            // Invalid/unknown/stale is unavailable, not infinite liquidity. A
            // resting GTC survives, while IOC/FOK cannot wait for a future book.
            let (levels, available) = match levels {
                Ok(levels) => (levels, true),
                Err(FinancialErrorV1::InvalidInput(_)) => (Vec::new(), false),
                Err(error) => return Err(error),
            };
            if synthetic_stp
                && !order.place.post_only
                && available
                && self.match_synthetic_stp(event, handle, &order, &levels)?
            {
                continue;
            }
            let immediate = matches!(
                order.place.tif,
                OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
            );
            // An arriving taker meets its own resting order whether or not
            // anyone else quotes. A limit is not checked again once it rests.
            if arrival
                && bar.is_none()
                && levels.is_empty()
                && !order.place.post_only
                && !synthetic_stp
                && self.would_self_trade(&order)?
            {
                self.terminate_order(event, order.place.order_id, "STP_CANCEL_TAKER")?;
                continue;
            }
            if order.place.post_only || levels.is_empty() {
                if immediate {
                    self.terminate_order(
                        event,
                        order.place.order_id,
                        "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY",
                    )?;
                } else {
                    self.rest_liquidity_order(event, &order)?;
                }
                continue;
            }
            if !synthetic_stp && self.would_self_trade(&order)? {
                self.terminate_order(event, order.place.order_id, "STP_CANCEL_TAKER")?;
                continue;
            }
            self.fill_depth_order(
                event,
                handle,
                order.clone(),
                &levels,
                OrderLiquidityRoleV1::Taker,
                true,
            )?;
            let (_, next) = self.order_snapshot(order.place.order_id)?;
            self.rest_liquidity_order(event, &next)?;
        }
        self.refresh_maker_queues(event, before, &holds)
    }
}

fn limit(order: &NativeOrderV1) -> Option<i64> {
    match order.place.style {
        OrderStyleV1::Market => None,
        OrderStyleV1::Limit { price_ticks } => Some(price_ticks),
    }
}
