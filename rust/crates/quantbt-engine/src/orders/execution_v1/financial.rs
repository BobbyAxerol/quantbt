//! Bind modeled order arithmetic to the existing native-currency authority.
//! These helpers construct facts; only FinancialAccountV1 admits/posts them.

use super::types::{OrderInstrumentBindingV1, OrderInstrumentKindV1, OrderLiquidityRoleV1};
use crate::account::native_currency::{
    FinancialErrorV1, FinancialFeeV1, FinancialOperationKindV1, FinancialOperationV1,
    FinancialPlanV1, FinancialProductV1, FinancialResult, NativeCurrencySpecV1,
};
use crate::orders::budget_v1::{OrderFeeBasisV1, OrderFillMathV1};
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{ExactDecimalV1, PriceDomain, RoundingMode},
};

/// Validate units and supported arithmetic, not order eligibility or balances.
/// Nonnegative definitions may bind; actual fills still require positive prices.
pub fn validate_binding(
    binding: &OrderInstrumentBindingV1,
    plan: &FinancialPlanV1,
) -> FinancialResult<()> {
    money_terms(binding, plan)?;
    if binding.minimum_lots <= 0
        || binding.maximum_lots < binding.minimum_lots
        || binding.minimum_quote_notional_count < 0
        || binding.lower_price_ticks.is_some_and(|ticks| ticks <= 0)
        || binding.upper_price_ticks.is_some_and(|ticks| ticks <= 0)
        || matches!(
            (binding.lower_price_ticks, binding.upper_price_ticks),
            (Some(lower), Some(upper)) if lower > upper
        )
        || plan.currencies.len() > 256
    {
        return Err(FinancialErrorV1::InvalidInput("order financial binding"));
    }
    for rules in [&binding.maker_fees, &binding.taker_fees] {
        if rules.len() > 16 {
            return Err(FinancialErrorV1::InvalidInput("order fee rule capacity"));
        }
        for rule in rules {
            fee_currency(plan, rule.currency)?;
            if rule.minimum_count < 0 {
                return Err(FinancialErrorV1::InvalidInput("negative order fee minimum"));
            }
        }
    }
    Ok(())
}

/// Per-fill fees use the actual liquidity role and each currency's own policy.
/// Position quantities are unmultiplied contracts; notional applies the plan's
/// multiplier exactly once. Spot quantities are gross base with multiplier one.
/// Side is +1 for buying and -1 for selling. Principal cash rounds with its
/// actual sign before becoming a positive budget count; fees keep their signs.
pub fn fill_math(
    binding: &OrderInstrumentBindingV1,
    role: OrderLiquidityRoleV1,
    side: i8,
    plan: &FinancialPlanV1,
) -> FinancialResult<OrderFillMathV1> {
    if !matches!(side, -1 | 1) {
        return Err(FinancialErrorV1::InvalidInput(
            "order side must be -1 or +1",
        ));
    }
    validate_binding(binding, plan)?;
    let (quote, multiplier, signed_cash, inverse) = money_terms(binding, plan)?;
    let math = OrderFillMathV1 {
        quantity_quantum: binding.quantity_quantum,
        multiplier,
        inverse_notional: inverse,
        quote_currency: u32::from(quote.0),
        quote: currency(plan, quote)?.clone(),
        quote_principal_sign: if signed_cash { -side } else { 0 },
        currencies: plan.currencies.clone(),
        fees: match role {
            OrderLiquidityRoleV1::Maker => binding.maker_fees.clone(),
            OrderLiquidityRoleV1::Taker => binding.taker_fees.clone(),
        },
    };
    math.validate()?;
    Ok(math)
}

/// Construct one unsubmitted fill with an owner-supplied operation identity.
///
/// Source/correlation initially equal operation_id, revision is zero, and
/// availability initially equals economic_at. The native owner assigns any
/// distinct source/cause/correlation/knowledge metadata before preview/apply.
/// Reservation is deliberately None: the owner must attach its actual token
/// and required remainder, never infer either from a fill or an order ID.
/// Fee source IDs are operation-local rule ordinals, not generated fill IDs.
/// Order minimums, bands, demand and risk eligibility remain with their owners;
/// an actual partial fill need not meet the original order's size minimum.
#[allow(clippy::too_many_arguments)]
pub fn fill_operation(
    binding: &OrderInstrumentBindingV1,
    role: OrderLiquidityRoleV1,
    plan: &FinancialPlanV1,
    account: AccountId,
    lots_signed: i64,
    price_ticks: i64,
    operation_id: u64,
    economic_at: i64,
) -> FinancialResult<FinancialOperationV1> {
    let math = fill_math(binding, role, lots_signed.signum() as i8, plan)?;
    if !plan.accounts.contains(&account) {
        return Err(FinancialErrorV1::UnknownAccount);
    }
    let lots = lots_signed
        .checked_abs()
        .ok_or(FinancialErrorV1::Overflow)?;
    if lots == 0 || price_ticks <= 0 {
        return Err(FinancialErrorV1::InvalidInput(
            "positive fill quantity/price required",
        ));
    }
    let price = binding.price_quantum.amount(price_ticks)?;
    let amounts = math.amounts(lots, price)?;
    let kind = match binding.kind {
        OrderInstrumentKindV1::Spot { base, quote } => {
            let base_count = currency(plan, base)?.quantum.product_ratio_count(
                &[binding.quantity_quantum.step()],
                lots_signed,
                1,
                RoundingMode::Exact,
            )?;
            FinancialOperationKindV1::SpotFill {
                account,
                base,
                quote,
                base_count,
                price,
            }
        }
        OrderInstrumentKindV1::Position { instrument } => FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            lots: lots_signed,
            price,
        },
    };
    let fees = amounts
        .fees
        .into_iter()
        .enumerate()
        .map(|(ordinal, (currency, count))| {
            Ok(FinancialFeeV1 {
                currency: fee_currency(plan, currency)?,
                count,
                source_id: ordinal as u64,
            })
        })
        .collect::<FinancialResult<Vec<_>>>()?;
    Ok(FinancialOperationV1 {
        operation_id,
        source_event_id: operation_id,
        causation_id: None,
        correlation_id: operation_id,
        economic_at,
        available_at: economic_at,
        definition_revision: binding.definition_revision,
        revision: 0,
        kind,
        fees,
        reservation: None,
    })
}

fn currency(plan: &FinancialPlanV1, id: CurrencyId) -> FinancialResult<&NativeCurrencySpecV1> {
    plan.currencies
        .get(id.0 as usize)
        .ok_or(FinancialErrorV1::UnknownCurrency)
}

fn fee_currency(plan: &FinancialPlanV1, value: u32) -> FinancialResult<CurrencyId> {
    let id = CurrencyId(u16::try_from(value).map_err(|_| FinancialErrorV1::UnknownCurrency)?);
    currency(plan, id)?;
    Ok(id)
}

fn money_terms(
    binding: &OrderInstrumentBindingV1,
    plan: &FinancialPlanV1,
) -> FinancialResult<(CurrencyId, ExactDecimalV1, bool, bool)> {
    let (quote, multiplier, signed_cash, inverse) = match binding.kind {
        OrderInstrumentKindV1::Spot { base, quote } => {
            if base == quote {
                return Err(FinancialErrorV1::InvalidInput("identical spot currencies"));
            }
            currency(plan, base)?
                .quantum
                .count(binding.quantity_quantum.step(), RoundingMode::Exact)?;
            (quote, ExactDecimalV1::new(1, 0)?, true, false)
        }
        OrderInstrumentKindV1::Position { instrument } => {
            let definition = plan
                .instruments
                .get(instrument.0 as usize)
                .ok_or(FinancialErrorV1::UnknownInstrument)?;
            let inverse = definition.product == FinancialProductV1::Inverse;
            if inverse
                && (definition.price_domain != PriceDomain::Positive
                    || binding.lower_price_ticks.is_none()
                    || binding.lower_price_ticks != binding.upper_price_ticks
                    || currency(plan, definition.settlement)?.rounding == RoundingMode::Exact
                    || binding
                        .maker_fees
                        .iter()
                        .chain(&binding.taker_fees)
                        .any(|fee| {
                            fee.basis == OrderFeeBasisV1::BaseQuantity
                                || (fee.basis == OrderFeeBasisV1::QuoteNotional
                                    && fee.currency != u32::from(definition.settlement.0))
                        }))
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "inverse order arithmetic unsupported in modeled profile",
                ));
            }
            if !matches!(
                definition.price_domain,
                PriceDomain::Positive | PriceDomain::Nonnegative
            ) || definition.multiplier.coefficient() <= 0
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "order profile requires positive linear/premium instrument",
                ));
            }
            if binding.quantity_quantum != definition.quantity_quantum {
                return Err(FinancialErrorV1::InvalidInput(
                    "order/instrument quantity quantum mismatch",
                ));
            }
            (
                definition.settlement,
                definition.multiplier,
                definition.product == FinancialProductV1::Premium,
                inverse,
            )
        }
    };
    currency(plan, quote)?;
    Ok((quote, multiplier, signed_cash, inverse))
}

#[cfg(test)]
#[path = "financial_tests/mod.rs"]
mod tests;
