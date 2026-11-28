use super::fill_bracket::{FillBracketOutputV1, FillBracketSpecV1};
use crate::orders::{budget_v1::OrderQuoteBudgetModeV1, execution_v1::*};

pub const MAXIMUM_ALGORITHM_ACTIONS_V1: usize = 4_096;
pub const MAXIMUM_PROFIT_TARGETS_V1: usize = 64;
pub const MAXIMUM_ALGORITHM_REPORTS_V1: usize = 65_536;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmLocusV1 {
    Client,
    Native,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum ReferenceResolveV1 {
    Decision,
    Arrival,
    Refresh,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct BboReferenceV1 {
    pub same_side: bool,
    /// One-based price level, never queue rank.
    pub level: usize,
    /// Signed price-encoding counts, before side-directed grid quantization.
    pub offset_ticks: i64,
    pub maximum_age_ns: i64,
    pub resolve: ReferenceResolveV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum ProtectionActivationV1 {
    PartialFill,
    FullFill,
    ParentTerminalWithFill,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum OcoCancelV1 {
    Fill,
    Trigger,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum TriggerSourceV1 {
    Last,
    Mark,
    Index,
}

impl TriggerSourceV1 {
    pub(super) fn index(self) -> usize {
        match self {
            Self::Last => 0,
            Self::Mark => 1,
            Self::Index => 2,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ProfitTargetV1 {
    /// Absolute price-encoding counts, not distances from entry.
    pub trigger_ticks: i64,
    pub limit_ticks: i64,
    pub lots: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum TrailingDistanceV1 {
    /// Positive distance in price-encoding counts.
    Ticks(i64),
    /// Positive fraction of the favorable extreme; distance rounds upward.
    Ppm(u32),
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmPolicyV1 {
    Bbo {
        reference: BboReferenceV1,
    },
    Chase {
        reference: BboReferenceV1,
        cadence_ns: i64,
        max_attempts: usize,
        max_distance_ticks: i64,
    },
    Slicing {
        reference: Option<BboReferenceV1>,
        /// Maximum child demand count, in the original parent demand unit.
        child_count: i64,
        minimum_child_count: i64,
        cadence_ns: i64,
        random_seed: Option<u64>,
        twap: bool,
    },
    Bracket {
        activation: ProtectionActivationV1,
        oco: OcoCancelV1,
        source: TriggerSourceV1,
        /// Absolute trigger price, not an entry-relative distance.
        stop_ticks: i64,
        /// Absolute limit price; None creates a market child only on trigger.
        stop_limit_ticks: Option<i64>,
        /// Absolute UTC ns, unchanged across retries; None retains parent GTD.
        stop_expires_at: Option<i64>,
        take_profits: Vec<ProfitTargetV1>,
    },
    FillBracket {
        spec: FillBracketSpecV1,
    },
    Trailing {
        source: TriggerSourceV1,
        /// Absolute favorable activation threshold; None activates on the first
        /// selected observation after an actual entry fill becomes known.
        activation_ticks: Option<i64>,
        distance: TrailingDistanceV1,
        /// Nonnegative adverse offset from the latched stop trigger price.
        stop_limit_offset_ticks: Option<i64>,
    },
    /// Explicit owned-entry terminal handoff; legacy Bracket remains parallel.
    BracketHandoffV2 {
        activation: ProtectionActivationV1,
        oco: OcoCancelV1,
        source: TriggerSourceV1,
        stop_ticks: i64,
        stop_limit_ticks: Option<i64>,
        stop_expires_at: Option<i64>,
        take_profits: Vec<ProfitTargetV1>,
    },
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct AlgorithmSpecV1 {
    pub policy_id: u64,
    pub profile_revision: u64,
    pub locus: AlgorithmLocusV1,
    pub starts_at: i64,
    pub submit_at: i64,
    pub deadline_at: i64,
    pub maximum_actions: usize,
    pub command_id_base: u64,
    pub template: OrderPlaceV1,
    pub policy: AlgorithmPolicyV1,
}

impl AlgorithmSpecV1 {
    /// Initial client-to-native arrival; later native revisions are local.
    pub fn uses_arrival_reference(&self) -> bool {
        let reference = match &self.policy {
            AlgorithmPolicyV1::Bbo { reference } | AlgorithmPolicyV1::Chase { reference, .. } => {
                Some(reference)
            }
            AlgorithmPolicyV1::Slicing { reference, .. } => reference.as_ref(),
            _ => None,
        };
        reference.is_some_and(|value| value.resolve == ReferenceResolveV1::Arrival)
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct AlgorithmDecisionV1 {
    pub commands: Vec<OrderCommandV1>,
    pub next_wake_at: Option<i64>,
    /// Native arrival-local command batch: MAIN must not charge submit latency
    /// again. Other native actions are also local under MAIN's modeled profile.
    pub arrival_resolved: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmKnowledgeV1 {
    ActorKnown,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmQuantityUnitV1 {
    Lots,
    QuoteCount { mode: OrderQuoteBudgetModeV1 },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmStatusV1 {
    Waiting,
    Running,
    /// Known demand reached, not an authoritative client financial certificate.
    Complete,
    Incomplete,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmChildRoleV1 {
    Entry,
    Stop,
    TakeProfit { target: usize },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmPendingV1 {
    Submit,
    Amend,
    Cancel,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmCancelCauseV1 {
    Deadline,
    MaximumActions,
    MaximumAttempts,
    MaximumDistance,
    SliceCadence,
    OcoFill,
    OcoTrigger,
    /// Reservation handoff is not an instantaneous OCO cancellation.
    ProtectionBudgetTransfer,
    EntryAfterProtectionTrigger,
    ProtectionCorrection,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct AlgorithmChildViewV1 {
    pub order_id: u64,
    pub role: AlgorithmChildRoleV1,
    pub original_demand: OrderDemandV1,
    pub accepted_count: i64,
    pub filled_count: i64,
    pub actual_fill_lots: i64,
    pub working_count: i64,
    pub committed_count: i64,
    pub pending: Option<AlgorithmPendingV1>,
    pub terminal: bool,
    pub accepted_price_ticks: Option<i64>,
    pub revision_id: u64,
    pub cancel_cause: Option<AlgorithmCancelCauseV1>,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum AlgorithmTraceKindV1 {
    Reference {
        resolve: ReferenceResolveV1,
        side: i8,
        level: usize,
        known_at: i64,
        age_ns: i64,
        price_ticks: i64,
    },
    Command(OrderCommandV1),
    Report {
        report_id: u64,
        kind: OrderReportKindV1,
    },
    Observation {
        source: TriggerSourceV1,
        price_ticks: i64,
    },
    ProtectionEvaluation {
        source: TriggerSourceV1,
        price_ticks: i64,
        observed_at: i64,
    },
    ProtectionActivated,
    ProtectionRearmed {
        revision: u64,
    },
    TrailingExtreme {
        price_ticks: i64,
        stop_ticks: i64,
    },
    Trigger {
        role: AlgorithmChildRoleV1,
        price_ticks: i64,
    },
    CancelRequested {
        cause: AlgorithmCancelCauseV1,
    },
    Stopped {
        #[serde(with="crate::checkpoint_codec::labels::required") ]
        reason: crate::checkpoint_codec::labels::Label,
    },
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct AlgorithmTraceV1 {
    pub at: i64,
    pub order_id: Option<u64>,
    pub kind: AlgorithmTraceKindV1,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct AlgorithmOutputV1 {
    pub spec: AlgorithmSpecV1,
    pub knowledge: AlgorithmKnowledgeV1,
    pub known_at: Option<i64>,
    pub unit: AlgorithmQuantityUnitV1,
    pub original_target: OrderDemandV1,
    pub original_target_count: i64,
    /// All parent counts below use unit; exit quantities are separate lots.
    pub filled_count: i64,
    pub actual_fill_lots: i64,
    pub working_count: i64,
    /// Disjoint from working_count: submit- or cancel-pending commitment.
    pub pending_count: i64,
    pub unreleased_count: i64,
    pub terminal_unfilled_count: i64,
    pub exit_fill_lots: i64,
    pub open_protection_lots: i64,
    pub virtual_protection_lots: i64,
    pub exit_committed_lots: i64,
    pub pending_protection_lots: i64,
    pub protection_activated: bool,
    pub protection_revision: u64,
    pub stop_triggered: bool,
    pub profit_triggered: Vec<bool>,
    pub trailing_extreme_ticks: Option<i64>,
    pub trailing_stop_ticks: Option<i64>,
    pub fill_bracket: Option<FillBracketOutputV1>,
    pub status: AlgorithmStatusV1,
    #[serde(with="crate::checkpoint_codec::labels::optional") ]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
    pub actions: usize,
    pub children: Vec<AlgorithmChildViewV1>,
    pub trace: Vec<AlgorithmTraceV1>,
    pub trace_dropped: usize,
    pub audit_enabled: bool,
}
