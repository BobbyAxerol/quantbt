"""Explicit public output dimension tables for the U03 comparator."""
from types import MappingProxyType


def _layouts():
    result = {}
    def add(name, dtype, columns):
        result[name] = (dtype, tuple(columns.split()))
    def paired(prefix, names):
        for name, dtype, columns in names:
            add(prefix + name, dtype, columns)
            add(prefix + name + "_valid", "bool", columns)
    paired("command_", (
        ("ids", "uint64", "command_id order_id task_id revision_id"),
        ("keys", "uint32", "account symbol"), ("times", "int64", "requested_at expires_at"),
        ("counts", "int64", "demand_count price_ticks"), ("codes", "uint8", "command_kind demand_unit style tif"),
        ("sides", "int8", "side"), ("flags", "bool", "reduce_only post_only")))
    paired("order_", (("ids", "uint64", "order_id task_id revision_id reservation_id pending_command_id terminal_economic_ordinal"),
        ("quantities", "int64", "original_total accepted_total filled leaves working pending_submission terminal_remainder actual_fill_lots"),
        ("terms", "int64", "demand_count price_ticks"),
        ("times", "int64", "expires_at terminal_economic_at terminal_available_at terminal_received_at"),
        ("codes", "uint8", "demand_unit style tif lifecycle pending_action terminal_reason")))
    add("order_keys", "uint32", "account symbol")
    add("order_sides", "int8", "side")
    add("order_flags", "bool", "reduce_only post_only")
    paired("reserve_", (("ids", "uint64", "order_id reservation_id"),))
    add("reserve_currencies", "uint32", "currency")
    add("reserve_counts", "int64", "count")
    for prefix in ("report_", "received_report_"):
        paired(prefix, (("ids", "uint64", "report_id order_id task_id command_id revision_id execution_detail_watermark"),
            ("keys", "uint32", "symbol account"),
            ("quantities", "int64", "accepted_count filled_count working_count terminal_unfilled_count actual_fill_lots"),
            ("codes", "uint8", "report_kind liquidity_role"), ("sides", "int8", "side")))
        for name, dtype, columns in (("times", "int64", "economic_at available_at received_at"),
            ("fill_delta_lots", "int64", "fill_delta_lots"), ("fill_price_ticks", "int64", "fill_price_ticks"),
            ("fill_price_valid", "bool", "fill_price_ticks"), ("fee_report_ids", "uint64", "report_id"),
            ("fee_currencies", "uint32", "currency"), ("fee_counts", "int64", "count")):
            add(prefix + name, dtype, columns)
    for prefix in ("account_", "received_account_"):
        add(prefix + "report_ids", "uint64", "report_id source_event_id")
        add(prefix + "report_times", "int64", "economic_at available_at received_at")
        add(prefix + "operation_ptr", "uint64", "offset")
        add(prefix + "operation_ids", "uint64", "operation_id")
    add("account_report_delivered", "bool", "delivered")
    for name, dtype, columns in (
        ("instrument_revisions", "uint64", "definition_revision"),
        ("instrument_keys", "uint32", "symbol base quote instrument"),
        ("instrument_keys_valid", "bool", "symbol base quote instrument"),
        ("instrument_kinds", "uint8", "instrument_kind"),
        ("instrument_counts", "int64", "minimum_lots maximum_lots minimum_quote_notional_count lower_price_ticks upper_price_ticks"),
        ("instrument_counts_valid", "bool", "minimum_lots maximum_lots minimum_quote_notional_count lower_price_ticks upper_price_ticks"),
        ("instrument_quantum_coefficients", "int64", "price_quantum quantity_quantum"),
        ("instrument_quantum_valid", "bool", "price_quantum quantity_quantum"),
        ("instrument_quantum_scales", "uint32", "price_quantum quantity_quantum"),
        ("instrument_fee_symbols", "uint32", "symbol"), ("instrument_fee_currencies", "uint32", "currency"),
        ("instrument_fee_codes", "uint8", "liquidity_role fee_basis"),
        ("instrument_fee_counts", "int64", "rate_coefficient minimum_count"),
        ("instrument_fee_counts_valid", "bool", "rate_coefficient minimum_count"),
        ("instrument_fee_rate_scales", "uint32", "rate_scale"),
        ("definition_keys", "uint32", "symbol"), ("definition_ids", "uint64", "definition_revision"),
        ("definition_times", "int64", "effective_at available_at"),
        ("definition_tick_multiples", "int64", "price_tick_multiple"),
        ("report_definitions", "uint64", "report_id definition_revision"),
        ("fee_volume_keys", "uint32", "account currency"), ("fee_volume_counts", "int64", "committed_gross_quote_count"),
        ("known_balance_keys", "uint32", "account currency"),
        ("known_balance_counts", "int64", "available reserved locked principal interest receivable payable"),
        ("known_balance_valid", "bool", "available reserved locked principal interest receivable payable"),
        ("known_position_keys", "uint32", "account instrument"), ("known_position_lots", "int64", "lots"),
        ("known_position_valid", "bool", "lots"),
        ("known_position_side_keys", "uint32", "account instrument position_side"),
        ("known_position_side_lots", "int64", "lots"),
        ("known_position_side_valid", "bool", "lots"),
        ("known_liquidity_keys", "uint64", "symbol epoch sequence"),
        ("known_liquidity_sides", "int8", "side"),
        ("known_liquidity_values", "int64", "price_ticks displayed_lots available_at"),
        ("known_liquidity_valid", "bool", "valid")):
        add(name, dtype, columns)
    return MappingProxyType(result)


ORDER_LAYOUTS = _layouts()
PACKAGE_LAYOUTS = MappingProxyType({name: (dtype, tuple(columns.split())) for name, dtype, columns in (
    ("package_ids", "uint64", "package_id profile_revision account"),
    ("package_values", "int64", "starts_at deadline_at as_of target_units actual_matched_units known_matched_units steps trace_dropped actor_at physical_observed_at adverse_completion_paths rejected_completion_paths"),
    ("package_flags", "bool", "quantity_complete lifecycle_complete sweep_complete sweep_specified stopped failed pending_atomic actor_at_valid physical_observed_at_valid"),
    ("package_risk", "float64", "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"),
    ("package_risk_valid", "bool", "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"),
    ("leg_ids", "uint64", "package_id node_id"),
    ("leg_values", "int64", "requested_count actual_filled_count actual_fill_lots working_count pending_count terminal_count attempts allocated_resource_count"),
    ("balance_ids", "uint64", "package_id account currency"),
    ("balance_counts", "int64", "available reserved locked principal interest receivable payable"),
    ("trace_ids", "uint64", "package_id node_id order_id"), ("trace_valid", "bool", "package_id node_id order_id"),
    ("trace_values", "int64", "at count"),
    ("mandate_ids", "uint64", "factor_id factor_unit_code risk_currency"),
    ("mandate_values", "float64", "target tolerance exposure_per_lot"),
    ("mandate_clocks", "int64", "factor_economic_at factor_available_at maximum_age_ns"),
    ("mandate_valid", "bool", "has_hedge_mandate"),
    ("match_ids", "uint64", "package_id source_event_id quote_id"),
    ("match_valid", "bool", "package_id source_event_id quote_id"),
    ("match_values", "int64", "actual_units economic_at available_at"))})

HISTORY_LAYOUTS = MappingProxyType({name: (dtype, width) for name, dtype, width in (
    ("clocks", "int64", 4), ("identities", "uint64", 3), ("kinds", "uint8", 1),
    ("nav", "float64", 1), ("valid", "bool", 1), ("account_offsets", "int64", 1),
    ("account_ids", "uint32", 1), ("account_nav", "float64", 1), ("account_valid", "bool", 1),
    ("wallet_offsets", "int64", 1), ("wallet_keys", "uint32", 2), ("wallet_counts", "int64", 7),
    ("position_offsets", "int64", 1), ("position_keys", "uint32", 2), ("position_lots", "int64", 1),
    ("position_basis", "float64", 1), ("position_value", "float64", 1), ("position_valid", "bool", 1),
    ("price_offsets", "int64", 1), ("price_keys", "uint32", 2), ("price_clocks", "int64", 3),
    ("price_revisions", "uint64", 1), ("price_values", "float64", 1), ("flow_counts", "uint64", 1))})

NATIVE_LAYOUTS = MappingProxyType({name: (dtype, width) for name, dtype, width in (
    ("balance_keys", "uint32", 2), ("balance_counts", "int64", 7), ("position_keys", "uint32", 2),
    ("position_lots", "int64", 1), ("position_basis", "float64", 1), ("position_realized_counts", "int64", 1),
    ("posting_metadata", "int64", 7), ("posting_counts", "int64", 2), ("capital_flows", "int64", 6),
    ("account_ids", "uint32", 1), ("account_nav", "float64", 1), ("account_nav_valid", "bool", 1),
    ("position_posting_keys", "int64", 6), ("position_posting_lots", "int64", 2),
    ("position_posting_basis", "float64", 2), ("reservation_metadata", "int64", 4),
    ("reservation_metadata_u64", "uint64", 4), ("reservation_resources", "int64", 3),
    ("liquidity_counts", "int64", 5), ("transfer_claims", "int64", 5),
    ("carry_trace", "int64", 9), ("carry_liquidity", "int64", 10),
    ("product_trace_metadata", "int64", 10), ("product_trace_basis", "float64", 2),
    ("product_pending_claims", "int64", 8), ("product_basis_keys", "uint32", 2),
    ("product_trade_basis", "float64", 1), ("product_risk_metadata", "int64", 3),
    ("product_risk_values", "float64", 2), ("product_risk_valid", "bool", 1),
    ("product_profile_metadata", "int64", 9), ("product_profile_strike", "float64", 1),
    ("product_scenario_ids", "uint64", 1), ("product_scenario_values", "float64", 1),
    ("product_scenario_valid", "bool", 1), ("risk_unit_keys", "uint32", 1),
    ("risk_unit_values", "float64", 8), ("risk_unit_valid", "bool", 8))})

NATIVE_EXACT = "schema_version accepted_operations duplicate_operations posting_count audit_posting_rows last_committed_operation status valuation_issues risk_discrepancies carry_visited carry_observations carry_shortfalls carry_rejected carry_pending_events lifecycle_status carry_outstanding product_status product_risk_as_of product_risk_event_id withdrawable_status available_margin_status".split()
ORDER_EXACT = "schema_version profile_revision report_mode_code report_mode maximum_orders maximum_reports_per_order maximum_commands_per_callback submit_latency_ns cancel_latency_ns amend_latency_ns feedback_latency_ns command_count order_count instrument_count report_count original_fill_count correction_count rejected_count callback_failed reports_available account_report_count delivered_account_report_count command_early_rejections report_reasons definition_aliases enum_schema".split()
PACKAGE_EXACT = "schema_version audit_available policies loci reasons adverse_status leg_dispositions leg_units trace_kinds trace_reasons".split()
DECISION_EXACT = "schema_version decision_id event_id received_at delivered_financial_reports received_report_count received_report_reasons enum_schema".split()
