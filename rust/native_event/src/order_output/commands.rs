//! Submitted command facts, not inferred acceptance. `command_ids` u64/4,
//! keys u32/2, times i64/2, counts i64/2, codes u8/4, side i8/1, flags bool/2;
//! every group has a matching validity mask. Cancel/amend account, task, symbol,
//! side and place-only terms remain unavailable rather than joined to later
//! order state. For amend, price=None means unchanged, not a market request.

use super::{ArraySchema, codes, optional, schema};
use quantbt_engine::orders::execution_v1::*;

const IDS: &[&str] = &["command_id", "order_id", "task_id", "revision_id"];
const KEYS: &[&str] = &["account", "symbol"];
const TIMES: &[&str] = &["requested_at", "expires_at"];
const COUNTS: &[&str] = &["demand_count", "price_ticks"];
const CODES: &[&str] = &["command_kind", "demand_unit", "style", "tif"];
const FLAGS: &[&str] = &["reduce_only", "post_only"];

#[derive(Default)]
pub(super) struct CommandColumns {
    pub ids: Vec<u64>,
    pub ids_valid: Vec<bool>,
    pub keys: Vec<u32>,
    pub keys_valid: Vec<bool>,
    pub times: Vec<i64>,
    pub times_valid: Vec<bool>,
    pub counts: Vec<i64>,
    pub counts_valid: Vec<bool>,
    pub codes: Vec<u8>,
    pub codes_valid: Vec<bool>,
    pub sides: Vec<i8>,
    pub sides_valid: Vec<bool>,
    pub flags: Vec<bool>,
    pub flags_valid: Vec<bool>,
    pub early_rejections: Vec<Option<&'static str>>,
}

impl CommandColumns {
    pub fn adapt(rows: &[OrderCommandObservationV1]) -> Self {
        let mut result = Self::default();
        for row in rows {
            let (kind, order_id, place, revision, demand, price) = match &row.command.kind {
                OrderCommandKindV1::Place(place) => (
                    0,
                    place.order_id,
                    Some(place),
                    Some(place.revision_id),
                    Some(place.demand),
                    codes::style(place.style).1,
                ),
                OrderCommandKindV1::Cancel { order_id } => (1, *order_id, None, None, None, None),
                OrderCommandKindV1::Amend {
                    order_id,
                    revision_id,
                    total,
                    price_ticks,
                } => (
                    2,
                    *order_id,
                    None,
                    Some(*revision_id),
                    Some(*total),
                    *price_ticks,
                ),
            };
            for id in [
                Some(row.command.command_id),
                Some(order_id),
                place.map(|p| p.task_id),
                revision,
            ] {
                optional(&mut result.ids, &mut result.ids_valid, id);
            }
            for key in [place.map(|p| p.account.0), place.map(|p| p.symbol)] {
                optional(&mut result.keys, &mut result.keys_valid, key);
            }
            for time in [
                Some(row.requested_at),
                place.and_then(|p| codes::tif(p.tif).1),
            ] {
                optional(&mut result.times, &mut result.times_valid, time);
            }
            for count in [demand.map(|d| codes::demand(d).1), price] {
                optional(&mut result.counts, &mut result.counts_valid, count);
            }
            for code in [
                Some(kind),
                demand.map(|d| codes::demand(d).0),
                place.map(|p| codes::style(p.style).0),
                place.map(|p| codes::tif(p.tif).0),
            ] {
                optional(&mut result.codes, &mut result.codes_valid, code);
            }
            optional(
                &mut result.sides,
                &mut result.sides_valid,
                place.map(|p| p.side),
            );
            for flag in [place.map(|p| p.reduce_only), place.map(|p| p.post_only)] {
                optional(&mut result.flags, &mut result.flags_valid, flag);
            }
            result.early_rejections.push(row.early_rejection);
        }
        result
    }
}

pub(super) fn schemas() -> Vec<ArraySchema> {
    vec![
        schema("command_ids", "uint64", IDS),
        schema("command_ids_valid", "bool", IDS),
        schema("command_keys", "uint32", KEYS),
        schema("command_keys_valid", "bool", KEYS),
        schema("command_times", "int64", TIMES),
        schema("command_times_valid", "bool", TIMES),
        schema("command_counts", "int64", COUNTS),
        schema("command_counts_valid", "bool", COUNTS),
        schema("command_codes", "uint8", CODES),
        schema("command_codes_valid", "bool", CODES),
        schema("command_sides", "int8", &["side"]),
        schema("command_sides_valid", "bool", &["side"]),
        schema("command_flags", "bool", FLAGS),
        schema("command_flags_valid", "bool", FLAGS),
    ]
}
