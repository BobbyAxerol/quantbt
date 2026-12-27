//! Bound the signed cash a futures position can realize across split fills.
use crate::account::native_currency::{
    CostBasisV1, FinancialErrorV1, FinancialInstrumentV1, FinancialResult, Fraction,
    NativeCurrencySpecV1,
};
use quantbt_domain::quantity_contract::{ExactDecimalV1, RoundingMode};

// Exact per-fill pricing is cheap for ordinary small remainders. Larger orders
// use a directed, constant-time bound over every partition.
const EXACT_PARTITION_LOTS: usize = 32;

pub(super) struct FuturesCloseCashBound<'a> {
    pub(super) definition: &'a FinancialInstrumentV1,
    pub(super) inventory: i64,
    pub(super) basis: CostBasisV1,
    pub(super) price: ExactDecimalV1,
    pub(super) currency: &'a NativeCurrencySpecV1,
}

impl FuturesCloseCashBound<'_> {
    pub(super) fn extra_for_partitions(&self, lots: i64) -> FinancialResult<i64> {
        let inventory = self
            .inventory
            .checked_abs()
            .ok_or(FinancialErrorV1::Overflow)?;
        let closed = lots.min(inventory);
        if closed <= 1 {
            return Ok(0);
        }
        let price = Fraction::decimal(self.price);
        let count = |lots: i64, rounding| {
            self.basis.realized_count(
                self.definition,
                self.currency,
                rounding,
                lots * self.inventory.signum(),
                &price,
            )
        };
        let aggregate = count(closed, self.currency.rounding)?;
        let minimum = if closed <= EXACT_PARTITION_LOTS as i64 {
            let rounding = match self.currency.rounding {
                RoundingMode::Exact => RoundingMode::Floor,
                rounding => rounding,
            };
            let mut prices = [0i64; EXACT_PARTITION_LOTS + 1];
            let mut min_cash = prices;
            for total in 1..=closed as usize {
                prices[total] = count(total as i64, rounding)?;
                let mut value = prices[total];
                for first in 1..total {
                    let sum = prices[first]
                        .checked_add(min_cash[total - first])
                        .ok_or(FinancialErrorV1::Overflow)?;
                    value = value.min(sum);
                }
                min_cash[total] = value;
            }
            min_cash[closed as usize]
        } else {
            // Every chunk of k lots books at least k times the floor of one lot.
            count(1, RoundingMode::Floor)?
                .checked_mul(closed)
                .ok_or(FinancialErrorV1::Overflow)?
        };
        aggregate
            .checked_sub(minimum.min(aggregate))
            .ok_or(FinancialErrorV1::Overflow)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::account::native_currency::FinancialProductV1;
    use quantbt_domain::{
        ids::CurrencyId,
        quantity_contract::{DecimalQuantumV1, PriceDomain},
    };

    fn extra(inventory: i64, price: &str) -> i64 {
        let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
        let definition = FinancialInstrumentV1 {
            settlement: CurrencyId(0),
            quantity_quantum: quantum,
            multiplier: "1".parse().unwrap(),
            product: FinancialProductV1::Linear,
            price_domain: PriceDomain::Positive,
        };
        let currency = NativeCurrencySpecV1 {
            quantum,
            rounding: RoundingMode::HalfEven,
            principal_limit: 0,
        };
        FuturesCloseCashBound {
            definition: &definition,
            currency: &currency,
            inventory,
            basis: CostBasisV1::opening(FinancialProductV1::Linear, 100.0).unwrap(),
            price: price.parse().unwrap(),
        }
        .extra_for_partitions(inventory.abs())
        .unwrap()
    }

    #[test]
    fn excess_loss_and_unearned_aggregate_credit_are_reserved_on_both_sides() {
        for (inventory, price) in [(2, "99.4"), (-2, "100.6"), (2, "100.4"), (-2, "99.6")] {
            assert_eq!(extra(inventory, price), 1);
        }
    }

    #[test]
    fn the_worst_small_partition_can_use_multi_lot_fills() {
        // Twenty lots at -0.4 round to -8 together, zero individually,
        // and -10 at worst in ten two-lot fills.
        assert_eq!(extra(20, "99.6"), 2);
    }

    #[test]
    fn large_volume_keeps_exact_integer_cash_and_bounds_rounded_debits() {
        assert_eq!(extra(100, "60"), 0);
        assert_eq!(extra(-100, "140"), 0);
        assert_eq!(extra(100, "99.4"), 40);
        assert_eq!(extra(-100, "99.6"), 40);
    }
}
