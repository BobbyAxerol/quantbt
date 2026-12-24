//! Private, non-posting bounds. A mixed witness is not a realizable fill fact.

use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(in crate::account::carry::orders) struct OrderRiskCompletionWitness {
    pub(in crate::account::carry::orders) price_ticks: i64,
    fee_price_ticks: Option<i64>,
}

impl OrderRiskCompletionWitness {
    pub(super) fn exact(price_ticks: i64) -> Self {
        Self {
            price_ticks,
            fee_price_ticks: None,
        }
    }

    pub(super) fn fee_bound(price_ticks: i64, fee_price_ticks: i64) -> Self {
        Self {
            price_ticks,
            fee_price_ticks: Some(fee_price_ticks),
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub(in crate::account::carry::orders) fn preview_operation(
        self,
        binding: &OrderInstrumentBindingV1,
        role: OrderLiquidityRoleV1,
        plan: &FinancialPlanV1,
        account: quantbt_domain::ids::AccountId,
        signed_lots: i64,
        operation_id: u64,
        at: i64,
    ) -> FinancialResult<FinancialOperationV1> {
        let mut operation = fill_operation(
            binding,
            role,
            plan,
            account,
            signed_lots,
            self.price_ticks,
            operation_id,
            at,
        )?;
        if let Some(price) = self.fee_price_ticks {
            let upper = fill_operation(
                binding,
                role,
                plan,
                account,
                signed_lots,
                price,
                operation_id,
                at,
            )?;
            if operation.fees.len() != upper.fees.len() {
                return invalid("order risk fee witness rule mismatch");
            }
            for (fee, bound) in operation.fees.iter_mut().zip(&upper.fees) {
                if (fee.currency, fee.source_id) != (bound.currency, bound.source_id) {
                    return invalid("order risk fee witness rule mismatch");
                }
                // Take the larger debit of the two prices.
                // Never commit this mixed packet or report it as an actual fill.
                fee.count = fee.count.max(bound.count);
            }
        }
        // A rebate becomes money when its fill posts. A projected fill must
        // not lend it to this order or to another one.
        for fee in &mut operation.fees {
            fee.count = fee.count.max(0);
        }
        Ok(operation)
    }
}

impl CarrySessionV1 {
    pub(super) fn check_linear_fee_witness(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<()> {
        let risk = self
            .order_execution
            .as_ref()
            .and_then(|state| state.risk.as_deref())
            .ok_or(FinancialErrorV1::InvalidInput(
                "linear fee witness requires configured gross risk",
            ))?;
        let quote = self.order_quote_currency(binding)?;
        let profile = risk
            .profiles
            .iter()
            .find(|profile| profile.account == order.place.account)
            .ok_or(FinancialErrorV1::InvalidInput(
                "linear fee witness requires configured gross risk",
            ))?;
        if profile.method.is_venue_admission() {
            // Venue linear collateral is monotonic in net equity. The same
            // maximum quote fee bounds a projected debit at the adverse price.
            return Ok(());
        }
        if !profile.method.is_gross() {
            return invalid("linear fee witness requires configured gross risk");
        }
        let schedule = profile
            .collateral
            .iter()
            .find(|schedule| schedule.currency == quote)
            .ok_or(FinancialErrorV1::InvalidInput(
                "linear fee witness requires linear unit quote collateral",
            ))?;
        if schedule.tiers.len() != 1
            || schedule.tiers[0].upper_bound.is_some()
            || schedule.tiers[0].factor != 1.0
        {
            return invalid("linear fee witness requires linear unit quote collateral");
        }
        Ok(())
    }
}
