//! Completion-price witnesses are not reservation cost bounds.

use super::*;
use crate::orders::{budget_v1::OrderFeeBasisV1, execution_v1::financial::fill_math};
use quantbt_domain::quantity_contract::RoundingMode;

pub(in crate::account::carry::orders) fn risk_price_rejection(error: &FinancialErrorV1) -> bool {
    matches!(
        error,
        FinancialErrorV1::InvalidInput(
            "UNBOUNDED_SELL_RISK_PRICE"
                | "empty order risk execution price domain"
                | "SELL risk repricing requires fixed-lot demand"
                | "SELL risk repricing with dynamic fee tiers unsupported"
                | "SELL risk repricing requires a price-invariant lot lattice"
                | "SELL risk completion quantity changes with price"
                | "SELL risk repricing with price-dependent third-currency fees unsupported"
                | "linear fee witness requires configured gross risk"
                | "linear fee witness requires linear unit quote collateral"
                | "SELL risk repricing cannot prove net-proceeds monotonicity"
                | "SELL risk repricing requires quote collateral policy"
                | "SELL risk repricing with discontinuous collateral tiers unsupported"
                | "SELL scenario risk repricing requires linear unit collateral"
                | "SELL scenario risk repricing with cash FX/haircut shocks unsupported"
        )
    )
}

impl CarrySessionV1 {
    /// Lowest eligible sell price on the currently effective execution grid.
    pub(in crate::account::carry::orders) fn lowest_sell_ticks(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<i64> {
        let lower = match order.place.style {
            OrderStyleV1::Limit { price_ticks } => binding
                .lower_price_ticks
                .map_or(price_ticks, |v| v.max(price_ticks)),
            OrderStyleV1::Market => binding
                .lower_price_ticks
                .ok_or(FinancialErrorV1::InvalidInput("UNBOUNDED_SELL_RISK_PRICE"))?,
        };
        let multiple = *self
            .order_execution
            .as_ref()
            .and_then(|state| state.price_tick_multiples.get(&binding.symbol))
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing order risk price grid",
            ))?;
        if lower <= 0 || multiple <= 0 {
            return invalid("invalid order risk price grid");
        }
        let ticks = lower
            .checked_add((multiple - lower % multiple) % multiple)
            .ok_or(FinancialErrorV1::Overflow)?;
        if ticks > order.reserve_price_ticks
            || binding.upper_price_ticks.is_some_and(|upper| ticks > upper)
        {
            return invalid("empty order risk execution price domain");
        }
        Ok(ticks)
    }

    pub(in crate::account::carry::orders) fn inverse_fee_ticks(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<i64> {
        if order.place.side < 0 {
            return self.lowest_sell_ticks(order, binding);
        }
        let lower = binding
            .lower_price_ticks
            .ok_or(FinancialErrorV1::InvalidInput(
                "empty order risk execution price domain",
            ))?;
        let multiple = self
            .order_execution
            .as_ref()
            .and_then(|orders| orders.price_tick_multiples.get(&binding.symbol))
            .copied()
            .filter(|multiple| *multiple > 0)
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing order risk price grid",
            ))?;
        let low_tick = lower
            .checked_add((multiple - lower % multiple) % multiple)
            .ok_or(FinancialErrorV1::Overflow)?;
        if low_tick > order.reserve_price_ticks {
            return invalid("empty order risk execution price domain");
        }
        Ok(low_tick)
    }

    pub(in crate::account::carry::orders) fn order_risk_completion_witness(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
        role: OrderLiquidityRoleV1,
        lots: i64,
    ) -> FinancialResult<OrderRiskCompletionWitness> {
        let inverse = matches!(binding.kind, OrderInstrumentKindV1::Position { instrument }
            if self.account.plan.instruments[instrument.0 as usize].product == FinancialProductV1::Inverse);
        if inverse {
            let low = self.inverse_fee_ticks(order, binding)?;
            let risk_price = if order.place.side < 0 {
                low
            } else {
                order.reserve_price_ticks
            };
            return Ok(OrderRiskCompletionWitness::fee_bound(risk_price, low));
        }
        // Preserve the existing BUY/frozen quote-budget completion contract,
        // including pending dust. Actual fills still recheck their actual price.
        if order.place.side == 1 {
            return Ok(OrderRiskCompletionWitness::exact(order.reserve_price_ticks));
        }
        let ticks = self.lowest_sell_ticks(order, binding)?;
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "order risk requires configured orders",
            ))?;
        if ticks == order.reserve_price_ticks {
            return Ok(OrderRiskCompletionWitness::exact(ticks));
        }
        if order.quote_budget.is_some() || !matches!(order.place.demand, OrderDemandV1::Lots(_)) {
            return invalid("SELL risk repricing requires fixed-lot demand");
        }
        if state
            .fee_rules
            .get(&(order.place.account, self.order_quote_currency(binding)?))
            .is_some_and(|(rules, _)| !rules.inherits_binding_only())
        {
            return invalid("SELL risk repricing with dynamic fee tiers unsupported");
        }
        let math = fill_math(binding, role, order.place.side, &self.account.plan)?;
        let step_price = binding
            .price_quantum
            .amount(state.price_tick_multiples[&binding.symbol])?;
        if lots <= 0 || lots % math.exact_lot_multiple(step_price)? != 0 {
            return invalid("SELL risk repricing requires a price-invariant lot lattice");
        }
        let cap = if order.place.reduce_only {
            self.reducible_order_lots(order)?
        } else {
            binding.maximum_lots
        };
        let leaves = i64::try_from(order.lifecycle.quantities().leaves)
            .map_err(|_| FinancialErrorV1::Overflow)?;
        // Proving that the already rounded endpoint quantity is valid is not
        // enough: an interior price may admit more of the unrounded leaves.
        let raw = leaves.min(cap).min(binding.maximum_lots);
        let fee_limited = self.mode == FinancialAdmissionV1::ModelProposal
            && order.place.reduce_only
            && matches!(binding.kind, OrderInstrumentKindV1::Spot { .. })
            && math.exact_lot_multiple(step_price)? == 1;
        // Only a uniform one-lot lattice allows a smaller fee-funded
        // quantity here. Price-dependent non-quote fees are refused below.
        if (!fee_limited && raw != lots)
            || self.demand_lots(order, ticks, role, cap)? != raw
            || (fee_limited && self.funded_demand_lots(order, ticks, role, cap)? != lots)
        {
            return invalid("SELL risk completion quantity changes with price");
        }
        let mut linear_fee_bound = false;
        for fee in &math.fees {
            if fee.basis != OrderFeeBasisV1::QuoteNotional || fee.rate.coefficient() == 0 {
                continue;
            }
            if fee.currency != math.quote_currency {
                return invalid(
                    "SELL risk repricing with price-dependent third-currency fees unsupported",
                );
            }
            linear_fee_bound |= math.quote_principal_sign == 0 && fee.rate.coefficient() > 0;
        }
        if linear_fee_bound {
            self.check_linear_fee_witness(order, binding)?;
            return Ok(OrderRiskCompletionWitness::fee_bound(
                ticks,
                order.reserve_price_ticks,
            ));
        }
        // Bound the largest increase of rounded fee counts per price tick.
        // Same-currency proceeds must cover it; other-currency price-dependent
        // fees cannot be ordered by this one-price dominance argument.
        let principal_step = math.quote.quantum.product_ratio_count(
            &[math.quantity_quantum.step(), math.multiplier, step_price],
            lots,
            1,
            RoundingMode::Floor,
        )?;
        let mut fee_step = 0_i64;
        for fee in &math.fees {
            if fee.basis != OrderFeeBasisV1::QuoteNotional || fee.rate.coefficient() == 0 {
                continue;
            }
            if fee.rate.coefficient() > 0 {
                let increment = math.quote.quantum.product_ratio_count(
                    &[
                        math.quantity_quantum.step(),
                        math.multiplier,
                        step_price,
                        fee.rate,
                    ],
                    lots,
                    1,
                    RoundingMode::Ceiling,
                )?;
                fee_step = fee_step
                    .checked_add(increment)
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
        }
        if principal_step < fee_step {
            return invalid("SELL risk repricing cannot prove net-proceeds monotonicity");
        }
        self.check_sell_risk_cash_dominance(order, binding)?;
        Ok(OrderRiskCompletionWitness::exact(ticks))
    }

    fn check_sell_risk_cash_dominance(
        &self,
        order: &NativeOrderV1,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<()> {
        let Some(risk) = self
            .order_execution
            .as_ref()
            .and_then(|o| o.risk.as_deref())
        else {
            return Ok(());
        };
        let projected;
        let risk = if self.modeled_maintenance_enabled() && risk.uses_joint_portfolio_margin() {
            projected = self.current_order_risk_request(risk, self.frame.as_of)?;
            &projected
        } else {
            risk
        };
        let quote = self.order_quote_currency(binding)?;
        for profile in risk
            .profiles
            .iter()
            .filter(|p| p.account == order.place.account)
        {
            let schedule = profile
                .collateral
                .iter()
                .find(|s| s.currency == quote)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "SELL risk repricing requires quote collateral policy",
                ))?;
            if schedule.mode == RiskTierModeV1::WholeBalance && schedule.tiers.len() != 1 {
                return invalid(
                    "SELL risk repricing with discontinuous collateral tiers unsupported",
                );
            }
            if !profile.method.is_scenario() {
                continue;
            }
            // A change in execution proceeds must shift base and scenario NAV
            // equally; otherwise the adverse price need not be the lower one.
            if schedule.tiers.len() != 1
                || schedule.tiers[0].upper_bound.is_some()
                || schedule.tiers[0].factor != 1.0
            {
                return invalid("SELL scenario risk repricing requires linear unit collateral");
            }
            let index = quote.0 as usize;
            let base = if profile.method.is_pooled_scenario() {
                &self.frame
            } else {
                &risk.frame
            };
            let fx = base
                .fx_to_reporting
                .get(index)
                .and_then(|p| *p)
                .map(|p| p.value);
            if fx.is_none()
                || risk.scenarios.iter().any(|scenario| {
                    scenario
                        .frame
                        .fx_to_reporting
                        .get(index)
                        .and_then(|p| *p)
                        .map(|p| p.value)
                        != fx
                        || scenario.collateral_factors.get(index) != Some(&1.0)
                })
            {
                return invalid(
                    "SELL scenario risk repricing with cash FX/haircut shocks unsupported",
                );
            }
        }
        Ok(())
    }
}
