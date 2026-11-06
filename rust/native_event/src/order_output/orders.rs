//! Current-request identity and terms do not imply acceptance. Lifecycle counts
//! are copied independently, in their native demand unit (lots or quote budget).
//! `order_ids` u64/6, `order_keys` u32/2, `order_quantities` i64/8,
//! `order_terms` i64/2, `order_times` i64/4, `order_codes` u8/6,
//! `order_sides` i8/1 and `order_flags` bool/2. Column order is in schemas().
//! Quantity values outside i64 are masked. Reserve IDs u64/2 identify order and
//! reservation; each reserve currency u32/1 and count i64/1 is a native amount,
//! not a leaves quantity. Original submitted requests/times remain in commands.

use super::{ArraySchema, codes, narrow, optional, schema};
use quantbt_engine::orders::{execution_v1::*, lifecycle_v1::LifecycleV1};

const IDS: &[&str] = &[
    "order_id",
    "task_id",
    "revision_id",
    "reservation_id",
    "pending_command_id",
    "terminal_economic_ordinal",
];
const QUANTITIES: &[&str] = &[
    "original_total",
    "accepted_total",
    "filled",
    "leaves",
    "working",
    "pending_submission",
    "terminal_remainder",
    "actual_fill_lots",
];
const TIMES: &[&str] = &[
    "expires_at",
    "terminal_economic_at",
    "terminal_available_at",
    "terminal_received_at",
];
const CODES: &[&str] = &[
    "demand_unit",
    "style",
    "tif",
    "lifecycle",
    "pending_action",
    "terminal_reason",
];

#[derive(Default)]
pub(super) struct OrderColumns {
    pub ids: Vec<u64>,
    pub ids_valid: Vec<bool>,
    pub keys: Vec<u32>,
    pub quantities: Vec<i64>,
    pub quantities_valid: Vec<bool>,
    pub terms: Vec<i64>,
    pub terms_valid: Vec<bool>,
    pub times: Vec<i64>,
    pub times_valid: Vec<bool>,
    pub codes: Vec<u8>,
    pub codes_valid: Vec<bool>,
    pub sides: Vec<i8>,
    pub flags: Vec<bool>,
    pub reserve_ids: Vec<u64>,
    pub reserve_ids_valid: Vec<bool>,
    pub reserve_currencies: Vec<u32>,
    pub reserve_counts: Vec<i64>,
}

impl OrderColumns {
    pub fn adapt(rows: &[OrderFinalObservationV1]) -> Self {
        let mut result = Self::default();
        for row in rows {
            let place = &row.current_request;
            let terminal = match row.lifecycle {
                LifecycleV1::Terminal(state) => Some(state),
                _ => None,
            };
            let (pending, pending_id) = codes::pending(row.pending_action);
            for id in [
                Some(place.order_id),
                Some(place.task_id),
                Some(place.revision_id),
                row.reservation_id,
                pending_id,
                terminal.and_then(|t| t.economic_ordinal.map(|id| id.0)),
            ] {
                optional(&mut result.ids, &mut result.ids_valid, id);
            }
            result.keys.extend([place.account.0, place.symbol]);
            let quantities = row.quantities;
            for count in [
                quantities.original_total,
                quantities.accepted_total,
                quantities.filled,
                quantities.leaves,
                quantities.working,
                quantities.pending_submission,
                quantities.terminal_remainder,
            ] {
                narrow(
                    &mut result.quantities,
                    &mut result.quantities_valid,
                    i128::from(count),
                );
            }
            result.quantities.push(row.actual_fill_lots);
            result.quantities_valid.push(true);
            let (demand, count) = codes::demand(place.demand);
            let (style, price) = codes::style(place.style);
            let (tif, expires) = codes::tif(place.tif);
            for term in [Some(count), price] {
                optional(&mut result.terms, &mut result.terms_valid, term);
            }
            for time in [
                expires,
                terminal.map(|t| t.times.economic.0),
                terminal.map(|t| t.times.available.0),
                terminal.map(|t| t.times.received.0),
            ] {
                optional(&mut result.times, &mut result.times_valid, time);
            }
            for code in [
                Some(demand),
                Some(style),
                Some(tif),
                Some(codes::lifecycle(row.lifecycle)),
                Some(pending),
                terminal.map(|t| codes::terminal(t.reason)),
            ] {
                optional(&mut result.codes, &mut result.codes_valid, code);
            }
            result.sides.push(place.side);
            result.flags.extend([place.reduce_only, place.post_only]);
            for amount in &row.reserved_resources {
                for id in [Some(place.order_id), row.reservation_id] {
                    optional(&mut result.reserve_ids, &mut result.reserve_ids_valid, id);
                }
                result.reserve_currencies.push(u32::from(amount.currency.0));
                result.reserve_counts.push(amount.count);
            }
        }
        result
    }
}

pub(super) fn schemas() -> Vec<ArraySchema> {
    vec![
        schema("order_ids", "uint64", IDS),
        schema("order_ids_valid", "bool", IDS),
        schema("order_keys", "uint32", &["account", "symbol"]),
        schema("order_quantities", "int64", QUANTITIES),
        schema("order_quantities_valid", "bool", QUANTITIES),
        schema("order_terms", "int64", &["demand_count", "price_ticks"]),
        schema(
            "order_terms_valid",
            "bool",
            &["demand_count", "price_ticks"],
        ),
        schema("order_times", "int64", TIMES),
        schema("order_times_valid", "bool", TIMES),
        schema("order_codes", "uint8", CODES),
        schema("order_codes_valid", "bool", CODES),
        schema("order_sides", "int8", &["side"]),
        schema("order_flags", "bool", &["reduce_only", "post_only"]),
        schema("reserve_ids", "uint64", &["order_id", "reservation_id"]),
        schema("reserve_ids_valid", "bool", &["order_id", "reservation_id"]),
        schema("reserve_currencies", "uint32", &["currency"]),
        schema("reserve_counts", "int64", &["count"]),
    ]
}
