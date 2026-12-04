"""Source-only cardinalities and conservative expanded-report byte bounds."""
from .n07_facts import GRID, facts


def counts(case="G02", variant="literal"):
    f = facts(case, variant)
    live, terminal = set(), set()
    frontiers = orders = children = terminals = policies = native = client = wakes = 0
    by_id = {c.cid: c for c in f.commands}
    reports = []
    for event in f.events:
        for cid in event.commands:
            c = by_id[cid]
            if c.side:
                live.add(c.oid)
        if event.action != "feedback":
            for r in event.reports:
                reports.append(r)
                if r.kind in (7, 10) or (r.kind == 2 and r.accepted == 0) or (
                        r.accepted and r.filled == r.accepted):
                    terminal.add(r.oid)
        captured = variant != "default" and (event.action in ("wake", "feedback") or (
            event.action in ("arrival", "response", "expiry") and event.reports))
        if not captured:
            continue
        frontiers += 1
        orders += len(live)
        terminals += len(terminal)
        if event.action == "feedback":
            client += 1
        else:
            policies += 1
            children += len(live)
            wakes += event.action == "wake"
            native += event.action != "wake"
    return dict(case=case, variant=variant, dispatches=len(f.events),
        history_snapshots=len(f.events)+len(GRID)+2, frontiers=frontiers,
        native_frontiers=native, client_frontiers=client, corrective_frontiers=wakes,
        frontier_order_rows=orders, frontier_request_rows=orders,
        frontier_terminal_rows=terminals, frontier_child_rows=children, frontier_policy_rows=policies,
        commands=len(f.commands), orders=len(live), reports=len(reports),
        fills=sum(bool(r.delta) for r in reports),
        operations=sum(len(e.operations) for e in f.events),
        postings=sum(len(changes) for e in f.events for _, changes in e.operations))


def explanation_bounds(case="G02", variant="literal"):
    c = counts(case, variant)
    # Deliberately rounded DOWN from fixed renderer field names + smallest
    # legal values. Excludes all outer keys, commas, policy rows and metadata.
    lower_terms = dict(order=280*c["frontier_order_rows"],
        request=190*c["frontier_request_rows"], terminal=110*c["frontier_terminal_rows"],
        child=130*c["frontier_child_rows"], balances=480*c["frontiers"])
    # Deliberately rounded UP: u64<=20 digits, i64<=20 bytes, fixed ASCII
    # strings, no callbacks. Each row's actual source fields fit these budgets.
    upper = (1024*(c["frontier_order_rows"]+c["frontier_request_rows"])
             +512*(c["frontier_terminal_rows"]+c["frontier_child_rows"])
             +4096*c["frontiers"]+4096)
    lower = sum(lower_terms.values())
    return dict(counts=c, raw_expanded_frontier_json_lower_bytes=lower,
        raw_expanded_business_json_upper_bytes=upper,
        lower_components=lower_terms, financial_json_cap_bytes=256*1024,
        disposition="HOLD_PROVEN_EXPANDED_FINANCIAL_JSON_OVERFLOW" if lower > 256*1024 else
                    "FULL_FINANCIAL_JSON_BOUND_STILL_REQUIRED",
        proof="SOURCE_CARDINALITY_AND_FIXED_RENDERER_KEYS_NOT_NATIVE_MEASUREMENT",
        renderer="src/quantbt/backends/_order_business_reporting.py",
        full_summary_bytes_measured=False, native_financial_invocations=0)
