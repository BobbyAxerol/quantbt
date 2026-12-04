use super::super::scheduling::SubmissionActor;
use super::*;
use crate::{
    orders::budget_v1::{OrderQuoteBudgetModeV1, OrderQuoteBudgetV1},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;

impl CarrySessionV1 {
    fn with_bar_state<T>(
        &mut self,
        run: impl FnOnce(&mut Self, &mut BarControllerStateV1) -> FinancialResult<T>,
    ) -> FinancialResult<T> {
        let mut state = self
            .bar_controller
            .take()
            .ok_or(FinancialErrorV1::InvalidInput(
                "bar controller not configured",
            ))?;
        let result = run(self, &mut state);
        self.bar_controller = Some(state);
        result
    }

    pub(in crate::account::carry::orders) fn bar_controller_open(
        &mut self,
        event: &CarryEventV1,
        input: &BarOpenV1,
    ) -> FinancialResult<()> {
        self.controller_work.open_attempt();
        source_clock(event, input.bar_id, false)?;
        if input.open_ticks <= 0
            || input.capacity_lots < 0
            || !matches!(input.side, -1..=1)
            || (input.side == 0
                && (input.distance_numerator != 0 || input.distance_denominator != 1))
        {
            return invalid("bar controller open price/capacity/signal");
        }
        if input.side != 0 {
            levels(
                input.open_ticks,
                input.side,
                input.distance_numerator,
                input.distance_denominator,
            )?;
        }
        self.with_bar_state(|session, state| {
            if input.policy_id != state.config.policy_id {
                return invalid("bar controller policy identity");
            }
            if let Some(previous) = &state.bar {
                if previous.input == *input {
                    session.controller_work.duplicate_open();
                    return Ok(());
                }
                if input.bar_id
                    != previous
                        .input
                        .bar_id
                        .checked_add(BAR_HOUR_NS_V1 as u64)
                        .ok_or(FinancialErrorV1::Overflow)?
                    || !previous.range_finished
                    || state.pending.is_some()
                {
                    return invalid("bar controller prior range/IOC must finish before next open");
                }
            }
            session.preflight_bar_audit(state, 5)?;
            session.bar_no_working_orders(state)?;
            state.bar = Some(OpenState {
                input: input.clone(),
                at: event.available_at,
                cause: event.event_id,
                remaining: input.capacity_lots,
                close_attempted: false,
                entry_attempted: false,
                range: None,
                range_finished: false,
            });
            session.controller_work.open_started(input.bar_id);
            session.observe_bar_mark(state, event, input.open_ticks)?;
            session.bar_audit(state, event, None, "OPEN_AVAILABLE")?;
            session.drive_bar_open(state, event)
        })
    }

    pub(in crate::account::carry::orders) fn bar_controller_range(
        &mut self,
        event: &CarryEventV1,
        input: &BarRangeV1,
    ) -> FinancialResult<()> {
        self.controller_work.range_attempt();
        source_clock(event, input.bar_id, true)?;
        if input.capacity_lots < 0
            || input.low_ticks <= 0
            || input.low_ticks > input.open_ticks.min(input.close_ticks)
            || input.high_ticks < input.open_ticks.max(input.close_ticks)
            || input.high_ticks < input.low_ticks
        {
            return invalid("bar controller range OHLC/capacity");
        }
        self.with_bar_state(|session, state| {
            let bar = state
                .bar
                .as_mut()
                .ok_or(FinancialErrorV1::InvalidInput("bar range without open"))?;
            if input.policy_id != state.config.policy_id
                || input.bar_id != bar.input.bar_id
                || input.open_ticks != bar.input.open_ticks
            {
                return invalid("bar controller range identity/open differs");
            }
            if let Some(previous) = &bar.range {
                return if previous == input {
                    session.controller_work.duplicate_range();
                    Ok(())
                } else {
                    Err(FinancialErrorV1::DuplicateConflict)
                };
            }
            if state.pending.is_some() {
                return invalid("bar controller open IOC still pending at range");
            }
            session.preflight_bar_audit(state, 2)?;
            session.bar_no_working_orders(state)?;
            session.observe_bar_mark(state, event, input.close_ticks)?;
            state.bar.as_mut().expect("bar").range = Some(input.clone());
            session.controller_work.range_started(input.bar_id);
            let position = session.bar_position(state)?;
            let selected = if position.lots == 0 {
                None
            } else {
                let level = state.levels.ok_or(FinancialErrorV1::InvalidInput(
                    "bar position lacks actual-fill protection",
                ))?;
                if position.lots.signum() != i64::from(level.side) {
                    return invalid("bar protection side differs from native position");
                }
                range_exit(level, input)
            };
            if let Some((reason, price, ambiguous)) = selected {
                state.exit_latched = true;
                if input.capacity_lots > 0 {
                    let lots = position
                        .lots
                        .checked_abs()
                        .ok_or(FinancialErrorV1::Overflow)?;
                    session.stage_bar_child(
                        state,
                        event,
                        Pending {
                            id: 0,
                            at: event.available_at,
                            price,
                            side: -position.lots.signum() as i8,
                            requested: lots,
                            capacity: input.capacity_lots,
                            reason,
                            source: event.event_id,
                            source_economic_at: event.economic_at,
                            ambiguous,
                        },
                    )?;
                    return Ok(());
                }
                session.bar_audit(
                    state,
                    event,
                    Some(Pending {
                        id: 0,
                        at: event.available_at,
                        price,
                        side: -position.lots.signum() as i8,
                        requested: lots_abs(position.lots)?,
                        capacity: 0,
                        reason,
                        source: event.event_id,
                        source_economic_at: event.economic_at,
                        ambiguous,
                    }),
                    "NO_RANGE_CAPACITY",
                )?;
            } else {
                session.bar_audit(state, event, None, "RANGE_NO_EXIT")?;
            }
            state.bar.as_mut().expect("bar").range_finished = true;
            session.controller_work.range_completed(input.bar_id);
            Ok(())
        })
    }

    fn bar_position(&self, state: &BarControllerStateV1) -> FinancialResult<FinancialPositionV1> {
        let position = self
            .account
            .state()
            .positions
            .get(&(state.config.account, state.config.instrument))
            .copied()
            .unwrap_or_default();
        if !position.average_entry.is_finite()
            || (position.lots != 0 && position.average_entry <= 0.0)
        {
            return invalid("invalid native bar position basis");
        }
        Ok(position)
    }

    fn observe_bar_mark(
        &mut self,
        state: &BarControllerStateV1,
        event: &CarryEventV1,
        ticks: i64,
    ) -> FinancialResult<()> {
        let index = state.config.instrument.0 as usize;
        let maximum_age_ns = self
            .frame
            .instrument_marks
            .get(index)
            .and_then(|p| *p)
            .ok_or(FinancialErrorV1::InvalidInput(
                "bar controller mark age policy missing",
            ))?
            .maximum_age_ns;
        let mut observation = event.clone();
        observation.action = CarryActionV1::MarkObservation {
            instrument: state.config.instrument,
            value: ticks as f64 / 100.0,
            maximum_age_ns,
        };
        let mut frame = self.frame.clone();
        let mut trace = CarryTraceV1 {
            event_id: event.event_id,
            economic_at: event.economic_at,
            available_at: event.available_at,
            account: None,
            currency: None,
            eligible_count: 0,
            amount_count: 0,
            requested_count: 0,
            disposition: CarryDispositionV1::Observation,
        };
        if !self.price_observation(&observation, &self.state, &mut frame, &mut trace)? {
            return invalid("bar controller source mark not observed");
        }
        self.frame = frame;
        self.report.observations += 1;
        Ok(())
    }

    fn bar_no_working_orders(&self, state: &BarControllerStateV1) -> FinancialResult<()> {
        let order = self.order_execution.as_ref().expect("configured orders");
        if order
            .indexes
            .active_priority_iter()
            .filter_map(|h| order.orders.get(h))
            .any(|row| row.place.symbol == state.config.symbol)
        {
            return invalid("bar controller working/cancel-pending commitments remain");
        }
        Ok(())
    }

    fn drive_bar_open(
        &mut self,
        state: &mut BarControllerStateV1,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        if state.pending.is_some() {
            return Ok(());
        }
        let position = self.bar_position(state)?;
        let bar = state.bar.as_mut().expect("open bar");
        if bar.at != event.available_at {
            return invalid("bar controller cannot retry a missed open");
        }
        if position.lots != 0
            && (state.exit_latched
                || (bar.input.side != 0 && i64::from(bar.input.side) != position.lots.signum()))
        {
            if bar.close_attempted || bar.remaining == 0 {
                return Ok(());
            }
            bar.close_attempted = true;
            let pending = Pending {
                id: 0,
                at: bar.at,
                price: bar.input.open_ticks,
                side: -position.lots.signum() as i8,
                requested: lots_abs(position.lots)?,
                capacity: bar.remaining,
                reason: if state.exit_latched {
                    BarOrderReasonV1::ResidualExit
                } else {
                    BarOrderReasonV1::ReversalExit
                },
                source: bar.cause,
                source_economic_at: i64::try_from(bar.input.bar_id)
                    .map_err(|_| FinancialErrorV1::Overflow)?,
                ambiguous: false,
            };
            return self.stage_bar_child(state, event, pending);
        }
        if position.lots != 0 || bar.input.side == 0 || bar.entry_attempted || bar.remaining == 0 {
            return Ok(());
        }
        bar.entry_attempted = true;
        let input = bar.input.clone();
        let capacity = bar.remaining;
        let source = bar.cause;
        let order = self.order_execution.as_ref().expect("orders");
        let binding = order.bindings.get(&state.config.symbol).expect("binding");
        let math = crate::orders::execution_v1::financial::fill_math(
            binding,
            OrderLiquidityRoleV1::Taker,
            input.side,
            &self.account.plan,
        )?;
        let lots = math.affordable_lots(
            OrderQuoteBudgetV1 {
                target_count: state.config.budget_count,
                spent_notional_count: 0,
                spent_quote_fee_debit_count: 0,
                mode: OrderQuoteBudgetModeV1::TradeNotional,
            },
            binding.maximum_lots,
            binding.price_quantum.amount(input.open_ticks)?,
        )?;
        if lots == 0 {
            return self.bar_audit(state, event, None, "ENTRY_BELOW_GRID");
        }
        self.stage_bar_child(
            state,
            event,
            Pending {
                id: 0,
                at: event.available_at,
                price: input.open_ticks,
                side: input.side,
                requested: lots,
                capacity,
                reason: BarOrderReasonV1::Entry,
                source,
                source_economic_at: i64::try_from(input.bar_id)
                    .map_err(|_| FinancialErrorV1::Overflow)?,
                ambiguous: false,
            },
        )
    }

    fn stage_bar_child(
        &mut self,
        state: &mut BarControllerStateV1,
        event: &CarryEventV1,
        mut pending: Pending,
    ) -> FinancialResult<()> {
        self.preflight_bar_audit(state, 2)?;
        self.bar_no_working_orders(state)?;
        if state.next_id >= state.id_limit
            || pending.at != event.available_at
            || pending.capacity <= 0
        {
            return Err(FinancialErrorV1::Capacity);
        }
        let id = state.next_id;
        pending.id = id;
        let command = OrderCommandV1 {
            command_id: id,
            kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                order_id: id,
                task_id: state.config.policy_id,
                revision_id: 1,
                account: state.config.account,
                symbol: state.config.symbol,
                side: pending.side,
                style: OrderStyleV1::Limit {
                    price_ticks: pending.price,
                },
                tif: OrderTimeInForceV1::Ioc,
                demand: OrderDemandV1::Lots(pending.requested),
                reduce_only: pending.reason != BarOrderReasonV1::Entry,
                post_only: false,
            }),
        };
        let opportunity = OrderOpportunityV1 {
            liquidity_id: id,
            symbol: state.config.symbol,
            side: pending.side,
            price_ticks: pending.price,
            lots: pending.capacity,
            role: OrderLiquidityRoleV1::Taker,
            maximum_age_ns: 0,
        };
        let times = EventTimesV1 {
            economic: TimestampNs(pending.at),
            available: TimestampNs(pending.at),
            received: TimestampNs(pending.at),
        };
        // Observation precedes command arrival at the next microstep. IOC sees
        // this finite phase-local opportunity; the normal matcher owns the fill.
        self.stage_actor_order_step(
            event.event_id,
            &[command],
            pending.at,
            SubmissionActor {
                by: ActorV1::Exchange,
                local: true,
            },
            vec![(OrderActionV1::Opportunity(opportunity), times)],
            CommandWorkOriginV1::BarController,
        )?;
        state.next_id += 1;
        state.pending = Some(pending.clone());
        self.bar_audit(state, event, Some(pending), "ORDER_STAGED")
    }

    pub(in crate::account::carry::orders) fn refresh_bar_controller(
        &mut self,
        event: &CarryEventV1,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        let Some(pending) = self.bar_controller.as_ref().and_then(|s| s.pending.clone()) else {
            return Ok(());
        };
        let relevant = match action {
            OrderActionV1::CommandArrival(command) => command.command_id == pending.id,
            OrderActionV1::Match { liquidity_id } => *liquidity_id == pending.id,
            _ => false,
        };
        if !relevant {
            return Ok(());
        }
        let (_, order) = self.order_snapshot(pending.id)?;
        if order.lifecycle.lifecycle().is_working() {
            return Ok(());
        }
        self.with_bar_state(|session, state| {
            if event.available_at != pending.at {
                return invalid("bar IOC completion left its modeled frontier");
            }
            let filled = order.actual_fill_lots;
            if filled < 0 || filled > pending.requested || filled > pending.capacity {
                return invalid("bar IOC actual quantity exceeds phase demand/capacity");
            }
            // Remove the opportunity even after rejection: no later order or
            // timestamp-equal new phase can reuse an exhausted/unused price.
            session
                .order_execution
                .as_mut()
                .expect("orders")
                .current_liquidity
                .retain(|_, row| row.opportunity.liquidity_id != pending.id);
            state.pending = None;
            let position = session.bar_position(state)?;
            if pending.reason == BarOrderReasonV1::Entry && filled > 0 {
                if position.lots != i64::from(pending.side) * filled {
                    return invalid("bar entry differs from exclusive native inventory");
                }
                let input = &state.bar.as_ref().expect("bar").input;
                state.levels = Some(
                    crate::orders::bar_controller_v1::levels_from_native_average(
                        position.average_entry,
                        pending.side,
                        input.distance_numerator,
                        input.distance_denominator,
                    )?,
                );
            }
            session.bar_audit(
                state,
                event,
                Some(pending.clone()),
                if filled == 0 {
                    "IOC_NO_FILL"
                } else {
                    "IOC_COMMITTED"
                },
            )?;
            if position.lots == 0 {
                state.levels = None;
                state.exit_latched = false;
            }
            if matches!(
                pending.reason,
                BarOrderReasonV1::Stop | BarOrderReasonV1::TakeProfit
            ) {
                state.bar.as_mut().expect("bar").range_finished = true;
                session
                    .controller_work
                    .range_completed(state.bar.as_ref().expect("bar").input.bar_id);
                return Ok(());
            }
            let bar = state.bar.as_mut().expect("bar");
            bar.remaining = bar
                .remaining
                .checked_sub(filled)
                .ok_or(FinancialErrorV1::Overflow)?;
            if pending.reason == BarOrderReasonV1::Entry {
                return Ok(());
            }
            // A partial/rejected close cannot open the opposite side. A full
            // close may consume only the remaining shared opening capacity.
            if position.lots == 0 {
                session.drive_bar_open(state, event)?;
            }
            Ok(())
        })
    }

    fn bar_audit(
        &self,
        state: &mut BarControllerStateV1,
        event: &CarryEventV1,
        pending: Option<Pending>,
        status: &'static str,
    ) -> FinancialResult<()> {
        if self.retention != FinancialRetentionV1::Audit {
            state.audit_dropped = state.audit_dropped.saturating_add(1);
            return Ok(());
        }
        self.preflight_bar_audit(state, 1)?;
        let position = self.bar_position(state)?;
        let level = state.levels;
        let filled = match pending.as_ref().filter(|p| p.id != 0) {
            Some(p) => self.order_snapshot(p.id)?.1.actual_fill_lots,
            None => 0,
        };
        state.audit.push(BarControllerAuditV1 {
            bar_id: state.bar.as_ref().expect("bar").input.bar_id,
            source_event_id: pending.as_ref().map_or(event.event_id, |p| p.source),
            source_economic_at: pending
                .as_ref()
                .map_or(event.economic_at, |p| p.source_economic_at),
            committed_at: event.available_at,
            order_id: pending.as_ref().filter(|p| p.id != 0).map(|p| p.id),
            reason: pending.as_ref().map(|p| p.reason),
            requested_lots: pending.as_ref().map_or(0, |p| p.requested),
            actual_fill_lots: filled,
            position_lots: position.lots,
            average_entry: position.average_entry,
            stop_ticks: level.map(|v| v.stop),
            take_ticks: level.map(|v| v.take),
            raw_stop_numerator: level.map(|v| v.raw_stop),
            raw_take_numerator: level.map(|v| v.raw_take),
            level_denominator: level.map(|v| v.denominator),
            ambiguous: pending.is_some_and(|p| p.ambiguous),
            status,
        });
        Ok(())
    }

    fn preflight_bar_audit(
        &self,
        state: &BarControllerStateV1,
        rows: usize,
    ) -> FinancialResult<()> {
        if self.retention == FinancialRetentionV1::Audit
            && state
                .audit
                .len()
                .checked_add(rows)
                .is_none_or(|n| n > state.audit_limit())
        {
            return Err(FinancialErrorV1::Capacity);
        }
        Ok(())
    }
}

fn lots_abs(lots: i64) -> FinancialResult<i64> {
    lots.checked_abs().ok_or(FinancialErrorV1::Overflow)
}
