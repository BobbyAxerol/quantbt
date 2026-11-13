"""Cold field-wise header accounting, without importing QuantBT or native."""
from dataclasses import replace

from . import runtime_pexec as runtime


def trace_proof(spec):
    """Exact sealed tape, not a generic 32-action/rejection-retry envelope."""
    prep = runtime._support("sourceprep_pexec")
    prep.validate_spec(spec)
    expected = prep.expected_trace(spec)
    runtime._need(expected["status"] == "EXPECTED_SOURCE_ONLY", "trace source proof unavailable")
    facts = spec["source_proof"]["release_fill_facts"]
    bundle = spec["request"]["order_bundle"]
    runtime._need(len(facts) == 3 and sum(row[1] for row in facts) == 5
        and bundle["profile"]["feedback_latency_ns"] == 0
        and bundle["algorithm_bundle"]["tasks"][0]["policy"]["reference"] is None,
        "trace proof applies only to fixed synchronous market slicing")
    request = spec["request"]
    binding = bundle["instruments"][0]
    template = bundle["algorithm_bundle"]["tasks"][0]["template"]
    max_child = bundle["algorithm_bundle"]["tasks"][0]["policy"]["child_count"]
    upper = binding["upper_price_ticks"]
    minimum_cash = 20000 - template["demand_count"] * upper
    asks = [level for event in bundle["liquidity_bundle"]["events"]
            for level in event["levels"] if level["side"] == -1]
    runtime._need(request["risk_request"] is None and bundle["initial_risk"] is None
        and not request["operations"] and not bundle["recorded_reports"]
        and binding["kind"] == "spot" and binding["price_quantum"] == binding["quantity_quantum"] == "1"
        and not binding["maker_fees"] and not binding["taker_fees"]
        and template["style"] == "market" and template["tif"] == "gtc"
        and template["side"] == 1 and not template["post_only"] and not template["reduce_only"]
        and binding["minimum_lots"] == 1 and binding["maximum_lots"] >= max_child
        and binding["minimum_quote_notional_count"] == 0
        and minimum_cash >= max_child * upper
        and all(0 < a["price_ticks"] <= upper and a["lots"] - template["demand_count"] >= max_child for a in asks)
        and bundle["profile"]["submit_latency_ns"] == 0
        and bundle["profile"]["cancel_latency_ns"] == 0
        and bundle["liquidity_bundle"]["profile"]["maximum_age_ns"] >= request["as_of"],
        "continuing admission/no-fill branch not excluded")
    # Three source-established child releases. Even charging an extra cancel
    # and both its pending/terminal notices for every child gives this bound.
    places = len(facts)
    commands = 2 * places
    reports = 5 * places  # Submitted, Accepted, Filled, CancelPending, Canceled.
    cancel_requests = places
    observations = len(bundle["algorithm_bundle"]["observations"])
    stopped = 1
    return dict(scope="SEALED_FIXED_TAPE_AND_COMMITTED_PREFIX_NOT_ARBITRARY_POLICY",
        places=places, commands=commands, reports=reports, cancel_requests=cancel_requests,
        observations=observations, stopped=stopped,
        maximum_trace_rows=commands + reports + cancel_requests + observations + stopped,
        continuing_branch_checks=dict(native_funded_spot=True, minimum_free_quote=minimum_cash,
            maximum_child_reserve=max_child * upper, minimum_unconsumed_ask_lots=min(a["lots"] for a in asks)-5,
            exact_lot_grid=1, zero_fee_and_latency=True, no_margin_or_recorded_corrections=True),
        basis="source_proof.release_fill_facts + synchronous full market fills; no repricing/rejection retry path",
        limits_changed=False, economic_outcomes_measured=False)


def tighten(plan, spec):
    proof = trace_proof(spec)
    maximum = proof["maximum_trace_rows"]

    def visit(node, path=()):
        node = replace(node, fields=tuple((name, visit(child, (*path, name))) for name, child in node.fields))
        if path in {("order_execution", "algorithms", "trace_descriptions"),
                    ("order_execution", "algorithms", "trace_kinds")}:
            runtime._need(node.kind == "list" and node.maximum == 203, "original trace layout changed")
            return replace(node, maximum=maximum)
        if path in {("order_execution", "algorithms", "trace_ids"),
                    ("order_execution", "algorithms", "trace_id_valid"),
                    ("order_execution", "algorithms", "trace_values"),
                    ("order_execution", "algorithms", "trace_valid")}:
            # Keep these broader, source-certified buffers/masks unchanged.
            runtime._need(node.kind == "array", "original trace buffer changed")
        return node
    return replace(plan, native=visit(plan.native)), proof


def breakdown(plan):
    pretty = runtime._support("limited165.wire_pretty").pretty_upper
    rows = []

    def visit(node, path, depth):
        rows.append(dict(path=path, kind=node.kind, header_upper_bytes=pretty(node, depth),
                         maximum=node.maximum, text_domain=node.text_domain))
        inner = depth + int(node.kind == "object" and (node.class_name is not None or node.tagged))
        for name, child in node.fields:
            visit(child, path + "." + name, inner + 1)
        if node.item is not None:
            visit(node.item, path + "[]", inner + 1)
    visit(plan.root, "root", 0)
    return dict(bounds=plan.preflight(), fields=sorted(rows, key=lambda r: (-r["header_upper_bytes"], r["path"])),
                aggregation="Overlapping parent/child contributions; do not sum this ranked table")


def diagnose():
    plan = runtime._capture_layout()
    result = breakdown(plan)
    result.update(status="DIAGNOSTIC_ONLY_NOT_ADMISSION", financial_calls=0)
    return result


def refined():
    spec = runtime._sealed()[0]
    plan, proof = tighten(runtime._capture_layout(spec), spec)
    result = breakdown(plan)
    result.update(status="SOURCE_ONLY_BOUND_NOT_NATIVE_CERTIFICATION", financial_calls=0,
                  proof=proof, old_header_bytes=299187, cap_header_bytes=runtime.MAX_HEADER)
    return result
