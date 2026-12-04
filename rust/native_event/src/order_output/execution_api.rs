use super::{
    ArraySchema, EnumSchema, codes, commands, execution::OrderExecutionOutputCore, instruments,
    orders, readonly, reports,
};
use numpy::PyArray1;
use pyo3::prelude::*;

#[pymethods]
impl OrderExecutionOutputCore {
    /// Detached bounded task snapshots, not current-account access.
    fn close_all_states<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, pyo3::types::PyDict>> {
        super::close_all::states(py, &self.close_all)
    }
    #[getter]
    /// Exact decimal strings in (price, quantity) order for each instrument;
    /// retain full i128 precision even when the numeric i64 view is masked.
    fn instrument_quantum_exact(&self) -> Vec<String> {
        self.instruments.quantum_exact.clone()
    }
    #[getter]
    fn fee_rate_exact(&self) -> Vec<String> {
        self.instruments.fee_rate_exact.clone()
    }
    #[getter]
    /// (getter, dtype, width, ordered columns), including omitted report layouts.
    fn array_schema(&self) -> Vec<ArraySchema> {
        let mut result = commands::schemas();
        result.extend(orders::schemas());
        result.extend(instruments::schemas());
        result.extend(reports::schemas("report"));
        result.extend(super::account::schemas());
        result.extend(super::rules::schemas());
        result
    }
    #[getter]
    /// Explicit (code, native-spelling name) pairs grouped by enum field.
    fn enum_schema(&self) -> Vec<EnumSchema> {
        codes::schema()
    }
    #[getter]
    fn definition_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.rule_columns.definition_keys.clone())
    }
    #[getter]
    fn definition_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.rule_columns.definition_ids.clone())
    }
    #[getter]
    fn definition_times<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.rule_columns.definition_times.clone())
    }
    #[getter]
    fn definition_tick_multiples<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.rule_columns.definition_tick_multiples.clone())
    }
    #[getter]
    fn definition_aliases(&self) -> Vec<String> {
        self.rule_columns.definition_aliases.clone()
    }
    #[getter]
    fn report_definitions<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.rule_columns
            .report_definitions
            .as_ref()
            .map(|rows| readonly(py, rows.clone()))
    }
    #[getter]
    fn fee_volume_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.rule_columns.fee_volume_keys.clone())
    }
    #[getter]
    fn fee_volume_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.rule_columns.fee_volume_counts.clone())
    }
    #[getter]
    fn account_report_ids<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.account_reports
            .as_ref()
            .map(|rows| readonly(py, rows.ids.clone()))
    }
    #[getter]
    fn account_report_times<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.account_reports
            .as_ref()
            .map(|rows| readonly(py, rows.times.clone()))
    }
    #[getter]
    fn account_operation_ptr<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.account_reports
            .as_ref()
            .map(|rows| readonly(py, rows.operation_ptr.clone()))
    }
    #[getter]
    fn account_operation_ids<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.account_reports
            .as_ref()
            .map(|rows| readonly(py, rows.operation_ids.clone()))
    }
    #[getter]
    fn account_report_delivered<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.account_reports
            .as_ref()
            .map(|rows| readonly(py, rows.delivered.clone()))
    }
    #[getter]
    fn command_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.commands.ids.clone())
    }
    #[getter]
    fn command_ids_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.ids_valid.clone())
    }
    #[getter]
    fn command_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.commands.keys.clone())
    }
    #[getter]
    fn command_keys_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.keys_valid.clone())
    }
    #[getter]
    fn command_times<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.commands.times.clone())
    }
    #[getter]
    fn command_times_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.times_valid.clone())
    }
    #[getter]
    fn command_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.commands.counts.clone())
    }
    #[getter]
    fn command_counts_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.counts_valid.clone())
    }
    #[getter]
    fn command_codes<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u8>> {
        readonly(py, self.commands.codes.clone())
    }
    #[getter]
    fn command_codes_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.codes_valid.clone())
    }
    #[getter]
    fn command_sides<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i8>> {
        readonly(py, self.commands.sides.clone())
    }
    #[getter]
    fn command_sides_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.sides_valid.clone())
    }
    #[getter]
    fn command_flags<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.flags.clone())
    }
    #[getter]
    fn command_flags_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.commands.flags_valid.clone())
    }
    #[getter]
    fn command_early_rejections(&self) -> Vec<Option<&'static str>> {
        self.commands.early_rejections.clone()
    }
    #[getter]
    fn order_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.orders.ids.clone())
    }
    #[getter]
    fn order_ids_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.ids_valid.clone())
    }
    #[getter]
    fn order_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.orders.keys.clone())
    }
    #[getter]
    fn order_quantities<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.orders.quantities.clone())
    }
    #[getter]
    fn order_quantities_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.quantities_valid.clone())
    }
    #[getter]
    fn order_terms<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.orders.terms.clone())
    }
    #[getter]
    fn order_terms_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.terms_valid.clone())
    }
    #[getter]
    fn order_times<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.orders.times.clone())
    }
    #[getter]
    fn order_times_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.times_valid.clone())
    }
    #[getter]
    fn order_codes<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u8>> {
        readonly(py, self.orders.codes.clone())
    }
    #[getter]
    fn order_codes_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.codes_valid.clone())
    }
    #[getter]
    fn order_sides<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i8>> {
        readonly(py, self.orders.sides.clone())
    }
    #[getter]
    fn order_flags<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.flags.clone())
    }
    #[getter]
    fn reserve_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.orders.reserve_ids.clone())
    }
    #[getter]
    fn reserve_ids_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.orders.reserve_ids_valid.clone())
    }
    #[getter]
    fn reserve_currencies<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.orders.reserve_currencies.clone())
    }
    #[getter]
    fn reserve_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.orders.reserve_counts.clone())
    }
    #[getter]
    fn instrument_revisions<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.instruments.revisions.clone())
    }
    #[getter]
    fn instrument_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.instruments.keys.clone())
    }
    #[getter]
    fn instrument_keys_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.instruments.keys_valid.clone())
    }
    #[getter]
    fn instrument_kinds<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u8>> {
        readonly(py, self.instruments.kinds.clone())
    }
    #[getter]
    fn instrument_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.instruments.counts.clone())
    }
    #[getter]
    fn instrument_counts_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.instruments.counts_valid.clone())
    }
    #[getter]
    fn instrument_quantum_coefficients<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.instruments.quantum_coefficients.clone())
    }
    #[getter]
    fn instrument_quantum_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.instruments.quantum_valid.clone())
    }
    #[getter]
    fn instrument_quantum_scales<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.instruments.quantum_scales.clone())
    }
    #[getter]
    fn instrument_fee_symbols<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.instruments.fee_symbols.clone())
    }
    #[getter]
    fn instrument_fee_currencies<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.instruments.fee_currencies.clone())
    }
    #[getter]
    fn instrument_fee_codes<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u8>> {
        readonly(py, self.instruments.fee_codes.clone())
    }
    #[getter]
    fn instrument_fee_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.instruments.fee_counts.clone())
    }
    #[getter]
    fn instrument_fee_counts_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.instruments.fee_counts_valid.clone())
    }
    #[getter]
    fn instrument_fee_rate_scales<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.instruments.fee_rate_scales.clone())
    }
    #[getter]
    fn report_ids<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.reports.as_ref().map(|r| readonly(py, r.ids.clone()))
    }
    #[getter]
    fn report_ids_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.ids_valid.clone()))
    }
    #[getter]
    fn report_keys<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u32>>> {
        self.reports.as_ref().map(|r| readonly(py, r.keys.clone()))
    }
    #[getter]
    fn report_keys_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.keys_valid.clone()))
    }
    #[getter]
    fn report_times<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.reports.as_ref().map(|r| readonly(py, r.times.clone()))
    }
    #[getter]
    fn report_quantities<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.quantities.clone()))
    }
    #[getter]
    fn report_quantities_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.quantities_valid.clone()))
    }
    #[getter]
    fn report_fill_delta_lots<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.fill_delta_lots.clone()))
    }
    #[getter]
    fn report_fill_price_ticks<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.fill_price_ticks.clone()))
    }
    #[getter]
    fn report_fill_price_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.fill_price_valid.clone()))
    }
    #[getter]
    fn report_codes<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u8>>> {
        self.reports.as_ref().map(|r| readonly(py, r.codes.clone()))
    }
    #[getter]
    fn report_codes_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.codes_valid.clone()))
    }
    #[getter]
    fn report_sides<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i8>>> {
        self.reports.as_ref().map(|r| readonly(py, r.sides.clone()))
    }
    #[getter]
    fn report_sides_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.sides_valid.clone()))
    }
    #[getter]
    fn report_fee_report_ids<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.fee_report_ids.clone()))
    }
    #[getter]
    fn report_fee_currencies<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u32>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.fee_currencies.clone()))
    }
    #[getter]
    fn report_fee_counts<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.reports
            .as_ref()
            .map(|r| readonly(py, r.fee_counts.clone()))
    }
    #[getter]
    fn report_reasons(&self) -> Option<Vec<Option<&'static str>>> {
        self.reports.as_ref().map(|r| r.reasons.clone())
    }
}
