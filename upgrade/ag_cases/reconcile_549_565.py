"""Independent scenario accounting for the primary AG549–565 receipts."""

import hashlib
import json
from fractions import Fraction as F

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def reopen(p):
    s, n = p["side"], p["new_qty"]
    trades = [("entry", 5, 100), ("stop", 3, 100 + 20 * s), ("stop", 2, 100 + 4 * s)]
    if n:
        trades.append(("reopen_new", n, 100 + 4 * s))
    return dict(
        fills=[dict(order_id=k, qty=q, px=float(x)) for k, q, x in trades],
        rejects=[["late", "first", 16]],
        final_pos=n * s,
        equity_final=float(1000 + 3 * 20 + 2 * 4),
    )


def disable(p):
    s = p["side"]
    # Trigger at the opening of bar 2, after V4 commands but before V5.
    latched = (p["amend_bar"], p["version"]) > (2, 4)
    key = hashlib.sha256(b'["alpha", "X", "grid", "base"]').hexdigest()[:24]
    child = "owned-v2-" + key + ("-sl" if latched else "-tp")
    legs = [(2, 100 - 5 * s), (3, 100)] if latched else [(5, 100 + 4 * s)]
    fills = [dict(order_id="base", signed_qty=5 * s, px=100)]
    fills.extend(dict(order_id=child, signed_qty=-s * q, px=x) for q, x in legs)
    turnover = sum(abs(f["signed_qty"]) * f["px"] for f in fills)
    cash = -sum(f["signed_qty"] * f["px"] for f in fills)
    return dict(
        fills=fills,
        final_pos=0,
        reject_count=int(latched),
        fees_num=turnover / 256,
        equity=1000 + cash - turnover / 256,
    )


def spot(fills, fee):
    lots = sum(q for _, _, q in fills)
    return dict(
        fills=fills,
        lots_consumed=lots,
        cash_avail=20000 - sum(q * x + fee for _, x, q in fills),
        cash_res=0,
        base_avail=lots,
        fees=[fee] * len(fills) if fee else [],
    )


def quote(p):
    # Two lots fit the nominal budget at the best level. Charge once per
    # consumed level, then commit all levels or leave the entire ladder.
    remaining = 2
    order = []
    for price, qty in p["levels"]:
        take = min(remaining, qty)
        if take:
            order.append([10, price, take])
            remaining -= take
    reserved_fee = len(order) * p["fee"] if p["unit"] == "quote_fee_inclusive" else 0
    limit = 200 + 2 * p["fee"] + p["budget_extra"]
    if remaining or sum(q * x for _, x, q in order) + reserved_fee > limit:
        order = []
    order.append([11, 101 if order else 100, 1])
    return spot(order, p["fee"])


def ladder(p):
    short = p["side"] == "short"
    price = 59 if short else 61

    def pnl(entry, lots):
        return (entry - price if short else price - entry) * lots * 100 - 100

    return dict(
        fills=[[481, 22, 1, price], [302, 24, 2, price]],
        bal_0=[15800 + pnl(110 if short else 100, 1), 0],
        bal_7=[9200 + p["bill"] * 100 + pnl(70 if short else 100, 2), 0],
    )


def maker(p):
    edits = p["edit"]
    trades = [[481, 22, 1, 61, 1]]
    if edits == "increase":
        trades.append([481, 24, 2, 62, 1])
    else:
        if p["printed"] > 1:
            trades.append([481, 24, 1, 61, 0])
        trades.append([302, 24, 1 if edits == "shrink" else 2, 62, 1])
    fees = [100 if kind else p["maker"] for *_, kind in trades]
    cash = 17000 + sum(q * (x - 100) * 100 for _, _, q, x, _ in trades) - sum(fees)
    return dict(fills=trades, fees=fees, balances={"0": [7600, 0], "7": [cash, 0]})


def mandate(p):
    q = p["depth"]
    # Compare twice the shortfall in tenths before and after executing.
    free = 300 - 2
    final = free - 2 - 34 * q
    breach = 13 * 10 - 20 * (free - 350)
    if final < 0 or 13 * (10 - q) - 20 * (final - 35 * (10 - q)) >= breach:
        q = 0
    fills = [[100, 10, 100]]
    if q:
        fills.append([300, q, 66])
    return dict(
        fills=fills,
        fees=[2] * len(fills),
        cash_avail=final if q else free,
        cash_res=0,
        lots=10 - q,
        cancel_unfilled=4,
        pre_fills=len(fills),
        saw_view=p["cut"] >= 180000000020,
    )


def shock(p):
    mark = int(p["future"])
    closed = 2 if mark == 65 else 0
    wallet = (85 - 2 * 2) + (24 - 2)
    if closed:
        wallet += closed * (83 - 100) - 2
    nav = 2 * (wallet + (11 - closed) * (mark - 100) + 6 * (110 - mark))
    loss = 2 * (5 - closed) * (mark - p["shock"])
    return dict(
        quote=wallet,
        close_count=int(bool(closed)),
        nav=float(nav),
        shock_nav=float(nav - loss),
        mm=loss / 10,
    )


def revisions(p):
    if "mode" in p:
        return dict(
            bills=[[803, 0, 6, -6], [801, 4, 10, -3]], cash=200 - 4 * 18 - 6 - 3
        )
    lots = 0 if p["after"] else 10
    payment = -100 * lots * F(p["rate"])
    assert payment.denominator == 1
    count = int(payment)
    closed = p["depth"] if count < 0 else 0
    return dict(
        lots=lots, cost=count, net_after=10 - closed, cash=200 + count - 18 * closed
    )


def reversal(p):
    # Work in signed distance from the initial 100. Allocate the fee
    # of the crossing fill pro rata between the closing and opening lots.
    changes = [0, 6, 12, 8]
    fees = [2, 1, 5, 2]
    if not p["again"]:
        idx = p["target"]
        changes[idx] += p["delta"] * (-1 if idx == 2 else 1)
        fees[idx] = -1
    a, b, c, d = changes
    gross = [2 * (c - a) + (c - b), 2 * (c - d)]
    old = fees[0] + fees[1] + F(3 * fees[2], 5)
    return dict(
        gross=gross,
        fees=[float(old), float(sum(fees) - old)],
        cash=10000 + sum(gross) - sum(fees),
    )


def funding(p):
    early = p["clock"] == "ChronologicalOHLCV1"
    headroom = F(p["edge"], 8)
    admitted = headroom >= 0
    rate = F(p["rate"], 32)
    equity = 156 + headroom
    exposure = 216 - 96 * int(early and admitted)
    paid = exposure * rate
    return dict(
        fills=[["a", 2, 100]] + ([["b", -1, 96]] if admitted else []),
        funding_final=float(paid),
        equity_final=float(equity - (paid if early else 0)),
        btc_pos=-int(admitted),
    )


def calculate(i, p):
    models = {
        549: reopen,
        550: disable,
        551: quote,
        554: ladder,
        555: maker,
        556: mandate,
        557: shock,
        560: revisions,
        563: reversal,
        564: funding,
    }
    if i in models:
        return models[i](p)
    if i == 552:
        return dict(**spot([[10, 100, 1], [12, 105, 1]], 1), has_no_liq=True)
    if i == 553:
        at = 9 if p["source"] >= 8 else 12
        return dict(
            fills=[[10, 5, 1, 3], [10, at, 1, 1]],
            cash_avail=600 - 2 * 100 - 3 - 1,
            base_avail=2,
            nav=596,
            working_final=0,
        )
    if i == 558:
        lots = 0 if p["entry_after"] else 10
        return dict(
            eligible_lots=lots,
            amount_count=-lots // 5,
            opening_matches=True,
            fixing_recv=180000000020 + 6 * int(p["delay_order"] == "bill_first"),
        )
    if i == 559:
        s = p["side"]
        return dict(
            a_at_8=5 * s,
            b_at_8=3 * s,
            a_at_9=4 * s,
            b_at_9=3 * s,
            a_final=s * (5 - p["total"]),
            b_final=0 if p["with_second"] else 3 * s,
        )
    if i == 561:
        cash = F("5.1") - 1000 * (F("0.006") + F(str(p["fee"])))
        return dict(
            equity_final=float(cash),
            deficit_meta=float(-cash),
            nonzero_deficit_bars=[3],
            liq_bar=3,
            final_pos=0,
            treatment="signed_terminal_balance",
        )
    if i == 562:
        n = p["last"]
        locked = (5 - n) * (96 if p["third"] else 91)
        spent = 89 * n + 10 * p["first"] + 1
        return dict(avail=10000 - locked - spent, held=locked, lots=n)
    if i == 565:
        return dict.fromkeys(
            ("net_pnl", "gross_pnl", "pkl_net", "eq_delta"), p["side"] * p["tick"] / 16
        )
    raise ValueError(i)


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    sizes = (16, 24, 24, 16, 18, 16, 18, 16, 8, 16, 12, 10, 16, 18, 16, 16, 48)
    cases = set()
    changes = 0
    for r in rows:
        if "_h1a_" not in r["test_id"]:
            continue
        p = r["params"]
        key = json.dumps(p, sort_keys=True)
        assert key not in cases, (i, key)
        cases.add(key)
        expected = calculate(i, p)
        if i == 549:
            validate(expected["fills"], r["fills"])
        validate(expected, r["got"])
        for path, _ in _leaves(r["got"]):
            try:
                validate(expected, _mutate(r["got"], path))
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert len(cases) == sizes[i - 549], (i, len(cases))
    return dict(rows=len(cases), changes_detected=changes)
