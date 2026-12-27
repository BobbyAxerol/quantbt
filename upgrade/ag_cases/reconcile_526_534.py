"""Reprice primary AG526–534 observations using fixture inputs and economic identities."""

from fractions import Fraction as F
from copy import deepcopy


def partial(p):
    side = p["side"]
    tp = 1 + int(p["tp2_hit"])
    left = 3 - tp
    adverse = 128 - side * 64
    targets = [128 + 4 * side * i for i in range(1, tp + 1)]
    turnover = 384 + sum(targets)
    realized = sum(side * (v - 128) for v in targets)
    mm = F(left * adverse, 8)
    capital = F(p["capital"])
    equity = capital + realized - F(turnover, 1024)
    assert equity - 64 * left - mm == F(p["offset"], 2**44)
    held = left if equity - 64 * left > mm else 0
    legs = [(side, 3, 128, 1, -1)] + [
        (-side, 1, px, j + 2, j) for j, px in enumerate(targets)
    ]
    if not held:
        legs.append((-side, left, adverse, 3 if p["same_bar"] else 4, -1))
    return dict(
        legs=legs,
        runner_lots=left,
        terminal_pos=held * side,
        pos_after_bar2=2 * side,
        runner_mm_num=adverse * left,
        total_fee_num=turnover + (left - held) * adverse,
        terminal_equity=float(equity) if held else 0,
    )


def oco(p):
    sign, cap = p["sign"], p["budget"]
    early = p["version"] == 4
    legs = [
        ("entry_" + k, 2 * sign, 100, 1, "OPEN" if early else "CLOSE") for k in "ab"
    ]
    if early and cap:
        legs.append(("rep_a" if cap == 2 else "beta_ioc", -cap * sign, 100, 2, "OPEN"))
    stop = 0 if early and cap == 2 else 2
    inside = 0 if early else min(stop, cap)
    for qty, bar, phase in [(inside, 2, "PATH"), (stop - inside, 3, "OPEN")]:
        if qty:
            legs.append(("sl_a", -sign * qty, 100 - sign * 5, bar, phase))
    fee = F(sum(abs(q) * px for _, q, px, _, _ in legs), 128)
    return dict(
        legs=legs,
        terminal_pos=sum(f[1] for f in legs),
        terminal_equity=1000 - fee - 5 * stop,
        total_fee=fee,
        working_any=False,
    )


def reversal(p):
    s = p["side"]
    pos = [0, 4, 0, -3, 0, 2]
    # Both reversals close before they open. A gap through the stop
    # executes at the opening price, never at the old extremum.
    offsets = [0, 10, 10, 2, 2]
    if p["gap_mode"] != "miss_by_1_tick":
        pos.append(0)
        offsets.append(-1 if p["gap_mode"] == "gap_through" else 2)
    legs = [
        ((b - a) * s, 100 + s * d)
        for a, b, d in zip(pos[:-1], pos[1:], offsets, strict=True)
    ]
    costs = [abs(q) * px for q, px in legs]
    fee = F(sum(costs), 256)
    nav = 1000 - fee - sum(q * px for q, px in legs) + pos[-1] * s * (100 + 3 * s)
    return dict(
        legs=legs, terminal_equity=nav, total_fee=fee, reversal_fees_num=sum(costs[1:5])
    )


def funding(p):
    mark = F(812 if p["regime"].startswith("healthy") else 802, 10)
    bill = 12 if p["regime"].endswith("recover") else -12
    gap = 200 + 10 * (mark - 100) - mark / 10
    # The first assessment issues a mandate. The second can only retire it.
    close = 4 if gap < 0 and gap + bill < 0 else 0
    lots = [10, -close] if close else [10]
    clock = max(180_000_000_020, p["pay_recv"])
    return dict(
        entitled_lots=10,
        funding_amount=bill,
        funding_received_at=clock,
        fills_lots=lots,
        fills_received_at=[clock] * len(lots),
        fills_fees=[2] * len(lots),
        wallet_available=202 + bill - 2 * len(lots) - 18 * close,
        wallet_reserved=0,
        received_lots_at=10 - close,
        received_lots_before=0,
    )


def queue(p):
    a = p["first"]
    b = 882 - a
    cash = {401: 12300, 481: 12300}
    sold = {a: 1, b: 0}
    legs = [(a, 22, 1)]
    seen = 0
    for at, qty in p["prints"]:
        # One external lot precedes this account.
        remaining = qty - int(seen == 0)
        seen += qty
        for oid in (a, b):
            cap = 3 - int(oid == a and at >= p["effect"])
            take = min(remaining, max(0, cap - sold[oid]))
            if take:
                legs.append((oid, at, take))
                sold[oid] += take
                remaining -= take
    for oid, at, q in legs:
        cash[oid] -= (100 - 61) * 100 * q + (100 if at == 22 else p["maker"])
    return dict(
        legs=legs,
        fees=[100] * 5 + [p["maker"]] * (len(legs) - 1),
        owner_cash={"0": cash[401], "7": cash[481]},
        owner_sold={"0": sold[401], "7": sold[481]},
    )


def capital(p):
    v = p["volume"]
    early = p["stage"].startswith("before")
    late = p["owner_delay"].startswith("delay")
    if early and not late:
        # A and B share one physical order. All available lots go to A.
        b, c = 0, 6 * int(p["cash"] >= 16 * 20 + 1 + 121)
    else:
        free = p["cash"] - v * 20 - 1
        first = min(1, free // 121)
        second = int(free >= 242)
        b, c = (6 * second, 6 * first) if late else (6 * first, 6 * second)
    fees = 1 + int(b > 0) + int(c > 0)
    return dict(
        sym0_lots={"A": v, "B": b, "C": 0},
        sym1_lots={"A": 0, "B": 0, "C": c},
        initial_margin=20 * (v + b + c),
        total_fees=fees,
        raw_total_lots=v + b + c,
        nav=p["cash"] - fees,
    )


def bust(p):
    ok = p["q"] >= 4 + 3
    units, px = (p["q"], 98) if ok else (10, 101)
    wallet = units - p["lots"] - p["fee"]
    reserved = (p["change"] if ok and p["change"] else 4) - p["lots"] - p["fee"]
    peer = ok and wallet - reserved >= 3 + max(p["extra"], 0)
    cash = 2000 - units * px + 105 * p["lots"]
    if peer:
        wallet -= 3 + p["extra"]
        cash += 3 * 101
    else:
        reserved += 3
    return dict(
        base_available=wallet - reserved,
        base_reserved=reserved,
        quote_available=cash,
        original_fill_count=2 + int(peer),
        correction_count=int(ok),
    )


def correction(p):
    # Nine purchased units and two sales. Opposite base fees cancel.
    return dict(
        bad_batch_correction_count=0,
        clean_correction_count=3,
        original_fill_count=3,
        wallets={
            "ccy0": [2000 - 9 * (97 + 1) + 107 - 1, 0],
            "ccy1": [9 + 2 - 2 - 5, 5],
            "ccy2": [50 + 124 - 1, 0],
        },
    )


def cancel(p):
    live = p["cancel_mode"] == "uncanceled_control"
    legs = [(12, 8, 6)]
    ioc = int(p["style"] == "ioc")
    if ioc:
        legs.append((15, 8, 1))
    # At t12, only surviving orders compete for the two lots. Any
    # residual of order 14 can use the independent t13 cleanup print.
    primary = (2 - ioc) * int(live)
    if primary:
        legs.append((12, 12, primary))
    if primary < 2:
        legs.append((14, 12, 2 - primary))
    if primary:
        legs.append((14, 13, primary))
    return dict(legs=legs, order12_filled=6 + primary, order12_working=0)


def measured(i, got):
    fields = {
        526: ("side", "qty", "price", "bar", "target_index"),
        527: ("order_id", "signed_qty", "price", "bar", "phase"),
        528: ("signed_qty", "price"),
        530: ("order_id", "economic_at", "lots"),
        534: ("order_id", "economic_at", "lots"),
    }
    if i not in fields:
        return got
    return dict(got, legs=[tuple(f[k] for k in fields[i]) for f in got["fills"]])


def review(i, rows):
    """Compare primary execution rows and corrupt one measured field at a time."""
    if not __debug__:
        raise RuntimeError("Assertions required")
    models = {
        526: partial,
        527: oco,
        528: reversal,
        529: funding,
        530: queue,
        531: capital,
        532: bust,
        533: correction,
        534: cancel,
    }
    inspected = mutations = 0
    for row in rows:
        if "_h1a_" not in row["test_id"] or (
            i == 530 and "prints" not in row["params"]
        ):
            continue
        want = models[i](row["params"])
        actual = measured(i, row["got"])

        def diff(values):
            return {k for k, x in want.items() if values[k] != x}

        missed = diff(actual)
        assert not missed, (row["test_id"], {k: (actual[k], want[k]) for k in missed})
        inspected += 1
        for field in want:
            changed = deepcopy(actual)
            value = changed[field]
            if field == "legs":
                # Corrupt the last quantity or price, keeping the other fills.
                index = {526: 1, 527: 1, 528: 1, 530: 2, 534: 2}[i]
                leg = list(value[-1])
                leg[index] += 1
                value[-1] = tuple(leg)
            elif isinstance(value, dict):
                key = next(iter(value))
                if isinstance(value[key], list):
                    value[key][0] += 1
                else:
                    value[key] += 1
            elif isinstance(value, list):
                value[0] += 1
            elif isinstance(value, bool):
                changed[field] = not value
            else:
                changed[field] += 1
            assert diff(changed) == {field}
            mutations += 1
    assert inspected
    return dict(rows=inspected, changes_detected=mutations)
