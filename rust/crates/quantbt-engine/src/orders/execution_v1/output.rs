//! Cold, typed observations of the existing order/account owners.
use super::*;
use crate::{account::native_currency::*, orders::lifecycle_v1::*};

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderCommandObservationV1 {
    pub command: OrderCommandV1,
    pub requested_at: i64,
    #[serde(with="crate::checkpoint_codec::labels::optional") ]
    pub early_rejection: Option<crate::checkpoint_codec::labels::Label>,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderFinalObservationV1 {
    pub current_request: OrderPlaceV1,
    pub lifecycle: LifecycleV1,
    pub pending_action: Option<PendingActionV1>,
    pub quantities: QuantityStateV1,
    pub actual_fill_lots: i64,
    pub reservation_id: Option<u64>,
    pub reserved_resources: Vec<ResourceAmountV1>,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderExecutionOutputV1 {
    pub business_responses: Option<Vec<(OrderBusinessResponseV1, bool, bool)>>,
    pub report_frontiers: Option<Vec<OrderReportFrontierV1>>,
    pub schema_version: u32,
    pub profile: OrderExecutionProfileV1,
    pub instruments: Vec<OrderInstrumentBindingV1>,
    pub definition_history: Vec<(super::effective_rules::EffectiveOrderDefinitionV1, i64)>,
    pub report_definitions: Option<Vec<(u64, u64)>>,
    pub fee_volumes: Vec<(
        quantbt_domain::ids::AccountId,
        quantbt_domain::ids::CurrencyId,
        i64,
    )>,
    pub commands: Vec<OrderCommandObservationV1>,
    pub orders: Vec<OrderFinalObservationV1>,
    pub report_count: usize,
    pub original_fill_count: usize,
    pub correction_count: usize,
    pub rejected_count: usize,
    pub reports: Option<Vec<OrderReportV1>>,
    pub account_report_count: usize,
    pub delivered_account_report_count: usize,
    pub account_reports: Option<Vec<(ReceivedAccountReportV1, bool)>>,
    pub callback_failed: bool,
    pub liquidity: Option<LiquidityExecutionOutputV1>,
    pub algorithms: Vec<super::algorithm_output::AlgorithmExecutionOutputV1>,
    pub close_all: Vec<crate::orders::close_all_v1::CloseAllOutputV1>,
    pub packages: Vec<super::package_output::PackageExecutionOutputV1>,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct LiquidityExecutionOutputV1 {
    pub spec: crate::orders::liquidity_v1::LiquiditySpecV1,
    pub counters: crate::orders::liquidity_v1::LiquidityCountersV1,
    pub queue_counters: crate::orders::liquidity_v1::QueueCountersV1,
    pub levels: Option<Vec<crate::orders::liquidity_v1::LiquidityLevelViewV1>>,
    pub queue: Option<Vec<crate::orders::liquidity_v1::QueueOrderViewV1>>,
}

impl OrderExecutionStateV1 {
    pub fn output(
        &self,
        account: &FinancialAccountV1,
        retention: FinancialRetentionV1,
        as_of: i64,
    ) -> FinancialResult<OrderExecutionOutputV1> {
        self.output_with_receipt_source(account, retention, as_of, None)
    }

    pub(crate) fn output_with_receipt_source(
        &self,
        account: &FinancialAccountV1,
        retention: FinancialRetentionV1,
        as_of: i64,
        imported_source: Option<u64>,
    ) -> FinancialResult<OrderExecutionOutputV1> {
        if account.owner != self.owner {
            return Err(FinancialErrorV1::StalePreview);
        }
        let orders = self
            .orders
            .iter()
            .map(|(_, order)| OrderFinalObservationV1 {
                current_request: order.place.clone(),
                lifecycle: order.lifecycle.lifecycle(),
                pending_action: order.lifecycle.pending_action(),
                quantities: order.lifecycle.quantities(),
                actual_fill_lots: order.actual_fill_lots,
                reservation_id: order.reservation_id,
                reserved_resources: order
                    .reservation_id
                    .and_then(|id| account.state().reservations.get(&id))
                    .map_or_else(Vec::new, |row| row.remaining.clone()),
            })
            .collect();
        // Adopted reports belong to the original journal. They travel through
        // client feedback and the causal receipt roster, never local activity.
        let local = |row: &&PendingOrderReportV1| Some(row.cause) != imported_source;
        let reports = || self.reports.values().filter(local);
        let report_count = reports().count();
        let count = |kind| {
            reports().filter(|row| row.report.kind == kind).count()
        };
        Ok(OrderExecutionOutputV1 {
            business_responses: self.business_plan.as_ref().map(|plan| {
                plan.responses
                    .iter()
                    .map(|row| {
                        (
                            row.clone(),
                            self.business_pending.contains(&row.command_id),
                            self.business_resolved.contains(&row.command_id),
                        )
                    })
                    .collect()
            }),
            report_frontiers: self
                .business_plan
                .as_ref()
                .filter(|plan| plan.capture_frontiers)
                .map(|_| self.frontiers.clone()),
            schema_version: ORDER_EXECUTION_SCHEMA_V1,
            profile: self.profile.clone(),
            instruments: self.bindings.values().cloned().collect(),
            definition_history: self.definition_history.clone(),
            report_definitions: (retention == FinancialRetentionV1::Audit).then(|| {
                self.report_definitions
                    .iter()
                    .filter(|&(&report, _)| self.reports.get(&report).is_none_or(|row| local(&row)))
                    .map(|(&report, &definition)| (report, definition))
                    .collect()
            }),
            fee_volumes: self
                .fee_rules
                .iter()
                .map(|(&(a, c), (_, volume))| (a, c, volume.count()))
                .collect(),
            commands: self
                .commands
                .values()
                .map(|row| OrderCommandObservationV1 {
                    command: row.command.clone(),
                    requested_at: row.requested_at,
                    early_rejection: row.early_rejection,
                })
                .collect(),
            orders,
            report_count,
            original_fill_count: count(OrderReportKindV1::Filled),
            correction_count: count(OrderReportKindV1::Corrected),
            rejected_count: count(OrderReportKindV1::Rejected),
            reports: (retention == FinancialRetentionV1::Audit).then(|| {
                reports().map(|row| row.report.clone()).collect()
            }),
            account_report_count: self.account_reports.len(),
            delivered_account_report_count: self.received_account_report_ids.len(),
            account_reports: (retention == FinancialRetentionV1::Audit).then(|| {
                self.account_reports
                    .values()
                    .map(|row| (row.report.clone(), row.delivered))
                    .collect()
            }),
            callback_failed: self.callback_failed,
            algorithms: self.algorithm_output(retention, as_of)?,
            close_all: self
                .close_all
                .values()
                .map(|state| state.output().clone())
                .collect(),
            packages: self.package_output(account, retention, as_of)?,
            liquidity: self
                .liquidity
                .as_ref()
                .map(|book| {
                    Ok::<_, FinancialErrorV1>(LiquidityExecutionOutputV1 {
                        spec: book.spec().clone(),
                        counters: book.counters(),
                        queue_counters: self.liquidity_queue.counters(),
                        levels: (retention == FinancialRetentionV1::Audit)
                            .then(|| book.snapshots_at(as_of)),
                        queue: if retention == FinancialRetentionV1::Audit {
                            Some(self.liquidity_queue.orders()?)
                        } else {
                            None
                        },
                    })
                })
                .transpose()?,
        })
    }
}
