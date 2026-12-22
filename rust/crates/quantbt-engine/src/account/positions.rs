use super::finite_sum::{FiniteSum, PostingTail, accumulate, addition_error, post};
use quantbt_domain::enums::Side;
use quantbt_domain::ids::SymbolId;

/// Pure, deterministic result of changing a linear position. It gives the
/// execution layer a preview before margin reservation is committed.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct PositionDelta {
    pub new_qty: f64,
    pub new_avg_entry: f64,
    pub realized_pnl: f64,
    pub closed_qty: f64,
    pub opened_qty: f64,
    pub notional_delta: f64,
}

#[must_use]
pub fn preview_position_delta(
    old_qty: f64,
    old_avg_entry: f64,
    side: Side,
    fill_qty: f64,
    fill_price: f64,
    contract_size: f64,
) -> PositionDelta {
    let signed_fill = fill_qty * side as i8 as f64;
    let new_qty = old_qty + signed_fill;
    let same_direction = old_qty == 0.0 || old_qty.signum() == signed_fill.signum();
    if same_direction {
        let new_avg_entry = if new_qty == 0.0 {
            0.0
        } else if old_qty == 0.0 {
            fill_price
        } else {
            ((old_qty.abs() * old_avg_entry) + (fill_qty * fill_price)) / new_qty.abs()
        };
        return PositionDelta {
            new_qty,
            new_avg_entry,
            opened_qty: fill_qty,
            notional_delta: signed_fill * fill_price * contract_size,
            ..PositionDelta::default()
        };
    }

    let closed_qty = old_qty.abs().min(fill_qty);
    let realized_pnl = closed_qty * (fill_price - old_avg_entry) * old_qty.signum() * contract_size;
    let opened_qty = (fill_qty - closed_qty).max(0.0);
    let new_avg_entry = if new_qty == 0.0 {
        0.0
    } else if opened_qty > 0.0 {
        fill_price
    } else {
        old_avg_entry
    };
    PositionDelta {
        new_qty,
        new_avg_entry,
        realized_pnl,
        closed_qty,
        opened_qty,
        notional_delta: signed_fill * fill_price * contract_size,
    }
}

// Represent the unrounded entry notional as abs(qty) * avg_entry + basis_tail.
// Work relative to the provisional average so that fractional lots at one
// price never manufacture profit from rounding the sum of their quantities.
fn entry_tail(old: (f64, f64), fill: (f64, f64), average: f64, prior: f64) -> f64 {
    let mut residual = FiniteSum::default();
    for (qty, price) in [old, fill] {
        for (value, weight) in [(price, qty), (average, -qty)] {
            let high = weight * value;
            if residual.add(high).is_err() || residual.add(weight.mul_add(value, -high)).is_err() {
                return f64::NAN;
            }
        }
    }
    if residual.add(prior).is_err() {
        return f64::NAN;
    }
    residual.value().unwrap_or(f64::NAN)
}

// Keep the low part until the cumulative posting. Large gains and losses
// on two partial exits can cancel, exposing even a single rounded fill.
fn linear_pnl(
    qty: f64,
    price: f64,
    average: f64,
    basis_tail: f64,
    multiplier: f64,
) -> (f64, PostingTail) {
    let change = price - average;
    let mut value = qty * change;
    let mut tail = qty.mul_add(change, -value);
    accumulate(
        &mut value,
        &mut tail,
        qty * addition_error(price, -average, change),
    );
    accumulate(&mut value, &mut tail, -qty.signum() * basis_tail);
    let mut scaled = value * multiplier;
    let mut scaled_tail = [value.mul_add(multiplier, -scaled), 0., 0.];
    let low = tail * multiplier;
    post(&mut scaled, &mut scaled_tail, low);
    post(
        &mut scaled,
        &mut scaled_tail,
        tail.mul_add(multiplier, -low),
    );
    (scaled, scaled_tail)
}

/// Structure-of-arrays position state plus an active-symbol list. Sparse
/// accounts therefore mark only symbols that can affect equity/margin.
#[derive(Clone, Debug)]
pub struct PositionBook {
    pub qty: Vec<f64>,
    pub avg_entry: Vec<f64>,
    pub mark: Vec<f64>,
    pub realized: Vec<f64>,
    pub unrealized: Vec<f64>,
    pub notional: Vec<f64>,
    pub initial_margin: Vec<f64>,
    pub maintenance_margin: Vec<f64>,
    pub(super) basis_tail: Vec<f64>,
    pub(super) realized_tail: Vec<PostingTail>,
    active_symbols: Vec<SymbolId>,
    active_position: Vec<Option<usize>>,
}

impl PositionBook {
    #[must_use]
    pub fn new(n_symbols: usize) -> Self {
        Self {
            qty: vec![0.0; n_symbols],
            avg_entry: vec![0.0; n_symbols],
            mark: vec![0.0; n_symbols],
            realized: vec![0.0; n_symbols],
            unrealized: vec![0.0; n_symbols],
            notional: vec![0.0; n_symbols],
            initial_margin: vec![0.0; n_symbols],
            maintenance_margin: vec![0.0; n_symbols],
            basis_tail: vec![0.0; n_symbols],
            realized_tail: vec![[0.; 3]; n_symbols],
            active_symbols: Vec::new(),
            active_position: vec![None; n_symbols],
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub fn apply_fill(
        &mut self,
        symbol: SymbolId,
        side: Side,
        qty: f64,
        price: f64,
        contract_size: f64,
    ) -> PositionDelta {
        self.apply_fill_with_tail(symbol, side, qty, price, contract_size)
            .0
    }

    pub(super) fn apply_fill_with_tail(
        &mut self,
        symbol: SymbolId,
        side: Side,
        qty: f64,
        price: f64,
        contract_size: f64,
    ) -> (PositionDelta, PostingTail) {
        let mut pnl_tail = [0.; 3];
        let index = symbol.0 as usize;
        let old = self.qty[index];
        let prior = self.basis_tail[index];
        let mut delta = preview_position_delta(
            self.qty[index],
            self.avg_entry[index],
            side,
            qty,
            price,
            contract_size,
        );
        let remaining = normalize_zero(delta.new_qty);
        self.basis_tail[index] = if old == 0.0 {
            0.0
        } else if delta.closed_qty == 0.0 {
            let inputs = (old.abs(), self.avg_entry[index]);
            let fill = (qty, price);
            let tail = entry_tail(inputs, fill, delta.new_avg_entry, prior);
            let corrected = delta.new_avg_entry + tail / delta.new_qty.abs();
            if corrected == delta.new_avg_entry {
                tail
            } else {
                delta.new_avg_entry = corrected;
                entry_tail(inputs, fill, corrected, prior)
            }
        } else {
            // A reversal realizes the entire old basis. Only the excess
            // inventory opens at the execution price, with a fresh basis.
            // Compute the larger part first. Its magnitude is between half
            // and all of the original tail, so subtraction is exact. Two
            // independent products would create PnL on a flat round trip.
            let (allocated, retained) = if remaining == 0.0 || delta.opened_qty > 0.0 {
                (prior, 0.0)
            } else if delta.closed_qty >= remaining.abs() {
                let allocated = prior * (delta.closed_qty / old.abs());
                (allocated, prior - allocated)
            } else {
                let retained = prior * (remaining / old);
                (prior - retained, retained)
            };
            (delta.realized_pnl, pnl_tail) = linear_pnl(
                old.signum() * delta.closed_qty,
                price,
                self.avg_entry[index],
                allocated,
                contract_size,
            );
            retained
        };
        self.qty[index] = remaining;
        self.avg_entry[index] = delta.new_avg_entry;
        for amount in std::iter::once(delta.realized_pnl).chain(pnl_tail) {
            post(
                &mut self.realized[index],
                &mut self.realized_tail[index],
                amount,
            );
        }
        self.update_active(symbol);
        (delta, pnl_tail)
    }

    pub fn mark_symbol(
        &mut self,
        symbol: SymbolId,
        price: f64,
        contract_size: f64,
        leverage: f64,
        maintenance_ratio: f64,
    ) -> f64 {
        let index = symbol.0 as usize;
        let previous_mark = self.mark[index];
        let qty = self.qty[index];
        let mtm = if previous_mark == 0.0 {
            0.0
        } else {
            qty * (price - previous_mark) * contract_size
        };
        self.mark[index] = price;
        self.unrealized[index] = if self.basis_tail[index] == 0. {
            qty * (price - self.avg_entry[index]) * contract_size
        } else {
            linear_pnl(
                qty,
                price,
                self.avg_entry[index],
                self.basis_tail[index],
                contract_size,
            )
            .0
        };
        let notional = qty.abs() * price * contract_size;
        self.notional[index] = notional;
        self.initial_margin[index] = notional / leverage;
        self.maintenance_margin[index] = notional * maintenance_ratio;
        mtm
    }

    #[must_use]
    pub fn active_symbols(&self) -> &[SymbolId] {
        &self.active_symbols
    }

    pub fn reset(&mut self) {
        for values in [
            &mut self.qty,
            &mut self.avg_entry,
            &mut self.basis_tail,
            &mut self.mark,
            &mut self.realized,
            &mut self.unrealized,
            &mut self.notional,
            &mut self.initial_margin,
            &mut self.maintenance_margin,
        ] {
            values.fill(0.0);
        }
        self.realized_tail.fill([0.; 3]);
        self.active_symbols.clear();
        self.active_position.fill(None);
    }

    fn update_active(&mut self, symbol: SymbolId) {
        let index = symbol.0 as usize;
        if self.qty[index] == 0.0 {
            if let Some(position) = self.active_position[index].take() {
                self.active_symbols.swap_remove(position);
                if position < self.active_symbols.len() {
                    let moved = self.active_symbols[position];
                    self.active_position[moved.0 as usize] = Some(position);
                }
            }
        } else if self.active_position[index].is_none() {
            self.active_position[index] = Some(self.active_symbols.len());
            self.active_symbols.push(symbol);
        }
    }
}

#[derive(Clone, Debug)]
pub struct AccountState {
    pub initial_capital: f64,
    pub equity: f64,
    pub fees: f64,
    pub funding: f64,
    pub positions: PositionBook,
}

impl AccountState {
    #[must_use]
    pub fn new(initial_capital: f64, n_symbols: usize) -> Self {
        Self {
            initial_capital,
            equity: initial_capital,
            fees: 0.0,
            funding: 0.0,
            positions: PositionBook::new(n_symbols),
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub fn apply_fill(
        &mut self,
        symbol: SymbolId,
        side: Side,
        qty: f64,
        fill_price: f64,
        mark_price: f64,
        contract_size: f64,
        fee: f64,
    ) -> PositionDelta {
        let signed_qty = qty * side as i8 as f64;
        self.equity += signed_qty * (mark_price - fill_price) * contract_size - fee;
        self.fees += fee;
        self.positions
            .apply_fill(symbol, side, qty, fill_price, contract_size)
    }

    pub fn apply_funding(&mut self, amount: f64) {
        self.equity -= amount;
        self.funding += amount;
    }

    pub fn reset(&mut self) {
        self.equity = self.initial_capital;
        self.fees = 0.0;
        self.funding = 0.0;
        self.positions.reset();
    }
}

#[inline]
fn normalize_zero(value: f64) -> f64 {
    if value.abs() <= f64::EPSILON {
        0.0
    } else {
        value
    }
}

#[cfg(test)]
mod tests {
    use super::{AccountState, preview_position_delta};
    use quantbt_domain::enums::Side;
    use quantbt_domain::ids::SymbolId;

    #[test]
    fn position_preview_handles_open_reduce_close_and_reverse() {
        let open = preview_position_delta(0.0, 0.0, Side::Buy, 2.0, 100.0, 1.0);
        assert_eq!(open.new_qty, 2.0);
        assert_eq!(open.new_avg_entry, 100.0);
        let reduce = preview_position_delta(2.0, 100.0, Side::Sell, 1.0, 110.0, 1.0);
        assert_eq!(reduce.new_qty, 1.0);
        assert_eq!(reduce.realized_pnl, 10.0);
        let reverse = preview_position_delta(1.0, 100.0, Side::Sell, 3.0, 90.0, 1.0);
        assert_eq!(reverse.new_qty, -2.0);
        assert_eq!(reverse.new_avg_entry, 90.0);
        assert_eq!(reverse.realized_pnl, -10.0);
    }

    #[test]
    fn active_position_index_tracks_zero_crossing() {
        let mut account = AccountState::new(1_000.0, 2);
        account.apply_fill(SymbolId(1), Side::Buy, 1.0, 100.0, 100.0, 1.0, 0.0);
        assert_eq!(account.positions.active_symbols(), &[SymbolId(1)]);
        account.apply_fill(SymbolId(1), Side::Sell, 1.0, 100.0, 100.0, 1.0, 0.0);
        assert!(account.positions.active_symbols().is_empty());
    }

    #[test]
    fn partial_and_reversal_use_the_same_basis_as_marks() {
        for (open, exit, start) in [(Side::Buy, Side::Sell, 100.), (Side::Sell, Side::Buy, 102.)] {
            let mut book = super::PositionBook::new(2);
            let symbol = SymbolId(1);
            book.apply_fill(symbol, open, 1., start, 10.);
            book.apply_fill(symbol, open, 9., 101., 10.);
            book.mark_symbol(symbol, 101., 10., 5., 0.005);
            assert_eq!(book.unrealized[1], 10.);
            assert_eq!(book.basis_tail[0], 0.);
            let mut copy = book.clone();
            let first = book.apply_fill(symbol, exit, 3., 101., 10.);
            book.mark_symbol(symbol, 101., 10., 5., 0.005);
            assert_eq!(first.realized_pnl, 3.);
            assert_eq!(book.unrealized[1], 7.);
            book.apply_fill(symbol, exit, 9., 101., 10.);
            assert_eq!(book.realized[1], 10.);
            assert_eq!(book.basis_tail[1], 0.);
            assert_eq!(book.avg_entry[1], 101.);
            assert_eq!(
                copy.apply_fill(symbol, exit, 10., 101., 10.).realized_pnl,
                10.
            );
            copy.reset();
            assert_eq!(copy.basis_tail, [0., 0.]);
            assert_eq!(copy.realized_tail, [[0.; 3]; 2]);
        }
    }

    #[test]
    fn uniform_fractional_entries_never_generate_pnl() {
        let mut book = super::PositionBook::new(1);
        let symbol = SymbolId(0);
        for q in [0.1, 0.2, 0.7, 0.333] {
            book.apply_fill(symbol, Side::Buy, q, 100.3, 1.);
            book.mark_symbol(symbol, 100.3, 1., 1., 0.);
            assert_eq!(book.unrealized[0], 0.);
        }
        assert_eq!(
            book.apply_fill(symbol, Side::Sell, book.qty[0], 100.3, 1.)
                .realized_pnl,
            0.
        );
    }

    #[test]
    fn opposite_partial_gains_cancel_at_full_precision() {
        for lots in [3., 5., 7., 9., 10., 11., 13., 17., 23., 29., 31.] {
            let mut book = super::PositionBook::new(1);
            let s = SymbolId(0);
            book.apply_fill(s, Side::Buy, 1., 100., 1.);
            book.apply_fill(s, Side::Buy, lots - 1., 101., 1.);
            book.apply_fill(s, Side::Sell, 1., 117., 1.);
            book.apply_fill(s, Side::Sell, 1., 85., 1.);
            book.apply_fill(s, Side::Sell, lots - 2., 101., 1.);
            assert_eq!(book.realized[0], 1., "lots {lots}");
        }
    }

    #[test]
    fn partial_closes_conserve_the_entire_entry_tail() {
        let symbol = SymbolId(0);
        for lots in 2..=64 {
            for first in 1..lots {
                let mut book = super::PositionBook::new(1);
                book.apply_fill(symbol, Side::Buy, 1., 100., 1.);
                book.apply_fill(symbol, Side::Buy, f64::from(lots - 1), 101., 1.);
                book.apply_fill(symbol, Side::Sell, f64::from(first), 101., 1.);
                for _ in first..lots - 1 {
                    book.apply_fill(symbol, Side::Sell, 1., 101., 1.);
                }
                book.apply_fill(symbol, Side::Sell, 1., 100., 1.);
                assert_eq!(book.realized[0], 0., "lots {lots}, first {first}");
                assert_eq!(book.realized_tail[0], [0.; 3]);
                assert_eq!(book.basis_tail[0], 0.);
            }
        }
    }

    #[test]
    fn exact_flat_gross_after_fractional_multiplier_and_partial_fills() {
        let s = SymbolId(0);
        for n in 3..=64 {
            for k in 1..n {
                for m in [1., 10., 0.125, 0.1, 0.01, 0.0001, 0.3, 0.2] {
                    let mut book = super::PositionBook::new(1);
                    book.apply_fill(s, Side::Buy, f64::from(k), 100., m);
                    book.apply_fill(s, Side::Buy, f64::from(n - k), 101., m);
                    book.apply_fill(s, Side::Sell, 1., 100., m);
                    book.apply_fill(s, Side::Sell, f64::from(n - k), 101., m);
                    if k > 1 {
                        book.apply_fill(s, Side::Sell, f64::from(k - 1), 100., m);
                    }
                    assert_eq!(book.realized[0], 0., "n={n} k={k} multiplier={m}");
                    assert_eq!(book.realized_tail[0], [0.; 3]);
                }
            }
        }
    }
}
