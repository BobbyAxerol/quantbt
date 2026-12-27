//! Fixed-snapshot risk inputs and intentions, never a second financial book.
use crate::account::{carry::BorrowTermsV1, native_currency::*};
use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};

pub const RISK_SCHEMA_V1: u32 = 1;
pub const RISK_MAX_COMMITMENTS_V1: usize = 8;
pub const RISK_MAX_ACTIONS_V1: usize = 64;
pub const RISK_MAX_SCENARIOS_V1: usize = 256;
pub const RISK_MAX_PACKET_OPERATIONS_V1: usize = 64;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RiskMethodV1 {
    Gross,
    Scenario,
    VenueExact,
    CrossGross(u64),
    TieredGross(std::sync::Arc<RiskMaintenanceScheduleV1>),
    CrossScenario(u64),
    VenueLinear(std::sync::Arc<RiskVenueLinearPolicyV1>),
    BinanceAccount(std::sync::Arc<RiskBinanceAccountPolicyV1>),
    OkxOptions(std::sync::Arc<RiskOkxOptionsPolicyV1>),
    OkxAccount(std::sync::Arc<RiskOkxAccountPolicyV1>),
    /// Appended so existing account checkpoints keep their variant identity.
    OkxAccountDerivativeMr8(std::sync::Arc<RiskOkxAccountPolicyV1>),
    OkxAccountAutoBorrow(std::sync::Arc<RiskOkxAccountPolicyV1>),
    OkxAccountWorkingCredit(std::sync::Arc<RiskOkxAccountPolicyV1>),
}

impl RiskMethodV1 {
    pub const fn pool_id(&self) -> Option<u64> {
        match self {
            Self::CrossGross(id) | Self::CrossScenario(id) => Some(*id),
            _ => None,
        }
    }

    pub const fn is_scenario(&self) -> bool {
        matches!(self, Self::Scenario | Self::CrossScenario(_))
    }

    pub const fn is_pooled_scenario(&self) -> bool {
        matches!(self, Self::CrossScenario(_))
    }

    pub const fn is_venue_linear(&self) -> bool {
        matches!(self, Self::VenueLinear(_))
    }

    pub const fn is_binance_account(&self) -> bool {
        matches!(self, Self::BinanceAccount(_))
    }

    pub const fn is_okx_options(&self) -> bool {
        matches!(self, Self::OkxOptions(_)) || self.is_okx_account()
    }

    pub const fn is_okx_account(&self) -> bool {
        matches!(
            self,
            Self::OkxAccount(_)
                | Self::OkxAccountDerivativeMr8(_)
                | Self::OkxAccountAutoBorrow(_)
                | Self::OkxAccountWorkingCredit(_)
        )
    }

    pub fn okx_account_policy(&self) -> Option<&RiskOkxAccountPolicyV1> {
        match self {
            Self::OkxAccount(policy)
            | Self::OkxAccountDerivativeMr8(policy)
            | Self::OkxAccountAutoBorrow(policy)
            | Self::OkxAccountWorkingCredit(policy) => Some(policy),
            _ => None,
        }
    }

    pub const fn uses_okx_derivative_mr8(&self) -> bool {
        matches!(
            self,
            Self::OkxAccountDerivativeMr8(_)
                | Self::OkxAccountAutoBorrow(_)
                | Self::OkxAccountWorkingCredit(_)
        )
    }

    pub const fn uses_okx_auto_borrow(&self) -> bool {
        matches!(
            self,
            Self::OkxAccountAutoBorrow(_) | Self::OkxAccountWorkingCredit(_)
        )
    }

    pub const fn uses_okx_working_credit(&self) -> bool {
        matches!(self, Self::OkxAccountWorkingCredit(_))
    }

    pub const fn is_venue_admission(&self) -> bool {
        self.is_venue_linear() || self.is_binance_account() || self.is_okx_options()
    }

    pub const fn is_gross(&self) -> bool {
        matches!(
            self,
            Self::Gross | Self::CrossGross(_) | Self::TieredGross(_)
        )
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RiskMaintenanceBasisV1 {
    Lots {
        contract_step: quantbt_domain::quantity_contract::ExactDecimalV1,
        contract_multiplier: quantbt_domain::quantity_contract::ExactDecimalV1,
    },
    SettlementNotional,
    /// Base settlement amount for inverse contracts, with deduction in the same coin.
    InverseSettlementNotional,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskMaintenanceTierV1 {
    /// Inclusive upper bound in the schedule's declared basis.
    pub upper_bound: f64,
    pub rate: f64,
    pub deduction: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskMaintenanceScheduleV1 {
    pub instrument: InstrumentId,
    pub basis: RiskMaintenanceBasisV1,
    pub tiers: Vec<RiskMaintenanceTierV1>,
    pub manifest_sha256: String,
    pub resolved_sha256: String,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskVenueLinearPolicyV1 {
    pub source_sha256: String,
    pub policy_sha256: String,
    pub rules: RiskVenueLinearRulesV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RiskVenueLinearRulesV1 {
    Binance(RiskMaintenanceScheduleV1),
    Okx {
        spot_shock: f64,
        extreme_shock: f64,
        basis_rate: f64,
        minimum_charge_rate: f64,
        maximum_raw_charge_usd: f64,
        depeg_rate: f64,
    },
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskVenueLinearAssessmentV1 {
    pub mark: f64,
    pub asset_index: f64,
    pub notional_usd: f64,
    pub adjusted_equity_usd: f64,
    pub initial_margin_usd: f64,
    pub maintenance_margin_usd: f64,
    pub components: Vec<(&'static str, f64)>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskBinanceFuturesMarginV1 {
    pub schedule: RiskMaintenanceScheduleV1,
    pub initial_rate: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskBinanceLoanMarginV1 {
    pub currency: CurrencyId,
    pub initial_rate: f64,
    pub maintenance_rate: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskBinanceAccountPolicyV1 {
    pub source_sha256: String,
    pub policy_sha256: String,
    pub futures: Vec<RiskBinanceFuturesMarginV1>,
    pub loans: Vec<RiskBinanceLoanMarginV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskBinanceAccountAssessmentV1 {
    pub equity_before_open_loss: f64,
    pub open_loss: f64,
    pub futures_initial_margin: f64,
    pub futures_maintenance_margin: f64,
    pub loan_initial_margin: f64,
    pub loan_maintenance_margin: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxOptionChargeV1 {
    pub instrument: InstrumentId,
    pub long_per_lot_usd: f64,
    pub short_per_lot_usd: f64,
}

pub const OKX_STRESS_COMPONENTS: [&str; 7] = ["MR1", "MR2", "MR3", "MR4", "MR5", "MR6", "MR9"];

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxOptionUnitV1 {
    pub unit_id: u64,
    pub contracts: Vec<RiskOkxOptionChargeV1>,
    pub scenarios: [Vec<u64>; OKX_STRESS_COMPONENTS.len()],
    /// Scope band for the declared first-tier reduction costs.
    pub maximum_raw_charge_usd: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxOptionsPolicyV1 {
    pub source_sha256: String,
    pub policy_sha256: String,
    pub anchor: FinancialValuationFrameV1,
    pub units: Vec<RiskOkxOptionUnitV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxStressFrameV1 {
    pub anchor: FinancialValuationFrameV1,
    pub scenarios: Vec<RiskScenarioV1>,
    /// Option delta per native multiplier unit, in underlying units.
    pub deltas: Vec<Option<f64>>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxSpotOffsetV1 {
    pub unit_id: u64,
    pub currency: CurrencyId,
    pub maximum_spot_in_use: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxLoanScheduleV1 {
    pub currency: CurrencyId,
    pub initial_rate: f64,
    pub maintenance: Vec<RiskCollateralTierV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskOkxAccountPolicyV1 {
    pub source_sha256: String,
    pub policy_sha256: String,
    pub units: Vec<RiskOkxOptionUnitV1>,
    pub grids: Vec<RiskOkxStressFrameV1>,
    pub spot_offsets: Vec<RiskOkxSpotOffsetV1>,
    pub loans: Vec<RiskOkxLoanScheduleV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskOkxOptionUnitAssessmentV1 {
    pub unit_id: u64,
    pub stresses: [f64; OKX_STRESS_COMPONENTS.len()],
    pub reduction_floor: f64,
    pub maintenance_margin: f64,
    pub spot_in_use: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskOkxOptionsAssessmentV1 {
    pub units: Vec<RiskOkxOptionUnitAssessmentV1>,
    pub initial_margin: f64,
    pub maintenance_margin: f64,
    pub borrow_potential: f64,
    pub derivative_borrow_deficit: f64,
    pub borrow_initial: f64,
    pub borrow_maintenance: f64,
    pub grid_as_of: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RiskTierModeV1 {
    Marginal,
    WholeBalance,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskCollateralTierV1 {
    /// Native currency units; only the final band has no upper bound.
    pub upper_bound: Option<f64>,
    pub factor: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskCollateralScheduleV1 {
    pub currency: CurrencyId,
    pub mode: RiskTierModeV1,
    pub tiers: Vec<RiskCollateralTierV1>,
    pub locked_eligible: bool,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskMarginParametersV1 {
    /// Gross rates or scenario-loss scales, according to the profile method.
    pub initial_rate: f64,
    pub maintenance_rate: f64,
    pub initial_floor: f64,
    pub maintenance_floor: f64,
    pub initial_addon: f64,
    pub maintenance_addon: f64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskProfileV1 {
    pub account: AccountId,
    pub profile_id: u64,
    pub revision: u64,
    pub effective_at: i64,
    pub available_at: i64,
    pub maximum_age_ns: i64,
    pub method: RiskMethodV1,
    pub collateral: Vec<RiskCollateralScheduleV1>,
    pub margin: RiskMarginParametersV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskScenarioV1 {
    pub scenario_id: u64,
    /// Joint hypothetical marks/FX at the base frontier and risk numeraire.
    pub frame: FinancialValuationFrameV1,
    /// Dense currency order; multiplies positive eligible collateral only.
    pub collateral_factors: Vec<f64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RiskObligationKindV1 {
    ExternalOutflow,
    Payable,
    BorrowRecall,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskObligationV1 {
    pub obligation_id: u64,
    pub account: AccountId,
    pub currency: CurrencyId,
    pub count: i64,
    pub due_at: i64,
    pub available_at: i64,
    /// Payable/recall entries index existing liabilities, not extra outflows.
    pub kind: RiskObligationKindV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskCommitmentV1 {
    pub commitment_id: u64,
    pub account: AccountId,
    pub operations: Vec<FinancialOperationV1>,
    pub initial_charge: f64,
    pub maintenance_charge: f64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RiskActionKindV1 {
    Repay,
    Reduce,
    Hedge,
    PartialLiquidation,
    Borrow,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskActionCapacityV1 {
    pub operation_id: u64,
    /// Absolute position lots, spot base counts, or repayment/borrow counts.
    pub maximum_abs_count: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskCreditV1 {
    pub account: AccountId,
    pub currency: CurrencyId,
    pub terms: BorrowTermsV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskActionPacketV1 {
    pub action_id: u64,
    /// Smaller priority is considered first.
    pub priority: u32,
    pub kind: RiskActionKindV1,
    pub operations: Vec<FinancialOperationV1>,
    pub capacities: Vec<RiskActionCapacityV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskPlannerRequestV1 {
    pub retry_budget: usize,
    pub actions: Vec<RiskActionPacketV1>,
    pub credit: Vec<RiskCreditV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskFactorBandV1 {
    pub account: AccountId,
    pub factor: crate::account::products::risk::ProductFactorV1,
    pub target: f64,
    pub tolerance: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskResidualV1 {
    pub factor_id: u64,
    pub unit: u8,
    pub delta: Option<f64>,
    pub gamma: Option<f64>,
    pub target: f64,
    pub tolerance: f64,
    pub above_band: Option<bool>,
    pub status: u8,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RiskRequestV1 {
    pub version: u32,
    /// Its reporting_currency is the native risk numeraire, not display FX.
    pub frame: FinancialValuationFrameV1,
    pub profiles: Vec<RiskProfileV1>,
    pub scenarios: Vec<RiskScenarioV1>,
    pub obligations: Vec<RiskObligationV1>,
    /// Strictly increasing absolute times, each >= frame.as_of; empty = as_of.
    pub horizons: Vec<i64>,
    pub commitments: Vec<RiskCommitmentV1>,
    pub planner: Option<RiskPlannerRequestV1>,
    pub factor_bands: Vec<RiskFactorBandV1>,
}

impl RiskRequestV1 {
    pub fn uses_joint_portfolio_margin(&self) -> bool {
        self.profiles.iter().any(|p| p.method.is_pooled_scenario())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiskStatusV1 {
    Unavailable,
    BankruptOrUnresolvedDeficit,
    MarginBreach,
    SolventButCurrencyShortfall,
    BorrowRecallPending,
    SettlementPending,
    SolventAndLiquid,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct RiskFlagsV1 {
    pub unavailable: bool,
    pub negative_nav: bool,
    pub margin_breach: bool,
    pub currency_shortfall: bool,
    pub borrow_recall_pending: bool,
    pub settlement_pending: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RiskIssueV1 {
    MissingProfile(AccountId),
    FutureProfile(AccountId),
    StaleProfile(AccountId),
    UnsupportedVenueExact(AccountId),
    MissingCollateralSchedule(AccountId, CurrencyId),
    MissingScenarios(AccountId),
    Valuation(FinancialValuationIssueV1),
    MissingLiquidityFx(AccountId, CurrencyId),
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskCurrencyLiquidityV1 {
    pub account: AccountId,
    pub currency: CurrencyId,
    pub horizon: i64,
    pub available_count: i64,
    pub reserved_count: i64,
    pub locked_count: i64,
    /// Always zero here: already settled receipts are in actual available.
    pub eligible_settled_inflow_count: i64,
    pub due_outflow_count: i64,
    pub liquidity_count: i64,
    pub shortfall_count: i64,
    pub shortfall_risk_value: Option<f64>,
    pub recalled: bool,
    pub settlement_pending: bool,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskScenarioResultV1 {
    pub scenario_id: u64,
    pub nav: Option<f64>,
    pub eligible_collateral: Option<f64>,
    pub nav_loss: Option<f64>,
    pub collateral_loss: Option<f64>,
    pub loss: Option<f64>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskUnitReportV1 {
    pub account: AccountId,
    pub position_lots: Vec<(InstrumentId, i64)>,
    /// Native net economic currency exposure, not a sum across currencies.
    pub currency_exposures: Vec<(CurrencyId, f64)>,
    pub factors: Vec<RiskResidualV1>,
    pub profile_id: Option<u64>,
    pub profile_revision: Option<u64>,
    pub method: Option<RiskMethodV1>,
    pub venue_linear: Option<RiskVenueLinearAssessmentV1>,
    pub binance_account: Option<RiskBinanceAccountAssessmentV1>,
    pub okx_options: Option<RiskOkxOptionsAssessmentV1>,
    pub(super) okx_spot_alternative: Option<RiskOkxOptionsAssessmentV1>,
    pub nav: Option<f64>,
    pub eligible_collateral: Option<f64>,
    pub gross_exposure: Option<f64>,
    pub initial_margin: Option<f64>,
    pub maintenance_margin: Option<f64>,
    pub initial_shortfall: Option<f64>,
    pub maintenance_shortfall: Option<f64>,
    pub currency_shortfall_risk_value: Option<f64>,
    /// Present when the account is too large for one double to show a unit.
    pub(crate) exact_margin: Option<super::RiskExactMarginV1>,
    pub status: RiskStatusV1,
    pub flags: RiskFlagsV1,
    pub liquidity: Vec<RiskCurrencyLiquidityV1>,
    pub scenarios: Vec<RiskScenarioResultV1>,
    pub issues: Vec<RiskIssueV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskSnapshotV1 {
    pub units: Vec<RiskUnitReportV1>,
    pub pools: Vec<RiskMarginPoolV1>,
    pub status: RiskStatusV1,
    pub flags: RiskFlagsV1,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskMarginPoolV1 {
    pub pool_id: u64,
    pub accounts: Vec<AccountId>,
    pub nav: Option<f64>,
    pub eligible_collateral: Option<f64>,
    pub gross_exposure: Option<f64>,
    pub initial_margin: Option<f64>,
    pub maintenance_margin: Option<f64>,
    pub initial_shortfall: Option<f64>,
    pub maintenance_shortfall: Option<f64>,
    pub(crate) exact_margin: Option<super::RiskExactMarginV1>,
    pub scenarios: Vec<RiskScenarioResultV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskCompletionPathV1 {
    pub completed_mask: u16,
    pub completed_commitments: Vec<u64>,
    pub snapshot: Option<RiskSnapshotV1>,
    pub rejection: Option<FinancialErrorV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskAdverseUnitV1 {
    pub account: AccountId,
    pub minimum_nav: Option<f64>,
    pub minimum_collateral: Option<f64>,
    pub maximum_initial_shortfall: Option<f64>,
    pub maximum_maintenance_shortfall: Option<f64>,
    pub maximum_currency_shortfall_risk_value: Option<f64>,
    pub flags: RiskFlagsV1,
    pub status: RiskStatusV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiskActionDispositionV1 {
    Ranked,
    RejectedCapacity,
    RejectedOperation,
    RejectedFinancialApply,
    RejectedUnavailable,
    RejectedWorsensMaintenance,
    RejectedNewCurrencyShortfall,
    RejectedNotImproving,
    RejectedCredit,
    RetryBudgetExhausted,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskActionResultV1 {
    pub action_id: u64,
    pub disposition: RiskActionDispositionV1,
    pub financial_error: Option<FinancialErrorV1>,
    pub maintenance_deficit_reduction: Option<f64>,
    pub currency_shortfall_reduction: Option<f64>,
    pub actual_fee_cost: Option<f64>,
    pub preview: Option<RiskSnapshotV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiskPlannerStatusV1 {
    NotRequested,
    NoActionRequired,
    Planned,
    Stalled,
    Unavailable,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskPlannerReportV1 {
    pub status: RiskPlannerStatusV1,
    pub restrict_new_risk: Vec<AccountId>,
    pub cancel_commitments: Vec<u64>,
    pub ranked_action_ids: Vec<u64>,
    pub actions: Vec<RiskActionResultV1>,
    pub attempted: usize,
    pub retry_budget: usize,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskReportV1 {
    pub version: u32,
    pub as_of: i64,
    pub risk_currency: CurrencyId,
    pub actual: RiskSnapshotV1,
    /// All completed, or an explicit rejected completion path.
    pub projected: RiskCompletionPathV1,
    /// Componentwise envelope, not one supposedly realizable portfolio.
    pub adverse: Vec<RiskAdverseUnitV1>,
    pub completion_paths: Vec<RiskCompletionPathV1>,
    pub planner: RiskPlannerReportV1,
    pub execution_integration_pending: bool,
}
