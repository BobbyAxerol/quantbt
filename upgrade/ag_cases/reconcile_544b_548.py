"""Read back observed economics from scenario inputs without using submitted expectations."""

import json
from fractions import Fraction

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def wallet(p):
    early = p["receipt_order"] == "rebate_first"
    latency = 4 if early else 8
    matched = p["tokens"] >= 3
    credits = [(5 + latency, 1), (11 + latency, 2), (14 if early else 9, 1)]
    debits = [(12 if early else 8, -2)]
    fills = [[10, 3, 1]]
    if matched:
        debits.append((9 + latency, -3))
        fills.append([11, 99, 1])
    fills.append([10, 3, 2])
    known = {
        str(t): p["tokens"] + sum(x for clock, x in credits + debits if clock <= t)
        for t in (6, 8, 9, 10, 12, 13, 14, 15, 17, 19, 20)
    }
    return dict(
        ioc_filled=matched,
        fills=fills,
        known_avail=known,
        known_res=dict.fromkeys(known, 0),
    )


def partial(p):
    btc, eth = (f"{s}USDT-PERP.BINANCE" for s in ("BTC", "ETH"))
    target = 105 + p["tp_shift"]
    trades = [
        (btc, 1, 2, 100),
        (eth, 1, 2, 200),
        (btc, 2, -1, target),
        (btc, 3, -1, target),
        (eth, 3, -2, 205),
    ]
    fills = [
        dict(sym=s, side="BUY" if q > 0 else "SELL", bar=b, qty=abs(q), px=float(x))
        for s, b, q, x in trades
    ]
    fee = Fraction(sum(abs(q) * x for _, _, q, x in trades), 1000)
    return dict(
        raw_row_count=5,
        raw_total_lots=8,
        fills=fills,
        sells=fills[2:],
        final_pos=[0, 0],
        sl_cancel_bars={btc: 2, eth: 3},
        fees_rounded=float(fee),
        equity_rounded=float(1000 - sum(q * x for _, _, q, x in trades) - fee),
    )


def bracket(p):
    side = 1 if p["side"] == "BUY" else -1
    high, low, close = p["hlc"]
    # Walk in long coordinates. Mirror both the path and the prices for shorts.
    points = [100, high, low, close]
    if (p["path"] == "OLHC") == (side == 1):
        points[1:3] = [low, high]
    fills = []

    def hit(child, level):
        fills.append(
            dict(order_id=f"BRACKET-001:{child}", px=100 + side * (level - 100))
        )

    for start, end in zip(points, points[1:]):
        for level in range(start, end, 1 if end > start else -1):
            if not fills and level == 99:
                hit("entry", level)
            elif len(fills) == 1 and level in (98, 105):
                hit("stop-loss" if level == 98 else "take-profit", level)
    fee = Fraction(sum(f["px"] for f in fills), 1000)
    remaining = side if len(fills) == 1 else 0
    mark = 100 + side * (close - 100) if remaining else fills[-1]["px"]
    return dict(
        raw_row_count=len(fills),
        raw_total_lots=len(fills),
        fills=fills,
        final_pos=remaining,
        fees_rounded=float(fee),
        equity_rounded=float(1000 + side * (mark - fills[0]["px"]) - fee),
    )


def stop(p):
    side, expiry = p["side"], p["exp_kind"]
    first = 0 if expiry == "ioc" else p["budget"]
    fills = [dict(order_id="entry", qty=3, px=100)]
    if first:
        fills.append(dict(order_id="stop", qty=first, px=100 - 5 * side))
    fills.append(
        dict(
            order_id="stop" if expiry == "gtd_bar3" else "peer",
            qty=3 - first,
            px=100 + 4 * side,
        )
    )
    fee = Fraction(sum(f["qty"] * f["px"] for f in fills), 128)
    return dict(
        fills=fills,
        final_pos=0,
        fees_num=float(fee),
        equity=float(1000 - 5 * first + 4 * (3 - first) - fee),
    )


def review(label, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    model, size = {
        "544b": (wallet, 4),
        "546": (partial, 24),
        "547": (bracket, 32),
        "548": (stop, 24),
    }[label]
    changed = 0
    cases = set()
    for row in rows:
        if label != "544b" and "_h1a_" not in row["test_id"]:
            continue
        key = json.dumps(row["params"], sort_keys=True)
        assert key not in cases
        cases.add(key)
        expected = model(row["params"])
        got = row["got"]
        validate(expected, got)
        for path, _ in _leaves(got):
            try:
                validate(expected, _mutate(got, path))
            except ValueError as error:
                assert error.args == (path,)
                changed += 1
            else:
                raise AssertionError(path)
    assert len(cases) == size
    return dict(rows=size, changes_detected=changed)
