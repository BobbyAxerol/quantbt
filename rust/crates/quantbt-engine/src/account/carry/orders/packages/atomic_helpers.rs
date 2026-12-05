use super::*;
use crate::account::risk::{RiskRequestV1, RiskSnapshotV1, assess_risk_v1};
use crate::orders::execution_v1::effective_rules::RuleFrontierV1;
use crate::orders::liquidity_v1::LiquidityFidelityV1;
use quantbt_domain::ids::OrderHandle;

pub(super) fn fault(state: &PackageStateV1, stage: u8) -> FinancialResult<()> {
    if state.fault_stage == Some(stage) {
        return Err(FinancialErrorV1::InjectedPrecommit);
    }
    Ok(())
}

pub(super) fn failure_reason(error: &FinancialErrorV1) -> &'static str {
    match error {
        FinancialErrorV1::InvalidInput(reason) => reason,
        FinancialErrorV1::InsufficientSpendable => "ATOMIC_INSUFFICIENT_SPENDABLE",
        FinancialErrorV1::BorrowCapacity => "ATOMIC_BORROW_CAPACITY",
        FinancialErrorV1::Overflow => "ATOMIC_OVERFLOW",
        FinancialErrorV1::Capacity => "ATOMIC_CAPACITY",
        FinancialErrorV1::InjectedPrecommit => "ATOMIC_INJECTED_PRECOMMIT",
        FinancialErrorV1::DuplicateConflict => "ATOMIC_DUPLICATE_CONFLICT",
        FinancialErrorV1::InvalidReservation => "ATOMIC_INVALID_RESERVATION",
        _ => "ATOMIC_UNSUPPORTED_OR_UNAVAILABLE",
    }
}

pub(super) fn quote_eligible(state: &PackageStateV1, quote: &PackageQuoteV1, at: i64) -> bool {
    quote.package_id == state.spec.package_id
        && quote.account == state.spec.account
        && quote.profile_revision == state.spec.profile_revision
        && quote.firm
        && !quote.revoked
        && at < quote.valid_until
        && state.spec.net_currency == Some(quote.net_currency)
        && state.spec.fees_included == quote.fees_included
}

impl CarrySessionV1 {
    pub(in crate::account::carry::orders::packages) fn atomic_orders(
        &self,
    ) -> FinancialResult<&OrderExecutionStateV1> {
        self.order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))
    }

    pub(super) fn atomic_contract(
        &self,
        state: &PackageStateV1,
        units: i64,
        fee_frontier: Option<RuleFrontierV1>,
    ) -> FinancialResult<Option<CurrencyId>> {
        if !state.spec.policy.uses_atomic_execution()
            || units <= 0
            || state.matched_units < 0
            || units
                > state
                    .parent_control
                    .as_ref()
                    .map_or(state.spec.target_units, |p| p.accepted_target_units)
            || state.spec.hedge.is_some()
            || state.spec.sweep_currency.is_some()
        {
            return invalid("ATOMIC_UNSUPPORTED_SCOPE_OR_UNITS");
        }
        let orders = self.atomic_orders()?;
        let net_output = state.spec.policy == PackagePolicyV1::SimAccountAtomicNetOutput;
        let multi_currency =
            net_output || state.spec.policy == PackagePolicyV1::SimAccountAtomicMultiCurrency;
        if multi_currency
            && (state.spec.nodes.len() != 3
                || state.spec.net_limit_count.is_some()
                || state.spec.net_currency.is_some()
                || state.spec.fees_included
                || state.parent_control.is_some()
                || !matches!(
                    state.spec.recovery_policy,
                    PackageRecoveryV1::Abandon | PackageRecoveryV1::Retry
                ))
        {
            return invalid("ATOMIC_MULTICURRENCY_SCOPE");
        }
        let mut currency = state.spec.net_currency;
        let mut symbols = BTreeSet::new();
        let mut spent_assets = BTreeSet::new();
        let mut received_assets = BTreeSet::new();
        let mut previous_output = None;
        for node in &state.spec.nodes {
            let PackageLegActionV1::Trade(command) = &node.action else {
                return invalid("ATOMIC_FINANCIAL_LEG_UNSUPPORTED");
            };
            let OrderCommandKindV1::Place(place) = &command.kind else {
                return invalid("ATOMIC_REQUIRES_PLACE_TEMPLATE");
            };
            let OrderDemandV1::Lots(ratio) = place.demand else {
                return invalid("ATOMIC_REQUIRES_FIXED_LOTS");
            };
            if place.account != state.spec.account
                || ratio <= 0
                || node.recovery
                || !net_output && (node.resource.is_some() || !node.after.is_empty())
                || place.post_only
                || !symbols.insert(place.symbol)
            {
                return invalid("ATOMIC_DEPENDENCY_POST_ONLY_OR_REPEATED_SYMBOL_UNSUPPORTED");
            }
            ratio.checked_mul(units).ok_or(FinancialErrorV1::Overflow)?;
            let binding = orders
                .bindings
                .get(&place.symbol)
                .ok_or(FinancialErrorV1::UnknownInstrument)?;
            if multi_currency {
                let quote_currency = self.order_quote_currency(binding)?;
                if let Some(frontier) = fee_frontier
                    && orders
                        .fee_rules
                        .get(&(state.spec.account, quote_currency))
                        .is_some_and(|(rules, _)| rules.fees_vary_by_volume(frontier))
                {
                    // A tier change after an earlier fill can increase a later child's debit
                    // beyond the amount reserved from the starting wallet.
                    return invalid("ATOMIC_MULTICURRENCY_VOLUME_FEES_UNSUPPORTED");
                }
                let (spent, received) = match (binding.kind, place.side) {
                    (OrderInstrumentKindV1::Spot { base, quote }, -1) => (base, quote),
                    (OrderInstrumentKindV1::Spot { base, quote }, 1) => (quote, base),
                    _ => return invalid("ATOMIC_MULTICURRENCY_SPOT_CYCLE_REQUIRED"),
                };
                if place.reduce_only
                    || !spent_assets.insert(spent)
                    || !received_assets.insert(received)
                {
                    return invalid("ATOMIC_MULTICURRENCY_SPOT_CYCLE_REQUIRED");
                }
                if net_output {
                    if let Some(resource) = &node.resource
                        && (resource.currency != spent || previous_output != Some(spent))
                    {
                        return invalid("ATOMIC_MULTICURRENCY_SPOT_CYCLE_REQUIRED");
                    }
                    if let Some(frontier) = fee_frontier {
                        let selected = self.package_trade_binding(place, frontier.available_at)?;
                        if selected
                            .maker_fees
                            .iter()
                            .chain(&selected.taker_fees)
                            .any(|fee| {
                                fee.currency != u32::from(spent.0)
                                    && fee.currency != u32::from(received.0)
                            })
                        {
                            return invalid("ATOMIC_NET_OUTPUT_FEES");
                        }
                    }
                    previous_output = Some(received);
                }
            } else {
                let settlement = self.order_quote_currency(binding)?;
                if currency.is_some_and(|known| known != settlement) {
                    return invalid("ATOMIC_CROSS_SETTLEMENT_FX_UNSUPPORTED");
                }
                currency = Some(settlement);
            }
        }
        if multi_currency {
            if spent_assets != received_assets {
                return invalid("ATOMIC_MULTICURRENCY_SPOT_CYCLE_REQUIRED");
            }
            Ok(None)
        } else {
            currency
                .map(Some)
                .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_EMPTY_PACKAGE"))
        }
    }

    pub(super) fn atomic_commands(
        &self,
        state: &PackageStateV1,
        units: i64,
    ) -> FinancialResult<Vec<OrderCommandV1>> {
        state
            .spec
            .nodes
            .iter()
            .map(|node| {
                let PackageLegActionV1::Trade(template) = &node.action else {
                    unreachable!()
                };
                let mut command = template.clone();
                let offset = state.nodes[&node.node_id]
                    .attempts
                    .checked_sub(1)
                    .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_UNPLANNED_ATTEMPT"))?
                    as u64;
                command.command_id = command
                    .command_id
                    .checked_add(offset)
                    .ok_or(FinancialErrorV1::Overflow)?;
                let OrderCommandKindV1::Place(place) = &mut command.kind else {
                    unreachable!()
                };
                place.order_id = place
                    .order_id
                    .checked_add(offset)
                    .ok_or(FinancialErrorV1::Overflow)?;
                let OrderDemandV1::Lots(ratio) = place.demand else {
                    unreachable!()
                };
                place.demand = OrderDemandV1::Lots(
                    ratio.checked_mul(units).ok_or(FinancialErrorV1::Overflow)?,
                );
                // FOK is for this matched portion, not an inference that the full
                // parent must be matched. quote.parent_fok owns that distinction.
                place.tif = OrderTimeInForceV1::Fok;
                Ok(command)
            })
            .collect()
    }

    pub(super) fn atomic_fill_child(
        &mut self,
        event: &CarryEventV1,
        handle: OrderHandle,
        order: NativeOrderV1,
        private_quote: bool,
    ) -> FinancialResult<()> {
        if self.would_self_trade(&order)? {
            return invalid("ATOMIC_STP_CANCEL_TAKER");
        }
        if !private_quote && let Some(book) = self.atomic_orders()?.liquidity.as_ref() {
            if book.spec().fidelity == LiquidityFidelityV1::BarConditional {
                return invalid("ATOMIC_BAR_CONDITIONAL_UNSUPPORTED");
            }
            let limit = match order.place.style {
                OrderStyleV1::Market => None,
                OrderStyleV1::Limit { price_ticks } => Some(price_ticks),
            };
            let levels = book.levels_for(
                order.place.symbol,
                order.place.side,
                limit,
                event.available_at,
            )?;
            if !self.fill_depth_order(
                event,
                handle,
                order,
                &levels,
                OrderLiquidityRoleV1::Taker,
                true,
            )? {
                return invalid("ATOMIC_DEPTH_FILL_REJECTED");
            }
            return Ok(());
        }
        let source = self
            .atomic_orders()?
            .current_liquidity
            .get(&(order.place.symbol, order.place.side))
            .ok_or(FinancialErrorV1::InvalidInput(
                "ATOMIC_NO_IMMEDIATE_LIQUIDITY",
            ))?
            .clone();
        if !source.is_fresh_at(event.available_at)
            || !crate::account::carry::orders::quantities::price_eligible(
                &order,
                &source.opportunity,
            )
        {
            return invalid("ATOMIC_STALE_OR_INELIGIBLE_LIQUIDITY");
        }
        let OrderDemandV1::Lots(expected) = order.place.demand else {
            unreachable!()
        };
        let reducible = if order.place.reduce_only {
            self.reducible_order_lots(&order)?
        } else {
            i64::MAX
        };
        let lots = self.funded_demand_lots(
            &order,
            source.opportunity.price_ticks,
            source.opportunity.role,
            source.remaining_lots.min(reducible),
        )?;
        if lots != expected {
            return invalid("ATOMIC_INSUFFICIENT_MATCHED_PORTION");
        }
        self.fill_order_opportunity(event, handle, order, &source.opportunity, lots, true)
    }

    pub(super) fn atomic_signed_net(
        &self,
        first_report: u64,
        commands: &[OrderCommandV1],
        currency: CurrencyId,
        include_fees: bool,
    ) -> FinancialResult<i128> {
        let mut net = 0_i128;
        let orders = self.atomic_orders()?;
        for pending in orders.reports.range(first_report..).map(|(_, row)| row) {
            let report = &pending.report;
            if report.kind != OrderReportKindV1::Filled {
                continue;
            }
            if !commands.iter().any(|c| matches!(&c.kind, OrderCommandKindV1::Place(p) if p.order_id == report.order_id)) {
                return invalid("ATOMIC_UNRELATED_FILL_IN_WORKSPACE");
            }
            let (_, order) = self.order_snapshot(report.order_id)?;
            let binding = self.effective_order_binding(&order)?;
            let price = report
                .fill_price_ticks
                .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_MISSING_FILL_PRICE"))?;
            let role = report
                .liquidity_role
                .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_MISSING_FILL_ROLE"))?;
            let math = crate::orders::execution_v1::financial::fill_math(
                &binding,
                role,
                order.place.side,
                &self.account.plan,
            )?;
            let amounts =
                math.amounts(report.fill_delta_lots, binding.price_quantum.amount(price)?)?;
            net = net
                .checked_add(i128::from(amounts.notional_count) * i128::from(order.place.side))
                .ok_or(FinancialErrorV1::Overflow)?;
            for &(fee_currency, count) in &report.fees {
                if fee_currency != currency {
                    return invalid("ATOMIC_FEE_FX_UNSUPPORTED");
                }
                if include_fees {
                    net = net
                        .checked_add(i128::from(count))
                        .ok_or(FinancialErrorV1::Overflow)?;
                }
            }
        }
        Ok(net)
    }

    pub(super) fn atomic_risk_snapshot(&self, at: i64) -> FinancialResult<Option<RiskSnapshotV1>> {
        if self.atomic_orders()?.package_atomic_preview {
            return invalid("ATOMIC_RISK_BYPASS_NOT_SUPPORTED");
        }
        let Some(template) = self.atomic_orders()?.risk.as_deref() else {
            return Ok(None);
        };
        if let Some(request) = self.package_live_risk_v2(template, at, true)? {
            return Ok(Some(
                assess_risk_v1(&self.account, &request, &self.liquidity_ladder()?)?.actual,
            ));
        }
        let mut request: RiskRequestV1 = template.clone();
        if !request.commitments.is_empty()
            || request.frame.as_of > at
            || request
                .scenarios
                .iter()
                .any(|scenario| scenario.frame.as_of != template.frame.as_of)
        {
            return invalid("ATOMIC_RISK_TEMPLATE_UNSUPPORTED");
        }
        request.frame.as_of = at;
        for scenario in &mut request.scenarios {
            scenario.frame.as_of = at;
        }
        for horizon in &mut request.horizons {
            *horizon = (*horizon).max(at);
        }
        request.horizons.dedup();
        request.planner = None;
        Ok(Some(
            assess_risk_v1(&self.account, &request, &self.liquidity_ladder()?)?.actual,
        ))
    }

    pub(super) fn atomic_verify_final_risk(
        &self,
        before: Option<&RiskSnapshotV1>,
        at: i64,
    ) -> FinancialResult<()> {
        let after = self.atomic_risk_snapshot(at)?;
        let (Some(before), Some(after)) = (before, after.as_ref()) else {
            return if before.is_none() && after.is_none() {
                Ok(())
            } else {
                invalid("ATOMIC_RISK_CONFIGURATION_CHANGED")
            };
        };
        if before.flags.unavailable
            || after.flags.unavailable
            || before.units.len() != after.units.len()
        {
            return invalid("ATOMIC_FINAL_RISK_UNAVAILABLE");
        }
        for (a, b) in before.units.iter().zip(&after.units) {
            if a.account != b.account || a.liquidity.len() != b.liquidity.len() {
                return invalid("ATOMIC_RISK_UNIT_OR_HORIZON_CHANGED");
            }
            for (old, new) in [
                (a.initial_shortfall, b.initial_shortfall),
                (a.maintenance_shortfall, b.maintenance_shortfall),
            ] {
                if !matches!((old, new), (Some(old), Some(new)) if old.is_finite() && new.is_finite() && new <= old)
                {
                    return invalid("ATOMIC_FINAL_RISK_SHORTFALL_WORSENED");
                }
            }
            for (old, new) in a.liquidity.iter().zip(&b.liquidity) {
                if (old.account, old.currency, old.horizon)
                    != (new.account, new.currency, new.horizon)
                    || new.shortfall_count > old.shortfall_count
                {
                    return invalid("ATOMIC_FINAL_CURRENCY_SHORTFALL_WORSENED");
                }
            }
            if b.flags.negative_nav && !a.flags.negative_nav {
                return invalid("ATOMIC_FINAL_NAV_DEFICIT");
            }
        }
        Ok(())
    }

    pub(super) fn finish_package_atomic(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        units: i64,
        success: bool,
        reason: Option<&'static str>,
    ) -> FinancialResult<()> {
        if let CarryActionV1::Order(OrderActionV1::PackageAtomicControlled { token, .. }) =
            &event.action
        {
            return self.finish_controlled_atomic(event, id, units, *token, success, reason);
        }
        let orders = self.atomic_orders()?;
        let received = event
            .available_at
            .checked_add(orders.profile.feedback_latency_ns)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::PackageAtomicFeedback {
                    package_id: id,
                    units,
                    success,
                },
                EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(received),
                },
            )],
        )?;
        let state = self
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&id)
            .expect("package");
        let native = state.spec.locus == AlgorithmLocusV1::Native;
        for node in state.nodes.values_mut() {
            node.event_ids.push(event.event_id);
            node.physical_disposition = if success {
                "FILLED"
            } else {
                "REJECTED_OR_UNFILLED"
            };
            node.physical_at = Some(event.available_at);
            if native {
                node.disposition = node.physical_disposition;
            }
        }
        if native {
            state.pending_atomic = false;
            state.failed = !success;
            state.reason = reason;
            state.known_matched_units = state.matched_units;
            state.stopped |= state.matched_units == state.spec.target_units
                || (!success && state.spec.recovery_policy != PackageRecoveryV1::Retry);
        }
        state.trace(
            event.available_at,
            None,
            None,
            if success {
                "ATOMIC_COMMITTED"
            } else {
                "ATOMIC_REJECTED"
            },
            units,
            reason,
            self.retention == FinancialRetentionV1::Audit,
        );
        if native {
            self.atomic_schedule_review(event, id, event.available_at)?;
        }
        Ok(())
    }

    pub(in crate::account::carry::orders::packages) fn atomic_schedule_review(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        at: i64,
    ) -> FinancialResult<()> {
        let orders = self.atomic_orders()?;
        let state = &orders.packages[&id];
        if state.stopped
            || state.pending_atomic
            || (state.failed && state.spec.recovery_policy != PackageRecoveryV1::Retry)
        {
            return Ok(());
        }
        let review = at
            .checked_add(state.spec.retry_delay_ns)
            .ok_or(FinancialErrorV1::Overflow)?;
        if review >= state.spec.deadline_at || orders.package_timers.contains(&(id, review)) {
            return Ok(());
        }
        let locus = state.spec.locus;
        self.schedule_order_actions(
            if locus == AlgorithmLocusV1::Client {
                ActorV1::Client
            } else {
                ActorV1::Exchange
            },
            event.event_id,
            vec![(
                OrderActionV1::PackageWake {
                    package_id: id,
                    locus,
                },
                times(review),
            )],
        )?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .package_timers
            .insert((id, review));
        Ok(())
    }

    pub(super) fn atomic_known_quote_remaining(
        &self,
        state: &PackageStateV1,
        quote: &PackageQuoteV1,
        source: &PackageQuoteStateV1,
        native: bool,
    ) -> FinancialResult<i64> {
        if native {
            return Ok(source.remaining_units);
        }
        // The client sees only delivered first-leg fills for this quote, never
        // the physical remaining counter or queued future feedback.
        let PackageLegActionV1::Trade(command) = &state.spec.nodes[0].action else {
            unreachable!()
        };
        let OrderCommandKindV1::Place(place) = &command.kind else {
            unreachable!()
        };
        let OrderDemandV1::Lots(ratio) = place.demand else {
            unreachable!()
        };
        let mut consumed = 0_i64;
        for pending in self
            .atomic_orders()?
            .reports
            .values()
            .filter(|row| row.delivered)
        {
            let report = &pending.report;
            if report.symbol != Some(place.symbol) || report.kind != OrderReportKindV1::Filled {
                continue;
            }
            let Some(cause) = self.economic.get(&pending.cause) else {
                continue;
            };
            if !matches!(&cause.action, CarryActionV1::Order(action)
                if action.package_atomic_parts().is_some_and(|(package_id,id,_)|package_id==state.spec.package_id && id==Some(quote.quote_id)))
            {
                continue;
            }
            consumed = consumed
                .checked_add(report.fill_delta_lots)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        if ratio <= 0 || consumed < 0 || consumed % ratio != 0 {
            return invalid("ATOMIC_QUOTE_RECEIPT_UNCERTAINTY");
        }
        quote
            .maximum_units
            .checked_sub(consumed / ratio)
            .filter(|v| *v >= 0)
            .ok_or(FinancialErrorV1::Overflow)
    }

    pub(super) fn atomic_store_quote(
        &mut self,
        event: &CarryEventV1,
        quote: &PackageQuoteV1,
    ) -> FinancialResult<()> {
        let orders = self.atomic_orders()?;
        let state =
            orders
                .packages
                .get(&quote.package_id)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "ATOMIC_QUOTE_UNKNOWN_PACKAGE",
                ))?;
        if !matches!(
            state.spec.policy,
            PackagePolicyV1::ModeledNativeSpread | PackagePolicyV1::ModeledRfq
        ) || quote.account != state.spec.account
            || quote.profile_revision != state.spec.profile_revision
            || state.spec.net_currency != Some(quote.net_currency)
            || state.spec.fees_included != quote.fees_included
            || quote.minimum_units <= 0
            || quote.maximum_units < quote.minimum_units
            || quote.ratios.len() != state.spec.nodes.len()
            || quote.prices.len() != state.spec.nodes.len()
            || (!quote.revoked && quote.valid_until <= event.available_at)
        {
            return invalid("ATOMIC_QUOTE_CONTRACT");
        }
        self.atomic_contract(state, 1, None)?;
        for ((node, &ratio), &price) in state
            .spec
            .nodes
            .iter()
            .zip(&quote.ratios)
            .zip(&quote.prices)
        {
            let PackageLegActionV1::Trade(command) = &node.action else {
                unreachable!()
            };
            let OrderCommandKindV1::Place(place) = &command.kind else {
                unreachable!()
            };
            let OrderDemandV1::Lots(expected) = place.demand else {
                unreachable!()
            };
            if ratio
                != expected
                    .checked_mul(i64::from(place.side))
                    .ok_or(FinancialErrorV1::Overflow)?
                || price <= 0
                || price % orders.price_tick_multiples[&place.symbol] != 0
            {
                return invalid("ATOMIC_QUOTE_RATIO_OR_PRICE");
            }
        }
        let mut next = orders
            .package_quotes
            .get(&quote.quote_id)
            .cloned()
            .unwrap_or(PackageQuoteStateV1 {
                history: Vec::new(),
                remaining_units: quote.maximum_units,
            });
        if let Some((old, available, received)) = next.history.last() {
            if old == quote && *available == event.available_at && *received == event.received_at {
                return Ok(());
            }
            let mut revoke = old.clone();
            revoke.revoked = true;
            if !quote.revoked || old.revoked || revoke != *quote || event.available_at < *available
            {
                return invalid("ATOMIC_QUOTE_ID_IMMUTABLE_EXCEPT_REVOCATION");
            }
        } else if orders.package_quotes.len() >= 256 {
            return Err(FinancialErrorV1::Capacity);
        }
        next.history
            .push((quote.clone(), event.available_at, event.received_at));
        // Quote publication does not consume capacity, and revocation never
        // replenishes it. Wake the client at receipt, not native availability.
        let client_wake = state.spec.locus == AlgorithmLocusV1::Client
            && event.received_at >= state.spec.starts_at
            && event.received_at < state.spec.deadline_at
            && !orders
                .package_timers
                .contains(&(quote.package_id, event.received_at));
        if client_wake {
            self.schedule_order_actions(
                ActorV1::Exchange,
                event.event_id,
                vec![(
                    OrderActionV1::PackageWake {
                        package_id: quote.package_id,
                        locus: AlgorithmLocusV1::Client,
                    },
                    EventTimesV1 {
                        economic: TimestampNs(event.economic_at),
                        available: TimestampNs(event.available_at),
                        received: TimestampNs(event.received_at),
                    },
                )],
            )?;
        }
        let orders = self.order_execution.as_mut().expect("orders");
        orders.package_quotes.insert(quote.quote_id, next);
        if client_wake {
            orders
                .package_timers
                .insert((quote.package_id, event.received_at));
        }
        Ok(())
    }
}
