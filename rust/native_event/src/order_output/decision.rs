use super::{
    ArraySchema, EnumSchema, codes, narrow, optional,
    positions::{PositionProjection, side_code, side_name},
    readonly,
    reports::{self, ReportColumns},
    schema,
};
use numpy::PyArray1;
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::native_currency::PositionSideV1;
use quantbt_engine::orders::execution_v1::{ORDER_EXECUTION_SCHEMA_V1, OrderDecisionViewV1};

/// Immutable received-execution knowledge, not current exchange inventory.
/// known_balance_keys: uint32 width 2 (account, currency).
/// known_balance_counts/valid: int64/bool width 7 (available, reserved, locked,
/// principal, interest, receivable, payable). Overflow is masked, never wrapped.
/// known_position_keys: uint32 width 2 (account, instrument) for net lots.
/// known_position_side_keys: uint32 width 3 (account, instrument, position side).
/// known_position_lots/valid: int64/bool width 1. All arrays are readonly copies.
/// Received quantities remain masked when execution details have not arrived.
#[pyclass(frozen, module = "_quantbt_native")]
pub struct OrderDecisionCore {
    pub(super) known_liquidity: Vec<quantbt_engine::orders::liquidity_v1::LiquidityLevelViewV1>,
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub decision_id: u64,
    #[pyo3(get)]
    pub event_id: u64,
    #[pyo3(get)]
    pub received_at: i64,
    #[pyo3(get)]
    pub delivered_financial_reports: usize,
    #[pyo3(get)]
    pub received_report_count: usize,
    known_balance_keys: Vec<u32>,
    known_balance_counts: Vec<i64>,
    known_balance_valid: Vec<bool>,
    known_position_keys: Vec<u32>,
    known_position_lots: Vec<i64>,
    known_position_valid: Vec<bool>,
    known_position_side_keys: Vec<u32>,
    known_position_side_lots: Vec<i64>,
    known_position_side_valid: Vec<bool>,
    reports: ReportColumns,
    account_report_ids: Vec<u64>,
    account_report_times: Vec<i64>,
    account_operation_ptr: Vec<u64>,
    account_operation_ids: Vec<u64>,
}

impl OrderDecisionCore {
    pub(crate) fn adapt(view: &OrderDecisionViewV1) -> PyResult<Self> {
        let mut result = Self {
            known_liquidity: view.known_liquidity.clone(),
            schema_version: ORDER_EXECUTION_SCHEMA_V1,
            decision_id: view.decision_id,
            event_id: view.event_id,
            received_at: view.received_at,
            delivered_financial_reports: view.delivered_financial_reports,
            received_report_count: view.received_reports.len(),
            known_balance_keys: Vec::new(),
            known_balance_counts: Vec::new(),
            known_balance_valid: Vec::new(),
            known_position_keys: Vec::new(),
            known_position_lots: Vec::new(),
            known_position_valid: Vec::new(),
            known_position_side_keys: Vec::new(),
            known_position_side_lots: Vec::new(),
            known_position_side_valid: Vec::new(),
            reports: ReportColumns::received(&view.received_reports),
            account_report_ids: Vec::new(),
            account_report_times: Vec::new(),
            account_operation_ptr: vec![0],
            account_operation_ids: Vec::new(),
        };
        for report in &view.received_account_reports {
            result
                .account_report_ids
                .extend([report.report_id, report.source_event_id]);
            result.account_report_times.extend([
                report.economic_at,
                report.available_at,
                report.received_at,
            ]);
            result
                .account_operation_ids
                .extend_from_slice(&report.operation_ids);
            result
                .account_operation_ptr
                .push(result.account_operation_ids.len() as u64);
        }
        for (account, currency, counts) in &view.known_balances {
            result
                .known_balance_keys
                .extend([account.0, u32::from(currency.0)]);
            for count in counts {
                narrow(
                    &mut result.known_balance_counts,
                    &mut result.known_balance_valid,
                    *count,
                );
            }
        }
        let positions = PositionProjection::adapt(
            view.known_positions
                .iter()
                .map(|&(account, instrument, lots)| ((account, instrument), lots)),
        )?;
        for ((account, instrument), lots) in positions.net {
            result.known_position_keys.extend([account, instrument]);
            optional(
                &mut result.known_position_lots,
                &mut result.known_position_valid,
                lots.and_then(|value| i64::try_from(value).ok()),
            );
        }
        for (account, instrument, side, lots) in positions.sides {
            result.known_position_side_keys.extend([
                account,
                instrument,
                u32::from(side_code(side)),
            ]);
            narrow(
                &mut result.known_position_side_lots,
                &mut result.known_position_side_valid,
                lots,
            );
        }
        Ok(result)
    }
}

#[pymethods]
impl OrderDecisionCore {
    #[getter]
    fn known_liquidity_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(
            py,
            self.known_liquidity
                .iter()
                .flat_map(|v| [u64::from(v.symbol), v.epoch, v.sequence])
                .collect(),
        )
    }
    #[getter]
    fn known_liquidity_sides<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i8>> {
        readonly(py, self.known_liquidity.iter().map(|v| v.side).collect())
    }
    #[getter]
    fn known_liquidity_values<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(
            py,
            self.known_liquidity
                .iter()
                .flat_map(|v| [v.price_ticks, v.displayed_lots, v.known_at])
                .collect(),
        )
    }
    #[getter]
    fn known_liquidity_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.known_liquidity.iter().map(|v| v.valid).collect())
    }
    #[getter]
    /// (getter, dtype, width, ordered columns); masks align with value buffers.
    fn array_schema(&self) -> Vec<ArraySchema> {
        let balances = &[
            "available",
            "reserved",
            "locked",
            "principal",
            "interest",
            "receivable",
            "payable",
        ];
        let mut result = vec![
            schema("known_balance_keys", "uint32", &["account", "currency"]),
            schema("known_balance_counts", "int64", balances),
            schema("known_balance_valid", "bool", balances),
            schema("known_position_keys", "uint32", &["account", "instrument"]),
            schema("known_position_lots", "int64", &["lots"]),
            schema("known_position_valid", "bool", &["lots"]),
            schema(
                "known_position_side_keys",
                "uint32",
                &["account", "instrument", "position_side"],
            ),
            schema("known_position_side_lots", "int64", &["lots"]),
            schema("known_position_side_valid", "bool", &["lots"]),
            schema(
                "received_account_report_ids",
                "uint64",
                &["report_id", "source_event_id"],
            ),
            schema(
                "received_account_report_times",
                "int64",
                &["economic_at", "available_at", "received_at"],
            ),
            schema("received_account_operation_ptr", "uint64", &["offset"]),
            schema(
                "received_account_operation_ids",
                "uint64",
                &["operation_id"],
            ),
        ];
        result.extend(reports::schemas("received_report"));
        result.extend(super::known_liquidity::schemas());
        result
    }
    #[getter]
    /// Explicit (code, native-spelling name) pairs grouped by enum field.
    fn enum_schema(&self) -> Vec<EnumSchema> {
        let mut result = codes::schema();
        result.push((
            "position_side",
            [
                PositionSideV1::Net,
                PositionSideV1::Long,
                PositionSideV1::Short,
            ]
            .into_iter()
            .map(|side| (side_code(side), side_name(side)))
            .collect(),
        ));
        result
    }
    /// Received balance count: buckets 0..6 are available, reserved, locked,
    /// principal, interest, receivable, payable. Missing keys are known zero;
    /// an overflowing adapted count is unavailable (None).
    fn known_balance_count(
        &self,
        account: u32,
        currency: u16,
        bucket: u8,
    ) -> PyResult<Option<i64>> {
        if bucket > 6 {
            return Err(PyValueError::new_err("balance bucket must be in 0..=6"));
        }
        let row = self
            .known_balance_keys
            .as_chunks::<2>()
            .0
            .iter()
            .position(|key| key[0] == account && key[1] == u32::from(currency));
        let Some(row) = row else {
            return Ok(Some(0));
        };
        let index = row * 7 + usize::from(bucket);
        Ok(self.known_balance_valid[index].then_some(self.known_balance_counts[index]))
    }
    /// Received signed net lots. A hedge projects Long plus Short. A missing
    /// key is zero and an overflowing value is unavailable (None).
    fn known_position_count(&self, account: u32, instrument: u32) -> Option<i64> {
        let row = self
            .known_position_keys
            .as_chunks::<2>()
            .0
            .iter()
            .position(|key| key[0] == account && key[1] == instrument);
        let Some(row) = row else {
            return Some(0);
        };
        self.known_position_valid[row].then_some(self.known_position_lots[row])
    }
    /// Received lots for the named physical side. Net is the one-way lane;
    /// use known_position_count for a signed aggregate of both hedge sides.
    fn known_position_count_by_side(
        &self,
        account: u32,
        instrument: u32,
        position_side: &str,
    ) -> PyResult<Option<i64>> {
        let side = match position_side {
            "net" => PositionSideV1::Net,
            "long" => PositionSideV1::Long,
            "short" => PositionSideV1::Short,
            _ => {
                return Err(PyValueError::new_err(
                    "position_side must be net, long or short",
                ));
            }
        };
        let key = [account, instrument, u32::from(side_code(side))];
        let row = self
            .known_position_side_keys
            .as_chunks::<3>()
            .0
            .iter()
            .position(|candidate| *candidate == key);
        Ok(match row {
            Some(row) => {
                self.known_position_side_valid[row].then_some(self.known_position_side_lots[row])
            }
            None => Some(0),
        })
    }
    #[getter]
    fn known_balance_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.known_balance_keys.clone())
    }
    #[getter]
    fn known_balance_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.known_balance_counts.clone())
    }
    #[getter]
    fn known_balance_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.known_balance_valid.clone())
    }
    #[getter]
    fn known_position_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.known_position_keys.clone())
    }
    #[getter]
    fn known_position_lots<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.known_position_lots.clone())
    }
    #[getter]
    fn known_position_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.known_position_valid.clone())
    }
    #[getter]
    fn known_position_side_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.known_position_side_keys.clone())
    }
    #[getter]
    fn known_position_side_lots<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.known_position_side_lots.clone())
    }
    #[getter]
    fn known_position_side_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.known_position_side_valid.clone())
    }
    #[getter]
    fn received_report_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.reports.ids.clone())
    }
    #[getter]
    fn received_report_ids_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.reports.ids_valid.clone())
    }
    #[getter]
    fn received_report_keys<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.reports.keys.clone())
    }
    #[getter]
    fn received_report_keys_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.reports.keys_valid.clone())
    }
    #[getter]
    fn received_report_times<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.reports.times.clone())
    }
    #[getter]
    fn received_report_quantities<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.reports.quantities.clone())
    }
    #[getter]
    fn received_report_quantities_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.reports.quantities_valid.clone())
    }
    #[getter]
    fn received_report_fill_delta_lots<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.reports.fill_delta_lots.clone())
    }
    #[getter]
    fn received_report_fill_price_ticks<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.reports.fill_price_ticks.clone())
    }
    #[getter]
    fn received_report_fill_price_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.reports.fill_price_valid.clone())
    }
    #[getter]
    fn received_report_codes<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u8>> {
        readonly(py, self.reports.codes.clone())
    }
    #[getter]
    fn received_report_codes_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.reports.codes_valid.clone())
    }
    #[getter]
    fn received_report_sides<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i8>> {
        readonly(py, self.reports.sides.clone())
    }
    #[getter]
    fn received_report_sides_valid<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<bool>> {
        readonly(py, self.reports.sides_valid.clone())
    }
    #[getter]
    fn received_report_fee_report_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.reports.fee_report_ids.clone())
    }
    #[getter]
    fn received_report_fee_currencies<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u32>> {
        readonly(py, self.reports.fee_currencies.clone())
    }
    #[getter]
    fn received_report_fee_counts<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.reports.fee_counts.clone())
    }
    #[getter]
    fn received_report_reasons(&self) -> Vec<Option<&'static str>> {
        self.reports.reasons.clone()
    }
    #[getter]
    fn received_account_report_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.account_report_ids.clone())
    }
    #[getter]
    fn received_account_report_times<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<i64>> {
        readonly(py, self.account_report_times.clone())
    }
    #[getter]
    fn received_account_operation_ptr<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.account_operation_ptr.clone())
    }
    #[getter]
    fn received_account_operation_ids<'py>(&self, py: Python<'py>) -> Bound<'py, PyArray1<u64>> {
        readonly(py, self.account_operation_ids.clone())
    }
}
