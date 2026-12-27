//! Compensated reduction of already-valued financial components.
use super::native_currency::{FinancialErrorV1, FinancialResult};

#[derive(Clone, Copy, Default)]
pub(super) struct FiniteSum {
    sum: f64,
    correction: f64,
}

/// Round the running total once and carry the discarded part to the next posting.
pub(super) fn accumulate(total: &mut f64, residual: &mut f64, amount: f64) {
    let next = *total + amount;
    let tail = *residual + addition_error(*total, amount, next);
    *total = next + tail;
    *residual = addition_error(next, tail, *total);
}

pub(super) fn addition_error(a: f64, b: f64, sum: f64) -> f64 {
    if a.abs() >= b.abs() {
        (a - sum) + b
    } else {
        (b - sum) + a
    }
}

impl FiniteSum {
    pub(super) fn add(&mut self, value: f64) -> FinancialResult<()> {
        let next = self.sum + value;
        if !next.is_finite() {
            return Err(FinancialErrorV1::Overflow);
        }
        // Neumaier summation also retains the residual when the new term
        // exceeds the magnitude of the running sum.
        let residual = addition_error(self.sum, value, next);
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

// A price difference with a basis correction is already a two-part
// number. Multiplication can leave two more low parts. Carry these
// through offsetting fills, including when the net becomes exactly zero.
pub(super) type PostingTail = [f64; 3];

#[inline]
pub(super) fn post(total: &mut f64, tail: &mut PostingTail, mut value: f64) {
    if value == 0. {
        return;
    }
    let next = *total + value;
    value = addition_error(*total, value, next);
    *total = next;
    if value == 0. && *tail == [0.; 3] {
        return;
    }
    for part in tail.iter_mut() {
        let sum = *part + value;
        value = addition_error(*part, value, sum);
        *part = sum;
        if value == 0. {
            break;
        }
    }
    // A large cancellation may promote the low parts into the visible sum.
    for i in (1..tail.len()).rev() {
        let sum = tail[i - 1] + tail[i];
        tail[i] = addition_error(tail[i - 1], tail[i], sum);
        tail[i - 1] = sum;
    }
    let sum = *total + tail[0];
    tail[0] = addition_error(*total, tail[0], sum);
    *total = sum;
}
