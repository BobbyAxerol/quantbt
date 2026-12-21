"""Reconstruct selected AG501–515 economics from inputs without the exp column."""

from decimal import Decimal
import json
from pathlib import Path
import sys


def expected(i, p):
    if i == 501 and "tail_qty" in p:
        qty = 1 + int(p["at"] >= 8)
        amend = p["observed"] + 3 >= 7
        take = amend and p["cross"]
        held = (
            (5 - qty) * 100 if p["at"] < 9 else (300 if take else 303 if amend else 0)
        )
        return dict(
            cash_at=[[20000 - held - 100 * qty, held], [qty, 0]],
            reasons=["POST_ONLY_WOULD_TAKE"] if take else [],
        )
    if i == 503 and "book_kind" in p:
        depth = 2 if p["book_kind"] == "out_of_limit" else 3
        extra = min((p["budget_base"] - 100) // 101, depth)
        left = p["budget_base"] - 100 - extra * 101
        cost = 100 + int(p["unit"] == "quote_fee_inclusive")
        rollback = p["tif"] == "fok" and left >= cost
        fills = [[11, 100, 1]] if rollback else [[10, 100, 1], [10, 101, extra]]
        return dict(fills=fills, fees=[1] * len(fills))
    if i == 504 and "arrival_order" in p and "cut" in p:
        first = p["first"]
        peer = 882 - first
        old = p["arrival_order"] == "old_before_reset"
        t = 28 if old else 30
        tail = (
            [(peer, 1 + old)]
            if p["edit"]
            else [(first, 1)] + ([(peer, 1)] if old else [])
        )
        orders = [(first, 22, 1), (first, 24, 1)] + [(oid, t, q) for oid, q in tail]
        return dict(
            fills=[[oid, ts, ts + 4, q, 61] for oid, ts, q in orders],
            queue_counters_2_4=[2 + old, 3],
        )
    if i == 505 and "cut" in p:
        ts = 11 if p["observed"] >= 7 else 13
        fees = [3] + [1 if ts >= p["fee_at"] else 3] * 2
        return dict(
            fees=fees,
            cash=[300 - sum(fees), 0],
            fills=[[10, 5, 9, 1], [14, ts, ts + 4, 1], [15, ts, ts + 4, 1]],
        )
    if i == 506 and "cap2" in p:
        repl = p["gap_px"] >= 130 and p["cap2"] > 1
        return dict(
            sib4_cancel_code=5,
            sib4_status="CANCELED",
            fills=[
                ["entry", 2, 100],
                ["prior", 1, p["gap_px"]],
                ["repl", 1, 130] if repl else ["tp", 1, 131],
            ],
        )
    if i == 507 and "bar1_high" in p:
        hit = p["bar1_high"] >= 92 and p["bar1_vol"] > 0
        return dict(
            base_remaining=2 - hit,
            fills=[[100, 180000000000, 95, 1]]
            + ([[101, 240000000000, 92, 1]] if hit else []),
        )
    if i == 508 and "close_funding_rate" in p:
        px = p["open_price"]
        q = 19 * p["side"]
        nav = 1000 + q * (px - 100)
        pay = q * px * float(p["close_funding_rate"]) if nav > 0 else 0
        return dict(
            reference=px,
            equity=nav - pay,
            funding=pay,
            funding_applied=nav > 0,
            reason=None if nav > 0 else "liquidation",
        )
    if i == 509 and "swap_order" in p:
        amended = p["swap_order"] == "amend_first"
        final = (
            [(103, p["amend_lots"] - 2), (105, 7 - p["amend_lots"])]
            if amended
            else [(105, 4), (106, 1)]
        )
        orders = [(101, 5, 10), (102, 10, 6), (103, 15, 2)] + [
            (oid, 19, q) for oid, q in final
        ]
        return dict(
            pos={"long": 4 - int(amended), "short": -7 + int(amended)},
            fills=[[oid, t, t + p["feedback"], q] for oid, t, q in orders],
        )
    if i == 510 and "opening_cash" in p:
        lots = p["scale"]
        a = p["a_slices"]
        admit = p["opening_cash"] - 2 * (a + 1) >= 20 * 10 * lots
        return dict(
            final_cash=p["opening_cash"] - 2 * (a + admit),
            fee_count=a + admit,
            fills=[["a", 6 * lots // a]] * a + ([["b", 4 * lots]] if admit else []),
        )
    if i == 510 and "base" in p:
        a = int(p["base"])
        return dict(
            accepted=[str(a), str(int(p["funds"]) - a if p["allow_partial"] else 0)]
        )
    if i == 511 and "clip" in p:
        lots = p["clip"] + 1
        fees = {"amend": 4, "cancel": lots, "below_filled": 5}[p["action"]]
        return dict(fees=fees, cash=[20000 - lots * p["side"] - fees, 0])
    if i == 512 and "lots" in p:
        rev = int(not p["hedge"])
        debit = p["lots"] * (1 + rev)
        return dict(revision=rev, amount=-debit, wallet_avail=1000 - debit)
    if i == 512 and "economic_at" in p:
        return dict(entitlement_lots=1, payment_amount=-2, revision=1)
    if i == 513 and "horizon" in p:
        if p["horizon"] < 24:
            return dict(terminal_at_ns=None, pending=["carry.entitlements:0:1001"])
        flow = round(-100 * Decimal(p["rate"]))
        return dict(
            payment_amount=flow,
            cashflows=[flow] if flow else [],
            terminal_at_ns=None if flow else 24,
        )
    if i == 513 and "revised_rate" in p:
        old, new = (
            round(-100 * Decimal(p[key])) for key in ("initial_rate", "revised_rate")
        )
        if old:
            return dict(
                payment_amount=new, cashflows=[old, new - old], terminal_at_ns=33
            )
        return dict(amount=new, revision=1, terminal_at_ns=33 if new else 24)
    if i == 514 and "late" in p:
        return dict(
            report_times=[16, 16 + int(p["late"]), 18],
            release_count=1,
            balance_0_1=[90, 0, 11, 0],
        )
    if i == 514 and "overpaid" in p:
        return dict(order_quantities=[4, 4, 3, 1, 0, 0, 1], correction_count=1)
    if i == 515 and "conv_price" in p:
        px = p["conv_price"]
        return dict(
            balances=[[104 + 87 * px, 0], [0, 0], [91 + 110 * px, 0], [0, 0]],
            fee702_reporting=6,
        )
    if i == 515 and "second_fx_at" in p:
        return dict(closed_values=[2, 580, 18, 1], eligible_collateral=[539, 641])
    return {}


def check(i, p, g):
    if i == 502 and "opening" in p and "unit" in p:
        fills = g["fills"]
        children = [leg for leg in fills if leg[0] != 17]
        per = p["fee"] if p["unit"] == "quote_fee_inclusive" else 0
        assert g["cash"] == [
            p["opening"] - sum(px * q + p["fee"] for _, px, q in fills),
            0,
        ]
        assert g["spent"] == sum(px * q + per for _, px, q in children)
        assert g["child_lots"] == sum(q for _, _, q in children)
        return "cash"
    wanted = expected(i, p)
    if not wanted:
        return None
    for name, value in wanted.items():
        assert g[name] == value, (i, p, name, g[name], value)
    if i == 509:
        gross = sum(abs(q) for q in g["pos"].values()) * 105
        assert g["risk"] == [1068, gross, gross * 0.05, gross * 0.01]
    return next(iter(wanted))


def review(root):
    if not __debug__:
        raise RuntimeError("Assertions required")
    stats = {}
    for i in range(501, 516):
        rows = json.loads((root / str(i) / "direct.json").read_bytes())
        checked = 0
        for row in rows:
            p, g = row["params"], row["got"]
            key = check(i, p, g)
            if key is None:
                continue
            damaged = dict(g)
            value = g[key]
            if isinstance(value, list):
                damaged[key] = value[:-1]
            elif isinstance(value, dict):
                damaged[key] = {**value, "long": value["long"] + 1}
            else:
                damaged[key] = 0 if value is None else value + 1
            try:
                check(i, p, damaged)
            except AssertionError:
                checked += 1
            else:
                raise AssertionError((i, row["test_id"], key))
        assert checked > 0
        stats[str(i)] = dict(
            rows=len(rows), checked=checked, mutations_detected=checked
        )
    return stats


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1])), indent=2))
