use super::{
    emission::empty_effects, metadata::*, okx_derivative_credit::CREDIT_REMAINDER_CANCELED,
    quantities::business_error,
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
};
use quantbt_domain::ids::OrderHandle;

impl CarrySessionV1 {
    fn opportunity_fill_operation(
        &self,
        event: &CarryEventV1,
        old: &NativeOrderV1,
        opportunity: &OrderOpportunityV1,
        binding: &OrderInstrumentBindingV1,
        lots: i64,
        offset: u64,
    ) -> FinancialResult<FinancialOperationV1> {
        let mut fill = crate::orders::execution_v1::financial::fill_operation(
            binding,
            opportunity.role,
            &self.account.plan,
            old.place.account,
            lots * i64::from(old.place.side),
            opportunity.price_ticks,
            self.order_execution
                .as_ref()
                .expect("order owner")
                .next_operation
                .checked_add(offset)
                .ok_or(FinancialErrorV1::Overflow)?,
            event.economic_at,
        )?;
        self.bind_order_position_fill(old, &mut fill)?;
        fill.available_at = event.available_at;
        fill.causation_id = Some(event.event_id);
        fill.correlation_id = old.place.order_id;
        Ok(fill)
    }

    // A single quote can offer more lots than the trader can settle. A
    // donor contributes collateral, never spendable cash. Preview the same
    // posting as the actual fill, without consuming depth or report IDs.
    fn funded_pool_close(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        quote: &OrderOpportunityV1,
        binding: &OrderInstrumentBindingV1,
        math: &crate::orders::budget_v1::OrderFillMathV1,
        desired: i64,
    ) -> FinancialResult<i64> {
        if desired <= 1
            || !order.place.reduce_only
            || order.place.tif != OrderTimeInForceV1::Ioc
            || order.reservation_id.is_some()
            || !self.pooled_depth_maintenance(order)
            || self
                .order_execution
                .as_ref()
                .is_none_or(|s| s.profile.submit_latency_ns != 0 || s.liquidity.is_some())
        {
            return Ok(desired);
        }
        let OrderInstrumentKindV1::Position { instrument } = binding.kind else {
            return Ok(desired);
        };
        let price = binding.price_quantum.amount(quote.price_ticks)?;
        let side = self.hedge_order_side(order.place.order_id)?;
        // Only an adverse linear close with nonnegative fees has the
        // nondecreasing debit needed for a binary search at this quote.
        // The published average can miss a break-even price by one binary step.
        if self.account.plan.instruments[instrument.0 as usize].product
            != FinancialProductV1::Linear
            || math.fees.iter().any(|fee| fee.rate.coefficient() < 0)
        {
            return Ok(desired);
        }
        let key = position_key_v1(order.place.account, instrument, side)?;
        let Some(basis) = self.account.cost_basis(key)? else {
            return Ok(desired);
        };
        if basis.improves_at(price, order.place.side) {
            return Ok(desired);
        }
        let step = math.exact_lot_multiple(price)?;
        let fits = |lots| {
            let fill = self.opportunity_fill_operation(event, order, quote, binding, lots, 0)?;
            match self.account.preview_batch(
                &[fill],
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            ) {
                Ok(_) => Ok(true),
                Err(FinancialErrorV1::InsufficientSpendable) => Ok(false),
                Err(error) => Err(error),
            }
        };
        if desired == step || fits(desired)? {
            return Ok(desired);
        }
        let (mut lo, mut hi) = (0, desired / step);
        while hi - lo > 1 {
            let mid = lo + (hi - lo) / 2;
            if fits(mid * step)? {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        // Keep the existing explicit refusal when even one step fails.
        Ok(if lo == 0 { desired } else { lo * step })
    }

    pub(super) fn fill_order_opportunity(
        &mut self,
        event: &CarryEventV1,
        handle: OrderHandle,
        old: NativeOrderV1,
        opportunity: &OrderOpportunityV1,
        lots: i64,
        immediate: bool,
    ) -> FinancialResult<()> {
        let binding = self.effective_order_binding(&old)?;
        let math = crate::orders::execution_v1::financial::fill_math(
            &binding,
            opportunity.role,
            old.place.side,
            &self.account.plan,
        )?;
        let lots = self.funded_pool_close(event, &old, opportunity, &binding, &math, lots)?;
        let amounts = math.amounts(lots, binding.price_quantum.amount(opportunity.price_ticks)?)?;
        let mut next = old.clone();
        let quantity = match &mut next.quote_budget {
            Some(budget) => {
                let spent = budget.consumed_by(&amounts)?;
                budget.commit(&amounts)?;
                spent
            }
            None => lots,
        };
        let report_id = self
            .order_execution
            .as_ref()
            .expect("order owner")
            .next_report;
        let revision = next
            .lifecycle
            .current_revision()
            .ok_or(FinancialErrorV1::InvalidInput(
                "fill without accepted revision",
            ))?
            .id;
        let execution_value = match next.lifecycle.report_mode() {
            ReportModeV1::Incremental => ExecutionValueV1::Incremental {
                fill: FillIdV1(report_id),
                quantity: u64::try_from(quantity).map_err(|_| FinancialErrorV1::Overflow)?,
                price_count: opportunity.price_ticks,
            },
            ReportModeV1::Cumulative => ExecutionValueV1::Cumulative {
                sequence: report_id,
                quantity: next
                    .lifecycle
                    .quantities()
                    .filled
                    .checked_add(quantity as u64)
                    .ok_or(FinancialErrorV1::Overflow)?,
            },
        };
        next.lifecycle
            .apply_report(
                ExecutionReportV1 {
                    order: OrderIdV1(next.place.order_id),
                    id: ReportIdV1(report_id),
                    revision: ReportRevisionV1(0),
                    order_revision: revision,
                    times: event_times(event),
                    economic_ordinal: Some(self.order_ordinal()?),
                    value: execution_value,
                },
                ReportAdmissionV1::Original,
            )
            .map_err(order_error)?;
        next.actual_fill_lots = next
            .actual_fill_lots
            .checked_add(lots)
            .ok_or(FinancialErrorV1::Overflow)?;
        let mut operations = Vec::new();
        if let Some(id) = old.reservation_id {
            operations.push(self.order_operation(
                0,
                event,
                FinancialOperationKindV1::Release { id },
            )?);
        }
        let mut fill = self.opportunity_fill_operation(
            event,
            &old,
            opportunity,
            &binding,
            lots,
            operations.len() as u64,
        )?;
        let spot_reduction = self.spot_order_reduction_capacity(&old, None)?;
        let spot_remaining = if let (Some((base, capacity)), Some((_, debit))) =
            (spot_reduction, fill.spot_reduction_debit())
        {
            if debit > capacity {
                return self.terminate_order(
                    event,
                    old.place.order_id,
                    "INSUFFICIENT_NATIVE_CURRENCY",
                );
            }
            Some((
                base,
                capacity - debit + super::quantities::spot_base_rebate(&fill, base),
            ))
        } else {
            None
        };
        let quota = self.order_quota_base(&old)?;
        let (quota_owned_left, quota_draw) = if let Some(base) = quota {
            let owned = self.order_quota_owned(&old, base)?;
            let (spent, draw) = match self.append_order_quota_draw(
                &mut operations,
                &old,
                base,
                event,
                &fill,
                owned,
            ) {
                Ok(counts) => counts,
                Err(error) => match business_error(&error) {
                    Some(reason) => return self.terminate_order(event, old.place.order_id, reason),
                    None => return Err(error),
                },
            };
            self.reindex_quota_fill(&mut fill, operations.len(), event)?;
            (owned.saturating_sub(spent), draw)
        } else {
            (0, 0)
        };
        let actual_fees = fill.fees.clone();
        operations.push(fill);
        let credit = match self.attach_okx_derivative_credit(&old, event, &mut operations, 0) {
            Ok(value) => value,
            Err(error) => match business_error(&error) {
                Some(reason) => return self.terminate_order(event, old.place.order_id, reason),
                None => return Err(error),
            },
        };
        let financial_operation_id = operations.last().expect("qualified fill").operation_id;
        let next_volume = self.prepare_fee_volume(&old, amounts.notional_count)?;
        let reduce_finished = match spot_remaining {
            Some(capacity) if next.lifecycle.lifecycle().is_working() && !immediate => self
                .spot_maker_exhausted(
                    &next,
                    capacity,
                    next_volume.as_ref().map(|(_, volume)| volume),
                )?,
            Some((_, capacity)) => capacity == 0,
            None => next.place.reduce_only && self.reducible_order_lots(&old)? == lots,
        };
        let cap_reached = next.remaining_lot_capacity(&binding) == 0;
        let terminate = (immediate || reduce_finished || cap_reached)
            && next.lifecycle.lifecycle().is_working();
        if terminate {
            next.lifecycle
                .cancel_effective_with_ordinal(
                    event_times(event),
                    EconomicOrdinalV1(self.order_ordinal()?.0 + 1),
                )
                .map_err(order_error)?;
        }
        let mut working_credit = None;
        let resources = if next.lifecycle.lifecycle().is_working() {
            let mut required = self.order_required_resources_after_fill(
                &next,
                event,
                &operations,
                next_volume.as_ref().map(|(_, volume)| volume),
                None,
            )?;
            if let Some(base) = quota {
                match self.order_quota_reservation(
                    &next,
                    base,
                    required,
                    quota_owned_left,
                    quota_draw,
                    event.available_at,
                ) {
                    Ok(resources) => resources,
                    Err(error) => match business_error(&error) {
                        Some(reason) => {
                            return self.terminate_order(event, old.place.order_id, reason);
                        }
                        None => return Err(error),
                    },
                }
            } else {
                working_credit =
                    match self.derivative_credit_remainder(&next, &operations, &mut required) {
                        Ok(value) => value,
                        Err(error) => match business_error(&error) {
                            Some(reason) => {
                                return self.terminate_order(event, old.place.order_id, reason);
                            }
                            None => return Err(error),
                        },
                    };
                required
            }
        } else {
            vec![]
        };
        next.reservation_id = None;
        if !resources.is_empty() {
            let reservation_id = self
                .order_execution
                .as_ref()
                .expect("order owner")
                .next_operation
                .checked_add(operations.len() as u64)
                .ok_or(FinancialErrorV1::Overflow)?;
            operations.push(self.order_operation(
                operations.len() as u64,
                event,
                FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                    id: reservation_id,
                    account: next.place.account,
                    parent_id: next.place.task_id,
                    package_id: 0,
                    remaining: resources,
                }),
            )?);
            next.reservation_id = Some(reservation_id);
        }
        let mut risk = match quota {
            Some(base) if self.uses_okx_order_quota((old.place.account, base)) => {
                let working = i64::try_from(next.lifecycle.quantities().working)
                    .map_err(|_| FinancialErrorV1::Overflow)?;
                let remaining = working.saturating_sub(quota_owned_left).max(0);
                self.check_order_risk_inner(
                    &old,
                    &operations,
                    event.available_at,
                    false,
                    false,
                    Some(((old.place.account, base), remaining)),
                )
            }
            Some(_) => Ok(()),
            None => self.check_order_risk_inner(
                &old,
                &operations,
                event.available_at,
                false,
                false,
                working_credit,
            ),
        };
        let mut partial_fill = None;
        if working_credit.is_some() && matches!(risk, Err(FinancialErrorV1::BorrowCapacity)) {
            let filled = self.fill_report(event, &next, opportunity, &actual_fees, None)?;
            let cancel_ordinal = self
                .order_ordinal()?
                .0
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
            risk = self.cancel_unfunded_credit_leaves(
                &old,
                &mut next,
                event,
                &mut operations,
                EconomicOrdinalV1(cancel_ordinal),
                false,
            );
            partial_fill = Some(filled);
        }
        if let Err(error) = risk {
            return match error {
                FinancialErrorV1::InvalidInput(reason) => {
                    self.terminate_order(event, old.place.order_id, reason)
                }
                error => match business_error(&error) {
                    Some(reason) => self.terminate_order(event, old.place.order_id, reason),
                    None => Err(error),
                },
            };
        }
        let packet =
            if let Some(key) = credit.or_else(|| quota.map(|base| (old.place.account, base))) {
                self.prepare_quota_order_financial(&operations, key)
            } else {
                self.prepare_order_financial(&operations, FinancialAdmissionV1::ModelProposal)
            };
        let prepared = match packet {
            Ok(value) => value,
            Err(error) => match business_error(&error) {
                Some(reason) => return self.terminate_order(event, old.place.order_id, reason),
                None => return Err(error),
            },
        };
        let terminal_reason = terminate.then_some(if reduce_finished {
            "REDUCE_ONLY_REMAINDER_CANCELED"
        } else if immediate {
            "IMMEDIATE_REMAINDER_CANCELED"
        } else {
            "NO_TRADABLE_REMAINDER"
        });
        let reports = if let Some(filled) = partial_fill {
            vec![
                filled,
                self.terminal_report(event, &next, false, CREDIT_REMAINDER_CANCELED)?,
            ]
        } else {
            vec![self.fill_report(event, &next, opportunity, &actual_fees, terminal_reason)?]
        };
        self.preflight_order_install(reports.len(), operations.len())?;
        self.preflight_order_reports(event.event_id, &reports)?;
        if old.place.tif == OrderTimeInForceV1::Fok
            && let Some(budget) = next.quote_budget
            && budget.remaining()? > 0
        {
            let residual_binding = self
                .order_binding_with_volume(&old, next_volume.as_ref().map(|(_, volume)| volume))?;
            if self.quote_residual_affordable(
                &residual_binding,
                opportunity.role,
                old.place.side,
                budget,
                [opportunity.price_ticks],
            )? {
                return self.terminate_order(
                    event,
                    old.place.order_id,
                    "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY",
                );
            }
        }
        // No liquidity, order or money changes until all native accounting
        // operations (including the actual per-fill fee) have previewed.
        let effects = self.commit_order_financial(prepared)?;
        self.consume_order_operations(operations.len())?;
        self.install_order(handle, next.clone())?;
        // Another order may fill later in this same event. Compare the position
        // with every protected right now, before new inventory can hide a close.
        self.release_closed_protection()?;
        let state = self.order_execution.as_mut().expect("order owner");
        if let Some((key, volume)) = next_volume {
            state
                .fee_rules
                .get_mut(&key)
                .expect("qualified fee scope")
                .1 = volume;
        }
        state.execution_operations.insert(
            (next.place.order_id, report_id),
            Some((financial_operation_id, financial_operation_id)),
        );
        let liquidity = state
            .current_liquidity
            .get_mut(&(opportunity.symbol, opportunity.side))
            .ok_or(FinancialErrorV1::InvalidInput("fill lost shared liquidity"))?;
        liquidity.remaining_lots = liquidity
            .remaining_lots
            .checked_sub(lots)
            .filter(|v| *v >= 0)
            .ok_or(FinancialErrorV1::Overflow)?;
        let mut reports = reports.into_iter();
        self.publish_order_report(event.event_id, reports.next().expect("one fill"), effects)?;
        if let Some(canceled) = reports.next() {
            self.publish_order_report(event.event_id, canceled, empty_effects())?;
        }
        Ok(())
    }

    pub(super) fn terminate_order(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        reason: &'static str,
    ) -> FinancialResult<()> {
        let (handle, old) = self.order_snapshot(id)?;
        if !old.lifecycle.lifecycle().is_working() {
            return Ok(());
        }
        let mut next = old.clone();
        let expired = matches!(
            event.action,
            CarryActionV1::Order(OrderActionV1::Expire { .. })
        );
        if expired {
            next.lifecycle
                .expire_with_ordinal(event_times(event), self.order_ordinal()?)
                .map_err(order_error)?;
        } else {
            next.lifecycle
                .cancel_effective_with_ordinal(event_times(event), self.order_ordinal()?)
                .map_err(order_error)?;
        }
        let (packet, count) = self.prepare_order_reservation(&old, &mut next, event)?;
        // GTD is a standalone clock event. Terminations during matching
        // already refresh the queue after the active cursor closes.
        let queue = if expired
            && self
                .order_execution
                .as_ref()
                .is_some_and(|s| s.liquidity.is_some())
        {
            Some(self.queue_at_reservation(event, &next, false, &packet.preview)?)
        } else {
            None
        };
        let report = self.terminal_report(event, &next, expired, reason)?;
        self.preflight_order_install(1, count)?;
        self.preflight_order_report(event.event_id, &report)?;
        let effects = self.commit_order_financial(packet)?;
        self.consume_order_operations(count)?;
        self.install_order(handle, next.clone())?;
        if let Some(queue) = queue {
            self.order_execution
                .as_mut()
                .expect("orders")
                .liquidity_queue = queue;
        }
        self.emit_order_terminal(event, &next, expired, reason, effects)
    }
}
