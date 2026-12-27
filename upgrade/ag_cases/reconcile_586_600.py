"""Independent reconstruction of selected BAR1M, order, and account fixtures."""

from fractions import Fraction
import json
from math import ceil

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate

C3 = 180_000_000_000
C4 = 240_000_000_000


def minute(i, p):
    if i == 586:
        price = p["limit"]
        up = p["path"] == "OHLC"
        start = 100 if up else 90
        touch = (
            C3
            - 60_000_000_000
            + 20_000_000_000
            * (int(not up) + Fraction(price - start, p["high"] - start))
        )
        hit = int(ceil(touch) + p["shift"] >= touch)
        return dict(
            fills=[[1, price, 1, C3, C3, C3 + 20]] * hit,
            cash=20000 + price * hit,
            base=1 - hit,
            pre_quotes=[20000],
        )
    if i == 587:
        fills = [[100, 88, 3, C3]]
        if p["second"] >= 85:
            fills.append([101, p["second"], -3, C4])
        signed = [(px, q) for _, px, q, _ in fills]
    else:
        clip = p["clip"]
        fills = [[95, 10, C3], [106, -clip, C3]]
        capacity = p["depth"]
        for price, needed in [(91, 6), (92, 4 - clip)]:
            q = min(needed, capacity)
            if q:
                fills.append([price, -q, C4])
            capacity -= q
        signed = [(px, q) for px, q, _ in fills]
    cash = 20000 - sum(px * q for px, q in signed)
    base = sum(q for _, q in signed)
    return dict(fills=fills, cash=cash, base=base, nav=cash + 100 * base)


def replace_oco(p):
    s = p["sign"]
    filled = 3 if p["budget"] >= 3 else 0
    fills = [["entry", 3, 100.0]]
    if filled:
        fills.append(["new", 3, 100.0])
    else:
        fills.extend([["other", 1, 100.0], ["tp", 2, 100.0 + 12 * s]])
    fees = sum(q * px for _, q, px in fills) / 128
    pnl = sum(q * (px - 100) * s for _, q, px in fills[1:])
    return dict(
        fills=fills, end_pos=0, fees=fees, equity=1000 + pnl - fees, new_fill_qty=filled
    )


def parent(p):
    late = p["late"] if p["locus"] == "client" else 0
    profit = p["partial"]
    fills = [[100, 10, 100], [101, -profit, 110]]
    if late:
        fills.append([100, late, 100])
    left = 10 + late - profit
    # First-fill TP commits 3/5 of the original ten. Under fill-OCO
    # those commitments stay until a stop fill. With client-side
    # cancellation and no new parent lots, the first stop is #103.
    client_wait = p["locus"] == "client" and not late
    if not client_wait or p["oco"] == "fill":
        fills.append([103 if client_wait else 102, -4, 90])
        left -= 4
    if late:
        fills.append([103, -late, 90])
        left -= late
    fills.append(
        [104 if late or (client_wait and p["oco"] == "fill") else 103, -left, 90]
    )
    return dict(
        entry=10 + late,
        profits=profit,
        stops=10 + late - profit,
        end_inv=sum(q for _, q, _ in fills),
        nav=20000 - sum(q * px + 1 for _, q, px in fills),
    ), fills


def queue(i, p):
    first = p["first"]
    peer = 882 - first
    if i == 591:
        at = p["at"]
        fills = [[first, 22, 1, 61], [first, 24, 1, 61]]
        if not p["edit"]:
            fills.append([first, at, 1, 61])
        fills.append([peer, at, 1 + int(bool(p["edit"])), 61])
        balances = {"0": 12300, "7": 12300}
        for order, t, q, px in fills:
            owner = "0" if order == 401 else "7"
            balances[owner] -= (100 - px) * 100 * q + (100 if t == 22 else 25)
        return dict(fills=fills, cash=balances)
    fills = [[first, 22, 1]]
    if p["edit"] == "increase":
        fills.append([peer, 25, 2])
        if p["effect"] < 25:
            fills.append([first, 25, 2])
    else:
        if p["edit"] == "shrink":
            fills.append([first, 25, 1])
        fills.append([peer, 25, 3])
    return dict(fills=fills)


def pool(i, p):
    if i == 594:
        depth = p["depth"] - 2
        fills = [[481, 24, 1], [401, 24, 1]]
        if depth and (10 + p["bill"]) * 100 < 20 * 60:
            fills.append([302, 24, min(depth, 2 if p["side"] == "long" else 1)])
        return dict(fills=fills, bal_count=2)
    first = p["first"] == 0
    if i == 595:
        px = 60 + (1 if p["side"] == "long" else -1) * p["improvement"]
        fills = [[401 if first else 481, 1, px]]
        nav = 1000 + 100 * (p["improvement"] - 1)
        if nav < 21 * 60 and p["depth"] > 1:
            fills.append([301 if first else 302, min(p["depth"] - 1, 2), px])
        return dict(fills=fills, manual_state=[1, 0, "Terminal"])
    fx = p["fx"]
    nav = -1200 + 700 * fx + int(p["funding"]) * (100 * fx - 1000)
    denied = nav >= 960 + 120 * fx
    fills = (
        []
        if denied
        else [
            [301 if first else 302, 1, 61 if first else 21],
            [304, 1, 21 if first else 61],
        ]
    )
    return dict(denied=denied, fills=fills)


def owner(i, p):
    s = p["side"]
    if i == 597 and p["at"] <= 9:
        return dict(rejected=True, error_type="OutcomeInvalid"), []
    total = p.get("total", 3)
    events = [
        (6, "a", 2),
        (14, "a", 3),
        (14, "b", 3),
        (15, "a", -1),
        (22, "a", 1 - total),
    ]
    fills = [[at, s * q] for at, _, q in events]

    def lots(name, cut):
        return sum(s * q for at, who, q in events if who == name and at < cut)

    if i == 597:
        return dict(
            rejected=False, a_net=lots("a", 40), b_net=lots("b", 40), cash=20000
        ), fills
    entitlement = [[who, lots(who, p["fix"])] for who in ("a", "b")]
    cash = (
        20000
        - p["fee"] * sum(abs(q) for _, q in fills)
        + sum(q for _, q in entitlement)
    )
    return dict(fills=fills, entitled=entitlement, rev=1, cash=cash), fills


def gap(p):
    side = p["side"]
    px = 100 - 20 * side
    initial = 200 + px + 1000 / 256 + p["gap"]
    liquid = initial - 1000 / 256 - 200 <= px
    fills = [[4 * side, 100.0], [6 * side, 100.0]]
    owners = ["z", "a"]
    remaining = {"z": 4, "a": 6}
    for cap, price in ((4, px), (10, 100 + 5 * side)):
        for who in "za" if liquid else "az":
            qty = min(cap, remaining[who])
            if qty:
                fills.append([-side * qty, float(price)])
                owners.append(who)
                cap -= qty
                remaining[who] -= qty
    fee = (
        sum(
            abs(q) * price * (3 if liquid and j >= 2 else 1)
            for j, (q, price) in enumerate(fills)
        )
        / 256
    )
    return dict(
        fills=fills,
        owners=owners,
        liquidated=liquid,
        fees=fee,
        equity=initial - sum(q * price for q, price in fills) - fee,
    )


def calculate(i, p):
    fills = None
    if 586 <= i <= 588:
        got = minute(i, p)
    elif i == 589:
        got = replace_oco(p)
    elif i == 590:
        got, fills = parent(p)
    elif i in (591, 592):
        got = queue(i, p)
    elif i == 593:
        fills = [[100, 100, 10], [31, 110, 6]]
        if "delay_kind" in p:
            fills.append([103, 114, 3])
            got = dict(
                report_kind=7,
                reason="order risk valuation/profile unavailable",
                unfilled=2,
            )
        else:
            fills.extend([[32, 112, 2], [101, 112, 1]])
            got = dict(fills=fills, cash=1028)
    elif 594 <= i <= 596:
        got = pool(i, p)
    elif i in (597, 598):
        got, fills = owner(i, p)
    elif i == 599:
        q = p["q2"]
        held = 202 + 101 * (0 if p["cancel"] or p["q1"] == 4 else 4 - q)
        cash = 700 - 97 * q - held
        got = dict(nav=cash + held + 100 * (q + 1), bal=[cash, held, q + 1])
    elif i == 600:
        got = gap(p)
    else:
        raise ValueError(i)
    if fills is None:
        fills = got.get("fills", [])
    col = (2, 2, 1, 1, 1, 2, 2, 2, 2, 1, 1, 1, 1, 0, 0)[i - 586]
    return dict(
        got=got,
        fills=fills,
        raw_row_count=len(fills),
        raw_total_lots=sum(abs(x[col]) for x in fills),
    )


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    i = int(i)
    seen = set()
    changes = 0
    for r in rows:
        if "_h1a_" not in r["test_id"]:
            continue
        key = json.dumps(r["params"], sort_keys=True)
        assert key not in seen
        seen.add(key)
        expected = calculate(i, r["params"])
        actual = {k: r[k] for k in expected}
        validate(expected, actual)
        for path, _ in _leaves(actual):
            try:
                validate(expected, _mutate(actual, path))
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert (
        len(seen)
        == (16, 12, 16, 16, 16, 16, 16, 8, 18, 16, 16, 12, 16, 16, 24)[i - 586]
    ), (i, len(seen))
    return dict(rows=len(seen), changes_detected=changes)
