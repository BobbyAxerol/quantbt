"""SYNTHETIC_TEST_ONLY getter trees, never financial/account evidence.

The literal exchanges use the request's .0001 currency/quantity quanta:
D05 spends 12000 for 6000 at 2; D06 spends 10 for one at 10;
D07 spends 10+40 and receives 48, acquiring five and selling six.
D08/D09 spend 10000 on the independent sleeve and 300000 on the primary.
Linear fills at the unchanged mark 10 exchange no principal. Their physical
residual areas are (18+6+3)e-9 and (18+6+.5+24.5)e-9 respectively.

Schemas/packing come from combined_goldens and the Rust order_output getters.
Facts below are authored checkpoints, not an execution/account/matching model.
Generated dispatch and operation identities are synthetic labels only.
D01N uses a separate literal fixture after reconciling the cancel-budget slot.
"""
from types import SimpleNamespace as NS

from .combined_goldens import (
    ALGORITHM_SCHEMA, HISTORY_LAYOUT, ORDER_SCHEMA, PACKAGE_SCHEMA,
    _frozen, _soa, d04_result,
)

CASES = ("D01N", "D05", "D06", "D07", "D08", "D09")
MISSING_FIXTURES = {}
_OP = 1 << 61
_EVENT = 1 << 57

# Commands: cid, oid, task, symbol, at, side, lots, ticks, kind, tif.
_COMMANDS = {
    "D05": ((10000, 10000, 77, 0, 2, 1, 6000, 2, 0, 0),
            (100000, 100000, 1, 0, 5, 1, 6000, 2, 0, 0)),
    "D06": ((10000, 10000, 77, 0, 2, 1, 1, 10, 0, 0),),
    "D07": ((10000, 10000, 77, 0, 2, 1, 1, 10, 0, 0),
            (100000, 100000, 1, 0, 10, 1, 4, 10, 0, 2),
            (200000, 200000, 2, 1, 10, -1, 6, 8, 0, 2)),
}
for _case, _side, _lots in (("D08", -1, 5000), ("D09", 1, 35000)):
    _COMMANDS[_case] = (
        (100000, 100000, 1, 0, 2, 1, 100000, 10, 0, 0),
        (10000, 10000, 77, 2, 3, 1, 10000, 1, 0, 0),
        (200000, 200000, 2, 1, 12, -1, 30000, 10, 0, 0),
        (900000, 200000, 0, 0, 20, 0, 0, 0, 1, 0),
        (200001, 200001, 2, 1, 26, _side, _lots, 10, 0, 0),
    )

# Orders: oid, task, symbol, side, ticks, eight source quantities, terminal
# economic time, reservation token (0 means absent), tif.
_ORDERS = {
    "D05": ((10000, 77, 0, 1, 2, (6000, 6000, 6000, 0, 0, 0, 0, 6000), 10, 0, 0),
            (100000, 1, 0, 1, 2, (6000, 0, 0, 0, 0, 0, 6000, 0), 5, 0, 0)),
    "D06": ((10000, 77, 0, 1, 10, (1, 1, 1, 0, 0, 0, 0, 1), 5, 0, 0),),
    "D07": ((10000, 77, 0, 1, 10, (1, 1, 1, 0, 0, 0, 0, 1), 4, 0, 0),
            (100000, 1, 0, 1, 10, (4, 4, 4, 0, 0, 0, 0, 4), 10, 0, 2),
            (200000, 2, 1, -1, 8, (6, 6, 6, 0, 0, 0, 0, 6), 10, 0, 2)),
}
for _case, _side, _lots, _end in (("D08", -1, 5000, 28), ("D09", 1, 35000, 30)):
    _ORDERS[_case] = (
        (100000, 1, 0, 1, 10, (100000, 100000, 30000, 70000, 70000, 0, 0, 30000), 0, 1, 0),
        (10000, 77, 2, 1, 1, (10000, 10000, 10000, 0, 0, 0, 0, 10000), 4, 0, 0),
        (200000, 2, 1, -1, 10, (30000, 30000, 25000, 5000, 0, 0, 5000, 25000), 24, 0, 0),
        (200001, 2, 1, _side, 10, (_lots, _lots, _lots, 0, 0, 0, 0, _lots), _end, 0, 0),
    )

# Reports: rid, oid, cid, economic time, received time, kind,
# (accepted, cumulative filled, working, terminal, gross), fill delta, price,
# reason. Availability equals economic time in every authored order report.
_REPORTS = {
    "D05": ((1, 10000, 10000, 2, 2, 1, (6000, 0, 6000, 0, 0), 0, 0, None),
            (2, 100000, 100000, 5, 5, 2, (0, 0, 0, 6000, 0), 0, 0, "INSUFFICIENT_SPENDABLE"),
            (3, 10000, 10000, 10, 10, 3, (6000, 6000, 0, 0, 6000), 6000, 2, None)),
    "D06": ((1, 10000, 10000, 2, 2, 1, (1, 0, 1, 0, 0), 0, 0, None),
            (2, 10000, 10000, 5, 5, 3, (1, 1, 0, 0, 1), 1, 10, None)),
    "D07": ((1, 10000, 10000, 2, 2, 1, (1, 0, 1, 0, 0), 0, 0, None),
            (2, 10000, 10000, 4, 4, 3, (1, 1, 0, 0, 1), 1, 10, None),
            (3, 100000, 100000, 10, 10, 1, (4, 0, 4, 0, 0), 0, 0, None),
            (4, 100000, 100000, 10, 10, 3, (4, 4, 0, 0, 4), 4, 10, None),
            (5, 200000, 200000, 10, 10, 1, (6, 0, 6, 0, 0), 0, 0, None),
            (6, 200000, 200000, 10, 10, 3, (6, 6, 0, 0, 6), 6, 8, None)),
}
for _case, _lots, _end in (("D08", 5000, 28), ("D09", 35000, 30)):
    _REPORTS[_case] = (
        (1, 100000, 100000, 2, 4, 1, (100000, 0, 100000, 0, 0), 0, 0, None),
        (2, 10000, 10000, 3, 5, 1, (10000, 0, 10000, 0, 0), 0, 0, None),
        (3, 10000, 10000, 4, 6, 3, (10000, 10000, 0, 0, 10000), 10000, 1, None),
        (4, 100000, 100000, 10, 12, 3, (100000, 30000, 70000, 0, 30000), 30000, 10, None),
        (5, 200000, 200000, 12, 14, 1, (30000, 0, 30000, 0, 0), 0, 0, None),
        (6, 200000, 200000, 16, 18, 3, (30000, 20000, 10000, 0, 20000), 20000, 10, None),
        (7, 200000, 200000, 22, 24, 3, (30000, 25000, 5000, 0, 25000), 5000, 10, None),
        (8, 200000, 900000, 24, 26, 7, (30000, 25000, 0, 5000, 25000), 0, 0, None),
        (9, 200001, 200001, 26, 28, 1, (_lots, 0, _lots, 0, 0), 0, 0, None),
        (10, 200001, 200001, _end, _end + 2, 3, (_lots, _lots, 0, 0, _lots), _lots, 10, None),
    )

# Journal: operation offset, at, currency, bucket, before, after. Literal
# release/fill/re-reserve groups remain separate even when clocks coincide.
_POSTINGS = {
    "D05": ((0, 2, 0, 0, 20000, 8000), (0, 2, 0, 1, 0, 12000),
            (1, 10, 0, 0, 8000, 20000), (1, 10, 0, 1, 12000, 0),
            (2, 10, 0, 0, 20000, 8000), (2, 10, 1, 0, 0, 6000)),
    "D06": ((0, 2, 0, 0, 1000000, 999990), (0, 2, 0, 1, 0, 10),
            (1, 5, 0, 0, 999990, 1000000), (1, 5, 0, 1, 10, 0),
            (2, 5, 0, 0, 1000000, 999990), (2, 5, 1, 0, 0, 1)),
    "D07": ((0, 2, 0, 0, 1000000, 999990), (0, 2, 0, 1, 0, 10),
            (1, 4, 0, 0, 999990, 1000000), (1, 4, 0, 1, 10, 0),
            (2, 4, 0, 0, 1000000, 999990), (2, 4, 1, 0, 0, 1),
            (3, 10, 0, 0, 999990, 999950), (3, 10, 0, 1, 0, 40),
            (4, 10, 0, 0, 999950, 999990), (4, 10, 0, 1, 40, 0),
            (5, 10, 0, 0, 999990, 999950), (5, 10, 1, 0, 1, 5),
            (6, 10, 2, 0, 100, 94), (6, 10, 2, 1, 0, 6),
            (7, 10, 2, 0, 94, 100), (7, 10, 2, 1, 6, 0),
            (8, 10, 0, 0, 999950, 999998), (8, 10, 2, 0, 100, 94)),
}
_HEDGE_POSTINGS = (
    (0, 2, 0, 0, 1010000, 10000), (0, 2, 0, 1, 0, 1000000),
    (1, 3, 0, 0, 10000, 0), (1, 3, 0, 1, 1000000, 1010000),
    (2, 4, 0, 0, 0, 10000), (2, 4, 0, 1, 1010000, 1000000),
    (3, 4, 0, 0, 10000, 0), (3, 4, 2, 0, 0, 10000),
    (4, 10, 0, 0, 0, 1000000), (4, 10, 0, 1, 1000000, 0),
    (5, 10, 0, 0, 1000000, 700000), (5, 10, 1, 0, 0, 30000),
    (6, 10, 0, 0, 700000, 0), (6, 10, 0, 1, 0, 700000),
)
_POSTINGS.update(D08=_HEDGE_POSTINGS, D09=_HEDGE_POSTINGS)

# Checkpoints: quote available/reserved, first base available/reserved,
# second base available/reserved, linear position lots. Never journal-derived.
_STATES = {
    "D05": ((20000, 0, 0, 0, 0, 0, 0), (8000, 12000, 0, 0, 0, 0, 0),
            (8000, 0, 6000, 0, 0, 0, 0)),
    "D06": ((1000000, 0, 0, 0, 100, 0, 0), (999990, 10, 0, 0, 100, 0, 0),
            (999990, 0, 1, 0, 100, 0, 0)),
    "D07": ((1000000, 0, 0, 0, 100, 0, 0), (999990, 10, 0, 0, 100, 0, 0),
            (999990, 0, 1, 0, 100, 0, 0), (999998, 0, 5, 0, 94, 0, 0)),
}
for _case, _position in (("D08", -30000), ("D09", 10000)):
    _STATES[_case] = (
        (1010000, 0, 0, 0, 0, 0, 0), (10000, 1000000, 0, 0, 0, 0, 0),
        (0, 1010000, 0, 0, 0, 0, 0), (0, 1000000, 0, 0, 10000, 0, 0),
        (0, 700000, 30000, 0, 10000, 0, 0),
        (0, 700000, 30000, 0, 10000, 0, -20000),
        (0, 700000, 30000, 0, 10000, 0, -25000),
        (0, 700000, 30000, 0, 10000, 0, _position),
    )

# Event snapshots: sampled time, event ID, state. Small IDs denote generated
# labels; external identities are independently transcribed below.
_EVENT_ROWS = {
    "D05": ((2, 1, 1), (5, 2, 1), (10, 520001, 2)),
    "D06": ((2, 1, 1), (5, 10000, 2), (5, 10001, 2), (10, 2, 2)),
    "D07": ((2, 1, 1), (4, 540001, 2), (5, 80001, 2), (10, 2, 3)),
    "D08": ((2, 1, 1), (3, 2, 2), (4, 550001, 3), (10, 10000, 4),
            (12, 3, 4), (16, 10001, 5), (20, 900, 5), (22, 10002, 6),
            (24, 4, 6), (26, 5, 6), (28, 10003, 7)),
    "D09": ((2, 1, 1), (3, 2, 2), (4, 550001, 3), (10, 10000, 4),
            (12, 3, 4), (16, 10001, 5), (20, 900, 5), (22, 10002, 6),
            (23, 950000, 6), (24, 4, 6), (26, 5, 6), (28, 10003, 6), (30, 560001, 7)),
}
_EXTERNAL = {
    520001: (521, 0, 10, 10, 10), 10000: (100, 0, 5, 5, 5),
    10001: (101, 0, 5, 5, 5), 540001: (541, 0, 4, 4, 4),
    80001: (80001, 0, 5, 5, 5), 550001: (551, 0, 4, 4, 4),
    900: (900, 0, 20, 20, 20), 950000: (950000, 0, 19, 19, 23),
    560001: (561, 0, 30, 30, 30),
}
_GRIDS = {
    "D05": ((3, 1), (6, 1), (11, 2), (93, 2)),
    "D06": ((6, 2), (11, 2), (39, 2)),
    "D07": ((4, 2), (11, 3), (39, 3)),
    "D08": ((3, 2), (6, 3), (11, 4), (17, 5), (21, 5), (23, 6),
            (25, 6), (27, 6), (29, 7), (31, 7), (39, 7)),
    "D09": ((3, 2), (6, 3), (11, 4), (17, 5), (20, 5), (21, 5),
            (23, 6), (24, 6), (25, 6), (26, 6), (27, 6), (29, 6),
            (30, 7), (31, 7), (32, 7), (39, 7)),
}
_NAV = {"D05": 2.0, "D06": 100.08, "D07": 100.08, "D08": 101.0, "D09": 101.0}


def _wallet(state):
    return {(0, c): (state[2*c], state[2*c+1], 0, 0, 0, 0, 0)
            for c in range(3) if state[2*c] or state[2*c+1]}


def _metadata(obj):
    numeric = {name for name, *_ in obj.array_schema}
    return {k: v for k, v in vars(obj).items() if k not in numeric and k != "array_schema"}


def _history(case):
    end = 100 if case == "D05" else 40
    timeline = [(0, 0, 0, 0), (end, 5, 0, len(_STATES[case])-1)]
    timeline += [(at, 1, event, state) for at, event, state in _EVENT_ROWS[case]]
    timeline += [(at, 4, 0, state) for at, state in _GRIDS[case]]
    timeline.sort(key=lambda r: (r[0], r[1]))
    rows = {name: [] for name, *_ in HISTORY_LAYOUT}
    for name in ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"):
        rows[name] = [0]
    for at, kind, event, index in timeline:
        state = _STATES[case][index]
        if kind == 1:
            if case in ("D08", "D09") and event in (10000, 10001, 10002, 10003):
                source, seq, economic, available, received = (100 + event-10000, 0, at, at, at)
            elif event in _EXTERNAL:
                source, seq, economic, available, received = _EXTERNAL[event]
            else:
                event += _EVENT
                source, seq, economic, available, received = (1 << 63) | event, 0, at, at, at
            rows["identities"].append((event, source, seq))
            rows["clocks"].append((at, economic, available, received))
        else:
            rows["identities"].append((0, 0, 0))
            rows["clocks"].append((at,) * 4)
        rows["kinds"].append(kind)
        for name, value in (("nav", _NAV[case]), ("valid", True), ("account_ids", 0),
                            ("account_nav", _NAV[case]), ("account_valid", True), ("flow_counts", 0)):
            rows[name].append(value)
        rows["account_offsets"].append(len(rows["account_ids"]))
        wallet = _wallet(state)
        rows["wallet_keys"].extend(wallet)
        rows["wallet_counts"].extend(wallet.values())
        rows["wallet_offsets"].append(len(rows["wallet_keys"]))
        if state[6]:
            rows["position_keys"].append((0, 0))
            rows["position_lots"].append(state[6])
            rows["position_basis"].append(10.0)
            rows["position_value"].append(0.0)
            rows["position_valid"].append(True)
        rows["position_offsets"].append(len(rows["position_keys"]))
        prices = (1.0, 2.0, 1.0) if case == "D05" else (1.0, 10.0, 8.0) if case in ("D06", "D07") else (1.0, 10.0, 1.0)
        keys = [(0, 0), (0, 1), (0, 2)]
        if case in ("D08", "D09"):
            keys.append((1, 0))
            prices += (10.0,)
        rows["price_keys"].extend(keys)
        rows["price_values"].extend(prices)
        rows["price_clocks"].extend([(0, 0, 1000)] * len(keys))
        rows["price_revisions"].extend([0] * len(keys))
        rows["price_offsets"].append(len(rows["price_keys"]))
    buffers = {name: _frozen(rows[name], dtype, width, matrix=width > 1)
               for name, dtype, width in HISTORY_LAYOUT}
    issues = [[] for _ in timeline]
    return (NS(header=dict(schema_version=1, complete=True, issues=issues), buffers=buffers),
            NS(schema_version=1, complete=True, issues=issues,
               **{name: value.reshape(-1) for name, value in buffers.items()}))


def _orders(case, base):
    rows = {name: [] for name, *_ in ORDER_SCHEMA}
    metadata = _metadata(base)
    commands, orders, reports = _COMMANDS[case], _ORDERS[case], _REPORTS[case]
    owners = {row[0]: row for row in orders}
    for cid, oid, task, symbol, at, side, lots, ticks, kind, tif in commands:
        place = kind == 0
        values = dict(command_ids=(cid, oid, task, 1 if place else 0),
                      command_keys=(0, symbol), command_times=(at, 0),
                      command_counts=(lots, ticks), command_codes=(kind, 0, 1 if place else 0, tif),
                      command_sides=side, command_flags=(False, False))
        masks = dict(command_ids=(True, True, place, place), command_keys=(place, place),
                     command_times=(True, False), command_counts=(place, place),
                     command_codes=(True, place, place, place), command_sides=place,
                     command_flags=(place, place))
        for name, value in values.items():
            rows[name].append(value)
            rows[name + "_valid"].append(masks[name])
    for oid, task, symbol, side, ticks, q, at, reserve, tif in orders:
        terminal = not q[4]
        values = dict(order_ids=(oid, task, 1, reserve, 0, 0), order_keys=(0, symbol),
                      order_sides=side, order_flags=(False, False), order_terms=(q[0], ticks),
                      order_quantities=q, order_times=(0, at, at, at + (2 if case in ("D08", "D09") else 0)),
                      order_codes=(0, 1, tif, 4 if terminal else 3, 0, 1 if q[1] == 0 else 2 if q[6] else 0))
        masks = dict(order_ids=(True, True, True, bool(reserve), False, False),
                     order_terms=(True, True), order_quantities=(True,) * 8,
                     order_times=(False, terminal, terminal, terminal), order_codes=(True,) * 6)
        for name, value in values.items():
            rows[name].append(value)
            if name in masks:
                rows[name + "_valid"].append(masks[name])
    instruments = ((0, 1, 0),) if case == "D05" else ((0, 1, 0), (1, 2, 0)) if case in ("D06", "D07") else ((0, 1, 0), (1, 0, 1), (2, 2, 0))
    for symbol, base_currency, kind in instruments:
        rows["instrument_revisions"].append(1)
        rows["instrument_keys"].append((symbol, base_currency, 0, 0))
        rows["instrument_keys_valid"].append((True, False, False, True) if kind else (True, True, True, False))
        rows["instrument_kinds"].append(kind)
        rows["instrument_counts"].append((1, 1000000 if kind else 10000000, 0, 1, 1000))
        rows["instrument_counts_valid"].append((True,) * 5)
        rows["instrument_quantum_coefficients"].append((1, 1))
        rows["instrument_quantum_scales"].append((0, 4))
        rows["instrument_quantum_valid"].append((True, True))
        rows["definition_keys"].append(symbol)
        rows["definition_ids"].append(1)
        rows["definition_times"].append((0, 0))
        rows["definition_tick_multiples"].append(1)
    for rid, oid, cid, at, received, kind, q, delta, price, reason in reports:
        order = owners[oid]
        values = dict(report_ids=(rid, oid, order[1], cid, 1, rid if delta else 0),
                      report_keys=(order[2], 0), report_times=(at, at, received),
                      report_quantities=q, report_fill_delta_lots=delta,
                      report_fill_price_ticks=price, report_fill_price_valid=bool(delta),
                      report_codes=(kind, 1 if delta else 0), report_sides=order[3])
        masks = dict(report_ids=(True,) * 5 + (bool(delta),), report_keys=(True, True),
                     report_quantities=(True,) * 5, report_codes=(True, bool(delta)), report_sides=True)
        for name, value in values.items():
            rows[name].append(value)
            if name in masks:
                rows[name + "_valid"].append(masks[name])
        rows["report_definitions"].append((rid, 1))
    rows["account_operation_ptr"] = [0]
    if case in ("D08", "D09"):
        rows.update(reserve_ids=[(100000, 1)], reserve_ids_valid=[(True, True)],
                    reserve_currencies=[0], reserve_counts=[700000])
    metadata.update(command_count=len(commands), order_count=len(orders), report_count=len(reports),
                    original_fill_count=5 if case in ("D08", "D09") else 3 if case == "D07" else 1,
                    rejected_count=1 if case == "D05" else 0,
                    command_early_rejections=[None] * len(commands),
                    report_reasons=[row[-1] for row in reports], instrument_count=len(instruments),
                    instrument_quantum_exact=["1", "0.0001"] * len(instruments),
                    definition_aliases=["symbol:" + str(row[0]) for row in instruments],
                    feedback_latency_ns=2 if case in ("D08", "D09") else 0,
                    cancel_latency_ns=4 if case in ("D08", "D09") else 2,
                    algorithms=_algorithm(case, base.algorithms), packages=_package(case, base.packages))
    return _soa(ORDER_SCHEMA, rows, **metadata)


def _algorithm(case, base):
    lots, start, received, end, fill_rid = {
        "D05": (6000, 2, 10, 100, 3), "D06": (1, 2, 5, 40, 2),
        "D07": (1, 2, 4, 40, 2), "D08": (10000, 3, 6, 40, 3),
        "D09": (10000, 3, 6, 40, 3),
    }[case]
    accept_rid = 2 if case in ("D08", "D09") else 1
    accept_received = 5 if case in ("D08", "D09") else 2
    rows = dict(task_ids=[(1, 1, 77, 10000, 10000, 1)],
                task_times=[(start, start, 90, received, end)], task_time_valid=[(True,) * 5],
                task_values=[(lots, lots, lots, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                              lots, lots, 0, 0, 0, 0, 0, 1)],
                child_ids=[(1, 10000)], child_values=[(lots, lots, lots, 0, 0)],
                trace_ids=[(1, 10000, 10000, 0), (1, 10000, 0, accept_rid), (1, 10000, 0, fill_rid)],
                trace_id_valid=[(True, True, True, False), (True, True, False, True), (True, True, False, True)],
                trace_values=[(start, 0, 0, 0, 0, 0), (accept_received, 0, 0, 0, 0, 0), (received, 0, 0, 0, 0, 0)],
                trace_valid=[(True, False, False, False, False, False)] * 3)
    return _soa(ALGORITHM_SCHEMA, rows, **_metadata(base))


def _package(case, base):
    hedge = case in ("D08", "D09")
    terminal = _wallet(_STATES[case][-1])
    leg_values = {
        "D05": [(6000, 0, 0, 0, 0, 6000, 1, 0)],
        "D06": [(0, 0, 0, 0, 0, 0, 1, 0)] * 2,
        "D07": [(4, 4, 4, 0, 0, 0, 1, 0), (6, 6, 6, 0, 0, 0, 1, 0)],
        "D08": [(100000, 30000, 30000, 70000, 0, 0, 1, 0), (35000, 30000, 30000, 0, 0, 5000, 2, 0)],
        "D09": [(100000, 30000, 30000, 70000, 0, 0, 1, 0), (65000, 60000, 60000, 0, 0, 5000, 2, 0)],
    }[case]
    trace = ([("HEDGE_REQUEST", 12, -30000, 2, 200000),
              ("HEDGE_REQUEST", 26, 35000 if case == "D09" else -5000, 2, 200001)] if hedge else
             [("ATOMIC_REJECTED", 10, 1, 0, 0)] if case == "D06" else
             [("ATOMIC_COMMITTED", 10, 2, 0, 0)] if case == "D07" else
             [("TRADE_REQUEST", 5, 6000, 1, 100000)])
    rows = dict(package_ids=[(1, 2 if case == "D09" else 1, 0)],
                package_values=[(2 if hedge else 5 if case == "D05" else 10, 90,
                                 100 if case == "D05" else 40, 5 if case == "D07" else 1,
                                 2 if case == "D07" else 0, 2 if case == "D07" else 0,
                                 4 if hedge else 2, 0, 40 if hedge else 10, 40 if hedge else 0, 0, 0)],
                package_flags=[(False, False, False, False, case in ("D05", "D06"), case == "D06", False, True, hedge)],
                package_risk=[(0, 0, 0, 49e-9 if case == "D09" else 27e-9, 3.5 if case == "D09" else 3, 0, 0, 7) if hedge else (0,) * 8],
                package_risk_valid=[(hedge,) * 8],
                leg_ids=[(1, i+1) for i in range(len(leg_values))], leg_values=leg_values,
                balance_ids=[(1, account, currency) for account, currency in terminal],
                balance_counts=list(terminal.values()),
                trace_ids=[(1, node, oid) for _, _, _, node, oid in trace],
                trace_valid=[(True, bool(node), bool(oid)) for _, _, _, node, oid in trace],
                trace_values=[(at, count) for _, at, count, _, _ in trace],
                mandate_ids=[(1, 0, 0)] if hedge else [(0, 0, 0)],
                mandate_values=[(4 if case == "D09" else 0, .00001, .0001)] if hedge else [(0, 0, 0)],
                mandate_clocks=[(0, 0, 1000)] if hedge else [(0, 0, 0)], mandate_valid=[hedge])
    if case == "D07":
        rows.update(match_ids=[(1, _EVENT + 2, 77)], match_valid=[(True,) * 3], match_values=[(2, 10, 10)])
    metadata = _metadata(base)
    metadata.update(policies=["hedge_after_primary" if hedge else "concurrent_best_effort" if case == "D05" else "sim_account_atomic" if case == "D06" else "modeled_native_spread"],
                    loci=["client" if hedge or case == "D05" else "native_modeled"],
                    reasons=["ATOMIC_CHILD_NOT_FULLY_FILLED" if case == "D06" else None],
                    adverse_status=["AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE" if hedge else "NOT_CONFIGURED"],
                    leg_dispositions=["WORKING" if hedge and i == 0 else "TERMINAL" for i in range(len(leg_values))],
                    leg_units=["lots"] * len(leg_values), trace_kinds=[r[0] for r in trace],
                    trace_reasons=["ATOMIC_CHILD_NOT_FULLY_FILLED" if case == "D06" else None for _ in trace])
    return _soa(PACKAGE_SCHEMA, rows, **metadata)


def case_result(case_id):
    """Return a fresh complete source-shaped synthetic tree; never invoke native."""
    if case_id == "D01N":
        from .bracket_golden import result
        return result()
    if case_id not in CASES:
        raise ValueError(MISSING_FIXTURES.get(case_id, "unsupported synthetic case"))
    result = d04_result()
    native = result.native
    result.metadata = dict(evidence="SYNTHETIC_TEST_ONLY", case_id=case_id,
                           financial_account_evidence=False)
    native.order_execution = _orders(case_id, native.order_execution)
    result.observation_history, native.observation_history = _history(case_id)
    native.nav = native.collateral_adjusted_value = _NAV[case_id]
    postings = _POSTINGS[case_id]
    hedge = case_id in ("D08", "D09")
    native.accepted_operations = 10 if hedge else 9 if case_id == "D07" else 3
    native.last_committed_operation = _OP + native.accepted_operations - 1
    native.posting_count = native.audit_posting_rows = len(postings)
    terminal = _wallet(_STATES[case_id][-1])
    values = dict(balance_keys=("uint32", list(terminal)), balance_counts=("int64", list(terminal.values())),
                  liquidity_counts=("int64", [(sum(v[:3]), v[0], v[1], 0, 0) for v in terminal.values()]),
                  carry_liquidity=("int64", [(a, c, v[0], v[1], 0, 0, 0, 0, 0, 0) for (a, c), v in terminal.items()]),
                  account_nav=("float64", [_NAV[case_id]]),
                  posting_metadata=("int64", [(_OP+op, _OP+op, at, at, 0, c, bucket) for op, at, c, bucket, _, _ in postings]),
                  posting_counts=("int64", [(before, after) for *_, before, after in postings]))
    if hedge:
        position = -30000 if case_id == "D08" else 10000
        end = 28 if case_id == "D08" else 30
        values.update(position_keys=("uint32", [(0, 0)]), position_lots=("int64", [position]),
                      position_basis=("float64", [10]), position_realized_counts=("int64", [0]),
                      position_posting_keys=("int64", [(_OP+7, _OP+7, 16, 16, 0, 0), (_OP+8, _OP+8, 22, 22, 0, 0), (_OP+9, _OP+9, end, end, 0, 0)]),
                      position_posting_lots=("int64", [(0, -20000), (-20000, -25000), (-25000, position)]),
                      position_posting_basis=("float64", [(0, 10), (10, 10), (10, 10)]),
                      reservation_metadata_u64=("uint64", [(1, 0, 1, 0)]),
                      reservation_resources=("int64", [(1, 0, 700000)]))
    for name, (dtype, rows) in values.items():
        setattr(native, name, _frozen(rows, dtype))
    return result


def write_case_packet(output, case_id, result=None):
    """Parent-seal-only custody helper; provenance never claims native evidence."""
    from .combined_requests import build, identity
    from .packets import read_packet, write_packet

    request = build(case_id)
    receipt = write_packet(output, case_result(case_id) if result is None else result,
                           binding=dict(case_id=case_id, request_sha256=identity(request)),
                           provenance=dict(kind="synthetic_test", fixture="SYNTHETIC_TEST_ONLY"))
    return request, read_packet(output, manifest_sha256=receipt["manifest_sha256"])
