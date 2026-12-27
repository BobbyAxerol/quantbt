"""Independent boundary checks for the second submissions, AG460/462/464/465."""

import json


def replacement(p, recovery):
    sign = p["sign"]
    tp = 100 + 10 * sign
    filled = p["mode"] == "replace_fok3" and p["budget"] >= 3
    fills = [["entry", 4, 100], ["tp", 1, tp]]
    if filled:
        fills.append(["new", 3, 100 - 10 * sign])
    elif recovery:
        fills.append(["tp", 3, tp])
    qty = 4 - sum(q for _, q, _ in fills[1:])
    paid = sum(q * px for _, q, px in fills) / 128
    equity = (
        1000
        + sign * (sum(q * px for _, q, px in fills[1:]) + qty * (100 - sign * 10) - 400)
        - paid
    )
    if not recovery:
        return dict(
            fills=fills,
            pos_end=qty * sign,
            working_any=not filled,
            fees=paid,
            equity=equity,
        )
    return dict(
        prefix4_sl_canceled=True,
        prefix4_sl_working=0,
        prefix4_tp_working=0 if filled else 3,
        fills5=fills,
        pos_end=qty,
        fees=paid,
        equity=equity,
    )


def predict(n, p):
    if n == 465:
        return replacement(p, True)
    if n == 460:
        # CommandArrival reserves before Execution. The maker trade
        # print is scheduled before the IOC match at equal time.
        events = [(5, 10, 3, 1), (11, 10, 3, 2)]
        t = p["arrival"]
        available = p["tokens"] + sum(q for at, _, _, q in events if at < t)
        assert p["available_at_arrival"] == available
        if available >= 3:
            events.append((t, 11, 99, 1))
        wallet = [20000, 12, 10, p["tokens"]]
        trace = []
        for at, order, price, size in sorted(events):
            wallet[0] += price * size
            wallet[2 if order == 10 else 1] -= size
            wallet[3] += size if order == 10 else -3
            trace.append([order, price, size])
            if at <= p["cut"]:
                prefix = wallet.copy()
        return dict(
            admitted=available >= 3,
            prefix_4wallets=prefix,
            final_4wallets=wallet,
            fills=trace,
            nav=sum(a * b for a, b in zip(wallet, [1, 100, 2, 7], strict=True)),
        )
    if n == 462:
        assert p["alias"] == ("R63b" if p["rule_kind"] == "alias" else "R63")
        t = p["effect"]
        edited = t < 8 and p["amend_price"] < 101
        left = (405 if edited else p["opening"]) - 103
        reserve = (left // 103) * 103 if edited else (left if left >= 103 else 0)
        return dict(
            bal7_avail_res=[497 - reserve, reserve],
            bal8_avail_res=[497, 0],
            revision_id=1 + edited,
            terminal_remainder=left,
            cancel_reasons=[[8, 14, "DEFINITION_CHANGED_CANCEL_ALL"]],
            terminal_reasons=[[t, "ORDER_ALREADY_TERMINAL"]] if t >= 8 else [],
            fills=[[i, 100, 1] for i in (10, 14, 15)],
            fees=[3, 1, 1],
            nav=600 - 3 - 2,
        )
    assert n == 464 and p["corr_available_at"] == 10
    h = p["horizon"]
    due = {6: p["corr_receipt"], 7: p["expiry_receipt"], 9: 29}
    pending = [f"client-receipt:{(1 << 57) + i}" for i, t in due.items() if h < t]
    if p["expiry_receipt"] > h:
        pending.append("orders:no-received-monetary-exit")
    cash = 1000 + (100 + 4 * (105 - 100) - 2 * 4) * 3 - 1
    return dict(
        ledger_avail=[cash, 0, 1000 + 105 - 1, 0],
        alpha_terminal_at=None if pending else max(due.values()),
        alpha_net=None if pending else cash - 1200,
        alpha_funding=-(4 * 2 + 4 * 5 // 2),
        alpha_pending=pending,
        beta_terminal_at=33 if h >= 33 else None,
        closed_count=int(not pending) + int(h >= 33),
    )


def verify(rows, predictor, count):
    seen = set()
    for r in rows:
        if "got" not in r:
            continue
        p = r["params"]
        expected = predictor(p)
        assert expected == r["got"] and all(
            expected[k] == v for k, v in r.get("exp", {}).items()
        ), (
            p,
            expected,
            r["got"],
        )
        changed = expected.copy()
        changed.pop(next(iter(changed)))
        assert changed != predictor(p)
        seen.add(json.dumps(p, sort_keys=True))
    assert len(seen) == count
    return count


def review(number, rows):
    return verify(
        rows, lambda p: predict(number, p), {460: 24, 462: 24, 464: 48, 465: 48}[number]
    )
