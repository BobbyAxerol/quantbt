"""Source-pinned negative admission proof; never a synthetic financial packet."""
import ast
import json

from ..campaign164_store import json_bytes
from .requests import ROOT, build, manifest

CAP = 256*1024
ORDER = dict(order_id=0, task_id=0, revision_id=0, lifecycle="", pending_action=0,
    quantities=dict(original_total=0, accepted_total=0, filled=0, leaves=0, working=0,
                    pending_submission=0, terminal_remainder=0),
    actual_fill_lots=0, reservation_id=0, reserved_resources=[])
REQUEST = dict(order_id=0, account=0, symbol=0, side=0, style="", tif="", expires_at=0,
    demand_unit="", demand_count=0, price_ticks=0, flags=dict(reduce_only=True, post_only=True))


def _guard(tree, function, statement):
    if function is None:
        nodes = tree.body
    else:
        found = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == function]
        if len(found) != 1:
            raise ValueError("bound source function identity")
        nodes = ast.walk(found[0])
    expected = ast.dump(ast.parse(statement).body[0])
    if not any(ast.dump(node) == expected for node in nodes):
        raise ValueError("bound source projection/serializer invalidated: "+str(function))


def source_guard(root=ROOT):
    def source(name):
        return ast.parse((root/name).read_text())
    p = source("src/quantbt/backends/_order_business_reporting.py")
    for name, statement in (
        (None, f"_ORDER_FIELDS = {tuple(ORDER)!r}"),
        (None, f"_QUANTITIES = {tuple(ORDER['quantities'])!r}"),
        ("_row", "return dict(zip(names, values, strict=True))"),
        ("_frontier", 'result["orders"] = [_row(row, _ORDER_FIELDS) for row in source.orders]'),
        ("_frontier", 'row["quantities"] = _row(row["quantities"], _QUANTITIES)'),
        ("_frontier", f'result["order_requests"] = [_row(row, {tuple(REQUEST)!r}) for row in source.order_requests]'),
        ("_frontier", 'row["flags"] = _row(row["flags"], ("reduce_only", "post_only"))'),
        ("_frontier", "return _owned(result)"),
        ("business_response_report", "frontiers = None if orders.report_frontiers is None else [_frontier(row) for row in orders.report_frontiers]")):
        _guard(p, name, statement)
    _guard(source("src/quantbt/backends/financial_replay_adapter.py"), "summary",
        'report["orders"]["business_responses"] = business_response_report(orders, fidelity=self.metadata["business_response_fidelity"], include_frontiers=self.metadata.get("report_frontier_schema") is not None)')
    _guard(source("tools/q121_runtime/campaign164_store.py"), "json_bytes",
        'return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\\n").encode("utf-8")')
    c = source("tools/q121_runtime/packet_public/codec.py")
    _guard(c, "json_report_bytes", "raw = json_bytes(report)")
    _guard(c, "json_report_bytes", "cap = (2*1024**2) if public else (256*1024)")


def reduced_report():
    """Shortened noncanonical rows, not publishable financial data or expected output."""
    return dict(orders=dict(business_responses=dict(frontiers=[
        dict(orders=[ORDER]*k, order_requests=[REQUEST]*k)
        for k in range(4, 15) for _ in range(3)])))


def contradiction():
    source_guard()
    def stats(value):
        raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False)
        return len(raw.encode()), len(raw.splitlines())
    order, request = stats(ORDER), stats(REQUEST)
    if order != (355, 19) or request != (237, 16):
        raise ValueError("shortened-row lower bound invalidated")
    occurrences = 3*sum(range(4, 15))
    floor = occurrences*sum(size+10*lines for size, lines in (order, request))
    raw = json_bytes(reduced_report())
    if len(raw) < floor or floor <= CAP:
        raise ValueError("report contradiction no longer established")
    return dict(status="REJECT_FINANCIAL_JSON_CONTRACT", lower_bound_bytes=floor,
        cap_bytes=CAP, excess_at_least_bytes=floor-CAP, occurrences_each=occurrences,
        shortened_order_bytes=order[0], shortened_order_lines=order[1],
        shortened_request_bytes=request[0], shortened_request_lines=request[1],
        reduced_noncanonical_tree_bytes=len(raw), native_measured=False,
        scope="PINNED_COMPLETED_PATH_LOWER_BOUND_NOT_A_FINANCIAL_PACKET")


def count_envelope(row):
    r = build(row["case"], variant=row["variant"], retention=row["retention"]).financial
    b, c = r.order_bundle, 16
    u, n = len(b.opportunities), len(b.algorithm_bundle.observations)
    plan = b.business_response_plan
    responses = 0 if plan is None else len(plan.responses)
    q = sum(x.lots for x in b.opportunities)
    reports = 2*c+2*q+2*c
    wakes = reports+n+2
    events = (2 if plan is None else 3)+responses+u+2*n+c+(c+1)*u+c+reports+wakes
    history = events+12
    return dict(commands_le=c, orders_le=c, total_opportunity_lots=q, reports_le=reports,
        history_le=history, history_both_numeric_bytes_le=686*history+64,
        operations_le=2*c+3*q+c, postings_le=8*c+10*q+4*c,
        frontier_retention_cap=0 if plan is None else plan.maximum_frontiers,
        base_array_occurrences=173 if row["retention"] == "audit" else 144,
        added_codec_arrays=0 if plan is None else 20,
        successful_completion_proved=False)


def report():
    negative = contradiction()
    rows = []
    for row in manifest():
        rejected = row["case"] == "G02" and row["variant"] != "default"
        rows.append(dict(row, count_envelope=count_envelope(row),
            financial_json="REJECT_LOWER_BOUND" if rejected else "NOT_CERTIFIED",
            native_wire="NOT_CERTIFIED", public_json="NOT_CERTIFIED",
            error_custody="NOT_SOURCE_CLOSED"))
    return dict(schema="quantbt.packet_a.n06.bounds.v2", status="HOLD_COMPLETE_OUTPUT_BOUND",
        all_required_gates_pass=False, requests=list(manifest()), rows=rows, contradiction=negative,
        native_execution="HELD", unchanged_caps=dict(arrays=256, raw_header=CAP,
            native_wire=4*1024**2, financial_json=CAP, public_json=2*1024**2, depth=24))
