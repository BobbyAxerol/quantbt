//! One order, many actual prices, one financial journal/commit. There is no
//! average-price synthetic fill and no order-owned account/PnL state.
use super::{
    emission::empty_effects, metadata::*, okx_derivative_credit::CREDIT_REMAINDER_CANCELED,
    quantities::business_error,
};
use crate::{
    account::{carry::*, native_currency::*, risk::RISK_MAX_PACKET_OPERATIONS_V1},
    orders::{execution_v1::*, lifecycle_v1::*, liquidity_v1::*},
};
use quantbt_domain::ids::OrderHandle;

pub(super) struct DepthFillPolicy {
    pub(super) debit: DepthDebit,
    pub(super) cancel_remainder: Option<&'static str>,
}

#[derive(Clone, Copy)]
pub(super) enum DepthDebit {
    None,
    Book,
    ModeledBarPath {
        symbol: u32,
        epoch: u64,
        sequence: u64,
    },
}

struct StagedLevel {
    order: NativeOrderV1,
    report: OrderReportV1,
    operation_id: u64,
    operation_end: usize,
}

impl CarrySessionV1 {
    /// Returns false on a business rejection or no fill. The native risk packet
    /// counts all finance operations. Over-budget sweeps terminate atomically.
    pub(super) fn fill_depth_order(
        &mut self,
        event: &CarryEventV1,
        handle: OrderHandle,
        old: NativeOrderV1,
        levels: &[BookLevelV1],
        role: OrderLiquidityRoleV1,
        consume_book: bool,
    ) -> FinancialResult<bool> {
        self.fill_depth_order_with_remainder(
            event,
            handle,
            old,
            levels,
            role,
            DepthFillPolicy {
                debit: if consume_book {
                    DepthDebit::Book
                } else {
                    DepthDebit::None
                },
                cancel_remainder: None,
            },
        )
    }

    pub(super) fn fill_depth_order_with_remainder(
        &mut self,
        event: &CarryEventV1,
        handle: OrderHandle,
        old: NativeOrderV1,
        levels: &[BookLevelV1],
        role: OrderLiquidityRoleV1,
        policy: DepthFillPolicy,
    ) -> FinancialResult<bool> {
        let DepthFillPolicy {
            debit,
            cancel_remainder,
        } = policy;
        let consume_book = !matches!(debit, DepthDebit::None);
        let immediate = cancel_remainder.is_some()
            || matches!(
                old.place.tif,
                OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
            );
        let mut next = old.clone();
        let mut operations = Vec::new();
        let mut stages = Vec::new();
        let mut debits = Vec::new();
        let mut staged_volume = None;
        let mut spot_reduction = self.spot_order_reduction_capacity(&old, None)?;
        let reducible = if old.place.reduce_only {
            self.reducible_order_lots(&old)?
        } else {
            i64::MAX
        };
        let start_report = self.order_execution.as_ref().expect("orders").next_report;
        let ordinal = self.order_ordinal()?.0;
        if let Some(id) = old.reservation_id {
            operations.push(self.order_operation(
                0,
                event,
                FinancialOperationKindV1::Release { id },
            )?);
        }
        let lot_capacity = old.remaining_lot_capacity(self.order_binding(&old)?);
        for level in levels {
            if matches!(old.place.style, OrderStyleV1::Limit { price_ticks } if
                (old.place.side == 1 && level.price_ticks > price_ticks) || (old.place.side == -1 && level.price_ticks < price_ticks))
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "depth fill violates accepted limit",
                ));
            }
            let binding = self.order_binding_with_volume(
                &old,
                staged_volume.as_ref().map(|(_, volume)| volume),
            )?;
            if level.price_ticks <= 0
                || level.lots < 0
                || level.price_ticks
                    % self
                        .order_execution
                        .as_ref()
                        .expect("orders")
                        .price_tick_multiples[&old.place.symbol]
                    != 0
                || binding
                    .lower_price_ticks
                    .is_some_and(|p| level.price_ticks < p)
                || binding
                    .upper_price_ticks
                    .is_some_and(|p| level.price_ticks > p)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "depth price/quantity/grid/band",
                ));
            }
            let math = crate::orders::execution_v1::financial::fill_math(
                &binding,
                role,
                old.place.side,
                &self.account.plan,
            )?;
            let price = binding.price_quantum.amount(level.price_ticks)?;
            let used = next.actual_fill_lots - old.actual_fill_lots;
            let bound = level.lots.min(reducible - used).min(lot_capacity - used);
            let mut lots = if let Some(budget) = next.quote_budget {
                math.affordable_lots(budget, bound.max(0), price)?
            } else {
                let step = math.exact_lot_multiple(price)?;
                i64::try_from(next.lifecycle.quantities().leaves)
                    .map_err(|_| FinancialErrorV1::Overflow)?
                    .min(bound.max(0))
                    / step
                    * step
            };
            if let Some((base, capacity)) = spot_reduction {
                lots =
                    math.funded_spot_sell_lots(u32::from(base.0), price, lots, capacity, false)?;
            }
            if lots == 0 {
                continue;
            }
            if operations.len() == RISK_MAX_PACKET_OPERATIONS_V1 {
                return self.reject_depth_packet_operation_limit(event, &old);
            }
            let amounts = math.amounts(lots, price)?;
            let quantity = if let Some(budget) = &mut next.quote_budget {
                let consumed = budget.consumed_by(&amounts)?;
                budget.commit(&amounts)?;
                consumed
            } else {
                lots
            };
            let report_id = start_report
                .checked_add(stages.len() as u64)
                .ok_or(FinancialErrorV1::Capacity)?;
            let revision = next
                .lifecycle
                .current_revision()
                .ok_or(FinancialErrorV1::InvalidInput("depth fill revision"))?
                .id;
            let value = match next.lifecycle.report_mode() {
                ReportModeV1::Incremental => ExecutionValueV1::Incremental {
                    fill: FillIdV1(report_id),
                    quantity: quantity as u64,
                    price_count: level.price_ticks,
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
                        economic_ordinal: Some(EconomicOrdinalV1(
                            ordinal
                                .checked_add(stages.len() as u64)
                                .ok_or(FinancialErrorV1::Overflow)?,
                        )),
                        value,
                    },
                    ReportAdmissionV1::Original,
                )
                .map_err(order_error)?;
            next.actual_fill_lots = next
                .actual_fill_lots
                .checked_add(lots)
                .ok_or(FinancialErrorV1::Overflow)?;
            let id = self
                .order_execution
                .as_ref()
                .expect("orders")
                .next_operation
                .checked_add(operations.len() as u64)
                .ok_or(FinancialErrorV1::Capacity)?;
            let mut fill = crate::orders::execution_v1::financial::fill_operation(
                &binding,
                role,
                &self.account.plan,
                old.place.account,
                lots * i64::from(old.place.side),
                level.price_ticks,
                id,
                event.economic_at,
            )?;
            self.bind_order_position_fill(&old, &mut fill)?;
            fill.available_at = event.available_at;
            fill.causation_id = Some(event.event_id);
            fill.correlation_id = old.place.order_id;
            if let Some((_, capacity)) = &mut spot_reduction
                && let Some(((_, base), debit)) = fill.spot_reduction_debit()
            {
                *capacity += super::quantities::spot_base_rebate(&fill, base) - debit;
            }
            let opportunity = OrderOpportunityV1 {
                liquidity_id: event.event_id,
                symbol: old.place.symbol,
                side: old.place.side,
                price_ticks: level.price_ticks,
                lots,
                role,
                maximum_age_ns: 0,
            };
            let mut report = self.fill_report(event, &next, &opportunity, &fill.fees, None)?;
            report.report_id = report_id;
            operations.push(fill);
            stages.push(StagedLevel {
                order: next.clone(),
                report,
                operation_id: id,
                operation_end: operations.len(),
            });
            if consume_book {
                debits.push(LiquidityConsumptionV1 {
                    symbol: old.place.symbol,
                    book_side: -old.place.side,
                    price_ticks: level.price_ticks,
                    lots,
                });
            }
            if let Some((_, volume)) = &mut staged_volume {
                volume.commit_execution(
                    volume.next_execution_ordinal(),
                    amounts.notional_count,
                    || Ok(()),
                )?;
            } else {
                staged_volume = self.prepare_fee_volume(&old, amounts.notional_count)?;
            }
            if !next.lifecycle.lifecycle().is_working()
                || next.actual_fill_lots - old.actual_fill_lots == reducible
            {
                break;
            }
        }
        let incomplete = next.lifecycle.lifecycle().is_working();
        let mut fok_incomplete = old.place.tif == OrderTimeInForceV1::Fok && incomplete;
        if fok_incomplete
            && !stages.is_empty()
            && let Some(budget) = next.quote_budget
        {
            let binding = self.order_binding_with_volume(
                &old,
                staged_volume.as_ref().map(|(_, volume)| volume),
            )?;
            // Test affordability independently of consumed depth and the
            // remaining per-order lot cap. Both can block affordable lots.
            fok_incomplete = self.quote_residual_affordable(
                &binding,
                role,
                old.place.side,
                budget,
                levels.iter().map(|level| level.price_ticks),
            )?;
        }
        if stages.is_empty() || fok_incomplete {
            if immediate || reducible == 0 {
                self.terminate_order(
                    event,
                    old.place.order_id,
                    cancel_remainder.unwrap_or(if old.place.tif == OrderTimeInForceV1::Fok {
                        "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
                    } else {
                        "NO_TRADABLE_REMAINDER"
                    }),
                )?;
            }
            return Ok(false);
        }
        let exhausted = match spot_reduction {
            Some(capacity) if incomplete && !immediate => self.spot_maker_exhausted(
                &next,
                capacity,
                staged_volume.as_ref().map(|(_, volume)| volume),
            )?,
            Some((_, capacity)) => capacity == 0,
            None => next.actual_fill_lots - old.actual_fill_lots == reducible,
        };
        // A print cannot spend inventory held by a pending IOC/FOK, but
        // only a settled reduction can retire the standing maker's leaves.
        let reduce_done = exhausted
            && !(matches!(
                &event.action,
                CarryActionV1::Order(OrderActionV1::LiquidityPrint { .. })
            ) && self.temporarily_limited_maker(&old)?);
        let cap_reached = next.quote_budget.is_some()
            && next.actual_fill_lots - old.actual_fill_lots == lot_capacity;
        let terminal = incomplete && (immediate || reduce_done || cap_reached);
        if terminal {
            next.lifecycle
                .cancel_effective_with_ordinal(
                    event_times(event),
                    EconomicOrdinalV1(
                        ordinal
                            .checked_add(stages.len() as u64)
                            .ok_or(FinancialErrorV1::Overflow)?,
                    ),
                )
                .map_err(order_error)?;
            let last = stages.last_mut().expect("stages");
            last.order = next.clone();
            let q = next.lifecycle.quantities();
            last.report.working_count =
                i64::try_from(q.working).map_err(|_| FinancialErrorV1::Overflow)?;
            last.report.terminal_unfilled_count =
                i64::try_from(q.terminal_remainder).map_err(|_| FinancialErrorV1::Overflow)?;
            last.report.reason = Some(cancel_remainder.unwrap_or(if reduce_done {
                "REDUCE_ONLY_REMAINDER_CANCELED"
            } else if immediate {
                "IMMEDIATE_REMAINDER_CANCELED"
            } else {
                "NO_TRADABLE_REMAINDER"
            }));
        }
        let before_credit = operations.len();
        let credit = match self.attach_okx_derivative_credit(&old, event, &mut operations, 0) {
            Ok(value) => value,
            Err(error) => return self.depth_business_rejection(event, &old, error),
        };
        let offset = operations.len() - before_credit;
        if operations.len() > RISK_MAX_PACKET_OPERATIONS_V1 {
            return self.reject_depth_packet_operation_limit(event, &old);
        }
        for stage in &mut stages {
            stage.operation_end += offset;
            stage.operation_id = operations[stage.operation_end - 1].operation_id;
        }
        next.reservation_id = None;
        let mut working_credit = None;
        if next.lifecycle.lifecycle().is_working() {
            let mut resources = self.order_required_resources_after_fill(
                &next,
                event,
                &operations,
                staged_volume.as_ref().map(|(_, volume)| volume),
                None,
            )?;
            working_credit =
                match self.derivative_credit_remainder(&next, &operations, &mut resources) {
                    Ok(value) => value,
                    Err(error) => return self.depth_business_rejection(event, &old, error),
                };
            if !resources.is_empty() {
                if operations.len() == RISK_MAX_PACKET_OPERATIONS_V1 {
                    return self.reject_depth_packet_operation_limit(event, &old);
                }
                let reserve = self.order_operation(
                    operations.len() as u64,
                    event,
                    FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                        id: self
                            .order_execution
                            .as_ref()
                            .expect("orders")
                            .next_operation
                            + operations.len() as u64,
                        account: old.place.account,
                        parent_id: old.place.task_id,
                        package_id: 0,
                        remaining: resources,
                    }),
                )?;
                next.reservation_id = Some(reserve.operation_id);
                operations.push(reserve);
            }
        }
        let mut risk = if matches!(&event.action, CarryActionV1::Order(
            OrderActionV1::ModeledBarProtectionVisitV1 {
                action: ModeledBarProtectionActionV1::MaintenanceMatch { order_id, .. }, ..
            }) if *order_id == old.place.order_id)
        {
            self.check_modeled_maintenance_risk(&old, &operations, event.available_at)
        } else if working_credit.is_some() {
            self.check_order_risk_inner(
                &old,
                &operations,
                event.available_at,
                true,
                false,
                working_credit,
            )
        } else {
            self.check_depth_order_risk(&old, &operations, self.modeled_order_risk_clocks(event)?)
        };
        let mut remainder = None;
        if working_credit.is_some() && matches!(risk, Err(FinancialErrorV1::BorrowCapacity)) {
            let cancel_ordinal = ordinal
                .checked_add(stages.len() as u64)
                .ok_or(FinancialErrorV1::Overflow)?;
            risk = self.cancel_unfunded_credit_leaves(
                &old,
                &mut next,
                event,
                &mut operations,
                EconomicOrdinalV1(cancel_ordinal),
                true,
            );
            if risk.is_ok() {
                remainder =
                    Some(self.terminal_report(event, &next, false, CREDIT_REMAINDER_CANCELED)?);
            }
        }
        if let Err(error) = risk {
            return match error {
                FinancialErrorV1::InvalidInput(reason) => {
                    self.terminate_order(event, old.place.order_id, reason)?;
                    Ok(false)
                }
                error => self.depth_business_rejection(event, &old, error),
            };
        }
        let prepared = match self.prepare_order_financial_observed(
            &operations,
            FinancialAdmissionV1::ModelProposal,
            credit,
        ) {
            Ok(value) => value,
            Err(error) => return self.depth_business_rejection(event, &old, error),
        };
        let mut reports: Vec<_> = stages.iter().map(|stage| stage.report.clone()).collect();
        reports.extend(remainder.iter().cloned());
        self.preflight_order_install(reports.len(), operations.len())?;
        self.preflight_order_reports(event.event_id, &reports)?;
        // Coalesce journal facts (first before, final after) for each delivered
        // fill. This never reruns money math and includes release/re-reservation.
        let mut first = 0;
        let mut effects = Vec::with_capacity(stages.len());
        for (index, stage) in stages.iter().enumerate() {
            let end = if index + 1 == stages.len() {
                operations.len()
            } else {
                stage.operation_end
            };
            effects.push(coalesce(&prepared.operation_effects[first..end]));
            first = end;
        }
        if consume_book {
            let mut book = self
                .order_execution
                .as_mut()
                .expect("orders")
                .liquidity
                .take()
                .expect("book");
            let plan = match debit {
                DepthDebit::Book => book.preview_consumption(&debits, event.available_at),
                DepthDebit::ModeledBarPath {
                    symbol,
                    epoch,
                    sequence,
                } => book.preview_modeled_bar_path_consumption(
                    &debits,
                    symbol,
                    epoch,
                    sequence,
                    event.available_at,
                ),
                DepthDebit::None => unreachable!("no book debit"),
            };
            let result = match plan {
                Ok(plan) => book.commit_consumption(plan, || self.commit_order_financial(prepared)),
                Err(error) => Err(error),
            };
            self.order_execution.as_mut().expect("orders").liquidity = Some(book);
            result?;
        } else {
            self.commit_order_financial(prepared)?;
        }
        self.consume_order_operations(operations.len())?;
        self.install_order(handle, next)?;
        // Another order may fill later in this same event. Compare the position
        // with every protected right now, before new inventory can hide a close.
        self.release_closed_protection()?;
        let state = self.order_execution.as_mut().expect("orders");
        if let Some((key, volume)) = staged_volume {
            state.fee_rules.get_mut(&key).expect("fee scope").1 = volume;
        }
        for (stage, effect) in stages.into_iter().zip(effects) {
            self.order_execution
                .as_mut()
                .expect("orders")
                .execution_operations
                .insert(
                    (old.place.order_id, stage.report.report_id),
                    Some((stage.operation_id, stage.operation_id)),
                );
            self.publish_order_report(event.event_id, stage.report, effect)?;
        }
        if let Some(canceled) = remainder {
            self.publish_order_report(event.event_id, canceled, empty_effects())?;
        }
        Ok(true)
    }

    pub(in crate::account::carry) fn validate_modeled_quote_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let Some(state) = &self.order_execution else {
            return Ok(());
        };
        // Cancel-all definition changes never migrate working orders. A
        // historical terminal order, however, can have a different lot cap.
        let original_definitions = state.definition_history.len() == state.bindings.len();
        for (_, order) in state.orders.iter() {
            let Some(budget) = order.quote_budget else {
                continue;
            };
            let binding = self.order_binding(order)?;
            if self.mode == FinancialAdmissionV1::ModelProposal
                && ((order.lifecycle.lifecycle().is_working()
                    && order.actual_fill_lots >= binding.maximum_lots)
                    || (original_definitions && order.actual_fill_lots > binding.maximum_lots))
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "modeled quote order checkpoint violates lot cap",
                ));
            }
            // Only the original fee and definition tables can disprove FOK dust.
            if order.place.tif != OrderTimeInForceV1::Fok
                || order.actual_fill_lots == 0
                || !state.fee_rules.is_empty()
                || !original_definitions
                || budget.remaining()? == 0
            {
                continue;
            }
            for id in state
                .report_ids_by_order
                .get(&order.place.order_id)
                .into_iter()
                .flatten()
            {
                let entry = &state.reports[id];
                let report = &entry.report;
                let opportunity = self.economic.get(&entry.cause).is_some_and(|event| {
                    matches!(
                        event.action,
                        CarryActionV1::Order(OrderActionV1::Match { .. })
                    )
                });
                if report.kind == OrderReportKindV1::Filled
                    && (state.liquidity.is_some() || opportunity)
                    && let (Some(role), Some(ticks)) =
                        (report.liquidity_role, report.fill_price_ticks)
                    && self.quote_residual_affordable(
                        binding,
                        role,
                        order.place.side,
                        budget,
                        [ticks],
                    )?
                {
                    return Err(FinancialErrorV1::InvalidInput(if opportunity {
                        "opportunity quote FOK checkpoint has affordable residue"
                    } else {
                        "depth quote FOK checkpoint has affordable residue"
                    }));
                }
            }
        }
        Ok(())
    }

    fn reject_depth_packet_operation_limit(
        &mut self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
    ) -> FinancialResult<bool> {
        self.terminate_order(event, order.place.order_id, "DEPTH_PACKET_OPERATION_LIMIT")?;
        Ok(false)
    }

    fn depth_business_rejection(
        &mut self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
        error: FinancialErrorV1,
    ) -> FinancialResult<bool> {
        if let Some(reason) = business_error(&error) {
            self.terminate_order(event, order.place.order_id, reason)?;
            Ok(false)
        } else {
            Err(error)
        }
    }
}

fn coalesce(rows: &[(u64, FinancialEffectsV1)]) -> FinancialEffectsV1 {
    let mut output = empty_effects();
    for (_, effects) in rows {
        for effect in &effects.balances {
            if let Some(old) = output.balances.iter_mut().find(|old| old.key == effect.key) {
                old.after = effect.after;
            } else {
                output.balances.push(*effect);
            }
        }
        for effect in &effects.positions {
            if let Some(old) = output
                .positions
                .iter_mut()
                .find(|old| old.key == effect.key)
            {
                old.after = effect.after;
            } else {
                output.positions.push(*effect);
            }
        }
    }
    output.balances.retain(|row| row.before != row.after);
    output.positions.retain(|row| row.before != row.after);
    output
}
