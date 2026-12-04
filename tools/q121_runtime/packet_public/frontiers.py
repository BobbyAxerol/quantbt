"""Independent literal boundary checks, not a matcher or accounting engine."""
from collections import Counter
from fractions import Fraction

from .requests import CASES, golden


def need(ok, message):
    if not ok:
        raise ValueError("Packet A frontier: " + message)


def _map(rows, width):
    need(type(rows) in (tuple, list) and all(len(row) == width for row in rows), "row arity")
    keys = [row[0] for row in rows]
    need(len(set(keys)) == len(keys), "duplicate row identity")
    return {row[0]: tuple(row) for row in rows}


def select(rows, *, at, phase, report_id=None, event_id=None):
    matches = [row for row in rows if row.at == at and row.phase == phase and row.actor == "native"
               and (report_id is None or row.report_id == report_id)
               and (event_id is None or row.event_id == event_id)]
    need(len(matches) == 1, "unique actor/phase/report/event frontier required")
    return matches[0]


def check(case, row):
    need(case in CASES, "registered literal")
    expected = golden(case)["snapshots"][0]
    need(row.schema_version == 1 and row.at == expected["at"] and row.actor == "native",
         "literal schema/actor/time")
    phase = "corrective_dispatch_completed" if case == "G03" else "native_report_applied"
    need(row.phase == phase, "report boundary is not terminal or next decision")
    need(tuple(row.clocks) == (expected["at"],)*3, "report clocks")
    need((row.report_id is not None or case == "G03") and row.event_id > 0 and row.committed_operation_id is not None,
         "report/event/operation provenance")
    balances = {(a, c): tuple(v) for a, c, v in row.balances}
    known = {(a, c): tuple(v) for a, c, v in row.known_balances}
    need(len(balances) == len(row.balances) == 2 and len(known) == len(row.known_balances) == 2,
         "balance identity cardinality")
    for currency, symbol in enumerate(("Q", "A")):
        total, reserved, available = map(int, expected["ledger"][symbol])
        need(balances[(0, currency)] == (available, reserved, 0, 0, 0, 0, 0), "native money/reserve")
        need(len(known[(0, currency)]) == 7
             and all(type(x) is int for x in known[(0, currency)])
             and sum(known[(0, currency)][:3]) == total
             and known[(0, currency)][2:] == (0,)*5,
             "received principal is distinct from native encumbrance")
        need(available + reserved == total, "literal encumbrance equation")
    need(not row.positions and not row.known_positions, "spot is not derivative inventory")
    orders = _map(row.orders, 9)
    need(set(orders) == {10000, 10001, 10002}, "entry/TP/stop identities")
    requests = _map(row.order_requests, 11)
    need(set(requests) == set(orders), "order request join")
    labels = {"e": 10000, "t": 10001, "s": 10002}
    for label, filled, working, committed, pending_cancel, terminal in expected["orders"]:
        record = orders[labels[label]]
        oid, task, revision, state, pending, quantities, actual, reservation, resources = record
        original, accepted, cumulative, leaves, live, submitted, remainder = quantities
        need((task, revision, original) == (77, 1, 10 if label == "e" else 4 if label == "t" else 6),
             "actual order demand identity")
        need(cumulative == actual == int(filled) and live == int(working)
             and remainder == int(terminal), "actual fill/working/terminal quantities")
        need((pending is not None and pending[1] == "cancel") == pending_cancel,
             "cancel-pending is still an obligation")
        need(leaves == accepted - cumulative and live + submitted == int(committed), "leaves conservation")
        need(requests[oid][1:4] == (0, 0, 1 if label == "e" else -1), "request account/symbol/side")
        need(requests[oid][8:10] == (original, 100 if label == "e" else 110 if label == "t" else 94),
             "request lots and price")
        need(tuple(requests[oid][10]) == (label != "e", False), "protection reduce-only flags")
        resources = [tuple(item) for item in resources]
        need(resources == ([] if int(committed) == 0 else [(1, int(committed))]),
             "actual reserve is backed by executable inventory")
        if label == "t":
            need(state in {"Working", "PartiallyFilled"} and requests[oid][4:8] == ("limit", "gtd", 100, "lots"),
                 "TP remains executable with parent GTD")
        if label == "s" and case != "G03":
            need(state == ("Rejected" if case == "G01" else "Expired") and pending is None
                 and not resources, "rejected/expired stop has no reservation")
            need(requests[oid][4:8] == ("limit", "gtd", 5 if case == "G02" else 100, "lots"),
                 "native child expiry differs from parent")
    policies = _map(row.policies, 6)
    need(set(policies) == {1}, "one owning algorithm")
    _, known_at, state, reason, quantity, protection = policies[1]
    need(known_at == row.at and tuple(quantity[:2]) == (10, 10), "known algorithm prefix")
    exits = 5 if case == "G03" else 0
    need(tuple(quantity[6:]) == (10, exits), "gross entry and exit are distinct")
    open_lots = 10 - exits
    committed = 5 if case == "G03" else 4
    pending = 2 if case == "G03" else 10
    need(tuple(protection[:4]) == (open_lots, open_lots, committed, pending), "pending vs allocatable definition")
    need(open_lots - committed == (0 if case == "G03" else 6), "allocatable protection")
    need((state, reason) == (("Incomplete", "KNOWN_CANCEL_REJECTED") if case == "G03" else ("Running", None)),
         "parent disposition")
    children = {child[1]: child for child in row.children}
    need(len(children) == len(row.children) == 3 and set(children) == set(orders), "child ownership identities")
    for oid, child in children.items():
        _, _, role, filled, working, commitment, child_pending, terminal = child
        order = orders[oid]
        need(child[0] == 1 and filled == order[6] and working == order[5][4]
             and commitment == order[5][4] + order[5][5]
             and child_pending == (None if order[4] is None else order[4][1])
             and terminal == (order[3] in {"Filled", "Rejected", "Expired", "Canceled"}),
             "child actual quantity/pending/terminal join")
        wanted_role = "Entry" if oid == 10000 else "TakeProfit { target: 0 }" if oid == 10001 else "Stop"
        need(role == wanted_role, "child policy role")
    terminals = _map(row.order_terminals, 4)
    if case != "G03":
        need(terminals[10002][1] == ("Rejected" if case == "G01" else "Expired")
             and tuple(terminals[10002][2]) == (5, 5, 5),
             "actual terminal reason/clock")
    else:
        need(orders[10001][4] is None and tuple(orders[10002][4]) == (10004, "cancel")
             and set(terminals) == {10000},
             "failed TP cancel and corrective stop cancel have distinct commands")
    return dict(status="PASS_LITERAL_FRONTIER", case=case, at=row.at, phase=row.phase,
        open_lots=open_lots, pending_stop_lots=pending, allocatable_lots=open_lots-committed,
        direct_activation_trigger_flags="NOT_PRESENT_IN_FRONTIER_GETTERS")


def ledger_prefix(row, *, fills):
    """Pure principal arithmetic from authored fill facts, not requested amounts."""
    wallet = Counter({0: 2000, 1: 0})
    for at, side, lots, price in fills:
        if at <= row.at:
            principal = Fraction(lots)*Fraction(price)
            need(principal.denominator == 1, "integer principal counts")
            wallet[0] -= side*int(principal)
            wallet[1] += side*lots
    actual = {c: sum(counts[:3]) for account, c, counts in row.balances if account == 0}
    need(actual == dict(wallet), "actual-fill principal equation")
    return dict(wallet)
