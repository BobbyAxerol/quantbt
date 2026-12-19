//! Opt-in observations of the existing account, never replay or a return model.
use super::*;
use std::sync::Arc;
mod checkpoint;

#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
pub struct FinancialObservationPlanV1 {
    pub opening_at: i64,
    pub grid_times: Vec<i64>,
    pub capture_events: bool,
    pub maximum_snapshots: usize,
}

impl FinancialObservationPlanV1 {
    pub fn validate(&self, horizon: i64) -> FinancialResult<()> {
        self.validate_limit(horizon, 100_000)
    }

    fn validate_limit(&self, horizon: i64, maximum: usize) -> FinancialResult<()> {
        if self.opening_at > horizon
            || self.maximum_snapshots < 2
            || self.maximum_snapshots > maximum
            || self.grid_times.len().saturating_add(2) > self.maximum_snapshots
            || self.grid_times.windows(2).any(|pair| pair[0] >= pair[1])
            || self
                .grid_times
                .iter()
                .any(|&at| at < self.opening_at || at > horizon)
        {
            return Err(FinancialErrorV1::InvalidInput("financial observation plan"));
        }
        Ok(())
    }
}

/// Explicit input-budget extension; clocks and output rows remain V1.
#[derive(Clone, Debug)]
pub struct FinancialObservationPlanV2 {
    pub plan: FinancialObservationPlanV1,
    pub maximum_cells: usize,
}

impl FinancialObservationPlanV2 {
    pub fn validate(&self, horizon: i64) -> FinancialResult<()> {
        self.plan.validate_limit(horizon, 200_000)?;
        if !(1..=2_000_000).contains(&self.maximum_cells) {
            return Err(FinancialErrorV1::InvalidInput(
                "financial observation cell budget",
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub enum FinancialObservationPlan {
    V1(FinancialObservationPlanV1),
    V2(FinancialObservationPlanV2),
}

impl FinancialObservationPlan {
    pub fn validate(&self, horizon: i64) -> FinancialResult<()> {
        match self {
            Self::V1(plan) => plan.validate(horizon),
            Self::V2(plan) => plan.validate(horizon),
        }
    }

    pub fn clocks(&self) -> &FinancialObservationPlanV1 {
        match self {
            Self::V1(plan) => plan,
            Self::V2(plan) => &plan.plan,
        }
    }
}

/// kind: opening=0, committed event=1, pre-flow=2, post-flow=3, grid=4, closing=5.
#[derive(Clone, Copy, Debug, serde::Serialize, serde::Deserialize)]
pub struct FinancialObservationClockV1 {
    pub sampled_at: i64,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub kind: u8,
}

impl FinancialObservationClockV1 {
    pub fn boundary(at: i64, kind: u8) -> Self {
        Self {
            sampled_at: at,
            economic_at: at,
            available_at: at,
            received_at: at,
            event_id: 0,
            source_id: 0,
            source_sequence: 0,
            kind,
        }
    }
}

#[derive(Debug, serde::Serialize, serde::Deserialize)]
pub struct FinancialObservationV1 {
    pub clock: FinancialObservationClockV1,
    pub valuation: FinancialValuationV1,
    pub balances: Vec<(BalanceKeyV1, NativeBalanceV1)>,
    pub positions: Vec<(PositionKeyV1, FinancialPositionV1)>,
    pub flow_count: usize,
    pub prices: Vec<(u32, u32, FinancialPriceV1)>,
}

#[derive(Debug)]
struct HistoryNode {
    row: FinancialObservationV1,
    previous: Option<Arc<HistoryNode>>,
}

impl Drop for HistoryNode {
    fn drop(&mut self) {
        // Avoid recursive destruction for a long, unshared observation tape.
        let mut next = self.previous.take();
        while let Some(node) = next {
            match Arc::try_unwrap(node) {
                Ok(mut owned) => next = owned.previous.take(),
                Err(_) => break,
            }
        }
    }
}

#[derive(Clone)]
pub struct FinancialObservationHistoryV1 {
    pub plan: FinancialObservationPlanV1,
    pub complete: bool,
    pub len: usize,
    pub(crate) grid_cursor: usize,
    tail: Option<Arc<HistoryNode>>,
    cells: usize,
    maximum_cells: usize,
    cache: FinancialValuationCacheV1,
}

impl std::fmt::Debug for FinancialObservationHistoryV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("FinancialObservationHistoryV1")
            .field("len", &self.len)
            .field("complete", &self.complete)
            .finish()
    }
}

impl FinancialObservationHistoryV1 {
    pub fn new(plan: FinancialObservationPlanV1, horizon: i64) -> FinancialResult<Self> {
        Self::new_budgeted(FinancialObservationPlan::V1(plan), horizon)
    }

    pub fn new_budgeted(plan: FinancialObservationPlan, horizon: i64) -> FinancialResult<Self> {
        plan.validate(horizon)?;
        let (plan, maximum_cells) = match plan {
            FinancialObservationPlan::V1(plan) => (plan, 1_000_000),
            FinancialObservationPlan::V2(plan) => (plan.plan, plan.maximum_cells),
        };
        Ok(Self {
            plan,
            complete: false,
            len: 0,
            grid_cursor: 0,
            tail: None,
            cells: 0,
            maximum_cells,
            cache: FinancialValuationCacheV1::default(),
        })
    }

    pub fn rows(&self) -> Vec<&FinancialObservationV1> {
        let mut rows = Vec::with_capacity(self.len);
        let mut next = self.tail.as_deref();
        while let Some(node) = next {
            rows.push(&node.row);
            next = node.previous.as_deref();
        }
        rows.reverse();
        rows
    }

    pub fn capture(
        &mut self,
        account: &FinancialAccountV1,
        frame: &FinancialValuationFrameV1,
        clock: FinancialObservationClockV1,
    ) -> FinancialResult<()> {
        if self.complete || self.len >= self.plan.maximum_snapshots {
            return Err(FinancialErrorV1::Capacity);
        }
        if self
            .tail
            .as_ref()
            .is_some_and(|old| old.row.clock.sampled_at > clock.sampled_at)
        {
            return Err(FinancialErrorV1::InvalidInput("retrograde observation"));
        }
        let cells = account
            .state()
            .balances
            .len()
            .saturating_add(account.state().positions.len())
            .saturating_add(account.plan.accounts.len())
            .saturating_add(frame.fx_to_reporting.len())
            .saturating_add(frame.instrument_marks.len());
        if self.cells.saturating_add(cells) > self.maximum_cells {
            return Err(FinancialErrorV1::Capacity);
        }
        let mut frame = frame.clone();
        frame.as_of = clock.sampled_at;
        let valuation = account.value(&frame, &mut self.cache)?;
        // Retain stale observations for audit, but never transport a future
        // witness alongside an earlier sample (even for an empty wallet).
        let known = |p: &FinancialPriceV1| {
            p.economic_at <= clock.sampled_at && p.available_at <= clock.sampled_at
        };
        let row = FinancialObservationV1 {
            clock,
            valuation,
            balances: account
                .state()
                .balances
                .iter()
                .map(|(&k, &v)| (k, v))
                .collect(),
            positions: account
                .state()
                .positions
                .iter()
                .map(|(&k, v)| (k, *v))
                .collect(),
            flow_count: account.flows().len(),
            prices: frame
                .fx_to_reporting
                .iter()
                .enumerate()
                .filter_map(|(i, p)| p.filter(known).map(|p| (0, i as u32, p)))
                .chain(
                    frame
                        .instrument_marks
                        .iter()
                        .enumerate()
                        .filter_map(|(i, p)| p.filter(known).map(|p| (1, i as u32, p))),
                )
                .collect(),
        };
        self.tail = Some(Arc::new(HistoryNode {
            row,
            previous: self.tail.take(),
        }));
        self.len += 1;
        self.cells += cells;
        Ok(())
    }

    pub fn next_grid(&self) -> Option<i64> {
        self.plan.grid_times.get(self.grid_cursor).copied()
    }
}
