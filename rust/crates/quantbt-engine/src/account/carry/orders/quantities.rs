//! Integer quantities and modeled eligibility; no financial posting or margins.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        budget_v1::OrderQuoteBudgetV1,
        execution_v1::{effective_rules::CommittedFeeVolumeV1, *},
    },
};
use quantbt_domain::ids::CurrencyId;

pub(super) use crate::account::native_currency::reduction_fits;

impl NativeOrderV1 {
    // Lifecycle leaves for quote demand are money, not lots. A new print,
    // fee tier or accepted price revision does not start a new order.
    pub(super) fn remaining_lot_capacity(&self, binding: &OrderInstrumentBindingV1) -> i64 {
        if self.quote_budget.is_some() {
            (binding.maximum_lots - self.actual_fill_lots).max(0)
        } else {
            binding.maximum_lots
        }
    }
}

impl CarrySessionV1 {
    pub(super) fn quote_residual_affordable(
        &self,
        binding: &OrderInstrumentBindingV1,
        role: OrderLiquidityRoleV1,
        side: i8,
        budget: OrderQuoteBudgetV1,
        prices: impl IntoIterator<Item = i64>,
    ) -> FinancialResult<bool> {
        let math = crate::orders::execution_v1::financial::fill_math(
            binding,
            role,
            side,
            &self.account.plan,
        )?;
        for ticks in prices {
            let price = binding.price_quantum.amount(ticks)?;
            if math.affordable_lots(budget, binding.maximum_lots, price)? > 0 {
                return Ok(true);
            }
        }
        Ok(false)
    }

    pub(super) fn order_binding(
        &self,
        order: &NativeOrderV1,
    ) -> FinancialResult<&OrderInstrumentBindingV1> {
        self.order_execution
            .as_ref()
            .and_then(|state| state.bindings.get(&order.place.symbol))
            .ok_or(FinancialErrorV1::InvalidInput("unbound order symbol"))
    }

    pub(super) fn demand_lots(
        &self,
        order: &NativeOrderV1,
        ticks: i64,
        role: OrderLiquidityRoleV1,
        maximum: i64,
    ) -> FinancialResult<i64> {
        let binding = self.effective_order_binding(order)?;
        self.demand_lots_with_binding(order, &binding, ticks, role, maximum)
    }

    pub(super) fn demand_lots_with_binding(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
        ticks: i64,
        role: OrderLiquidityRoleV1,
        maximum: i64,
    ) -> FinancialResult<i64> {
        let math = crate::orders::execution_v1::financial::fill_math(
            binding,
            role,
            order.place.side,
            &self.account.plan,
        )?;
        let price = binding.price_quantum.amount(ticks)?;
        let step = math.exact_lot_multiple(price)?;
        let bound = maximum.min(order.remaining_lot_capacity(binding));
        match order.quote_budget {
            Some(budget) => math.affordable_lots(budget, bound, price),
            None => {
                let remaining = i64::try_from(order.lifecycle.quantities().leaves)
                    .map_err(|_| FinancialErrorV1::Overflow)?;
                Ok(remaining.min(bound) / step * step)
            }
        }
    }

    pub(super) fn funded_demand_lots(
        &self,
        order: &NativeOrderV1,
        ticks: i64,
        role: OrderLiquidityRoleV1,
        maximum: i64,
    ) -> FinancialResult<i64> {
        let desired = self.demand_lots(order, ticks, role, maximum)?;
        let Some(capacity) = self.spot_order_reduction_capacity(order, None)? else {
            return Ok(desired);
        };
        self.funded_spot_demand(order, ticks, role, desired, capacity)
    }

    pub(super) fn funded_spot_demand(
        &self,
        order: &NativeOrderV1,
        ticks: i64,
        role: OrderLiquidityRoleV1,
        desired: i64,
        capacity: (CurrencyId, i128),
    ) -> FinancialResult<i64> {
        self.funded_spot_demand_at(
            order,
            &self.effective_order_binding(order)?,
            ticks,
            role,
            desired,
            capacity,
        )
    }

    pub(super) fn funded_spot_demand_at(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
        ticks: i64,
        role: OrderLiquidityRoleV1,
        desired: i64,
        (base, capacity): (CurrencyId, i128),
    ) -> FinancialResult<i64> {
        let math = crate::orders::execution_v1::financial::fill_math(
            binding,
            role,
            order.place.side,
            &self.account.plan,
        )?;
        math.funded_spot_sell_lots(
            u32::from(base.0),
            binding.price_quantum.amount(ticks)?,
            desired,
            capacity,
            false,
        )
    }

    // Check the next *separate* grant at the resting price. A principal
    // lot alone need not cover a new minimum fee after the tier changes.
    pub(super) fn spot_maker_exhausted(
        &self,
        order: &NativeOrderV1,
        (base, capacity): (CurrencyId, i128),
        volume: Option<&CommittedFeeVolumeV1>,
    ) -> FinancialResult<bool> {
        let OrderStyleV1::Limit { price_ticks } = order.place.style else {
            return Ok(capacity == 0);
        };
        let binding = self.order_binding_with_volume(order, volume)?;
        let role = OrderLiquidityRoleV1::Maker;
        let desired =
            self.demand_lots_with_binding(order, &binding, price_ticks, role, i64::MAX)?;
        let math = crate::orders::execution_v1::financial::fill_math(
            &binding,
            role,
            order.place.side,
            &self.account.plan,
        )?;
        Ok(math.funded_spot_sell_lots(
            u32::from(base.0),
            binding.price_quantum.amount(price_ticks)?,
            desired,
            capacity,
            false,
        )? == 0)
    }

    pub(super) fn spot_order_reduction_capacity(
        &self,
        order: &NativeOrderV1,
        projection: Option<(&FinancialPreviewV1, &FinancialEffectsV1)>,
    ) -> FinancialResult<Option<(CurrencyId, i128)>> {
        self.spot_capacity_excluding_transient(order, projection, 0)
    }

    pub(super) fn spot_capacity_excluding_transient(
        &self,
        order: &NativeOrderV1,
        projection: Option<(&FinancialPreviewV1, &FinancialEffectsV1)>,
        transient: i128,
    ) -> FinancialResult<Option<(CurrencyId, i128)>> {
        if !order.place.reduce_only {
            return Ok(None);
        }
        let OrderInstrumentKindV1::Spot { base, .. } = self.order_binding(order)?.kind else {
            return Ok(None);
        };
        if order.place.side != -1 {
            return Ok(Some((base, 0)));
        }
        let key = (order.place.account, base);
        let mut balance = self
            .account
            .state()
            .balances
            .get(&key)
            .copied()
            .unwrap_or_default();
        let held = order
            .reservation_id
            .and_then(|id| self.account.state().reservations.get(&id));
        // Only a proposed downsizing can cure a shortfall by releasing
        // its own old hold. Installed revisions (including actual fills)
        // still have zero capacity while the wallet is in deficit.
        if balance.available < 0
            && projection.is_none_or(|(_, effects)| effects.balances.is_empty())
            && let Some(hold) = held
            && hold.account == order.place.account
            && let OrderDemandV1::Lots(new_total) = order.place.demand
            && let Ok((_, installed)) = self.order_snapshot(order.place.order_id)
            && installed.reservation_id == Some(hold.id)
            && installed.place.revision_id != order.place.revision_id
            && matches!(installed.place.demand, OrderDemandV1::Lots(old) if new_total < old)
        {
            let released = hold
                .remaining
                .iter()
                .find(|row| row.currency == base)
                .map_or(0, |row| row.count);
            let other = (i128::from(balance.reserved) - i128::from(released)).max(0);
            let capacity = (balance.settled_liquid_inventory() - other).max(0);
            return Ok(Some((base, capacity)));
        }
        let capacity = if let Some((preview, effects)) = projection {
            if let Some(effect) = effects.balances.iter().find(|row| row.key == key) {
                balance = effect.after;
            }
            let projected = order
                .reservation_id
                .map(|id| preview.projected_reservation(&self.account, id))
                .transpose()?
                .flatten();
            spot_reduction_capacity(balance, key, projected.as_ref(), transient)
        } else {
            spot_reduction_capacity(balance, key, held, transient)
        };
        Ok(Some((base, capacity)))
    }

    pub(super) fn reducible_order_lots(&self, order: &NativeOrderV1) -> FinancialResult<i64> {
        let binding = self.order_binding(order)?;
        match binding.kind {
            OrderInstrumentKindV1::Position { instrument } => {
                let side = self.hedge_order_side(order.place.order_id)?;
                let lots = self
                    .account
                    .position(order.place.account, instrument, side)?
                    .lots;
                if lots.signum() == -i64::from(order.place.side) {
                    let lots = lots.checked_abs().ok_or(FinancialErrorV1::Overflow)?;
                    Ok(self
                        .protection_right(order)
                        .map_or(lots, |right| lots.min(right)))
                } else {
                    Ok(0)
                }
            }
            OrderInstrumentKindV1::Spot { base, .. } => {
                let (_, count) = self
                    .spot_order_reduction_capacity(order, None)?
                    .unwrap_or((base, 0));
                let per_lot = self.account.plan.currencies[base.0 as usize]
                    .quantum
                    .count(
                        binding.quantity_quantum.step(),
                        quantbt_domain::quantity_contract::RoundingMode::Exact,
                    )?;
                i64::try_from((count / i128::from(per_lot)).min(i128::from(i64::MAX)))
                    .map_err(|_| FinancialErrorV1::Overflow)
            }
        }
    }
}

// Gross debit must fit before this fill. Only its successor may use
// the resulting base rebate. Fees paid in another wallet do not count.
pub(super) fn spot_base_rebate(fill: &FinancialOperationV1, base: CurrencyId) -> i128 {
    fill.fees
        .iter()
        .filter(|fee| fee.currency == base && fee.count < 0)
        .map(|fee| -i128::from(fee.count))
        .sum()
}

pub(super) fn price_eligible(order: &NativeOrderV1, opportunity: &OrderOpportunityV1) -> bool {
    opportunity.symbol == order.place.symbol
        && opportunity.side == order.place.side
        && eligible_at_price(order.place.style, order.place.side, opportunity.price_ticks)
}

pub(super) fn eligible_at_price(style: OrderStyleV1, side: i8, ticks: i64) -> bool {
    match style {
        OrderStyleV1::Market => true,
        OrderStyleV1::Limit { price_ticks } if side == 1 => price_ticks >= ticks,
        OrderStyleV1::Limit { price_ticks } => price_ticks <= ticks,
    }
}

pub(super) fn business_error(error: &FinancialErrorV1) -> Option<&'static str> {
    match error {
        FinancialErrorV1::InsufficientSpendable => Some("INSUFFICIENT_NATIVE_CURRENCY"),
        FinancialErrorV1::InvalidReservation => Some("RESERVATION_BOUND_EXCEEDED"),
        FinancialErrorV1::BorrowCapacity => Some("BORROW_CAPACITY"),
        _ => None,
    }
}
