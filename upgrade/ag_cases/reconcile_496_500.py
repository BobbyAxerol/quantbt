"""Reconstruct fractional tick visits, bracket gaps and forced-close receipts."""

from fractions import Fraction
from math import ceil, floor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile_476_485 import compare

OPEN = 120_000_000_000
CLOSE = 180_000_000_000
LEG = 20_000_000_000


def visits(path):
    prices = {"OHLC": (100, 113, 90, 100), "OLHC": (100, 90, 113, 100)}[path]
    for k, (a, b) in enumerate(zip(prices, prices[1:])):
        for i in range(1, abs(b - a) + 1):
            px = a + i * (1 if b > a else -1)
            if px >= 108:
                yield OPEN + LEG * (k + Fraction(i, abs(b - a))), px


def minute(p, clock):
    def reject(identity, reason):
        return dict(
            report_id=identity,
            order_id=30,
            revision_id=1,
            report_kind=2,
            economic_at=CLOSE,
            received_at=CLOSE + 20,
            fill_delta_lots=0,
            fill_price_ticks=None,
            reason=reason,
        )

    if "bad_price" in p:
        if p["bad_price"] == 0:
            return dict(
                error_type="ValueError",
                error_msg="price_ticks must be in [1, 9223372036854775807]",
            )
        return dict(rejects=[reject(2, "PRICE_BAND")])
    ticks = list(visits(p["path"]))
    first = ticks[0][0]

    def fill(rev, price, lots):
        return [[rev, price, lots, CLOSE, CLOSE, CLOSE + 20]] if lots else []

    if "shift" in p:
        sold = int(first <= ceil(first) + p["shift"])
        return dict(fills=fill(1, 108, sold), cash=[20000 + 108 * sold, 0, 0])
    assert Fraction(clock["touch1_num"], clock["touch1_den"]) == first
    effect = clock["submit_amend"] + 3
    assert effect == clock["effect_amend"]
    acks = [[1, OPEN - 1, OPEN]]
    if "effect_point" in p:
        last = ticks[-1][0]
        assert Fraction(clock["touch2_num"], clock["touch2_den"]) == last
        assert (
            effect
            == {
                "floor_t1": floor(first),
                "ceil_t1": ceil(first),
                "ceil_t2": ceil(last),
            }[p["effect_point"]]
        )
        price = next((v for t, v in ticks if t > effect), 0)
        cash = 20000 + price
        return dict(
            fills=fill(2, price, int(price > 0)),
            cash=[cash, 0, 0],
            base=[0, int(price == 0), 0],
            mutation_diff=f"root[0]: {cash + 1} != {cash}",
        )
    assert effect == {"floor": floor(first), "ceil": ceil(first)}[p["effect_side"]]
    if first <= effect:
        return dict(
            fills=fill(1, 108, 2),
            cash=[20216, 0, 0],
            base=[0, 0, 0],
            rejects=[reject(3, "ORDER_ALREADY_TERMINAL")],
            acks=acks,
        )
    sold = int(p["action_kind"] == "shrink_2_to_1")
    return dict(
        fills=fill(2, 108, sold),
        cash=[20000 + 108 * sold, 0, 0],
        base=[sold, 2 * (1 - sold), 0],
        rejects=[],
        acks=acks + [[2, CLOSE, CLOSE + 20]],
    )


def bracket(p):
    if "guard" in p:
        return dict(
            error_type="ValueError",
            error_msg={
                "zero_qty": "BracketOrderSpec.qty must be > 0",
                "missing_exits": "BracketOrderSpec requires take_profit_price or stop_loss_price",
            }[p["guard"]],
        )
    sign = {"BUY": 1, "SELL": -1}[p["side"]]
    start = [2, "entry", 100]
    if "pre_wick" not in p:
        return dict(
            fills=[start, [3, "stop_loss", 97] if sign > 0 else [2, "take_profit", 95]]
        )
    profit = p.get("gap_leg") == "gap_tp"
    price = 100 + sign * (6 if profit else -3)
    fills = [start, [4, "take_profit" if profit else "stop_loss", price]]
    if "future_px" in p:
        return dict(fills=fills, mutation_diff="root[1][0]: 3 != 4")
    fee = (price + 100) / 1000
    return dict(
        fills=fills, fees=fee, equity=1000 + sign * (price - 100) - fee, cancel_count=1
    )


def liquidation(p, clock):
    lots = p["depth"]
    if p.get("capital") == 300:
        reason = {
            1: "order risk worsens maintenance deficit",
            9: "INSUFFICIENT_NATIVE_CURRENCY",
        }[lots]
        return dict(
            rejects=[dict(order_id=300, report_kind=7, reason=reason)], cash=298
        )
    data = dict(fills=[[100, 10, 100], [300, lots, 66]])
    if "fb_latency" in p:
        receipt = CLOSE + max(20, p["fb_latency"])
        assert clock["receipt"] == receipt
        assert clock["cut"] == (CLOSE if p["cut_kind"] == "at_match" else receipt - 1)
        data.update(
            cash=p["capital"] - 4 - lots * (100 - 66),
            remaining_lots=10 - lots,
            fees=[2, 2],
            cancel_unfilled=4,
        )
    if "future_high" in p:
        data.update(mutation_diff=f"root[1][1]: {lots - 1} != {lots}")
    return data


def review(number, rows):
    assert (
        len({r["test_id"] for r in rows})
        == len(rows)
        == {496: 32, 498: 40, 500: 24}[number]
    )
    for row in rows:
        assert row["round"] == f"AG{number}"
        p = row["params"]
        if number == 496:
            expected = minute(p, row["clock"])
        elif number == 498:
            expected = bracket(p)
        else:
            expected = liquidation(p, row["clock"])
        compare(row["got"], expected)
    return len(rows)
