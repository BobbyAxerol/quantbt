//! Bounded account-atomic execution in a disposable existing-session workspace.
//! No clock is drained and no financial or independent matching owner is added.
//! Trade-template lots are positive lots PER PACKAGE UNIT; side supplies sign.
//! Matching 2 of a 5-unit parent at +2/-3 submits +4/-6, leaving 3 parent units.
//! Net limits/quote prices are signed native counts per unit, scaled by units.
//! Per-leg admission remains mandatory; joint-only collateral offsets and
//! temporary unfunded legs are deliberately not supported by this profile.
use super::*;
use crate::orders::execution_v1::effective_rules::RuleFrontierV1;
use quantbt_domain::ids::OrderHandle;

#[path = "atomic_helpers.rs"]
mod helpers;
use helpers::*;

impl CarrySessionV1 {
    pub(super) fn plan_package_atomic(
        &self,
        state: &mut PackageStateV1,
        at: i64,
        extra: &mut Vec<(OrderActionV1, EventTimesV1)>,
    ) -> FinancialResult<()> {
        if !state.spec.policy.uses_atomic_execution() || state.pending_atomic || state.stopped {
            return Ok(());
        }
        let native = state.spec.locus == AlgorithmLocusV1::Native;
        if state
            .parent_control
            .as_ref()
            .is_some_and(|p| p.canceled || (!native && p.client_waiting()))
        {
            return Ok(());
        }
        let matched = if native {
            state.matched_units
        } else {
            state.known_matched_units
        };
        let target = state
            .parent_control
            .as_ref()
            .map_or(state.spec.target_units, |p| {
                if native {
                    p.accepted_target_units
                } else {
                    p.known_target_units
                }
            });
        let remaining = target
            .checked_sub(matched)
            .filter(|v| *v >= 0)
            .ok_or(FinancialErrorV1::Overflow)?;
        if remaining == 0 {
            state.stopped = true;
            state.reason = Some("PACKAGE_MATCHED");
            return Ok(());
        }
        if state.spec.nodes.iter().any(|node| node.not_before > at) {
            return Ok(());
        }
        if state
            .steps
            .checked_add(state.spec.nodes.len())
            .is_none_or(|v| v > state.spec.maximum_steps)
            || state
                .nodes
                .values()
                .any(|node| node.attempts >= state.spec.maximum_attempts)
        {
            state.stopped = true;
            state.reason = Some("PACKAGE_ATOMIC_BUDGET");
            return Ok(());
        }
        if let Some(last) = state.nodes.values().filter_map(|node| node.last_at).max()
            && at
                < last
                    .checked_add(state.spec.retry_delay_ns)
                    .ok_or(FinancialErrorV1::Overflow)?
        {
            return Ok(());
        }
        let orders = self.atomic_orders()?;
        let (quote_id, units) = if state.spec.policy.uses_public_atomic_liquidity() {
            (None, remaining)
        } else {
            let mut selected = None;
            for (&id, source) in &orders.package_quotes {
                let Some(quote) = source.known(state.spec.locus, at) else {
                    continue;
                };
                if !quote_eligible(state, quote, at) {
                    continue;
                }
                let capacity = self.atomic_known_quote_remaining(state, quote, source, native)?;
                let units = capacity.min(remaining).min(quote.maximum_units);
                if units < quote.minimum_units || (quote.parent_fok && units != remaining) {
                    continue;
                }
                selected = Some((Some(id), units));
                break;
            }
            let Some(selected) = selected else {
                state.reason = Some("NO_ELIGIBLE_FIRM_QUOTE");
                return Ok(());
            };
            selected
        };
        if let Err(error) = self.atomic_contract(state, units, None) {
            let reason = failure_reason(&error);
            state.failed = true;
            state.stopped = true;
            state.reason = Some(reason);
            state.trace(
                at,
                None,
                None,
                "ATOMIC_REJECTED",
                units,
                Some(reason),
                self.retention == FinancialRetentionV1::Audit,
            );
            return Ok(());
        }
        let effective = if native {
            at
        } else {
            at.checked_add(orders.profile.submit_latency_ns)
                .ok_or(FinancialErrorV1::Overflow)?
        };
        if effective >= state.spec.deadline_at {
            state.reason = Some("ATOMIC_ARRIVAL_AFTER_DEADLINE");
            return Ok(());
        }
        state.steps += state.spec.nodes.len();
        for node in state.nodes.values_mut() {
            node.attempts += 1;
            node.last_at = Some(at);
            node.disposition = "ATOMIC_PENDING";
        }
        state.pending_atomic = true;
        state.reason = None;
        state.trace(
            at,
            None,
            None,
            "ATOMIC_REQUEST",
            units,
            None,
            self.retention == FinancialRetentionV1::Audit,
        );
        let action = if let Some(parent) = state.parent_control.as_mut() {
            let token = state.steps as u64;
            parent.begin_attempt(token, units, quote_id)?;
            OrderActionV1::PackageAtomicControlled {
                package_id: state.spec.package_id,
                quote_id,
                units,
                token,
            }
        } else {
            OrderActionV1::PackageAtomic {
                package_id: state.spec.package_id,
                quote_id,
                units,
            }
        };
        extra.push((action, times(effective)));
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_atomic(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        quote_id: Option<u64>,
        units: i64,
    ) -> FinancialResult<()> {
        let state = self
            .atomic_orders()?
            .packages
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown atomic package"))?
            .clone();
        if let CarryActionV1::Order(OrderActionV1::PackageAtomicControlled { token, .. }) =
            &event.action
        {
            let parent = state
                .parent_control
                .as_ref()
                .ok_or(FinancialErrorV1::InvalidInput(
                    "parent controls not configured",
                ))?;
            let attempt = parent
                .attempts
                .get(token)
                .ok_or(FinancialErrorV1::InvalidInput("unknown atomic token"))?;
            if attempt.units != units || attempt.quote_id != quote_id {
                return invalid("atomic token payload");
            }
            if attempt.committed.is_some() {
                return if attempt.cause_event_id == Some(event.event_id) {
                    Ok(())
                } else {
                    Err(FinancialErrorV1::DuplicateConflict)
                };
            }
            if !parent.eligible_attempt(*token) {
                let mut workspace = self.checkpoint()?;
                workspace.finish_controlled_atomic(
                    event,
                    id,
                    units,
                    *token,
                    false,
                    Some("PARENT_SUPERSEDED"),
                )?;
                self.install_order_transaction(workspace);
                return Ok(());
            }
        } else if state.parent_control.is_some() {
            return invalid("controlled parent requires tokenized attempt");
        }
        // An exact repeat of an already committed cause cannot consume a quote
        // twice. Failed attempts are also identified by their scheduled cause.
        if state
            .nodes
            .values()
            .any(|node| node.event_ids.contains(&event.event_id))
        {
            return Ok(());
        }
        let mut workspace = self.checkpoint()?;
        let result = workspace.stage_package_atomic(event, &state, quote_id, units);
        // Work really attempted in a discarded workspace is not a committed
        // fill, but it is still submitted-command work. Never roll it back.
        self.submitted_command_work = workspace.submitted_command_work;
        if let Err(error) = result {
            // Publish only the typed rejection/receipt. All workspace financial,
            // queue, source overlay, report, ID and clock changes are discarded.
            let mut rejected = self.checkpoint()?;
            rejected.finish_package_atomic(
                event,
                id,
                units,
                false,
                Some(failure_reason(&error)),
            )?;
            // Rejection publishes metadata only. Preserve the original ledger
            // owner/generation as well as every independently committed fill.
            let generation = self.atomic_orders()?.generation;
            let mut orders = rejected.order_execution.take().expect("orders");
            orders.owner = self.account.owner;
            orders.generation = generation;
            self.clock = rejected.clock;
            self.economic = rejected.economic;
            self.order_execution = Some(orders);
            return Ok(());
        }
        self.install_order_transaction(workspace);
        if state.fault_stage == Some(8) {
            // This is after promotion: committed facts must never roll back.
            self.poisoned = true;
            self.uncertain_event = Some(event.event_id);
            return Err(FinancialErrorV1::CommittedOutputIncomplete);
        }
        Ok(())
    }

    fn stage_package_atomic(
        &mut self,
        event: &CarryEventV1,
        state: &PackageStateV1,
        quote_id: Option<u64>,
        units: i64,
    ) -> FinancialResult<()> {
        fault(state, 1)?;
        if !state.pending_atomic
            || state.stopped
            || self.mode != FinancialAdmissionV1::ModelProposal
            || event.economic_at != event.available_at
            || event.available_at < state.spec.starts_at
            || event.available_at >= state.spec.deadline_at
            || units <= 0
            || i128::from(state.matched_units) + i128::from(units)
                > i128::from(
                    state
                        .parent_control
                        .as_ref()
                        .map_or(state.spec.target_units, |p| p.accepted_target_units),
                )
            || state
                .fault_stage
                .is_some_and(|stage| stage == 0 || stage > 8)
        {
            return invalid("ATOMIC_PACKAGE_NOT_PENDING_OR_ELIGIBLE");
        }
        let fee_frontier = RuleFrontierV1 {
            effective_at: event.economic_at,
            available_at: event.available_at,
        };
        let currency = self.atomic_contract(state, units, Some(fee_frontier))?;
        let before_risk = self.atomic_risk_snapshot(event.available_at)?;
        let quote = match (state.spec.policy, quote_id) {
            (policy, None) if policy.uses_public_atomic_liquidity() => None,
            (PackagePolicyV1::ModeledNativeSpread | PackagePolicyV1::ModeledRfq, Some(id)) => {
                let source = self
                    .atomic_orders()?
                    .package_quotes
                    .get(&id)
                    .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_QUOTE_MISSING"))?;
                let quote = source
                    .known(AlgorithmLocusV1::Native, event.available_at)
                    .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_QUOTE_UNAVAILABLE"))?;
                if !quote_eligible(state, quote, event.available_at)
                    || units < quote.minimum_units
                    || units > source.remaining_units
                    || (quote.parent_fok
                        && units
                            != state
                                .parent_control
                                .as_ref()
                                .map_or(state.spec.target_units, |p| p.accepted_target_units)
                                - state.matched_units)
                {
                    return invalid("ATOMIC_QUOTE_EXPIRED_REVOKED_OR_SIZE");
                }
                Some(quote.clone())
            }
            _ => return invalid("ATOMIC_POLICY_QUOTE_MISMATCH"),
        };
        let mut commands = self.atomic_commands(state, units)?;
        let net_output = state.spec.policy == PackagePolicyV1::SimAccountAtomicNetOutput;
        if net_output {
            // Preserve the atomic batch's callback bound even when a child is
            // sized and submitted after its predecessor fills in the workspace.
            if commands.len() > self.atomic_orders()?.profile.maximum_commands_per_callback {
                return Err(FinancialErrorV1::Capacity);
            }
        } else {
            self.atomic_submit(&commands, event.available_at)?;
            fault(state, 2)?;
        }
        let first_report = self.atomic_orders()?.next_report;
        self.order_execution
            .as_mut()
            .expect("orders")
            .package_atomic_preview = true;
        // Quote allocations are private firm depth. Never insert them through
        // order_opportunity or publish them as an independent public book.
        let public_opportunities = quote.as_ref().map(|_| {
            std::mem::take(
                &mut self
                    .order_execution
                    .as_mut()
                    .expect("orders")
                    .current_liquidity,
            )
        });
        let public_book = quote.as_ref().map(|_| {
            self.order_execution
                .as_mut()
                .expect("orders")
                .liquidity
                .take()
        });
        let prefunded = currency.is_none() && !net_output;
        if prefunded {
            // Reserve every child from the starting wallet in this workspace.
            // No child's receipt can finance another child's admission.
            for command in &commands {
                self.atomic_admit_child(event, command)?;
                fault(state, 3)?;
            }
        }
        let mut previous_net = 0_i128;
        let mut allocated = [0; 3];
        for (index, command) in commands.iter_mut().enumerate() {
            let resource = state.spec.nodes[index].resource.as_ref();
            let output_currency = state
                .spec
                .nodes
                .get(index + 1)
                .and_then(|node| node.resource.as_ref())
                .map(|resource| resource.currency);
            let output_before = if net_output {
                output_currency
                    .map(|currency| {
                        self.balance(state.spec.account, currency)
                            .map(|value| value.available)
                    })
                    .transpose()?
            } else {
                None
            };
            let mut input_floor = None;
            if net_output {
                if let Some(resource) = resource {
                    let OrderCommandKindV1::Place(place) = &mut command.kind else {
                        unreachable!()
                    };
                    let OrderDemandV1::Lots(cap) = place.demand else {
                        unreachable!()
                    };
                    let budget =
                        i64::try_from(previous_net.min(i128::from(resource.maximum_count)))
                            .map_err(|_| FinancialErrorV1::Overflow)?;
                    if budget <= 0 {
                        return invalid("ATOMIC_NET_OUTPUT_RESOURCE");
                    }
                    let binding = self.package_trade_binding(place, event.available_at)?;
                    let lots = self.package_resource_trade_lots(
                        &binding,
                        place,
                        cap,
                        resource.currency,
                        budget,
                    )?;
                    if lots == 0 {
                        return invalid("ATOMIC_NET_OUTPUT_RESOURCE");
                    }
                    place.demand = OrderDemandV1::Lots(lots);
                    allocated[index] = budget;
                    let available = self.balance(resource.account, resource.currency)?.available;
                    input_floor = Some((resource, i128::from(available) - i128::from(budget)));
                }
                self.atomic_submit(std::slice::from_ref(command), event.available_at)?;
                if index == 0 {
                    fault(state, 2)?;
                }
            }
            let OrderCommandKindV1::Place(place) = &command.kind else {
                unreachable!()
            };
            if let Some(quote) = &quote {
                let lots = match place.demand {
                    OrderDemandV1::Lots(lots) => lots,
                    _ => unreachable!(),
                };
                let opportunity = OrderOpportunityV1 {
                    liquidity_id: event.event_id,
                    symbol: place.symbol,
                    side: place.side,
                    price_ticks: quote.prices[index],
                    lots,
                    role: OrderLiquidityRoleV1::Taker,
                    maximum_age_ns: 0,
                };
                self.order_execution
                    .as_mut()
                    .expect("orders")
                    .current_liquidity
                    .insert(
                        (place.symbol, place.side),
                        OpportunityStateV1 {
                            opportunity,
                            available_at: event.available_at,
                            remaining_lots: lots,
                        },
                    );
            }
            let (handle, order) = if prefunded {
                self.order_snapshot(place.order_id)?
            } else {
                let child = self.atomic_admit_child(event, command)?;
                fault(state, 3)?;
                child
            };
            self.atomic_verify_resource_floor(input_floor)?;
            self.atomic_fill_child(event, handle, order, quote.is_some())?;
            fault(state, 4)?;
            self.atomic_verify_resource_floor(input_floor)?;
            if let (Some(currency), Some(before)) = (output_currency, output_before) {
                // Matches NET_OUTPUT's available-balance delta, including actual
                // fees. The calculation excludes opening inventory and other fills.
                let after = self.balance(state.spec.account, currency)?.available;
                previous_net = i128::from(after) - i128::from(before);
            }
            let (_, filled) = self.order_snapshot(place.order_id)?;
            let expected = match place.demand {
                OrderDemandV1::Lots(lots) => lots,
                _ => unreachable!(),
            };
            if filled.actual_fill_lots != expected
                || filled.lifecycle.lifecycle().is_working()
                || filled.reservation_id.is_some()
            {
                return invalid("ATOMIC_CHILD_NOT_FULLY_FILLED");
            }
        }
        if let Some(public) = public_opportunities {
            self.order_execution
                .as_mut()
                .expect("orders")
                .current_liquidity = public;
        }
        if let Some(public) = public_book {
            self.order_execution.as_mut().expect("orders").liquidity = public;
        }
        fault(state, 5)?;
        if let Some(currency) = currency {
            let net = self.atomic_signed_net(
                first_report,
                &commands,
                currency,
                state.spec.fees_included,
            )?;
            if state
                .spec
                .net_limit_count
                .is_some_and(|limit| net > i128::from(limit) * i128::from(units))
            {
                return invalid("ATOMIC_SIGNED_NET_LIMIT");
            }
            if let Some(quote) = &quote
                && net != i128::from(quote.net_price_count) * i128::from(units)
            {
                return invalid("ATOMIC_QUOTE_ALLOCATION_NET_MISMATCH");
            }
        }
        fault(state, 6)?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .package_atomic_preview = false;
        self.atomic_verify_final_risk(before_risk.as_ref(), event.available_at)?;
        fault(state, 7)?;
        let orders = self.order_execution.as_mut().expect("orders");
        if let Some(id) = quote_id {
            let source = orders.package_quotes.get_mut(&id).expect("validated quote");
            source.remaining_units = source
                .remaining_units
                .checked_sub(units)
                .filter(|v| *v >= 0)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        let next = orders
            .packages
            .get_mut(&state.spec.package_id)
            .expect("package");
        next.matched_units = next
            .matched_units
            .checked_add(units)
            .ok_or(FinancialErrorV1::Overflow)?;
        for (index, (node, command)) in state.spec.nodes.iter().zip(&commands).enumerate() {
            let OrderCommandKindV1::Place(place) = &command.kind else {
                unreachable!()
            };
            let child = next.nodes.get_mut(&node.node_id).expect("node");
            child.orders.push(place.order_id);
            if net_output {
                child.allocated_count = allocated[index];
            }
            let OrderDemandV1::Lots(lots) = place.demand else {
                unreachable!()
            };
            child.requested_count = child
                .requested_count
                .checked_add(lots)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        self.finish_package_atomic(event, state.spec.package_id, units, true, None)?;
        Ok(())
    }

    fn atomic_submit(&mut self, commands: &[OrderCommandV1], at: i64) -> FinancialResult<()> {
        self.observe_submitted_commands(CommandWorkOriginV1::AtomicPackage, commands.len());
        let prepared = self.atomic_orders()?.prepare_submissions(commands, at)?;
        if prepared.commands().len() != commands.len()
            || prepared
                .commands()
                .iter()
                .any(|row| row.early_rejection.is_some())
        {
            return invalid("ATOMIC_CHILD_SUBMISSION_REJECTED");
        }
        self.order_execution
            .as_mut()
            .expect("orders")
            .commit_submissions(prepared)?;
        Ok(())
    }

    fn atomic_verify_resource_floor(
        &self,
        floor: Option<(&PackageResourceV1, i128)>,
    ) -> FinancialResult<()> {
        if let Some((resource, floor)) = floor
            && i128::from(self.balance(resource.account, resource.currency)?.available) < floor
        {
            return invalid("ATOMIC_NET_OUTPUT_RESOURCE");
        }
        Ok(())
    }

    fn atomic_admit_child(
        &mut self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
    ) -> FinancialResult<(OrderHandle, NativeOrderV1)> {
        let OrderCommandKindV1::Place(place) = &command.kind else {
            return invalid("ATOMIC_REQUIRES_PLACE_TEMPLATE");
        };
        let mut arrival = event.clone();
        arrival.action = CarryActionV1::Order(OrderActionV1::CommandArrival(command.clone()));
        self.order_command_arrival(&arrival, command)?;
        let (handle, order) = self.order_snapshot(place.order_id)?;
        if !order.lifecycle.lifecycle().is_working() {
            return invalid("ATOMIC_CHILD_ADMISSION_REJECTED");
        }
        Ok((handle, order))
    }

    pub(in crate::account::carry::orders) fn package_atomic_feedback(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        units: i64,
        success: bool,
    ) -> FinancialResult<()> {
        let cause = event
            .causes
            .first()
            .and_then(|id| self.economic.get(id))
            .ok_or(FinancialErrorV1::InvalidInput("ATOMIC_FEEDBACK_CAUSE"))?;
        if !matches!(cause.action, CarryActionV1::Order(OrderActionV1::PackageAtomic {
            package_id, units: original, ..
        }) if package_id == id && original == units)
            || event.available_at != cause.available_at
            || event.received_at < cause.available_at
        {
            return invalid("ATOMIC_FEEDBACK_IDENTITY");
        }
        let state = self
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown atomic package"))?;
        if state.spec.locus == AlgorithmLocusV1::Native || !state.pending_atomic {
            return Ok(());
        }
        if success {
            state.known_matched_units = state
                .known_matched_units
                .checked_add(units)
                .filter(|v| *v <= state.matched_units)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        state.pending_atomic = false;
        state.failed = !success;
        state.actor_at = Some(event.received_at);
        if state.known_matched_units == state.spec.target_units {
            state.stopped = true;
        }
        if !success && state.spec.recovery_policy != PackageRecoveryV1::Retry {
            state.stopped = true;
        }
        state.reason = if success {
            None
        } else {
            Some("ATOMIC_REJECTED")
        };
        for node in state.nodes.values_mut() {
            node.disposition = if success {
                "FILLED"
            } else {
                "REJECTED_OR_UNFILLED"
            };
        }
        state.trace(
            event.received_at,
            None,
            None,
            "ATOMIC_RECEIVED",
            units,
            (!success).then_some("ATOMIC_REJECTED"),
            self.retention == FinancialRetentionV1::Audit,
        );
        self.atomic_schedule_review(event, id, event.received_at)
    }

    pub(in crate::account::carry::orders) fn package_quote(
        &mut self,
        event: &CarryEventV1,
        quote: &PackageQuoteV1,
    ) -> FinancialResult<()> {
        let mut workspace = self.checkpoint()?;
        workspace.atomic_store_quote(event, quote)?;
        self.install_order_transaction(workspace);
        Ok(())
    }
}
