//! Opt-in history of accepted native creations, independent of arena lifetime.
//! Submitted/skipped intents are not records; a created order remains a record
//! even if the matcher later rejects it. All record bars are market-range local.

use super::FullSession;

pub const ORDER_AMBIGUITY_RECORD_LIMIT_V1: usize = 65_536;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct OrderAmbiguityRecordV1 {
    pub sequence: u64,
    pub command_index: i64,
    pub order_id: i64,
    pub evaluated: bool,
    pub first_bar: Option<usize>,
    pub first_code: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OrderAmbiguitySnapshotV1 {
    pub limit: usize,
    pub source_start_bar: usize,
    pub source_end_bar: usize,
    pub executed_end_bar: usize,
    pub complete: bool,
    pub records: Vec<OrderAmbiguityRecordV1>,
}

pub(super) struct OrderAmbiguityArchiveV1 {
    limit: usize,
    records: Vec<OrderAmbiguityRecordV1>,
    transaction_start: Option<usize>,
    undo: Vec<(usize, OrderAmbiguityRecordV1)>,
}

impl OrderAmbiguityArchiveV1 {
    fn new(limit: usize) -> Self {
        Self {
            limit,
            records: Vec::new(),
            transaction_start: None,
            undo: Vec::new(),
        }
    }

    pub(super) fn limit(&self) -> usize {
        self.limit
    }

    pub(super) fn is_empty(&self) -> bool {
        self.records.is_empty()
    }

    pub(super) fn check_capacity(&self, sequence: u64) -> Result<(), String> {
        if self.records.len() >= self.limit {
            return Err("native order ambiguity capture capacity exhausted".to_owned());
        }
        if usize::try_from(sequence).ok() != Some(self.records.len()) {
            return Err("native order ambiguity creation sequence is inconsistent".to_owned());
        }
        Ok(())
    }

    pub(super) fn register(&mut self, sequence: u64, command_index: i64, order_id: i64) {
        self.records.push(OrderAmbiguityRecordV1 {
            sequence,
            command_index,
            order_id,
            evaluated: false,
            first_bar: None,
            first_code: 0,
        });
    }

    pub(super) fn observe(&mut self, sequence: u64, bar: usize, code: i64) -> Result<(), String> {
        if !(0..=2).contains(&code) {
            return Err("native order ambiguity matcher code is outside 0..=2".to_owned());
        }
        let index = usize::try_from(sequence)
            .map_err(|_| "native order ambiguity sequence exceeds address space".to_owned())?;
        let row = self
            .records
            .get_mut(index)
            .ok_or_else(|| "native order ambiguity record is missing".to_owned())?;
        if row.evaluated && (row.first_code != 0 || code == 0) {
            return Ok(());
        }
        // New rows need only truncation. Old rows journal their actual changes;
        // reverse replay handles a known-zero evaluation followed by ambiguity.
        if self.transaction_start.is_some_and(|start| index < start) {
            self.undo.push((index, *row));
        }
        row.evaluated = true;
        if row.first_code == 0 && code != 0 {
            row.first_code = code;
            row.first_bar = Some(bar);
        }
        Ok(())
    }

    pub(super) fn begin(&mut self) {
        debug_assert!(self.transaction_start.is_none());
        debug_assert!(self.undo.is_empty());
        self.transaction_start = Some(self.records.len());
    }

    pub(super) fn retry(&mut self) {
        if let Some(start) = self.transaction_start {
            for (index, row) in self.undo.drain(..).rev() {
                self.records[index] = row;
            }
            self.records.truncate(start);
        }
    }

    pub(super) fn commit(&mut self) {
        self.undo.clear();
        self.transaction_start = None;
    }

    pub(super) fn abort(&mut self) {
        self.retry();
        self.commit();
    }

    pub(super) fn clear(&mut self) {
        self.records.clear();
        self.undo.clear();
        self.transaction_start = None;
    }

    pub(super) fn checkpoint(&self) -> Vec<OrderAmbiguityRecordV1> {
        self.records.clone()
    }

    pub(super) fn restore(&mut self, records: &[OrderAmbiguityRecordV1]) {
        self.clear();
        self.records.extend_from_slice(records);
    }
}

impl FullSession {
    /// Opt in before any execution; reset retains this declared capture limit.
    pub fn set_order_ambiguity_capture(&mut self, limit: usize) -> Result<(), String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if !(1..=ORDER_AMBIGUITY_RECORD_LIMIT_V1).contains(&limit) {
            return Err("native order ambiguity capture limit must be in 1..=65536".to_owned());
        }
        let status = self.runtime_status();
        if status.committed_bar.is_some()
            || status.uncertain_bar.is_some()
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.terminal_capture.is_some()
            || self.next_order_sequence != 0
            || self.orders_len() != 0
            || self.parent_outcome_record_count() != 0
            || self.parent_outcome_alias_count() != 0
            || self.liquidated
            || self.positions.iter().any(|value| *value != 0.0)
            || self.equity != self.initial_capital
            || self
                .causal_clock
                .as_ref()
                .is_some_and(|clock| clock.frontier().is_some() || clock.pending_len() != 0)
            || self
                .order_ambiguity
                .as_ref()
                .is_some_and(|archive| !archive.is_empty())
        {
            return Err(
                "native order ambiguity capture requires a ready pristine owner".to_owned(),
            );
        }
        self.order_ambiguity = Some(Box::new(OrderAmbiguityArchiveV1::new(limit)));
        Ok(())
    }

    /// Detached history at a committed boundary; never advances execution.
    pub fn order_ambiguity_snapshot(&self) -> Result<Option<OrderAmbiguitySnapshotV1>, String> {
        let status = self.runtime_status();
        if !status.ready
            || status.failure.is_some()
            || status.uncertain_bar.is_some()
            || status.tentative_bar.is_some()
            || self.bar_transaction.is_some()
            || self.terminal_capture.is_some()
            || status.committed_bar != self.last_bar
        {
            return Err(
                "native order ambiguity snapshot requires a ready committed owner".to_owned(),
            );
        }
        Ok(self.order_ambiguity.as_ref().map(|archive| {
            let (source_start_bar, source_end_bar) = self.market_range();
            OrderAmbiguitySnapshotV1 {
                limit: archive.limit,
                source_start_bar,
                source_end_bar,
                executed_end_bar: status.committed_bar.map_or(0, |bar| bar + 1),
                complete: status.committed_bar == Some(self.n_bars() - 1),
                records: archive.checkpoint(),
            }
        }))
    }

    pub(super) fn check_order_ambiguity_capacity(&self) -> Result<(), String> {
        if let Some(archive) = &self.order_ambiguity {
            archive.check_capacity(self.next_order_sequence)?;
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "order_ambiguity_tests.rs"]
mod tests;
