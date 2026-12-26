//! Realized cash counts from the original decimals, without a tolerance.
//!
//! `average_entry` stays the published binary64 average. A quotient such as
//! 559/6 has no such form, so booking reads the same average as a fraction. The
//! fractions are derived from the opening book and the committed operations;
//! no checkpoint, report or public position carries them.
use std::{cmp::Ordering, collections::BTreeMap};

use super::{
    transaction::{FinancialAccountV1, FinancialJournalV1},
    types::*,
};
use quantbt_domain::quantity_contract::{ExactDecimalV1, RoundingMode};

const MAX_COUNT: u64 = (1 << f64::MANTISSA_DIGITS) - 1;

/// Unsigned integer of any size: little-endian limbs, no leading zero limb.
#[derive(Clone, Debug, Eq, PartialEq)]
struct Natural(Vec<u64>);

impl Natural {
    fn new(value: u128) -> Self {
        Self(vec![value as u64, (value >> 64) as u64]).trimmed()
    }

    fn trimmed(mut self) -> Self {
        while self.0.last() == Some(&0) {
            self.0.pop();
        }
        self
    }

    fn is_zero(&self) -> bool {
        self.0.is_empty()
    }

    fn order(&self, other: &Self) -> Ordering {
        (self.0.len().cmp(&other.0.len()))
            .then_with(|| self.0.iter().rev().cmp(other.0.iter().rev()))
    }

    fn plus(&self, other: &Self) -> Self {
        let mut carry = 0;
        let mut out = Vec::with_capacity(self.0.len().max(other.0.len()) + 1);
        for index in 0..self.0.len().max(other.0.len()) {
            let limb = |value: &Self| u128::from(value.0.get(index).copied().unwrap_or(0));
            let sum = limb(self) + limb(other) + carry;
            out.push(sum as u64);
            carry = sum >> 64;
        }
        out.push(carry as u64);
        Self(out).trimmed()
    }

    /// `self - other`, for `other <= self`.
    fn less(&self, other: &Self) -> Self {
        let mut borrow = false;
        let mut out = self.0.clone();
        for (index, limb) in out.iter_mut().enumerate() {
            let (value, first) = limb.overflowing_sub(other.0.get(index).copied().unwrap_or(0));
            let (value, second) = value.overflowing_sub(u64::from(borrow));
            *limb = value;
            borrow = first || second;
        }
        debug_assert!(!borrow);
        Self(out).trimmed()
    }

    fn times(&self, other: &Self) -> Self {
        let mut out = vec![0; self.0.len() + other.0.len()];
        for (offset, &left) in self.0.iter().enumerate() {
            let mut carry = 0;
            for (index, &right) in other.0.iter().enumerate() {
                let sum =
                    u128::from(left) * u128::from(right) + u128::from(out[offset + index]) + carry;
                out[offset + index] = sum as u64;
                carry = sum >> 64;
            }
            out[offset + other.0.len()] = carry as u64;
        }
        Self(out).trimmed()
    }

    fn divided(&self, by: u64) -> (Self, u64) {
        let mut rest = 0;
        let mut out = self.0.clone();
        for limb in out.iter_mut().rev() {
            let value = (rest << 64) | u128::from(*limb);
            *limb = (value / u128::from(by)) as u64;
            rest = value % u128::from(by);
        }
        (Self(out).trimmed(), rest as u64)
    }

    /// Divide both by their greatest common divisor when one fits a limb.
    fn cancel(left: &mut Self, right: &mut Self) {
        let (small, large) = if right.0.len() == 1 {
            (right, left)
        } else {
            (left, right)
        };
        if small.0.len() != 1 {
            return;
        }
        let (mut divisor, mut rest) = (small.0[0], large.divided(small.0[0]).1);
        while rest != 0 {
            (divisor, rest) = (rest, divisor % rest);
        }
        if divisor > 1 {
            *small = small.divided(divisor).0;
            *large = large.divided(divisor).0;
        }
    }

    /// About 64 leading bits, and the power of two they are scaled by.
    fn leading(&self) -> (f64, i32) {
        let at = |back: usize| {
            (self.0.len().checked_sub(back)).map_or(0, |index| u128::from(self.0[index]))
        };
        let top = (at(1) << 64) | at(2);
        (top as f64, (self.0.len() as i32 - 2) * 64)
    }

    /// Quotient and remainder, or nothing above the largest cash count.
    fn quotient(&self, by: &Self) -> Option<(u64, Self)> {
        if self.order(by) == Ordering::Less {
            return Some((0, self.clone()));
        }
        let ((a, high), (b, low)) = (self.leading(), by.leading());
        let shift = high - low;
        if shift > 128 {
            return None;
        }
        let guess = a / b * 2f64.powi(shift);
        if guess > MAX_COUNT as f64 + 4.0 {
            return None;
        }
        // The guess is off by a few units at most; these loops make it exact.
        let mut quotient = guess as u64;
        let mut product = by.times(&Self::new(quotient.into()));
        while product.order(self) == Ordering::Greater {
            quotient -= 1;
            product = product.less(by);
        }
        let mut rest = self.less(&product);
        while rest.order(by) != Ordering::Less {
            quotient += 1;
            rest = rest.less(by);
        }
        (quotient <= MAX_COUNT).then_some((quotient, rest))
    }
}

/// An exact fraction. The denominator is never zero.
#[derive(Clone, Debug)]
pub(crate) struct Fraction {
    negative: bool,
    top: Natural,
    bottom: Natural,
}

impl Fraction {
    pub(crate) fn decimal(value: ExactDecimalV1) -> Self {
        Self {
            negative: value.coefficient() < 0,
            top: Natural::new(value.coefficient().unsigned_abs()),
            bottom: Natural::new(10u128.pow(value.scale())),
        }
    }

    pub(crate) fn whole(value: i64) -> Self {
        Self {
            negative: value < 0,
            top: Natural::new(value.unsigned_abs().into()),
            bottom: Natural::new(1),
        }
    }

    /// The decimal that a binary64 opening average was written as.
    fn written(value: f64) -> FinancialResult<Self> {
        if !value.is_finite() {
            return Err(FinancialErrorV1::Overflow);
        }
        let ten = Natural::new(10);
        let mut out = Self::whole(0);
        let mut decimals = false;
        for digit in value.abs().to_string().bytes() {
            if digit == b'.' {
                decimals = true;
                continue;
            }
            out.top = out
                .top
                .times(&ten)
                .plus(&Natural::new((digit - b'0').into()));
            if decimals {
                out.bottom = out.bottom.times(&ten);
            }
        }
        out.negative = value < 0.0;
        Ok(out)
    }

    fn sum(&self, other: &Self) -> Self {
        // Cancel shared denominator factors first: decimals keep one scale and
        // plain averages keep the inventory as their only denominator.
        let (mut left, mut right) = (self.bottom.clone(), other.bottom.clone());
        Natural::cancel(&mut left, &mut right);
        let (a, b) = (self.top.times(&right), other.top.times(&left));
        let (negative, top) = if self.negative == other.negative {
            (self.negative, a.plus(&b))
        } else if a.order(&b) == Ordering::Less {
            (other.negative, b.less(&a))
        } else {
            (self.negative, a.less(&b))
        };
        Self {
            negative,
            top,
            bottom: self.bottom.times(&right),
        }
    }

    pub(crate) fn minus(&self, other: &Self) -> Self {
        self.sum(&Self {
            negative: !other.negative,
            ..other.clone()
        })
    }

    pub(crate) fn times(&self, other: &Self) -> Self {
        let (mut a, mut b) = (self.top.clone(), other.top.clone());
        let (mut c, mut d) = (self.bottom.clone(), other.bottom.clone());
        if !a.is_zero() && !b.is_zero() {
            Natural::cancel(&mut a, &mut d);
            Natural::cancel(&mut b, &mut c);
        }
        Self {
            negative: self.negative != other.negative,
            top: a.times(&b),
            bottom: c.times(&d),
        }
    }

    pub(crate) fn inverted(&self) -> FinancialResult<Self> {
        if self.top.is_zero() {
            return Err(FinancialErrorV1::InvalidInput("inverse of a zero price"));
        }
        Ok(Self {
            negative: self.negative,
            top: self.bottom.clone(),
            bottom: self.top.clone(),
        })
    }

    pub(crate) fn or_zero(self) -> Self {
        if self.negative { Self::whole(0) } else { self }
    }

    /// Round once, from the exact value.
    pub(crate) fn count(&self, mode: RoundingMode) -> FinancialResult<i64> {
        let (whole, rest) = (self.top.quotient(&self.bottom)).ok_or(FinancialErrorV1::Overflow)?;
        let up = !rest.is_zero()
            && match mode {
                RoundingMode::Exact => {
                    return Err(FinancialErrorV1::InvalidInput("off-grid pricing PnL"));
                }
                RoundingMode::TowardZero => false,
                RoundingMode::Floor => self.negative,
                RoundingMode::Ceiling => !self.negative,
                RoundingMode::HalfEven => match rest.plus(&rest).order(&self.bottom) {
                    Ordering::Less => false,
                    Ordering::Equal => whole % 2 == 1,
                    Ordering::Greater => true,
                },
            };
        let count = whole + u64::from(up);
        if count > MAX_COUNT {
            return Err(FinancialErrorV1::Overflow);
        }
        Ok(if self.negative {
            -(count as i64)
        } else {
            count as i64
        })
    }
}

/// Exact average entry of one position; for an inverse contract, its reciprocal.
#[derive(Clone, Debug)]
pub(crate) struct CostBasisV1(Fraction);

impl CostBasisV1 {
    fn at(product: FinancialProductV1, price: &Fraction) -> FinancialResult<Self> {
        Ok(Self(if product == FinancialProductV1::Inverse {
            price.inverted()?
        } else {
            price.clone()
        }))
    }

    pub(crate) fn opening(product: FinancialProductV1, average: f64) -> FinancialResult<Self> {
        Self::at(product, &Fraction::written(average)?)
    }

    /// The basis after `lots` trade at `price` on `held` signed lots.
    pub(super) fn after_fill(
        this: Option<&Self>,
        product: FinancialProductV1,
        held: i64,
        lots: i64,
        price: ExactDecimalV1,
    ) -> FinancialResult<Option<Self>> {
        let after = add(held, lots)?;
        if after == 0 {
            return Ok(None);
        }
        let filled = Self::at(product, &Fraction::decimal(price))?;
        let Some(this) = this.filter(|_| held.signum() == after.signum()) else {
            return Ok(Some(filled)); // a new book, or the excess of a reversal
        };
        if held.signum() != lots.signum() {
            return Ok(Some(this.clone())); // a reduction keeps its average
        }
        let share = |lots: i64| -> FinancialResult<Fraction> {
            Ok(Fraction::whole(lots).times(&Fraction::whole(after).inverted()?))
        };
        // average + (price - average) * added / total never leaves the grid of
        // `average * held / total` plus `price * added / total`.
        let mut mean = (this.0.times(&share(held)?)).sum(&filled.0.times(&share(lots)?));
        Natural::cancel(&mut mean.top, &mut mean.bottom);
        Ok(Some(Self(mean)))
    }

    /// Whether a close trading in direction `side` at `price` has a gain on a
    /// linear position, before fees. False at exactly break-even.
    pub(crate) fn improves_at(&self, price: ExactDecimalV1, side: i8) -> bool {
        let gain = Fraction::decimal(price).minus(&self.0);
        !gain.top.is_zero() && gain.negative == (side > 0)
    }

    /// Cash counts realized by closing `closed` signed lots at `exit`.
    pub(crate) fn realized_count(
        &self,
        definition: &FinancialInstrumentV1,
        currency: &NativeCurrencySpecV1,
        rounding: RoundingMode,
        closed: i64,
        exit: &Fraction,
    ) -> FinancialResult<i64> {
        self.pnl_counts(definition, currency, closed, exit)?
            .count(rounding)
    }

    fn pnl_counts(
        &self,
        definition: &FinancialInstrumentV1,
        currency: &NativeCurrencySpecV1,
        lots: i64,
        exit: &Fraction,
    ) -> FinancialResult<Fraction> {
        let gain = if definition.product == FinancialProductV1::Inverse {
            self.0.minus(&exit.inverted()?)
        } else {
            exit.minus(&self.0)
        };
        scaled_cash(definition, currency, lots, &gain)
    }

    /// The same difference when `value` is already in settlement units.
    pub(crate) fn gain_count(
        &self,
        definition: &FinancialInstrumentV1,
        currency: &NativeCurrencySpecV1,
        lots: i64,
        value: &Fraction,
    ) -> FinancialResult<i64> {
        let gain = value.minus(&self.0);
        cash_count(definition, currency, currency.rounding, lots, &gain)
    }

    /// Premium originally paid for `lots`.
    pub(super) fn cost_count(
        &self,
        definition: &FinancialInstrumentV1,
        currency: &NativeCurrencySpecV1,
        lots: i64,
    ) -> FinancialResult<i64> {
        cash_count(definition, currency, currency.rounding, lots, &self.0)
    }
}

/// `lots * lot size * multiplier * value_per_unit`, in cash counts.
pub(crate) fn cash_count(
    definition: &FinancialInstrumentV1,
    currency: &NativeCurrencySpecV1,
    rounding: RoundingMode,
    lots: i64,
    value_per_unit: &Fraction,
) -> FinancialResult<i64> {
    scaled_cash(definition, currency, lots, value_per_unit)?.count(rounding)
}

fn scaled_cash(
    definition: &FinancialInstrumentV1,
    currency: &NativeCurrencySpecV1,
    lots: i64,
    value_per_unit: &Fraction,
) -> FinancialResult<Fraction> {
    Ok(Fraction::whole(lots)
        .times(&Fraction::decimal(definition.quantity_quantum.step()))
        .times(&Fraction::decimal(definition.multiplier))
        .times(&Fraction::decimal(currency.quantum.step()).inverted()?)
        .times(value_per_unit))
}

impl FinancialAccountV1 {
    /// Unrounded native counts for a mark already validated by full_valuation.
    /// Use the same decimal interpretation as an opening average.
    pub(crate) fn marked_pnl_counts(
        &self,
        key: PositionKeyV1,
        mark: f64,
    ) -> FinancialResult<Fraction> {
        let Some(basis) = self.cost_basis(key)? else {
            return Ok(Fraction::whole(0));
        };
        let (_, instrument, _) = split_position_key_v1(key)?;
        let definition = &self.plan.instruments[instrument.0 as usize];
        let currency = &self.plan.currencies[definition.settlement.0 as usize];
        basis.pnl_counts(
            definition,
            currency,
            self.state.positions[&key].lots,
            &Fraction::written(mark)?,
        )
    }

    /// Basis of one open position on this account and an uncommitted journal.
    pub(super) fn staged_basis(
        &self,
        journal: &FinancialJournalV1,
        key: PositionKeyV1,
    ) -> FinancialResult<Option<CostBasisV1>> {
        match journal.bases.get(&key) {
            Some(basis) => Ok(basis.clone()),
            None => self.cost_basis(key),
        }
    }

    /// Nothing for a flat position. A missing entry is derived again.
    pub(crate) fn cost_basis(&self, key: PositionKeyV1) -> FinancialResult<Option<CostBasisV1>> {
        if self
            .state
            .positions
            .get(&key)
            .is_none_or(|row| row.lots == 0)
        {
            return Ok(None);
        }
        if let Some(basis) = self.bases.get(&key) {
            return Ok(Some(basis.clone()));
        }
        (self.derived_bases()?.remove(&key))
            .ok_or(FinancialErrorV1::InvalidInput("position without fills"))
            .map(Some)
    }

    /// Opening averages plus every committed fill, as last corrected. A key is
    /// left out if its history does not lead to the lots now held.
    pub(super) fn derived_bases(&self) -> FinancialResult<BTreeMap<PositionKeyV1, CostBasisV1>> {
        use FinancialOperationKindV1 as K;
        let product = |key: PositionKeyV1| -> FinancialResult<FinancialProductV1> {
            let (_, instrument, _) = split_position_key_v1(key)?;
            let definition = self.plan.instruments.get(instrument.0 as usize);
            Ok(definition
                .ok_or(FinancialErrorV1::UnknownInstrument)?
                .product)
        };
        let mut book = BTreeMap::new();
        for (&key, row) in &self.opening.positions {
            if row.lots != 0 {
                let basis = CostBasisV1::opening(product(key)?, row.average_entry)?;
                book.insert(key, (row.lots, basis));
            }
        }
        let mut corrected = BTreeMap::new();
        for operation in &self.history {
            if let K::Correction {
                target,
                replacement,
            } = &operation.kind
            {
                corrected.insert(*target, replacement.as_ref());
            }
        }
        for original in &self.history {
            let fact = corrected
                .get(&original.operation_id)
                .copied()
                .unwrap_or(original);
            if let Some((account, instrument, side, lots, price)) = fact.kind.position_fill() {
                let key = position_key_v1(account, instrument, side)?;
                let (held, basis) = match book.remove(&key) {
                    Some((held, basis)) => (held, Some(basis)),
                    None => (0, None),
                };
                let after = if lots == 0 {
                    basis // a bust
                } else {
                    CostBasisV1::after_fill(basis.as_ref(), product(key)?, held, lots, price)?
                };
                if let Some(basis) = after {
                    book.insert(key, (add(held, lots)?, basis));
                }
            } else if let K::PositionSettlement {
                account,
                instrument,
                price,
                close,
                ..
            } = fact.kind
            {
                let key = (account, instrument);
                if close {
                    book.remove(&key);
                } else if let Some((_, basis)) = book.get_mut(&key) {
                    *basis = CostBasisV1::at(product(key)?, &Fraction::decimal(price))?;
                }
            }
        }
        Ok(book
            .into_iter()
            .filter(|(key, (lots, _))| {
                self.state
                    .positions
                    .get(key)
                    .is_some_and(|row| row.lots == *lots)
            })
            .map(|(key, (_, basis))| (key, basis))
            .collect())
    }
}

#[cfg(test)]
#[path = "exact_basis_tests.rs"]
mod tests;
