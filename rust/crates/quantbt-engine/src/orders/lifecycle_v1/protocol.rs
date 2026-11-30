use super::types::*;
use crate::session::causal_clock::EventTimesV1;
use quantbt_domain::ids::TimestampNs;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum CommandKindV1 {
    Submit {
        revision: OrderRevisionIdV1,
        terms: OrderTermsV1,
    },
    Amend {
        revision: OrderRevisionIdV1,
        terms: OrderTermsV1,
    },
    Cancel,
}

impl CommandKindV1 {
    pub fn revision(self) -> Option<OrderRevisionIdV1> {
        match self {
            Self::Submit { revision, .. } | Self::Amend { revision, .. } => Some(revision),
            Self::Cancel => None,
        }
    }

    pub fn terms(self) -> Option<OrderTermsV1> {
        match self {
            Self::Submit { terms, .. } | Self::Amend { terms, .. } => Some(terms),
            Self::Cancel => None,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CommandRequestV1 {
    pub order: OrderIdV1,
    pub id: CommandIdV1,
    pub requested_at: TimestampNs,
    pub kind: CommandKindV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum RejectionReasonV1 {
    /// Domain reason supplied by the authoritative admission/risk owner.
    Admission(u32),
    TotalBelowFilled {
        proposed: u64,
        filled: u64,
    },
    AlreadyTerminal,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum CommandDecisionV1 {
    Accept,
    Reject(RejectionReasonV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CommandResolutionV1 {
    pub command: CommandIdV1,
    /// This is the applied effective fact, not an announcement of future work.
    pub times: EventTimesV1,
    /// None retains boundary-first ties; Some is an owner-certified cause order.
    pub economic_ordinal: Option<EconomicOrdinalV1>,
    pub decision: CommandDecisionV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum CommandOutcomeV1 {
    Accepted,
    Rejected(RejectionReasonV1),
    /// A fill/expiry closed the order while this cancel was pending.
    AlreadyTerminal,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ResolutionRecordV1 {
    pub resolution: CommandResolutionV1,
    pub outcome: CommandOutcomeV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CommandRecordV1 {
    pub request: CommandRequestV1,
    pub resolution: Option<ResolutionRecordV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct AcceptedRevisionV1 {
    pub id: OrderRevisionIdV1,
    pub command: CommandIdV1,
    pub terms: OrderTermsV1,
    pub effective_at: TimestampNs,
    pub economic_ordinal: Option<EconomicOrdinalV1>,
    pub priority: PriorityV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResolutionEffectV1 {
    pub quantities: QuantityChangeV1,
    pub outcome: CommandOutcomeV1,
    pub priority: PriorityEffectV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum ReportModeV1 {
    Incremental,
    Cumulative,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum ExecutionValueV1 {
    Incremental {
        fill: FillIdV1,
        quantity: u64,
        price_count: i64,
    },
    /// Sequence identifies a source snapshot, not a fill. Cumulative snapshots
    /// reconcile quantity only; they are not a substitute for a financial ledger.
    Cumulative { sequence: u64, quantity: u64 },
}

impl ExecutionValueV1 {
    pub fn quantity(self) -> u64 {
        match self {
            Self::Incremental { quantity, .. } | Self::Cumulative { quantity, .. } => quantity,
        }
    }

    pub(super) fn same_key(self, other: Self) -> bool {
        match (self, other) {
            (Self::Incremental { fill: a, .. }, Self::Incremental { fill: b, .. }) => a == b,
            (Self::Cumulative { sequence: a, .. }, Self::Cumulative { sequence: b, .. }) => a == b,
            _ => false,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ExecutionReportV1 {
    pub order: OrderIdV1,
    /// Transport/logical report identity. Retry keeps this entire row unchanged.
    pub id: ReportIdV1,
    /// Original is zero; a correction must exceed the latest revision of its key.
    pub revision: ReportRevisionV1,
    pub order_revision: OrderRevisionIdV1,
    pub times: EventTimesV1,
    /// Economic execution order, never inferred from availability or receipt.
    pub economic_ordinal: Option<EconomicOrdinalV1>,
    pub value: ExecutionValueV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum ReportAdmissionV1 {
    Original,
    /// The owner certifies source authorization. This reducer verifies the
    /// target/key/revision, but cannot authenticate an external source.
    AuthorizedCorrection {
        previous: ReportIdV1,
    },
    /// A higher source sequence confirms the filled total without a new
    /// execution. The financial owner selects this only without a posting.
    CumulativeConfirmation,
    /// The source replaces one actual fill and attests to the new total
    /// through the last retained quantity-bearing snapshot.
    AuthorizedCumulativeRestatement {
        previous: ReportIdV1,
        through: ReportIdV1,
        through_quantity: u64,
    },
    /// Membership of a single committed source group. The reducer reconstructs
    /// all members together when reading the effective cumulative history.
    AuthorizedCumulativeGroup {
        previous: ReportIdV1,
        first: ReportIdV1,
        count: u16,
        frontier: CumulativeCorrectionFrontierV1,
    },
}

impl ReportAdmissionV1 {
    pub fn correction_target(self) -> Option<ReportIdV1> {
        match self {
            Self::AuthorizedCorrection { previous }
            | Self::AuthorizedCumulativeRestatement { previous, .. }
            | Self::AuthorizedCumulativeGroup { previous, .. } => Some(previous),
            Self::Original | Self::CumulativeConfirmation => None,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CumulativeCorrectionFrontierV1 {
    pub through: ReportIdV1,
    pub quantity: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ReportRecordV1 {
    pub report: ExecutionReportV1,
    pub admission: ReportAdmissionV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ReportEffectV1 {
    pub quantities: QuantityChangeV1,
    /// Price-only corrections still return both facts with a zero fill delta.
    pub previous: Option<ExecutionReportV1>,
    pub current: ExecutionReportV1,
}
