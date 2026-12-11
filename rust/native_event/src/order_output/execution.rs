use super::{
    codes, commands::CommandColumns, instruments::InstrumentColumns, orders::OrderColumns,
    reports::ReportColumns,
};
use pyo3::prelude::*;
use quantbt_engine::orders::execution_v1::OrderExecutionOutputV1;

/// Final exchange-side observations, not a client decision or financial ledger.
/// Flat readonly buffer layouts are declared by array_schema and enum_schema.
/// Report arrays and report_reasons are None when native retention omitted detail.
/// Quantities have declared demand units; actual_fill_lots is gross lot count.
/// A current request exists even for a rejected submission; it is not acceptance.
#[pyclass(frozen, module = "_quantbt_native")]
pub struct OrderExecutionOutputCore {
    pub(super) close_all: Vec<quantbt_engine::orders::close_all_v1::CloseAllOutputV1>,
    #[pyo3(get)]
    pub business_responses: Option<Vec<super::frontiers::BusinessRow>>,
    #[pyo3(get)]
    pub report_frontiers: Option<Vec<super::frontiers::OrderReportFrontierCore>>,
    #[pyo3(get)]
    pub packages: Option<super::packages::PackageExecutionCore>,
    #[pyo3(get)]
    pub algorithms: Option<super::algorithms::AlgorithmExecutionCore>,
    #[pyo3(get)]
    pub liquidity: Option<super::liquidity::LiquidityExecutionCore>,
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub profile_revision: u64,
    #[pyo3(get)]
    pub report_mode_code: u8,
    #[pyo3(get)]
    pub report_mode: &'static str,
    #[pyo3(get)]
    pub maximum_orders: usize,
    #[pyo3(get)]
    pub maximum_reports_per_order: usize,
    #[pyo3(get)]
    pub maximum_commands_per_callback: usize,
    #[pyo3(get)]
    pub submit_latency_ns: i64,
    #[pyo3(get)]
    pub cancel_latency_ns: i64,
    #[pyo3(get)]
    pub amend_latency_ns: i64,
    #[pyo3(get)]
    pub feedback_latency_ns: i64,
    #[pyo3(get)]
    pub command_count: usize,
    #[pyo3(get)]
    pub order_count: usize,
    #[pyo3(get)]
    pub instrument_count: usize,
    #[pyo3(get)]
    pub report_count: usize,
    #[pyo3(get)]
    pub original_fill_count: usize,
    #[pyo3(get)]
    pub correction_count: usize,
    #[pyo3(get)]
    pub rejected_count: usize,
    #[pyo3(get)]
    pub callback_failed: bool,
    #[pyo3(get)]
    pub reports_available: bool,
    #[pyo3(get)]
    pub account_report_count: usize,
    #[pyo3(get)]
    pub delivered_account_report_count: usize,
    pub(super) commands: CommandColumns,
    pub(super) orders: OrderColumns,
    pub(super) instruments: InstrumentColumns,
    pub(super) reports: Option<ReportColumns>,
    pub(super) account_reports: Option<super::account::AccountReportColumns>,
    pub(super) rule_columns: super::rules::RuleColumns,
}

impl OrderExecutionOutputCore {
    pub(crate) fn adapt(output: &OrderExecutionOutputV1) -> PyResult<Self> {
        let profile = &output.profile;
        let (report_mode_code, report_mode) = codes::report_mode(profile.report_mode);
        Ok(Self {
            close_all: output.close_all.clone(),
            business_responses: output
                .business_responses
                .as_deref()
                .map(super::frontiers::business),
            report_frontiers: output
                .report_frontiers
                .as_deref()
                .map(|rows| {
                    rows.iter()
                        .map(super::frontiers::OrderReportFrontierCore::adapt)
                        .collect::<PyResult<_>>()
                })
                .transpose()?,
            packages: (!output.packages.is_empty())
                .then(|| super::packages::PackageExecutionCore::adapt(&output.packages)),
            algorithms: (!output.algorithms.is_empty())
                .then(|| super::algorithms::AlgorithmExecutionCore::adapt(&output.algorithms)),
            liquidity: output
                .liquidity
                .as_ref()
                .map(super::liquidity::LiquidityExecutionCore::adapt),
            schema_version: output.schema_version,
            profile_revision: profile.revision,
            report_mode_code,
            report_mode,
            maximum_orders: profile.maximum_orders,
            maximum_reports_per_order: profile.maximum_reports_per_order,
            maximum_commands_per_callback: profile.maximum_commands_per_callback,
            submit_latency_ns: profile.submit_latency_ns,
            cancel_latency_ns: profile.cancel_latency_ns,
            amend_latency_ns: profile.amend_latency_ns,
            feedback_latency_ns: profile.feedback_latency_ns,
            command_count: output.commands.len(),
            order_count: output.orders.len(),
            instrument_count: output.instruments.len(),
            report_count: output.report_count,
            original_fill_count: output.original_fill_count,
            correction_count: output.correction_count,
            rejected_count: output.rejected_count,
            callback_failed: output.callback_failed,
            reports_available: output.reports.is_some(),
            account_report_count: output.account_report_count,
            delivered_account_report_count: output.delivered_account_report_count,
            commands: CommandColumns::adapt(&output.commands),
            orders: OrderColumns::adapt(&output.orders),
            instruments: InstrumentColumns::adapt(&output.instruments),
            reports: output.reports.as_deref().map(ReportColumns::audit),
            account_reports: output
                .account_reports
                .as_deref()
                .map(super::account::AccountReportColumns::adapt),
            rule_columns: super::rules::RuleColumns::adapt(output),
        })
    }
}
