//! Passive facts from the intrabar owner's actual accounting mutations.

use super::{IntrabarFillV1, IntrabarStateV1, sign};

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct IntrabarOutcomeFactV1 {
    pub sequence: u64,
    pub bar: usize,
    /// Fill = 0, funding = 1, zero-equity account adjustment = 2.
    pub kind: u8,
    pub fill_index: i64,
    pub action_id: u64,
    pub position_before: f64,
    pub position_after: f64,
    pub realized_delta: f64,
    pub fee: f64,
    pub funding_cost: f64,
    pub account_adjustment: f64,
}

#[derive(Clone, Debug)]
pub struct IntrabarOutcomeJournalV1 {
    pub rows: Vec<IntrabarOutcomeFactV1>,
    pub event_count: u64,
    pub dropped_rows: u64,
    pub initial_equity: f64,
    pub total_realized: f64,
    pub total_account_adjustment: f64,
    pub terminal_unrealized: f64,
    pub invalid: bool,
    limit: usize,
}

impl IntrabarOutcomeJournalV1 {
    pub(super) fn with_limit(limit: usize, initial_equity: f64) -> Self {
        Self {
            rows: Vec::new(),
            event_count: 0,
            dropped_rows: 0,
            initial_equity,
            total_realized: 0.0,
            total_account_adjustment: 0.0,
            terminal_unrealized: 0.0,
            invalid: !initial_equity.is_finite(),
            limit,
        }
    }

    pub(super) fn record_fill(
        &mut self,
        fill_index: u64,
        fill: &IntrabarFillV1,
        position_before: f64,
        position_after: f64,
        average_entry: f64,
        contract_size: f64,
    ) {
        self.invalid |= [fill.qty, fill.price, average_entry, contract_size]
            .iter()
            .any(|value| !value.is_finite());
        let fill_index = i64::try_from(fill_index).unwrap_or_else(|_| {
            self.invalid = true;
            i64::MAX
        });
        let bar = usize::try_from(fill.bar).unwrap_or_else(|_| {
            self.invalid = true;
            0
        });
        // Every native fill is either an entry or an actual quantity reduction.
        // Reversal closes and entries arrive separately; no cost basis is owned here.
        let realized_delta = if position_before == 0.0 {
            0.0
        } else {
            f64::from(sign(position_before))
                * fill.qty
                * (fill.price - average_entry)
                * contract_size
        };
        self.record(IntrabarOutcomeFactV1 {
            sequence: self.event_count,
            bar,
            kind: 0,
            fill_index,
            action_id: fill.campaign_id,
            position_before,
            position_after,
            realized_delta,
            fee: fill.fee,
            funding_cost: 0.0,
            account_adjustment: 0.0,
        });
    }

    #[cfg(test)]
    pub(super) fn record_funding(&mut self, bar: usize, position: f64, cost: f64) {
        self.record_funding_with_action(bar, position, cost, 0);
    }

    pub(super) fn record_funding_with_action(
        &mut self,
        bar: usize,
        position: f64,
        cost: f64,
        action_id: u64,
    ) {
        self.record(IntrabarOutcomeFactV1 {
            sequence: self.event_count,
            bar,
            kind: 1,
            fill_index: -1,
            action_id,
            position_before: position,
            position_after: position,
            realized_delta: 0.0,
            fee: 0.0,
            funding_cost: cost,
            account_adjustment: 0.0,
        });
    }

    pub(super) fn record_zero_equity_adjustment(&mut self, bar: usize, post_fill_equity: f64) {
        self.record(IntrabarOutcomeFactV1 {
            sequence: self.event_count,
            bar,
            kind: 2,
            fill_index: -1,
            action_id: 0,
            position_before: 0.0,
            position_after: 0.0,
            realized_delta: 0.0,
            fee: 0.0,
            funding_cost: 0.0,
            account_adjustment: -post_fill_equity,
        });
    }

    pub(super) fn finish(&mut self, state: &IntrabarStateV1, close: f64, contract_size: f64) {
        self.terminal_unrealized = if state.position == 0.0 {
            0.0
        } else {
            state.position * (close - state.average_entry) * contract_size
        };
        self.invalid |= [
            state.equity,
            state.position,
            state.average_entry,
            close,
            contract_size,
            self.terminal_unrealized,
        ]
        .iter()
        .any(|value| !value.is_finite());
    }

    fn record(&mut self, row: IntrabarOutcomeFactV1) {
        self.total_realized += row.realized_delta;
        self.total_account_adjustment += row.account_adjustment;
        self.invalid |= [
            row.position_before,
            row.position_after,
            row.realized_delta,
            row.fee,
            row.funding_cost,
            row.account_adjustment,
            self.total_realized,
            self.total_account_adjustment,
        ]
        .iter()
        .any(|value| !value.is_finite());
        if let Some(next) = self.event_count.checked_add(1) {
            self.event_count = next;
        } else {
            self.invalid = true;
        }
        if self.rows.len() < self.limit {
            self.rows.push(row);
        } else if let Some(next) = self.dropped_rows.checked_add(1) {
            self.dropped_rows = next;
        } else {
            self.invalid = true;
        }
    }
}

#[cfg(test)]
mod tests;
