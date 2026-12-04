"""Authored G03 whole-account facts; synthetic labels, not native predictions."""
from types import SimpleNamespace as NS

from ..limited165.combined_goldens import ORDER_SCHEMA, HISTORY_LAYOUT, _frozen, _soa
from .synthetic import codec_result, frontier

BASE = 1 << 61
# (clock, currency, bucket, before, after), grouped in canonical operation order.
POSTINGS = (
    (0, ((0, 0, 2000, 1000), (0, 1, 0, 1000))),
    (1, ((0, 1, 1000, 0), (0, 0, 1000, 2000))),
    (1, ((0, 0, 2000, 1000), (1, 0, 0, 10))),
    (2, ((1, 0, 10, 6), (1, 1, 0, 4))),
    (3, ((1, 1, 4, 2), (1, 0, 6, 8))),
    (3, ((0, 0, 1000, 1220), (1, 0, 8, 6))),
    (4, ((1, 0, 6, 0), (1, 1, 2, 8))),
    (5, ((1, 1, 8, 5), (1, 0, 0, 3))),
    (5, ((0, 0, 1220, 1502), (1, 0, 3, 0))),
    (8, ((1, 1, 5, 2), (1, 0, 0, 3))),
    (100, ((1, 1, 2, 0), (1, 0, 3, 5))),
)
# report ID, order index, command ID, clock, kind, accepted, cumulative, working,
# terminal remainder, fill delta, fill price. No engine/decision code is called.
REPORTS = (
    (1, 0, 10000, 0, 0, 0, 0, 0, 0, 0, 0),
    (2, 0, 10000, 0, 1, 10, 0, 10, 0, 0, 0),
    (3, 0, 10000, 1, 3, 10, 10, 0, 0, 10, 100),
    (4, 1, 10001, 2, 0, 0, 0, 0, 0, 0, 0),
    (5, 1, 10001, 2, 1, 4, 0, 4, 0, 0, 0),
    (6, 1, 10001, 3, 3, 4, 2, 2, 0, 2, 110),
    (7, 2, 10002, 4, 0, 0, 0, 0, 0, 0, 0),
    (8, 2, 10002, 4, 1, 6, 0, 6, 0, 0, 0),
    (9, 2, 10002, 5, 3, 6, 3, 3, 0, 3, 94),
    (10, 1, 10003, 5, 6, 4, 2, 2, 0, 0, 0),
    (11, 1, 10003, 6, 2, 4, 2, 2, 0, 0, 0),
    (12, 2, 10004, 6, 6, 6, 3, 3, 0, 0, 0),
    (13, 2, 10004, 8, 7, 6, 3, 0, 3, 0, 0),
    (14, 1, 10003, 100, 10, 4, 2, 0, 2, 0, 0),
)


def result():
    value = codec_result("G03")
    n, old = value.native, value.native.order_execution
    rows = {name: [] for name, *_ in ORDER_SCHEMA}
    # Keep only the static instrument/definition schema, never the old ledger.
    prefixes = ("instrument_", "definition_")
    for name, _, width, _ in ORDER_SCHEMA:
        if name.startswith(prefixes):
            rows[name] = getattr(old, name).reshape(-1, width).tolist()
    for cid, oid, at, side, lots, price in (
        (10000, 10000, 0, 1, 10, 100), (10001, 10001, 2, -1, 4, 110),
        (10002, 10002, 4, -1, 6, 94), (10003, 10001, 5, 0, 0, 0),
        (10004, 10002, 6, 0, 0, 0)):
        place = bool(side)
        data = dict(command_ids=(cid, oid, 77 if place else 0, 1 if place else 0),
            command_keys=(0, 0), command_times=(at, 100 if place and side < 0 else 0),
            command_counts=(lots, price), command_codes=(0 if place else 1, 0, 1 if place else 0,
                3 if place and side < 0 else 0), command_sides=side,
            command_flags=(place and side < 0, False))
        masks = dict(command_ids=(True, True, place, place), command_keys=(place, place),
            command_times=(True, place and side < 0), command_counts=(place, place),
            command_codes=(True, place, place, place), command_sides=place, command_flags=(place, place))
        for key, item in data.items():
            rows[key].append(item)
            rows[key+"_valid"].append(masks[key])
    for i, (demand, filled, at, reason) in enumerate(((10, 10, 1, 0), (4, 2, 100, 3), (6, 3, 8, 2))):
        data = dict(order_ids=(10000+i, 77, 1, 0, 0, 0), order_keys=(0, 0),
            order_sides=1 if i == 0 else -1, order_flags=(i > 0, False),
            order_terms=(demand, (100, 110, 94)[i]),
            order_quantities=(demand, demand, filled, demand-filled, 0, 0, demand-filled, filled),
            order_times=(100 if i else 0, at, at, at), order_codes=(0, 1, 3 if i else 0, 4, 0, reason))
        masks = dict(order_ids=(True, True, True, False, False, False), order_terms=(True, True),
            order_quantities=(True,)*8, order_times=(bool(i), True, True, True), order_codes=(True,)*6)
        for key, item in data.items():
            rows[key].append(item)
            if key in masks:
                rows[key+"_valid"].append(masks[key])
    for rid, index, cid, at, kind, accepted, cumulative, working, terminal, delta, price in REPORTS:
        data = dict(report_ids=(rid, 10000+index, 77, cid, 1, rid if delta else 0),
            report_keys=(0, 0), report_times=(at, at, at),
            report_quantities=(accepted, cumulative, working, terminal, cumulative),
            report_fill_delta_lots=delta, report_fill_price_ticks=price, report_fill_price_valid=bool(delta),
            report_codes=(kind, 1 if delta else 0), report_sides=1 if index == 0 else -1)
        masks = dict(report_ids=(True,)*5+(bool(delta),), report_keys=(True, True),
            report_quantities=(True,)*5, report_codes=(True, bool(delta)), report_sides=True)
        for key, item in data.items():
            rows[key].append(item)
            if key in masks:
                rows[key+"_valid"].append(masks[key])
        rows["report_definitions"].append((rid, 1))
    rows["account_operation_ptr"] = [0]
    numeric = {row[0] for row in ORDER_SCHEMA}
    meta = {key: item for key, item in vars(old).items() if key not in numeric and key != "array_schema"}
    # Algorithm buffers are retained as fixture data, not certified by this oracle.
    meta.update(command_count=5, order_count=3, report_count=14, original_fill_count=3,
        rejected_count=1, command_early_rejections=[None]*5,
        report_reasons=["KNOWN_CANCEL_REJECTED" if row[0] == 11 else None for row in REPORTS])
    applied = frontier("G03")
    applied.phase, applied.report_id, applied.event_id = "native_report_applied", 11, 699
    corrective = frontier("G03")
    for boundary in (applied, corrective):
        boundary.committed_operation_id = BASE+8
    meta["report_frontiers"] = [applied, corrective]
    n.order_execution = _soa(ORDER_SCHEMA, rows, **meta)
    postings = [(BASE+i, BASE+i, at, at, 0, c, bucket, before, after)
                for i, (at, changes) in enumerate(POSTINGS) for c, bucket, before, after in changes]
    n.posting_metadata = _frozen([row[:7] for row in postings], "int64")
    n.posting_counts = _frozen([row[7:] for row in postings], "int64")
    n.accepted_operations = len(POSTINGS)
    n.posting_count = n.audit_posting_rows = len(postings)
    n.last_committed_operation = BASE+10
    n.balance_counts = _frozen([(1502, 0, 0, 0, 0, 0, 0), (5, 0, 0, 0, 0, 0, 0)], "int64")
    n.liquidity_counts = _frozen([(1502, 1502, 0, 0, 0), (5, 5, 0, 0, 0)], "int64")
    n.carry_liquidity = _frozen([], "int64")
    n.nav = n.collateral_adjusted_value = 2002.0
    n.account_nav = _frozen([2002.0], "float64")
    _history(value)
    value.metadata = dict(synthetic_fixture_kind="MATCHED_G03_FINANCIAL_FRONTIER_HISTORY_ONLY",
        algorithm_trace_qualification="HELD_INHERITED_SCHEMA_NOT_MATCHED")
    return value


def _history(value):
    states, wallet = [(0, 2000, 0, 0, 0)], [[2000, 0], [0, 0]]
    for at, changes in POSTINGS:
        for c, bucket, _, after in changes:
            wallet[c][bucket] = after
        states.append((at, *wallet[0], *wallet[1]))
    timeline = [(0, 0, states[0])]
    timeline += [(row[0], 1, row) for row in states[1:]]
    timeline += [(at, 4, next(row for row in reversed(states) if row[0] <= at))
                 for at in (1, 2, 3, 4, 5, 6, 8, 20, 21, 99)]
    timeline.sort(key=lambda row: row[0])
    timeline.append((100, 5, states[-1]))
    rows = {name: [] for name, *_ in HISTORY_LAYOUT}
    for key in ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"):
        rows[key] = [0]
    for at, kind, (_, q, qr, base, reserved) in timeline:
        nav = q+qr+100*(base+reserved)
        rows["clocks"].append((at,)*4)
        rows["identities"].append((0, 0, 0))
        for key, item in (("kinds", kind), ("nav", nav), ("valid", True), ("account_ids", 0),
                          ("account_nav", nav), ("account_valid", True), ("flow_counts", 0)):
            rows[key].append(item)
        rows["account_offsets"].append(len(rows["account_ids"]))
        rows["wallet_keys"].extend(((0, 0), (0, 1)))
        rows["wallet_counts"].extend(((q, qr, 0, 0, 0, 0, 0), (base, reserved, 0, 0, 0, 0, 0)))
        rows["wallet_offsets"].append(len(rows["wallet_keys"]))
        rows["position_offsets"].append(0)
        rows["price_keys"].extend(((0, 0), (0, 1)))
        rows["price_clocks"].extend(((0, 0, 1000),)*2)
        rows["price_revisions"].extend((0, 0))
        rows["price_values"].extend((1.0, 100.0))
        rows["price_offsets"].append(len(rows["price_keys"]))
    buffers = {name: _frozen(rows[name], dtype, width, matrix=width > 1)
               for name, dtype, width in HISTORY_LAYOUT}
    issues = [[] for _ in timeline]
    value.observation_history = NS(header=dict(schema_version=1, complete=True, issues=issues), buffers=buffers)
    value.native.observation_history = NS(schema_version=1, complete=True, issues=issues,
        **{name: value.reshape(-1) for name, value in buffers.items()})
