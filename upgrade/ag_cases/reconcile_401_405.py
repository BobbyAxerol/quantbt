"""Reprice the synthetic margin, funding, wallet and resolution traces."""

from copy import deepcopy
from decimal import Decimal
import json


def _pool(p):
    stress = p["shock"]
    # All admission inputs precede the third fill and the future mark.
    accepted = 100 * (85 + 24 - 2 * 2) >= 12 * 11 * (100 - stress)
    ids = [29] + [100] * accepted + [31]
    mark = int(p["future"])
    reduce = int(accepted and mark == 65)
    cash = 109 - 2 * len(ids) - reduce * (2 * (100 - 83) + 2)
    net = 1 + 10 * accepted - 6 - 2 * reduce
    nav = 2 * (cash + 60 + net * (mark - 100))
    scenario = nav + 2 * net * (stress - mark)
    return dict(
        c3_order_ids=ids,
        later_count=reduce,
        quote_avail=cash,
        pool_nav=str(nav),
        scenario_nav=str(scenario),
        mm=str(max(nav - scenario, 0) // 10),
        restore_ok=True,
    )


def _hedge(p):
    stale = p["delay_kind"] == "mark"
    closes = [[103, 114, 3]] if stale else [[32, 112, 2], [101, 112, 1]]
    fills = [[100, 100, 10], [31, 110, 6]] + closes
    fees = [2] * len(fills)
    pnl = sum((px - 100) * qty for _, px, qty in closes)
    remaining = 10 - sum(qty for _, _, qty in closes)
    return dict(
        fills=fills,
        cover_rejected=stale,
        positions=[["long", remaining, pnl], ["short", -6, 0]],
        cash_avail=1000 + pnl - sum(fees),
        fees=fees,
    )


def _episodes(p):
    if "cut" not in p:
        return dict(
            episodes=[[side, q, -q] for side, q in (("long", 10), ("short", -6))],
            distinct_opening_ops=True,
            rcpt_synced=True,
        )
    bills = [-2, -4, -4, 1, -3]
    deltas = [[k, x - (bills[k - 1] if k else 0)] for k, x in enumerate(bills)]
    paid = sum(x for _, x in deltas)
    return dict(
        deltas=deltas,
        final_payments=[[801, 4, paid], [803, 0, -6]],
        avail=128 + paid - 6,
        pre_revs=[0, 1, 2],
        restore_eq=True,
    )


def _wallet(p):
    cash = {"0:1": 170 - 2 - 9, "1:1": 40 - 2, "1:2": 25 - 2 + 11, "1:3": 40 - 2 - 6}
    left = 4
    reductions = []
    for owner in (1, 0) if p["reverse"] else (0, 1):
        qty = min(left, owner + 2)
        left -= qty
        reductions.append([301 + owner, qty])
        cash[f"{owner}:1"] -= 5 * qty + 2
    nav = (
        2 * (cash["0:1"] + cash["1:1"] - 10 * 10)
        + 3 * (cash["1:2"] - 10 * 10)
        + 4 * (cash["1:3"] - 6 * 15)
    )
    exposure = 2 * 90 * 10 + 3 * 110 * 10 + 4 * 85 * 6
    return dict(
        reductions=reductions,
        wallets=cash,
        payments=[-9, 11, -6],
        pool_nav=str(nav),
        pool_mm=str(Decimal(exposure) / 100),
        restore_ok=True,
    )


def _resolution(p):
    hit = 97 if p["scenario"] == "trough-first" else 110
    coarse = 110 if p["path"] == "OHLC" else 97
    trigger = hit - 5
    fill = trigger + (1 if hit == 110 else -1)
    return dict(
        signal_exit_by_width={"1": hit, "60": hit, "120": coarse},
        bar1m_trigger=trigger,
        bar1m_fill=fill,
        auth_matches_entry=True,
        bar1m_nav_exact=str(20000 + fill - 95),
    )


def review(number, rows):
    oracle, count = {
        401: (_pool, 12),
        402: (_hedge, 8),
        403: (_episodes, 6),
        404: (_wallet, 8),
        405: (_resolution, 6),
    }[number]
    seen = set()
    for row in rows:
        if "got" not in row:
            continue
        seen.add(json.dumps(row["params"], sort_keys=True))
        expected = oracle(row["params"])
        if expected != row["got"] or expected != row["exp"]:
            raise ValueError((row["test_id"], expected, row["got"]))
        altered = deepcopy(row["got"])
        if number == 401:
            altered["c3_order_ids"].insert(1, 100)
        elif number == 402:
            altered["cash_avail"] += 2
        elif number == 403:
            (altered.get("deltas") or altered["episodes"])[0][-1] *= -1
        elif number == 404:
            altered["wallets"]["1:3"] += 6
        else:
            altered["bar1m_fill"] = altered["bar1m_trigger"]
        if altered == expected:
            raise ValueError("altered trace accepted")
    if len(seen) != count:
        raise ValueError("incomplete grid")
    return count
