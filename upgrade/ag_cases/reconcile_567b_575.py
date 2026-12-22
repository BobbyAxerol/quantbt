"""Audit availability, FIFO depth and balances without using the execution model."""

from decimal import Decimal
import json

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def sweep(p):
    side, mid = p["sign"], p["mid"]
    levels = [[100 + side, 2], [100, mid], [100 - side, 5 - mid]]
    cash = nav = 20000
    inventory = 4
    fills = []
    for order, request in ((10, p["first"]), (11, 4), (12, 10)):
        if order == 11:
            if p["tif"] == "fok" and request > inventory:
                continue
            request = min(request, inventory)
        for level in levels:
            price, available = level
            q = min(available, request)
            if not q:
                continue
            fills.append([order, 0, order - 7, -side * q, str(price)])
            edge = side * (price - 100)
            cash += min(max(inventory, 0), q) * edge - 1
            nav += q * edge - 1
            inventory -= q
            assert order != 11 or inventory >= 0
            level[1] -= q
            request -= q
    assert inventory == -3 and not any(q for _, q in levels)
    return dict(fills=fills, cash=cash, nav=nav, consumed=4 - inventory)


def prints(p):
    # Before t8 a print replenishes maker holds. After t8 the
    # competing taker can use one unit and GTC locks another.
    took = p["at"] > 8 and p["style"] != "fok"
    held = int(took and p["style"] == "gtc")
    fills = [[15, 99, 1]] if took else []
    remaining = {12: 8 - int(took) - held, 14: 2}
    for budget in (p["size"] - 1, 1, 15):
        for order in remaining:
            q = min(budget, remaining[order])
            if q:
                fills.append([order, 101, q])
                remaining[order] -= q
                budget -= q
    assert not any(remaining.values())
    return dict(
        fills=fills,
        held=held,
        nav=21000 + sum((px - 100) * q - 1 for _, px, q in fills),
    )


def calculate(i, p):
    if i == "567b":
        s = p["side"]
        t = p.get("q2_at", 12)
        fills = [[4, 5, 100], [9, 1, 100 + s * 15]]
        expired = t >= p["deadline_at"]
        if not expired:
            fills.append([t, 4, 100 + s * 14])
        got = dict(
            fills=fills, nav=20000 + sum(s * q * (px - 100) for _, q, px in fills)
        )
        if p["deadline_at"] == 13:
            got["reasons"] = ["GTD_EXPIRED"] if expired else []
    elif i == "571":
        # H1a submits 0.05 regardless of its qty_bad label.
        steps = int(Decimal(str(p["qty_valid"])) // Decimal("0.1"))
        got = dict(
            working_qty=steps / 10,
            working_price=99.0,
            working_trigger=88.0,
            event_names=(["reject"] if p["with_bad_first"] else []) + ["amend"],
        )
    elif i == "572":
        got = sweep(p)
    elif i == "573":
        (other,) = [15 + j for j, s in enumerate(p["styles"]) if s != "fok"]
        fills = [[other, 99, 1]] + [
            [12, 101, q] for q in ([1, 1] if p["split"] else [2])
        ]
        got = dict(
            fills=fills,
            w0_base=[0, 8 - sum(r[2] for r in fills)],
            nav=21000 + sum((px - 100) * q - 1 for _, px, q in fills),
        )
    elif i == "574":
        got = prints(p)
    elif i == "575":
        qualified = p["kind"] == "alias" or p["observed"] >= 7
        fills = [[10, 100, 1]]
        if qualified:
            fills.append([17, 105, 1])
        got = dict(fills=fills, qualified=qualified, nav=600 - 3 - 6 * int(qualified))
    else:
        raise ValueError(i)
    fills = got.get("fills", [])
    col = {"567b": 1, "572": 3}.get(i, 2)
    return dict(
        got=got,
        fills=fills,
        raw_row_count=len(fills),
        raw_total_lots=sum(abs(row[col]) for row in fills),
    )


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    cases = set()
    n = changes = 0
    for row in rows:
        if i != "567b" and "_h1a_" not in row["test_id"]:
            continue
        n += 1
        p = row["params"].copy()
        if i == "571":
            p.pop("qty_bad")
        cases.add(json.dumps(p, sort_keys=True))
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
    assert n == {"567b": 28, "571": 8, "572": 24, "573": 16, "574": 18, "575": 18}[i], (
        i,
        n,
    )
    assert len(cases) == n - (4 if i == "571" else 0)
    return dict(rows=n, parameter_sets=len(cases), changes_detected=changes)
