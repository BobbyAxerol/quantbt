"""Price the submitted synthetic grids from inputs. Check only fields present in each packet."""

from copy import deepcopy
from decimal import Decimal
import json

from reconcile_410_413_415 import review as check_clocks


def exact(amount):
    return format(Decimal(amount).normalize(), "f")


def cross(p):
    right = 110 if p["mode"] == "basis" else 100
    # Gross maintenance 1%, common FX 2. A four-lot sale realizes -20.
    reduce = 206 - 100 - 10 * (right - 100) < (90 + right) / 10
    left = 10 - 4 * reduce
    available = 200 - 4 - 22 * reduce
    nav = 2 * (available + 10 - 10 * left - 10 * (right - 100))
    gross = 2 * (90 * left + 10 * right)
    return dict(
        has_reduction=reduce,
        fill_count=2 + reduce,
        balances=[[0, available, 0], [1, 10, 0]],
        positions=[[0, 0, left, -20 * reduce], [0, 1, -10, 0]],
        pool_nav=str(nav),
        pool_mm=exact(Decimal(gross) / 100),
    )


def manual(p):
    q = int(p["edit"] == "amend")
    px = 60 + (1 if p["side"] == "long" else -1) * p["improvement"]
    fills = [[401, q, px]] if q else []
    nav = 10 + q * (p["improvement"] - 1)
    if nav * 100 < 60 * (22 - q) and p["depth"] > q:
        forced = min(2, p["depth"] - q)
        fills.append([301, forced, px])
        nav += forced * p["improvement"] - 1
    return dict(
        order_401_state=[q, 0, "Terminal"],
        auction_rows=fills,
        posting_owners_nonempty=True,
        fee_count_len=4 + len(fills),
        nav_exact=str(nav),
    )


def claims(p):
    return dict(
        mid_claims={"2002": [0, -2 if p["mixed"] else -5, 1], "2003": [-10, -5, 1]},
        final_claims_eq_ref=True,
        balances_eq_ref=True,
        metrics_eq_ref=True,
    )


def receipt(p):
    side = [10, -6 if p["horizon"] >= 10 + p["feedback"] else 0, 0]
    return dict(
        before_last_sides=side,
        before_last_net=sum(side),
        posted_at_cut=[10, -6],
        warm_last_sides=[10, -6, 0],
        warm_last_net=4,
        cold_eq_warm=True,
    )


def _first_touch(side, path, opening, low, high, buy_limit, take, stop):
    """Walk a unit tick at a time in side-relative coordinates, ignoring pre-fill touches."""
    edges = (high, low) if (path == "OHLC") == (side == 1) else (low, high)
    start = opening
    fill = None
    for end in edges:
        step = 1 if start < end else -1
        for offset in range(start, end + step, step):
            if fill is None and offset <= buy_limit:
                fill = 100 + side * offset
            if fill is not None and (offset >= take or offset <= stop):
                return fill, 100 + side * offset, offset >= take
        start = end
    raise ValueError("fixture did not exit")


def bracket(p):
    side = 1 if p["side"] == "BUY" else -1
    entry, exit_px, win = _first_touch(
        side, p["path"], p["open_level"] - 100, -4, 7, -1, 5, -2
    )
    tp, sl = "BRACKET-001:take-profit", "BRACKET-001:stop-loss"
    fee = Decimal(entry + exit_px) / 1000
    nav = 1000 + side * (exit_px - entry) - fee
    return dict(
        fills=[["BRACKET-001:entry", entry, 1], [tp if win else sl, exit_px, 1]],
        oco_canceled=[sl if win else tp],
        terminal_pos=0,
        fees_exact=f"{fee:.9f}",
        equity_exact=f"{nav:.9f}",
    )


def replacement(p):
    s = p["sign"]
    full = p["do_replace"] and p["budget"] >= 2
    trades = [
        ["entry", 3, 100],
        ["tp", 1, 100 + s * 10],
        ["new" if full else "other", 1 + full, 100],
    ]
    fee = Decimal(sum(q * px for _, q, px in trades)) / 128
    return dict(
        fills=trades,
        sl_working=0,
        sl_fill=0,
        tp_working=0 if full else 2,
        terminal_pos=0 if full else s,
        fees_exact=exact(fee),
        equity_exact=exact(1010 - 10 * (not full) - fee),
    )


def stops(p):
    # The submitted projection discards price and ordering. These are separate retest gates.
    target = p["path"] == "OHLC"
    close = 5 if 110 + p["short_stop"] <= 125 else 2
    lots = (
        [[100, 10], [101, 4 if target else 10]]
        + [[102, 6]] * target
        + [[200, 5], [201, close]]
    )
    return dict(
        fill_oid_lots=lots,
        fill_count=len(lots),
        long_lineage_ok=True,
        short_lineage_ok=True,
        terminal_positions=[["long", 0], ["short", close - 5]],
        fee_counts=[2] * len(lots),
        cash_reconciles_postings=True,
        restore_ok=True,
    )


def linked(p):
    s = p["side"]
    first = 100 + 5 * s
    second, end, tp = _first_touch(s, p["path"], p["open3_off"], -3, 13, 5, 12, -1)
    cash = 1000 + s * (2 * end - first - second) - (first + second + 2 * end) / 256
    return dict(
        fills=[
            ["break", s, first],
            ["break", s, second],
            ["tp" if tp else "sl", -2 * s, end],
        ],
        final_pos=0,
        equity=cash,
    )


def gap(p):
    if "reverse" in p:
        n = 2 if p["reverse"] else 3
        return dict(
            fills=[["small" if n == 2 else "big", n, 112]], equity=1000 - n * 112 / 256
        )
    q = min(2, p["cap_after"])
    px = 100 + 4 * p["side"]
    fee = (200 + q * px) / 128
    return dict(
        fills=[["entry", 2, 100]] + ([["peer", q, px]] if q else []),
        stop_working=0,
        peer_working=2 - q,
        final_pos=p["side"] * (2 - q),
        fees=fee,
        equity=1000 + 4 * q - fee,
    )


def minute(p):
    extra = int(p["high4"] >= 92)
    last = max(91, p["open5"])
    m = 60_000_000_000
    fills = (
        [[100, 95, 10, 3 * m], [101, 106, -2, 3 * m], [102, 91, -6, 4 * m]]
        + [[103, 92, -1, 4 * m]] * extra
        + [[103, last, -1, 5 * m]]
    )
    before = 20000 - 950 + 212
    at4 = before + 546 + 92 * extra
    at5 = at4 + last
    return dict(
        fills=fills,
        c4_seq=[[102, 1], [102, 3], [101, 7], [103, 1]] + [[103, 3]] * extra,
        cash_pre_c4=before,
        cash_post_c4=at4,
        cash_pre_c5=at4,
        cash_post_c5=at5,
        inv_reserved=1 - extra,
        nav_exact=str(at5 + 100 * (1 - extra)),
        restore_ok=True,
    )


def trailing(p):
    s, n = p["side"], p["clip"]
    early = p["ext_t"] == 5
    fills = [[4, n, 100], [5, 5 - n, 100 + 2 * s]]
    fills += (
        [[9, 5, 100 + 10 * s]]
        if early
        else [[11, 5 - n, 100 + 8 * s], [13, n, 100 + 19 * s]]
    )
    pnl = sum(q * (px - 100) * s * (-1 if at <= 5 else 1) for at, q, px in fills)
    return dict(
        fills=fills,
        exit_requested_at=[6 if early else 10],
        has_entry_and_exit=True,
        fees=[1] * len(fills),
        nav_exact=str(20000 + pnl - len(fills)),
    )


def halt(p):
    s = p["side"]
    trades = [[4, 7, 5, 100]]
    cash = 20000 - 5 * s
    if "mark" in p:
        return dict(
            fills=trades,
            funding_lots=5 * s,
            funding_amount=-5 * s,
            realized=0,
            terminal_lots=5 * s,
            nav_exact=exact(cash + 5 * s * (p["mark"] - 100)),
        )
    trades.extend([[14, 17, 1, 100 + 12 * s], [20, 23, 4, 100 - 7 * s]])
    return dict(fills=trades, funding_amount=-5 * s, nav_exact=str(cash + 12 - 28))


def review(number, rows):
    if number in (410, 413, 415):
        return check_clocks(number, rows)
    oracle, count, key = {
        406: (cross, 8, "pool_nav"),
        407: (manual, 16, "auction_rows"),
        408: (claims, 4, "mid_claims"),
        409: (receipt, 4, "before_last_sides"),
        411: (bracket, 48, "oco_canceled"),
        412: (replacement, 32, "tp_working"),
        414: (stops, 12, "fee_counts"),
        416: (linked, 48, "equity"),
        417: (gap, 56, "fills"),
        418: (minute, 16, "cash_post_c4"),
        419: (trailing, 8, "exit_requested_at"),
        420: (halt, 18, "funding_amount"),
    }[number]
    seen = set()
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        expected = oracle(p)
        if expected != row["got"] or expected != row["exp"]:
            raise ValueError((row["test_id"], expected, row["got"]))
        token = json.dumps(p, sort_keys=True)
        if token in seen:
            raise ValueError("repeated input")
        seen.add(token)
        altered = deepcopy(row["got"])
        val = altered[key]
        if isinstance(val, list):
            val.pop()
        elif isinstance(val, dict):
            del val["2003"]
        else:
            altered[key] = str(int(val) + 1) if isinstance(val, str) else val + 1
        if altered == expected:
            raise ValueError("mutation survived")
    if len(seen) != count:
        raise ValueError((number, len(seen), count))
    return count
