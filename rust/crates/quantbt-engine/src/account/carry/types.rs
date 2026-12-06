use crate::account::native_currency::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::ExactDecimalV1,
};
use std::collections::BTreeMap;

pub const CARRY_SCHEMA_V1: u32 = 1;
pub const FUNDING_ENTITLEMENT_HISTORY_SCHEMA_V1: u32 = 1;
pub const FINANCIAL_FX_INVALIDATION_SCHEMA_V1: u32 = 1;
pub const CARRY_OPERATION_BASE: u64 = 1 << 62;

/// Publication semantics for the existing financial strategy callback.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum OrderFeedbackDeliveryV1 {
    #[default]
    Legacy,
    Sequential,
    SealedBatch,
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RateLawV1 {
    PerPeriod,
    NominalApr,
    EffectiveApy,
    OrderQuotaPerPeriod {
        digest: [u8; 32],
        quantum: ExactDecimalV1,
    },
}

impl RateLawV1 {
    pub fn order_quota(self) -> Option<[u8; 32]> {
        match self {
            Self::OrderQuotaPerPeriod { digest, .. } => Some(digest),
            _ => None,
        }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BorrowTermsV1 {
    pub rate: ExactDecimalV1,
    pub law: RateLawV1,
    pub period_ns: i64,
    pub free_count: i64,
    pub capacity: i64,
    pub grace_until: i64,
    pub available_at: i64,
    pub maximum_age_ns: i64,
    pub minimum_accrual_count: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum CarryActionV1 {
    Order(crate::orders::execution_v1::OrderActionV1),
    Product(crate::account::products::ProductActionV1),
    BorrowTerms {
        account: AccountId,
        currency: CurrencyId,
        terms: BorrowTermsV1,
    },
    Borrow {
        account: AccountId,
        currency: CurrencyId,
        count: i64,
    },
    Accrue {
        account: AccountId,
        currency: CurrencyId,
        capitalize: bool,
    },
    Repay {
        account: AccountId,
        currency: CurrencyId,
        budget: i64,
        interest_first: bool,
        partial: bool,
    },
    Recall {
        account: AccountId,
        currency: CurrencyId,
    },
    FundingEstimate {
        account: AccountId,
        instrument: InstrumentId,
        rate: ExactDecimalV1,
    },
    FundingEntitlement {
        account: AccountId,
        instrument: InstrumentId,
        requested_lots: i64,
        reference: ExactDecimalV1,
    },
    FundingPayment {
        entitlement: u64,
        rate: ExactDecimalV1,
    },
    FundingCorrection {
        payment: u64,
        rate: ExactDecimalV1,
    },
    YieldAccrual {
        holder: AccountId,
        asset: CurrencyId,
        recipient: AccountId,
        reward: CurrencyId,
        per_unit: ExactDecimalV1,
        include_locked: bool,
        include_reserved: bool,
    },
    ClaimPayment {
        claim: u64,
        count: i64,
    },
    Rebase {
        account: AccountId,
        asset: CurrencyId,
        ratio: ExactDecimalV1,
        include_locked: bool,
    },
    ShareRatio {
        asset: CurrencyId,
        underlying: CurrencyId,
        ratio: ExactDecimalV1,
    },
    RedeemRequest {
        account: AccountId,
        asset: CurrencyId,
        output: CurrencyId,
        count: i64,
        ratio: ExactDecimalV1,
        expires_at: i64,
        capacity: i64,
        minimum: i64,
    },
    RedeemAccept {
        request: u64,
        input_count: i64,
    },
    RedeemPayment {
        request: u64,
        output_count: i64,
    },
    RedeemCancel {
        request: u64,
    },
    TransferRequest {
        from: AccountId,
        to: AccountId,
        currency: CurrencyId,
        count: i64,
    },
    TransferCredit {
        request: u64,
        count: i64,
    },
    TransferReturn {
        request: u64,
        count: i64,
    },
    WithdrawalPermission {
        account: AccountId,
        currency: CurrencyId,
        enabled: bool,
    },
    FxObservation {
        asset: CurrencyId,
        value: f64,
        maximum_age_ns: i64,
    },
    FxInvalidation {
        asset: CurrencyId,
        reason: FxInvalidationReasonV1,
    },
    MarkObservation {
        instrument: InstrumentId,
        value: f64,
        maximum_age_ns: i64,
    },
    // Append only to preserve the existing durable event variant indices.
    ImportFundingV1(Box<super::ImportedFundingHandoffV1>),
    ImportFundingWithHistoryV2(Box<super::ImportedFundingBoundaryV2>),
    ImportProductLifecycleV1(Box<super::ImportedProductLifecycleV1>),
    ImportDormantProductClaimsV1(BTreeMap<u64, crate::account::products::ProductClaimV1>),
    FundingEntitlementBySide {
        account: AccountId,
        instrument: InstrumentId,
        position_side: PositionSideV1,
        requested_lots: i64,
        reference: ExactDecimalV1,
    },
    OkxForcedRepayV1 {
        account: AccountId,
        collateral: Option<ResourceAmountV1>,
        bridge: ResourceAmountV1,
        debt: ResourceAmountV1,
    },
    OkxForcedRepayUplV1 {
        account: AccountId,
        collateral: Option<ResourceAmountV1>,
        bridge: ResourceAmountV1,
        debt: ResourceAmountV1,
    },
    ImportFundingWithProofV3(Box<super::ImportedFundingBoundaryV3>),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum FxInvalidationReasonV1 {
    Unavailable = 1,
    Stale = 2,
    SourceGap = 3,
    Conflict = 4,
    Revoked = 5,
}

impl TryFrom<i64> for FxInvalidationReasonV1 {
    type Error = FinancialErrorV1;
    fn try_from(value: i64) -> FinancialResult<Self> {
        match value {
            1 => Ok(Self::Unavailable),
            2 => Ok(Self::Stale),
            3 => Ok(Self::SourceGap),
            4 => Ok(Self::Conflict),
            5 => Ok(Self::Revoked),
            _ => Err(FinancialErrorV1::InvalidInput("FX invalidation reason")),
        }
    }
}

/// Persistent source authority, including when the numeric FX is absent.
#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct FxValidityV1 {
    pub asset: CurrencyId,
    pub event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub revision: u32,
    pub invalid_reason: Option<FxInvalidationReasonV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CarryEventV1 {
    pub event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub microstep: u32,
    pub revision: u32,
    pub causes: Vec<u64>,
    pub fees: Vec<FinancialFeeV1>,
    pub action: CarryActionV1,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CarryBundleV1 {
    pub version: u32,
    pub events: Vec<CarryEventV1>,
    pub maximum_events: usize,
    pub max_events_per_timestamp: usize,
    pub max_microstep: u32,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BorrowStateV1 {
    pub terms: BorrowTermsV1,
    pub accrued_through: i64,
    pub recalled: bool,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FundingEntitlementV1 {
    pub account: AccountId,
    /// The instrument element of the canonical position key; Net is unchanged.
    pub instrument: InstrumentId,
    pub lots: i64,
    pub requested_lots: i64,
    pub reference: ExactDecimalV1,
    pub paid: bool,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct IncomeClaimV1 {
    pub account: AccountId,
    pub currency: CurrencyId,
    pub remaining: i64,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FundingPaymentStateV1 {
    pub entitlement: u64,
    pub amount: i64,
    pub revision: u32,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RedemptionV1 {
    pub account: AccountId,
    pub asset: CurrencyId,
    pub output: CurrencyId,
    pub ratio: ExactDecimalV1,
    pub expires_at: i64,
    pub minimum: i64,
    pub requested: i64,
    pub locked: i64,
    pub pending: i64,
    pub paid: i64,
    pub capacity_remaining: i64,
    pub canceled: bool,
}
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CarryStateV1 {
    pub products: crate::account::products::ProductStateV1,
    pub borrow: BTreeMap<BalanceKeyV1, BorrowStateV1>,
    pub entitlements: BTreeMap<u64, FundingEntitlementV1>,
    pub funding_payments: BTreeMap<u64, FundingPaymentStateV1>,
    pub claims: BTreeMap<u64, IncomeClaimV1>,
    pub redemptions: BTreeMap<u64, RedemptionV1>,
    pub withdrawals: BTreeMap<BalanceKeyV1, bool>,
    pub estimates: BTreeMap<(AccountId, InstrumentId), (i64, ExactDecimalV1)>,
    pub share_ratios: BTreeMap<CurrencyId, (CurrencyId, ExactDecimalV1, i64, u32)>,
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum CarryDispositionV1 {
    Applied,
    Observation,
    Shortfall,
    Rejected,
    Duplicate,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CarryTraceV1 {
    pub event_id: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub account: Option<AccountId>,
    pub currency: Option<CurrencyId>,
    pub eligible_count: i64,
    pub amount_count: i64,
    pub requested_count: i64,
    pub disposition: CarryDispositionV1,
}
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CarryReportV1 {
    pub bar_controller_work: Option<super::BarControllerWorkSnapshotV1>,
    pub command_work: Option<super::SubmittedCommandWorkV1>,
    pub work_order_contract: bool,
    pub work_bar_controller_contract: bool,
    pub bar_controller: Option<crate::orders::bar_controller_v1::BarControllerSnapshotV1>,
    pub fx_validity: Vec<FxValidityV1>,
    pub order_execution: Option<crate::orders::execution_v1::OrderExecutionOutputV1>,
    pub product_trace: Vec<crate::account::products::ProductTraceV1>,
    pub product_state: crate::account::products::ProductStateV1,
    pub visited: usize,
    pub duplicates: usize,
    pub observations: usize,
    pub shortfalls: usize,
    pub rejected: usize,
    pub last_event: Option<u64>,
    pub trace: Vec<CarryTraceV1>,
    pub outstanding: Vec<String>,
    pub pending_events: usize,
}

#[derive(Clone, Debug, PartialEq)]
pub struct LiquidityPointV1 {
    pub account: AccountId,
    pub currency: CurrencyId,
    pub available: i64,
    pub reserved: i64,
    pub locked: i64,
    pub receivable: i64,
    pub principal: i64,
    pub interest: i64,
    pub recalled: bool,
    pub due_shortfall: i64,
    /// Current authorized source terms, not a risk-side replacement credit book.
    pub borrow_terms: Option<BorrowTermsV1>,
}
