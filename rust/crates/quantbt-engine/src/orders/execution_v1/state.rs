//! Scenario-local order metadata over the existing arena/index substrate.
//! Monetary balances/positions are owned exclusively by FinancialAccountV1.

use super::*;
use crate::{
    account::native_currency::{
        FinancialAccountV1, FinancialEffectsV1, FinancialErrorV1, FinancialResult,
        FinancialValuationFrameV1,
    },
    orders::{
        ExternalOrderAliases, LifecycleIndexes, OrderArena, budget_v1::OrderQuoteBudgetV1,
        lifecycle_v1::SingleOrderV1, received_v1::ReceivedProjectionV1,
    },
};
use std::collections::BTreeMap;

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub(crate) struct NativeOrderV1 {
    pub place: OrderPlaceV1,
    pub lifecycle: SingleOrderV1,
    pub quote_budget: Option<OrderQuoteBudgetV1>,
    pub actual_fill_lots: i64,
    pub reservation_id: Option<u64>,
    pub sequence: u64,
    pub reserve_price_ticks: i64,
    pub last_command_id: u64,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub(crate) struct OpportunityStateV1 {
    pub opportunity: OrderOpportunityV1,
    pub available_at: i64,
    pub remaining_lots: i64,
}

impl OpportunityStateV1 {
    pub(crate) fn is_fresh_at(&self, at: i64) -> bool {
        at >= self.available_at
            && i128::from(at) - i128::from(self.available_at)
                <= i128::from(self.opportunity.maximum_age_ns)
    }
}

#[derive(Clone)]
#[derive(serde::Serialize, serde::Deserialize)]
pub(crate) struct PendingOrderReportV1 {
    pub report: OrderReportV1,
    pub effects: FinancialEffectsV1,
    pub cause: u64,
    pub feedback_event_id: u64,
    pub delivered: bool,
}

#[derive(Clone)]
#[derive(serde::Serialize, serde::Deserialize)]
pub(crate) struct PendingAccountReportV1 {
    pub report: ReceivedAccountReportV1,
    pub effects: FinancialEffectsV1,
    pub feedback_event_id: u64,
    pub delivered: bool,
}

/// There is no simultaneous FullSession order arena in this financial variant.
/// Terminal records remain bounded here for late reports/corrections until the
/// run ends; only active indexes participate in matching, never history scans.
#[derive(Clone)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderExecutionStateV1 {
    pub(crate) owner: u64,
    pub(crate) generation: u64,
    pub(crate) profile: OrderExecutionProfileV1,
    pub(crate) bindings: BTreeMap<u32, OrderInstrumentBindingV1>,
    pub(crate) definitions: BTreeMap<u32, super::effective_rules::EffectiveOrderDefinitionV1>,
    pub(crate) price_tick_multiples: BTreeMap<u32, i64>,
    pub(crate) definition_history: Vec<(super::effective_rules::EffectiveOrderDefinitionV1, i64)>,
    pub(crate) report_definitions: BTreeMap<u64, u64>,
    pub(crate) fee_rules: BTreeMap<
        (
            quantbt_domain::ids::AccountId,
            quantbt_domain::ids::CurrencyId,
        ),
        (
            super::effective_rules::EffectiveFeeRulesV1,
            super::effective_rules::CommittedFeeVolumeV1,
        ),
    >,
    pub(crate) orders: OrderArena<NativeOrderV1>,
    pub(crate) aliases: ExternalOrderAliases,
    pub(crate) indexes: LifecycleIndexes,
    pub(crate) commands: BTreeMap<u64, super::submission::SubmittedCommandV1>,
    pub(crate) business_plan: Option<OrderBusinessResponsePlanV1>,
    pub(crate) business_pending: std::collections::BTreeSet<u64>,
    pub(crate) business_resolved: std::collections::BTreeSet<u64>,
    pub(crate) frontiers: Vec<super::OrderReportFrontierV1>,
    pub(crate) current_liquidity: BTreeMap<(u32, i8), OpportunityStateV1>,
    pub(crate) liquidity: Option<crate::orders::liquidity_v1::LiquidityStateV1>,
    pub(crate) received_liquidity: Option<crate::orders::liquidity_v1::LiquidityStateV1>,
    pub(crate) liquidity_queue: crate::orders::liquidity_v1::QueueStateV1,
    pub(crate) liquidity_arrivals: std::collections::BTreeSet<u64>,
    pub(crate) liquidity_arrived_at: BTreeMap<u64, i64>,
    pub(crate) liquidity_prints: BTreeMap<u64, crate::orders::liquidity_v1::QualifiedQueueTradeV1>,
    pub(crate) algorithms: BTreeMap<u64, crate::orders::algorithms_v1::AlgorithmStateV1>,
    pub(crate) algorithm_timers: std::collections::BTreeSet<(u64, i64)>,
    pub(crate) close_all: BTreeMap<u64, crate::orders::close_all_v1::CloseAllStateV1>,
    pub(crate) packages: BTreeMap<u64, crate::orders::packages_v1::PackageStateV1>,
    pub(crate) package_timers: std::collections::BTreeSet<(u64, i64)>,
    pub(crate) package_quotes: BTreeMap<u64, crate::orders::packages_v1::PackageQuoteStateV1>,
    pub(crate) package_client_frame: Option<FinancialValuationFrameV1>,
    pub(crate) package_client_risk: Option<Box<crate::account::risk::RiskRequestV1>>,
    pub(crate) package_risk_revision: u64,
    pub(crate) package_client_risk_revision: u64,
    pub(crate) package_risk_revisions: BTreeMap<u64, u64>,
    pub(crate) package_frames: BTreeMap<u64, crate::orders::packages_v1::PackageFrameDeltaV1>,
    pub(crate) package_client_display_frame: Option<FinancialValuationFrameV1>,
    pub(crate) package_client_recalls:
        std::collections::BTreeSet<crate::account::native_currency::BalanceKeyV1>,
    pub(crate) received_opening: crate::account::native_currency::FinancialStateV1,
    pub(crate) package_atomic_preview: bool,
    pub(crate) reports: BTreeMap<u64, PendingOrderReportV1>,
    pub(crate) report_ids_by_order: BTreeMap<u64, Vec<u64>>,
    pub(crate) received_report_ids: Vec<u64>,
    pub(crate) account_reports: BTreeMap<u64, PendingAccountReportV1>,
    pub(crate) received_account_report_ids: Vec<u64>,
    pub(crate) next_account_report: u64,
    pub(crate) execution_operations: BTreeMap<(u64, u64), Option<(u64, u64)>>,
    pub(crate) received: ReceivedProjectionV1,
    pub(crate) next_priority: u64,
    pub(crate) next_report: u64,
    pub(crate) next_operation: u64,
    pub(crate) next_event: u64,
    pub(crate) last_decision: Option<(u64, i64)>,
    pub(crate) last_decision_event: Option<u64>,
    pub(crate) paused_for_callback: bool,
    pub(crate) callback_failed: bool,
    pub(crate) risk: Option<Box<crate::account::risk::RiskRequestV1>>,
    pub(crate) risk_observations: Option<OrderRiskObservationSourceV1>,
}

impl OrderExecutionStateV1 {
    pub fn new(
        profile: OrderExecutionProfileV1,
        bindings: Vec<OrderInstrumentBindingV1>,
        risk: Option<Box<crate::account::risk::RiskRequestV1>>,
        account: &FinancialAccountV1,
        as_of: i64,
    ) -> FinancialResult<Self> {
        if profile.maximum_orders == 0
            || profile.maximum_orders > 4096
            || profile.maximum_reports_per_order == 0
            || profile.maximum_reports_per_order > 4096
            || profile.maximum_commands_per_callback == 0
            || profile.maximum_commands_per_callback > 256
            || profile
                .maximum_orders
                .checked_mul(profile.maximum_reports_per_order)
                .is_none_or(|v| v > 1_000_000)
            || [
                profile.submit_latency_ns,
                profile.cancel_latency_ns,
                profile.amend_latency_ns,
                profile.feedback_latency_ns,
            ]
            .iter()
            .any(|value| *value < 0)
            || bindings.is_empty()
            || bindings.len() > 256
            || account.operation_count() != 0
        {
            return Err(FinancialErrorV1::InvalidInput(
                "order profile/initialization bounds",
            ));
        }
        let mut instruments = BTreeMap::new();
        for binding in bindings {
            super::financial::validate_binding(&binding, &account.plan)?;
            if binding.symbol >= 256 || instruments.insert(binding.symbol, binding).is_some() {
                return Err(FinancialErrorV1::InvalidInput("order symbol binding"));
            }
        }
        let maximum_reports = profile.maximum_orders * profile.maximum_reports_per_order;
        Ok(Self {
            owner: account.owner,
            generation: 0,
            orders: OrderArena::new(profile.maximum_orders, profile.maximum_orders as u64),
            aliases: ExternalOrderAliases::default(),
            indexes: LifecycleIndexes::with_symbols(256),
            received: ReceivedProjectionV1::new(account.state(), as_of, maximum_reports)?,
            profile,
            liquidity: None,
            received_liquidity: None,
            liquidity_queue: crate::orders::liquidity_v1::QueueStateV1::new(),
            liquidity_arrivals: Default::default(),
            liquidity_arrived_at: Default::default(),
            liquidity_prints: Default::default(),
            algorithms: Default::default(),
            algorithm_timers: Default::default(),
            close_all: Default::default(),
            packages: Default::default(),
            package_timers: Default::default(),
            package_quotes: Default::default(),
            package_client_frame: None,
            risk_observations: None,
            package_atomic_preview: false,
            package_client_risk: None,
            package_risk_revision: 0,
            package_client_risk_revision: 0,
            package_risk_revisions: Default::default(),
            package_frames: Default::default(),
            package_client_display_frame: None,
            package_client_recalls: Default::default(),
            received_opening: account.state().clone(),
            definition_history: instruments
                .iter()
                .map(|(&symbol, binding)| {
                    (
                        super::effective_rules::EffectiveOrderDefinitionV1 {
                            stamp: super::effective_rules::EffectiveRuleStampV1 {
                                revision: binding.definition_revision,
                                effective_at: as_of,
                                available_at: as_of,
                            },
                            display_alias: format!("symbol:{symbol}"),
                            binding: binding.clone(),
                        },
                        1,
                    )
                })
                .collect(),
            report_definitions: BTreeMap::new(),
            definitions: instruments
                .iter()
                .map(|(&symbol, binding)| {
                    (
                        symbol,
                        super::effective_rules::EffectiveOrderDefinitionV1 {
                            stamp: super::effective_rules::EffectiveRuleStampV1 {
                                revision: binding.definition_revision,
                                effective_at: as_of,
                                available_at: as_of,
                            },
                            display_alias: format!("symbol:{symbol}"),
                            binding: binding.clone(),
                        },
                    )
                })
                .collect(),
            price_tick_multiples: instruments.keys().map(|symbol| (*symbol, 1)).collect(),
            bindings: instruments,
            fee_rules: BTreeMap::new(),
            commands: BTreeMap::new(),
            business_plan: None,
            business_pending: Default::default(),
            business_resolved: Default::default(),
            frontiers: Vec::new(),
            current_liquidity: BTreeMap::new(),
            reports: BTreeMap::new(),
            report_ids_by_order: BTreeMap::new(),
            received_report_ids: Vec::new(),
            account_reports: BTreeMap::new(),
            received_account_report_ids: Vec::new(),
            next_account_report: 1 << 63,
            execution_operations: BTreeMap::new(),
            next_priority: 0,
            next_report: 1,
            // Distinct from user operations (<2^58) and carry postings (>=2^62).
            next_operation: 1 << 61,
            // Generated event namespace remains below the carry ingress bound.
            next_event: 1 << 57,
            last_decision: None,
            last_decision_event: None,
            paused_for_callback: false,
            callback_failed: false,
            risk,
        })
    }

    pub fn profile(&self) -> &OrderExecutionProfileV1 {
        &self.profile
    }
    pub fn received(&self) -> &ReceivedProjectionV1 {
        &self.received
    }
    pub fn next_report_id(&self) -> u64 {
        self.next_report
    }
    pub fn callback_failed(&self) -> bool {
        self.callback_failed
    }
    pub fn order_count(&self) -> usize {
        self.orders.len()
    }
}
