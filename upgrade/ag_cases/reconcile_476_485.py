"""Check AG476–485 measured fields from pinned fixture terms, ignoring AG exp."""

from itertools import groupby
from math import isclose

NO_CASH = ["INSUFFICIENT_NATIVE_CURRENCY"]


def priority(p):
    if "demand" in p:
        sign = p["sign"]
        levels = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 2
        fills = []
        for oid in (10, 11, 12):
            fok = oid == (10 if p["first_fok"] else 11)
            available = len(levels) if oid == 12 else len(levels) - 2
            qty = p["demand"] if fok else (6 if oid == 12 else 1)
            use = 0 if fok and qty > available else min(qty, available)
            for price, group in groupby(levels[:use]):
                fills.append(
                    [oid, 0, 3 + (oid == 12), -sign * len(list(group)), str(price)]
                )
            levels = levels[use:]
        assert not levels
        return dict(
            fills=fills,
            lots_consumed=6,
            available=20000 - len(fills),
            nav=20000 - len(fills),
        )
    if "sign" not in p:
        return dict(fills=[["entry", 3, 100], ["rest", 2, 110], ["rest", 1, 110]])
    sign = p["sign"]
    wick = 100 + sign * 10
    fills = [["entry", 4, 100], ["rest", 1, wick]]
    budget = p["budget3"]
    left = 3
    if p["clock"] == "V4":
        replace = p["mode"] == "replace_fok" and budget >= left
        qty = left if replace else 1
        fills.append(["change" if replace else "peer", qty, 100])
        budget -= qty
        left -= qty
    for capacity in (budget, 4):
        if left:
            qty = min(left, capacity)
            fills.append(["rest", qty, wick])
            left -= qty
    fee = sum(q * price for _, q, price in fills) / 1000
    pnl = sign * (sum(q * price for _, q, price in fills[1:]) - 400)
    return dict(fills=fills, pos_end=0, fees=fee, equity=10000 + pnl - fee)


def gap(p):
    if "long" in p:
        mark = 60 if p["long"] else 140
        qty = 20000 * 20 // (800 + mark) + p["extra"]
        assert qty == p["qty"]
        equity = 20000 - 40 * qty
        hit = 20 * equity <= qty * mark
        return dict(liquidated=hit, equity_end=0 if hit else equity, pos_end=0)
    side = p["side"]
    fills = [[100, 4, 5, 100]]
    if len(p) == 1:
        return dict(fills=fills)
    trigger = p.get("trigger", True)
    clip = p.get("clip", 2)
    if trigger:
        fills.extend(
            [[101, 9, clip, 100 + 15 * side], [101, 12, 5 - clip, 100 + 14 * side]]
        )
    out = dict(
        fills=fills,
        nav=20000 + sum(side * q * (price - 100) for _, _, q, price in fills),
    )
    if "comp_at" in p:
        out.update(comp_fills=[], closed_lots=5 if trigger else 0)
    return out


def halted(p):
    side = p["side"]
    clip = p.get("clip", 2 if "move" in p else 1)
    bill = -5 * side
    fills = [[4, 7, 5, 100]]
    if p.get("move", 17) <= 22 - 5:
        fills.extend(
            [[14, 17, clip, 100 + side * 12], [20, 23, 5 - clip, 100 - side * 7]]
        )
    nav = 20000 + bill + sum(side * q * (px - 100) for _, _, q, px in fills)
    if "pay_recv" in p:
        fees = [f[2] for f in fills]
        return dict(funding_amount=bill, fills=fills, fees=fees, nav=nav - sum(fees))
    if "move" in p:
        return dict(fills=fills, nav=nav)
    return dict(funding_amount=bill, nav=nav)


def rights(p):
    if "effect2" in p:
        t = p["effect2"]
        closed = "ORDER_NOT_WORKING"
        return dict(
            fills=[[481, 22, 1, 61], [401, 24, 1, 61], [302, 24, 1, 61]],
            reasons=[
                [481, t, "ORDER_ACTION_ALREADY_PENDING" if t == 24 else closed],
                [481, 33, closed],
                [401, 34, closed],
            ],
            balances={"0": [3800, 0], "7": [13200 - 400 - 4000, 0]},
        )
    if "held" in p:
        h = p["held"]
        if p["side"] == "long":
            return dict(
                fills=[[481, 24, h], [401, 24, 1], [302, 24, 4 - h]], w7_closed=4
            )
        fills = [[481, 24, 2], [401, 24, 1], [301, 24, 2]] if h == 2 else [[481, 24, 2]]
        return dict(fills=fills, w7_closed=2)
    if "transfer" in p:
        enough = p["transfer"] >= 27
        return dict(reasons_302=[] if enough else NO_CASH, fills_302=2 if enough else 0)
    return {"0": [3800, 4000], "7": [5200, 8000] if p["cut"] == 22 else [12800, 0]}


def maker(p):
    if "delta" in p:
        cost = 4000 + 3900 + 25 + 7700
        assert p["wallet"] == cost + p["delta"]
        return dict(reasons_302=NO_CASH if p["wallet"] < cost else [])
    fee = p["maker"]
    if "at" in p:
        accepted = p["at"] > 24 and fee <= 160
        rejected = [
            "pending SELL risk repricing requires deficit-free baselines"
            if p["at"] == 24
            else "order risk worsens pooled maintenance deficit"
        ]
        return dict(
            fill_count=1 + accepted,
            reasons_481=([] if accepted else rejected) + ["ORDER_NOT_WORKING"],
        )
    reprice = p["mode"] == "reprice_62"
    taker = int(reprice and p["effect"] == 24)
    back = p["mode"] == "shrink_then_increase"
    peer = 1 + int(reprice and not taker)
    fills = [
        [481, 22, 1, 61, 1],
        [481, 24 + back, 1, 61 + taker, taker],
        [302, 24, peer, 62, 1],
    ]
    fills.sort(key=lambda row: row[1])
    fees = [100] * 4 + [100 if f[-1] else fee for f in fills]
    cash = 17000 - sum(
        (100 - price) * qty * 100 + cost
        for (_, _, qty, price, _), cost in zip(fills, fees[4:])
    )
    return dict(
        fills=fills,
        fees=fees,
        queue_maker_lots=1 - taker,
        balances={"0": [7600, 0], "7": [cash, 0]},
    )


def minute(p):
    tick = 180000000021
    if "depth" in p:
        qty = 10 - p["depth"]
        cash = 200 - 2 - 18 * p["depth"]
        nav = 2 * (cash - 19 * qty)
        mm = 162 * qty / 100
        return dict(
            lots=qty,
            cash=cash,
            health=[nav, mm, max(0, mm - nav)],
            client_last_view=[tick, qty, cash],
        )
    if "payment_received" in p:
        report = max(tick - 1, p["payment_received"])
        at_cut = [[tick, 6, 126]] if report <= tick else [[tick, 0, 200]]
        if report == tick and p["feedback"] == "SEQUENTIAL_FEEDBACK":
            at_cut = (
                [[tick, 10, 200]] * 2 + [[tick, 10, 198]] * 3 + [[tick, 6, 126]] * 2
            )
        return dict(
            fill_received_at=[report] * 2,
            view_at_receipt_p1=at_cut,
            last_view=[max(tick, report), 6, 126],
        )
    return dict(
        payments=[
            dict(payment_id=i + 1, entitlement=i, amount=amt, revision=rev)
            for i, amt, rev in [(800, -4, 1), (802, -6, 0)]
        ]
    )


def billing(p):
    fix = p["fix"]
    if "side" in p:
        sign = p["side"]
        changes = [
            (6, "a", 2),
            (14, "a", 3),
            (14, "b", 3),
            (15, "a", -1),
            (22, "a", -2),
        ]
        allocation = [
            [
                owner,
                sign * sum(q for t, name, q in changes if owner == name and t < fix),
            ]
            for owner in ("a", "b")
        ]
        wallet = (
            20000
            - p["fee"] * sum(abs(q) for _, _, q in changes)
            + sum(q for _, q in allocation)
        )
        return dict(
            entitled_lots=allocation,
            amount_counts=allocation,
            revision=1,
            wallet_0_1=wallet,
        )
    amt = -5 + 2 * (fix > 8)
    if "cut" not in p:
        return dict(amount=amt)
    nav = 20000 + 2 * (104 - 100) + 3 * (101 - 100) + amt
    return dict(single_amt=amt, split_amt=amt, single_nav=nav, split_nav=nav)


def reserve(p):
    if not p:
        return dict(fill_economic_at=[9])
    held = {"cancel": 0, "expire": 0, "shrink": 2, "reject": 4}[p["action"]]
    if "fee" in p:
        fee = p["fee"]
        total = 8 + 4 * fee
        locked = held * (1 + fee)
        return dict(
            prefix7_base=[total - locked - 4, locked + 4],
            final_base=[0, locked],
            fills=[[12, 101, total - locked - fee]],
        )
    if "extra_lot" in p:
        free = 8 - held
        assert p["req_qty"] == free + p["extra_lot"]
        qty = free if free >= p["req_qty"] else 0
        return dict(
            fills=[[15, 99, qty]] if qty else [],
            final_base=[free - qty, held],
            nav=20800 - qty,
        )
    locked = 2 * (held - 1)
    return dict(fills=[[10, 102, 1], [12, 101, 12 - 2 - locked - 1]], base=[0, locked])


def tier(p):
    if "arm" not in p:
        return dict(
            fills=[
                [oid, 100, 1] for oid in [11, 10, 12] + [10] * (p.get("second", 1) - 1)
            ]
        )
    ok = p["arm"] == "pass_fok"
    qty = p["budget"] // 100 if ok else (p["budget"] - 3) // 100
    peer = "pulse" not in p
    fills = ([[11, 101, 1]] if ok else []) + [
        [12 if peer and ok and p["budget"] >= 201 else 10, 100, 1 if peer else qty]
    ]
    volume = sum(px * q for _, px, q in fills)
    result = dict(fills=fills, fee_vol=[volume])
    if not peer:
        fees = [3, 1] if ok else [3]
        cash = 1000 - volume - sum(fees)
        result.update(
            fees=fees, bal0=[cash, 0], nav=cash + 100 * sum(q for _, _, q in fills)
        )
    return result


def expiry(p):
    if "final_at" not in p:
        return dict(pending=["orders:no-received-monetary-exit"], closed_count=1)
    mode = p.get("delay_mode")
    times = [
        max(29, 31 if mode == "alpha_pay_31" else 23),
        max(33, 34 if mode == "beta_pay_34" else 23),
    ]
    terminal = [t if t <= p["final_at"] else None for t in times]
    out = dict(terminal_at_ns=terminal)
    if mode:
        count = sum(t is not None for t in terminal)
        # Frozen owner economics from test_physical_action_hedged_expiry.
        out.update(
            reporting_net_count=[
                v if t else None for t, v in zip(terminal, [135, -106])
            ],
            closed_count=count,
            allocated_fee=count,
            allocated_funding_cost=18 if terminal[0] else 0,
        )
    return out


def compare(got, expected):
    if isinstance(expected, dict):
        assert isinstance(got, dict) and got.keys() == expected.keys()
        for k, v in expected.items():
            compare(got[k], v)
    elif isinstance(expected, list):
        assert isinstance(got, list) and len(expected) == len(got)
        for a, b in zip(got, expected):
            compare(a, b)
    elif type(expected) in (int, float):
        assert type(got) in (int, float) and isclose(
            got, expected, abs_tol=1e-10, rel_tol=0
        )
    else:
        assert got == expected and type(got) is type(expected)


def review(number, rows):
    assert 476 <= number <= 485
    check = (
        priority,
        gap,
        halted,
        rights,
        maker,
        minute,
        billing,
        reserve,
        tier,
        expiry,
    )[number - 476]
    assert (
        len({r["test_id"] for r in rows})
        == len(rows)
        == (64, 60, 34, 27, 23, 23, 30, 26, 37, 18)[number - 476]
    )
    checked = 0
    for r in rows:
        assert r["round"] == f"AG{number}"
        if "got" in r:
            expected = check(r.get("params", {}))
            try:
                compare(r["got"], expected)
            except AssertionError as err:
                raise AssertionError((r["test_id"], r["got"], expected)) from err
            checked += 1
        elif "got_error" in r:
            assert r["tag"] == "GUARD"
            key = r["test_id"].split("_h3")[-1][0]
            error = {
                "a": "ContractError:BAR1M_RISK_CAUSAL_ORDER",
                "b": "ContractError:BAR1M_FUNDING_CLOCK",
                "c": 'ValueError: InvalidInput("MODELED_BAR_FUNDING_SOURCE")',
                "_": "OutcomeInvalid: V6 requires recorded order exits or a dedicated linear expiry without order ingress",
            }
            assert r["got_error"] == error[key]
        else:
            assert r["tag"] == "GUARD" and r["expected"] == "mutation_detected"
    return checked
