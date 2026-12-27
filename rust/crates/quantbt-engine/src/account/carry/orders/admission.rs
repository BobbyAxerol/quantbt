use super::{
    emission::empty_effects,
    metadata::*,
    quantities::{business_error, price_eligible},
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;

impl CarrySessionV1 {
    pub(super) fn order_command_arrival(
        &mut self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
    ) -> FinancialResult<()> {
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let submitted = state
            .commands
            .get(&command.command_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "unsubmitted order command arrival",
            ))?
            .clone();
        if submitted.command != *command || event.economic_at < submitted.requested_at {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if state.reports.values().any(|row| {
            row.report.command_id == command.command_id
                && matches!(
                    row.report.kind,
                    OrderReportKindV1::Accepted
                        | OrderReportKindV1::Rejected
                        | OrderReportKindV1::Canceled
                        | OrderReportKindV1::Amended
                )
        }) {
            return Ok(());
        }
        let id = match command.kind {
            OrderCommandKindV1::Place(ref p) => p.order_id,
            OrderCommandKindV1::Cancel { order_id }
            | OrderCommandKindV1::Amend { order_id, .. } => order_id,
        };
        let known = self.order_snapshot(id).ok();
        if let Some(reason) = submitted.early_rejection {
            // A failed place never acquired an order. An unknown target
            // cannot acquire one retroactively during the latency window.
            let bound =
                !matches!(command.kind, OrderCommandKindV1::Place(_)) && reason != "UNKNOWN_ORDER";
            let target = known.as_ref().filter(|_| bound).map(|(_, order)| order);
            return self.emit_command_rejection(event, command, target, reason);
        }
        let (handle, old) = known.ok_or(FinancialErrorV1::InvalidInput(
            "admitted command lost order",
        ))?;
        let modeled_maintenance_order = matches!(
            &event.action,
            CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                action: ModeledBarProtectionActionV1::MaintenanceOrder { .. },
                ..
            })
        );
        // Maintenance can attempt the executable slice when the whole-close
        // cash bound cannot fit. Actual risk and fees are checked at matching.
        let maintenance_ioc = matches!(&command.kind, OrderCommandKindV1::Place(place)
            if place.reduce_only && place.tif == OrderTimeInForceV1::Ioc)
            && old.reservation_id.is_none()
            && self.maintenance_source(event, command.command_id).is_some()
            // Depth may improve the limit and charge one minimum per level.
            // The actual sweep still has to pass its atomic financial preview.
            && (state.liquidity.is_none()
                || modeled_maintenance_order
                || self.pooled_depth_maintenance(&old));
        let mut next = old.clone();
        let resolution = CommandResolutionV1 {
            command: CommandIdV1(command.command_id),
            times: event_times(event),
            economic_ordinal: Some(self.order_ordinal()?),
            decision: CommandDecisionV1::Accept,
        };
        let effect = next.lifecycle.resolve(resolution).map_err(order_error)?;
        let mut reason = match effect.outcome {
            CommandOutcomeV1::Rejected(RejectionReasonV1::TotalBelowFilled { .. }) => {
                Some("AMEND_TOTAL_BELOW_FILLED")
            }
            CommandOutcomeV1::Rejected(_) => Some("ORDER_ALREADY_TERMINAL"),
            _ => None,
        };
        if reason.is_none() {
            reason = self.maintenance_arrival_refusal(event, command)?;
        }
        if reason.is_none() {
            if let OrderCommandKindV1::Amend {
                total,
                price_ticks,
                revision_id,
                ..
            } = command.kind
            {
                next.place.demand = total;
                next.place.revision_id = revision_id;
                if let Some(ticks) = price_ticks {
                    next.place.style = OrderStyleV1::Limit { price_ticks: ticks };
                }
                if let Some(budget) = &mut next.quote_budget {
                    budget.target_count = match total {
                        OrderDemandV1::Quote { count, .. } => count,
                        _ => unreachable!(),
                    };
                }
            }
            if !matches!(command.kind, OrderCommandKindV1::Cancel { .. })
                && next.lifecycle.lifecycle().is_working()
            {
                // A retained book revision stays in the existing maker queue.
                // Only an arriving revision can take the current depth.
                let retained_maker = matches!(effect.priority, PriorityEffectV1::Retained(_))
                    && state.liquidity.is_some()
                    && !state.liquidity_arrivals.contains(&id);
                let role = if next.place.post_only || retained_maker {
                    OrderLiquidityRoleV1::Maker
                } else {
                    self.modeled_immediate_fee_role(&next, event.available_at)
                        .unwrap_or(OrderLiquidityRoleV1::Taker)
                };
                reason = self.validate_working_order(&mut next, event, role, retained_maker)?;
                if reason.is_none() {
                    let risk = match self.order_quota_base(&next) {
                        Err(error) => Err(error),
                        Ok(quota) => match self
                            .order_completion_proposal_with_role(&next, event, role)
                        {
                            Ok(mut operations) => match quota {
                                Some(base) => {
                                    self.preview_order_quota(operations, &next, base, event)
                                }
                                None if maintenance_ioc && modeled_maintenance_order => self
                                    .check_modeled_maintenance_risk(
                                        &next,
                                        &operations,
                                        event.available_at,
                                    ),
                                None => self
                                    .preview_derivative_order_credit(
                                        &old,
                                        &next,
                                        event,
                                        &mut operations,
                                    )
                                    .and_then(|_| {
                                        self.check_order_risk(
                                            &next,
                                            &operations,
                                            self.modeled_order_risk_clocks(event)?,
                                        )
                                    }),
                            },
                            Err(error)
                                if quota.is_some() || super::risk::risk_price_rejection(&error) =>
                            {
                                Err(error)
                            }
                            Err(error) => return Err(error),
                        },
                    };
                    if let Err(error) = risk
                        && !(maintenance_ioc
                            && matches!(error, FinancialErrorV1::InsufficientSpendable))
                    {
                        reason = match error {
                            FinancialErrorV1::InvalidInput(message) => Some(message),
                            error => match business_error(&error) {
                                Some(value) => Some(value),
                                None => return Err(error),
                            },
                        };
                    }
                }
            }
        }
        let mut prepared = None;
        if reason.is_none() {
            match self.prepare_admission_reservation(&old, &mut next, event) {
                Ok((packet, count, raised)) => {
                    reason = self.package_cash_budget_refusal(&next, &packet.preview)?;
                    if reason.is_none() {
                        prepared = Some((packet, count, raised));
                    }
                }
                Err(FinancialErrorV1::InsufficientSpendable) if maintenance_ioc => {
                    next.reservation_id = None;
                    let packet =
                        self.prepare_order_financial(&[], FinancialAdmissionV1::ModelProposal)?;
                    prepared = Some((packet, 0, Vec::new()));
                }
                Err(FinancialErrorV1::InvalidInput(message @ "ORDER_QUOTA_UNSUPPORTED_DEBIT")) => {
                    reason = Some(message);
                }
                Err(error) => match business_error(&error) {
                    Some(value) => reason = Some(value),
                    None => return Err(error),
                },
            }
        }
        if let Some(reason) = reason {
            // Resolve the original pending action as rejected. The accepted
            // revision and reserve remain untouched by a failed amendment.
            next = old.clone();
            next.lifecycle
                .resolve(CommandResolutionV1 {
                    decision: CommandDecisionV1::Reject(RejectionReasonV1::Admission(1)),
                    ..resolution
                })
                .map_err(order_error)?;
            let report = self.command_rejection_report(event, command, Some(&next), reason)?;
            self.preflight_order_report(event.event_id, &report)?;
            self.install_order(handle, next)?;
            return self.publish_order_report(event.event_id, report, empty_effects());
        }
        if self.defer_business_response(event, command)? {
            return Ok(());
        }
        let (packet, count, raised) = prepared.expect("preflighted order reservation");
        let new_priority = matches!(
            effect.priority,
            PriorityEffectV1::Acquired(_) | PriorityEffectV1::Lost { .. }
        );
        let next_priority = self.order_execution.as_ref().expect("orders").next_priority;
        if new_priority {
            next_priority
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        self.preflight_order_install(1 + raised.len(), count)?;
        let queue = if self
            .order_execution
            .as_ref()
            .is_some_and(|state| state.liquidity.is_some())
        {
            Some(self.queue_at_reservation(event, &next, new_priority, &packet.preview)?)
        } else {
            None
        };
        let acceptance = self.command_acceptance_report(event, command, &next)?;
        self.preflight_order_report(event.event_id, &acceptance)?;
        let effects = self.commit_order_financial(packet)?;
        self.consume_order_operations(count)?;
        if matches!(
            effect.priority,
            PriorityEffectV1::Acquired(_) | PriorityEffectV1::Lost { .. }
        ) {
            let state = self.order_execution.as_mut().expect("order owner");
            next.sequence = state.next_priority;
            state.next_priority = state
                .next_priority
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        for (peer, close) in raised {
            self.install_order(peer, close)?;
        }
        self.install_order(handle, next.clone())?;
        self.publish_order_report(event.event_id, acceptance, effects)?;
        let modeled_path = self.modeled_bar_path_enabled();
        if let Some(queue) = queue {
            let state = self.order_execution.as_mut().expect("orders");
            state.liquidity_queue = queue;
            if new_priority && next.lifecycle.lifecycle().is_working() {
                if !modeled_path {
                    state.liquidity_arrivals.insert(id);
                }
                state.liquidity_arrived_at.insert(id, event.available_at);
            }
        }
        if next.lifecycle.lifecycle().is_working()
            && !matches!(
                &event.action,
                CarryActionV1::Order(OrderActionV1::OkxLiquidationExecutionV1 { .. })
            )
        {
            let mut actions = Vec::new();
            let bound_quote = self.maintenance_quote(event, command.command_id);
            if !modeled_path
                && self
                    .order_execution
                    .as_ref()
                    .is_some_and(|state| state.liquidity.is_some())
            {
                actions.push((
                    OrderActionV1::LiquidityMatch {
                        symbol: next.place.symbol,
                    },
                    event_times(event),
                ));
            }
            if matches!(command.kind, OrderCommandKindV1::Place(_))
                && let OrderTimeInForceV1::Gtd { expires_at } = next.place.tif
            {
                actions.push((
                    OrderActionV1::Expire { order_id: id },
                    EventTimesV1 {
                        economic: TimestampNs(expires_at),
                        available: TimestampNs(expires_at),
                        received: TimestampNs(expires_at),
                    },
                ));
            }
            for row in self
                .order_execution
                .as_ref()
                .expect("order owner")
                .current_liquidity
                .values()
            {
                if bound_quote.is_none_or(|id| row.opportunity.liquidity_id == id)
                    && price_eligible(&next, &row.opportunity)
                {
                    actions.push((
                        OrderActionV1::Match {
                            liquidity_id: row.opportunity.liquidity_id,
                        },
                        event_times(event),
                    ));
                }
            }
            // The modeled maintenance visit already has its immediate match
            // queued at this cursor, including when the explicit depth is zero.
            // Other IOC/FOK with no eligible opportunity terminate at arrival.
            if !modeled_maintenance_order
                && actions.iter().all(|(action, _)| {
                    !matches!(
                        action,
                        OrderActionV1::Match { .. } | OrderActionV1::LiquidityMatch { .. }
                    )
                })
                && matches!(
                    next.place.tif,
                    OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
                )
            {
                return self.terminate_order(event, id, "NO_IMMEDIATE_LIQUIDITY");
            }
            self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        }
        Ok(())
    }

    fn validate_working_order(
        &self,
        order: &mut NativeOrderV1,
        event: &CarryEventV1,
        role: OrderLiquidityRoleV1,
        retained_maker: bool,
    ) -> FinancialResult<Option<&'static str>> {
        if !self.account.plan.accounts.contains(&order.place.account) {
            return Ok(Some("UNKNOWN_ACCOUNT"));
        }
        let binding = match self.order_binding(order) {
            Ok(value) => value,
            Err(_) => return Ok(Some("UNKNOWN_SYMBOL")),
        };
        if let Some(reason) = self.synthetic_stp_admission_rejection(order, binding.kind) {
            return Ok(Some(reason));
        }
        if self
            .order_execution
            .as_ref()
            .and_then(|state| state.liquidity.as_ref())
            .is_some_and(|book| book.market_halted(order.place.symbol))
        {
            return Ok(Some("ORDER_MARKET_HALTED"));
        }
        if let OrderInstrumentKindV1::Position { instrument } = binding.kind
            && self.account.plan.instruments[instrument.0 as usize].product
                == FinancialProductV1::Inverse
            && (!(matches!(order.place.demand, OrderDemandV1::Lots(_))
                && (matches!(
                    order.place.tif,
                    OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
                ) || (binding.lower_price_ticks != binding.upper_price_ticks
                    && order.place.tif == OrderTimeInForceV1::Gtc)))
                || !self.live_order_risk_v2()
                || !self
                    .order_execution
                    .as_ref()
                    .and_then(|owner| owner.risk.as_ref())
                    .is_some_and(|risk| {
                        risk.profiles.iter().any(|p| {
                            p.account == order.place.account && p.method.is_binance_account()
                        })
                    }))
        {
            return Ok(Some("INVERSE_REQUIRES_VENUE_FIXED_LOT_IMMEDIATE"));
        }
        if matches!(order.place.tif, OrderTimeInForceV1::Gtd {expires_at} if expires_at <= event.economic_at)
        {
            return Ok(Some("EXPIRED_ON_ARRIVAL"));
        }
        if order.place.post_only
            && (matches!(order.place.style, OrderStyleV1::Market)
                || matches!(
                    order.place.tif,
                    OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
                ))
        {
            return Ok(Some("POST_ONLY_STYLE_TIF_UNSUPPORTED"));
        }
        let multiple = self
            .order_execution
            .as_ref()
            .expect("order owner")
            .price_tick_multiples[&order.place.symbol];
        if let OrderStyleV1::Limit { price_ticks } = order.place.style {
            if price_ticks % multiple != 0 {
                return Ok(Some("PRICE_TICK_GRID"));
            }
            if binding.lower_price_ticks.is_some_and(|v| price_ticks < v)
                || binding.upper_price_ticks.is_some_and(|v| price_ticks > v)
            {
                return Ok(Some("PRICE_BAND"));
            }
        }
        let upper_bound = match (
            order.place.side,
            order.place.style,
            binding.upper_price_ticks,
        ) {
            (1, OrderStyleV1::Limit { price_ticks }, upper) => {
                upper.map_or(price_ticks, |v| v.min(price_ticks))
            }
            (_, _, Some(upper)) => upper,
            (_, OrderStyleV1::Limit { price_ticks }, None)
                if binding.maker_fees.is_empty() && binding.taker_fees.is_empty() =>
            {
                price_ticks
            }
            _ => return Ok(Some("UNBOUNDED_ORDER_PRICE")),
        };
        // A price band can end between tradable ticks. Quantity, margin and
        // fee reserves all use the highest executable price inside the band.
        order.reserve_price_ticks = if self.mode == FinancialAdmissionV1::ModelProposal {
            upper_bound - upper_bound % multiple
        } else {
            upper_bound
        };
        if order.reserve_price_ticks <= 0
            || binding
                .lower_price_ticks
                .is_some_and(|lower| order.reserve_price_ticks < lower)
        {
            return Ok(Some("NO_TRADABLE_PRICE_IN_BAND"));
        }
        let lots =
            self.demand_lots(order, order.reserve_price_ticks, role, binding.maximum_lots)?;
        if lots < binding.minimum_lots {
            return Ok(Some("QUANTITY_MINIMUM"));
        }
        if matches!(order.place.demand, OrderDemandV1::Lots(total) if total > binding.maximum_lots)
        {
            return Ok(Some("QUANTITY_MAXIMUM"));
        }
        let math = crate::orders::execution_v1::financial::fill_math(
            binding,
            role,
            order.place.side,
            &self.account.plan,
        )?;
        // Admission precedes matching, including for FOK. The fee/risk
        // ceiling is not the submitted SELL limit. Market orders retain
        // their bounded reference, and amendments check remaining lots.
        let minimum_ticks = match order.place.style {
            OrderStyleV1::Limit { price_ticks } if binding.minimum_quote_notional_count > 0 => {
                price_ticks
            }
            _ => order.reserve_price_ticks,
        };
        if math
            .amounts(lots, binding.price_quantum.amount(minimum_ticks)?)?
            .notional_count
            < binding.minimum_quote_notional_count
        {
            return Ok(Some("NOTIONAL_MINIMUM"));
        }
        if order.place.reduce_only {
            let cap = self.reducible_order_lots(order)?;
            if cap == 0 {
                // Its own lots are gone for good. A later position of another
                // owner cannot make the same order acceptable.
                if self.protection_right(order) == Some(0) {
                    return Ok(Some("PROTECTED_LOTS_CLOSED"));
                }
                return Ok(Some("REDUCE_ONLY_NO_INVENTORY"));
            }
            if self.mode == FinancialAdmissionV1::ModelProposal
                && matches!(binding.kind, OrderInstrumentKindV1::Spot { .. })
                && self.funded_demand_lots(order, order.reserve_price_ticks, role, cap)? == 0
            {
                return Ok(Some("INSUFFICIENT_NATIVE_CURRENCY"));
            }
        }
        // Shrinking a resting maker leaves it in place. A newer quote
        // alone cannot turn that revision into an arriving taker.
        if order.place.post_only
            && !retained_maker
            && (self.book_would_take(order, event.available_at)?
                || self.synthetic_stp_crosses_maker(order)
                || self
                    .order_execution
                    .as_ref()
                    .expect("order owner")
                    .current_liquidity
                    .values()
                    .any(|row| {
                        row.opportunity.role == OrderLiquidityRoleV1::Taker
                            && row.remaining_lots > 0
                            && row.is_fresh_at(event.available_at)
                            && price_eligible(order, &row.opportunity)
                    }))
        {
            return Ok(Some("POST_ONLY_WOULD_TAKE"));
        }
        Ok(None)
    }

    pub(in crate::account::carry) fn validate_modeled_price_grid_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        if self.mode == FinancialAdmissionV1::ModelProposal
            && let Some(state) = &self.order_execution
            && state.orders.iter().any(|(_, order)| {
                order.lifecycle.lifecycle().is_working()
                    && state
                        .price_tick_multiples
                        .get(&order.place.symbol)
                        .is_none_or(|&multiple| {
                            multiple <= 0
                                || order.reserve_price_ticks <= 0
                                || order.reserve_price_ticks % multiple != 0
                        })
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled working order has an off-grid reservation price",
            ));
        }
        Ok(())
    }

    #[cfg(test)]
    pub(super) fn order_completion_proposal(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
    ) -> FinancialResult<Vec<FinancialOperationV1>> {
        let role = if order.place.post_only {
            OrderLiquidityRoleV1::Maker
        } else {
            OrderLiquidityRoleV1::Taker
        };
        self.order_completion_proposal_with_role(order, event, role)
    }

    fn order_completion_proposal_with_role(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        role: OrderLiquidityRoleV1,
    ) -> FinancialResult<Vec<FinancialOperationV1>> {
        let mut operations = Vec::new();
        if let Some(id) = order.reservation_id {
            operations.push(self.order_operation(
                0,
                event,
                FinancialOperationKindV1::Release { id },
            )?);
        }
        let binding = self.effective_order_binding(order)?;
        let cap = if order.place.reduce_only {
            self.reducible_order_lots(order)?
        } else {
            binding.maximum_lots
        };
        // A modeled reduction spends the fee from the same settled units
        // as the principal. Keep the requested leaves intact for FOK and
        // recheck each actual fill (including split minimums) at matching.
        let lots = if self.mode == FinancialAdmissionV1::ModelProposal {
            self.funded_demand_lots(order, order.reserve_price_ticks, role, cap)?
        } else {
            self.demand_lots(order, order.reserve_price_ticks, role, cap)?
        };
        let witness = self.order_risk_completion_witness(order, &binding, role, lots)?;
        let mut operation = witness.preview_operation(
            &binding,
            role,
            &self.account.plan,
            order.place.account,
            lots.checked_mul(i64::from(order.place.side))
                .ok_or(FinancialErrorV1::Overflow)?,
            self.order_execution
                .as_ref()
                .expect("order owner")
                .next_operation
                .checked_add(operations.len() as u64)
                .ok_or(FinancialErrorV1::Overflow)?,
            event.economic_at,
        )?;
        self.bind_order_position_fill(order, &mut operation)?;
        operation.available_at = event.available_at;
        operation.causation_id = Some(event.event_id);
        operation.correlation_id = order.place.order_id;
        operations.push(operation);
        Ok(operations)
    }
}
