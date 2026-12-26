//! Passive average-cost facts from the existing chronological account mutations.

use super::owned_execution::cost;
use super::{FullSession, chronology::CHRONOLOGICAL_CONTRACT_CODE_V1};
use crate::account::preview_position_delta;
use quantbt_domain::enums::Side;

pub const EVENT_OUTCOME_ROW_LIMIT_V1: usize = 16_384;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct EventOutcomeFactV1 {
    pub sequence: u64,
    pub bar: usize,
    pub kind: u8,
    pub symbol: i64,
    pub fill_index: i64,
    pub position_before: f64,
    pub position_after: f64,
    pub signed_quantity: f64,
    pub price: f64,
    pub realized_delta: f64,
    pub fee: f64,
    pub funding_cost: f64,
    pub account_adjustment: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct EventOutcomeSnapshotV1 {
    pub capture_limit: usize,
    pub bar_count: usize,
    pub processed_bar: i64,
    pub complete: bool,
    pub initial_equity: f64,
    pub terminal_equity: f64,
    pub terminal_positions: Vec<f64>,
    pub terminal_unrealized: Vec<f64>,
    pub total_realized: f64,
    pub total_fee: f64,
    pub total_funding: f64,
    pub total_account_adjustment: f64,
    pub total_terminated_unrealized: f64,
    pub fill_count: u64,
    pub event_count: u64,
    pub retained_rows: usize,
    pub dropped_rows: u64,
    pub invalid: bool,
    pub non_fill_liquidation: bool,
    pub rows: Vec<EventOutcomeFactV1>,
}

#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub(super) struct EventOutcomeJournalV1 {
    rows: Vec<EventOutcomeFactV1>,
    state: EventOutcomeCheckpointV1,
}

/// Current attribution state and a cursor, never a clone of historical rows.
#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub(super) struct EventOutcomeCheckpointV1 {
    rows: usize,
    limit: usize,
    average: Vec<f64>,
    #[serde(skip)]
    remainders: Vec<f64>,
    #[serde(skip)]
    open_realized: Vec<f64>,
    positions: Vec<f64>,
    realized: f64,
    fee: f64,
    funding: f64,
    adjustment: f64,
    terminated: f64,
    fills: u64,
    events: u64,
    dropped: u64,
    invalid: bool,
    non_fill_liquidation: bool,
}

impl EventOutcomeJournalV1 {
    pub(super) fn entry_state(&self) -> impl Iterator<Item = f64> + Clone + '_ {
        self.state
            .remainders
            .iter()
            .chain(&self.state.open_realized)
            .copied()
    }

    pub(super) fn restore_remainders(&mut self, values: &[f64]) -> Result<(), String> {
        let count = self.state.positions.len();
        if !values.is_empty() && values.len() != 2 * count {
            return Err("wrong outcome entry cost count".to_owned());
        }
        self.state.remainders = vec![0.; count];
        self.state.open_realized = vec![0.; count];
        if !values.is_empty() {
            self.state.remainders.copy_from_slice(&values[..count]);
            self.state.open_realized.copy_from_slice(&values[count..]);
        } else if self.state.dropped == 0 {
            // Legacy packets predate the accumulator. Only a complete
            // journal can reconstruct it. A retained prefix may end mid-
            // position, before a close or reversal reset the running gross.
            // Current writers explicitly tag every nonzero accumulator.
            for row in &self.rows {
                if row.kind == 0 || row.kind == 2 {
                    let total = self
                        .state
                        .open_realized
                        .get_mut(row.symbol as usize)
                        .ok_or("invalid checkpoint cost symbol")?;
                    if row.position_after == 0.
                        || row.position_after.signum() != row.position_before.signum()
                    {
                        *total = 0.;
                    } else {
                        *total += row.realized_delta;
                    }
                }
            }
        }
        Ok(())
    }

    pub(super) fn capture_limit(&self) -> usize {
        self.state.limit
    }

    pub(super) fn validate_checkpoint_shape(&self, symbols: usize) -> Result<(), String> {
        let s = &self.state;
        if s.limit > EVENT_OUTCOME_ROW_LIMIT_V1
            || s.average.len() != symbols
            || s.open_realized.len() != symbols
            || s.open_realized
                .iter()
                .zip(&s.positions)
                .any(|(&x, &q)| !x.is_finite() || (q == 0. && x != 0.))
            || s.remainders.len() != symbols
            || s.remainders
                .iter()
                .zip(&s.positions)
                .any(|(&x, &q)| !x.is_finite() || (q == 0.0 && x != 0.0))
            || s.positions.len() != symbols
            || s.rows != self.rows.len()
            || self.rows.len() > s.limit
            || Some(s.events) != (self.rows.len() as u64).checked_add(s.dropped)
            || s.invalid
            || s.average.iter().chain(&s.positions).any(|v| !v.is_finite())
            || [s.realized, s.fee, s.funding, s.adjustment, s.terminated]
                .iter()
                .any(|v| !v.is_finite())
            || self.rows.iter().enumerate().any(|(i, r)| {
                r.sequence != i as u64
                    || r.kind > 3
                    || r.symbol < -1
                    || r.symbol >= symbols as i64
                    || [
                        r.position_before,
                        r.position_after,
                        r.signed_quantity,
                        r.price,
                        r.realized_delta,
                        r.fee,
                        r.funding_cost,
                        r.account_adjustment,
                    ]
                    .iter()
                    .any(|v| !v.is_finite())
            })
        {
            return Err("invalid committed outcome history".to_owned());
        }
        Ok(())
    }

    fn new(limit: usize, symbols: usize) -> Self {
        Self {
            rows: Vec::new(),
            state: EventOutcomeCheckpointV1 {
                rows: 0,
                limit,
                average: vec![0.0; symbols],
                remainders: vec![0.0; symbols],
                open_realized: vec![0.; symbols],
                positions: vec![0.0; symbols],
                realized: 0.0,
                fee: 0.0,
                funding: 0.0,
                adjustment: 0.0,
                terminated: 0.0,
                fills: 0,
                events: 0,
                dropped: 0,
                invalid: false,
                non_fill_liquidation: false,
            },
        }
    }

    fn append(&mut self, row: EventOutcomeFactV1) {
        self.state.invalid |= [
            row.position_before,
            row.position_after,
            row.signed_quantity,
            row.price,
            row.realized_delta,
            row.fee,
            row.funding_cost,
            row.account_adjustment,
        ]
        .iter()
        .any(|value| !value.is_finite());
        if let Some(next) = self.state.events.checked_add(1) {
            self.state.events = next;
        } else {
            self.state.invalid = true;
        }
        if self.rows.len() < self.state.limit {
            self.rows.push(row);
        } else if let Some(next) = self.state.dropped.checked_add(1) {
            self.state.dropped = next;
        } else {
            self.state.invalid = true;
        }
        self.state.rows = self.rows.len();
        self.state.invalid |= [
            self.state.realized,
            self.state.fee,
            self.state.funding,
            self.state.adjustment,
            self.state.terminated,
        ]
        .iter()
        .any(|value| !value.is_finite());
    }

    #[allow(clippy::too_many_arguments)]
    fn fill(
        &mut self,
        bar: usize,
        symbol: usize,
        side: i64,
        qty: f64,
        price: f64,
        fee: f64,
        before: f64,
        after: f64,
        multiplier: f64,
        quantity_step: Option<f64>,
    ) {
        self.state.invalid |= self.state.positions[symbol] != before;
        let mut delta = preview_position_delta(
            before,
            self.state.average[symbol],
            if side == 1 { Side::Buy } else { Side::Sell },
            qty,
            price,
            multiplier,
        );
        if let Some(step) = quantity_step {
            let signed = qty * side as f64;
            match super::owned_execution::normalize_quantity_v1(before + signed, step) {
                Ok(expected) => {
                    delta.new_qty = expected;
                    delta.new_avg_entry = if expected == 0.0 {
                        0.0
                    } else if before == 0.0 {
                        price
                    } else if before.signum() == signed.signum() {
                        super::owned_execution::updated_entry_basis_v1(
                            before,
                            self.state.average[symbol],
                            signed,
                            price,
                            expected,
                        )
                    } else if before.signum() != expected.signum() {
                        price
                    } else {
                        self.state.average[symbol]
                    };
                }
                Err(_) => self.state.invalid = true,
            }
        }
        self.state.invalid |= delta.new_qty != after;
        let basis = self.state.average[symbol];
        let remainder = &mut self.state.remainders[symbol];
        if delta.closed_qty == 0.0 {
            *remainder = cost::add(before, basis, *remainder, qty, price, delta.new_avg_entry);
        } else {
            delta.realized_pnl = cost::reduce(
                before,
                basis,
                remainder,
                delta.closed_qty,
                price,
                multiplier,
                self.state.open_realized[symbol],
            );
            if before.signum() != after.signum() || after == 0.0 {
                *remainder = 0.0;
                self.state.open_realized[symbol] = 0.;
            } else {
                self.state.open_realized[symbol] += delta.realized_pnl;
            }
        }
        self.state.invalid |= !remainder.is_finite();
        self.state.average[symbol] = delta.new_avg_entry;
        self.state.positions[symbol] = after;
        self.state.realized += delta.realized_pnl;
        self.state.fee += fee;
        let fill_index = i64::try_from(self.state.fills).unwrap_or_else(|_| {
            self.state.invalid = true;
            i64::MAX
        });
        if let Some(next) = self.state.fills.checked_add(1) {
            self.state.fills = next;
        } else {
            self.state.invalid = true;
        }
        self.append(EventOutcomeFactV1 {
            sequence: self.state.events,
            bar,
            kind: 0,
            symbol: symbol as i64,
            fill_index,
            position_before: before,
            position_after: after,
            signed_quantity: qty * side as f64,
            price,
            realized_delta: delta.realized_pnl,
            fee,
            funding_cost: 0.0,
            account_adjustment: 0.0,
        });
    }

    fn funding(&mut self, bar: usize, symbol: usize, position: f64, cost: f64) {
        self.state.invalid |= self.state.positions[symbol] != position;
        self.append(EventOutcomeFactV1 {
            sequence: self.state.events,
            bar,
            kind: 1,
            symbol: symbol as i64,
            fill_index: -1,
            position_before: position,
            position_after: position,
            signed_quantity: 0.0,
            price: 0.0,
            realized_delta: 0.0,
            fee: 0.0,
            funding_cost: cost,
            account_adjustment: 0.0,
        });
    }

    fn terminate(
        &mut self,
        bar: usize,
        positions: &[f64],
        prices: &[f64],
        sizes: &[f64],
        equity: f64,
    ) {
        self.state.non_fill_liquidation = true;
        for symbol in 0..positions.len() {
            let before = positions[symbol];
            self.state.invalid |= before != self.state.positions[symbol];
            if before == 0.0 {
                continue;
            }
            self.state.terminated += cost::mark(
                before,
                self.state.average[symbol],
                self.state.remainders[symbol],
                prices[symbol],
                sizes[symbol],
            );
            self.state.remainders[symbol] = 0.;
            self.state.open_realized[symbol] = 0.;
            self.state.positions[symbol] = 0.0;
            self.state.average[symbol] = 0.0;
            self.append(EventOutcomeFactV1 {
                sequence: self.state.events,
                bar,
                kind: 2,
                symbol: symbol as i64,
                fill_index: -1,
                position_before: before,
                position_after: 0.0,
                signed_quantity: 0.0,
                price: prices[symbol],
                realized_delta: 0.0,
                fee: 0.0,
                funding_cost: 0.0,
                account_adjustment: 0.0,
            });
        }
        self.state.adjustment -= equity;
        self.append(EventOutcomeFactV1 {
            sequence: self.state.events,
            bar,
            kind: 3,
            symbol: -1,
            fill_index: -1,
            position_before: 0.0,
            position_after: 0.0,
            signed_quantity: 0.0,
            price: 0.0,
            realized_delta: 0.0,
            fee: 0.0,
            funding_cost: 0.0,
            account_adjustment: -equity,
        });
    }
}

impl FullSession {
    pub(super) fn executed_outcome_fill_count_v2(&self) -> Option<u64> {
        self.executed_outcomes
            .as_ref()
            .map(|journal| journal.state.fills)
    }

    pub(super) fn observe_executed_closeout_adjustment_v1(&mut self, bar: usize, amount: f64) {
        if let Some(journal) = &mut self.executed_outcomes {
            journal.state.adjustment += amount;
            journal.append(EventOutcomeFactV1 {
                sequence: journal.state.events,
                bar,
                kind: 3,
                symbol: -1,
                fill_index: -1,
                position_before: 0.0,
                position_after: 0.0,
                signed_quantity: 0.0,
                price: 0.0,
                realized_delta: 0.0,
                fee: 0.0,
                funding_cost: 0.0,
                account_adjustment: amount,
            });
        }
    }

    pub fn set_executed_outcome_capture(&mut self, limit: usize) -> Result<(), String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if limit > EVENT_OUTCOME_ROW_LIMIT_V1 {
            return Err("native event outcome capture limit exceeds 16384 rows".to_owned());
        }
        if self.chronology.is_none()
            || self.event_contract_code
                != self
                    .chronological_profile()
                    .map_or(CHRONOLOGICAL_CONTRACT_CODE_V1, |p| p.contract_code())
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|value| *value != 0.0)
            || self.equity != self.initial_capital
        {
            return Err(
                "native event outcome capture requires a configured pristine V4 owner".to_owned(),
            );
        }
        self.executed_outcomes =
            (limit != 0).then(|| EventOutcomeJournalV1::new(limit, self.market.n_symbols));
        Ok(())
    }

    pub fn executed_outcome_snapshot(&self) -> Result<Option<EventOutcomeSnapshotV1>, String> {
        let status = self.runtime_status();
        if self.bar_transaction.is_some() || status.tentative_bar.is_some() {
            return Err(
                "native event outcome snapshot cannot expose a tentative transaction".to_owned(),
            );
        }
        if !status.ready
            || status.failure.is_some()
            || status.uncertain_bar.is_some()
            || status.committed_bar != self.last_bar
        {
            return Err(
                "native event outcome snapshot requires the current committed ready owner"
                    .to_owned(),
            );
        }
        let Some(journal) = &self.executed_outcomes else {
            return Ok(None);
        };
        let state = &journal.state;
        let mut invalid = state.invalid || self.positions != state.positions;
        let unrealized: Vec<_> = self
            .positions
            .iter()
            .enumerate()
            .map(|(symbol, &quantity)| {
                if quantity == 0.0 {
                    0.0
                } else {
                    let price = self.valuation_price(self.last_bar.unwrap_or(0), symbol);
                    cost::mark(
                        quantity,
                        state.average[symbol],
                        state.remainders[symbol],
                        price,
                        self.contract_sizes[symbol],
                    )
                }
            })
            .collect();
        invalid |= !self.equity.is_finite() || unrealized.iter().any(|value| !value.is_finite());
        Ok(Some(EventOutcomeSnapshotV1 {
            capture_limit: state.limit,
            bar_count: self.n_bars(),
            processed_bar: self.last_bar.map_or(-1, |bar| bar as i64),
            complete: self.liquidated || self.last_bar == Some(self.n_bars() - 1),
            initial_equity: self.initial_capital,
            terminal_equity: self.equity,
            terminal_positions: self.positions.clone(),
            terminal_unrealized: unrealized,
            total_realized: state.realized,
            total_fee: state.fee,
            total_funding: state.funding,
            total_account_adjustment: state.adjustment,
            total_terminated_unrealized: state.terminated,
            fill_count: state.fills,
            event_count: state.events,
            retained_rows: journal.rows.len(),
            dropped_rows: state.dropped,
            invalid,
            non_fill_liquidation: state.non_fill_liquidation,
            rows: journal.rows.clone(),
        }))
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn observe_executed_fill(
        &mut self,
        bar: usize,
        symbol: usize,
        side: i64,
        qty: f64,
        price: f64,
        fee: f64,
        before: f64,
        after: f64,
    ) {
        let quantity_step = self
            .owned_execution
            .as_ref()
            .map(|state| state.quantity_steps()[symbol]);
        if let Some(journal) = &mut self.executed_outcomes {
            journal.fill(
                bar,
                symbol,
                side,
                qty,
                price,
                fee,
                before,
                after,
                self.contract_sizes[symbol],
                quantity_step,
            );
        }
    }

    pub(super) fn observe_executed_funding(&mut self, bar: usize, costs: &[f64], net: f64) {
        if let Some(journal) = &mut self.executed_outcomes {
            // Retain each entitlement but record exactly one account posting.
            journal.state.funding += net;
            for (symbol, &cost) in costs.iter().enumerate() {
                let position = self.positions[symbol];
                if position != 0.0 || cost != 0.0 {
                    journal.funding(bar, symbol, position, cost);
                }
            }
        }
    }

    pub(super) fn observe_non_fill_liquidation(&mut self, bar: usize) {
        if self.executed_outcomes.is_none() {
            return;
        }
        let prices: Vec<_> = (0..self.market.n_symbols)
            .map(|symbol| self.valuation_price(bar, symbol))
            .collect();
        if let Some(journal) = &mut self.executed_outcomes {
            journal.terminate(
                bar,
                &self.positions,
                &prices,
                &self.contract_sizes,
                self.equity,
            );
        }
    }

    pub(super) fn reset_executed_outcomes(&mut self) {
        if let Some(journal) = &mut self.executed_outcomes {
            *journal = EventOutcomeJournalV1::new(journal.state.limit, self.market.n_symbols);
        }
    }

    pub(super) fn outcome_checkpoint(&self) -> Option<EventOutcomeCheckpointV1> {
        self.executed_outcomes
            .as_ref()
            .map(|journal| journal.state.clone())
    }

    pub(super) fn restore_outcome_checkpoint(
        &mut self,
        checkpoint: Option<&EventOutcomeCheckpointV1>,
    ) {
        if let (Some(journal), Some(checkpoint)) = (&mut self.executed_outcomes, checkpoint) {
            journal.rows.truncate(checkpoint.rows);
            journal.state.clone_from(checkpoint);
        } else {
            // A missing capture owner must stay unavailable, never invent old rows.
            self.executed_outcomes = None;
        }
    }
}
