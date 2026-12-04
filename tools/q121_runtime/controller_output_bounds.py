"""Complete declared layouts; resource envelopes are not completion proofs."""
from dataclasses import asdict, replace

from .controller_output_inventory import authenticate_request, inventory
from .limited165.actual_domains import domain, fixed
from .limited165.combined_output import CombinedCounts, build_combined_layout
from .limited165.wire_capture import object_layout
from .limited165.wire_schema import Layout, measure, validate_roster, wire_bounds


def controller_layout(rows):
    integer = Layout("int", maximum=64)
    optional = replace(integer, nullable=True)
    audit = object_layout(**{name: integer for name in ("bar_id", "source_event_id", "source_economic_at",
        "committed_at", "requested_lots", "actual_fill_lots", "actual_position_lots")},
        order_id=optional, reason=Layout("str", maximum=14, nullable=True),
        average_entry=Layout("float"), stop_ticks=optional, take_ticks=optional,
        raw_stop_numerator=Layout("int", maximum=128, nullable=True),
        raw_take_numerator=Layout("int", maximum=128, nullable=True),
        level_denominator=Layout("int", maximum=128, nullable=True),
        ambiguous=Layout("bool"), status=Layout("str", maximum=32))
    return object_layout(schema_version=Layout("int", maximum=32), product=Layout("str", maximum=40),
        policy_id=integer, account=Layout("int", maximum=32), symbol=Layout("int", maximum=32),
        instrument=Layout("int", maximum=32), budget_count=integer, bar_id=optional,
        actual_position_lots=integer, average_entry=Layout("float"), pending_order_id=optional,
        residual_exit_latched=Layout("bool"), audit_dropped=integer,
        audit_detail_status=Layout("str", maximum=24), timing=Layout("str", maximum=64),
        entry_basis=Layout("str", maximum=80), audit=Layout("list", item=audit, maximum=rows))


def declared_layout(case_id, envelope, *, metadata=None):
    inv = inventory()
    identity = authenticate_request(case_id, envelope)
    r, b = envelope.financial, envelope.financial.order_bundle
    opens = sum(e.kind == "ta_bar_open_v1" for e in r.carry_bundle.events)
    ranges = sum(e.kind == "ta_bar_range_v1" for e in r.carry_bundle.events)
    # Each open can close then enter; one range stages at most one exit IOC.
    orders = 2 * opens + ranges
    reports = orders * b.profile.maximum_reports_per_order
    c = CombinedCounts(orders, orders, orders, reports, r.maximum_operations,
        r.maximum_operations * len(r.currencies) * 7, 0, 0, 0, 0, 0, 0,
        len(r.currencies), len(b.instruments), len(r.instruments), r.observation_plan.maximum_snapshots)
    old = build_combined_layout(c, metadata=Layout("unknown") if metadata is None else domain(metadata),
                                risk=Layout("null"))
    fields = dict(old.native.fields)
    of = dict(fields["order_execution"].fields)
    for name in ("algorithms", "packages", "liquidity", "business_responses", "report_frontiers"):
        of[name] = Layout("null")
    # Both maker/taker fee definitions are emitted even though an IOC uses taker.
    fee_rules = sum(len(v.maker_fees) + len(v.taker_fees) for v in b.instruments)
    for name, width in (("instrument_fee_symbols", 1), ("instrument_fee_currencies", 1),
            ("instrument_fee_codes", 2), ("instrument_fee_counts", 2),
            ("instrument_fee_counts_valid", 2), ("instrument_fee_rate_scales", 1)):
        of[name] = replace(of[name], shape=(fee_rules * width,))
    of["fee_rate_exact"] = Layout("list", maximum=fee_rules, item=Layout("str", maximum=32))
    for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts"):
        of[name] = replace(of[name], shape=(reports * fee_rules,))
    fields["order_execution"] = replace(fields["order_execution"], fields=tuple(sorted(of.items())))
    fields["bar_controller"] = controller_layout(5 * opens + 2 * ranges if r.retention == "audit" else 0)
    for name, rows, width in (("carry_trace", r.carry_bundle.maximum_events, 9),
            ("fx_validity_metadata", len(r.currencies) + len(r.instruments), 5),
            ("fx_validity_ids", len(r.currencies) + len(r.instruments), 4),
            ("risk_unit_keys", 0, 1), ("risk_unit_values", 0, 1), ("risk_unit_valid", 0, 1)):
        fields[name] = replace(fields[name], shape=(rows * width,))
    native = replace(old.native, fields=tuple(sorted(fields.items())))
    validate_roster(native, inv)
    validate_roster(old.history, inv)
    root = object_layout(native=native, metadata=old.metadata, observation_history=old.history,
        exception=Layout("null"), capture_errors=fixed(()))
    return root, dict(request_sha256=identity, counts=asdict(c), controller_rows=5 * opens + 2 * ranges,
        counts_are_conservative_declarations=True, successful_completion_bound=False,
        risk_summary="ABSENT_REQUEST_RISK_NONE_NOT_ORDER_PREFLIGHT_RISK", source_files=inv["source_files"])


def field_breakdown(root):
    result = []
    def visit(node, path):
        row = measure(node)
        result.append(dict(path=path, kind=node.kind, shape=list(node.shape), maximum=node.maximum,
            declared=None if row is None else dict(json_compact=row[0], array_bytes=row[2],
                npy_bytes=row[3], array_count=row[4], depth=row[5])))
        for name, child in node.fields:
            visit(child, path + "." + name)
        if node.item is not None:
            visit(node.item, path + "[]")
    visit(root, "result")
    return result


def certificate(case_id, envelope, *, metadata=None):
    root, proof = declared_layout(case_id, envelope, metadata=metadata)
    return dict(schema="quantbt.controller_output.certificate.v1", case_id=case_id, status="HELD",
        actual_source_certified=False, complete_output_bound=False, native_execution_authorized=False,
        proof=proof, declared_wire=wire_bounds(root, header_mode="indent2_v1"), fields=field_breakdown(root),
        unresolved=["successful scheduler/account/history completion rather than input/retention caps",
            "generated dispatch/carry trace and posting induction for exact active branches",
            "exact metadata/public-report domains when not supplied and source-reconciled",
            "full native partial/error traceback and exception-attribute closure",
            "complete financial/public JSON projection bounds"],
        error_policy=dict(known_native_valueerror="REQUIRES_SOURCE_CLOSED_MESSAGE_AND_TRACEBACK",
            arbitrary_python_chain_or_attributes="UNSUPPORTED_RETAIN_NO_PASS",
            io_oom_interruption="UNCERTIFIED_PRESERVE_INTENT_AND_CAPTURE_FAILURE"))
