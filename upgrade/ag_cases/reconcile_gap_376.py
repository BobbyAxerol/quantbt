"""Replay small AG gap paths and close rights directly from fixture economics."""

from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import check, require


def links(p):
    side = p["side"]
    low = p["recovery"]
    # Coordinates are signed distances from 100. The bar opens through
    # the stop, outside the limit. The jump to the next Open has no ticks.
    a, b = (16, low) if (p["path"] == "OHLC") == (side == 1) else (low, 16)
    visits = [11]
    for end in (a, b, 7):
        step = 1 if end > visits[-1] else -1
        visits.extend(range(visits[-1] + step, end + step, step))
    visits.append(-4)
    fills = []
    for delta in visits:
        price = 100 + side * delta
        if not fills and delta <= 5:
            fills.append(["break", 2 * side, price])
        if fills and (delta >= p["tp_offset"] or delta <= -1):
            fills.append(["sl" if delta <= -1 else "tp", -2 * side, price])
            break
    require(p["depth"] == 4 and p["version"] == 4 and len(fills) == 2, "entry and exit")
    cost = sum(abs(n) * px for _, n, px in fills) / 256
    return dict(
        fills=fills,
        terminal_pos=0,
        child_owners=[fills[1][0]],
        fees=cost,
        equity=1000 - sum(n * px for _, n, px in fills) - cost,
    )


def priority(p):
    side = p["side"]
    capacity = p["budget"]
    fills = [["entry", 3, 100]]
    open_lots = 3
    if p["first_tif"] == "IOC" or capacity >= 2:
        taken = min(2, capacity)
        fills.append(["lead", taken, 100 - side * 10])
        capacity -= taken
        open_lots -= taken
    pending = 2
    for available, delta in ((capacity, p["recovery"]), (3, 3)):
        if delta < -3:
            continue
        award = min(open_lots, pending, available)
        if award:
            fills.append(["follower", award, 100 + delta * side])
            pending -= award
            open_lots -= award
    cash = 1000 - 300 * side + side * sum(n * px for _, n, px in fills[1:])
    fee = sum(n * px for _, n, px in fills) / 128
    return dict(
        fills=fills,
        terminal_pos=open_lots * side,
        lead_working=0,
        follower_working=0,
        fees=fee,
        equity=cash + open_lots * side * 100 - fee,
    )


def trailing(p):
    side, n = p["side"], p["clip"]
    ticks = sorted([(p["ext_at"], 14), (7, 10), (8, 10), (10, 9), (12, 20)])
    stop = next(t for t, x in ticks if max(v for at, v in ticks if at <= t) - x >= 5)
    fills = [[4, n, 100], [5, 5 - n, 100 + 2 * side]]
    outstanding = 5
    for t, size, delta in ((9, 5, 10), (11, 5 - n, 8), (13, 5, 19)):
        if t > stop and outstanding:
            qty = min(size, outstanding)
            fills.append([t, qty, 100 + delta * side])
            outstanding -= qty
    value = 20000 + side * sum((1 if t > 5 else -1) * q * px for t, q, px in fills)
    return dict(
        fills=fills,
        nav_exact=str(value),
        protected_exit_qty=5 - outstanding,
        single_entry_oid=True,
        single_exit_oid_distinct=True,
        report_fee_counts=[],
        cold_matches_direct=True,
    )


GRIDS = {
    376: (
        links,
        dict(
            backend=("python", "rust"),
            side=(-1, 1),
            path=("OHLC", "OLHC"),
            recovery=(5, 6),
            tp_offset=(8, 12),
        ),
    ),
    377: (
        priority,
        dict(
            backend=("python", "rust"),
            side=(-1, 1),
            first_tif=("IOC", "FOK"),
            budget=(1, 2),
            recovery=(-4, -3),
        ),
    ),
    379: (trailing, dict(side=(-1, 1), clip=(1, 4), ext_at=(4, 6), cut=(5, 11))),
}


def review(number, rows):
    oracle, grid = GRIDS[number]
    missing = set(product(*grid.values()))
    count = 0
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        missing.remove(tuple(p[k] for k in grid))
        expected = oracle(p)
        actual = row["got"]
        require(expected == actual, row["test_id"])
        # Change only child ownership, working status or exit time, preserving money.
        changed = deepcopy(actual)
        if number == 376:
            changed["child_owners"] = ["break"]
        elif number == 377:
            changed["lead_working"] = 1
        else:
            changed["fills"][2][0] -= 2
        require(expected != changed, "surviving mutation")
        count += 1
    require(not missing, "incomplete path matrix")
    return count


def intake(root):
    result = {}
    for n in GRIDS:
        packet = check(root, n)
        roles = {}
        for role, stem in zip(("direct", "rebuilt"), packet["stems"], strict=True):
            payload = (
                root
                / f".maturin/ag-audit/r{n}/attempt-001/workload_receipts-{stem}.json"
            ).read_bytes()
            count = review(n, json.loads(payload))
            roles[role] = dict(
                hash=sha256(payload).hexdigest(), checked=count, mutations=count
            )
        result[str(n)] = dict(packet=packet, roles=roles)
    return result


if __name__ == "__main__":
    print(json.dumps(intake(Path(sys.argv[1])), indent=2))
