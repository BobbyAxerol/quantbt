"""Reconstruct the synthetic AG378 and AG380–383 ledgers in integer units."""

from copy import deepcopy
from itertools import product
import json


def gap(clip, gap_vol, **_):
    minute = 60_000_000_000
    fills = [[95, 10, 3 * minute], [106, -clip, 3 * minute]]
    before = 20000 - 950 + clip * 106
    if gap_vol:
        fills.append([91, -1, 4 * minute])
    fills.append([91, -1, 5 * minute])
    cash = 20000 - sum(price * lots for price, lots, _ in fills)
    lots = sum(n for _, n, _ in fills)
    return dict(
        fills=fills,
        received_offset_ok=True,
        cash_pre_c4=before,
        cash_post_c4=before + 91 * gap_vol,
        terminal_cash=cash,
        terminal_inv=lots,
        nav_exact=str(cash + 100 * lots),
    )


def trailing(side, rate, move, clip, **_):
    bill = -side * (5 if rate == "0.01" else -5)
    fills = [[4, 7, 5, 100]]
    if move == 17:
        fills.extend(
            [[14, 17, clip, 100 + 12 * side], [20, 23, 5 - clip, 100 - 7 * side]]
        )
    pnl = sum(side * lots * (px - 100) for _, _, lots, px in fills[1:])
    return dict(
        funding_amount=bill,
        fills=fills,
        nav_exact=str(20000 + bill + pnl),
        cold_matches_direct=True,
    )


def tier(take_lots, threshold, budget, **_):
    # Unfilled FOK has no turnover. Fees have a minimum per execution.
    taken = take_lots if take_lots <= 2 else 0
    volume = 101 * taken
    fee = 1 if volume >= threshold else 3
    bought = (budget - fee) // 100
    fills = ([[11, 101, taken]] if taken else []) + [[10, 100, bought]]
    fees = ([3] if taken else []) + [fee]
    paid = volume + 100 * bought
    cash = 1000 - paid - sum(fees)
    return dict(
        fills=fills,
        bal_c0=[cash, 0],
        bal_c1=[bought, 0],
        bal_c2=[taken, 0],
        report_fees=fees,
        fee_volume=[paid],
        nav_exact=str(1000 - sum(fees) - taken),
    )


def rebate(rebate_at, tokens, arrival_fixed, **_):
    pre = tokens + int(rebate_at < arrival_fixed)
    fills, fees = [], []
    for at, order, price, size, cost in sorted(
        [(rebate_at, 10, 3, 1, -1), (arrival_fixed, 11, 99, 1, 2), (11, 10, 3, 2, -2)]
    ):
        if sum(fees) + cost <= tokens:
            fills.append([order, price, size])
            fees.append(cost)
    # Opening inventory is 12 BTC and 10 ETH. Mark BTC at 100, ETH at 2.
    pnl = sum((px - (100 if order == 11 else 2)) * n for order, px, n in fills)
    left = tokens - sum(fees)
    return dict(
        fills=fills,
        fees=fees,
        token_bal=[left, 0],
        pre_ioc_token_bal=[pre, 0],
        late_ack_ok=True,
        nav_exact=str(21220 + pnl + 7 * left),
    )


def charges(economic, **_):
    fills = [[10, 3, 1], [11, 101, 15]]
    if economic >= 7:
        fills.append([10, 3, 11])
    # Funding credits two ETH and debits one token. Each fill costs one token.
    marked = 20000 + 15 * 100 + 12 * 2 + (59 - len(fills)) * 7
    return dict(fills=fills, nav_exact=str(marked + sum(n for _, _, n in fills)))


def reserve(action, fee, economic, **_):
    unit = 1 + fee
    left = 4 * unit + 4 - unit
    held = (2 if action == "shrink" else 0) * unit
    fills = [[12, 101, 1]]
    if economic < 7:
        held += 4 - unit
    else:
        fills.append([12, 101, left - held - fee])
        left = held
    cash = 20000 + 101 * sum(q for _, _, q in fills)
    return dict(
        fills=fills,
        wallet_base=[left - held, held],
        wallet_cash=[cash, 0],
        fees=[fee] * len(fills),
        nav_exact=str(cash + 100 * left),
    )


GRIDS = {
    378: [
        (
            gap,
            dict(
                feedback=["SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK"],
                path=["OHLC", "OLHC"],
                clip=[1, 3],
                gap_vol=[0, 1],
            ),
        )
    ],
    380: [
        (
            trailing,
            dict(
                side=[-1, 1],
                rate=["0.01", "-0.01"],
                move=[17, 18],
                clip=[1, 4],
                cut=[10, 13],
            ),
        )
    ],
    381: [
        (
            tier,
            dict(
                take_lots=[2, 3],
                threshold=[200, 202, 203],
                budget=[201, 202],
                restore=[True, False],
            ),
        )
    ],
    382: [
        (
            rebate,
            dict(tokens=[1, 2, 3], cut=[6, 8], rebate_at=[5, 7], arrival_fixed=[6]),
        ),
        (charges, dict(reverse=[True, False], economic=[6, 8], cut=[7, 11])),
    ],
    383: [
        (
            reserve,
            dict(
                action=["cancel", "shrink"],
                other=[True, False],
                fee=[0, 1],
                economic=[6, 7, 8],
            ),
        )
    ],
}


def review(number, rows):
    def key(p):
        return json.dumps(p, sort_keys=True)

    remaining = {
        key(dict(zip(grid, values, strict=True))): oracle
        for oracle, grid in GRIDS[number]
        for values in product(*grid.values())
    }
    count = len(remaining)
    for row in rows:
        if "got" not in row:
            continue
        params = row["params"]
        oracle = remaining.pop(key(params))
        expected = oracle(**params)
        if key(row["got"]) != key(expected) or key(row["exp"]) != key(expected):
            raise ValueError(row["test_id"])
        # Corrupt one detail without changing the reported NAV.
        changed = deepcopy(row["got"])
        if oracle is gap:
            changed["cash_post_c4"] += 91
        elif oracle is trailing:
            changed["funding_amount"] *= -1
        elif oracle is tier:
            changed["fee_volume"][0] += 101
        elif oracle is rebate:
            changed["pre_ioc_token_bal"][0] += 1
        elif oracle is charges:
            changed["fills"].reverse()
        elif sum(changed["wallet_base"]):
            wallet = changed["wallet_base"]
            delta = 1 if wallet[0] else -1
            wallet[0] -= delta
            wallet[1] += delta
        else:
            changed["fees"].pop()
        if key(changed) == key(expected):
            raise ValueError("surviving mutation")
    if remaining:
        raise ValueError("missing economic cases")
    return count
