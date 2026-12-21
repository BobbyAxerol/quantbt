"""Derive AG456–460 execution paths and terminal wallets from fixture inputs."""

import json


def expected(n, p):
    if n == 456:
        minute = 60_000_000_000
        assert p["cut"] == 3 * minute + 19
        exits = min(3, 2) if p["high"] >= 85 else 0
        fills = [[100, 88, 3, 3 * minute]]
        if exits:
            fills.append([101, 85, -exits, 4 * minute])
        cash = 20_000 - sum(price * q for _, price, q, _ in fills)
        return dict(
            fills=fills,
            accept_times=[[100, 2 * minute - 2], [101, 3 * minute]],
            cash_sum=cash,
            base_sum=3 - exits,
            nav=cash + 100 * (3 - exits),
        )
    if n == 457:
        fee = p.get("fee", 1)
        # One fee per consumed price level. Dust cannot purchase another lot.
        target = 3
        if "budget" in p:
            target = 1 + (p["budget"] - 100 - 2 * fee) // 101
        supply = 2 + int(p.get("t_fok", 2) >= 5)
        fills = (
            [[10, 100, 1], [10, 101, target - 1]]
            if target <= supply
            else [[11, 100, 1]]
        )
        spent = sum(price * qty + fee for _, price, qty in fills)
        lots = sum(qty for _, _, qty in fills)
        return dict(
            fills=fills,
            balances=[[20000 - spent, 0], [lots, 0]],
            fees=[fee] * len(fills) if fee else [],
            lots_consumed=lots,
        )
    if n == 458:
        side = p["side"]
        q = p["clip"]
        fills = [
            [4, q, 100],
            [5, 5 - q, 100 + 2 * side],
            [11, 5 - q, 100 + 8 * side],
            [13, q, 100 + 19 * side],
        ]
        pnl = side * sum((1 if t > 5 else -1) * qty * price for t, qty, price in fills)
        return dict(fills=fills, nav=20000 + pnl, fees=[])
    if n == 459:
        forced = p["depth"]
        return dict(
            fills=[[100, 10, 100], [300, forced, 66]],
            cancel_unfilled=4,
            cash=[300 + (66 - 100) * forced - 2 * 2, 0],
            lots_left=10 - forced,
            fees=[2, 2],
        )
    assert n == 460
    tokens = p["tokens"]
    fills = []
    for at, order, price, qty, delta in sorted(
        [(5, 10, 3, 1, 1), (11, 10, 3, 2, 2), (p["arrival"], 11, 99, 1, -3)]
    ):
        if order == 11:
            assert p["available_at_arrival"] == tokens
            admitted = tokens + delta >= 0
            if not admitted:
                continue
        tokens += delta
        fills.append([order, price, qty])
    # Mark BTC at 100, ETH at 2 and fee currency at 7.
    nav = (
        20000
        + 1200
        + 10 * 2
        + tokens * 7
        + sum(q * (px - (100 if order == 11 else 2)) for order, px, q in fills)
    )
    return dict(admitted=admitted, token_wallet=[tokens, 0], fills=fills, nav=nav)


def review(number, rows):
    seen = set()
    for r in rows:
        if "got" not in r:
            continue
        p = r["params"]
        oracle = expected(number, p)
        assert oracle == r["got"] == r["exp"], (number, p, oracle, r["got"])
        # An omitted fill must be caught even with the expected trace also edited.
        altered = {**oracle, "fills": oracle["fills"][:-1]}
        assert altered != expected(number, p)
        seen.add(json.dumps(p, sort_keys=True))
    assert len(seen) == {456: 24, 457: 12, 458: 12, 459: 24, 460: 24}[number]
    return len(seen)
