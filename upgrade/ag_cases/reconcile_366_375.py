"""Independent checks on AG's reported observations. Never consult its exp fields."""

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from math import ceil
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import require

FEEDBACK = ("SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK")
PATHS = ("OLHC", "OHLC")
SIDES = (-1, 1)
BACKENDS = ("rust", "python")


def bracket(p):
    side = 1 if p["side"] == "BUY" else -1
    opening = 100 + side * p["open_shift"]
    require(
        p["open_role"] == ("limit" if p["open_shift"] == -1 else "sl"), "opening role"
    )
    # The child is already through its stop at activation in the second scenario.
    profit = p["open_shift"] == -1 and (p["path"] == "OHLC") == (side > 0)
    price = 100 + side * (5 if profit else -2)
    tp, sl = "BRACKET-001:take-profit", "BRACKET-001:stop-loss"
    fees = Fraction(opening + price, 1000)
    return dict(
        fills=[["BRACKET-001:entry", opening, 1], [tp if profit else sl, price, 1]],
        fill_bars_match_bar2=True,
        oco_canceled=[sl if profit else tp],
        terminal_pos=0,
        fees=float(fees),
        equity=float(1000 + side * (price - opening) - fees),
    )


def replacement(p):
    side = p["sign"]
    fills = [["entry", 3, 100], ["tp", 1, 100 + 10 * side]]
    left = 2
    accepted = p["replace_qty"] <= min(left, p["budget"])
    if accepted:
        fills.append(["new", left, 100])
    else:
        fills.append(["other", 1, 100])
        if p["profit"]:
            fills.append(["tp", 1, 100 + side * 12])
    # Reconstruct a signed cash account and mark the residual position.
    cash, position, turnover = 1000, 0, 0
    for name, size, price in fills:
        qty = size * (side if name == "entry" else -side)
        cash -= qty * price
        position += qty
        turnover += size * price
    fees = Fraction(turnover, 128)
    mark = 100 + side * (12 if p["profit"] else -10)
    return dict(
        fills=fills,
        terminal_pos=position,
        new_fill_qty=left if accepted else 0,
        sl_fill_qty=0,
        sl_working_qty=0,
        any_working=bool(position),
        fees=float(fees),
        equity=float(cash + position * mark - fees),
    )


def cancel(p):
    first = p["path"] == "OHLC"
    start = 100 if first else 90
    level = p["limit"]
    touch = (120 + (0 if first else 20)) * 10**9 + Fraction(
        20 * 10**9 * (level - start), p["high"] - start
    )
    effect = ceil(touch) + p["shift"]
    require(touch == Fraction(p["touch_frac"]) and effect == p["effect"], "touch clock")
    hit = int(touch <= effect)
    close = 180 * 10**9
    cash = 20000 + level * hit
    return dict(
        fills=[[1, level, 1, close, close, close + 20]] * hit,
        fill_clock_delay=20 if hit else None,
        bal_c0=[cash] + [0] * 6,
        bal_c1=[1 - hit] + [0] * 6,
        pre_receipt_quotes=[20000],
        receipt_quotes_valid=True,
        receipt_final_quote=cash,
    )


def hedge(p):
    # Reported aggregates only. Individual postings need the follow-up AG414.
    long_take = 4 if p["path"] == "OHLC" else 10
    short_cover = 5 if 110 + p["short_stop"] <= 125 else 2
    orders = {"100": 10, "101": long_take, "200": 5, "201": short_cover}
    if long_take < 10:
        orders["102"] = 10 - long_take
    return dict(
        lots_by_oid=orders,
        long_lineage_ok=True,
        short_lineage_ok=True,
        terminal_positions=[["long", 0], ["short", short_cover - 5]],
        fee_row_count=len(orders),
    )


def sweep(p):
    require(p["ladder"] == "1/3/3", "book")
    side = p["sign"]
    depth = [[100 + side, 1], [100, 3], [100 - side, 3]]
    current = 4
    realized = 0
    basis = 0
    fills = []
    for order, need in ((10, p["first"]), (11, 4), (12, 10)):
        if order == 11:
            if p["tif"] == "fok" and current < need:
                continue
            need = max(0, min(current, need))
        for level in depth:
            px, available = level
            n = min(available, need)
            if not n:
                continue
            fills.append([order, 0, order - 7, -side * n, str(px)])
            reducing = min(max(current, 0), n)
            realized += side * reducing * (px - 100)
            basis += side * (n - reducing) * (px - 100)
            level[1] -= n
            current -= n
            need -= n
    cash = 20000 + realized - len(fills)
    return dict(
        fills=fills,
        lots_consumed=7 - sum(level[1] for level in depth),
        fees=[1] * len(fills),
        pos_lots_and_realized=[current * side, realized],
        wallet=[cash, 0],
        nav=cash + basis,
    )


def grid_change(p):
    accepted = p["price"] % 5 == 0
    buys = [[10, 100, 2]] + [[11, 100, 3]] * accepted
    qty = sum(x[2] for x in buys)
    cash = 20000 - sum(px * n + 2 for _, px, n in buys)
    return dict(
        cancel_oid_at=[10, 5],
        tick_multiples=[1, 5],
        ord11_reasons=[] if accepted else ["PRICE_TICK_GRID"],
        fills=buys,
        quote_bal=[cash, 0],
        base_bal=[qty, 0],
        nav_exact=str(cash + qty * 100),
    )


def fee_tier(p):
    def rate(volume):
        return p["after"] if volume >= p["threshold"] else p["before"]

    fills = [[10, 99, 2], [10, 100, 1]]
    fees = []
    spent = 0
    for _, px, n in fills:
        fees.append(rate(spent))
        spent += px * n
    cost = 100 + rate(spent)
    cash = spent + sum(fees) + 3 * cost + p["gap"]
    free = cash - spent - sum(fees)
    working = min(3, free // cost)
    held = cost * working
    return dict(
        fills=fills,
        fee_counts=fees,
        fee_volume=[spent],
        quote_bal=[free - held, held],
        working_total=working,
        second_rejected_cash=working < 3,
        nav_exact=str(free + 300),
    )


def reset(p):
    require(p["edit"] == "shrink", "queue edit")
    first = p["first"]
    fills = [[first, 22, 26, 1, 61, 1], [first, 24, 28, 1, 61, 0]]
    ahead, resting = 2, 3
    for economic, available, qty in [(p["economic"], 28, p["volume"]), (29, 29, 3)]:
        if economic < 27:
            continue
        outside = min(qty, ahead)
        ahead -= outside
        award = min(qty - outside, resting)
        if award:
            resting -= award
            fills.append([882 - first, available, available + 4, award, 61, 0])
    wallet = {"0": [12300, 0], "7": [12300, 0]}
    positions = [[0, 10, 0], [0, -6, 0], [7, 4, 0], [7, -2, 0]]
    fees = [100] * 4
    for oid, _, _, n, px, is_taker in fills:
        idx = 0 if oid == 401 else 2
        account = str(positions[idx][0])
        pnl = (px - 100) * n * 100
        fees.append(100 if is_taker else 25)
        wallet[account][0] += pnl - fees[-1]
        positions[idx][1] -= n
        positions[idx][2] += pnl
    gross = sum(abs(q) for _, q, _ in positions)
    nav = (
        sum(x[0] for x in wallet.values())
        - 4000 * (positions[0][1] + positions[2][1])
        + 5000 * 6
        + 1000 * 2  # Short entries at 110 for owner 0 and 70 for owner 7.
    ) / 100
    return dict(
        fills=fills,
        fees=fees,
        balances=wallet,
        positions=positions,
        nav=nav,
        im=3 * gross,
        mm=3 * gross / 5,
        queue_counters_2_3=[21 - gross, 3 - ahead],
    )


def portfolio(p):
    step = Fraction(str(p["step"]))
    units = Fraction(str(p["weight"])) * 10 / Fraction(str(p["mult"]))
    steps = units // step
    state = "zero" if not steps else "full" if steps == 1 else "partial"
    require(state == p["case_class"], "sizing class")
    return dict(
        case_class=state,
        admitted_1=steps > 0,
        side_1="BUY" if steps else None,
        qty_at_admission=float(steps * step),
        admitted_2=steps > 1,
        side_2="BUY" if steps > 1 else None,
        residual_after_partial=float(max(0, steps - 1) * step),
        cancel_reasons=[] if steps > 1 else [[1 + steps, "target_satisfied"]],
        route_tag="CONTROLLER",
    )


GRIDS = {
    "AG371": (
        grid_change,
        dict(
            status=("gap", "market_halt"),
            received=(5, 12),
            price=(100, 101),
            ahead=(1, 4),
        ),
    ),
    "AG373": (
        fee_tier,
        dict(rates=((3, 1), (1, 3)), threshold=(198, 199, 298, 299), gap=(-1, 0, 1)),
    ),
    "AG374": (
        reset,
        dict(first=(401, 481), economic=(26, 27), volume=(2, 4), cut=(26, 28)),
    ),
    "AG375": (
        portfolio,
        dict(
            mult=(2, 5),
            step=(0.5, 1),
            shift_kind=("nav_up", "price_up"),
            weight=(0.4, 0.6),
        ),
    ),
    "AG366": (
        bracket,
        dict(
            runtime=BACKENDS,
            contract=("ChronologicalOHLCV1", "CloseIngressOHLCV1"),
            side=("BUY", "SELL"),
            path=PATHS,
            open_shift=(-1, -2),
        ),
    ),
    "AG367": (
        replacement,
        dict(
            version=(4, 5),
            backend=BACKENDS,
            sign=SIDES,
            replace_qty=(2, 3),
            budget=(2, 3),
            profit=(False, True),
        ),
    ),
    "AG369": (
        cancel,
        dict(
            feedback=FEEDBACK,
            path=PATHS,
            pair=((119, 107), (123, 105)),
            shift=(-1, 0, 1),
        ),
    ),
    "AG370": (
        hedge,
        dict(
            feedback=FEEDBACK,
            path=PATHS,
            short_stop=(8, 20),
            restore_ckpt=(False, True),
        ),
    ),
    "AG372": (sweep, dict(sign=SIDES, first=(3, 4, 5), tif=("ioc", "fok"), cut=(3, 5))),
}


def compare(got, expected):
    require(got.keys() == expected.keys(), "observation fields")
    for key, value in expected.items():
        require(got[key] == value, key)


def review(rows):
    require(len({r["round"] for r in rows}) == 1, "one round")
    key = rows[0]["round"]
    oracle, grid = GRIDS[key]
    missing = set(product(*grid.values()))
    count = 0
    for r in rows:
        if "got" not in r:
            continue
        p = dict(r["params"])
        if key == "AG369":
            p["pair"] = (p["high"], p["limit"])
        if key == "AG373":
            p["rates"] = (p["before"], p["after"])
        missing.remove(tuple(p[k] for k in grid))
        expected = oracle(p)
        compare(r["got"], expected)
        changed = deepcopy(r["got"])
        # These preserve terminal equity, or both cash and the total number of lots.
        if key == "AG366":
            changed["oco_canceled"][0] = changed["fills"][1][0]
        elif key == "AG367":
            changed["sl_working_qty"] = 1
        elif key == "AG369":
            changed["pre_receipt_quotes"] = [20000 + p["limit"]]
        elif key == "AG370":
            changed["short_lineage_ok"] = False
        elif key == "AG371":
            changed["cancel_oid_at"][1] += 1
        elif key == "AG373":
            changed["quote_bal"][0] += 1
            changed["quote_bal"][1] -= 1
        elif key == "AG374":
            changed["balances"]["0"][0] += 1
            changed["balances"]["7"][0] -= 1
        elif key == "AG375":
            changed["residual_after_partial"] += p["step"]
        else:
            changed["fills"][-1][0] = 11
        try:
            compare(changed, expected)
        except ValueError:
            count += 1
        else:
            raise ValueError("undetected mutation")
    require(not missing, "incomplete observation grid")
    return dict(checked=count, mutated=count, other_ids=len(rows) - count)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(path, review(json.loads(Path(path).read_bytes())))
