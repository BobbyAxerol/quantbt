"""Independent ledger equations for the sealed a535935 AG421–430 inputs."""

from copy import deepcopy
from decimal import Decimal
import json


def _plain(amount):
    return format(amount.normalize(), "f")


def grid(p):
    accepted = p["min_notional"] <= 3 * 100
    base = 2 + 3 * accepted
    cash = 20000 - 2 * 99 - 2 - accepted * (300 + 2)
    return dict(
        cancel_oid_at=[10, 5],
        o11_reasons=[] if accepted else ["NOTIONAL_MINIMUM"],
        def_ids=[1, 2],
        def_ticks=[1, 5],
        fills=[[10, 99, 2]] + [[11, 100, 3]] * accepted,
        fees=[2] * (1 + accepted),
        cash_bal=[cash, 0],
        base_bal=[base, 0],
        nav_exact=str(cash + 100 * base),
    )


def tier(p):
    later = p["available"] > 6
    maker = 1 if later else -1
    funds = p["cash"] - 203
    hold = 2 * (101 if later else 104)
    remaining = funds - 100 - maker
    free = remaining - hold
    if free - 104 != p["gap"]:
        raise ValueError("incorrect funding fixture")
    admit = free >= 104
    if p["cut"] == 4:
        pre = [funds - 303, 303]
    else:
        reserved = hold + admit * 104
        pre = [remaining - reserved, reserved]
    denied = remaining - admit * 104 < 204
    qty = 1 if denied else 2
    winner = 11 if denied else 10
    final_hold = 104 if admit and not denied else 0
    total = remaining - 100 * qty - 4
    volume = 300 + 100 * qty
    return dict(
        pre_cash=pre,
        fills=[[10, 100, 2], [10, 100, 1], [winner, 100, qty]],
        fees=[3, maker, 4],
        volume=[volume],
        o10_rejected_t8=denied,
        o11_rejected=not admit,
        term_cash=[total - final_hold, final_hold],
        nav_exact=str(total + volume),
    )


def queue(p):
    first = p["first"]
    ahead, own = 2, 3
    rows = [[first, 22, 1], [first, 24, 1]]
    for at, volume in [(28, p["vol28"]), (29, 0 if p["dup_tid"] else 4), (30, 1)]:
        used = min(ahead, volume)
        ahead -= used
        qty = min(own, volume - used)
        if qty:
            rows.append([882 - first, at, qty])
            own -= qty
    amounts = {401: 12300, 481: 12300}
    fees = [100] * 4
    for oid, at, qty in rows:
        fees.append(100 if at == 22 else 25)
        amounts[oid] -= qty * 3900 + fees[-1]
    sold = 5 - own
    return dict(
        fills=rows,
        fees=fees,
        pool_nav=_plain(Decimal(600 + 100 * sold - sum(fees[4:])) / 100),
        pool_mm=_plain(Decimal(22 - sold) * Decimal("0.6")),
        owner_bal=[[n, 0] for n in amounts.values()],
    )


def portfolio(p):
    # Entry and exit fees on A are 190 and 209 mills. B remains marked at 100.
    b = int(p.get("cap_b", 1))
    tp_first = p.get("high4_a", 104.75) >= 104.5
    rows = [["A", 1, 95]]
    if b:
        rows.append(["B", 1, 95])
    rows.insert(1 if tp_first else len(rows), ["A", -1, 104.5])
    nav = Decimal(1000000 + 19000 - 399 + b * 4905) / 1000
    if "ingress" in p:
        earlier = p["supersede_a"]
        fields = dict(
            a_fill_cancel_work=[1, 1, 0],
            b_fill_cancel_work=[1, 0, 0],
            a_cancel_ts=f"2026-01-01 00:0{3 if earlier else 4}:00+00:00",
            a_cancel_phase=p["ingress"] if earlier else "PATH",
        )
    else:
        fields = dict(final_pos=[0, b])
    return dict(backend=p["backend"], fills=rows, nav_exact=f"{nav:.6f}", **fields)


def empty(p):
    qty = p["vol4"]
    cash = 20000 - 950 + 212
    final = cash + 91 * qty
    return dict(
        fills=[
            [100, 95, 10, 180000000000],
            [101, 106, -2, 180000000000],
            [102, 91, -qty, 360000000000],
        ],
        empty_bar_fills=0,
        cash_pre_c6=cash,
        cash_post_c6=final,
        terminal_cash=final,
        terminal_inv=8 - qty,
        nav_exact=str(final + 100 * (8 - qty)),
    )


def amendment(p):
    admitted = p["cash"] - 950 - 90 + 424 * p["after_profit"] >= 4
    rev = 1 + admitted
    px = 90 + 4 * admitted
    return dict(
        report_kind=9 if admitted else 2,
        reason=None if admitted else "INSUFFICIENT_NATIVE_CURRENCY",
        revision_id=rev,
        ext_px_rev=[px, rev],
        quote_bal=[p["cash"] + 20 - px, 0],
        base_bal=[1, 0],
        restore_ok=True,
    )


def age(p):
    side = p["side"]
    early = p["at"] + p["age"] >= 9
    bill = int(-500 * side * Decimal(p["rate"]))
    rows = [[4, 7, 5, 100]] + [[9, 12, 2, 100 + 21 * side]] * early
    rows.extend([[14, 17, 2, 100 + 12 * side], [20, 23, 3 - 2 * early, 100 - 7 * side]])
    pnl = sum((px - 100) * side * qty for _, _, qty, px in rows)
    return dict(
        fills=rows,
        entitlement_lots=[5 * side],
        funding_amount=[bill],
        fees=[1] * len(rows),
        has_reduce_cmd=True,
        nav_exact=str(20000 + bill + pnl - len(rows)),
    )


def recovery(p):
    reduce = int(p["future_mark"]) == 65
    qty = 4 * reduce
    return dict(
        cash_res_lots_real=[296 - 34 * qty - 2 * reduce, 0, 10 - qty, -34 * qty],
        fees=[2] * (1 + reduce),
        fill_count=1 + reduce,
    )


def pooled(p):
    bill = int(-10 * 90 * Decimal(p["rate"]))
    # NAV is six quote units before payment. MM is twenty prior to any reduction.
    reduce = 6 + bill < 20
    return dict(
        ent_lots_req_paid=[10, 97, True],
        pay_amount=bill,
        posting_clocks=[300000000000] * 2,
        fees=[2] * (2 + reduce),
        has_reduction=reduce,
        restore_ok=True,
        booking_clock="SEALED_CLOSE",
    )


def review(number, rows):
    oracle, count, key = {
        421: (grid, 12, "cash_bal"),
        422: (tier, 24, "fees"),
        423: (queue, 16, "owner_bal"),
        424: (portfolio, 8, "a_cancel_phase"),
        425: (portfolio, 16, "fills"),
        426: (empty, 16, "cash_post_c6"),
        427: (amendment, 12, "revision_id"),
        428: (age, 16, "funding_amount"),
        429: (recovery, 8, "cash_res_lots_real"),
        430: (pooled, 8, "pay_amount"),
    }[number]
    seen = set()
    rejected = set()
    for row in rows:
        p = row.get("params", {})
        if number == 429 and p.get("age_delta") == -1:
            if (
                row.get("expected") != "ContractError:BAR1M_RISK_QUOTE_CLOCK"
                or row.get("tag") != "GUARD"
            ):
                raise ValueError("unexpected stale quote result")
            rejected.add((p["feedback"], p["future_mark"]))
        if "got" not in row:
            continue
        expected = oracle(p)
        if expected != row["got"] or expected != row["exp"]:
            raise ValueError((row["test_id"], expected, row["got"]))
        seen.add(json.dumps(p, sort_keys=True))
        altered = deepcopy(row["got"])
        if isinstance(altered[key], list):
            altered[key].pop()
        elif isinstance(altered[key], str):
            altered[key] = "LATE"
        else:
            altered[key] += 1
        if altered == expected:
            raise ValueError("changed field accepted")
    if len(seen) != count or (number == 429 and len(rejected) != 4):
        raise ValueError((number, len(seen), count))
    return count
