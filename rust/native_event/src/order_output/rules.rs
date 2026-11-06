use super::{ArraySchema, schema};
use quantbt_engine::orders::execution_v1::OrderExecutionOutputV1;

pub(super) struct RuleColumns {
    pub definition_keys: Vec<u32>,
    pub definition_ids: Vec<u64>,
    pub definition_times: Vec<i64>,
    pub definition_tick_multiples: Vec<i64>,
    pub definition_aliases: Vec<String>,
    pub report_definitions: Option<Vec<u64>>,
    pub fee_volume_keys: Vec<u32>,
    pub fee_volume_counts: Vec<i64>,
}

impl RuleColumns {
    pub fn adapt(output: &OrderExecutionOutputV1) -> Self {
        let mut result = Self {
            definition_keys: Vec::new(),
            definition_ids: Vec::new(),
            definition_times: Vec::new(),
            definition_tick_multiples: Vec::new(),
            definition_aliases: Vec::new(),
            fee_volume_keys: Vec::new(),
            fee_volume_counts: Vec::new(),
            report_definitions: output
                .report_definitions
                .as_ref()
                .map(|rows| rows.iter().flat_map(|&(r, d)| [r, d]).collect()),
        };
        for (definition, tick) in &output.definition_history {
            result.definition_keys.push(definition.binding.symbol);
            result.definition_ids.push(definition.stamp.revision);
            result
                .definition_times
                .extend([definition.stamp.effective_at, definition.stamp.available_at]);
            result.definition_tick_multiples.push(*tick);
            result
                .definition_aliases
                .push(definition.display_alias.clone());
        }
        for (account, currency, count) in &output.fee_volumes {
            result
                .fee_volume_keys
                .extend([account.0, u32::from(currency.0)]);
            result.fee_volume_counts.push(*count);
        }
        result
    }
}

pub(super) fn schemas() -> Vec<ArraySchema> {
    vec![
        schema("definition_keys", "uint32", &["symbol"]),
        schema("definition_ids", "uint64", &["definition_revision"]),
        schema(
            "definition_times",
            "int64",
            &["effective_at", "available_at"],
        ),
        schema(
            "definition_tick_multiples",
            "int64",
            &["price_tick_multiple"],
        ),
        schema(
            "report_definitions",
            "uint64",
            &["report_id", "definition_revision"],
        ),
        schema("fee_volume_keys", "uint32", &["account", "currency"]),
        schema(
            "fee_volume_counts",
            "int64",
            &["committed_gross_quote_count"],
        ),
    ]
}
