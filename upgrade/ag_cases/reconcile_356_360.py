"""Reconstruct cash, depth and receipt constraints without consulting fixture expectations."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import require


def reconcile(number, params, observed):
    fills = observed["fills"]
    if number == 356:
        cash = 1000
        costs = Counter()
        position = Counter()
        for _, owner, qty, price in fills:
            cash -= qty * price
            costs[owner] += abs(qty * price) / 256
            position[owner] += qty
        require(not any(position.values()), "flat by owner")
        require([row[1] for row in fills] == list("abaaab"), "owner")
        for owner in "ab":
            require(costs[owner] == observed["fee_" + owner], "owner fee")
        require(sum(costs.values()) == observed["total_fee"], "fee")
        require(cash - sum(costs.values()) == observed["equity"], "equity")
    elif number == 358:
        ack = params["ack"]
        times = {2, *(max(ack, t) for t in range(6, 15, 4) if ack < 15)}
        require(
            observed["places"] == [[100 + i, t] for i, t in enumerate(sorted(times))],
            "cadence",
        )
        require(
            observed["actual_counts"] == observed["known_counts"], "final visibility"
        )
        require(
            observed["per_fill_fees"] == [1] and fills == [[100, 100, 1]], "TWAP fill"
        )
    elif params.get("route") == "gross_uniform_fee":
        allocations = [["A" if oid == 10 else "B", qty, 2] for oid, _, qty in fills]
        require(observed["allocs"] == allocations, "owner allocation")
        require(observed["wallet"] == [20000 - 2 * len(fills), 0], "gross wallet")
    else:
        initial = {357: 20000, 359: 600, 360: 1000}[number]
        fees = observed["per_fill_fees"]
        lots = sum(q for _, _, q in fills)
        spent = sum(px * q for _, px, q in fills) + sum(fees)
        require(observed["base_avail"] == lots, "lots")
        require(
            observed["cash_avail"] + observed["cash_reserved"] + spent == initial,
            "cash",
        )
        if number != 360:
            require(observed["cash_reserved"] == 0, "reserve")
            require(observed["nav"] == initial - spent + lots * 100, "NAV")
        if number == 357:
            middle = {"short_1": 2, "exact": 3, "surplus_1": 4}[params["case"]]
            initial_book = {100: 2, 101: middle, 102: 5 - middle}
            consumed = Counter()
            for _, px, qty in fills:
                consumed[px] += qty
            require(
                sum(q for oid, _, q in fills if oid == 10) == (5 if middle >= 3 else 0),
                "FOK",
            )
            levels = [
                [px, n - consumed[px], consumed[px]] for px, n in initial_book.items()
            ]
            require(observed["remaining_levels"] == levels, "remaining depth")
        if number == 359:
            old, new = (3, 1) if params["direction"] == "drop" else (1, 3)
            clocks = [9] * len(fills) if params.get("single_print") else [5, 9]
            require(
                fees == [old if t < params["eff"] else new for t in clocks], "fee clock"
            )
        if number == 360:
            require(fees == [1 if px == 100 else 3 for _, px, _ in fills], "fee role")
            clocks = []
            for oid, px, _ in fills:
                t = 3 if px == 100 else (6 if oid == 11 else params["eff"])
                clocks.append([oid, t, t + params["feedback"]])
            require(clocks == observed["fill_report_clocks"], "fill clock")


def review(rows):
    counts = Counter()
    for row in rows:
        if "got" not in row:
            continue
        n = int(row["round"][2:])
        x = row["got"]
        reconcile(n, row["params"], x)
        bad = deepcopy(x)
        if n == 356:
            bad["fills"][-1][1] = "a"
        elif n == 357:
            bad["remaining_levels"][0][1] += 1
        elif n == 358:
            bad["places"][-1][1] -= 1
        elif n == 359:
            bad["per_fill_fees"][0] += 1
            bad["cash_avail"] -= 1
            bad["nav"] -= 1
        elif "allocs" in bad:
            bad["allocs"][0][0] = "B"
        else:
            bad["fill_report_clocks"][0][2] += 1
        try:
            reconcile(n, row["params"], bad)
        except ValueError:
            counts[row["round"]] += 1
        else:
            raise ValueError("missed mutation " + row["test_id"])
    require(
        counts == {"AG356": 32, "AG357": 18, "AG358": 20, "AG359": 36, "AG360": 26},
        "coverage",
    )
    return dict(counts)


if __name__ == "__main__":
    print(review(json.loads(Path(sys.argv[1]).read_bytes())))
