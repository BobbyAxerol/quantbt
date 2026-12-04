use super::parse::*;
use crate::financial_request::physical;
use pyo3::prelude::*;
use quantbt_engine::orders::{budget_v1::OrderQuoteBudgetModeV1, execution_v1::*};

fn demand(row: &Bound<'_, PyAny>) -> PyResult<OrderDemandV1> {
    let count = count(row, "demand_count", 1)?;
    match text(row, "demand_unit")?.as_str() {
        "lots" => Ok(OrderDemandV1::Lots(count)),
        "quote_notional" => Ok(OrderDemandV1::Quote {
            count,
            mode: OrderQuoteBudgetModeV1::TradeNotional,
        }),
        "quote_fee_inclusive" => Ok(OrderDemandV1::Quote {
            count,
            mode: OrderQuoteBudgetModeV1::FeeInclusive,
        }),
        _ => Err(error("unsupported demand_unit")),
    }
}

pub(super) fn command(row: &Bound<'_, PyAny>) -> PyResult<OrderCommandV1> {
    let command_id = unsigned(row, "command_id")?;
    let order_id = bounded(row, "order_id", 0, i64::MAX as u64)?;
    let place_only = [
        "task_id",
        "account",
        "symbol",
        "side",
        "style",
        "tif",
        "expires_at",
        "reduce_only",
        "post_only",
    ];
    let kind = match text(row, "action")?.as_str() {
        "cancel" => {
            absent(row, &place_only)?;
            absent(
                row,
                &["revision_id", "price_ticks", "demand_unit", "demand_count"],
            )?;
            OrderCommandKindV1::Cancel { order_id }
        }
        "amend" => {
            absent(row, &place_only)?;
            OrderCommandKindV1::Amend {
                order_id,
                revision_id: unsigned(row, "revision_id")?,
                total: demand(row)?,
                price_ticks: optional_count(row, "price_ticks", 1)?,
            }
        }
        "place" => {
            let style = match text(row, "style")?.as_str() {
                "market" => {
                    absent(row, &["price_ticks"])?;
                    OrderStyleV1::Market
                }
                "limit" => OrderStyleV1::Limit {
                    price_ticks: count(row, "price_ticks", 1)?,
                },
                _ => return Err(error("unsupported order style")),
            };
            let tif = match text(row, "tif")?.as_str() {
                "gtd" => OrderTimeInForceV1::Gtd {
                    expires_at: signed(row, "expires_at")?,
                },
                value => {
                    absent(row, &["expires_at"])?;
                    match value {
                        "gtc" => OrderTimeInForceV1::Gtc,
                        "ioc" => OrderTimeInForceV1::Ioc,
                        "fok" => OrderTimeInForceV1::Fok,
                        _ => return Err(error("unsupported time in force")),
                    }
                }
            };
            OrderCommandKindV1::Place(OrderPlaceV1 {
                order_id,
                task_id: unsigned(row, "task_id")?,
                revision_id: unsigned(row, "revision_id")?,
                account: physical(signed(row, "account")?)?,
                symbol: small(row, "symbol")?,
                side: side(row)?,
                style,
                tif,
                demand: demand(row)?,
                reduce_only: flag(row, "reduce_only")?,
                post_only: flag(row, "post_only")?,
            })
        }
        _ => return Err(error("unsupported command action")),
    };
    Ok(OrderCommandV1 { command_id, kind })
}

pub(super) fn opportunity(row: &Bound<'_, PyAny>) -> PyResult<OrderOpportunityV1> {
    let role = match text(row, "role")?.as_str() {
        "maker" => OrderLiquidityRoleV1::Maker,
        "taker" => OrderLiquidityRoleV1::Taker,
        _ => return Err(error("unsupported liquidity role")),
    };
    Ok(OrderOpportunityV1 {
        liquidity_id: unsigned(row, "liquidity_id")?,
        symbol: small(row, "symbol")?,
        side: side(row)?,
        price_ticks: count(row, "price_ticks", 1)?,
        lots: count(row, "lots", 1)?,
        role,
        maximum_age_ns: count(row, "maximum_age_ns", 0)?,
    })
}

pub(super) fn scheduled_time(
    command: &OrderCommandV1,
    profile: &OrderExecutionProfileV1,
    received_at: i64,
) -> PyResult<()> {
    let latency = match command.kind {
        OrderCommandKindV1::Place(_) => profile.submit_latency_ns,
        OrderCommandKindV1::Cancel { .. } => profile.cancel_latency_ns,
        OrderCommandKindV1::Amend { .. } => profile.amend_latency_ns,
    };
    received_at
        .checked_add(latency)
        .and_then(|at| at.checked_add(profile.feedback_latency_ns))
        .ok_or_else(|| {
            error("scheduled receive time plus effective/feedback latency overflows int64")
        })?;
    Ok(())
}
