//! Resource-bounded intents; fills and reservations stay with the order owner.
use super::*;
use crate::orders::{
    budget_v1::{OrderFillMathV1, OrderQuoteBudgetModeV1},
    execution_v1::{effective_rules::RuleFrontierV1, financial::fill_math},
    packages_v1::math::{resource_lots, signed_remaining},
};
use quantbt_domain::quantity_contract::RoundingMode;

impl CarrySessionV1 {
    pub(super) fn package_resource_budget(
        &self,
        state: &mut PackageStateV1,
        node: &PackageLegV1,
    ) -> FinancialResult<i64> {
        let resource = node
            .resource
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "package node has no resource contract",
            ))?;
        if resource.account != state.spec.account
            || resource.maximum_count <= 0
            || resource.numerator == 0
            || resource.denominator == 0
            || resource.numerator > resource.denominator
        {
            return invalid("package resource scope/fraction");
        }
        let key = (resource.account, resource.currency);
        let source = state
            .nodes
            .get(&resource.from_node)
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing package resource source",
            ))?;
        let output = source.net_outputs.get(&key).copied().unwrap_or(0).max(0);
        let current = state
            .nodes
            .get(&node.node_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing package resource consumer",
            ))?;
        // A retry keeps its first allocation, including an exhausted allocation.
        let allocated = if current.attempts > 0 || current.allocated_count > 0 {
            current.allocated_count
        } else {
            let fraction = output
                .checked_mul(i128::from(resource.numerator))
                .ok_or(FinancialErrorV1::Overflow)?
                / i128::from(resource.denominator);
            i64::try_from(fraction.min(i128::from(resource.maximum_count)))
                .map_err(|_| FinancialErrorV1::Overflow)?
        };
        let mut total = i128::from(allocated);
        for other in &state.spec.nodes {
            if other.node_id == node.node_id {
                continue;
            }
            if other.resource.as_ref().is_some_and(|r| {
                (r.from_node, r.account, r.currency)
                    == (resource.from_node, resource.account, resource.currency)
            }) {
                total = total
                    .checked_add(i128::from(state.nodes[&other.node_id].allocated_count))
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
        }
        if allocated < 0 || total > output {
            return invalid("package source output already allocated or revised below allocation");
        }
        let spent_delta = current.net_outputs.get(&key).copied().unwrap_or(0).min(0);
        let remaining = i128::from(allocated)
            .checked_add(spent_delta)
            .ok_or(FinancialErrorV1::Overflow)?
            .max(0);
        state
            .nodes
            .get_mut(&node.node_id)
            .expect("validated node")
            .allocated_count = allocated;
        i64::try_from(remaining).map_err(|_| FinancialErrorV1::Overflow)
    }

    pub(super) fn package_trade(
        &self,
        state: &mut PackageStateV1,
        node: &PackageLegV1,
        at: i64,
    ) -> FinancialResult<Option<OrderCommandV1>> {
        let PackageLegActionV1::Trade(template) = &node.action else {
            return invalid("package trade requires a trade node");
        };
        let OrderCommandKindV1::Place(template_place) = &template.kind else {
            return invalid("package trade requires a place template");
        };
        let previous = state
            .nodes
            .get(&node.node_id)
            .ok_or(FinancialErrorV1::InvalidInput("missing package trade node"))?;
        if previous.attempts >= state.spec.maximum_attempts
            || state.steps >= state.spec.maximum_steps
        {
            return Err(FinancialErrorV1::Capacity);
        }
        let (_, filled, working, _) =
            self.package_order_counts(previous, state.spec.locus == AlgorithmLocusV1::Native)?;
        if working > 0 {
            return Ok(None);
        }
        let initial = previous.requested_count == 0;
        let target = if initial {
            demand_count(template_place.demand)
        } else {
            previous.requested_count
        };
        if target <= 0 || template_place.account != state.spec.account {
            return invalid("package trade demand/account");
        }
        let remaining = signed_remaining(target, filled, working)?;
        if remaining <= 0 {
            return Ok(None);
        }
        let mut place = template_place.clone();
        let binding = self.package_trade_binding(&place, at)?;
        let mut demand = with_count(place.demand, remaining);
        if let Some(resource) = &node.resource {
            let resource_currency = resource.currency;
            let budget = self.package_resource_budget(state, node)?;
            demand = match (binding.kind, place.side, demand) {
                (
                    OrderInstrumentKindV1::Spot { quote, .. },
                    1,
                    OrderDemandV1::Quote { count, mode },
                ) if quote == resource_currency => {
                    if mode == OrderQuoteBudgetModeV1::TradeNotional
                        && binding
                            .maker_fees
                            .iter()
                            .chain(&binding.taker_fees)
                            .any(|fee| {
                                fee.currency == u32::from(quote.0)
                                    && (fee.minimum_count > 0 || fee.rate.coefficient() > 0)
                            })
                    {
                        return invalid(
                            "resource quote-paid fees require fee-inclusive buy demand",
                        );
                    }
                    OrderDemandV1::Quote {
                        count: count.min(budget),
                        mode,
                    }
                }
                (OrderInstrumentKindV1::Spot { base, quote }, side, OrderDemandV1::Lots(count))
                    if (side == -1 && base == resource_currency)
                        || (side == 1 && quote == resource_currency) =>
                {
                    OrderDemandV1::Lots(self.package_resource_trade_lots(
                        &binding,
                        &place,
                        count,
                        resource_currency,
                        budget,
                    )?)
                }
                _ => return invalid("resource trade requires matching spot input currency/units"),
            };
        }
        let count = demand_count(demand);
        if count <= 0 {
            let leg = state.nodes.get_mut(&node.node_id).expect("validated node");
            leg.disposition = "NO_NET_OUTPUT";
            leg.reason = Some("RESOURCE_EXHAUSTED_OR_DUST");
            return Ok(None);
        }
        let leg = state.nodes.get_mut(&node.node_id).expect("validated node");
        let attempt = u64::try_from(leg.attempts).map_err(|_| FinancialErrorV1::Overflow)?;
        let command_id = template
            .command_id
            .checked_add(attempt)
            .ok_or(FinancialErrorV1::Overflow)?;
        place.order_id = template_place
            .order_id
            .checked_add(attempt)
            .ok_or(FinancialErrorV1::Overflow)?;
        if command_id > i64::MAX as u64 || place.order_id > i64::MAX as u64 {
            return invalid("package command/order namespace overflow");
        }
        place.demand = demand;
        if initial {
            leg.requested_count = count;
        }
        leg.attempts = leg
            .attempts
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        leg.last_at = Some(at);
        leg.disposition = "WORKING";
        leg.reason = None;
        leg.orders.push(place.order_id);
        state.steps = state
            .steps
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        state.trace(
            at,
            Some(node.node_id),
            Some(place.order_id),
            "TRADE_REQUEST",
            count,
            None,
            self.retention == FinancialRetentionV1::Audit,
        );
        Ok(Some(OrderCommandV1 {
            command_id,
            kind: OrderCommandKindV1::Place(place),
        }))
    }

    pub(super) fn package_trade_binding(
        &self,
        place: &OrderPlaceV1,
        at: i64,
    ) -> FinancialResult<OrderInstrumentBindingV1> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let mut binding = order
            .bindings
            .get(&place.symbol)
            .ok_or(FinancialErrorV1::InvalidInput("package trade symbol"))?
            .clone();
        let quote = self.order_quote_currency(&binding)?;
        if let Some((rules, volume)) = order.fee_rules.get(&(place.account, quote)) {
            let frontier = RuleFrontierV1 {
                effective_at: at,
                available_at: at,
            };
            let maker = rules
                .select(
                    frontier,
                    volume,
                    OrderLiquidityRoleV1::Maker,
                    &binding,
                    &self.account.plan,
                )?
                .rules
                .to_vec();
            let taker = rules
                .select(
                    frontier,
                    volume,
                    OrderLiquidityRoleV1::Taker,
                    &binding,
                    &self.account.plan,
                )?
                .rules
                .to_vec();
            binding.maker_fees = maker;
            binding.taker_fees = taker;
        }
        Ok(binding)
    }

    pub(super) fn package_resource_trade_lots(
        &self,
        binding: &OrderInstrumentBindingV1,
        place: &OrderPlaceV1,
        maximum: i64,
        currency: CurrencyId,
        budget: i64,
    ) -> FinancialResult<i64> {
        if budget == 0 {
            return Ok(0);
        }
        let ticks = match (place.side, place.style, binding.upper_price_ticks) {
            (1, OrderStyleV1::Limit { price_ticks }, upper) => {
                upper.map_or(price_ticks, |limit| limit.min(price_ticks))
            }
            (_, _, Some(upper)) => upper,
            (_, OrderStyleV1::Limit { price_ticks }, None)
                if binding.maker_fees.is_empty() && binding.taker_fees.is_empty() =>
            {
                price_ticks
            }
            _ => return invalid("resource lot sizing requires a declared bounded price"),
        };
        let price = binding.price_quantum.amount(ticks)?;
        let roles = [OrderLiquidityRoleV1::Maker, OrderLiquidityRoleV1::Taker];
        let maths = roles
            .into_iter()
            .map(|role| fill_math(binding, role, place.side, &self.account.plan))
            .collect::<FinancialResult<Vec<_>>>()?;
        let mut step = 1_i64;
        for math in &maths {
            let next = math.exact_lot_multiple(price)?;
            let (mut a, mut b) = (step, next);
            while b != 0 {
                (a, b) = (b, a % b);
            }
            step = (step / a)
                .checked_mul(next)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        let mut maximum = maximum.min(binding.maximum_lots);
        if place.side == -1 {
            maximum = maximum.min(resource_lots(
                budget,
                self.spec(currency)?.quantum,
                binding.quantity_quantum,
                step,
            )?);
        }
        let (mut low, mut high) = (0_i64, maximum / step);
        while low < high {
            let middle = low + (high - low) / 2 + (high - low) % 2;
            let lots = middle * step;
            let mut fits = true;
            for math in &maths {
                let result = resource_debit(
                    math,
                    self.spec(currency)?.quantum,
                    currency,
                    lots,
                    price,
                    place.side,
                );
                match result {
                    Ok(debit) => fits &= debit <= budget,
                    Err(FinancialErrorV1::Overflow) => fits = false,
                    Err(error) => return Err(error),
                }
            }
            if fits {
                low = middle;
            } else {
                high = middle - 1;
            }
        }
        Ok(low * step)
    }
}

fn demand_count(demand: OrderDemandV1) -> i64 {
    match demand {
        OrderDemandV1::Lots(count) | OrderDemandV1::Quote { count, .. } => count,
    }
}

fn with_count(demand: OrderDemandV1, count: i64) -> OrderDemandV1 {
    match demand {
        OrderDemandV1::Lots(_) => OrderDemandV1::Lots(count),
        OrderDemandV1::Quote { mode, .. } => OrderDemandV1::Quote { count, mode },
    }
}

fn resource_debit(
    math: &OrderFillMathV1,
    currency_quantum: quantbt_domain::quantity_contract::DecimalQuantumV1,
    currency: CurrencyId,
    lots: i64,
    price: quantbt_domain::quantity_contract::ExactDecimalV1,
    side: i8,
) -> FinancialResult<i64> {
    let mut debit = if side == 1 {
        math.split_quote_principal_debit_bound(lots, price)?
    } else {
        currency_quantum.product_ratio_count(
            &[math.quantity_quantum.step()],
            lots,
            1,
            RoundingMode::Exact,
        )?
    };
    for (fee_currency, count) in math.split_fee_debit_bounds(lots, price)? {
        if fee_currency == u32::from(currency.0) {
            debit = debit.checked_add(count).ok_or(FinancialErrorV1::Overflow)?;
        }
    }
    Ok(debit)
}
