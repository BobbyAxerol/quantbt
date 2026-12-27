"""Ledger and custody checks for the main AG576–585 grids, in fixture units."""

import json

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def sale(p):
    c = p["currency"]
    rate = p["charge"]
    wallet = [20000, 5, 100 if c == 2 else 0]
    fills = []
    fees = []

    def post(buy, n):
        price = 99 if buy else 101
        signed = n if buy else -n
        fee = rate if rate >= 0 else -n
        wallet[1] += signed
        wallet[0] -= signed * price
        wallet[c] -= fee
        assert min(wallet) >= 0
        fills.append([11 if buy else 10, price, n])
        fees.append(fee)

    for amount in [2, 2] if p["split"] else [4]:
        post(True, amount)
    post(False, wallet[1] - (max(0, rate) if c == 1 else 0))
    return dict(
        fills=fills,
        fees=fees,
        ledger=wallet,
        nav=wallet[0] + 100 * wallet[1] + wallet[2],
    )


def wallet(p):
    leaves = {"keep": 4, "cancel": 0, "shrink": 1}[p["edit"]]
    fills = [[12, 101, 2], [13, 103, 5 - leaves]]
    if leaves:
        fills.append([12, 101, leaves])
    # Two separate quote accounts, two units of base debt and one payable.
    cash = 21000 + sum(px * q - (1 if o == 12 else 2) for o, px, q in fills)
    remaining = 10 - sum(r[2] for r in fills)
    return dict(
        payable_at_7=int(p["debit_at"] <= 7),
        fills=fills,
        base_avail_res=[remaining, 0],
        nav=cash + 100 * (remaining - 3),
    )


def tier(p):
    fee = 1 if p["threshold"] <= 101 else 3
    n = min((202 - fee) // 100, p["first_size"] - 1)
    held = 101 if 202 - fee - 100 * n >= 101 else 0
    total = 101 + 100 * n
    return dict(
        fills=[[11, 101, 1], [10, 100, n]],
        fees=[3, fee],
        volume=[total],
        cash=[1000 - total - 3 - fee - held, held],
        nav=1000 - 1 - 3 - fee,
    )


def calculate(i, p):
    if i == "576":
        got = sale(p)
    elif i == "577":
        got = wallet(p)
    elif i == "578":
        paid = p["net"] + p["interest"]
        accepted = int(p["net"] >= 6)
        orders = [[q - accepted, 1 + accepted] for q in (4, 3)]
        held = sum(r[0] for r in orders)
        got = dict(
            orders=orders,
            wallet=[[0, 2000 - 98 * paid, 0], [1, paid + 2 - held, held], [2, 50, 0]],
        )
    elif i == "579":
        got = tier(p)
    elif i == "580":
        n = 500 + p["delta"]
        extra, remaining = divmod(n, 500)
        fills = [[12, 101, n]] + [[12, 101, 1]] * extra
        got = dict(
            fills=fills,
            fees=[-n] + [0] * extra,
            times=[5] + [7] * extra,
            nav=20000 + 101 * 500 * (n + extra) + 100 * remaining,
        )
    elif i == "581":
        ok = p["credit"] >= 102 and p["at"] <= 10
        fills = [[10, 100, 1], [12, 101, 1], [11, 100, 1]]
        if p["at"] <= 12:
            fills.append([10, 100, 1 + int(ok)])
        got = dict(
            accepted=ok,
            fills=fills,
            terminal_remainder=101 if p["at"] > 12 else 0,
            nav=1408 - 1 - 7 - int(p["at"] <= 12),
        )
    elif i == "582":
        fee = p["fee"]
        held = {"cancel": 0, "expire": 0, "reject": 4, "shrink": 2}[p["action"]] * (
            1 + fee
        )
        sold = 8 + 4 * fee - held - 2 * fee
        cash = 20000 + 101 * sold
        got = dict(
            fills=[[12, 101, 1], [12, 101, sold - 1]],
            fees=[fee, fee],
            base=[0, held],
            cash=[cash, 0],
            nav=cash + 100 * held,
        )
    elif i == "583":
        cost = 100 + (1 if p["threshold"] <= 200 else 3)
        left = 4 * cost + p["gap"]
        working = min(4, left // cost)
        held = working * cost
        got = dict(
            fills=[[10, 100, 2]],
            fees=[3],
            volume=[200],
            cash=[left - held, held],
            working=working,
            rejected=working < 4,
            nav=200 + left,
        )
    elif i == "584":
        prior = p["state"] == "REJECTED"
        got = dict(
            pre_none=True,
            accepted=p["revision"] == (7 if prior else 8),
            revision=p["revision"],
        )
    elif i == "585" and "cause" in p:
        q = {"position": 1.0, "capacity": 2.0}[p["cause"]]
        got = dict(
            fills=[["entry", q, 100.0], ["tp", q, 130.0]],
            reject_codes=[15],
            end_pos=0.0,
        )
    elif i == "585":
        inventory = 1 if p["clock"] == "V4" else -2
        fills = [["E", 2.0, 100.0], ["E", 3.0, 110.0], ["E", 1.0, 90.0]]
        got = dict(
            funding_sum=-inventory * 110 * 10 / 100,
            fees_sum=sum(q * px for _, q, px in fills) / 100,
            pickle_ok=True,
        )
    else:
        raise ValueError(i)
    if i != "585" or "cause" in p:
        fills = got.get("fills", [])
    return dict(
        got=got,
        fills=fills,
        raw_row_count=len(fills),
        raw_total_lots=sum(r[1 if i == "585" else 2] for r in fills),
    )


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    cases = set()
    changes = 0
    for row in rows:
        if "_h1a_" not in row["test_id"]:
            continue
        p = row["params"]
        key = json.dumps(p, sort_keys=True)
        assert key not in cases
        cases.add(key)
        expected = calculate(i, p)
        actual = {k: row[k] for k in expected}
        validate(expected, actual)
        for path, _ in _leaves(actual):
            try:
                validate(expected, _mutate(actual, path))
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert len(cases) == (18, 18, 16, 18, 18, 15, 16, 18, 16, 16)[int(i) - 576]
    return dict(rows=len(cases), changes_detected=changes)
