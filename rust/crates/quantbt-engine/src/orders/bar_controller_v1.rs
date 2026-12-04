//! Nondefault research USD-settled ETHUSDT-index controller contract.
//! Prices are index points, not ETHUSD quotes. No executable FX or peg is implied.
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};

pub const BAR_CONTROLLER_CAPABILITY_V1: &str = "financial_ohlc_controller_v1";
pub const BAR_CONTROLLER_PRODUCT_V1: &str = "USD_PER_ETHUSDT_INDEX_POINT_V1";
pub const BAR_HOUR_NS_V1: i64 = 3_600_000_000_000;
pub const BAR_RANGE_DELAY_NS_V1: i64 = 1_000_000;
pub const BAR_OPEN_DELAY_NS_V1: i64 = 2_000_000;
pub const BAR_USD_V1: CurrencyId = CurrencyId(2);
pub const BAR_AUDIT_LIMIT_V1: usize = 16_384;
pub const BAR_AUDIT_MAXIMUM_V2: usize = 200_000;
pub const BAR_AUDIT_CAPABILITY_V2: &str = "financial_ohlc_controller_audit_v2";

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarControllerAuditBudgetV2 {
    pub maximum_rows: usize,
}

impl BarControllerAuditBudgetV2 {
    pub fn validate(&self) -> FinancialResult<()> {
        if self.maximum_rows == 0 || self.maximum_rows > BAR_AUDIT_MAXIMUM_V2 {
            return Err(Error::InvalidInput(
                "controller audit budget v2 requires 1..200000 rows",
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarControllerConfigV1 {
    pub policy_id: u64,
    pub account: AccountId,
    pub symbol: u32,
    pub instrument: InstrumentId,
    pub budget_count: i64,
    pub command_id_base: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarOpenV1 {
    pub policy_id: u64,
    /// Unix-nanosecond start of an aligned one-hour bar, not a row ordinal.
    pub bar_id: u64,
    pub open_ticks: i64,
    pub side: i8,
    pub distance_numerator: i64,
    pub distance_denominator: i64,
    /// One aggregate budget across reversal close and replacement entry.
    pub capacity_lots: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarRangeV1 {
    pub policy_id: u64,
    pub bar_id: u64,
    pub open_ticks: i64,
    pub high_ticks: i64,
    pub low_ticks: i64,
    pub close_ticks: i64,
    pub capacity_lots: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum BarOrderReasonV1 {
    Entry,
    ReversalExit,
    ResidualExit,
    Stop,
    TakeProfit,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarControllerAuditV1 {
    pub bar_id: u64,
    pub source_event_id: u64,
    pub source_economic_at: i64,
    pub committed_at: i64,
    pub order_id: Option<u64>,
    pub reason: Option<BarOrderReasonV1>,
    pub requested_lots: i64,
    pub actual_fill_lots: i64,
    pub position_lots: i64,
    pub average_entry: f64,
    pub stop_ticks: Option<i64>,
    pub take_ticks: Option<i64>,
    /// Raw level numerators in tick units over level_denominator. These are
    /// derived from an actual native fill, never from the signal close price.
    pub raw_stop_numerator: Option<i128>,
    pub raw_take_numerator: Option<i128>,
    pub level_denominator: Option<i128>,
    pub ambiguous: bool,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub status: crate::checkpoint_codec::labels::Label,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarControllerSnapshotV1 {
    pub config: BarControllerConfigV1,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub product: crate::checkpoint_codec::labels::Label,
    pub bar_id: Option<u64>,
    pub position_lots: i64,
    pub average_entry: f64,
    pub pending_order_id: Option<u64>,
    pub residual_exit_latched: bool,
    /// False means omitted by retention, not a truncated requested audit.
    pub audit_available: bool,
    pub audit: Vec<BarControllerAuditV1>,
    pub audit_dropped: usize,
    pub audit_budget: Option<BarControllerAuditBudgetV2>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(crate) struct BarLevelsV1 {
    pub side: i8,
    pub stop: i64,
    pub take: i64,
    pub raw_stop: i128,
    pub raw_take: i128,
    pub denominator: i128,
}

pub(crate) fn levels(entry_ticks: i64, side: i8, n: i64, d: i64) -> FinancialResult<BarLevelsV1> {
    rational_levels(i128::from(entry_ticks), 1, side, n, d)
}

/// FinancialPositionV1 owns the binary average. Interpret its shortest decimal
/// representation exactly from here onward; this is not rational fill VWAP.
/// Only final protective prices are quantized, never the average itself.
pub(crate) fn levels_from_native_average(
    average: f64,
    side: i8,
    n: i64,
    d: i64,
) -> FinancialResult<BarLevelsV1> {
    use quantbt_domain::quantity_contract::ExactDecimalV1;
    if !average.is_finite() || average <= 0.0 {
        return Err(Error::InvalidInput("bar native average unavailable"));
    }
    let decimal: ExactDecimalV1 = average.to_string().parse()?;
    let numerator = decimal
        .coefficient()
        .checked_mul(100)
        .ok_or(Error::Overflow)?;
    let denominator = 10_i128
        .checked_pow(decimal.scale())
        .ok_or(Error::Overflow)?;
    rational_levels(numerator, denominator, side, n, d)
}

fn rational_levels(
    entry_numerator: i128,
    entry_denominator: i128,
    side: i8,
    n: i64,
    d: i64,
) -> FinancialResult<BarLevelsV1> {
    if entry_numerator <= 0 || entry_denominator <= 0 || !matches!(side, -1 | 1) || n <= 0 || d <= 0
    {
        return Err(Error::InvalidInput("bar controller entry/distance"));
    }
    let (p, n, d, side128) = (
        entry_numerator,
        i128::from(n),
        i128::from(d),
        i128::from(side),
    );
    let denominator = entry_denominator.checked_mul(d).ok_or(Error::Overflow)?;
    let raw_stop = p.checked_mul(d - side128 * n).ok_or(Error::Overflow)?;
    let raw_take = p.checked_mul(d + side128 * 2 * n).ok_or(Error::Overflow)?;
    if raw_stop <= 0 || raw_take <= 0 {
        return Err(Error::InvalidInput("bar controller nonpositive protection"));
    }
    let round = |value: i128| -> FinancialResult<i64> {
        let rounded = value / denominator + i128::from(side == 1 && value % denominator != 0);
        i64::try_from(rounded).map_err(|_| Error::Overflow)
    };
    let (stop, take) = (round(raw_stop)?, round(raw_take)?);
    let stop_at_entry_scale = i128::from(stop)
        .checked_mul(entry_denominator)
        .ok_or(Error::Overflow)?;
    let take_at_entry_scale = i128::from(take)
        .checked_mul(entry_denominator)
        .ok_or(Error::Overflow)?;
    if !(if side == 1 {
        stop_at_entry_scale < entry_numerator && entry_numerator < take_at_entry_scale
    } else {
        take_at_entry_scale < entry_numerator && entry_numerator < stop_at_entry_scale
    }) {
        return Err(Error::InvalidInput("bar controller collapsed protection"));
    }
    Ok(BarLevelsV1 {
        side,
        stop,
        take,
        raw_stop,
        raw_take,
        denominator,
    })
}

pub(crate) fn range_exit(
    level: BarLevelsV1,
    bar: &BarRangeV1,
) -> Option<(BarOrderReasonV1, i64, bool)> {
    let (stop, take) = if level.side == 1 {
        (bar.low_ticks <= level.stop, bar.high_ticks >= level.take)
    } else {
        (bar.high_ticks >= level.stop, bar.low_ticks <= level.take)
    };
    if stop {
        let price = if level.side == 1 {
            bar.open_ticks.min(level.stop)
        } else {
            bar.open_ticks.max(level.stop)
        };
        Some((BarOrderReasonV1::Stop, price, take))
    } else if take {
        Some((BarOrderReasonV1::TakeProfit, level.take, false))
    } else {
        None
    }
}
