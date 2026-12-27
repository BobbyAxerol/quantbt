"""Rebuild economic fields for sealed AG536–542 cases without importing the engine."""

from fractions import Fraction as F


def targets(p):
    side = p["side"]
    sources = [100 + side * F(n, 100) for n in (10, 14)]
    levels = [1000 + side, 1000 + side * (1 + (p["tp2_mode"] == "one_tick_apart"))]
    reach = 1 + (p["wick_reach"] == "both_ticks")
    trades = [(-1, 3 * side, 1000)]
    for k, price in enumerate(levels):
        if abs(price - 1000) <= reach:
            trades.append((k, -side, price))
    fees = F(sum(abs(q) * px for _, q, px in trades), 10240)
    equity = 10000 + sum(F(q * (1000 - px), 10) for _, q, px in trades) - fees
    fills = [
        dict(bar_index=1, target_index=k, signed_lots=q, price_ticks=px)
        for k, q, px in trades
    ]
    return dict(
        raw_row_count=len(trades),
        raw_total_abs_lots=sum(abs(q) for _, q, _ in trades),
        tp_ticks=levels,
        source_tp_exact=list(map(str, sources)),
        remaining_lots=sum(q for _, q, _ in trades),
        total_fee_num=fees.numerator,
        total_fee_den=fees.denominator,
        equity_1e9=round(equity * 10**9),
        fills=fills,
        exits=fills[1:],
    )


def trailing(p):
    side, clip = p["side"], p["clip"]
    effect = p["cancel_at"] + 2
    # The second quote is economic at 7, even if its report arrives after cancel.
    held = clip if effect < 7 else 5
    legs = [(4, clip, 0), (7, held - clip, 2), (9, -1, 8), (13, 1 - held, 19)]
    fills = [
        dict(
            order_id=100 + int(q < 0),
            economic_at=t,
            received_at=t + 3,
            lots=abs(q),
            price_ticks=100 + side * off,
        )
        for t, q, off in legs
        if q
    ]
    return dict(
        raw_row_count=len(fills),
        raw_total_lots=2 * held,
        exit_order_ids=[101],
        exit_total_lots=held,
        nav=20000 - sum(q * off for _, q, off in legs),
        fills=fills,
        exits=[r for r in fills if r["order_id"] == 101],
        ack_clocks=[
            dict(
                order_id=100,
                report_kind="Canceled",
                economic_at=effect,
                received_at=effect + 3,
            )
        ],
    )


def chase(p):
    moved = p["stop_mode"] == "distance"
    want = p["fok_demand"]
    depth = [(101 + 5 * moved, 2), (102 + 5 * moved, p["lvl2_vol"])]
    available = sum(q for px, q in depth if px <= 102)
    filled = want if available >= want else 0
    cost = max(0, filled - 2) + filled
    reason = (
        "NONE"
        if filled
        else (
            "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
            if available
            else "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"
        )
    )
    return dict(
        chase=dict(
            reason="MAXIMUM_DISTANCE" if moved else "DEADLINE_INCOMPLETE",
            stop_at=7 if moved else 12,
            action_count=2,
            filled=0,
            nav=20000 - cost,
        ),
        fok=dict(
            original_fill_count=int(filled > 0) + int(filled > 2),
            actual_fill_lots=filled,
            lots_consumed=filled,
            cancel_reason=reason,
            nav=20000 - cost,
        ),
    )


def reduce_pair(p):
    side = p["sign"]
    remaining = 4
    book = list(p["depth_split"])
    fills = []
    gross = 0
    for j, (tif, demand) in enumerate(zip(p["order_pair"], p["qty_pair"], strict=True)):
        cap = min(remaining, sum(book), demand)
        if tif == "fok" and cap < demand:
            continue
        for k, px in enumerate([100 + side, 100]):
            take = min(book[k], cap)
            if take:
                book[k] -= take
                cap -= take
                remaining -= take
                gross += side * take * (px - 100)
                fills.append(
                    dict(
                        order_id=10 + j,
                        at=3 + j,
                        signed_lots=-side * take,
                        price_ticks=px,
                    )
                )
    return dict(
        raw_row_count=len(fills),
        raw_total_abs_lots=4 - remaining,
        lots_consumed=5 - sum(book),
        terminal_lots=side * remaining,
        realized_pnl=gross,
        fees=[1] * len(fills),
        cash=20000 + gross - len(fills),
        fills=fills,
        exits=fills,
    )


def reconnect(p):
    qty = int(10 - 8 <= p["age"])
    cash = 20000 - (99 + 1) * qty
    return dict(
        valid_at_4=True,
        valid_at_6=False,
        valid_at_10=True,
        levels_at_10=[[3, 10, 99, 2, 8, True], [3, 10, 100, 4, 7, True]],
        ref_count=qty,
        fill_count=qty,
        fill_px=99 * qty,
        cash=cash,
        base_lots=1 + qty,
        nav=cash + 100 * (1 + qty),
    )


def maintenance(p):
    px = p["exec_px"]
    fills = [dict(order_id=100, side=1, price_ticks=100, lots=10)]
    mark = int(p["future_mark"])
    maintenance = F(10 * mark, 100)
    qty = 4 if 298 + 10 * (mark - 100) < maintenance else 0
    if qty:
        fills.append(dict(order_id=301, side=-1, price_ticks=px, lots=qty))
    pnl = qty * (px - 100)
    return dict(
        raw_row_count=len(fills),
        raw_total_lots=10 + qty,
        cash_available=300 - 2 * len(fills) + pnl,
        cash_reserved=0,
        terminal_lots=10 - qty,
        realized=pnl,
        fees=[2] * len(fills),
        fills=fills,
        exits=fills[1:],
    )


def pool(p):
    fx = F(p["fx"])
    # In reporting units an exit realizes -5 instead of -10, costs 2 and removes 1.8 MM per lot.
    nav = 2 * (219 - 2 - 9 + 10 - 100) - 77 * fx
    mm = 18 + 11 * fx
    sells = []
    for key, order in (("d1", 301), ("d2", 302)):
        if nav >= mm:
            break
        q = p[key]
        sells.append(dict(order_id=order, lots=q, price_ticks=95))
        nav += 10 * q - 4
        mm -= F(9 * q, 5)
    lots = sum(r["lots"] for r in sells)
    return dict(
        raw_exit_count=len(sells),
        raw_exit_lots=lots,
        sells=sells,
        cash_0_1=208 - 5 * lots - 2 * len(sells),
        cash_0_2=23,
        cash_1_1=10,
        funding_amount=-9,
        nav_1e6=round(nav * 10**6),
        mm_1e6=round(mm * 10**6),
    )


def _leaves(obj, path=()):
    if isinstance(obj, dict):
        for key, branch in obj.items():
            yield from _leaves(branch, path + (key,))
    elif isinstance(obj, list) and obj:
        for key, branch in enumerate(obj):
            yield from _leaves(branch, path + (key,))
    else:
        yield path, obj


def _validate(calc, row):
    expected = calc(row["params"])
    actual = row["got"]
    if expected != actual:
        values = dict(_leaves(actual))
        first = next(
            (key for key, value in _leaves(expected) if values.get(key) != value), ()
        )
        raise ValueError(row["test_id"], first)


def _mutate(node, path):
    if path:
        out = node.copy()
        key = path[0]
        out[key] = _mutate(node[key], path[1:])
        return out
    if isinstance(node, list):
        return [0]
    if isinstance(node, str):
        return node + "_changed"
    if isinstance(node, bool):
        return not node
    return node + 1


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    if not 536 <= i <= 542:
        raise ValueError(i)
    calc = (targets, trailing, chase, reduce_pair, reconnect, maintenance, pool)[
        i - 536
    ]
    counted = changed = 0
    for row in rows:
        if "_h1a_" not in row["test_id"] or "regression" in row["test_id"]:
            continue
        _validate(calc, row)
        counted += 1
        for path, _ in _leaves(row["got"]):
            bad = _mutate(row["got"], path)
            try:
                _validate(calc, dict(row, got=bad, exp=bad))
            except ValueError as error:
                assert error.args == (row["test_id"], path), error.args
                changed += 1
            else:
                raise AssertionError(path)
    assert counted == (16, 16, 16, 24, 18, 16, 24)[i - 536]
    return dict(rows=counted, changes_detected=changed)
