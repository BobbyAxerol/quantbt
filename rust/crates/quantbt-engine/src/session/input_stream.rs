//! Input lifetime for the existing FullSession; no matching or account math.
use super::{FullMarketData, chronology::ChronologicalOHLCV1};
use serde::{Deserialize, Serialize};
use std::sync::{
    Arc,
    atomic::{AtomicU64, Ordering},
};

mod admission;
pub(super) mod identity;
#[cfg(test)]
mod tests;

pub const BAR_INPUT_STREAM_SCHEMA_V1: &str = "quantbt.bar_input_stream.v1";
static NEXT_OWNER: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct BarInputPolicyV1 {
    pub maximum_bars: usize,
    pub maximum_market_cells: usize,
}
impl BarInputPolicyV1 {
    pub fn validate(&self) -> Result<(), String> {
        if self.maximum_bars == 0 || self.maximum_market_cells == 0 {
            return Err("bar stream requires positive declared input bounds".into());
        }
        Ok(())
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct BarInputReceiptV1 {
    pub generation: u64,
    pub previous_range: (usize, usize),
    pub range: (usize, usize),
    pub source_bars_added: usize,
    pub admitted_bars_added: usize,
    pub committed_through: Option<usize>,
    pub input_identity: [u8; 32],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct BarStreamWorkV1 {
    pub committed_bars: Option<u64>,
    pub scored_bars: Option<u64>,
    pub original_nonzero_fills: Option<u64>,
    pub committed_batch_submitted_commands: Option<u64>,
}
impl Default for BarStreamWorkV1 {
    fn default() -> Self {
        Self {
            committed_bars: Some(0),
            scored_bars: Some(0),
            original_nonzero_fills: Some(0),
            committed_batch_submitted_commands: Some(0),
        }
    }
}
impl BarStreamWorkV1 {
    fn observe(&mut self, bar: usize, fills: i64, submitted: usize) {
        let add = |old: Option<u64>, value: Option<u64>| {
            old.zip(value).and_then(|(a, b)| a.checked_add(b))
        };
        self.committed_bars = add(self.committed_bars, Some(1));
        self.scored_bars = add(self.scored_bars, Some(u64::from(bar > 0)));
        self.original_nonzero_fills = add(self.original_nonzero_fills, u64::try_from(fills).ok());
        self.committed_batch_submitted_commands = add(
            self.committed_batch_submitted_commands,
            u64::try_from(submitted).ok(),
        );
    }
}

#[derive(Serialize, Deserialize)]
pub(super) struct BarInputStateV1 {
    pub owner: u64,
    pub policy: BarInputPolicyV1,
    pub root_identity: [u8; 32],
    pub immutable_identity: [u8; 32],
    pub root_input_identity: [u8; 32],
    pub root_range: (usize, usize),
    pub root_source_bars: usize,
    pub current_input_identity: [u8; 32],
    pub range: (usize, usize),
    pub generation: u64,
    pub last_receipt: Option<BarInputReceiptV1>,
    pub finalized: bool,
    pub committed_through: Option<usize>,
    pub cumulative_work: BarStreamWorkV1,
    pub inherited_work: Option<BarStreamWorkV1>,
    pub physical_suffix_work: BarStreamWorkV1,
    pub parent_packet_sha256: Option<[u8; 32]>,
}

/// The cached shared owners prevent mutable input aliases and make step-time
/// identity checks independent of tape length. Only admission hashes inputs.
pub struct BarInputStreamV1 {
    pub(super) state: BarInputStateV1,
    pub(super) market: Arc<FullMarketData>,
    pub(super) calendar: Arc<ChronologicalOHLCV1>,
    pub(super) capacity: Option<Arc<[f64]>>,
}
impl BarInputStreamV1 {
    pub fn policy(&self) -> BarInputPolicyV1 {
        self.state.policy
    }
    pub fn capacity_inputs(&self) -> Option<&[f64]> {
        self.capacity.as_deref()
    }
    pub fn root_identity(&self) -> [u8; 32] {
        self.state.root_identity
    }
    pub fn current_input_identity(&self) -> [u8; 32] {
        self.state.current_input_identity
    }
    pub fn generation(&self) -> u64 {
        self.state.generation
    }
    pub fn market_range(&self) -> (usize, usize) {
        self.state.range
    }
    pub fn finalized(&self) -> bool {
        self.state.finalized
    }
    pub fn last_receipt(&self) -> Option<&BarInputReceiptV1> {
        self.state.last_receipt.as_ref()
    }
    pub fn cumulative_work(&self) -> BarStreamWorkV1 {
        self.state.cumulative_work
    }
    pub fn inherited_work(&self) -> Option<BarStreamWorkV1> {
        self.state.inherited_work
    }
    pub fn physical_suffix_work(&self) -> BarStreamWorkV1 {
        self.state.physical_suffix_work
    }
}

pub(super) fn fresh_owner(avoid: Option<u64>) -> Result<u64, String> {
    loop {
        let owner = NEXT_OWNER
            .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |v| v.checked_add(1))
            .map_err(|_| "bar input owner namespace exhausted".to_owned())?;
        if owner != 0 && Some(owner) != avoid {
            return Ok(owner);
        }
    }
}
