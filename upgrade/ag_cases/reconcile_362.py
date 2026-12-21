"""Reprice the two fixing clocks from observed fills using exact fractions."""

from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import require


def ledger(p, x):
    side = p["side"]
    entry, units, price = x["entry_fill"]
    require((entry, units, price) == ("entry", side * 10, 100), "opening")
    require(x["liquidated"], "breach")
    mark = 100 - 20 * side
    fee = F(1000, 256)
    bill = F(mark * 10, 64)
    # The first debit leaves equity exactly on maintenance. At that instant
    # the live inventory still includes the entire opening fill.
    cash = F(200 + mark) + fee + bill
    require(x["fund_bar2"] == bill, "first fixing")
    exits = x["exit_qty_px"]
    require(x["exit_is_liq"] == [True] * len(exits), "mandate")
    position = F(units)
    pnl = F(0)
    remaining = position
    observed = []
    for qty, px in exits:
        require(qty * side < 0 and abs(qty) <= abs(position), "reduce only")
        position += F(qty)
        fee += abs(F(qty) * F(px)) * F(3, 256)
        pnl -= F(qty) * (F(px) - F(price))
        observed.append((abs(qty), px))
        if px == 100 + side * 5:
            remaining = position
    depth = p["depth"]
    expected = [(depth, 100 + 5 * side), (10 - depth, 100 + 2 * side)]
    require(observed == [pair for pair in expected if pair[0]], "execution")
    require(
        x["positions"] == [0, units, units, units, remaining, 0] and not position,
        "inventory",
    )
    late = remaining * (100 + 5 * side) * F(side * p["r2_sign"], 128)
    require(x["fund_bar4"] == late, "second fixing")
    require(x["total_fee"] == fee, "fees")
    require(x["equity"] == cash + pnl - bill - late - fee, "equity")


def review(rows):
    seen = {}
    signatures = Counter()
    for row in rows:
        p = row["params"]
        key = (
            p.get("backend", "rust"),
            p.get("clock", "ChronologicalOHLCV1"),
            p.get("side", 1),
            p.get("buffer", 1 if row["tag"] == "GUARD" else 0),
            p.get("r2_sign", 1),
            p.get("depth", 3),
        )
        signatures[key] += 1
        if "got" not in row:
            continue
        x = row["got"]
        require(key not in seen, "duplicate scenario")
        seen[key] = x
        ledger(p, x)
        # Put one extra funding quantum into the second bill and compensate
        # equity, so an end-balance-only test would still reconcile.
        try:
            ledger(p, dict(x, fund_bar4=x["fund_bar4"] + 1, equity=x["equity"] - 1))
        except ValueError as error:
            if "second fixing" not in str(error):
                raise
        else:
            raise ValueError("missed shifted fixing")
    require(len(rows) == 54 and len(seen) == 48, "workload")
    for (backend, clock, side, buffer, sign, depth), x in seen.items():
        peer = seen[backend, clock, side, buffer, -sign, depth]
        require(x["exit_qty_px"] == peer["exit_qty_px"], "exit changed")
        require(peer["equity"] - x["equity"] == 2 * x["fund_bar4"], "paired bill")
    return dict(
        checked=len(seen),
        sign_pairs=len(seen) // 2,
        mutated=len(seen),
        inputs=len(signatures),
        credit_rate_inputs=sum(key[4] < 0 for key in signatures),
    )


if __name__ == "__main__":
    print(review(json.loads(Path(sys.argv[1]).read_bytes())))
