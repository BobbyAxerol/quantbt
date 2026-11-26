use crate::orders::algorithms_v1::TriggerSourceV1;
use quantbt_domain::ids::{AccountId, InstrumentId};

pub const CLOSE_ALL_MAXIMUM_ACTIONS_V1: usize = 2;
pub const CLOSE_ALL_MAXIMUM_TASKS_V1: usize = 64;

/// The scope is the entire native net position, never a campaign allocation.
/// Declared fingerprints are provenance, not source authentication.
#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CloseAllMandateV1 {
    pub mandate_id: u64,
    pub revision: u64,
    pub account: AccountId,
    pub symbol: u32,
    pub instrument: InstrumentId,
    pub profile_revision: u64,
    pub definition_revision: u64,
    pub known_at: i64,
    pub effective_from: i64,
    pub effective_to: i64,
    pub profile_fingerprint: String,
    pub definition_fingerprint: String,
    pub whole_position_authorized: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum CloseAllTriggerKindV1 {
    StopMarket,
    TakeProfitMarket,
}

#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CloseAllSpecV1 {
    pub policy_id: u64,
    pub profile_revision: u64,
    pub task_id: u64,
    pub order_id: u64,
    pub command_id_base: u64,
    pub account: AccountId,
    pub symbol: u32,
    pub instrument: InstrumentId,
    pub side: i8,
    pub source: TriggerSourceV1,
    pub trigger_kind: CloseAllTriggerKindV1,
    pub trigger_ticks: i64,
    pub starts_at: i64,
    pub submit_at: i64,
    pub deadline_at: i64,
    pub mandate: CloseAllMandateV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum CloseAllStatusV1 {
    Scheduled,
    Armed,
    Triggered,
    Submitted,
    Working,
    PartiallyFilled,
    Filled,
    Canceled,
    Expired,
    Rejected,
    NoOppositePosition,
}

impl CloseAllStatusV1 {
    pub fn is_terminal(self) -> bool {
        matches!(
            self,
            Self::Filled
                | Self::Canceled
                | Self::Expired
                | Self::Rejected
                | Self::NoOppositePosition
        )
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CloseAllTriggerObservationV1 {
    pub event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub revision: u32,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub source: TriggerSourceV1,
    pub price_ticks: i64,
}

/// One bounded final snapshot per task in every retention profile. Financial
/// facts are read from the ordinary child owner, not synthesized here.
#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CloseAllOutputV1 {
    pub spec: CloseAllSpecV1,
    pub arm_at: i64,
    pub trigger: Option<CloseAllTriggerObservationV1>,
    pub position_snapshot_lots: Option<i64>,
    pub latched_lots: Option<i64>,
    pub place_command_id: Option<u64>,
    pub cancel_command_id: Option<u64>,
    pub child_order_id: Option<u64>,
    pub filled_lots: i64,
    pub working_lots: i64,
    pub terminal_unfilled_lots: i64,
    pub status: CloseAllStatusV1,
    #[serde(with="crate::checkpoint_codec::labels::optional") ]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
    pub terminal_at: Option<i64>,
    pub transition_count: usize,
}
