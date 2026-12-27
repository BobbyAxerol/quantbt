//! Flatten the persistent history only at explicit durable boundaries.
use super::*;
use serde::{Deserialize, Serialize};

impl FinancialObservationHistoryV1 {
    pub(crate) fn checkpoint_configuration(&self) -> FinancialResult<Vec<u8>> {
        crate::checkpoint_codec::encode(&(&self.plan, self.maximum_cells))
            .map_err(|_| FinancialErrorV1::InvalidInput("observation checkpoint configuration"))
    }
    pub(crate) fn rebind_checkpoint_cache(&mut self, owner: u64) {
        self.cache.rebind_checkpoint_owner(owner);
    }
    pub(crate) fn validate_checkpoint_cells(&self, plan: &FinancialPlanV1) -> FinancialResult<()> {
        let mut cells = 0usize;
        for row in self.rows() {
            let n = row
                .balances
                .len()
                .checked_add(row.positions.len())
                .and_then(|n| n.checked_add(plan.accounts.len()))
                .and_then(|n| n.checked_add(plan.currencies.len()))
                .and_then(|n| n.checked_add(plan.instruments.len()))
                .ok_or(FinancialErrorV1::Overflow)?;
            cells = cells.checked_add(n).ok_or(FinancialErrorV1::Overflow)?;
        }
        if cells != self.cells {
            return Err(FinancialErrorV1::InvalidInput(
                "observation checkpoint cell accounting",
            ));
        }
        Ok(())
    }
}

#[derive(Serialize)]
struct BorrowedHistory<'a> {
    plan: &'a FinancialObservationPlanV1,
    complete: bool,
    len: usize,
    grid_cursor: usize,
    rows: Vec<&'a FinancialObservationV1>,
    cells: usize,
    maximum_cells: usize,
    cache: &'a FinancialValuationCacheV1,
}
#[derive(Deserialize)]
struct OwnedHistory {
    plan: FinancialObservationPlanV1,
    complete: bool,
    len: usize,
    grid_cursor: usize,
    rows: Vec<FinancialObservationV1>,
    cells: usize,
    maximum_cells: usize,
    cache: FinancialValuationCacheV1,
}
impl Serialize for FinancialObservationHistoryV1 {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        BorrowedHistory {
            plan: &self.plan,
            complete: self.complete,
            len: self.len,
            grid_cursor: self.grid_cursor,
            rows: self.rows(),
            cells: self.cells,
            maximum_cells: self.maximum_cells,
            cache: &self.cache,
        }
        .serialize(s)
    }
}
impl<'de> Deserialize<'de> for FinancialObservationHistoryV1 {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let data = OwnedHistory::deserialize(d)?;
        if data.len != data.rows.len()
            || data.len > data.plan.maximum_snapshots
            || data.plan.maximum_snapshots > 200_000
            || data.plan.maximum_snapshots < 2
            || data.grid_cursor > data.plan.grid_times.len()
            || data.plan.grid_times.len().saturating_add(2) > data.plan.maximum_snapshots
            || data.plan.grid_times.windows(2).any(|p| p[0] >= p[1])
            || data
                .plan
                .grid_times
                .iter()
                .any(|at| *at < data.plan.opening_at)
            || data.maximum_cells == 0
            || data.maximum_cells > 2_000_000
            || data.cells > data.maximum_cells
            || data
                .rows
                .windows(2)
                .any(|p| p[0].clock.sampled_at > p[1].clock.sampled_at)
        {
            return Err(serde::de::Error::custom(
                "invalid durable observation history",
            ));
        }
        let mut tail = None;
        for mut row in data.rows {
            // Older checkpoints could retain the terminal frame in early rows.
            row.prices.retain(|(_, _, p)| {
                p.available_at <= row.clock.sampled_at && p.economic_at <= row.clock.sampled_at
            });
            tail = Some(Arc::new(HistoryNode {
                row,
                previous: tail,
            }));
        }
        Ok(Self {
            plan: data.plan,
            complete: data.complete,
            len: data.len,
            grid_cursor: data.grid_cursor,
            tail,
            cells: data.cells,
            maximum_cells: data.maximum_cells,
            cache: data.cache,
        })
    }
}
