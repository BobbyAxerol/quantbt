//! Compensated reduction of already-valued financial components.
use super::native_currency::{FinancialErrorV1, FinancialResult};

#[derive(Clone, Copy, Default)]
pub(super) struct FiniteSum {
    sum: f64,
    correction: f64,
}

impl FiniteSum {
    pub(super) fn add(&mut self, value: f64) -> FinancialResult<()> {
        let next = self.sum + value;
        if !next.is_finite() {
            return Err(FinancialErrorV1::Overflow);
        }
        // Neumaier summation also retains the residual when the new term
        // exceeds the magnitude of the running sum.
        let residual = if self.sum.abs() >= value.abs() {
            (self.sum - next) + value
        } else {
            (value - next) + self.sum
        };
        let correction = self.correction + residual;
        if !correction.is_finite() {
            return Err(FinancialErrorV1::Overflow);
        }
        self.sum = next;
        self.correction = correction;
        Ok(())
    }

    pub(super) fn merge(&mut self, value: Self) -> FinancialResult<()> {
        self.add(value.sum)?;
        self.add(value.correction)
    }

    pub(super) fn value(self) -> FinancialResult<f64> {
        let value = self.sum + self.correction;
        if !value.is_finite() {
            return Err(FinancialErrorV1::Overflow);
        }
        Ok(value)
    }
}
