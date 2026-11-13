"""Account and report equations over complete saved output, never execution."""
from collections import Counter

from ..limited165.combined_oracle import _array, _strict_schema, _order_layout, _reservations
from .frontiers import need, select, check, ledger_prefix
from .requests import build, identity


def received_prefixes(rows, journal, opening):
    """Received state may lag same-clock commits, never earlier delivered facts."""
    operations = list(journal["operations"])
    states = [opening] + [journal["operations"][op] for op in operations]
    received_cursor = 0
    for frontier in rows:
        operation = frontier.committed_operation_id
        need(operation is None or operation in journal["operations"], "frontier committed journal identity")
        actual_cursor = 0 if operation is None else operations.index(operation)+1
        actual = {c: tuple(v) for account, c, v in frontier.balances if account == 0}
        need(actual == states[actual_cursor], "frontier uses exact committed journal prefix")
        known = {c: tuple(v) for account, c, v in frontier.known_balances if account == 0}
        prior_delivered = max([0] + [i+1 for i, op in enumerate(operations[:actual_cursor])
                                    if journal["operation_clocks"][op][1] < frontier.at])
        possible = [i for i in range(max(received_cursor, prior_delivered), actual_cursor+1)
                    if states[i] == known and (i == 0 or journal["operation_clocks"][operations[i-1]][1] <= frontier.at)]
        need(possible, "received wallet is a monotone available committed prefix, not stale/future native state")
        received_cursor = min(possible)
    return dict(status="PASS_RECEIVED_PREFIX", frontiers=len(rows))


def audit_journal(native, request):
    """Keep canonical posting order; operation IDs are identities, not a clock."""
    r = request.financial
    orders = native.order_execution
    a = _strict_schema(orders, _order_layout())
    enums = {name: dict(values) for name, values in orders.enum_schema}
    need(enums["report_kind"][3] == "Filled", "fill enum")
    names = ("report_times", "report_quantities", "report_quantities_valid", "report_codes",
             "report_codes_valid", "report_keys", "report_keys_valid", "report_sides",
             "report_sides_valid", "report_fill_delta_lots", "report_fill_price_ticks",
             "report_fill_price_valid", "report_ids_valid")
    count = len(a["report_ids"])
    need(all(len(a[name]) == count for name in names) and count == orders.report_count,
         "full report alignment")
    need(not a["report_fee_counts"] and not a["report_fee_report_ids"] and not a["report_fee_currencies"],
         "unrequested fee")
    fills, ids, cumulative, facts = [], set(), Counter(), []
    for i, row in enumerate(a["report_ids"]):
        rid, oid, task, command, revision, _ = row
        need(rid not in ids and all(a["report_ids_valid"][i][:5]) and task == 77 and revision == 1,
             "report exact identity")
        ids.add(rid)
        kind, role = a["report_codes"][i]
        need(a["report_codes_valid"][i][0] and kind in (0, 1, 2, 3, 6, 7, 10), "report kind")
        clock = a["report_times"][i]
        need(0 <= clock[0] <= clock[1] <= clock[2] <= r.as_of, "report causal clocks")
        delta = a["report_fill_delta_lots"][i][0]
        if kind == 3:
            side = a["report_sides"][i][0]
            price = a["report_fill_price_ticks"][i][0]
            need(delta > 0 and side in (-1, 1) and price > 0 and role == 1
                 and a["report_fill_price_valid"][i] == (True,)
                 and a["report_sides_valid"][i] == (True,)
                 and a["report_keys_valid"][i] == (True, True)
                 and a["report_keys"][i] == (0, 0), "actual fill masks/units")
            fills.append((clock[:2], rid, {0: -side*price*delta, 1: side*delta}))
            facts.append((clock[1], side, delta, price))
            cumulative[oid] += delta
        else:
            need(delta == 0, "nonfill changed inventory")
        need(all(a["report_quantities_valid"][i])
             and a["report_quantities"][i][1] == a["report_quantities"][i][4] == cumulative[oid],
             "cumulative actual fills")
    need(len(fills) == orders.original_fill_count and orders.correction_count == 0, "fill counters")
    wallet = {c: list(v) for account, c, v in r.opening_balances if account == 0}
    meta, values = _array(native, "posting_metadata", 7), _array(native, "posting_counts", 2)
    need(len(meta) == len(values) == native.posting_count == native.audit_posting_rows,
         "all journal postings retained")
    groups, used, prefix = [], set(), {}
    for (op, source, economic, available, account, currency, bucket), (before, after) in zip(meta, values, strict=True):
        need(source == op and account == 0 and currency in wallet and bucket in (0, 1)
             and 0 <= economic <= available <= r.as_of, "journal identity/clock/bucket")
        if not groups or groups[-1][0] != op:
            need(op not in used, "noncontiguous operation")
            used.add(op)
            groups.append([op, (economic, available), [], {}])
        g = groups[-1]
        need(g[1] == (economic, available) and wallet[currency][bucket] == before and after >= 0,
             "journal before/after continuity")
        g[2].append((currency, bucket, after-before))
        wallet[currency][bucket] = after
        g[3] = {c: tuple(v) for c, v in wallet.items()}
        prefix[op] = g[3]
    matched = set()
    for op, clock, rows, state in groups:
        delta = Counter()
        for currency, _, amount in rows:
            delta[currency] += amount
        net = {c: n for c, n in delta.items() if n}
        if net:
            candidate = [rid for t, rid, wanted in fills if t == clock and wanted == net and rid not in matched]
            need(len(candidate) == 1 and len(rows) == 2 and all(bucket == 0 for _, bucket, _ in rows),
                 "per-fill principal/base operation")
            matched.add(candidate[0])
        else:
            need(len(rows) == 2 and rows[0][0] == rows[1][0]
                 and {rows[0][1], rows[1][1]} == {0, 1}
                 and rows[0][2] == -rows[1][2] != 0, "unexplained reserve operation")
    need(matched == {rid for _, rid, _ in fills}, "every fill joins exactly once")
    terminal = dict(zip(_array(native, "balance_keys", 2, "uint32"),
                        _array(native, "balance_counts", 7), strict=True))
    need(terminal == {(0, c): tuple(v) for c, v in wallet.items()}, "terminal wallet vs journal")
    for name, width in (("position_keys", 2), ("position_posting_keys", 6),
                        ("capital_flows", 6), ("transfer_claims", 5)):
        dtype = "uint32" if name == "position_keys" else "int64"
        need(not _array(native, name, width, dtype), "unrequested " + name)
    order_rows = {}
    for i, ids_row in enumerate(a["order_ids"]):
        oid, task, revision, reserve, *_ = ids_row
        q = a["order_quantities"][i]
        need(all(a["order_ids_valid"][i][:3]) and (task, revision) == (77, 1)
             and all(a["order_quantities_valid"][i]) and q[2] == q[7] == cumulative[oid],
             "terminal order actual inventory")
        order_rows[oid] = dict(task=task, symbol=0, side=a["order_sides"][i][0],
            price=a["order_terms"][i][1], working=q[4], pending=q[5],
            reservation=reserve, reservation_valid=a["order_ids_valid"][i][3])
    _reservations(r, native, a, order_rows, wallet)
    return dict(status="PASS_ACCOUNT_JOURNAL", fill_facts=facts, operations=prefix,
                operation_clocks={op: clock for op, clock, _, _ in groups},
                financial_postings=len(meta), original_fills=len(fills))


def audit(case, packet, request):
    need(identity(request) in {identity(build(case)), identity(build(case, variant="future"))},
         "registered audit request identity")
    need(packet.manifest["complete_output"] and packet.result.exception is None
         and not packet.result.capture_errors, "complete saved packet prerequisite")
    result = packet.result
    journal = audit_journal(result.native, request)
    rows = result.native.order_execution.report_frontiers
    at = 6 if case == "G03" else 5
    phase = "corrective_dispatch_completed" if case == "G03" else "native_report_applied"
    # Resolve the precise terminal/rejected-cancel report from full native arrays.
    o = result.native.order_execution
    a = _strict_schema(o, _order_layout())
    selected = [ids[0] for ids, clock, codes in zip(a["report_ids"], a["report_times"], a["report_codes"], strict=True)
                if ids[1] == (10001 if case == "G03" else 10002)
                and clock == (at, at, at) and codes[0] == (10 if case == "G02" else 2)]
    need(len(selected) == 1, "exact report kind/order/clock join")
    applied = select(rows, at=at, phase="native_report_applied", report_id=selected[0])
    if case == "G03":
        boundary = rows.index(applied)
        candidates = [row for row in rows[boundary+1:] if row.at == at and row.phase == phase
                      and row.actor == "native" and any(
                          order[0] == 10002 and order[4] is not None
                          and tuple(order[4]) == (10004, "cancel") for order in row.orders)]
        need(len(candidates) == 1, "unique corrective frontier after rejected-cancel report")
        row = candidates[0]
        need(row.event_id != applied.event_id, "corrective dispatch has its own event identity")
    else:
        row = applied
    literal = check(case, row)
    ledger_prefix(row, fills=journal["fill_facts"])
    opening = {c: tuple(v) for account, c, v in request.financial.opening_balances if account == 0}
    received = received_prefixes(rows, journal, opening)
    return dict(status="PASS_COLD_WITHIN_PACKET", literal=literal,
        accounting={k: v for k, v in journal.items() if k not in {"operations", "operation_clocks", "fill_facts"}},
        proof_kind=packet.manifest["provenance"]["kind"], received_prefix=received,
        observed_calibration="NOT_CLAIMED", activation_flags="NOT_DIRECT_FRONTIER_FIELDS")
