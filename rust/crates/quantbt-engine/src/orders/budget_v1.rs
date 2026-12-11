//! Exact per-fill order arithmetic; the financial account remains the posting owner.

use crate::account::native_currency::{FinancialErrorV1, FinancialResult, NativeCurrencySpecV1};
use quantbt_domain::quantity_contract::{DecimalQuantumV1, ExactDecimalV1, RoundingMode};

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderFeeBasisV1 {
    QuoteNotional,
    BaseQuantity,
    /// A declared native-asset-per-lot rate, not an inferred FX conversion.
    NativePerLot,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderFeeRuleV1 {
    pub currency: u32,
    pub basis: OrderFeeBasisV1,
    pub rate: ExactDecimalV1,
    pub minimum_count: i64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct OrderFillMathV1 {
    pub quantity_quantum: DecimalQuantumV1,
    pub multiplier: ExactDecimalV1,
    pub quote_currency: u32,
    pub quote: NativeCurrencySpecV1,
    /// Actual principal cash direction: -1 debit, +1 credit,0 for derivative
    /// notional without principal exchange. Directed rounding is side-sensitive.
    pub quote_principal_sign: i8,
    pub inverse_notional: bool,
    pub currencies: Vec<NativeCurrencySpecV1>,
    pub fees: Vec<OrderFeeRuleV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OrderFillAmountsV1 {
    pub lots: i64,
    pub notional_count: i64,
    /// Each fee keeps its own native currency and sign; never convert for spending.
    pub fees: Vec<(u32, i64)>,
    pub quote_fee_debit_count: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderQuoteBudgetModeV1 {
    TradeNotional,
    FeeInclusive,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderQuoteBudgetV1 {
    pub target_count: i64,
    pub spent_notional_count: i64,
    pub spent_quote_fee_debit_count: i64,
    pub mode: OrderQuoteBudgetModeV1,
}

impl OrderQuoteBudgetV1 {
    pub fn remaining(self) -> FinancialResult<i64> {
        if self.target_count < 0
            || self.spent_notional_count < 0
            || self.spent_quote_fee_debit_count < 0
        {
            return Err(FinancialErrorV1::InvalidInput(
                "negative quote budget or spend",
            ));
        }
        let spent = i128::from(self.spent_notional_count)
            + if self.mode == OrderQuoteBudgetModeV1::FeeInclusive {
                i128::from(self.spent_quote_fee_debit_count)
            } else {
                0
            };
        i64::try_from(i128::from(self.target_count) - spent)
            .ok()
            .filter(|remaining| *remaining >= 0)
            .ok_or(FinancialErrorV1::InvalidInput("quote budget overrun"))
    }

    pub fn consumed_by(self, fill: &OrderFillAmountsV1) -> FinancialResult<i64> {
        fill.notional_count
            .checked_add(if self.mode == OrderQuoteBudgetModeV1::FeeInclusive {
                fill.quote_fee_debit_count
            } else {
                0
            })
            .ok_or(FinancialErrorV1::Overflow)
    }

    pub fn commit(&mut self, fill: &OrderFillAmountsV1) -> FinancialResult<()> {
        if fill.notional_count < 0
            || fill.quote_fee_debit_count < 0
            || self.consumed_by(fill)? > self.remaining()?
        {
            return Err(FinancialErrorV1::InvalidInput("quote budget overrun"));
        }
        let notional = self
            .spent_notional_count
            .checked_add(fill.notional_count)
            .ok_or(FinancialErrorV1::Overflow)?;
        let fees = self
            .spent_quote_fee_debit_count
            .checked_add(fill.quote_fee_debit_count)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.spent_notional_count = notional;
        self.spent_quote_fee_debit_count = fees;
        Ok(())
    }
}

impl OrderFillMathV1 {
    pub fn validate(&self) -> FinancialResult<()> {
        if self.multiplier.coefficient() <= 0
            || !(-1..=1).contains(&self.quote_principal_sign)
            || self.fees.len() > 16
            || self.currencies.len() > 256
            || self.currencies.get(self.quote_currency as usize) != Some(&self.quote)
        {
            return Err(FinancialErrorV1::InvalidInput("order money binding"));
        }
        for fee in &self.fees {
            if fee.minimum_count < 0 || fee.currency as usize >= self.currencies.len() {
                return Err(FinancialErrorV1::InvalidInput("order fee currency/minimum"));
            }
        }
        Ok(())
    }

    pub fn amounts(&self, lots: i64, price: ExactDecimalV1) -> FinancialResult<OrderFillAmountsV1> {
        self.validate()?;
        if lots <= 0 || price.coefficient() <= 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "positive order lots/price required",
            ));
        }
        let quantity = self.quantity_quantum.step();
        let signed_lots = lots
            .checked_mul(if self.quote_principal_sign == 0 {
                1
            } else {
                i64::from(self.quote_principal_sign)
            })
            .ok_or(FinancialErrorV1::Overflow)?;
        let notional_count = if self.inverse_notional {
            self.quote.quantum.product_divided_count(
                &[quantity, self.multiplier],
                signed_lots,
                price,
                self.quote.rounding,
            )?
        } else {
            self.quote.quantum.product_ratio_count(
                &[quantity, price, self.multiplier],
                signed_lots,
                1,
                self.quote.rounding,
            )?
        }
        .checked_abs()
        .ok_or(FinancialErrorV1::Overflow)?;
        if notional_count <= 0 {
            return Err(FinancialErrorV1::InvalidInput("zero quote after rounding"));
        }
        let mut fees = Vec::with_capacity(self.fees.len());
        let mut quote_fee_debit_count = 0_i64;
        for fee in &self.fees {
            let count = self.fee_count(fee, lots, price)?;
            if fee.currency == self.quote_currency {
                quote_fee_debit_count = quote_fee_debit_count
                    .checked_add(count.max(0))
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
            fees.push((fee.currency, count));
        }
        Ok(OrderFillAmountsV1 {
            lots,
            notional_count,
            fees,
            quote_fee_debit_count,
        })
    }

    fn fee_count(
        &self,
        fee: &OrderFeeRuleV1,
        lots: i64,
        price: ExactDecimalV1,
    ) -> FinancialResult<i64> {
        let currency = &self.currencies[fee.currency as usize];
        let raw = self.raw_fee_count(fee, lots, price, currency.rounding)?;
        Ok(if fee.rate.coefficient() < 0 {
            raw.min(-fee.minimum_count)
        } else {
            raw.max(fee.minimum_count)
        })
    }

    fn raw_fee_count(
        &self,
        fee: &OrderFeeRuleV1,
        lots: i64,
        price: ExactDecimalV1,
        rounding: RoundingMode,
    ) -> FinancialResult<i64> {
        let currency = &self.currencies[fee.currency as usize];
        let quantity = self.quantity_quantum.step();
        if self.inverse_notional && fee.basis == OrderFeeBasisV1::QuoteNotional {
            return Ok(currency.quantum.product_divided_count(
                &[quantity, self.multiplier, fee.rate],
                lots,
                price,
                rounding,
            )?);
        }
        let factors = match fee.basis {
            OrderFeeBasisV1::QuoteNotional => vec![quantity, price, self.multiplier, fee.rate],
            OrderFeeBasisV1::BaseQuantity => vec![quantity, self.multiplier, fee.rate],
            OrderFeeBasisV1::NativePerLot => vec![fee.rate],
        };
        Ok(currency
            .quantum
            .product_ratio_count(&factors, lots, 1, rounding)?)
    }

    pub(crate) fn funded_spot_sell_lots(
        &self,
        base: u32,
        price: ExactDecimalV1,
        lots: i64,
        capacity: i128,
        split_reserve: bool,
    ) -> FinancialResult<i64> {
        if lots == 0 || capacity <= 0 {
            return Ok(0);
        }
        let spec = &self.currencies[base as usize];
        let per_lot = i128::from(
            spec.quantum
                .count(self.quantity_quantum.step(), RoundingMode::Exact)?,
        );
        let step = self.exact_lot_multiple(price)?;
        let principal_bound = (capacity / per_lot).min(i128::from(lots)) as i64 / step;
        if !self
            .fees
            .iter()
            .any(|fee| fee.currency == base && fee.rate.coefficient() >= 0)
        {
            return Ok(principal_bound * step);
        }
        let (mut low, mut high) = (0, principal_bound);
        while low < high {
            let middle = high - (high - low) / 2;
            let quantity = middle * step;
            let fee = if split_reserve {
                self.split_fee_debit_bounds(quantity, price).map(|bounds| {
                    bounds
                        .into_iter()
                        .filter(|(currency, _)| *currency == base)
                        .map(|(_, count)| i128::from(count))
                        .sum::<i128>()
                })
            } else {
                self.fees
                    .iter()
                    .filter(|fee| fee.currency == base && fee.rate.coefficient() >= 0)
                    .try_fold(0_i128, |sum, fee| {
                        Ok(sum + i128::from(self.fee_count(fee, quantity, price)?))
                    })
            };
            match fee {
                Ok(fee) if i128::from(quantity) * per_lot + fee <= capacity => low = middle,
                Ok(_) | Err(FinancialErrorV1::Overflow) => high = middle - 1,
                Err(error) => return Err(error),
            }
        }
        Ok(low * step)
    }

    /// Exact posting policies can impose a coarser fill lattice than the
    /// instrument lot alone. Return its minimum lot-count multiple, preserving
    /// currency policy instead of replacing an off-grid amount by an epsilon.
    pub fn exact_lot_multiple(&self, price: ExactDecimalV1) -> FinancialResult<i64> {
        self.validate()?;
        if price.coefficient() <= 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "positive order price required",
            ));
        }
        let quantity = self.quantity_quantum.step();
        let mut multiple = 1_i64;
        let mut include = |step: i64| -> FinancialResult<()> {
            let (mut a, mut b) = (multiple, step);
            while b != 0 {
                (a, b) = (b, a % b);
            }
            multiple = (multiple / a)
                .checked_mul(step)
                .ok_or(FinancialErrorV1::Overflow)?;
            Ok(())
        };
        if self.quote.rounding == RoundingMode::Exact {
            include(
                self.quote
                    .quantum
                    .product_count_step(&[quantity, price, self.multiplier])?,
            )?;
        }
        for fee in &self.fees {
            let currency = &self.currencies[fee.currency as usize];
            if currency.rounding != RoundingMode::Exact {
                continue;
            }
            let factors = match fee.basis {
                OrderFeeBasisV1::QuoteNotional => vec![quantity, price, self.multiplier, fee.rate],
                OrderFeeBasisV1::BaseQuantity => vec![quantity, self.multiplier, fee.rate],
                OrderFeeBasisV1::NativePerLot => vec![fee.rate],
            };
            include(currency.quantum.product_count_step(&factors)?)?;
        }
        Ok(multiple)
    }

    /// Conservative reservation, NOT actual fee posting. On each exact tradable
    /// lattice block, ceil the positive unrounded fee before multiplying. Any
    /// partition into larger fills is bounded by that sum, including when the
    /// configured per-fill rounding makes a minimum block's actual fee zero.
    pub fn split_fee_debit_bounds(
        &self,
        lots: i64,
        price: ExactDecimalV1,
    ) -> FinancialResult<Vec<(u32, i64)>> {
        let step = self.exact_lot_multiple(price)?;
        if lots <= 0 || lots % step != 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "fee reserve requires exact positive lot blocks",
            ));
        }
        self.fees
            .iter()
            .map(|fee| {
                if fee.rate.coefficient() < 0 {
                    return Ok((fee.currency, 0));
                }
                let per_block = self
                    .raw_fee_count(fee, step, price, RoundingMode::Ceiling)?
                    .max(fee.minimum_count);
                Ok((
                    fee.currency,
                    per_block
                        .checked_mul(lots / step)
                        .ok_or(FinancialErrorV1::Overflow)?,
                ))
            })
            .collect()
    }

    /// Principal bound for a spot buy. Positive rounding of an aggregate
    /// notional is not additive across partial fills; round each exact minimum
    /// block upward for reservation without changing actual execution amounts.
    pub fn split_quote_principal_debit_bound(
        &self,
        lots: i64,
        price: ExactDecimalV1,
    ) -> FinancialResult<i64> {
        let step = self.exact_lot_multiple(price)?;
        if lots <= 0 || lots % step != 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "principal reserve requires exact positive lot blocks",
            ));
        }
        if self.quote_principal_sign >= 0 {
            return Ok(0);
        }
        let block = self.quote.quantum.product_ratio_count(
            &[self.quantity_quantum.step(), price, self.multiplier],
            step,
            1,
            RoundingMode::Ceiling,
        )?;
        block
            .checked_mul(lots / step)
            .ok_or(FinancialErrorV1::Overflow)
    }

    /// Bounded logarithmic sizing in lot counts. Anticipated rebates do not
    /// finance extra accepted size; actual signed rebates still post in account.
    pub fn affordable_lots(
        &self,
        budget: OrderQuoteBudgetV1,
        maximum_lots: i64,
        price: ExactDecimalV1,
    ) -> FinancialResult<i64> {
        self.validate()?;
        if maximum_lots < 0 || price.coefficient() <= 0 {
            return Err(FinancialErrorV1::InvalidInput("order budget bound/price"));
        }
        let available = budget.remaining()?;
        let step = self.exact_lot_multiple(price)?;
        let (mut low, mut high) = (0_i64, maximum_lots / step);
        while low < high {
            let middle = low + (high - low) / 2 + (high - low) % 2;
            let amounts = self.amounts(middle * step, price);
            let fits = match amounts {
                Ok(ref fill) => budget.consumed_by(fill)? <= available,
                Err(FinancialErrorV1::Overflow) => false,
                // Subquantum values are not a tradable fill, but can lie below
                // valid larger quantities. Treat them as affordable for search;
                // final validation below prevents a zero-value execution.
                Err(FinancialErrorV1::InvalidInput("zero quote after rounding")) => true,
                Err(error) => return Err(error),
            };
            if fits {
                low = middle;
            } else {
                high = middle - 1;
            }
        }
        let low = low * step;
        if low > 0
            && matches!(
                self.amounts(low, price),
                Err(FinancialErrorV1::InvalidInput("zero quote after rounding"))
            )
        {
            return Ok(0);
        }
        Ok(low)
    }
}

#[cfg(test)]
#[path = "budget_v1_tests.rs"]
mod tests;
