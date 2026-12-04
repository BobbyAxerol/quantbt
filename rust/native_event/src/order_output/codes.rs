use super::EnumSchema;
use quantbt_engine::orders::{
    budget_v1::{OrderFeeBasisV1, OrderQuoteBudgetModeV1},
    execution_v1::*,
    lifecycle_v1::{LifecycleV1, PendingActionV1, ReportModeV1, TerminalReasonV1},
};

pub(super) fn report_kind(value: OrderReportKindV1) -> u8 {
    match value {
        OrderReportKindV1::Submitted => 0,
        OrderReportKindV1::Accepted => 1,
        OrderReportKindV1::Rejected => 2,
        OrderReportKindV1::Filled => 3,
        OrderReportKindV1::Corrected => 4,
        OrderReportKindV1::Reconciled => 5,
        OrderReportKindV1::CancelPending => 6,
        OrderReportKindV1::Canceled => 7,
        OrderReportKindV1::AmendPending => 8,
        OrderReportKindV1::Amended => 9,
        OrderReportKindV1::Expired => 10,
    }
}

pub(super) fn role(value: OrderLiquidityRoleV1) -> u8 {
    match value {
        OrderLiquidityRoleV1::Maker => 0,
        OrderLiquidityRoleV1::Taker => 1,
    }
}

pub(super) fn demand(value: OrderDemandV1) -> (u8, i64) {
    match value {
        OrderDemandV1::Lots(count) => (0, count),
        OrderDemandV1::Quote { count, mode } => (
            match mode {
                OrderQuoteBudgetModeV1::TradeNotional => 1,
                OrderQuoteBudgetModeV1::FeeInclusive => 2,
            },
            count,
        ),
    }
}

pub(super) fn style(value: OrderStyleV1) -> (u8, Option<i64>) {
    match value {
        OrderStyleV1::Market => (0, None),
        OrderStyleV1::Limit { price_ticks } => (1, Some(price_ticks)),
    }
}

pub(super) fn tif(value: OrderTimeInForceV1) -> (u8, Option<i64>) {
    match value {
        OrderTimeInForceV1::Gtc => (0, None),
        OrderTimeInForceV1::Ioc => (1, None),
        OrderTimeInForceV1::Fok => (2, None),
        OrderTimeInForceV1::Gtd { expires_at } => (3, Some(expires_at)),
    }
}

pub(super) fn lifecycle(value: LifecycleV1) -> u8 {
    match value {
        LifecycleV1::Created => 0,
        LifecycleV1::Submitted => 1,
        LifecycleV1::Working => 2,
        LifecycleV1::PartiallyFilled => 3,
        LifecycleV1::Terminal(_) => 4,
    }
}

pub(super) fn terminal(value: TerminalReasonV1) -> u8 {
    match value {
        TerminalReasonV1::Filled => 0,
        TerminalReasonV1::Rejected => 1,
        TerminalReasonV1::Canceled => 2,
        TerminalReasonV1::Expired => 3,
    }
}

pub(super) fn pending(value: Option<PendingActionV1>) -> (u8, Option<u64>) {
    match value {
        None => (0, None),
        Some(PendingActionV1::Submit(id)) => (1, Some(id.0)),
        Some(PendingActionV1::Amend(id)) => (2, Some(id.0)),
        Some(PendingActionV1::Cancel(id)) => (3, Some(id.0)),
    }
}

pub(super) fn report_mode(value: ReportModeV1) -> (u8, &'static str) {
    match value {
        ReportModeV1::Incremental => (0, "Incremental"),
        ReportModeV1::Cumulative => (1, "Cumulative"),
    }
}

pub(super) fn fee_basis(value: OrderFeeBasisV1) -> u8 {
    match value {
        OrderFeeBasisV1::QuoteNotional => 0,
        OrderFeeBasisV1::BaseQuantity => 1,
        OrderFeeBasisV1::NativePerLot => 2,
    }
}

pub(super) fn schema() -> Vec<EnumSchema> {
    vec![
        (
            "report_kind",
            vec![
                (0, "Submitted"),
                (1, "Accepted"),
                (2, "Rejected"),
                (3, "Filled"),
                (4, "Corrected"),
                (5, "Reconciled"),
                (6, "CancelPending"),
                (7, "Canceled"),
                (8, "AmendPending"),
                (9, "Amended"),
                (10, "Expired"),
            ],
        ),
        (
            "command_kind",
            vec![(0, "Place"), (1, "Cancel"), (2, "Amend")],
        ),
        (
            "demand_unit",
            vec![(0, "Lots"), (1, "TradeNotional"), (2, "FeeInclusive")],
        ),
        ("style", vec![(0, "Market"), (1, "Limit")]),
        ("tif", vec![(0, "Gtc"), (1, "Ioc"), (2, "Fok"), (3, "Gtd")]),
        (
            "lifecycle",
            vec![
                (0, "Created"),
                (1, "Submitted"),
                (2, "Working"),
                (3, "PartiallyFilled"),
                (4, "Terminal"),
            ],
        ),
        (
            "terminal_reason",
            vec![
                (0, "Filled"),
                (1, "Rejected"),
                (2, "Canceled"),
                (3, "Expired"),
            ],
        ),
        (
            "pending_action",
            vec![(0, "None"), (1, "Submit"), (2, "Amend"), (3, "Cancel")],
        ),
        ("liquidity_role", vec![(0, "Maker"), (1, "Taker")]),
        ("report_mode", vec![(0, "Incremental"), (1, "Cumulative")]),
        ("instrument_kind", vec![(0, "Spot"), (1, "Position")]),
        (
            "fee_basis",
            vec![
                (0, "QuoteNotional"),
                (1, "BaseQuantity"),
                (2, "NativePerLot"),
            ],
        ),
    ]
}
