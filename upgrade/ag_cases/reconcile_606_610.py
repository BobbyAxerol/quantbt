"""Reconstruct AG606–610 obligations independently of QuantBT and AG helpers."""

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil

from reconcile_536_542 import _leaves
from reconcile_543_545 import validate


def bracket(p):
    side = 1 if p["side"] == "BUY" else -1
    if "cap" in p:
        first = 1 if p["clock"] == "CloseIngressOHLCV1" else 2
        clip = p["cap"]
        remain = 4 - clip
        px = 100. + side * 5
        fee = (400 + clip * px) / 1000
        nav = 1000. + 5 * clip - 4 * remain - fee
        return dict(fills=[[first, "entry", 4., 100.], [3, "take_profit", float(clip), px]],
                    sl_cancel_bars=[3], rem_pos=side*remain, fees=fee,
                    nav_close=round(nav, 10), vol_invariant=True)
    # Seed zero gaps through the entry and SL. Seed one revisits TP after entry.
    if p["seed"] == 0:
        bar, a, b, leg = 3, 100. - 3*side, 100. - 3*side, "stop_loss"
    else:
        assert p["seed"] == 1
        bar, a, b, leg = 2, 100., 100. + 5*side, "take_profit"
    fees = (a+b)/1000
    return dict(fills=[[bar, "entry", a], [bar, leg, b]], fees=fees,
                equity=round(1000. + side*(b-a) - fees, 10), cancels=1, end_pos=0)


def priority(p):
    s, a, b = p["side"], p["qa"], p["qb"]
    px = 100. + s * p["gap"]
    fills = [["alpha", s*a, 100.], ["beta", s*b, 100.]]
    pos = s * (a+b)
    todo = [["alpha", -s*a], ["beta", s*b]]
    for cap in (4, a+b):
        while cap and todo:
            name, q = todo[0]
            take = min(abs(q), cap) * (1 if q > 0 else -1)
            fills.append([name, take, px])
            pos += take
            cap -= abs(take)
            todo[0][1] -= take
            if not todo[0][1]:
                todo.pop(0)
        if todo:
            at_two = pos
    assert not todo and pos == 2*b*s
    return dict(fills=fills, bar2_pos=at_two, beta_cost_basis=(100+px)/2)


def revised(p):
    # Only an amend moves the stop of A's remaining book to 90.
    fills, positions, inventory = [], [], {"a": 0, "b": 0}
    cash, fees = 1000., 0.
    for bar, px in enumerate([100., 100., 92., 120., 100., 90., 70., 100.]):
        legs = []
        if bar == 1:
            legs = [("a", 2), ("b", 2)]
        if bar == 2:
            legs = [("a", 2)]
        if bar == 3:
            legs = [("a", -p["partial"])]
        if bar == 5 and p["action"] == "amend":
            legs = [("a", -min(inventory["a"], p["stop_cap"]))]
        if bar == 6:
            legs = [(k, -v) for k, v in inventory.items() if v]
        for name, qty in legs:
            inventory[name] += qty
            assert inventory[name] >= 0
            cash -= qty * px
            fees += abs(qty) * px / 256
            fills.append([name, qty, px])
        positions.append(sum(inventory.values()))
    return dict(fills=fills, positions=positions, fees=fees, equity=cash-fees)


def recover(p):
    def label(key, leg):
        args = ("alpha" if key == "base" else "beta", "X", "grid", key)
        return "owned-v2-" + sha256(json.dumps(args).encode()).hexdigest()[:24] + "-" + leg

    left = {"base": 5, "peer": 2}
    order = list(left)[::-1] if p["reverse"] else list(left)
    fills = [[k, left[k], 100.] for k in order]
    stopped = {"base"}
    if 100*(1-Fraction(str(p["peer_sl_pct"]))) >= 93:
        stopped.add("peer")
    tp = 100*(1+Fraction(str(p["peer_tp_pct"])))
    for px, budget in [(93., 1), (115., 4), (115., 7)]:
        for k in order:
            if k not in stopped and px < tp:
                continue
            qty = min(budget, left[k])
            if qty:
                fills.append([label(k, "sl" if k in stopped else "tp"), qty, px])
                budget -= qty
                left[k] -= qty
    return dict(fills=fills, end_pos=sum(left.values()))


def ticks(p):
    if "seq_a" in p:
        out = {}
        for letter in "ab":
            seq = p["seq_" + letter]
            vwap = Fraction(sum(q*x for x, q in seq), sum(q for _, q in seq))
            assert vwap.denominator == 1
            out[letter+"1_tp"] = seq[0][0] + p["dist"]
            out[letter+"2_tp"] = int(vwap) + p["dist"]
        return out
    raw = Fraction(p["num"], 2) + (3 if p["profit"] else -3)
    funcs = {"floor": int, "toward_zero": int, "ceiling": ceil, "half_even": round}
    if p["mode"] == "exact":
        assert raw.denominator != 1
        return dict(code="OFF_GRID", tick=None)
    return dict(code=None, tick=funcs[p["mode"]](raw))


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    i = int(i)
    seen = set()
    changes = 0
    for row in rows:
        if "_h1a_" not in row["test_id"] and not (
            (i == 606 and "_h3_" in row["test_id"]) or (i == 610 and "_h1c_" in row["test_id"])
        ):
            continue
        key = json.dumps(row["params"], sort_keys=True)
        assert key not in seen
        seen.add(key)
        target = (bracket, priority, revised, recover, ticks)[i-606](row["params"])
        validate(target, row["got"])
        if "fills" in target:
            assert row["fills"] == target["fills"]
        for path, _ in _leaves(target):
            altered = deepcopy(target)
            part = altered
            for k in path[:-1]:
                part = part[k]
            part[path[-1]] = "wrong" if part[path[-1]] is None else None
            try:
                validate(target, altered)
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert len(seen) == {606: 24, 607: 16, 608: 12, 609: 16, 610: 22}[i]
    return dict(rows=len(seen), changes_detected=changes)
