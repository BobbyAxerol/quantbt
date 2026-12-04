//! Received source facts only: no available/consumed execution overlay getter.
use super::{ArraySchema, schema};

pub(super) fn schemas() -> Vec<ArraySchema> {
    vec![
        schema(
            "known_liquidity_keys",
            "uint64",
            &["symbol", "epoch", "sequence"],
        ),
        schema("known_liquidity_sides", "int8", &["side"]),
        schema(
            "known_liquidity_values",
            "int64",
            &["price_ticks", "displayed_lots", "available_at"],
        ),
        schema("known_liquidity_valid", "bool", &["valid"]),
    ]
}
