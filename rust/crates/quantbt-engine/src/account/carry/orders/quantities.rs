//! Integer quantities and modeled eligibility; no financial posting or margins.
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

pub(super) fn reduction_fits(before: i64, signed_lots: i64) -> bool {
    before.signum() == -signed_lots.signum() && before.unsigned_abs() >= signed_lots.unsigned_abs()
}

impl CarrySessionV1 {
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
        let math = crate::orders::execution_v1::financial::fill_math(
            &binding,
            role,
            order.place.side,
            &self.account.plan,
        )?;
        let price = binding.price_quantum.amount(ticks)?;
        let step = math.exact_lot_multiple(price)?;
        let bound = maximum.min(binding.maximum_lots);
        match order.quote_budget {
            Some(budget) => math.affordable_lots(budget, bound, price),
            None => {
                let remaining = i64::try_from(order.lifecycle.quantities().leaves)
                    .map_err(|_| FinancialErrorV1::Overflow)?;
                Ok(remaining.min(bound) / step * step)
            }
        }
    }

    pub(super) fn reducible_order_lots(&self, order: &NativeOrderV1) -> FinancialResult<i64> {
        let binding = self.order_binding(order)?;
        match binding.kind {
            OrderInstrumentKindV1::Position { instrument } => {
                let lots = self
                    .account
                    .state()
                    .positions
                    .get(&(order.place.account, instrument))
                    .map_or(0, |p| p.lots);
                if lots.signum() == -i64::from(order.place.side) {
                    lots.checked_abs().ok_or(FinancialErrorV1::Overflow)
                } else {
                    Ok(0)
                }
            }
            OrderInstrumentKindV1::Spot { base, .. } => {
                // Spot has no synthetic short inventory; reducing means selling
                // actually owned base, not an expected receipt or borrowed NAV.
                if order.place.side != -1 {
                    return Ok(0);
                }
                let count = self
                    .account
                    .state()
                    .balances
                    .get(&(order.place.account, base))
                    .map_or(0, |v| v.available.saturating_add(v.reserved));
                let amount = self.account.plan.currencies[base.0 as usize]
                    .quantum
                    .amount(count.max(0))?;
                binding
                    .quantity_quantum
                    .count(
                        amount,
                        quantbt_domain::quantity_contract::RoundingMode::Floor,
                    )
                    .map_err(Into::into)
            }
        }
    }
}

pub(super) fn price_eligible(order: &NativeOrderV1, opportunity: &OrderOpportunityV1) -> bool {
    opportunity.symbol == order.place.symbol
        && opportunity.side == order.place.side
        && match order.place.style {
            OrderStyleV1::Market => true,
            OrderStyleV1::Limit { price_ticks } => {
                if order.place.side == 1 {
                    opportunity.price_ticks <= price_ticks
                } else {
                    opportunity.price_ticks >= price_ticks
                }
            }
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
