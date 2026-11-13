"""Authored literal boundaries and codec-only controls, never native outputs."""
from copy import deepcopy
from types import SimpleNamespace as NS

from tools.q121_runtime.limited165.bracket_golden import result as legacy_codec_control


def frontier(case):
    race = case == "G03"
    at, q, base, reserved = (6, 1502, 5, 5) if race else (5, 1000, 10, 4)
    balance = [(0, 0, [q, 0, 0, 0, 0, 0, 0]),
               (0, 1, [base-reserved, reserved, 0, 0, 0, 0, 0])]
    orders = [
        (10000, 77, 1, "Filled", None, [10, 10, 10, 0, 0, 0, 0], 10, None, []),
        (10001, 77, 1, "PartiallyFilled" if race else "Working", None,
         [4, 4, 2 if race else 0, 2 if race else 4, 2 if race else 4, 0, 0],
         2 if race else 0, 101, [(1, 2 if race else 4)]),
        (10002, 77, 1, "PartiallyFilled" if race else "Expired" if case == "G02" else "Rejected",
         [10004, "cancel"] if race else None,
         [6, 6 if race or case == "G02" else 0, 3 if race else 0,
          3 if race else 6 if case == "G02" else 0, 3 if race else 0, 0, 0 if race else 6],
         3 if race else 0, 102 if race else None, [(1, 3)] if race else []),
    ]
    requests = [(10000, 0, 0, 1, "limit", "gtc", None, "lots", 10, 100, [False, False]),
        (10001, 0, 0, -1, "limit", "gtd", 100, "lots", 4, 110, [True, False]),
        (10002, 0, 0, -1, "limit", "gtd", 5 if case == "G02" else 100,
         "lots", 6, 94, [True, False])]
    known = deepcopy(balance)
    if case == "G02":
        known[1][2][:2] = [0, 10]  # Expiry committed; client release feedback not delivered yet.
    return NS(schema_version=1, event_id=700, report_id=None if race else 300, at=at, microstep=1,
        phase="corrective_dispatch_completed" if race else "native_report_applied",
        actor="native", clocks=[at]*3, dispatch_clocks=[at]*3, committed_operation_id=8,
        balances=balance, known_balances=known, positions=[], known_positions=[],
        orders=orders, order_requests=requests,
        order_terminals=[(10000, "Filled", [1, 1, 1], 3)] + ([] if race else [
            (10002, "Expired" if case == "G02" else "Rejected", [5, 5, 5], 8)]),
        policies=[(1, at, "Incomplete" if race else "Running", "KNOWN_CANCEL_REJECTED" if race else None,
            [10, 10, 0, 0, 0, 0, 10, 5 if race else 0],
            [5, 5, 5, 2, 5] if race else [10, 10, 4, 10, 3])],
        children=[(1, row[0], role, row[6], row[5][4], row[5][4],
                   "cancel" if race and row[0] == 10002 else None,
                   row[3] in ("Filled", "Rejected", "Expired"))
                  for row, role in zip(orders, ("Entry", "TakeProfit { target: 0 }", "Stop"), strict=True)])


def codec_result(case="G01"):
    """Full historical synthetic schema plus new fields; not a G-account oracle.

    The legacy synthetic financial suffix is deliberately kept distinct from
    the literal frontier. Tests must never call it an actual strategy trace.
    """
    value = legacy_codec_control()
    value.native.order_execution.business_responses = ([
        (520001, 521, 0, 10002, 10002, 1, [5, 5, 5, 5], 0, "place_rejected", False, True)]
        if case == "G01" else [] if case == "G02" else [
        (520001, 521, 0, 10003, 10001, 1, [6, 6, 6, 6], 0, "cancel_rejected", False, True),
        (520002, 521, 1, 10004, 10002, 1, [8, 8, 8, 8], 0, "cancel_accepted", False, True)])
    value.native.order_execution.report_frontiers = [frontier(case)]
    value.metadata = dict(value.metadata,
        synthetic_fixture_kind="CODEC_SCHEMA_CONTROL_NOT_MATCHED_PARENT_ACCOUNT")
    return value
