//! Shared audit/received layouts, with `report_`/`received_report_` prefixes:
//! ids u64/6: report, order, task, command, revision, detail watermark;
//! keys u32/2: symbol, account; times i64/3: economic, available, received;
//! quantities i64/5: accepted, filled, working, terminal unfilled, gross lots;
//! codes u8/2: report kind, liquidity role; side i8/1; fill delta i64/1;
//! fill price i64/1. IDs, keys, quantities, codes, side and price have bool masks.
//! Fee report IDs u64/1, currencies u32/1 and signed native counts i64/1 form a
//! separate aligned group joined by report_id. Reasons are cold optional strings.
//! Filled is original execution; Corrected may have a negative lot delta;
//! Reconciled is not a new actual financial fill. No counts are reduced here.

use super::{ArraySchema, codes, optional, schema};
use quantbt_domain::ids::CurrencyId;
use quantbt_engine::orders::execution_v1::*;

const IDS: &[&str] = &[
    "report_id",
    "order_id",
    "task_id",
    "command_id",
    "revision_id",
    "execution_detail_watermark",
];
const KEYS: &[&str] = &["symbol", "account"];
const TIMES: &[&str] = &["economic_at", "available_at", "received_at"];
const QUANTITIES: &[&str] = &[
    "accepted_count",
    "filled_count",
    "working_count",
    "terminal_unfilled_count",
    "actual_fill_lots",
];
const CODES: &[&str] = &["report_kind", "liquidity_role"];

#[derive(Default)]
pub(super) struct ReportColumns {
    pub ids: Vec<u64>,
    pub ids_valid: Vec<bool>,
    pub keys: Vec<u32>,
    pub keys_valid: Vec<bool>,
    pub times: Vec<i64>,
    pub quantities: Vec<i64>,
    pub quantities_valid: Vec<bool>,
    pub fill_delta_lots: Vec<i64>,
    pub fill_price_ticks: Vec<i64>,
    pub fill_price_valid: Vec<bool>,
    pub codes: Vec<u8>,
    pub codes_valid: Vec<bool>,
    pub sides: Vec<i8>,
    pub sides_valid: Vec<bool>,
    pub fee_report_ids: Vec<u64>,
    pub fee_currencies: Vec<u32>,
    pub fee_counts: Vec<i64>,
    pub reasons: Vec<Option<&'static str>>,
}

struct ReportRow<'a> {
    ids: [Option<u64>; 6],
    keys: [Option<u32>; 2],
    times: [i64; 3],
    quantities: Option<OrderReportQuantitiesV1>,
    fill_delta_lots: i64,
    fill_price_ticks: Option<i64>,
    kind: OrderReportKindV1,
    role: Option<OrderLiquidityRoleV1>,
    side: Option<i8>,
    fees: &'a [(CurrencyId, i64)],
    reason: Option<&'static str>,
}

// Audit and received records share metadata, but only the owner supplies which
// received absolute quantities are known. Never reconstruct them from deltas.
macro_rules! report_row {
    ($row:ident, $quantities:expr) => {
        ReportRow {
            ids: [
                Some($row.report_id),
                Some($row.order_id),
                $row.task_id,
                Some($row.command_id),
                Some($row.revision_id),
                $row.execution_detail_watermark,
            ],
            keys: [$row.symbol, $row.account.map(|a| a.0)],
            times: [$row.economic_at, $row.available_at, $row.received_at],
            quantities: $quantities,
            fill_delta_lots: $row.fill_delta_lots,
            fill_price_ticks: $row.fill_price_ticks,
            kind: $row.kind,
            role: $row.liquidity_role,
            side: $row.side,
            fees: &$row.fees,
            reason: $row.reason,
        }
    };
}

impl ReportColumns {
    pub fn audit(rows: &[OrderReportV1]) -> Self {
        let mut result = Self::default();
        for row in rows {
            result.push(report_row!(
                row,
                Some(OrderReportQuantitiesV1 {
                    accepted_count: row.accepted_count,
                    filled_count: row.filled_count,
                    working_count: row.working_count,
                    terminal_unfilled_count: row.terminal_unfilled_count,
                    actual_fill_lots: row.actual_fill_lots,
                })
            ));
        }
        result
    }

    pub fn received(rows: &[ReceivedOrderReportV1]) -> Self {
        let mut result = Self::default();
        for row in rows {
            result.push(report_row!(row, row.known_quantities));
        }
        result
    }

    fn push(&mut self, row: ReportRow<'_>) {
        for id in row.ids {
            optional(&mut self.ids, &mut self.ids_valid, id);
        }
        for key in row.keys {
            optional(&mut self.keys, &mut self.keys_valid, key);
        }
        self.times.extend(row.times);
        let quantities = row.quantities.map(|q| {
            [
                q.accepted_count,
                q.filled_count,
                q.working_count,
                q.terminal_unfilled_count,
                q.actual_fill_lots,
            ]
        });
        for column in 0..QUANTITIES.len() {
            optional(
                &mut self.quantities,
                &mut self.quantities_valid,
                quantities.map(|q| q[column]),
            );
        }
        self.fill_delta_lots.push(row.fill_delta_lots);
        optional(
            &mut self.fill_price_ticks,
            &mut self.fill_price_valid,
            row.fill_price_ticks,
        );
        for code in [
            Some(codes::report_kind(row.kind)),
            row.role.map(codes::role),
        ] {
            optional(&mut self.codes, &mut self.codes_valid, code);
        }
        optional(&mut self.sides, &mut self.sides_valid, row.side);
        for (currency, count) in row.fees {
            self.fee_report_ids
                .push(row.ids[0].expect("report identity"));
            self.fee_currencies.push(u32::from(currency.0));
            self.fee_counts.push(*count);
        }
        self.reasons.push(row.reason);
    }
}

pub(super) fn schemas(prefix: &str) -> Vec<ArraySchema> {
    [
        ("ids", "uint64", IDS),
        ("ids_valid", "bool", IDS),
        ("keys", "uint32", KEYS),
        ("keys_valid", "bool", KEYS),
        ("times", "int64", TIMES),
        ("quantities", "int64", QUANTITIES),
        ("quantities_valid", "bool", QUANTITIES),
        ("fill_delta_lots", "int64", &["fill_delta_lots"]),
        ("fill_price_ticks", "int64", &["fill_price_ticks"]),
        ("fill_price_valid", "bool", &["fill_price_ticks"]),
        ("codes", "uint8", CODES),
        ("codes_valid", "bool", CODES),
        ("sides", "int8", &["side"]),
        ("sides_valid", "bool", &["side"]),
        ("fee_report_ids", "uint64", &["report_id"]),
        ("fee_currencies", "uint32", &["currency"]),
        ("fee_counts", "int64", &["count"]),
    ]
    .into_iter()
    .map(|(name, dtype, columns)| schema(&format!("{prefix}_{name}"), dtype, columns))
    .collect()
}
