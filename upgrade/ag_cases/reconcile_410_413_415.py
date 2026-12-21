"""Reconstruct selected baseline traces without importing the simulator or AG strategy."""

from copy import deepcopy
from fractions import Fraction
from itertools import product
import math


def _touch(p, cancel):
    low_first = not cancel and p["path"] == "OLHC"
    start = 90 if low_first else 100
    elapsed = 20_000_000_000 * (
        int(low_first) + Fraction(p["limit"] - start, p["high"] - start)
    )
    if cancel:
        if Fraction(p["touch_frac"]) != elapsed or p["floor_ns"] != math.floor(elapsed):
            raise ValueError("cancel clock")
        hit = int(elapsed <= p["offset_ns"])
        revision = 1
    else:
        clock = elapsed + 120_000_000_000
        if (p["floor"], p["ceil"]) != (math.floor(clock), math.ceil(clock)):
            raise ValueError("amend clock")
        hit = 1
        revision = 1 + int(p["floor"] + p["shift"] < clock)
    price = p["limit"] + 2 * (revision - 1)
    seal = 180_000_000_000
    available = seal + 20
    quote = 20_000 + price * hit
    if cancel:
        seq = p["callbacks"]
        clocks = [t for t, _, _ in seq]
        if not (
            len(seq) == p["callback_count"]
            and clocks == sorted(clocks)
            and {available - 1, available} <= set(clocks)
        ):
            raise ValueError("missing boundary")
        for at, ids, cash in seq:
            visible = hit and at >= available
            if ids != ([2] if visible else []) or cash != (
                quote if visible else 20_000
            ):
                raise ValueError("receipt")
        extra = dict(callback_cash_matches_fill_reports=True)
    else:
        extra = dict(winning_rev=revision)
    return dict(
        fills=[[revision, price, 1, seal, seal, available]] * hit,
        bal_c0=[quote] + [0] * 6,
        bal_c1=[1 - hit] + [0] * 6,
        pre_receipt_quotes=[20_000],
        receipt_final_quote=quote,
        **extra,
    )


def _depth(p):
    # At most four inside the independent limit. Reduce-only can use the
    # same four lots. The follower buys/sells the three at the outside level.
    s = p["sign"]
    leads = p["ind_at"] == 1 and (p["tif"] == "ioc" or p["ind_qty"] == 4)
    first = 10 if leads else 11
    at = 3 if leads else 4
    return dict(
        fills=[
            [first, 0, at, -s, str(100 + s)],
            [first, 0, at, -3 * s, "100"],
            [12, 0, 6, -3 * s, str(100 - s)],
        ],
        consumed=7,
        fees=[1, 1, 1],
        pos=[-3 * s, 1],
        wallet=[19998, 0],
        nav_exact="19995",
    )


def review(number, rows):
    feedback = ("SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK")
    axes = {
        410: dict(
            feedback=feedback, path=("OHLC", "OLHC"), high=(119, 123), shift=(0, 1, 2)
        ),
        413: dict(
            feedback=feedback, high=(200100, 200099), offset_ns=(99999, 100000, 100001)
        ),
        415: dict(
            sign=(-1, 1), tif=("ioc", "fok"), ind_qty=(4, 5), ind_at=(1, 3), cut=(3, 4)
        ),
    }[number]
    todo = set(product(*axes.values()))
    checked = 0
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        todo.remove(tuple(p[k] for k in axes))
        if (
            number != 415
            and p["limit"] != {119: 107, 123: 105, 200100: 101, 200099: 101}[p["high"]]
        ):
            raise ValueError("unexpected limit")
        expected = _depth(p) if number == 415 else _touch(p, number == 413)
        if row["got"] != expected or row["exp"] != expected:
            raise ValueError((row["test_id"], expected, row["got"]))
        bad = deepcopy(row["got"])
        if number == 415:
            bad["fills"][0][0] = 21 - bad["fills"][0][0]
        elif number == 410:
            bad["winning_rev"] = 3 - bad["winning_rev"]
        else:
            bad["bal_c0"][0] += 101
        if bad == expected:
            raise ValueError("altered ledger accepted")
        checked += 1
    if todo:
        raise ValueError("incomplete scenario set")
    return checked
