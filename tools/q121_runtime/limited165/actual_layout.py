"""Source-derived declarations for the six static spot-buy IOC research cases.

Counts are upper bounds, NOT certificates. The parent owns their derivation,
admission, retention, exception and artifact guards. No native getters run here.
The current wire Layout cannot express heterogeneous tuples: without a parent
tuple_layout factory, the four schema getters retain explicit UNKNOWN entries.
Metadata is required because the financial transport and endpoint add fields.
"""
from collections.abc import Callable
from dataclasses import replace

from .wire_capture import CapturePlan
from .wire_schema import Layout, MaskLink, native_layout, natural, need, roster


def _object(**fields: Layout) -> Layout:
    return Layout("object", fields=tuple(sorted(fields.items())))


def _list(item: Layout, maximum: int, *, nullable: bool = False) -> Layout:
    return Layout("list", item=item, maximum=maximum, nullable=nullable)


def _strings(maximum: int, size: int, *, nullable: bool = False,
             optional_items: bool = False) -> Layout:
    return _list(Layout("str", maximum=size, nullable=optional_items), maximum,
                 nullable=nullable)


def _closed_metadata(node: Layout) -> None:
    need(type(node) is Layout and node.kind != "unknown", "closed metadata layout required")
    need(node.class_name is None, "metadata must not declare native getters")
    if node.kind in {"int", "str", "list"}:
        need(node.maximum is not None, "finite metadata domain required")
    if node.kind == "array":
        need(all(d is not None for d in node.shape), "finite metadata array required")
    for _, child in node.fields:
        _closed_metadata(child)
    if node.item is not None:
        _closed_metadata(node.item)


def _risk_summary() -> Layout:
    """risk_output::report, restricted to no risk units/paths/actions."""
    boolean = Layout("bool")
    integer = Layout("int", maximum=64)
    text = Layout("str", maximum=128)
    empty = _list(Layout("null"), 0)
    flags = _object(**{name: boolean for name in (
        "unavailable", "negative_nav", "margin_breach", "currency_shortfall",
        "borrow_recall_pending", "settlement_pending")})
    snapshot = _object(status=text, flags=flags, units=empty)
    path = _object(completed_mask=Layout("int", maximum=16),
                   completed_commitments=empty,
                   snapshot=replace(snapshot, nullable=True),
                   rejection=Layout("str", maximum=1024, nullable=True))
    planner = _object(status=text, restrict_new_risk=empty,
                      cancel_commitments=empty, ranked_action_ids=empty,
                      attempted=integer, retry_budget=integer, actions=empty)
    return replace(_object(
        schema_version=Layout("int", maximum=32), as_of=integer,
        risk_currency=Layout("int", maximum=16), actual=snapshot,
        projected=path, completion_paths=empty, adverse=empty, planner=planner,
        execution_integration_pending=boolean), nullable=True)


def build_layout(
    *,
    order_rows: int,
    report_rows: int,
    trace_rows: int,
    posting_rows: int,
    carry_rows: int,
    retained_levels: int,
    definition_rows: int,
    metadata: Layout,
    account_rows: int = 1,
    currency_rows: int = 2,
    instrument_rows: int = 1,
    fee_rule_rows: int = 1,
    account_report_rows: int,
    account_operation_rows: int,
    valuation_issue_rows: int,
    fx_validity_rows: int | None = None,
    tuple_layout: Callable[[tuple[Layout, ...]], Layout] | None = None,
) -> CapturePlan:
    """Declare complete public rosters, with flat upper shapes from Rust.

    Scope: audit retention, one place command per spot-buy IOC, no opening
    positions/reservations/claims, no capital flows, packages, algorithms,
    product/risk rows or observation plan. Queue detail is retained but empty.
    account_report_rows counts retained reports; account_operation_rows counts
    their total operation-ID occurrences (not merely unique operations).
    trace_rows bounds carry_trace rows; carry_rows bounds visited carry events.
    fx_validity_rows bounds final FX-validity state entries, not carry traces;
    its default carry_rows is deliberately conservative, not invalid-only.
    fee_rule_rows counts maker AND taker fee rules across all bindings.

    Metadata must match the chosen financial result adapter exactly, including
    transport/endpoint/family extras if present. It is nullable for partials.
    tuple_layout is an optional parent-owned extension for heterogeneous tuples;
    it must also be supported by wire measurement, capture and readback. Without
    it, schema getters remain UNKNOWN and preflight correctly holds admission.
    """
    counts = dict(order_rows=order_rows, report_rows=report_rows,
                  trace_rows=trace_rows, posting_rows=posting_rows,
                  carry_rows=carry_rows, retained_levels=retained_levels,
                  definition_rows=definition_rows, account_rows=account_rows,
                  currency_rows=currency_rows, instrument_rows=instrument_rows,
                  fee_rule_rows=fee_rule_rows, account_report_rows=account_report_rows,
                  account_operation_rows=account_operation_rows,
                  valuation_issue_rows=valuation_issue_rows)
    need(all(natural(value) for value in counts.values()), "natural layout counts required")
    if fx_validity_rows is None:
        fx_validity_rows = carry_rows
    need(natural(fx_validity_rows), "natural FX-validity count required")
    _closed_metadata(metadata)
    need(metadata.kind == "object", "financial adapter metadata mapping required")
    need(tuple_layout is None or callable(tuple_layout), "tuple layout factory required")
    declared = roster()["classes"]
    masks: list[MaskLink] = []

    def tuple_node(*items: Layout) -> Layout:
        if tuple_layout is None:
            return Layout("unknown")
        node = tuple_layout(tuple(items))
        need(type(node) is Layout and node.kind != "unknown", "closed tuple layout required")
        return node

    def array_schema(rows: int, columns: int) -> Layout:
        # ArraySchema = (String, &'static str, usize, Vec<&'static str>).
        return _list(tuple_node(Layout("str", maximum=64),
                                Layout("str", maximum=7),
                                Layout("int", maximum=64),
                                _strings(columns, 64)), rows)

    def scalars(class_name: str) -> dict[str, Layout]:
        result = {}
        scalar_types = {"u8": ("int", 8), "u32": ("int", 32),
                        "u64": ("int", 64), "usize": ("int", 64),
                        "i64": ("int", 64), "f64": ("float", None),
                        "bool": ("bool", None), "&'static str": ("str", 128)}
        for name, spec in declared[class_name]["getters"].items():
            rust_type = spec["rust_type"]
            if rust_type.startswith("Option<"):
                rust_type = rust_type[7:-1]
            if rust_type in scalar_types:
                kind, maximum = scalar_types[rust_type]
                result[name] = Layout(kind, maximum=maximum, nullable=spec["optional"])
        return result

    def arrays(class_name: str, fields: dict[str, Layout],
               groups: tuple[tuple[int, int, str], ...]) -> None:
        for rows, width, names in groups:
            size = rows * width
            need(natural(size), "flat buffer length overflow")
            for name in names.split():
                need(name not in fields, "duplicate getter layout: " + name)
                spec = declared[class_name]["getters"][name]
                need(spec["dtype"] is not None, "array getter required: " + name)
                fields[name] = Layout("array", dtype=spec["dtype"], shape=(size,),
                                      nullable=spec["optional"])

    def native(class_name: str, fields: dict[str, Layout]) -> Layout:
        spec = declared[class_name]
        need(set(fields) == set(spec["getters"]) | set(spec["methods"]),
             "incomplete actual layout roster: " + class_name)
        return native_layout(class_name, fields)

    def link(prefix: str, value: str, mask: str, width: int = 1) -> None:
        masks.append(MaskLink(prefix + "." + value, prefix + "." + mask, width))

    liquidity = scalars("LiquidityExecutionCore")
    liquidity.update(counters=_list(Layout("int", maximum=64), 6),
                     queue_counters=_list(Layout("int", maximum=64), 6),
                     counter_names=_strings(6, 32), queue_counter_names=_strings(6, 32),
                     array_schema=array_schema(8, 5))
    arrays("LiquidityExecutionCore", liquidity, (
        (retained_levels, 3, "level_keys"),
        (retained_levels, 1, "level_sides level_valid"),
        (retained_levels, 5, "level_values"),
        (0, 4, "queue_keys"), (0, 1, "queue_sides queue_valid"),
        (0, 5, "queue_values")))
    for group, width in (("keys", 3), ("sides", 1), ("values", 5)):
        link("native.order_execution.liquidity", "level_" + group, "level_valid", width)
    for group, width in (("keys", 4), ("sides", 1), ("values", 5)):
        link("native.order_execution.liquidity", "queue_" + group, "queue_valid", width)

    balance_rows = account_rows * currency_rows
    reserve_rows = order_rows * currency_rows
    fee_rows = report_rows * fee_rule_rows
    orders = scalars("OrderExecutionOutputCore")
    orders.update(packages=Layout("null"), algorithms=Layout("null"),
                  liquidity=replace(native("LiquidityExecutionCore", liquidity), nullable=True),
                  instrument_quantum_exact=_strings(2 * instrument_rows, 64),
                  fee_rate_exact=_strings(fee_rule_rows, 64),
                  definition_aliases=_strings(definition_rows, 256),
                  command_early_rejections=_strings(order_rows, 128, optional_items=True),
                  report_reasons=_strings(report_rows, 128, nullable=True, optional_items=True),
                  array_schema=array_schema(75, 8),
                  enum_schema=_list(tuple_node(Layout("str", maximum=32),
                      _list(tuple_node(Layout("int", maximum=8),
                                       Layout("str", maximum=32)), 11)), 12))
    arrays("OrderExecutionOutputCore", orders, (
        (order_rows, 4, "command_ids command_ids_valid command_codes command_codes_valid"),
        (order_rows, 2, "command_keys command_keys_valid command_times command_times_valid command_counts command_counts_valid command_flags command_flags_valid"),
        (order_rows, 1, "command_sides command_sides_valid order_sides"),
        (order_rows, 6, "order_ids order_ids_valid order_codes order_codes_valid"),
        (order_rows, 2, "order_keys order_terms order_terms_valid order_flags"),
        (order_rows, 8, "order_quantities order_quantities_valid"),
        (order_rows, 4, "order_times order_times_valid"),
        (reserve_rows, 2, "reserve_ids reserve_ids_valid"),
        (reserve_rows, 1, "reserve_currencies reserve_counts"),
        (instrument_rows, 1, "instrument_revisions instrument_kinds"),
        (instrument_rows, 4, "instrument_keys instrument_keys_valid"),
        (instrument_rows, 5, "instrument_counts instrument_counts_valid"),
        (instrument_rows, 2, "instrument_quantum_coefficients instrument_quantum_valid instrument_quantum_scales"),
        (fee_rule_rows, 1, "instrument_fee_symbols instrument_fee_currencies instrument_fee_rate_scales"),
        (fee_rule_rows, 2, "instrument_fee_codes instrument_fee_counts instrument_fee_counts_valid"),
        (report_rows, 6, "report_ids report_ids_valid"),
        (report_rows, 2, "report_keys report_keys_valid report_codes report_codes_valid report_definitions"),
        (report_rows, 3, "report_times"),
        (report_rows, 5, "report_quantities report_quantities_valid"),
        (report_rows, 1, "report_fill_delta_lots report_fill_price_ticks report_fill_price_valid report_sides report_sides_valid"),
        (fee_rows, 1, "report_fee_report_ids report_fee_currencies report_fee_counts"),
        (definition_rows, 1, "definition_keys definition_ids definition_tick_multiples"),
        (definition_rows, 2, "definition_times"),
        (balance_rows, 2, "fee_volume_keys"), (balance_rows, 1, "fee_volume_counts"),
        (account_report_rows, 2, "account_report_ids"),
        (account_report_rows, 3, "account_report_times"),
        (account_report_rows, 1, "account_report_delivered"),
        (account_report_rows + 1, 1, "account_operation_ptr"),
        (account_operation_rows, 1, "account_operation_ids")))
    for name in tuple(orders):
        if name.endswith("_valid") and name[:-6] in orders:
            link("native.order_execution", name[:-6], name)
    link("native.order_execution", "instrument_quantum_coefficients", "instrument_quantum_valid")
    link("native.order_execution", "report_fill_price_ticks", "report_fill_price_valid")

    financial = scalars("FinancialReplayOutputCore")
    financial.update(
        valuation_issues=_strings(valuation_issue_rows, 128),
        risk_discrepancies=_strings(0, 256),
        carry_outstanding=_strings(balance_rows + order_rows + 1, 1024),
        product_status=_strings(0, 128), observation_history=Layout("null"),
        order_execution=replace(native("OrderExecutionOutputCore", orders), nullable=True),
        risk_summary=_risk_summary(),
        fx_validity_schema=_list(tuple_node(Layout("str", maximum=32),
            Layout("str", maximum=7), _strings(5, 32)), 2))
    # Product risk is absent, not a guessed numeric value, even in partials.
    for name in ("product_risk_as_of", "product_risk_event_id", "product_risk_base_nav"):
        financial[name] = Layout("null")
    arrays("FinancialReplayOutputCore", financial, (
        (trace_rows, 9, "carry_trace"),
        (fx_validity_rows, 5, "fx_validity_metadata"),
        (fx_validity_rows, 4, "fx_validity_ids"),
        (balance_rows, 2, "balance_keys"),
        (balance_rows, 7, "balance_counts"),
        (balance_rows, 5, "liquidity_counts"),
        (balance_rows, 10, "carry_liquidity"),
        (posting_rows, 7, "posting_metadata"), (posting_rows, 2, "posting_counts"),
        (account_rows, 1, "account_ids account_nav account_nav_valid"),
        (order_rows, 4, "reservation_metadata reservation_metadata_u64"),
        (reserve_rows, 3, "reservation_resources"),
        (0, 1, "position_keys position_lots position_basis position_realized_counts position_posting_keys position_posting_lots position_posting_basis capital_flows transfer_claims risk_unit_keys risk_unit_values risk_unit_valid product_trace_metadata product_trace_basis product_pending_claims product_basis_keys product_trade_basis product_risk_metadata product_risk_values product_risk_valid product_profile_metadata product_profile_strike product_scenario_ids product_scenario_values product_scenario_valid")))
    link("native", "account_nav", "account_nav_valid")
    link("native", "risk_unit_values", "risk_unit_valid")
    link("native", "product_risk_values", "product_risk_valid", 2)
    link("native", "product_scenario_values", "product_scenario_valid")
    return CapturePlan(native=replace(native("FinancialReplayOutputCore", financial), nullable=True),
                       metadata=replace(metadata, nullable=True), history=Layout("null"),
                       masks=tuple(masks))
