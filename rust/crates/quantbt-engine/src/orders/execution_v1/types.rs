use crate::{
    account::native_currency::{FinancialPriceV1, PositionSideV1},
    orders::budget_v1::{OrderFeeRuleV1, OrderQuoteBudgetModeV1},
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1},
};

pub const ORDER_EXECUTION_SCHEMA_V1: u32 = 1;

/// A profile is a modeled rule, never an inferred current venue specification.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderExecutionProfileV1 {
    pub revision: u64,
    pub report_mode: crate::orders::lifecycle_v1::ReportModeV1,
    pub maximum_orders: usize,
    pub maximum_reports_per_order: usize,
    pub maximum_commands_per_callback: usize,
    pub submit_latency_ns: i64,
    pub cancel_latency_ns: i64,
    pub amend_latency_ns: i64,
    pub feedback_latency_ns: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderInstrumentKindV1 {
    Spot { base: CurrencyId, quote: CurrencyId },
    Position { instrument: InstrumentId },
}

/// Instrument references bind the already compiled financial plan. Quote-price
/// ticks and quantity lots remain separate dimensions even when both are ints.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderInstrumentBindingV1 {
    pub symbol: u32,
    pub definition_revision: u64,
    pub kind: OrderInstrumentKindV1,
    pub price_quantum: DecimalQuantumV1,
    pub quantity_quantum: DecimalQuantumV1,
    pub minimum_lots: i64,
    pub maximum_lots: i64,
    pub minimum_quote_notional_count: i64,
    pub lower_price_ticks: Option<i64>,
    pub upper_price_ticks: Option<i64>,
    pub maker_fees: Vec<OrderFeeRuleV1>,
    pub taker_fees: Vec<OrderFeeRuleV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderDemandV1 {
    /// Contracts for a position instrument, base-lot units for a spot pair.
    Lots(i64),
    Quote {
        count: i64,
        mode: OrderQuoteBudgetModeV1,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderStyleV1 {
    Market,
    Limit { price_ticks: i64 },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderTimeInForceV1 {
    Gtc,
    Ioc,
    Fok,
    Gtd { expires_at: i64 },
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderPlaceV1 {
    pub order_id: u64,
    pub task_id: u64,
    pub revision_id: u64,
    pub account: AccountId,
    pub symbol: u32,
    pub side: i8,
    pub style: OrderStyleV1,
    pub tif: OrderTimeInForceV1,
    pub demand: OrderDemandV1,
    pub reduce_only: bool,
    pub post_only: bool,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderCommandKindV1 {
    Place(OrderPlaceV1),
    Cancel {
        order_id: u64,
    },
    /// The new accepted total, never the requested new leaves quantity.
    Amend {
        order_id: u64,
        revision_id: u64,
        total: OrderDemandV1,
        price_ticks: Option<i64>,
    },
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderCommandV1 {
    pub command_id: u64,
    pub kind: OrderCommandKindV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderLiquidityRoleV1 {
    Maker,
    Taker,
}

/// An explicit bounded synthetic execution opportunity, not a prescribed fill.
/// The session must have a real eligible order and pass financial admission.
/// All orders share its remaining lot budget; capacity is not per-order.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderOpportunityV1 {
    pub liquidity_id: u64,
    pub symbol: u32,
    pub side: i8,
    pub price_ticks: i64,
    pub lots: i64,
    pub role: OrderLiquidityRoleV1,
    pub maximum_age_ns: i64,
}

/// Explicit bounded IOC authority on a physical linear account position.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderMaintenanceCheckV1 {
    pub account: AccountId,
    pub symbol: u32,
    pub order_id: u64,
    pub task_id: u64,
    pub command_id: u64,
    pub maximum_lots: i64,
    pub limit_ticks: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BinanceTakeoverScopeV1 {
    pub account: AccountId,
    pub fund: AccountId,
    pub settlement: CurrencyId,
    pub capacity: i64,
    pub authority_sha256: String,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BinanceAdlCapacityV1 {
    pub account: AccountId,
    pub signed_lots: i64,
    pub maximum_lots: i64,
    pub pnl_count: i64,
    pub equity_count: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BinanceTakeoverMandateV1 {
    pub account: AccountId,
    pub instrument: InstrumentId,
    pub fund: AccountId,
    pub settlement: CurrencyId,
    pub remaining_lots: i64,
    pub ioc_terminal_at: i64,
    pub ioc_received_at: i64,
    pub mark: FinancialPriceV1,
    pub bankruptcy_price: ExactDecimalV1,
    pub maximum_fund_lots: i64,
    pub available_fund_count: i64,
    pub coverage_per_lot: i64,
    pub candidates: Vec<BinanceAdlCapacityV1>,
    pub authority_sha256: String,
}

/// Declared OKX portfolio liquidation phases in policy order.
#[derive(
    Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, serde::Serialize, serde::Deserialize,
)]
pub enum OkxLiquidationPhaseV1 {
    Ddh1,
    Ddh2,
    Basis,
}

impl OkxLiquidationPhaseV1 {
    pub fn stress_index(self) -> usize {
        match self {
            Self::Ddh1 => 6,  // MR9
            Self::Ddh2 => 0,  // MR1
            Self::Basis => 3, // MR4
        }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OkxLiquidationLegV1 {
    pub authority: OrderMaintenanceCheckV1,
    pub quote_event_id: u64,
    /// Source-declared future expiry for a basis leg. DDH may use a perpetual.
    pub expiry_at: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OkxLiquidationMandateV1 {
    pub phase: OkxLiquidationPhaseV1,
    pub unit_id: u64,
    pub legs: Vec<OkxLiquidationLegV1>,
}

/// One bounded search at the same native frontier as a fixed phase mandate.
/// Here each leg's maximum authorizes a quote candidate rather than an exact fill.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OkxLiquidationSearchV1 {
    pub mandate: OkxLiquidationMandateV1,
    pub size_step: i64,
}

pub const MAX_OKX_LIQUIDATION_CANDIDATES_V1: usize = 8;
pub const MAX_OKX_LIQUIDATION_TRIALS_V1: usize = 128;

pub const HEDGE_ORDER_SIDES_SETUP_EVENT_ID: u64 = (1 << 56) + (5 << 48);
pub const HEDGE_ORDER_SIDES_SETUP_END: u64 = HEDGE_ORDER_SIDES_SETUP_EVENT_ID + 64;

/// Immutable physical position identities, independent of the trade side.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct HedgeOrderSidesV1 {
    pub account: AccountId,
    pub symbol: u32,
    pub position_sides: std::collections::BTreeMap<u64, PositionSideV1>,
}

/// Events are dispatched by CarrySession's Q121-03 clock. Actor/phase mapping
/// is explicit at the owner, not inferred from callback order or host timing.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderActionV1 {
    ConfigureBarController(crate::orders::bar_controller_v1::BarControllerConfigV1),
    ConfigureBarControllerV2 {
        config: crate::orders::bar_controller_v1::BarControllerConfigV1,
        audit_budget: crate::orders::bar_controller_v1::BarControllerAuditBudgetV2,
    },
    BarControllerOpen(crate::orders::bar_controller_v1::BarOpenV1),
    BarControllerRange(crate::orders::bar_controller_v1::BarRangeV1),
    ConfigureBusinessResponses(super::OrderBusinessResponsePlanV1),
    BusinessResponse {
        response_event_id: u64,
    },
    ConfigurePackages(Vec<crate::orders::packages_v1::PackageSpecV1>),
    ConfigurePackageParentControls(Vec<crate::orders::packages_v1::PackageParentCommandV1>),
    ConfigurePackagesControlled {
        specs: Vec<crate::orders::packages_v1::PackageSpecV1>,
        commands: Vec<crate::orders::packages_v1::PackageParentCommandV1>,
    },
    PackageParentRequest(crate::orders::packages_v1::PackageParentCommandV1),
    PackageParentEffective {
        package_id: u64,
        command_id: u64,
        cancel: bool,
    },
    PackageParentFeedback {
        package_id: u64,
        command_id: u64,
    },
    PackageAtomicControlled {
        package_id: u64,
        quote_id: Option<u64>,
        units: i64,
        token: u64,
    },
    PackageAtomicControlledFeedback {
        package_id: u64,
        units: i64,
        success: bool,
        token: u64,
    },
    PackageWake {
        package_id: u64,
        locus: crate::orders::algorithms_v1::AlgorithmLocusV1,
    },
    PackageFinancial {
        package_id: u64,
        node_id: u64,
        action: Box<crate::account::carry::CarryActionV1>,
        fees: Vec<crate::account::native_currency::FinancialFeeV1>,
    },
    PackageFinancialFeedback {
        package_id: u64,
        node_id: u64,
    },
    PackageAtomic {
        package_id: u64,
        quote_id: Option<u64>,
        units: i64,
    },
    PackageAtomicFeedback {
        package_id: u64,
        units: i64,
        success: bool,
    },
    PackageQuote(crate::orders::packages_v1::PackageQuoteV1),
    PackageRiskUpdate(Box<crate::account::risk::RiskRequestV1>),
    PackageHedgeUpdate {
        package_id: u64,
        revision: u64,
        hedge: Box<crate::orders::packages_v1::PackageHedgeV1>,
    },
    PackageValuationFeedback {
        source_event_id: u64,
    },
    Configure {
        profile: OrderExecutionProfileV1,
        instruments: Vec<OrderInstrumentBindingV1>,
        risk: Option<Box<crate::account::risk::RiskRequestV1>>,
    },
    ConfigureRiskObservations(OrderRiskObservationSourceV1),
    ConfigureFees {
        scope: super::effective_rules::FeeVolumeScopeV1,
        opening_volume_count: i64,
        schedules: Vec<super::effective_rules::EffectiveFeeScheduleV1>,
    },
    Definition {
        definition: super::effective_rules::EffectiveOrderDefinitionV1,
        /// Tradable tick increment in immutable price-encoding counts.
        price_tick_multiple: i64,
    },
    ConfigureLiquidity(crate::orders::liquidity_v1::LiquiditySpecV1),
    ConfigureAlgorithms(Vec<crate::orders::algorithms_v1::AlgorithmSpecV1>),
    ConfigureCloseAll(Vec<crate::orders::close_all_v1::CloseAllSpecV1>),
    CloseAllWake {
        policy_id: u64,
    },
    AlgorithmWake {
        policy_id: u64,
        locus: crate::orders::algorithms_v1::AlgorithmLocusV1,
    },
    AlgorithmObservation {
        symbol: u32,
        source: crate::orders::algorithms_v1::TriggerSourceV1,
        price_ticks: i64,
    },
    AlgorithmObservationFeedback {
        source_event_id: u64,
    },
    Liquidity(crate::orders::liquidity_v1::LiquidityBookEventV1),
    LiquidityMatch {
        symbol: u32,
    },
    LiquidityPrint {
        source_event_id: u64,
    },
    LiquidityFeedback {
        source_event_id: u64,
    },
    Submit(OrderCommandV1),
    CommandArrival(OrderCommandV1),
    Opportunity(OrderOpportunityV1),
    Match {
        liquidity_id: u64,
    },
    Expire {
        order_id: u64,
    },
    Feedback {
        report_id: u64,
    },
    AccountFeedback {
        report_id: u64,
    },
    Decision {
        decision_id: u64,
    },
    ObservedReport {
        report: crate::orders::lifecycle_v1::ExecutionReportV1,
        admission: crate::orders::lifecycle_v1::ReportAdmissionV1,
        /// Incremental recorded executions/corrections bind their exact actual
        /// financial fact. Cumulative notices alone never invent a fill price.
        operation: Option<crate::account::native_currency::FinancialOperationV1>,
    },
    /// Appended variant preserves all existing serialized action indices.
    ConfigureRiskObservationsV2(Box<crate::account::native_currency::FinancialValuationFrameV1>),
    MaintenanceCheck(OrderMaintenanceCheckV1),
    ObservedCorrectionGroup(RecordedCorrectionGroupV1),
    ObservedCorrectionBatch(Vec<RecordedCorrectionGroupV1>),
    /// Driver-derived from the sealed predecessor. There is no user order input of this kind.
    ImportProductReceiptsV1(Vec<ImportedProductReceiptV1>),
    /// Mixed funding, transfer and product feedback from a sealed predecessor.
    ImportCashReceiptsV1(Vec<ImportedCashReceiptV1>),
    /// The historical order report context and all pending effects share one opening.
    ImportTerminalOrderReceiptsV1 {
        order_reports: TerminalOrderFeedbackV1,
        cash: Vec<ImportedCashReceiptV1>,
    },
    ImportWorkingOrdersV1 {
        handoff: Box<WorkingOrderHandoffV1>,
        cash: Vec<ImportedCashReceiptV1>,
    },
    ImportCorrectionHistoryV1(Box<crate::account::carry::ImportedCorrectionHandoffV1>),
    /// Appended so checkpoints of earlier receipt seeds retain their action indices.
    ImportAccountReceiptsV2 {
        cash: Vec<ImportedCashReceiptV1>,
        positions: std::collections::BTreeMap<
            u64,
            crate::account::native_currency::FinancialPositionEffectV1,
        >,
        terminal: Option<TerminalOrderFeedbackV1>,
        working: Option<Box<WorkingOrderHandoffV1>>,
    },
    ImportModeledWorkingOrdersV1 {
        handoff: Box<ModeledWorkingOrderHandoffV1>,
        cash: Vec<ImportedCashReceiptV1>,
    },
    // Append opt-in OMA actions after the recorded Q121 checkpoint actions.
    ConfigureSyntheticDepthStp {
        liquidity: crate::orders::liquidity_v1::LiquiditySpecV1,
        accounts: Vec<SyntheticStpAccountV1>,
    },
    ConfigureCampaignEntrySlots(super::CampaignEntrySlotsV1),
    ConfigurePackagesBudgeted {
        specs: Vec<crate::orders::packages_v1::PackageSpecV1>,
        budgets: Vec<crate::orders::packages_v1::PackageCashBudgetV1>,
    },
    /// Generated from a modeled bar before dispatching any of its matches.
    /// Appended to preserve the action indices of previous packets.
    BarLiquidityFeedback {
        source_event_id: u64,
        exposed_accounts: Vec<AccountId>,
    },
    /// The publication rule also covers declared modeled business reports.
    BarLiquidityFeedbackV2 {
        source_event_id: u64,
        exposed_accounts: Vec<AccountId>,
    },
    /// Retained in place of a dispatched modeled match after a terminal fault.
    /// This witness is owner-generated and must never be dispatched again.
    ModeledBarPathFailedV1 {
        symbol: u32,
    },
    /// Close-clock execution of one step in the declared suffix order.
    ModeledBarPathSuffixStepV1 {
        symbol: u32,
        step: ModeledBarPathSuffixStepV1,
        failed: bool,
    },
    ModeledBarProtectionAgendaV1 {
        symbol: u32,
        steps: Vec<(ModeledBarCursorV1, ModeledBarPathSuffixStepV1)>,
        failed: bool,
    },
    ModeledBarProtectionVisitV1 {
        symbol: u32,
        agenda: u64,
        next: u32,
        cursor: ModeledBarCursorV1,
        action: ModeledBarProtectionActionV1,
        failed: bool,
    },
    /// Declare a latch and its next-minute arrival without admitting the future quote.
    /// Append-only so older durable packet discriminants stay unchanged.
    ModeledBarMaintenanceDetectionV1 {
        check: OrderMaintenanceCheckV1,
        arrival_event_id: u64,
        arrival_at: i64,
    },
    ConfigureHedgeOrderSidesV1(HedgeOrderSidesV1),
    MaintenanceCheckBySide {
        authority: OrderMaintenanceCheckV1,
        position_side: PositionSideV1,
    },
    /// Exchange effective cancellation following a native breach decision.
    VenueMaintenanceCancelWorking {
        source_event: u64,
    },
    /// Authored, quote-bound decision and its generated exchange visit.
    OkxLiquidationCheckV1(OkxLiquidationMandateV1),
    OkxLiquidationExecutionV1 {
        source_event: u64,
    },
    BinanceTakeoverScopeV1(BinanceTakeoverScopeV1),
    BinanceTakeoverV1(Box<BinanceTakeoverMandateV1>),
    OkxLiquidationSearchV1(OkxLiquidationSearchV1),
    /// Appended to keep legacy durable checkpoint discriminants stable.
    BinanceTakeoverNativeIocV1 {
        mandate: Box<BinanceTakeoverMandateV1>,
        receipt_sha256: [u8; 32],
    },
}

#[derive(
    Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, serde::Serialize, serde::Deserialize,
)]
pub struct ModeledBarCursorV1 {
    pub segment: u8,
    pub distance_ticks: u64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum ModeledBarProtectionActionV1 {
    Plain(ModeledBarPathSuffixStepV1),
    Observe {
        price_ticks: i64,
    },
    Command(OrderCommandV1),
    Continue,
    ChildTouch {
        order_id: u64,
        price_ticks: i64,
        birth: Option<u64>,
    },
    MaintenanceOrder {
        source_event: u64,
        command: OrderCommandV1,
    },
    MaintenanceMatch {
        source_event: u64,
        order_id: u64,
    },
    /// Owner-generated latch for a delayed maintenance check. Append-only
    /// so older durable packet discriminants stay unchanged.
    MaintenanceDetection {
        source_event: u64,
        breached: bool,
    },
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum ModeledBarPathSuffixStepV1 {
    Admit {
        arrival_event: u64,
    },
    Touch {
        order_id: u64,
        arrival_event: Option<u64>,
        segment: u8,
        distance_ticks: u64,
        price_ticks: i64,
    },
    RevisionTouch {
        order_id: u64,
        revision_id: u64,
        arrival_event: Option<u64>,
        segment: u8,
        distance_ticks: u64,
        price_ticks: i64,
    },
    RiskObservation {
        source_event: u64,
    },
    Maintenance {
        source_event: u64,
    },
    Funding {
        source_event: u64,
    },
}

pub const IMPORTED_RECEIPT_SETUP_ID: u64 = (1 << 56) + (1 << 48);

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct TerminalOrderFeedbackV1 {
    pub observed_at: i64,
    pub rows: Vec<TerminalOrderFeedbackRowV1>,
    pub known_report_ids: Vec<u64>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct TerminalOrderFeedbackRowV1 {
    pub predecessor_event: u64,
    pub report: OrderReportV1,
    pub effects: crate::account::native_currency::FinancialEffectsV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct WorkingOrderHandoffV1 {
    pub feedback: TerminalOrderFeedbackV1,
    pub(crate) orders: Vec<super::NativeOrderV1>,
    pub(crate) commands: Vec<super::SubmittedCommandV1>,
    pub(crate) scheduled: Vec<crate::account::carry::CarryEventV1>,
    pub(crate) reservations: Vec<crate::account::native_currency::FinancialReservationV1>,
    pub(crate) next_priority: u64,
    pub(crate) next_operation: u64,
    pub(crate) ordinal_offset: u64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ModeledWorkingOrderHandoffV1 {
    pub book: WorkingOrderHandoffV1,
    pub(crate) opportunities: std::collections::BTreeMap<(u32, i8), super::OpportunityStateV1>,
    pub(crate) used_liquidity_ids: std::collections::BTreeSet<u64>,
    pub(crate) used_external_event_ids: std::collections::BTreeSet<u64>,
    pub(crate) used_external_source_slots: std::collections::BTreeSet<(u64, u64)>,
    pub(crate) business_plan: Option<super::OrderBusinessResponsePlanV1>,
    pub(crate) business_pending: std::collections::BTreeSet<u64>,
    pub(crate) business_resolved: std::collections::BTreeSet<u64>,
    pub(crate) business_events: Vec<crate::account::carry::CarryEventV1>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum ImportedCashReceiptKindV1 {
    Product,
    Funding,
    Transfer,
    Position,
    PositionCorrection,
    PositionClaimCorrection,
    ProductExpiry,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedCashReceiptV1 {
    pub predecessor_event: u64,
    pub original_event: u64,
    pub source_event: u64,
    pub kind: ImportedCashReceiptKindV1,
    pub account: Option<AccountId>,
    pub affected: Vec<AccountId>,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub operation_ids: Vec<u64>,
    pub effects: Vec<crate::account::native_currency::FinancialBalanceEffectV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedProductReceiptV1 {
    pub predecessor_event: u64,
    pub original_event: u64,
    pub source_event: u64,
    pub account: AccountId,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub operation_ids: Vec<u64>,
    pub effects: Vec<crate::account::native_currency::FinancialBalanceEffectV1>,
}

pub const LIQUIDITY_SETUP_EVENT_ID: u64 = (1 << 56) + (1 << 54);

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum SyntheticStpModeV1 {
    CancelTaker,
    CancelMaker,
    CancelBoth,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct SyntheticStpAccountV1 {
    pub account: quantbt_domain::ids::AccountId,
    pub group: u64,
    pub mode: SyntheticStpModeV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RecordedCorrectionGroupV1 {
    pub frontier: crate::orders::lifecycle_v1::CumulativeCorrectionFrontierV1,
    pub members: Vec<RecordedCorrectionMemberV1>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct RecordedCorrectionMemberV1 {
    pub report: crate::orders::lifecycle_v1::ExecutionReportV1,
    pub previous: crate::orders::lifecycle_v1::ReportIdV1,
    pub operation: crate::account::native_currency::FinancialOperationV1,
}

impl OrderActionV1 {
    pub fn maintenance_authority(&self) -> Option<&OrderMaintenanceCheckV1> {
        match self {
            Self::MaintenanceCheck(check)
            | Self::MaintenanceCheckBySide {
                authority: check, ..
            }
            | Self::ModeledBarMaintenanceDetectionV1 { check, .. } => Some(check),
            _ => None,
        }
    }

    pub fn package_atomic_parts(&self) -> Option<(u64, Option<u64>, i64)> {
        match self {
            Self::PackageAtomic {
                package_id,
                quote_id,
                units,
            }
            | Self::PackageAtomicControlled {
                package_id,
                quote_id,
                units,
                ..
            } => Some((*package_id, *quote_id, *units)),
            _ => None,
        }
    }

    pub fn actor_phase(
        &self,
    ) -> (
        crate::session::causal_clock::ActorV1,
        crate::session::causal_clock::ClockPhaseV1,
    ) {
        use crate::session::causal_clock::{ActorV1 as Actor, ClockPhaseV1 as Phase};
        match self {
            Self::Configure { .. }
            | Self::ImportProductReceiptsV1(_)
            | Self::ImportCashReceiptsV1(_)
            | Self::ImportTerminalOrderReceiptsV1 { .. }
            | Self::ImportWorkingOrdersV1 { .. }
            | Self::ImportModeledWorkingOrdersV1 { .. }
            | Self::ImportCorrectionHistoryV1(_)
            | Self::ImportAccountReceiptsV2 { .. }
            | Self::ConfigureBarController(_)
            | Self::ConfigureBarControllerV2 { .. }
            | Self::BarControllerOpen(_)
            | Self::BarControllerRange(_)
            | Self::ConfigureBusinessResponses(_)
            | Self::ConfigureRiskObservations(_)
            | Self::ConfigureRiskObservationsV2(_)
            | Self::BinanceTakeoverScopeV1(_)
            | Self::ConfigureFees { .. }
            | Self::Definition { .. }
            | Self::ConfigureLiquidity(_)
            | Self::ConfigureSyntheticDepthStp { .. }
            | Self::ConfigureCampaignEntrySlots(_)
            | Self::ConfigureHedgeOrderSidesV1(_)
            | Self::ConfigureAlgorithms(_)
            | Self::ConfigureCloseAll(_)
            | Self::ConfigurePackages(_)
            | Self::ConfigurePackageParentControls(_)
            | Self::ConfigurePackagesControlled { .. }
            | Self::ConfigurePackagesBudgeted { .. }
            | Self::PackageQuote(_)
            | Self::PackageRiskUpdate(_)
            | Self::PackageHedgeUpdate { .. }
            | Self::AlgorithmObservation { .. }
            | Self::Liquidity(_)
            | Self::Opportunity(_) => (Actor::Exchange, Phase::Observation),
            Self::Submit(_) | Self::Decision { .. } | Self::PackageParentRequest(_) => {
                (Actor::Client, Phase::Decision)
            }
            Self::CloseAllWake { .. }
            | Self::MaintenanceCheck(_)
            | Self::OkxLiquidationCheckV1(_)
            | Self::OkxLiquidationSearchV1(_)
            | Self::MaintenanceCheckBySide { .. }
            | Self::ModeledBarMaintenanceDetectionV1 { .. } => (Actor::Native, Phase::Decision),
            Self::AlgorithmWake { locus, .. } | Self::PackageWake { locus, .. } => (
                match locus {
                    crate::orders::algorithms_v1::AlgorithmLocusV1::Client => Actor::Client,
                    crate::orders::algorithms_v1::AlgorithmLocusV1::Native => Actor::Native,
                },
                Phase::Decision,
            ),
            Self::Feedback { .. }
            | Self::AccountFeedback { .. }
            | Self::LiquidityFeedback { .. }
            | Self::BarLiquidityFeedback { .. }
            | Self::BarLiquidityFeedbackV2 { .. } => (Actor::Client, Phase::Feedback),
            Self::AlgorithmObservationFeedback { .. } => (Actor::Client, Phase::Feedback),
            Self::PackageFinancialFeedback { .. }
            | Self::PackageValuationFeedback { .. }
            | Self::PackageAtomicFeedback { .. } => (Actor::Client, Phase::Feedback),
            Self::PackageParentFeedback { .. } | Self::PackageAtomicControlledFeedback { .. } => {
                (Actor::Client, Phase::Feedback)
            }
            Self::PackageParentEffective { cancel: true, .. } => {
                (Actor::Exchange, Phase::CancelEffective)
            }
            Self::PackageParentEffective { cancel: false, .. } => {
                (Actor::Exchange, Phase::CommandArrival)
            }
            Self::PackageFinancial { .. }
            | Self::PackageAtomic { .. }
            | Self::PackageAtomicControlled { .. } => (Actor::Exchange, Phase::Execution),
            Self::CommandArrival(OrderCommandV1 {
                kind: OrderCommandKindV1::Cancel { .. },
                ..
            })
            | Self::VenueMaintenanceCancelWorking { .. } => {
                (Actor::Exchange, Phase::CancelEffective)
            }
            Self::CommandArrival(_) => (Actor::Exchange, Phase::CommandArrival),
            Self::Match { .. }
            | Self::LiquidityMatch { .. }
            | Self::ModeledBarPathFailedV1 { .. }
            | Self::ModeledBarPathSuffixStepV1 { .. }
            | Self::ModeledBarProtectionAgendaV1 { .. }
            | Self::ModeledBarProtectionVisitV1 { .. }
            | Self::LiquidityPrint { .. }
            | Self::ObservedReport { .. }
            | Self::ObservedCorrectionGroup(_)
            | Self::ObservedCorrectionBatch(_)
            | Self::BusinessResponse { .. }
            | Self::BinanceTakeoverV1(_)
            | Self::BinanceTakeoverNativeIocV1 { .. }
            | Self::OkxLiquidationExecutionV1 { .. } => (Actor::Exchange, Phase::Execution),
            Self::Expire { .. } => (Actor::Exchange, Phase::ExpiryBoundary),
        }
    }
}

pub(crate) const RECORDED_CORRECTION_GROUP_REASON: &str = "AUTHORIZED_EXECUTION_CORRECTION_GROUP";

/// Opt-in schema 1; prices come only from the existing committed carry frame.
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderRiskObservationSourceV1 {
    CommittedCarryPricesV1,
    /// Explicit modeled depth/package/algorithm and due-currency composition.
    /// Appended after V1 so existing checkpoint enum discriminants stay stable.
    CommittedCarryPricesV2,
    /// Ordinary recorded executions and committed gross margin reporting.
    RecordedCommittedCarryPricesV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum OrderReportKindV1 {
    Submitted,
    Accepted,
    Rejected,
    Filled,
    Corrected,
    Reconciled,
    CancelPending,
    Canceled,
    AmendPending,
    Amended,
    Expired,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OrderReportV1 {
    pub report_id: u64,
    pub order_id: u64,
    pub task_id: Option<u64>,
    pub command_id: u64,
    pub revision_id: u64,
    pub kind: OrderReportKindV1,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub symbol: Option<u32>,
    pub account: Option<AccountId>,
    pub side: Option<i8>,
    pub accepted_count: i64,
    pub filled_count: i64,
    pub working_count: i64,
    pub terminal_unfilled_count: i64,
    /// Immutable cumulative actual lots, retained for audit, not client getters.
    pub actual_fill_lots: i64,
    /// Publisher-assigned actual lot delta for this report (side is separate).
    pub fill_delta_lots: i64,
    /// Publisher-assigned last fill-detail report included in these counters.
    pub execution_detail_watermark: Option<u64>,
    pub fill_price_ticks: Option<i64>,
    pub liquidity_role: Option<OrderLiquidityRoleV1>,
    pub fees: Vec<(CurrencyId, i64)>,
    #[serde(with = "crate::checkpoint_codec::labels::optional")]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct OrderReportQuantitiesV1 {
    pub accepted_count: i64,
    pub filled_count: i64,
    pub working_count: i64,
    pub terminal_unfilled_count: i64,
    pub actual_fill_lots: i64,
}

/// Received execution knowledge, not current exchange inventory. Audit absolute
/// counters are deliberately absent when an earlier execution detail is missing.
#[derive(Clone, Debug, PartialEq)]
pub struct ReceivedOrderReportV1 {
    pub report_id: u64,
    pub order_id: u64,
    pub task_id: Option<u64>,
    pub command_id: u64,
    pub revision_id: u64,
    pub kind: OrderReportKindV1,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub symbol: Option<u32>,
    pub account: Option<AccountId>,
    pub side: Option<i8>,
    pub known_quantities: Option<OrderReportQuantitiesV1>,
    pub fill_delta_lots: i64,
    pub execution_detail_watermark: Option<u64>,
    pub fill_price_ticks: Option<i64>,
    pub liquidity_role: Option<OrderLiquidityRoleV1>,
    pub fees: Vec<(CurrencyId, i64)>,
    pub reason: Option<&'static str>,
}

/// An owned snapshot of received facts. No exchange-state getter, valuation,
/// margin calculation or future market arrays are embedded in this context.
#[derive(Clone, Debug, PartialEq)]
pub struct OrderDecisionViewV1 {
    pub decision_id: u64,
    pub event_id: u64,
    pub received_at: i64,
    pub known_balances: Vec<(AccountId, CurrencyId, [i128; 7])>,
    pub known_positions: Vec<(AccountId, InstrumentId, i128)>,
    pub delivered_financial_reports: usize,
    pub received_reports: Vec<ReceivedOrderReportV1>,
    pub received_account_reports: Vec<ReceivedAccountReportV1>,
    /// Source-only received depth; consumption overlay is never client-known.
    pub known_liquidity: Vec<crate::orders::liquidity_v1::LiquidityLevelViewV1>,
}

/// A delivered native journal fact. Operation IDs identify the existing
/// financial postings; this does not create an order or another cash book.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ReceivedAccountReportV1 {
    pub report_id: u64,
    pub source_event_id: u64,
    pub operation_ids: Vec<u64>,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
}
