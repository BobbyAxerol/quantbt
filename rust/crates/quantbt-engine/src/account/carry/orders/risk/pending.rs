//! Classify only proved quote-budget no-ops at the frozen completion price.

use super::invalid;
use crate::{
    account::{carry::CarrySessionV1, native_currency::*},
    orders::{
        budget_v1::OrderFeeBasisV1,
        execution_v1::{financial::fill_math, *},
    },
};
use quantbt_domain::quantity_contract::RoundingMode;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum PendingCompletion {
    ExecutablePacket { lots: i64 },
    NoOpAtReservePrice,
}

impl CarrySessionV1 {
    pub(super) fn pending_completion(
        &self,
        pending: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
        role: OrderLiquidityRoleV1,
        lots: i64,
    ) -> FinancialResult<PendingCompletion> {
        if lots > 0 {
            return Ok(PendingCompletion::ExecutablePacket { lots });
        }
        if lots < 0 || pending.place.reduce_only || pending.place.side != 1 {
            return invalid("pending order risk completion is untradable dust");
        }
        let OrderInstrumentKindV1::Spot { base, quote } = binding.kind else {
            return invalid("pending order risk completion is untradable dust");
        };
        let (Some(budget), OrderDemandV1::Quote { count, mode }) =
            (pending.quote_budget, pending.place.demand)
        else {
            return invalid("pending order risk completion is untradable dust");
        };
        if count <= 0 || count != budget.target_count || mode != budget.mode {
            return invalid("pending zero completion quote budget mismatch");
        }

        // No packet will reach financial preview for this logical commitment.
        // Preserve its owner/token validation independently of hypothetical fills.
        if !self.account.plan.accounts.contains(&pending.place.account) {
            return Err(FinancialErrorV1::UnknownAccount);
        }
        if let Some(id) = pending.reservation_id {
            let reservation = self
                .account
                .state()
                .reservations
                .get(&id)
                .ok_or(FinancialErrorV1::InvalidReservation)?;
            if reservation.id != id || reservation.account != pending.place.account {
                return Err(FinancialErrorV1::InvalidReservation);
            }
        }
        if binding.symbol != pending.place.symbol
            || pending.reserve_price_ticks <= 0
            || binding
                .lower_price_ticks
                .is_some_and(|lower| pending.reserve_price_ticks < lower)
            || binding
                .upper_price_ticks
                .is_some_and(|upper| pending.reserve_price_ticks > upper)
        {
            return invalid("pending zero completion binding/price mismatch");
        }
        let resolved_role = if pending.place.post_only {
            OrderLiquidityRoleV1::Maker
        } else if binding.maker_fees == binding.taker_fees {
            OrderLiquidityRoleV1::Taker
        } else {
            return invalid("pending order risk completion has ambiguous fee role");
        };
        if role != resolved_role {
            return invalid("pending zero completion fee role mismatch");
        }
        let math = fill_math(binding, role, pending.place.side, &self.account.plan)?;
        if math.fees.iter().any(|fee| {
            fee.currency != u32::from(quote.0)
                || fee.basis != OrderFeeBasisV1::QuoteNotional
                || fee.rate.coefficient() < 0
                || fee.minimum_count != 0
        }) {
            return invalid("pending zero completion fee profile unsupported");
        }
        let price = binding.price_quantum.amount(pending.reserve_price_ticks)?;
        let first_block = math.exact_lot_multiple(price)?;
        // Partial-fill lattice, not the original order minimum. A zero caused
        // by cap, overflow or subquantum rounding must never become identity.
        if first_block <= 0 || first_block > binding.maximum_lots {
            return invalid("pending zero completion has no valid positive lattice block");
        }
        self.account.plan.currencies[base.0 as usize]
            .quantum
            .product_ratio_count(
                &[binding.quantity_quantum.step()],
                first_block,
                1,
                RoundingMode::Exact,
            )?;
        let amounts = math.amounts(first_block, price)?;
        if budget.consumed_by(&amounts)? <= budget.remaining()? {
            return invalid("pending zero completion is not budget constrained");
        }
        Ok(PendingCompletion::NoOpAtReservePrice)
    }
}
