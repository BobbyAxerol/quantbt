"""Reconstruct fills, observable decisions and wallet boundaries for AG465–470."""

import json
import math

from reconcile_revision_460_465 import replacement


def expected(n, p):
    if n == 465:
        return replacement(p, False)
    if n == 466:
        sign = 1 if p["side"] == "BUY" else -1
        first = 1 if p["path"] == "OHLC" else -1
        if "future_bar3" in p:
            retouch = sign != first
            closed = retouch or p["future_bar3"] == "tp_hit"
            return dict(
                retouch_bar2=retouch,
                fill_count=1 + closed,
                pos_end=0 if closed else sign,
            )
        entry = 100 - 2 * sign
        exit_px = 100 + first * 5
        tp, sl = "BRACKET-001:take-profit", "BRACKET-001:stop-loss"
        winner, other = (tp, sl) if first == sign else (sl, tp)
        fee = (entry + exit_px) / 1000
        return dict(
            fills=[["BRACKET-001:entry", 1, entry], [winner, 1, exit_px]],
            canceled=[other],
            fees=fee,
            equity=1000 + sign * (exit_px - entry) - fee,
        )
    if n == 467:
        if "delta_ns" in p:
            if p["delta_ns"] > 0:
                return "UNAVAILABLE_P1NS"
            return {
                99: "SELL_CROSSED_BUY_OK",
                100: "AT_REFERENCE",
                101: "BUY_CROSSED_SELL_OK",
            }[p["ref_ticks"]]
        trigger = p["case"] == "working_valid_trigger"
        return dict(
            fills=["held", "peer"] + (["dogeStop"] if trigger else []),
            fees=(1988 * 14000 + trigger * 758 * 13376) / 10**7 / 128,
        )
    if n == 468:
        if "fok_qty" in p:
            fills = [[10, 100, 2]]
            if p["fok_qty"] <= 5 - 2:
                fills.append([11, 100, p["fok_qty"]])
            return dict(fills=fills, fees=[1] * len(fills))
        if "horizon" in p:
            assert p["horizon"] == 8 < p["ack"]
            return dict(
                known=[2, 0, 1, 2, 0], actual=[2, 1, 0, 2, 0], venue_reserved=100 + 1
            )
        at = 7 if p["locus"] == "native" else p["ack"]
        actions = [[0, 2], [2, 6]]
        if at < 12 and not p["accept"]:
            actions.append([2, max(at, 10)])
        return dict(actions=actions + [[1, max(12, at)]])
    if n == 469:
        if "qty_case" in p:
            kind = p["qty_case"]
            if kind in ("price_only", "valid_reduce_to_1"):
                return dict(
                    event="amend",
                    state=[2 if kind == "price_only" else 1, 99, 88],
                    reject_code=None,
                )
            return dict(
                event="reject",
                state=[2, 50, 75],
                reject_code=3 if kind == "unknown_target" else 4,
            )
        side = p["side"]
        dist = p["distance"]
        child = "owned-v2-ebf8a7fd8dcbc1aad8269c4d-"
        fills = [["base", 5 * side, 100]]
        if dist >= 5:
            fills.extend(
                [
                    [child + "sl", -2 * side, 100 - side * dist],
                    [child + "sl", -3 * side, 100],
                ]
            )
        else:
            fills.append([child + "tp", -5 * side, 100 + side * 4])
        return dict(
            rejected=dist >= 5 and p["amend_mode"] == "disable_stop", fills=fills
        )
    assert n == 470
    if "vol_profile" not in p:
        return dict(
            fills=[fill(30, 3, 5), fill(31, 4, 3), fill(31, 5, 1), fill(32, 5, 1)],
            total_sold=5,
            base_end=0,
            nav=20000,
        )
    orders = [[30, 4], [31, 4]]
    fills = []
    for minute, cap in enumerate(map(int, p["vol_profile"].split("_")), 3):
        if minute == 5 and int(p["final_price"]) > 101:
            break
        for row in orders:
            quantity = min(row[1], cap)
            if quantity:
                fills.append(fill(row[0], minute, quantity))
                cap -= quantity
                row[1] -= quantity
    return dict(fills=fills, nav=20_000 - sum(x[-1] for x in fills))


def fill(order, minute, qty):
    t = minute * 60_000_000_000
    return [order, t, t, t + 20, 101, qty]


def matches(actual, oracle):
    if not isinstance(oracle, dict):
        return actual == oracle
    return actual.keys() == oracle.keys() and all(
        math.isclose(actual[k], v, abs_tol=1e-12, rel_tol=0)
        if k in ("fees", "equity") and isinstance(v, float)
        else actual[k] == v
        for k, v in oracle.items()
    )


def review(number, rows):
    seen = set()
    for r in rows:
        if "got" not in r and "outcome" not in r:
            continue
        p = r["params"]
        item = r.get("got", r.get("outcome"))
        oracle = expected(number, p)
        assert matches(item, oracle), (number, p, item, oracle)
        if "exp" in r:
            assert all(oracle[k] == v for k, v in r["exp"].items())
        bad = dict(item) if isinstance(item, dict) else "wrong_trigger"
        if isinstance(bad, dict):
            bad.pop(next(iter(bad)))
        assert not matches(bad, oracle)
        seen.add(json.dumps(p, sort_keys=True))
    assert len(seen) == {465: 48, 466: 32, 467: 35, 468: 27, 469: 53, 470: 10}[number]
    return len(seen)
