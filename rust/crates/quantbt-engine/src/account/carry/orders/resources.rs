//! Reserve native debits under the declared fill-price/per-fill-fee bound.
//! Financial preview, not an order-side currency conversion, determines debits.
use super::financial::{PreparedOrderFinancialV1, required_spending};
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::{effective_rules::CommittedFeeVolumeV1, *},
};
use quantbt_domain::ids::OrderHandle;

mod linear;
mod pending_basis;

type RaisedClosesV1 = Vec<(OrderHandle, NativeOrderV1)>;

#[derive(Clone, Copy)]
enum ReservationProjectionV1<'a> {
    Ordinary(Option<&'a CommittedFeeVolumeV1>),
    CorrectionGroup(Option<&'a [FinancialOperationV1]>),
    SpotReductionCorrection,
    LiabilityLimit(i128),
}

impl CarrySessionV1 {
    /// Conservative per-fill fee/rounding bound: every tradable exact lattice
    /// block can be a separate fill. Rebates cannot fund an acceptance reserve.
    pub(super) fn order_required_resources(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        self.order_required_resources_after(order, event, &[])
    }

    pub(super) fn order_required_resources_after(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        prefix: &[FinancialOperationV1],
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        self.order_required_resources_after_fill(order, event, prefix, None, None)
    }

    // The execution is priced before it earns volume. Its leaves belong to
    // the next execution, using only volume staged in this atomic preview.
    pub(super) fn order_required_resources_after_fill(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        prefix: &[FinancialOperationV1],
        volume: Option<&CommittedFeeVolumeV1>,
        arriving: Option<&NativeOrderV1>,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        let clocks = (event.economic_at, event.available_at);
        let project = |path: &[FinancialOperationV1]| {
            self.order_required_resources_at_prefix(
                order,
                clocks,
                path,
                ReservationProjectionV1::Ordinary(volume),
            )
        };
        let mut required = project(prefix)?;
        if order.place.reduce_only && self.mode == FinancialAdmissionV1::ModelProposal {
            self.cover_pending_basis(order, arriving, clocks, prefix, &mut required, project)?;
        }
        Ok(required)
    }

    pub(super) fn order_required_resources_after_group(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        corrections: &[FinancialOperationV1],
        batch_adjustments: Option<&[FinancialOperationV1]>,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        self.order_required_resources_at_prefix(
            order,
            (event.economic_at, event.available_at),
            corrections,
            ReservationProjectionV1::CorrectionGroup(batch_adjustments),
        )
    }

    pub(super) fn order_required_resources_after_spot_reduction_correction(
        &self,
        order: &NativeOrderV1,
        event: &CarryEventV1,
        correction: &FinancialOperationV1,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        self.order_required_resources_at_prefix(
            order,
            (event.economic_at, event.available_at),
            std::slice::from_ref(correction),
            ReservationProjectionV1::SpotReductionCorrection,
        )
    }

    pub(super) fn reduced_spot_resources(
        &self,
        order: &NativeOrderV1,
        at: i64,
        capacity: i128,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        self.order_required_resources_at_prefix(
            order,
            (at, at),
            &[],
            ReservationProjectionV1::LiabilityLimit(capacity),
        )
    }

    pub(super) fn order_required_resources_at(
        &self,
        order: &NativeOrderV1,
        at: i64,
        prefix: &[FinancialOperationV1],
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        self.order_required_resources_at_prefix(
            order,
            (at, at),
            prefix,
            ReservationProjectionV1::Ordinary(None),
        )
    }

    fn order_required_resources_at_prefix(
        &self,
        order: &NativeOrderV1,
        (economic_at, available_at): (i64, i64),
        prefix: &[FinancialOperationV1],
        projection: ReservationProjectionV1<'_>,
    ) -> FinancialResult<Vec<ResourceAmountV1>> {
        let grouped = matches!(projection, ReservationProjectionV1::CorrectionGroup(_));
        let prior = match projection {
            ReservationProjectionV1::CorrectionGroup(Some(adjustments)) => adjustments,
            _ => &[],
        };
        let volume = match projection {
            ReservationProjectionV1::Ordinary(volume) => volume,
            _ => None,
        };
        let binding = self.order_binding_with_volume(order, volume)?;
        let ticks = order.reserve_price_ticks;
        let mut worst = std::collections::BTreeMap::new();
        let inherited = if !grouped
            && prefix
                .iter()
                .any(|op| matches!(op.kind, FinancialOperationKindV1::Correction { .. }))
        {
            self.correction_account()?
        } else {
            None
        };
        let account = inherited.as_ref().unwrap_or(&self.account);
        let ordinary = |operations: &[FinancialOperationV1]| {
            let preview = account.preview_batch(
                operations,
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )?;
            if inherited.is_some() {
                self.local_correction_preview(account, preview)
            } else {
                Ok(preview)
            }
        };
        let preview = if grouped {
            self.prepare_order_correction_group(prefix, prior)?.preview
        } else {
            ordinary(prefix)?
        };
        let before = preview.effects(&self.account)?;
        let mut spot_reduction =
            self.spot_order_reduction_capacity(order, Some((&preview, &before)))?;
        if let ReservationProjectionV1::LiabilityLimit(limit) = projection
            && let Some((_, capacity)) = &mut spot_reduction
        {
            *capacity = (*capacity).min(limit);
        }
        if matches!(
            projection,
            ReservationProjectionV1::CorrectionGroup(Some(_))
        ) && let Some((base, capacity)) = &mut spot_reduction
        {
            let key = (order.place.account, *base);
            let balance = before
                .balances
                .iter()
                .find(|row| row.key == key)
                .map(|row| row.after)
                .or_else(|| self.account.state().balances.get(&key).copied())
                .unwrap_or_default();
            // Earlier legs have already earmarked part of the settled base.
            // An additional leg cannot promise the same base behind debt.
            let unreserved = balance.settled_liquid_inventory() - i128::from(balance.reserved);
            *capacity = (*capacity).min(unreserved.max(0));
        }
        let projected_position = match binding.kind {
            OrderInstrumentKindV1::Position { instrument } => {
                let side = self.hedge_order_side(order.place.order_id)?;
                let key = position_key_v1(order.place.account, instrument, side)?;
                let position = before
                    .positions
                    .iter()
                    .find(|row| row.key == key)
                    .map(|row| row.after)
                    .or_else(|| self.account.state().positions.get(&key).copied())
                    .unwrap_or_default();
                Some((instrument, key, position))
            }
            OrderInstrumentKindV1::Spot { .. } => None,
        };
        let futures_close = match projected_position {
            Some((instrument, key, position))
                if self.mode == FinancialAdmissionV1::ModelProposal
                    && position.lots.signum() == -i64::from(order.place.side)
                    && matches!(
                        self.account.plan.instruments[instrument.0 as usize].product,
                        FinancialProductV1::Linear | FinancialProductV1::Inverse
                    ) =>
            {
                let cash_ticks = if order.place.side == -1 {
                    self.lowest_sell_ticks(order, &binding)?
                } else {
                    ticks
                };
                let definition = &self.account.plan.instruments[instrument.0 as usize];
                let price = binding.price_quantum.amount(cash_ticks)?;
                let basis = preview.projected_basis(&self.account, key)?;
                basis.map(|basis| linear::FuturesCloseCashBound {
                    definition,
                    inventory: position.lots,
                    basis,
                    price,
                    currency: &self.account.plan.currencies[definition.settlement.0 as usize],
                })
            }
            _ => None,
        };
        let cap = if order.place.reduce_only {
            match projected_position {
                Some((_, _, position))
                    if position.lots.signum() == -i64::from(order.place.side) =>
                {
                    position
                        .lots
                        .checked_abs()
                        .ok_or(FinancialErrorV1::Overflow)?
                }
                Some(_) => 0,
                None => binding.maximum_lots,
            }
        } else {
            binding.maximum_lots
        };
        let roles: &[_] = if matches!(
            projection,
            ReservationProjectionV1::Ordinary(_) | ReservationProjectionV1::LiabilityLimit(_)
        ) && self.reserves_as_working_maker(order)?
        {
            &[OrderLiquidityRoleV1::Maker]
        } else {
            &[OrderLiquidityRoleV1::Maker, OrderLiquidityRoleV1::Taker]
        };
        for &role in roles {
            let math = crate::orders::execution_v1::financial::fill_math(
                &binding,
                role,
                order.place.side,
                &self.account.plan,
            )?;
            let price = binding.price_quantum.amount(ticks)?;
            let mut lots = self.demand_lots_with_binding(order, &binding, ticks, role, cap)?;
            if let Some((base, capacity)) = spot_reduction {
                let funded =
                    math.funded_spot_sell_lots(u32::from(base.0), price, lots, capacity, true)?;
                // When repairing a deficit, accepting a clipped hold would
                // leave the replacement itself underfunded. Require the
                // full remaining principal and split fee bound for each role.
                if prefix.is_empty()
                    && matches!(projection, ReservationProjectionV1::Ordinary(_))
                    && self
                        .account
                        .state()
                        .balances
                        .get(&(order.place.account, base))
                        .is_some_and(|balance| {
                            balance.available < 0
                                || (order.reservation_id.is_some()
                                    && balance.settled_liquid_inventory()
                                        < i128::from(balance.reserved))
                        })
                    && u64::try_from(funded).ok() != Some(order.lifecycle.quantities().working)
                {
                    return Err(FinancialErrorV1::InsufficientSpendable);
                }
                if !matches!(
                    projection,
                    ReservationProjectionV1::Ordinary(_)
                        | ReservationProjectionV1::LiabilityLimit(_)
                ) {
                    let working = i64::try_from(order.lifecycle.quantities().working)
                        .map_err(|_| FinancialErrorV1::Overflow)?;
                    if lots != working {
                        return Err(FinancialErrorV1::InvalidInput(if grouped {
                            "recorded correction group has off-grid working spot remainder"
                        } else {
                            "working spot correction has off-grid working spot remainder"
                        }));
                    }
                    if funded != working {
                        return Err(FinancialErrorV1::InvalidInput(if grouped {
                            "recorded correction group exceeds owned working spot inventory"
                        } else {
                            "working spot correction exceeds owned working spot inventory"
                        }));
                    }
                }
                lots = funded;
            }
            if lots == 0 {
                continue;
            }
            let fee_price = if math.inverse_notional {
                binding
                    .price_quantum
                    .amount(self.inverse_fee_ticks(order, &binding)?)?
            } else {
                price
            };
            let fee_bounds = math.split_fee_debit_bounds(lots, fee_price)?;
            let mut op = crate::orders::execution_v1::financial::fill_operation(
                &binding,
                role,
                &self.account.plan,
                order.place.account,
                lots * i64::from(order.place.side),
                ticks,
                self.order_execution
                    .as_ref()
                    .expect("order owner")
                    .next_operation
                    .checked_add((prefix.len() + prior.len()) as u64)
                    .ok_or(FinancialErrorV1::Overflow)?,
                economic_at,
            )?;
            self.bind_order_position_fill(order, &mut op)?;
            op.available_at = available_at;
            // Project futures settlement at its adverse eligible price.
            // Fees retain their independent upper price and split bound.
            if let (
                Some(close),
                FinancialOperationKindV1::PositionFill { price, .. }
                | FinancialOperationKindV1::PositionFillBySide { price, .. },
            ) = (&futures_close, &mut op.kind)
            {
                *price = close.price;
            }
            for (fee, (_, bound)) in op.fees.iter_mut().zip(fee_bounds) {
                fee.count = fee.count.max(0).max(bound);
            }
            // RecordedFact is a noncommitting calculation here: the proposed
            // reservation below still has to pass ModelProposal spendability.
            let preview = if grouped {
                let group = self.prepare_order_correction_group(prefix, prior)?;
                self.account
                    .probe_after_correction_group(group.preview, op)?
            } else {
                let mut operations = prefix.to_vec();
                operations.push(op);
                ordinary(&operations)?
            };
            let mut effects = preview.effects(&self.account)?;
            // A suffix can bring a touched balance back to its original value;
            // the whole preview then omits it. Restore that key before taking
            // the prefix-relative delta, otherwise receipts could hide debits.
            for old in &before.balances {
                if !effects.balances.iter().any(|row| row.key == old.key) {
                    effects.balances.push(FinancialBalanceEffectV1 {
                        key: old.key,
                        before: old.before,
                        after: old.before,
                    });
                }
            }
            for effect in &mut effects.balances {
                if let Some(value) = before.balances.iter().find(|old| old.key == effect.key) {
                    effect.before = value.after;
                }
            }
            let mut spending = required_spending(&effects)?;
            if let Some(close) = &futures_close {
                let correction = close.extra_for_partitions(lots)?;
                if correction > 0 {
                    let currency = close.definition.settlement;
                    let already_projected = effects
                        .balances
                        .iter()
                        .find(|effect| effect.key == (order.place.account, currency))
                        .map_or(0, |effect| {
                            i128::from(effect.before.available) - i128::from(effect.after.available)
                        });
                    let count = i64::try_from((already_projected + i128::from(correction)).max(0))
                        .map_err(|_| FinancialErrorV1::Overflow)?;
                    if let Some(amount) = spending.iter_mut().find(|a| a.currency == currency) {
                        amount.count = count;
                    } else if count > 0 {
                        spending.push(ResourceAmountV1 { currency, count });
                    }
                }
            }
            if math.quote_principal_sign < 0 {
                let extra = math
                    .split_quote_principal_debit_bound(lots, price)?
                    .checked_sub(math.amounts(lots, price)?.notional_count)
                    .filter(|value| *value >= 0)
                    .ok_or(FinancialErrorV1::Overflow)?;
                if extra > 0 {
                    let currency = quantbt_domain::ids::CurrencyId(
                        u16::try_from(math.quote_currency)
                            .map_err(|_| FinancialErrorV1::UnknownCurrency)?,
                    );
                    if let Some(amount) = spending
                        .iter_mut()
                        .find(|amount| amount.currency == currency)
                    {
                        amount.count = amount
                            .count
                            .checked_add(extra)
                            .ok_or(FinancialErrorV1::Overflow)?;
                    } else {
                        spending.push(ResourceAmountV1 {
                            currency,
                            count: extra,
                        });
                    }
                }
            }
            for amount in spending {
                worst
                    .entry(amount.currency)
                    .and_modify(|value: &mut i64| *value = (*value).max(amount.count))
                    .or_insert(amount.count);
            }
        }
        if let Some(budget) = order.quote_budget
            && budget.mode == crate::orders::budget_v1::OrderQuoteBudgetModeV1::FeeInclusive
            && let OrderInstrumentKindV1::Spot { quote, .. } = binding.kind
            && order.place.side == 1
            && let Some(value) = worst.get_mut(&quote)
        {
            *value = (*value).min(budget.remaining()?);
        }
        Ok(worst
            .into_iter()
            .map(|(currency, count)| ResourceAmountV1 { currency, count })
            .collect())
    }

    fn reserves_as_working_maker(&self, order: &NativeOrderV1) -> FinancialResult<bool> {
        let Some(state) = self
            .order_execution
            .as_ref()
            .filter(|state| state.liquidity.is_some())
        else {
            return Ok(false);
        };
        if order.place.tif != OrderTimeInForceV1::Gtc
            || (self.okx_derivative_credit_order(order)?.is_none() && !self.pooled_depth_gtc(order))
        {
            return Ok(false);
        }
        if order.place.post_only {
            return Ok(true);
        }
        if state.liquidity_arrivals.contains(&order.place.order_id) {
            return Ok(false);
        }
        // A retaining amendment has the same priority as the installed
        // revision. A new arrival or a replacement can still take at entry.
        let id = i64::try_from(order.place.order_id)
            .map_err(|_| FinancialErrorV1::InvalidInput("order ID"))?;
        let installed = state
            .aliases
            .resolve(id)
            .and_then(|handle| state.orders.get(handle))
            .and_then(|old| old.lifecycle.current_revision());
        Ok(installed
            .zip(order.lifecycle.current_revision())
            .is_some_and(|(old, next)| old.priority == next.priority))
    }

    /// Release/re-reserve is one financial journal. Failed amendment therefore
    /// retains its original reserve and working revision in the live owner.
    pub(super) fn prepare_order_reservation(
        &self,
        old: &NativeOrderV1,
        new: &mut NativeOrderV1,
        event: &CarryEventV1,
    ) -> FinancialResult<(PreparedOrderFinancialV1, usize)> {
        let operations = self.order_reservation_operations(old, new, event)?;
        let count = operations.len();
        let packet =
            self.prepare_order_financial(&operations, FinancialAdmissionV1::ModelProposal)?;
        Ok((packet, count))
    }

    /// Reserve for an accepted placement or amendment. An addition can raise
    /// the average entry under a close that is already working, so it must also
    /// fund that close's larger debit. Both commit together or neither does.
    pub(super) fn prepare_admission_reservation(
        &self,
        old: &NativeOrderV1,
        new: &mut NativeOrderV1,
        event: &CarryEventV1,
    ) -> FinancialResult<(PreparedOrderFinancialV1, usize, RaisedClosesV1)> {
        let mut operations = self.order_reservation_operations(old, new, event)?;
        let raised = self.cover_working_closes(new, event, &mut operations)?;
        let count = operations.len();
        let packet =
            self.prepare_order_financial(&operations, FinancialAdmissionV1::ModelProposal)?;
        Ok((packet, count, raised))
    }

    fn cover_working_closes(
        &self,
        addition: &NativeOrderV1,
        event: &CarryEventV1,
        operations: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<RaisedClosesV1> {
        let state = self.order_execution.as_ref().expect("order owner");
        let mut raised = Vec::new();
        if addition.place.reduce_only
            || !addition.lifecycle.lifecycle().is_working()
            || state.risk.is_none()
            || self.mode != FinancialAdmissionV1::ModelProposal
        {
            return Ok(raised);
        }
        // Matching is symbol-local, but two symbols may move the same
        // position basis. Use the same scope as cover_pending_basis.
        let position = match self.order_binding(addition)?.kind {
            OrderInstrumentKindV1::Position { instrument } => {
                Some((instrument, self.hedge_order_side(addition.place.order_id)?))
            }
            OrderInstrumentKindV1::Spot { .. } => None,
        };
        for handle in state.indexes.active_priority_iter() {
            let close = state
                .orders
                .get(handle)
                .ok_or(FinancialErrorV1::InvalidInput("stale order risk index"))?;
            // Only a hold this engine sized for the whole close is resized. An
            // unreserved maintenance slice is checked when it executes.
            if !close.place.reduce_only
                || close.place.account != addition.place.account
                || close.place.side != -addition.place.side
                || !close.lifecycle.lifecycle().is_working()
                || self.unreserved_mandate_slice(close)
            {
                continue;
            }
            if let Some((instrument, side)) = position {
                if self.order_binding(close)?.kind
                    != (OrderInstrumentKindV1::Position { instrument })
                    || self.hedge_order_side(close.place.order_id)? != side
                {
                    continue;
                }
            } else if close.place.symbol != addition.place.symbol {
                continue;
            }
            // Venue credit can carry this debit instead of a full hold.
            if self.okx_derivative_credit_order(close)?.is_some() {
                continue;
            }
            let held = close
                .reservation_id
                .and_then(|id| self.account.state().reservations.get(&id))
                .map(|hold| hold.remaining.clone())
                .unwrap_or_default();
            let current = self.order_required_resources(close, event)?;
            let next =
                self.order_required_resources_after_fill(close, event, &[], None, Some(addition))?;
            let count = |rows: &[ResourceAmountV1], currency| {
                rows.iter()
                    .find(|row| row.currency == currency)
                    .map_or(0, |row| row.count)
            };
            // Raise only what this addition causes. A hold that already
            // trails its bound for another reason keeps its own rules.
            let mut target = held.clone();
            let mut changed = false;
            for row in &next {
                let extra = row
                    .count
                    .checked_sub(count(&current, row.currency).max(count(&held, row.currency)))
                    .ok_or(FinancialErrorV1::Overflow)?;
                if extra <= 0 {
                    continue;
                }
                changed = true;
                match target.iter_mut().find(|r| r.currency == row.currency) {
                    Some(slot) => {
                        slot.count = slot
                            .count
                            .checked_add(extra)
                            .ok_or(FinancialErrorV1::Overflow)?;
                    }
                    None => target.push(ResourceAmountV1 {
                        currency: row.currency,
                        count: extra,
                    }),
                }
            }
            if !changed {
                continue;
            }
            target.sort_by_key(|row| row.currency);
            let mut close = close.clone();
            if let Some(id) = close.reservation_id {
                operations.push(self.order_operation(
                    operations.len() as u64,
                    event,
                    FinancialOperationKindV1::Release { id },
                )?);
            }
            let id = state
                .next_operation
                .checked_add(operations.len() as u64)
                .ok_or(FinancialErrorV1::Overflow)?;
            operations.push(self.order_operation(
                operations.len() as u64,
                event,
                FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                    id,
                    account: close.place.account,
                    parent_id: close.place.task_id,
                    package_id: 0,
                    remaining: target,
                }),
            )?);
            close.reservation_id = Some(id);
            raised.push((handle, close));
        }
        Ok(raised)
    }

    fn order_reservation_operations(
        &self,
        old: &NativeOrderV1,
        new: &mut NativeOrderV1,
        event: &CarryEventV1,
    ) -> FinancialResult<Vec<FinancialOperationV1>> {
        let mut operations = Vec::new();
        if let Some(id) = old.reservation_id {
            operations.push(self.order_operation(
                operations.len() as u64,
                event,
                FinancialOperationKindV1::Release { id },
            )?);
        }
        let remaining = if new.lifecycle.lifecycle().is_working() {
            let required = self.order_required_resources(new, event)?;
            if let Some(base) = self.order_quota_base(new)? {
                self.order_quota_reservation(
                    new,
                    base,
                    required,
                    self.order_quota_available(old, base)?,
                    0,
                    event.available_at,
                )?
            } else if let Some(key) = self.okx_derivative_credit_order(new)? {
                let available = self.okx_derivative_reservable(old, key)?;
                required
                    .into_iter()
                    .filter_map(|mut amount| {
                        if amount.currency == key.1 {
                            amount.count = amount.count.min(available.max(0));
                        }
                        (amount.count > 0).then_some(amount)
                    })
                    .collect()
            } else {
                required
            }
        } else {
            vec![]
        };
        new.reservation_id = None;
        if !remaining.is_empty() {
            let id = self
                .order_execution
                .as_ref()
                .expect("order owner")
                .next_operation
                .checked_add(operations.len() as u64)
                .ok_or(FinancialErrorV1::Overflow)?;
            let reservation = FinancialReservationV1 {
                id,
                account: new.place.account,
                parent_id: new.place.task_id,
                package_id: 0,
                remaining,
            };
            operations.push(self.order_operation(
                operations.len() as u64,
                event,
                FinancialOperationKindV1::Reserve(reservation),
            )?);
            new.reservation_id = Some(id);
        }
        Ok(operations)
    }
}
