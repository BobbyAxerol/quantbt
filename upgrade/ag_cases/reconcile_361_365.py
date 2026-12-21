"""Reconstruct economic invariants from submitted observations, ignoring AG's exp."""

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import require
from reconcile_362 import review as funding_review


def hedge(p, actual):
    first = p["first"]
    require(p["mandate_id"] == 301 + int(first == 7), "mandate identity")
    direction = -1 if p["side"] == "long" else 1
    fills = actual["post_22_fills"]
    # The partial exits both pay a flat fee. IOC authority is decided
    # after the second fill, before the delayed client receipts.
    nav = 1000
    gross_lots = 22
    money = {0: 8800, 7: 8200}
    legs = {(0, "long"): 10, (0, "short"): -6, (7, "long"): 4, (7, "short"): -2}
    pnl = dict.fromkeys(legs, 0)
    require(len(fills) in (2, 3), "nonempty manual exits")
    for i, (oid, account, at, receipt, sign, n, price) in enumerate(fills):
        mandate = i == 2
        require(
            (oid, account)
            == ((301 + int(first == 7), first) if mandate else (401, 7 - first)),
            "owner",
        )
        require(
            (at, receipt - at, sign, n) == (23 + int(i > 0), 4, direction, 1 + mandate),
            "time and lots",
        )
        improvement = sign * (60 - price)
        require(improvement == (p["imp2"] if i else 1), "execution price")
        key = account, p["side"]
        delta = sign * n * ((100 if sign == -1 else 110) - price) * 100
        legs[key] += n * sign
        pnl[key] += delta
        money[account] += delta - 100
        nav += 100 * (improvement * n - 1)
        gross_lots -= n
        if i == 1:
            deficit = nav < 60 * gross_lots
            require((len(fills) == 3) == deficit, "IOC authority")
            require(
                actual["mandate_reasons"]
                == ([] if deficit else ["MAINTENANCE_MANDATE_CHANGED"]),
                "mandate disposition",
            )
    require(
        actual["total_fill_count"] == 4 + len(fills)
        and actual["manual_terminal"] == [2, 0, "Terminal"],
        "fill remainder",
    )
    require(
        actual["terminal_balances"] == {str(a): [cash, 0] for a, cash in money.items()},
        "owner cash",
    )
    require(
        actual["terminal_positions"] == [[*k, q, pnl[k]] for k, q in legs.items()],
        "position ledger",
    )
    mm = 60 * gross_lots
    require(
        [Fraction(str(v)) * 100 for v in actual["pool_metrics"]]
        == [nav, 100 * mm, mm, max(0, mm - nav)],
        "marked pool",
    )


def paid_expiry(p, actual):
    paid = p["paid_2002"]
    sign = -1 if p["hedged"] else 1
    require(
        actual["inter_claims"] == ({"2002": [5, 5 - paid, 0]} if paid < 5 else {}),
        "pre-revision claims",
    )
    for phase in ("mid_claims", "fin_claims"):
        left = phase == "mid_claims"
        require(
            actual[phase]
            == {
                "2002": [0, -paid if left else 0, 1],
                "2003": [sign * 10, sign * 5 if left else 0, 1],
            },
            "signed claim",
        )
    # Foreign units come from the two supplied settlement operations.
    expected = []
    for owner, units, rate in [(0, 124, 3), (1, 100 + sign * 8, 1)]:
        op = 50 + owner
        expected.extend(
            [[op, owner, 1, -units], [op, owner, 0, units * rate], [op, owner, 0, -1]]
        )
    require(actual["settlement_postings"] == expected, "conversion and fee")


def cross_market(p, actual):
    require(p["offset"] == 24, "fixed point offset")
    require(
        actual["fills"] == [[80, 100, 10], [100, 100, 10], [300, 95, 4]], "market fills"
    )
    (_, hp, h), (_, entry, long), (_, exit_price, reduced) = actual["fills"]
    cash = 200 - 2 * len(actual["fills"]) + (exit_price - entry) * reduced
    require([actual["cash_a0"], actual["cash_a1"]] == [cash, 10], "cross cash")
    nav = 2 * (cash + 10 + (long - reduced) * (90 - entry) + h * (hp - 110))
    gross = 2 * ((long - reduced) * 90 + h * 110)
    require(
        [Fraction(str(actual[k])) * 100 for k in ("nav", "im", "mm", "headroom")]
        == [100 * nav, 5 * gross, gross, 100 * nav - gross],
        "FX pool",
    )


def observers(p, actual):
    short = p["short_lots"]
    events = []
    for t in (1, 5, 7, 10):
        long = 10 if t >= 5 else 0
        sell = -short if t >= 10 else 0
        events.append([t + p["feedback"], [long, sell, 0], long + sell])
    prefix = sum(t <= p["cut"] for t, _, _ in events)
    require(
        actual["before_count"] == prefix
        and actual["before_last_obs"] == events[prefix - 1],
        "receipt prefix",
    )
    require(
        actual["cold_obs"] == events[prefix:] and actual["final_obs"] == events[-1],
        "cold suffix",
    )
    require(
        actual["native_position_sides"] == [1, 2]
        and actual["pos_lots"] == [[0, 10 - short]],
        "NET",
    )
    require(
        actual["side_lots"] == [[0, "long", 10], [0, "short", -short]], "gross legs"
    )
    gross = 105 * (10 + short)
    require(
        Fraction(str(actual["im"])) * 20 == gross
        and Fraction(str(actual["mm"])) * 100 == gross,
        "gross margins",
    )


def review(rows):
    require(len({r["round"] for r in rows}) == 1, "one round")
    key = rows[0]["round"]
    if key == "AG362":
        return funding_review(rows)
    check, grid = {
        "AG361": (
            hedge,
            dict(first=[0, 7], side=["long", "short"], imp2=[1, 4], cut=[22, 23, 28]),
        ),
        "AG363": (
            paid_expiry,
            dict(cross=[True, False], hedged=[True, False], paid_2002=[1, 3, 5]),
        ),
        "AG364": (
            cross_market,
            dict(
                feedback=["SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK"],
                reverse=[True, False],
                hedge_max_age_s=[120, 121],
                cutoff=[180000000000, 240000000019],
            ),
        ),
        "AG365": (
            observers,
            dict(feedback=[2, 3], cut=[8, 10, 12], short_lots=[6, 10]),
        ),
    }[key]
    unseen = set(product(*grid.values()))
    count = 0
    for row in rows:
        if "got" not in row:
            continue
        p, actual = row["params"], row["got"]
        unseen.remove(tuple(p[k] for k in grid))
        check(p, actual)
        bad = deepcopy(actual)
        if key == "AG361":
            bad["terminal_balances"]["0"][0] += 1
            bad["terminal_balances"]["7"][0] -= 1
        elif key == "AG363":
            bad["settlement_postings"][2][1] = 1
        elif key == "AG364":
            bad["mm"] += 1
            bad["headroom"] -= 1
        else:
            bad["side_lots"][0][2] -= 1
            bad["side_lots"][1][2] += 1
        try:
            check(p, bad)
        except ValueError:
            count += 1
        else:
            raise ValueError("undetected mutation")
    require(not unseen, "missing input combinations")
    return dict(checked=count, mutated=count, other_ids=len(rows) - count)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        rows = json.loads(Path(path).read_bytes())
        print(path, review(rows))
