"""CL01 - AG672-B H1b with explicit opening rights, Long and Short.

Independent review. All expected tables are integers worked out by hand from the
order tape; no expected value comes from an engine result or an AG helper.

Tape (submit latency 2, cancel latency 2, amend latency 0, receipt +3, fee 1 per fill):
  opening 6 lots @100, alpha a owns 4, alpha b owns 2
  300 (b) adds 2 lots at 90/110, sent t10, working t12
  101 (a) closes 4 lots at 95/105 reduce-only, sent t14, working t16
  t20 two lots trade, t25 b edits 300, t30 one lot, t34 three lots offered
Loss of a close lot is 5 plus fee 1. The peer at 90/110 can only improve the basis.
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_seeded_owner_priority import amend

ROUND, SEED = "CL01", 0  # exhaustive tables, no random draw
FEE = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=1)
SPLIT = {1: ((0, 0, "a", 4), (0, 0, "b", 2)), -1: ((0, 0, "a", -4), (0, 0, "b", -2))}


def emit(kind, plan, expected, observed, **extra):
    tid = os.environ.get("PYTEST_CURRENT_TEST", "?").split(" (")[0].split("::")[-1]
    rec = dict(round=ROUND, test_id=tid, kind=kind, seed=SEED,
               request_hash=getattr(plan, "identity", None), expected=expected, observed=observed, **extra)
    if path := os.environ.get("AG_TRACE_PATH"):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
    if path := os.environ.get("AG_WORKLOAD_RECEIPT_PATH"):
        p = Path(path)
        data = json.loads(p.read_text()) if p.exists() else []
        if all(row["test_id"] != tid for row in data):
            data.append(dict(round=ROUND, test_id=tid, kind=kind, seed=SEED))
        p.write_text(json.dumps(data, indent=1) + "\n")


def diff(expected, observed, path="root"):
    """First differing path, None when equal. Types must match as well."""
    if type(expected) is not type(observed):
        return path
    if isinstance(expected, dict):
        if set(expected) != set(observed):
            return path + ".keys"
        return next((d for k in expected if (d := diff(expected[k], observed[k], f"{path}.{k}"))), None)
    if isinstance(expected, (list, tuple)):
        if len(expected) != len(observed):
            return path + ".len"
        return next((d for i, (x, y) in enumerate(zip(expected, observed)) if (d := diff(x, y, f"{path}[{i}]"))), None)
    return None if expected == observed else path


def pages(out, name):
    return out.physical.financial_audit_page(name, 0)["rows"]


def ledger(out, cash):
    """Replay each posting. Returns wallet(t) -> [available, reserved] after all rows at t."""
    led, series = {"Available": cash, "Reserved": 0}, []
    for row in pages(out, "account.cash_postings"):
        assert (row["account"], row["currency"]) == (0, 1)
        assert led[row["bucket"]] == row["before_count"]
        assert row["after_count"] >= 0
        led[row["bucket"]] = row["after_count"]
        series.append((row["economic_at"], led["Available"], led["Reserved"]))
    assert [s[0] for s in series] == sorted(s[0] for s in series)

    def wallet(at):
        return next(([a, r] for t, a, r in reversed(series) if t <= at), [cash, 0])

    return wallet


def receipts(out):
    return [[r.order_id, r.owner, r.report.kind, r.report.economic_at, r.report.received_at,
             r.report.working, r.signed_lots, r.physical_realized_count, r.reason] for r in out.receipts]


def tape(side, edit, *, cash=20000, mark=100.0, average=100.0, horizon=60, extra=(), later=None, own=None):
    add, close = 100 - 10 * side, 100 - 5 * side
    orders = [_command(300, 10, 0, side, 2, add), _command(101, 14, 0, -side, 4, close, reduce_only=True)]
    if edit == "cancel":
        orders.append(cancel(301, 300, 25))
    elif edit == "reduce":
        orders.append(amend(301, 300, 25, 1, add))
    if own is not None:
        orders.append(amend(102, 101, 25, own, close))
    orders += extra
    quotes = [_quote(1, 20, -side, 2, close)] + list(later if later is not None else (
        _quote(2, 30, -side, 1, close), _quote(3, 34, -side, 3, close), _quote(4, 40, side, 5, add)))
    raw = gross(tuple(sorted((o for o in orders if o.available_at <= horizon), key=lambda o: o.available_at)),
                tuple(q for q in quotes if q.available_at <= horizon),
                opening_lots=6 * side, horizon=horizon, mark=mark, fees=(FEE,)).financial
    return FinancialExecutionRequestV1(financial=replace(
        raw, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 6 * side, average, 0),)))


def bind(req, *, split=None, side=1, owners=None, **kw):
    names = owners or {300: "b", 301: "b", 101: "a", 102: "a", 400: "b", 401: "b"}
    ids = [row.command.command_id for row in req.financial.order_bundle.scheduled_commands]
    return SharedNettingV1.from_orders(financial_request=req, command_owners=tuple((i, names[i]) for i in ids),
                                       opening_splits=SPLIT[side] if split is None else split, **kw)


# [available, reserved] after the last posting at each clock.
TABLE = {
    "cancel": {11: [20000, 0], 12: [19998, 2], 16: [19974, 26], 20: [19975, 14], 25: [19975, 14],
               27: [19977, 12], 30: [19977, 6], 34: [19977, 0], 40: [19977, 0]},
    "reduce": {11: [20000, 0], 12: [19998, 2], 16: [19974, 26], 20: [19975, 14], 25: [19976, 13],
               27: [19976, 13], 30: [19976, 7], 34: [19976, 1], 40: [19976, 0]},
}
# NAV at mark 100 when the study stops at that clock. After t40 the reduced peer
# holds one lot bought 10 better than the mark.
NAV = {"cancel": {18: 20000, 22: 19989, 28: 19989, 32: 19983, 36: 19977, 60: 19977},
       "reduce": {18: 20000, 22: 19989, 28: 19989, 32: 19983, 36: 19977, 60: 19986}}


@pytest.mark.parametrize("edit", ["cancel", "reduce"])
@pytest.mark.parametrize("side", [1, -1])
def test_partial_close_releases_only_filled_lots(side, edit):
    plan = bind(tape(side, edit), side=side)
    out = plan.simulate()
    wallet = ledger(out, 20000)
    expected = {"wallet": TABLE[edit], "nav": NAV[edit]}
    observed = {"wallet": {t: wallet(t) for t in TABLE[edit]}, "nav": {}}
    for cut in NAV[edit]:
        stopped = bind(tape(side, edit, horizon=cut), side=side).simulate()
        assert float(stopped.physical.nav).is_integer()
        observed["nav"][cut] = int(stopped.physical.nav)
    s = side
    expected["receipts"] = [
        [300, "b", "Accepted", 12, 15, 2, 0, 0, None],
        [101, "a", "Accepted", 16, 19, 4, 0, 0, None],
        [101, "a", "Filled", 20, 23, 2, -2 * s, -10, None],
        *([[300, "b", "Amended", 25, 28, 1, 0, 0, None]] if edit == "reduce" else
          [[300, "b", "Canceled", 27, 30, 0, 0, 0, None]]),
        [101, "a", "Filled", 30, 33, 1, -s, -5, None],
        [101, "a", "Filled", 34, 37, 0, -s, -5, None],
        *([[300, "b", "Filled", 40, 43, 0, s, 0, None]] if edit == "reduce" else []),
    ]
    observed["receipts"] = receipts(out)
    lots = {22: (4, 2), 23: (2, 2), 33: (1, 2), 37: (0, 2), 43: (0, 3 if edit == "reduce" else 2)}
    expected["owned"] = {t: [a * s, b * s] for t, (a, b) in lots.items()}
    observed["owned"] = {t: [out.received_lots(t)[0, 0, "net", k] for k in "ab"] for t in lots}
    expected["fees"] = [1] * (4 if edit == "reduce" else 3)
    observed["fees"] = [row["count"] for row in pages(out, "account.fees")]
    emit("new", plan, expected, observed, side=side, edit=edit)
    assert diff(expected, observed) is None


# Basis 100.5/99.5: each lot loses 5.5. One-lot fills book 6 (half even), two lots 11,
# three 16, four 22. The dearest split of four is 24 and of two is 12.
ROUNDED = {
    "cancel": {16: [19970, 30], 20: [19972, 16], 27: [19974, 14], 30: [19974, 7], 34: [19974, 0]},
    "reduce": {16: [19970, 30], 20: [19972, 16], 25: [19973, 15], 30: [19973, 8], 34: [19973, 1]},
}


@pytest.mark.parametrize("edit", ["cancel", "reduce"])
@pytest.mark.parametrize("side", [1, -1])
def test_half_count_basis_reserves_the_dearest_split_of_the_leaves(side, edit):
    plan = bind(tape(side, edit, average=100 + 0.5 * side), side=side)
    out = plan.simulate()
    wallet = ledger(out, 20000)
    expected = {"wallet": ROUNDED[edit], "realized": [-11, -6, -6]}
    observed = {"wallet": {t: wallet(t) for t in ROUNDED[edit]},
                "realized": [r.physical_realized_count for r in out.receipts if r.order_id == 101 and r.signed_lots]}
    emit("new", plan, expected, observed, side=side, edit=edit)
    assert diff(expected, observed) is None


@pytest.mark.parametrize("over", [0, 1])
@pytest.mark.parametrize("edit,freed", [("cancel", 2), ("reduce", 1)])
@pytest.mark.parametrize("side", [1, -1])
def test_every_released_count_is_spendable_once(side, edit, freed, over):
    """Cash is the binding limit: 300 of open profit at the mark covers all margin.

    26 = 2 for the peer + 24 for the close, nothing left. The two-lot print costs 11
    of the 12 it held, so exactly one count is free at t23. The edit frees 1 or 2 more.
    """
    add = 100 - 10 * side
    extra = (_command(400, 21, 0, side, 1 + over, add), _command(401, 28, 0, side, freed + over, add))
    plan = bind(tape(side, edit, cash=26, mark=100 + 50.0 * side, extra=extra, later=()), side=side)
    out = plan.simulate()
    wallet = ledger(out, 26)
    kind = {r[0]: [r[2], r[3], r[8]] for r in receipts(out) if r[0] in (400, 401)}
    after = {16: [0, 26], 20: [1, 14]}
    if over:
        # 400 asks for two and is refused; the edit then leaves 1 + freed, enough for 401.
        expected = {"400": ["Rejected", 23, "INSUFFICIENT_NATIVE_CURRENCY"], "401": ["Accepted", 30, None],
                    "wallet": {**after, 23: [1, 14], 30: [0, 15]}}
    else:
        expected = {"400": ["Accepted", 23, None], "401": ["Accepted", 30, None],
                    "wallet": {**after, 23: [0, 15], 30: [0, 15]}}
    observed = {"400": kind[400], "401": kind[401], "wallet": {t: wallet(t) for t in expected["wallet"]}}
    emit("new", plan, expected, observed, side=side, edit=edit, over=over)
    assert diff(expected, observed) is None


@pytest.mark.parametrize("cash", [25, 26])
@pytest.mark.parametrize("side", [1, -1])
def test_one_count_short_refuses_the_close(side, cash):
    plan = bind(tape(side, "none", cash=cash, mark=100 + 50.0 * side), side=side)
    out = plan.simulate()
    first = next(r for r in receipts(out) if r[0] == 101)
    expected = [101, "a", "Accepted", 16, 19, 4, 0, 0, None] if cash == 26 else [
        101, "a", "Rejected", 16, 19, 0, 0, 0, "INSUFFICIENT_NATIVE_CURRENCY"]
    observed = first
    wallet = ledger(out, cash)
    held = {"held": [0, 26] if cash == 26 else [23, 2]}
    emit("new", plan, {"first": expected, **held}, {"first": observed, "held": wallet(16)}, side=side, cash=cash)
    assert diff(expected, observed) is None
    assert wallet(16) == held["held"]


@pytest.mark.parametrize("side", [1, -1])
def test_own_amend_after_partial_keeps_one_leaf(side):
    # Total 4 -> 3 with two filled leaves one: hold 5 + 1 and the peer's 2.
    plan = bind(tape(side, "none", own=3), side=side)
    out = plan.simulate()
    wallet = ledger(out, 20000)
    expected = {"wallet": {20: [19975, 14], 25: [19981, 8], 30: [19981, 2], 34: [19981, 2]},
                "lots": [-2 * side, -side]}
    observed = {"wallet": {t: wallet(t) for t in expected["wallet"]},
                "lots": [r.signed_lots for r in out.receipts if r.order_id == 101 and r.signed_lots]}
    emit("new", plan, expected, observed, side=side)
    assert diff(expected, observed) is None


def original(side, edit):
    """AG672-B H1b tape: the six lots come from order 100, not from the opening book."""
    add, close = 100 - 10 * side, 100 - 5 * side
    orders = (_command(100, 2, 0, side, 6, 100), _command(300, 10, 0, side, 2, add),
              _command(101, 14, 0, -side, 4, close, reduce_only=True),
              cancel(301, 300, 25) if edit == "cancel" else amend(301, 300, 25, 1, add))
    return gross(orders, (_quote(1, 6, side, 6, 100), _quote(2, 20, -side, 2, close)), fees=(FEE,))


@pytest.mark.parametrize("edit", ["cancel", "reduce"])
@pytest.mark.parametrize("side", [1, -1])
def test_original_red_tape_is_still_refused_without_opening_rights(side, edit):
    with pytest.raises(ValueError) as err:
        SharedNettingV1.from_orders(financial_request=original(side, edit),
                                    command_owners=((100, "a"), (300, "b"), (101, "a"), (301, "b")))
    expected = "shared reductions cannot consume unconfirmed or foreign opening lots"
    emit("guard", None, expected, str(err.value), side=side, edit=edit)
    assert str(err.value) == expected


@pytest.mark.parametrize("case,message", [
    ("one_short", "shared reductions exceed the owner's uncommitted opening lots"),
    ("amend_up", "shared reductions exceed the owner's uncommitted opening lots"),
    ("stranger", "shared reductions cannot consume unconfirmed or foreign opening lots"),
])
@pytest.mark.parametrize("side", [1, -1])
def test_rights_boundary_per_owner(side, case, message):
    split = {"one_short": ((0, 0, "a", 3 * side), (0, 0, "b", 3 * side))}.get(case, SPLIT[side])
    owners = {300: "b", 101: "c", 102: "c"} if case == "stranger" else None
    req = tape(side, "none", own=5 if case == "amend_up" else 4)
    with pytest.raises(ValueError) as err:
        bind(req, side=side, split=split, owners=owners)
    emit("guard", None, message, str(err.value), side=side, case=case)
    assert str(err.value) == message


@pytest.mark.parametrize("side", [1, -1])
def test_later_prints_cannot_move_the_prefix(side):
    close = 100 - 5 * side
    base = bind(tape(side, "reduce"), side=side)
    other = bind(tape(side, "reduce", later=(_quote(7, 30, -side, 2, close + 20 * side),)), side=side)
    seen = []
    for plan in (base, other):
        out = plan.simulate()
        seen.append({"receipts": [r for r in receipts(out) if r[3] < 30],
                     "cash": [[r["economic_at"], r["bucket"], r["before_count"], r["after_count"]]
                              for r in pages(out, "account.cash_postings") if r["economic_at"] < 30]})
        tail = [r for r in receipts(out) if r[3] >= 30]
        seen[-1]["tail"] = len(tail)
    tails = [row.pop("tail") for row in seen]
    emit("new", base, seen[0], seen[1], side=side, tails=tails)
    assert len(seen[0]["receipts"]) == 4 and tails[0] != tails[1]
    assert diff(*seen) is None


def test_comparator_catches_one_count_and_the_fee_only_answer():
    plan = bind(tape(1, "cancel"))
    wallet = ledger(plan.simulate(), 20000)
    observed = {t: wallet(t) for t in TABLE["cancel"]}
    assert diff(TABLE["cancel"], observed) is None
    for at in observed:
        for slot in (0, 1):
            wrong = {t: list(v) for t, v in TABLE["cancel"].items()}
            wrong[at][slot] += 1
            assert diff(wrong, observed) == f"root.{at}[{slot}]"
    # AG expected 2 + 2 at t20, that is fees without the loss of 5 per lot.
    assert observed[20][1] - 4 == 2 * 5
    assert Fraction(2 * (100 - 95)) == 10
    emit("guard", plan, TABLE["cancel"], observed)
