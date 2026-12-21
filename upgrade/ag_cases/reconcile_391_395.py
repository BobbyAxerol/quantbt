"""Check AG391–395 synthetic spot ledgers without the engine's fee helpers."""

from copy import deepcopy
import json


def _chain(p):
    q = p["q1"]
    reserve = 202 if p["cancel"] else 505
    visible_hold = 303 if p["cancel"] else 303 + 101 * (4 - q)
    # At 15 the peer fill and only the first correction are visible.
    out = dict(
        final_bal=[603 - reserve, reserve, 2],
        nav_exact="803",
        view_at_15=[801 - 98 * q - visible_hold, visible_hold, q],
        report_fees=[1, 1, q - 1, 1 - q],
        cold_eq_batch=True,
    )
    if p["cancel"] and p["times"][0] == 20:
        out["adm_13_accepted"] = True
    return out


def _bust(p):
    initial, n, c = p["initial"], p["lots"], p["fee"]
    if initial < 303:
        return dict(admitted=False, error="rejected_order")
    hold = 101 * (3 - n)
    left = initial - 97 * n - c - hold
    if left < 0:
        return dict(
            accepted=False, balances=[initial - 303, 202, 1], correction_count=0
        )
    return dict(accepted=True, balances=[left, hold, n], correction_count=1, fee_sum=c)


def _batch(p):
    a, b = p["a"], p["b"]
    n = 7 + p["interest"]
    # Opposite signed base fees cancel in the batch. Both holds remain.
    left = 2000 - 98 * n + 106 * a
    right = 50 + 123 * b
    return dict(
        wallet=[[0, left, 0], [1, n - 5, 3], [2, right, 0]],
        nav_exact=str(left + right + 300),
        orders=[[10, n, 0], [11, a, 4 - a], [12, b, 3 - b]],
        counts=[3, 3],
    )


def _steps(p):
    step = p["step"]
    first = 4 if p["edit"] == "keep" else 3
    second = int(7 - first >= step + 1)
    tail = [[12, 101, first - 2]] + [[13, 103, 1]] * second
    if not p["reverse"]:
        tail.reverse()
    left = 20000 + 101 * first
    base = 10 - first - second * (step + 1)
    right = 1000 + 103 * step * second
    return dict(
        fills=[[12, 101, 2], *tail],
        w0=[left, 0],
        w1=[base, 0],
        w2=[right, 0],
        nav_exact=str(left + right + 100 * (base - 3)),
    )


def _tier(p):
    # The first maker execution already exceeds both thresholds (100, 102).
    # After two lots, a further lot needs 102 base units including its fee.
    fees = [1, 2] if p["split"] else [1]
    lots = [1, 1] if p["split"] else [2]
    if p["units"] - 200 - sum(fees) >= 102:
        lots.append(1)
        fees.append(2)
    base = p["units"] - 100 * sum(lots) - sum(fees)
    cash = 20000 + 10100 * sum(lots) - 101
    return dict(
        maker_lots=lots,
        sibling_lots=[1],
        report_fees=fees,
        bal_cash=cash,
        bal_base_total=base + 3,
        nav_exact=str(cash + 100 * (base + 1)),
    )


def review(number, rows):
    oracle, count = {
        391: (_chain, 16),
        392: (_bust, 12),
        393: (_batch, 16),
        394: (_steps, 16),
        395: (_tier, 12),
    }[number]
    seen = set()
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        seen.add(json.dumps(p, sort_keys=True))
        actual = deepcopy(row["got"])
        if number == 391:
            # The AG exporter serialized NumPy scalars as strings.
            actual["report_fees"] = [int(v) for v in actual["report_fees"]]
        expected = oracle(p)
        if actual != expected or expected != row["exp"]:
            raise ValueError(row["test_id"])
        if number == 391:
            actual["view_at_15"][1] += 1
        elif number == 392:
            key = "accepted" if "accepted" in actual else "admitted"
            actual[key] = not actual[key]
        elif number == 393:
            actual["wallet"][1][1] -= 1
            actual["wallet"][1][2] += 1
        elif number == 394:
            actual["w2"][0] += 1
        else:
            actual["report_fees"][0] += 1
        if actual == expected:
            raise ValueError("mutation survived")
    if len(seen) != count:
        raise ValueError("incomplete spot matrix")
    return count
