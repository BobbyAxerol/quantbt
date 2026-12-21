"""Independent fills for the synthetic OCO, trailing, BAR1M and depth packets."""

from copy import deepcopy
from decimal import Decimal
import json


def _exact(amount):
    return format(Decimal(amount).normalize(), "f")


def _oco(p):
    side = p["sign"]
    qty = 3
    fills = [["entry", qty, 100]]
    available = p["budget"]
    if p["ioc_first"]:
        fills.append(["other", 1, 100])
        available -= 1
        qty -= 1
    if min(available, qty) >= 3:
        fills.append(["new", 3, 100])
        qty = 0
    if qty:
        fills.append(["tp", qty, 100 + 12 * side])
    fee = Decimal(sum(n * px for _, n, px in fills)) / 128
    return dict(
        fills=fills,
        terminal_pos=0,
        new_fill_qty=3 if not qty else 0,
        any_working=False,
        fees_exact=_exact(fee),
        equity_exact=_exact(1000 + qty * 12 - fee),
    )


def _trail(p):
    s = p["side"]
    rev = 100 + 10 * s
    delta = p["anchor"] + 4 - 100
    gap = max(0, p["last_shift"])
    exit_price = 100 + s * (delta + gap)
    fills = [[4 * s, 100], [-4 * s, rev], [-2 * s, rev], [2 * s, exit_price]]
    fee = Decimal(400 + 6 * rev + 2 * exit_price) / 256
    return dict(
        fills=fills,
        positions=[0, 4 * s, 4 * s, -2 * s, 0],
        fees_exact=_exact(fee),
        equity_exact=_exact(1040 + 2 * (10 - delta - gap) - fee),
    )


def _minute(p):
    fills = [[100, 88, 3, 180_000_000_000]]
    qty = p["depth"] if p["high2"] >= 85 else 0
    if qty:
        fills.append([101, 85, -qty, 240_000_000_000])
    return dict(
        fills=fills,
        late_receipt_ok=True,
        cash=19736 + 85 * qty,
        inv=3 - qty,
        nav_exact=str(20036 - 15 * qty),
        restore_ok=True,
    )


def _depth(p):
    s = p["sign"]
    book = [[100 + s, 2], [100, 1], [100 - s, 1], [100 - 2 * s, 2]]
    fills = []
    for oid in (10, 11, 12):
        fok = (oid == 10) == p["first_fok"]
        grant = 6 if oid == 12 else p["demand"] if fok else 1
        # Only the first two levels qualify. A tight FOK permits just level one.
        levels = 4 if oid == 12 else 2 - int(fok and p["lim_shift"] == 1)
        if oid != 12 and fok and sum(row[1] for row in book[:levels]) < grant:
            continue
        for row in book[:levels]:
            n = min(row[1], grant)
            if n:
                fills.append([oid, 0, 4 if oid == 12 else 3, -s * n, str(row[0])])
                row[1] -= n
                grant -= n
    # Two at +1, one at par, one at -1, two at -2. Mark at 100.
    cash = 20000 - 3 - len(fills)
    return dict(
        fills=fills,
        consumed=6,
        fees=[1] * len(fills),
        wallet=[cash, 0],
        nav_exact=str(cash),
    )


def _chase(p):
    px = 100 - p["s"]
    if "reset" in p:
        return dict(fills=[[100, px, 1], [100, 100, 1]], nav_exact="20999")
    crossed = p["cross"] <= 9
    return dict(
        fills=[
            [100, px, 1],
            [100 if crossed else 20, px, 1],
            [20, px, 2 if crossed else 1],
        ],
        revision_id=1 if crossed else 3,
        reasons=["POST_ONLY_WOULD_TAKE"] if crossed else [],
        nav_exact=str(21000 + int(crossed)),
    )


def review(number, rows):
    oracle, count = {
        396: (_oco, 32),
        397: (_trail, 36),
        398: (_minute, 16),
        399: (_depth, 16),
        400: (_chase, 18),
    }[number]
    seen = set()
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        seen.add(json.dumps(p, sort_keys=True))
        expected = oracle(p)
        if expected != row["got"] or expected != row["exp"]:
            raise ValueError((row["test_id"], expected, row["got"]))
        bad = deepcopy(row["got"])
        bad["fills"][-1][0] = 0
        if bad == expected:
            raise ValueError("mutated fill survived")
    if len(seen) != count:
        raise ValueError("incomplete path grid")
    return count
