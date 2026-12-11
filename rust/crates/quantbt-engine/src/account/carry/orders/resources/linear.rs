//! Bound the signed cash a futures position can realize across split fills.
use crate::account::native_currency::{
    FinancialErrorV1, FinancialInstrumentV1, FinancialPositionV1, FinancialProductV1,
    FinancialResult, NativeCurrencySpecV1, book_float, decimal_float, product_position_delta,
};
use quantbt_domain::quantity_contract::{ExactDecimalV1, RoundingMode};

// Exact per-fill pricing is cheap for ordinary small remainders. Larger orders
// use a directed, constant-time bound over every partition.
const EXACT_PARTITION_LOTS: usize = 32;
const MAX_EXACT_INTEGER: i128 = 9_007_199_254_740_991;

pub(super) struct FuturesCloseCashBound<'a> {
    pub(super) definition: &'a FinancialInstrumentV1,
    pub(super) position: FinancialPositionV1,
    pub(super) price: ExactDecimalV1,
    pub(super) currency: &'a NativeCurrencySpecV1,
}

impl FuturesCloseCashBound<'_> {
    pub(super) fn extra_for_partitions(&self, lots: i64) -> FinancialResult<i64> {
        let inventory = self
            .position
            .lots
            .checked_abs()
            .ok_or(FinancialErrorV1::Overflow)?;
        let closed = lots.min(inventory);
        if closed <= 1 {
            return Ok(0);
        }
        let price = decimal_float(self.price)?;
        let multiplier = decimal_float(self.definition.multiplier)?;
        let old_qty = decimal_float(
            self.definition
                .quantity_quantum
                .amount(self.position.lots)?,
        )?;
        let realized = |lots| {
            let qty = decimal_float(self.definition.quantity_quantum.amount(lots)?)?;
            Ok::<_, FinancialErrorV1>(
                product_position_delta(
                    self.definition.product,
                    old_qty,
                    self.position.average_entry,
                    -old_qty.signum() * qty,
                    price,
                    multiplier,
                )
                .realized_pnl,
            )
        };
        let aggregate = book_float(self.currency, realized(closed)?)?;
        let minimum = if closed <= EXACT_PARTITION_LOTS as i64 {
            let mut rounding = self.currency.clone();
            // An off-grid hypothetical fill cannot be posted with Exact
            // rounding. Flooring includes it only as a lower cash bound.
            if rounding.rounding == RoundingMode::Exact {
                rounding.rounding = RoundingMode::Floor;
            }
            let mut prices = [0i64; EXACT_PARTITION_LOTS + 1];
            let mut min_cash = prices;
            for total in 1..=closed as usize {
                prices[total] = book_float(&rounding, realized(total as i64)?)?;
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
            let one = realized(1)?;
            let delta = price - self.position.average_entry;
            // Exact integer factors keep every partition on the same binary
            // lattice. Otherwise allow for decimal-to-binary conversion and
            // the multiply/divide roundoff of both the unit and any chunk.
            // Decimal steps and nonzero price differences here are normal.
            let lower = if self.exact_integer_cash_path(closed, delta) {
                one
            } else {
                one - one.abs() * (16.0 * f64::EPSILON)
            };
            let mut rounding = self.currency.clone();
            rounding.rounding = RoundingMode::Floor;
            book_float(&rounding, lower)?
                .checked_mul(closed)
                .ok_or(FinancialErrorV1::Overflow)?
        };
        aggregate
            .checked_sub(minimum.min(aggregate))
            .ok_or(FinancialErrorV1::Overflow)
    }

    fn exact_integer_cash_path(&self, lots: i64, delta: f64) -> bool {
        let qty = self.definition.quantity_quantum.step();
        let multiplier = self.definition.multiplier;
        let settlement = self.currency.quantum.step();
        if self.definition.product != FinancialProductV1::Linear
            || delta.fract() != 0.0
            || delta.abs() > MAX_EXACT_INTEGER as f64
            || self.price.scale() != 0
            || self.price.coefficient() > MAX_EXACT_INTEGER
            || self.position.average_entry.fract() != 0.0
            || self.position.average_entry.abs() > MAX_EXACT_INTEGER as f64
            || qty.scale() != 0
            || multiplier.scale() != 0
            || settlement.scale() != 0
            || !u64::try_from(settlement.coefficient()).is_ok_and(u64::is_power_of_two)
        {
            return false;
        }
        i128::from(lots)
            .checked_mul(qty.coefficient())
            .and_then(|total| total.checked_mul(delta.abs() as i128))
            .and_then(|total| total.checked_mul(multiplier.coefficient()))
            .is_some_and(|total| total <= MAX_EXACT_INTEGER)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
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
            position: FinancialPositionV1 {
                lots: inventory,
                average_entry: 100.0,
                realized_native_count: 0,
            },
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
