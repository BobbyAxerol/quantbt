use crate::session::causal_clock::EventTimesV1;
use quantbt_domain::ids::TimestampNs;

macro_rules! identity {
    ($name:ident) => {
        #[derive(
            Clone,
            Copy,
            Debug,
            Eq,
            PartialEq,
            Ord,
            PartialOrd,
            Hash,
            serde::Serialize,
            serde::Deserialize,
        )]
        pub struct $name(pub u64);
    };
}

identity!(OrderIdV1);
identity!(TaskIdV1);
identity!(CommandIdV1);
identity!(OrderRevisionIdV1);
identity!(FillIdV1);
identity!(ReportIdV1);

#[derive(
    Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd, serde::Serialize, serde::Deserialize,
)]
pub struct ReportRevisionV1(pub u32);

/// Owner-certified source/cause order within one economic timestamp. Ordinals
/// must be comparable across the supplied facts, not per-transport counters or
/// receipt order. This reducer consumes the certificate; it cannot prove it.
#[derive(
    Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd, serde::Serialize, serde::Deserialize,
)]
pub struct EconomicOrdinalV1(pub u64);

/// Magnitudes in the owner's declared, already-quantized size unit. Price
/// counts use its declared price quantum; None is an unpriced/market request.
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderTermsV1 {
    pub total: u64,
    pub price_count: Option<i64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum TerminalReasonV1 {
    Filled,
    Rejected,
    Canceled,
    Expired,
}

/// The original closing fact survives corrections; Filled is a closing reason,
/// not a claim that corrected actual quantity still equals accepted quantity.
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct TerminalStateV1 {
    pub reason: TerminalReasonV1,
    pub times: EventTimesV1,
    pub economic_ordinal: Option<EconomicOrdinalV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum LifecycleV1 {
    Created,
    Submitted,
    Working,
    PartiallyFilled,
    Terminal(TerminalStateV1),
}

impl LifecycleV1 {
    pub fn is_working(self) -> bool {
        matches!(self, Self::Working | Self::PartiallyFilled)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum PendingActionV1 {
    Submit(CommandIdV1),
    Amend(CommandIdV1),
    Cancel(CommandIdV1),
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct QuantityStateV1 {
    pub original_total: u64,
    pub accepted_total: u64,
    pub filled: u64,
    /// Accepted total minus actual fills, including after terminal closure.
    pub leaves: u64,
    /// Working demand, not a native-currency reservation amount.
    pub working: u64,
    pub pending_submission: u64,
    pub terminal_remainder: u64,
}

impl QuantityStateV1 {
    pub fn is_complete(self) -> bool {
        self.accepted_total != 0 && self.filled == self.accepted_total
    }

    pub(super) fn derive(
        original_total: u64,
        accepted_total: u64,
        filled: u64,
        lifecycle: LifecycleV1,
    ) -> OrderResultV1<Self> {
        let leaves = accepted_total
            .checked_sub(filled)
            .ok_or(OrderErrorV1::Overfill {
                accepted: accepted_total,
                reported: filled,
            })?;
        let terminal_remainder = match lifecycle {
            LifecycleV1::Terminal(terminal) if terminal.reason == TerminalReasonV1::Rejected => {
                original_total
            }
            LifecycleV1::Terminal(_) => leaves,
            _ => 0,
        };
        Ok(Self {
            original_total,
            accepted_total,
            filled,
            leaves,
            working: if lifecycle.is_working() { leaves } else { 0 },
            pending_submission: if lifecycle == LifecycleV1::Submitted {
                original_total
            } else {
                0
            },
            terminal_remainder,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct QuantityChangeV1 {
    /// False means an exact retry: the owner must not post effects again.
    pub applied: bool,
    pub before: QuantityStateV1,
    pub after: QuantityStateV1,
    pub filled_delta: i128,
    pub working_delta: i128,
    pub terminal_remainder_delta: i128,
}

impl QuantityChangeV1 {
    pub(super) fn new(
        before: QuantityStateV1,
        after: QuantityStateV1,
        applied: bool,
    ) -> OrderResultV1<Self> {
        let delta = |old: u64, new: u64| {
            i128::from(new)
                .checked_sub(i128::from(old))
                .ok_or(OrderErrorV1::ArithmeticOverflow)
        };
        Ok(Self {
            applied,
            before,
            after,
            filled_delta: delta(before.filled, after.filled)?,
            working_delta: delta(before.working, after.working)?,
            terminal_remainder_delta: delta(before.terminal_remainder, after.terminal_remainder)?,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PriorityV1 {
    pub since: TimestampNs,
    pub economic_ordinal: Option<EconomicOrdinalV1>,
    pub revision: OrderRevisionIdV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PriorityEffectV1 {
    Unchanged,
    Acquired(PriorityV1),
    Retained(PriorityV1),
    Lost {
        previous: PriorityV1,
        current: PriorityV1,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct HistoryLimitsV1 {
    pub commands: usize,
    pub accepted_revisions: usize,
    /// Includes every original report and every correction revision.
    pub reports: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RetentionKindV1 {
    Commands,
    AcceptedRevisions,
    Reports,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum OrderErrorV1 {
    InvalidLimits,
    InvalidTotal,
    WrongOrder(OrderIdV1),
    ArithmeticOverflow,
    ArithmeticUnderflow,
    AllocationFailed(RetentionKindV1),
    CapacityExceeded(RetentionKindV1),
    InvalidTimes,
    InvalidTransition,
    ActionAlreadyPending,
    UnknownCommand(CommandIdV1),
    CommandConflict(CommandIdV1),
    ResolutionConflict(CommandIdV1),
    RevisionReused(OrderRevisionIdV1),
    UnknownRevision(OrderRevisionIdV1),
    BeforeRequest,
    RetrogradeResolution,
    BoundaryBeforeExecution,
    ReportModeMismatch,
    ReportConflict(ReportIdV1),
    CorrectionRequired,
    InvalidCorrection,
    UnknownCorrectionTarget(ReportIdV1),
    NonIncreasingCorrectionRevision,
    ReportOutsideRevision,
    AfterTerminalBoundary,
    CumulativeRegression,
    CumulativeTimeRegression,
    Overfill { accepted: u64, reported: u64 },
    ExpiryConflict,
}

impl std::fmt::Display for OrderErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "order lifecycle v1: {self:?}")
    }
}

impl std::error::Error for OrderErrorV1 {}

pub type OrderResultV1<T> = Result<T, OrderErrorV1>;
