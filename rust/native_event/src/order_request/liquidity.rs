//! Exact, cold lowering. Reconstruction/matching live in the native owner.
use super::parse::*;
use pyo3::prelude::*;
use pyo3::types::PyTuple;
use quantbt_domain::ids::AccountId;
use quantbt_engine::orders::{execution_v1::OrderActionV1, liquidity_v1::*};
use quantbt_engine::session::ModeledPathV1;

pub(super) fn spec(row: &Bound<'_, PyAny>) -> PyResult<LiquiditySpecV1> {
    let fidelity_name = text(row, "fidelity")?;
    let fidelity = match fidelity_name.as_str() {
        "synthetic" => LiquidityFidelityV1::Synthetic,
        "observed_l1" => LiquidityFidelityV1::ObservedL1,
        "observed_l2" => LiquidityFidelityV1::ObservedL2,
        "bar_conditional" => LiquidityFidelityV1::BarConditional,
        "modeled_bar_path_v1" => LiquidityFidelityV1::ModeledBarPathV1,
        "modeled_bar_path_suffix_v1"
        | "modeled_bar_path_lifecycle_v1"
        | crate::financial_transport::MODELED_BAR_ACTIVE_MAINTENANCE
        | crate::financial_transport::MODELED_BAR_CROSS_MARKET
        | crate::financial_transport::MODELED_BAR_POOLED_MARKET => {
            let execution_open_at = signed(row, "execution_open_at")?;
            let execution_end_at = signed(row, "execution_end_at")?;
            let lifecycle = fidelity_name == "modeled_bar_path_lifecycle_v1";
            if execution_end_at
                .checked_sub(execution_open_at)
                .is_none_or(|span| span <= 0 || span % 60_000_000_000 != 0)
            {
                return Err(error(if lifecycle {
                    "modeled bar path lifecycle whole-minute execution interval"
                } else {
                    "modeled bar path suffix whole-minute execution interval"
                }));
            }
            if fidelity_name == crate::financial_transport::MODELED_BAR_POOLED_MARKET {
                let accounts = row.getattr("trading_accounts")?;
                let accounts = accounts.cast_exact::<PyTuple>()?;
                if accounts.len() != 2 {
                    return Err(error("modeled pool requires two ordered trading accounts"));
                }
                let trader = |index| {
                    u32::try_from(integer(&accounts.get_item(index)?, "trading_accounts")?)
                        .map(AccountId)
                        .map_err(error)
                };
                let third_symbol = optional_count(row, "third_symbol", 0)?
                    .map(u32::try_from)
                    .transpose()
                    .map_err(|_| error("third modeled market symbol"))?;
                LiquidityFidelityV1::ModeledBarPathPooledMarketV1 {
                    execution_open_at,
                    execution_end_at,
                    primary_symbol: bounded(row, "primary_symbol", 0, u32::MAX as u64)? as u32,
                    hedge_symbol: bounded(row, "hedge_symbol", 0, u32::MAX as u64)? as u32,
                    third_symbol,
                    trading_accounts: [trader(0)?, trader(1)?],
                }
            } else if fidelity_name == crate::financial_transport::MODELED_BAR_CROSS_MARKET {
                LiquidityFidelityV1::ModeledBarPathCrossMarketV1 {
                    execution_open_at,
                    execution_end_at,
                    primary_symbol: bounded(row, "primary_symbol", 0, u32::MAX as u64)? as u32,
                    hedge_symbol: bounded(row, "hedge_symbol", 0, u32::MAX as u64)? as u32,
                }
            } else if fidelity_name == crate::financial_transport::MODELED_BAR_ACTIVE_MAINTENANCE {
                LiquidityFidelityV1::ModeledBarPathRiskV1 {
                    execution_open_at,
                    execution_end_at,
                }
            } else if lifecycle {
                LiquidityFidelityV1::ModeledBarPathLifecycleV1 {
                    execution_open_at,
                    execution_end_at,
                }
            } else {
                LiquidityFidelityV1::ModeledBarPathSuffixV1 {
                    execution_open_at,
                    execution_end_at,
                }
            }
        }
        _ => return Err(error("liquidity fidelity")),
    };
    let participation = optional_count(row, "participation_ppm", 0)?;
    if participation.is_some_and(|value| value > 1_000_000)
        || fidelity.is_bar_model() != participation.is_some()
    {
        return Err(error(
            "bar participation must be explicit, in [0, 1000000], and bar-only",
        ));
    }
    Ok(LiquiditySpecV1 {
        revision: bounded(row, "revision", 1, u64::MAX)?,
        model_id: bounded(row, "model_id", 1, u64::MAX)?,
        fidelity,
        maximum_levels: bounded(row, "maximum_levels", 1, 1000)? as usize,
        maximum_age_ns: count(row, "maximum_age_ns", 0)?,
        participation_ppm: participation.map(|value| value as u32),
    })
}

pub(super) fn event(row: &Bound<'_, PyAny>) -> PyResult<OrderActionV1> {
    let kind = text(row, "kind")?;
    let levels = rows(row, "levels", 2000)?
        .iter()
        .map(|level| {
            Ok(BookLevelV1 {
                side: side(&level)?,
                price_ticks: count(&level, "price_ticks", 1)?,
                lots: signed(&level, "lots")?,
            })
        })
        .collect::<PyResult<Vec<_>>>()?;
    let reset = flag(row, "reset")?;
    let unused = |names: &[&str]| absent(row, names);
    let event_kind = match kind.as_str() {
        "snapshot" | "absolute" | "delta" => {
            unused(&[
                "trade_id",
                "aggressor_side",
                "price_ticks",
                "lots",
                "bar_open_at",
            ])?;
            if kind != "delta" && levels.iter().any(|level| level.lots < 0) {
                return Err(error("negative absolute liquidity"));
            }
            if kind != "snapshot" && reset {
                return Err(error("reset is snapshot-only"));
            }
            if kind == "snapshot" {
                LiquidityEventKindV1::Snapshot { reset }
            } else if kind == "absolute" {
                LiquidityEventKindV1::Absolute
            } else {
                LiquidityEventKindV1::Delta
            }
        }
        "trade" => {
            unused(&["bar_open_at"])?;
            if reset || !levels.is_empty() {
                return Err(error("trade has no levels/reset"));
            }
            let aggressor = signed(row, "aggressor_side")?;
            if !matches!(aggressor, -1 | 1) {
                return Err(error("trade aggressor side"));
            }
            LiquidityEventKindV1::Trade {
                trade_id: unsigned(row, "trade_id")?,
                aggressor_side: aggressor as i8,
                price_ticks: count(row, "price_ticks", 1)?,
                lots: count(row, "lots", 1)?,
            }
        }
        "gap" | "market_halt" => {
            unused(&[
                "trade_id",
                "aggressor_side",
                "price_ticks",
                "lots",
                "bar_open_at",
            ])?;
            if reset || !levels.is_empty() {
                return Err(error(format_args!("{kind} has no levels/reset")));
            }
            if kind == "market_halt" {
                LiquidityEventKindV1::MarketHalt
            } else {
                LiquidityEventKindV1::Gap
            }
        }
        "bar" => {
            unused(&["trade_id", "aggressor_side"])?;
            if reset || !levels.is_empty() {
                return Err(error("bar has no levels/reset"));
            }
            let open_at = signed(row, "bar_open_at")?;
            if open_at >= signed(row, "economic_at")? {
                return Err(error("bar open before close"));
            }
            LiquidityEventKindV1::Bar {
                price_ticks: count(row, "price_ticks", 1)?,
                volume_lots: count(row, "lots", 0)?,
                open_at,
            }
        }
        "modeled_bar_path" => {
            unused(&["trade_id", "aggressor_side", "price_ticks", "lots"])?;
            if reset || !levels.is_empty() {
                return Err(error("modeled bar path has no levels/reset"));
            }
            let path = match text(row, "path")?.as_str() {
                "OHLC" => ModeledPathV1::OHLC,
                "OLHC" => ModeledPathV1::OLHC,
                _ => return Err(error("modeled bar path must be exactly OHLC or OLHC")),
            };
            let open_at = signed(row, "bar_open_at")?;
            let close_at = signed(row, "economic_at")?;
            if open_at >= close_at || signed(row, "available_at")? != close_at {
                return Err(error(
                    "modeled bar path requires availability at the economic close after open",
                ));
            }
            let open_ticks = count(row, "open_ticks", 1)?;
            let high_ticks = count(row, "high_ticks", 1)?;
            let low_ticks = count(row, "low_ticks", 1)?;
            let close_ticks = count(row, "close_ticks", 1)?;
            if low_ticks > open_ticks.min(close_ticks) || high_ticks < open_ticks.max(close_ticks) {
                return Err(error("modeled bar path OHLC envelope"));
            }
            LiquidityEventKindV1::ModeledBarPathV1 {
                path,
                open_ticks,
                high_ticks,
                low_ticks,
                close_ticks,
                volume_lots: count(row, "volume_lots", 0)?,
                open_at,
            }
        }
        _ => return Err(error("liquidity event kind")),
    };
    let value = row.getattr("previous_sequence")?;
    let previous_sequence = if value.is_none() {
        None
    } else {
        Some(unsigned(row, "previous_sequence")?)
    };
    Ok(OrderActionV1::Liquidity(LiquidityBookEventV1 {
        symbol: bounded(row, "symbol", 0, 255)? as u32,
        epoch: unsigned(row, "epoch")?,
        sequence: unsigned(row, "sequence")?,
        previous_sequence,
        kind: event_kind,
        levels,
    }))
}
