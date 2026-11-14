//! Versioned research OHLC events lower into the existing order owner only.
use crate::financial_request::{instrument, physical, unsigned};
use pyo3::{exceptions::PyValueError, PyResult};
use quantbt_engine::orders::{
    bar_controller_v1::{BarControllerConfigV1, BarOpenV1, BarRangeV1},
    execution_v1::OrderActionV1,
};

pub(crate) fn lower(kind: &str, values: &[i64]) -> PyResult<OrderActionV1> {
    let error = || PyValueError::new_err("unsupported OHLC controller kind/payload v1");
    Ok(match (kind, values) {
        ("ta_bar_configure_v1", [id, account, symbol, product, budget, base]) => {
            OrderActionV1::ConfigureBarController(BarControllerConfigV1 {
                policy_id: unsigned(*id)?,
                account: physical(*account)?,
                symbol: u32::try_from(*symbol).map_err(|_| error())?,
                instrument: instrument(*product)?,
                budget_count: *budget,
                command_id_base: unsigned(*base)?,
            })
        }
        ("ta_bar_open_v1", [id, bar, price, side, numerator, denominator, capacity]) => {
            OrderActionV1::BarControllerOpen(BarOpenV1 {
                policy_id: unsigned(*id)?,
                bar_id: unsigned(*bar)?,
                open_ticks: *price,
                side: i8::try_from(*side).map_err(|_| error())?,
                distance_numerator: *numerator,
                distance_denominator: *denominator,
                capacity_lots: *capacity,
            })
        }
        ("ta_bar_range_v1", [id, bar, open, high, low, close, capacity]) => {
            OrderActionV1::BarControllerRange(BarRangeV1 {
                policy_id: unsigned(*id)?,
                bar_id: unsigned(*bar)?,
                open_ticks: *open,
                high_ticks: *high,
                low_ticks: *low,
                close_ticks: *close,
                capacity_lots: *capacity,
            })
        }
        _ => return Err(error()),
    })
}
