//! Tell a real lack of margin from float rounding.
//!
//! A shortage is real when it is at least one native unit of a currency the
//! account holds. Anything smaller is rounding, and rounding grows with the
//! amounts the values were computed from, not with their difference.
use super::{invalid, policy::tolerance, pool_admission::has_deficit as has_pool_deficit};
use crate::account::{native_currency::*, risk::*};

/// The largest difference of two account values that is not money.
fn value_noise(a: f64, b: f64, quantum: f64, gross: f64) -> f64 {
    tolerance(a, b)
        .min(quantum * 0.5)
        .max(2.0 * f64::EPSILON * (gross + a.abs().max(b.abs())))
}

/// One native unit of every priced currency, in the reporting currency.
pub(in crate::account::carry::orders) struct MoneyUnitsV1(Vec<Option<f64>>);

impl MoneyUnitsV1 {
    pub(in crate::account::carry::orders) fn new(
        plan: &FinancialPlanV1,
        frame: &FinancialValuationFrameV1,
    ) -> FinancialResult<Self> {
        let values = plan
            .currencies
            .iter()
            .enumerate()
            .map(|(index, spec)| {
                let rate = if index == frame.reporting_currency.0 as usize {
                    Some(1.0)
                } else {
                    frame
                        .fx_to_reporting
                        .get(index)
                        .and_then(|row| row.as_ref())
                        .map(|row| row.value)
                };
                rate.filter(|rate| rate.is_finite() && *rate > 0.0)
                    .map(|rate| native_float(spec, 1).map(|unit| unit * rate))
                    .transpose()
            })
            .collect::<FinancialResult<Vec<_>>>()?;
        if values.iter().all(Option::is_none) {
            return invalid("order risk reporting currency");
        }
        Ok(Self(values))
    }

    /// The least unit the accounts hold and the amounts behind their values.
    /// A currency without a balance cannot decide: it moved no money.
    fn scale<'a>(&self, accounts: impl Iterator<Item = &'a RiskUnitReportV1>) -> (f64, f64) {
        let (mut quantum, mut gross) = (f64::INFINITY, 0.0);
        for unit in accounts {
            gross += unit.gross_exposure.unwrap_or(0.0).abs();
            let horizon = unit.liquidity.first().map(|row| row.horizon);
            for row in &unit.liquidity {
                let count = [row.available_count, row.reserved_count, row.locked_count]
                    .iter()
                    .fold(0.0_f64, |sum, count| sum.max((*count as f64).abs()));
                let held = count != 0.0 || row.due_outflow_count != 0 || row.settlement_pending;
                if Some(row.horizon) != horizon || !held {
                    continue;
                }
                if let Some(Some(value)) = self.0.get(row.currency.0 as usize) {
                    quantum = quantum.min(*value);
                    gross += count * value;
                }
            }
        }
        if quantum.is_infinite() {
            quantum = self.0.iter().flatten().copied().fold(quantum, f64::min);
        }
        (quantum, gross)
    }

    /// Whether `shortfall` is a real lack of collateral for `margin`.
    pub(super) fn short<'a>(
        &self,
        accounts: impl Iterator<Item = &'a RiskUnitReportV1>,
        shortfall: f64,
        margin: f64,
        collateral: Option<f64>,
    ) -> bool {
        if shortfall <= 0.0 {
            return false;
        }
        let (quantum, gross) = self.scale(accounts);
        shortfall > value_noise(margin, collateral.unwrap_or(0.0), quantum, gross)
    }

    /// Whether `a` exceeds `b` by more than rounding.
    pub(super) fn above<'a>(
        &self,
        accounts: impl Iterator<Item = &'a RiskUnitReportV1>,
        a: f64,
        b: f64,
    ) -> bool {
        a > b && {
            let (quantum, gross) = self.scale(accounts);
            a > b + value_noise(a, b, quantum, gross)
        }
    }

    /// Whether the margin deficit of one account really grew. None when a
    /// value is missing.
    pub(in crate::account::carry::orders) fn worsened(
        &self,
        before: &RiskUnitReportV1,
        after: &RiskUnitReportV1,
    ) -> Option<bool> {
        let mut worse = false;
        for (old, new, margin) in [
            (
                before.initial_shortfall?,
                after.initial_shortfall?,
                after.initial_margin?,
            ),
            (
                before.maintenance_shortfall?,
                after.maintenance_shortfall?,
                after.maintenance_margin?,
            ),
        ] {
            worse |= self.short(
                std::iter::once(after),
                new,
                margin,
                after.eligible_collateral,
            ) && self.above([before, after].into_iter(), new, old);
        }
        Some(worse)
    }

    /// Whether any account, or the pool it belongs to, really lacks margin.
    pub(in crate::account::carry::orders) fn breached(
        &self,
        snapshot: &RiskSnapshotV1,
    ) -> FinancialResult<bool> {
        for pool in &snapshot.pools {
            if has_pool_deficit(snapshot, pool.pool_id, self)? {
                return Ok(true);
            }
        }
        Ok(snapshot
            .units
            .iter()
            .filter(|unit| {
                let pooled = |pool: &RiskMarginPoolV1| pool.accounts.contains(&unit.account);
                !snapshot.pools.iter().any(pooled)
            })
            .any(|unit| self.has_deficit(unit)))
    }

    /// A missing margin or collateral value is never treated as funded.
    pub(super) fn has_deficit(&self, unit: &RiskUnitReportV1) -> bool {
        [
            (unit.initial_shortfall, unit.initial_margin),
            (unit.maintenance_shortfall, unit.maintenance_margin),
        ]
        .into_iter()
        .any(|(shortfall, margin)| {
            shortfall.zip(margin).is_none_or(|(short, margin)| {
                self.short(
                    std::iter::once(unit),
                    short,
                    margin,
                    unit.eligible_collateral,
                )
            })
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn short(margin: f64, collateral: f64, quantum: f64, gross: f64) -> bool {
        (margin - collateral).max(0.0) > value_noise(margin, collateral, quantum, gross)
    }

    #[test]
    fn rounding_is_forgiven_and_one_quantum_is_not() {
        // 2 x 99.1 against 1000 - 801.8: equal money, different last digits.
        assert!(!short(198.200_000_000_000_02, 198.2, 0.01, 0.0));
        assert!(short(198.21, 198.2, 0.01, 0.0));
        for quantum in [0.01, 1e-6, 1e-8] {
            for scale in [1.0, 1e3, 1e5] {
                assert!(
                    short(scale + quantum, scale, quantum, scale),
                    "{quantum} {scale}"
                );
                assert!(!short(scale, scale + quantum, quantum, scale));
            }
        }
        // At 2e9 one step of a double is 2.4e-7: a cent and a millionth still
        // count, equality at that spacing passes.
        assert!(short(2e9 + 0.01, 2e9, 0.01, 0.0));
        assert!(short(2e9 + 1e-6, 2e9, 1e-6, 0.0));
        assert!(!short(2e9 + 2.4e-7, 2e9, 1e-6, 0.0));
        assert!(!short(2e9 + 2.4e-7, 2e9, 1e-8, 0.0));
    }

    #[test]
    fn rounding_follows_the_amounts_behind_a_small_result() {
        // 29 495.48 of cash minus 29 277.90 of loss against 217.58 of margin.
        let collateral = 29_495.48 - 29_277.90;
        let margin = 217.58;
        let gap = f64::abs(margin - collateral);
        assert!(gap > 2.0 * f64::EPSILON * margin);
        assert!(!short(
            margin.max(collateral),
            margin.min(collateral),
            1e-13,
            29_495.48
        ));
        assert!(short(217.59, 217.58, 1e-13, 29_495.48));
    }
}
