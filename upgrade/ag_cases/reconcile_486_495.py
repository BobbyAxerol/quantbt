"""Reprice the rolling receipts from fixture inputs, never from embedded exp."""

from decimal import Decimal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile_476_485 import compare


def shared_print(p):
    first = p["first"]
    peer = 882 - first
    incoming = p.get("inc_effect")
    if "horizon" in p:
        held = 3925 if p["horizon"] == 24 else 8000
        key = "0" if first == 401 else "7"
        cash = {key: [8300 - held, held], str(7 - int(key)): [4300, 8000]}
        return dict(
            balances=cash,
            balances_future_mutated=cash,
            mutation_diff=f"root.{key}[1]: {held + 1} != {held}",
        )
    guard = "inc_total" in p
    reasons = []
    fills = [[first, 22, 26, 1, 61, 1]]
    if incoming is None:
        passive = [(first, 25, 1), (first, 26, 1), (peer, 26, 2)]
    else:
        # The first print may spend all of its quantity on external queue ahead.
        hit = 26 if p.get("ahead", 1) == 1 else 29
        changed = not guard and 24 <= incoming - 2 and incoming <= hit
        if changed:
            passive = [(peer, hit, 2)]
            if hit == 26:
                passive.append((first, 29, 2))
        else:
            passive = [(first, hit, 1), (peer, hit, 2)]
            code = (
                "INSUFFICIENT_NATIVE_CURRENCY"
                if guard
                else "ORDER_ACTION_ALREADY_PENDING"
                if incoming - 2 < 24
                else "ORDER_ALREADY_TERMINAL"
            )
            reasons.append([first, incoming, 2, code])
        if not guard:
            for order, time in ((481, 33), (401, 34)):
                if not (changed and hit == 29 and order == first):
                    reasons.append([order, time, 2, "ORDER_NOT_WORKING"])
    fills.extend([oid, t, t + 4, n, 61, 0] for oid, t, n in passive)
    balances = {}
    positions = []
    for owner, oid, long, short in ((0, 401, 10, -6), (7, 481, 4, -2)):
        used = [f for f in fills if f[0] == oid]
        n = sum(f[3] for f in used)
        realized = -3900 * n
        balances[str(owner)] = [
            12300 + realized - sum(100 if f[-1] else 25 for f in used),
            0,
        ]
        positions.extend([[owner, long - n, realized], [owner, short, 0]])
    out = dict(fills=fills, balances=balances)
    if incoming is not None:
        out["reasons"] = reasons
    if not guard:
        granted = sum(q for _, _, q in passive)
        mm = 60 * (22 - 1 - granted) / 100
        nav = (600 + 100 * granted - 25 * len(passive)) / 100
        out.update(
            fees=[100] * 5 + [25] * len(passive),
            positions=positions,
            nav=nav,
            mm=mm,
            shortfall=max(0, mm - nav),
            queue_granted=granted,
        )
    return out


def ladder(p):
    long = p["side"] == "long"
    if "sizes" in p:
        return dict(
            order_401_state=[0, 0, "Terminal"],
            matched_reasons=[
                "INSUFFICIENT_NATIVE_CURRENCY"
                if long
                else "pending reduce-only completion requires path-dependent sizing"
            ],
        )
    if "horizon" in p:
        t = p["horizon"]
        hold = 4000 * (t < 24) + 4000 - 100 * (t >= 23)
        funds = {
            "0": [11800 - 3900 * (t >= 24) - hold, hold],
            "7": [9200 - 400 * (t >= 25), 0],
        }
        return dict(
            balances=funds,
            balances_lvl2_1=funds,
            mutation_diff=f"root.0[1]: {hold + 1} != {hold}",
        )
    bill = p["bill"]
    trades = [(481, 22, 1, 1)]
    if p["edit"] == "decrease":
        trades.extend([(401, 24, 1, 1), (302, 24, 2, 1)])
    elif p["edit"] == "reprice":
        trades.append((401, 24, 1, 2))
    else:
        trades.extend([(481, 24, 1, 2), (401, 26, 1, 1)])
    sign = -1 if long else 1
    fills = [
        [oid, t, t + 4, sign, q, 60 - sign * improvement]
        for oid, t, q, improvement in trades
    ]
    pos = []
    cash = {}
    for owner, start, lg, sh, entry_short in (
        (0, 15800, 10, -6, 110),
        (7, 9200 + 100 * bill, 4, -2, 70),
    ):
        legs = [f for f in fills if (f[0] == 302) == bool(owner)]
        qty = sum(f[4] for f in legs)
        realized = 100 * sum(
            f[4] * ((100 if long else entry_short) - f[5]) * sign for f in legs
        )
        cash[str(owner)] = [start + realized - 100 * len(legs), 0]
        pos.extend(
            [
                [owner, "long", lg - qty * long, realized if long else 0],
                [owner, "short", sh + qty * (not long), 0 if long else realized],
            ]
        )
    gross = 60 * sum(abs(x[2]) for x in pos)
    nav = 10 + bill + sum(q * better - 1 for _, _, q, better in trades)
    return dict(
        fills=fills,
        balances=cash,
        positions=pos,
        fees=[100] * (4 + len(trades)),
        entitlements=[[811, -bill, 97, True]],
        payments=[[812, 811, 100 * bill, 0]],
        nav=nav,
        gross=gross,
        mm=gross / 100,
        shortfall=max(0, gross / 100 - nav),
    )


def queue(p):
    if "guard" in p:
        return dict(
            error_type="ValueError",
            error_msg="amend/cancel must belong to the scheduled parent owner"
            if p["guard"] == "cross_owner_amend"
            else "saved ownership identity differs from the shared order plan",
        )
    if "fee_rate" in p:
        q = min(300, p["last_depth"])
        debit = p["fee_rate"] == "0.01"
        fee = (350 + q) * (1 if debit else -1)
        held = 300 - q if debit else 0
        return dict(
            fills=[[15, 20, "b", 300], [15, 10, "a", 50], [25, 10, "a", q]],
            wallets={"0:1": [20000 - fee - held, held]},
            mutation_diff="root[0][3]: 301 != 300",
        )
    s = p["side"]
    if "seed" in p:
        assert p["seed"] == 100
        return dict(
            fills=[
                [t, oid, o, s * q]
                for t, oid, o, q in [
                    (8, 28, "c", 3),
                    (15, 68, "b", 1),
                    (20, 68, "b", 1),
                    (22, 60, "d", 3),
                    (25, 60, "d", 2),
                    (35, 32, "a", 9),
                ]
            ]
        )
    first, second = ("a", "b") if p["ack_order"] == "a_first" else ("b", "a")
    qty = {"a": 500, "b": 400}
    mode = p["mode_amend"]
    order = [(10, first), (20, second)]
    acks = [[i, o, 5] for i, o in order]
    depth = qty[second] + 50
    if mode == "valid_exact":
        qty[first] += 100
        order.reverse()
    fills = []
    for t, budget in [(15, depth), (25, 700)]:
        for oid, owner in order:
            n = min(budget, qty[owner])
            if n:
                fills.append([t, oid, owner, s * n])
                budget -= n
                qty[owner] -= n
    return dict(
        acks=acks,
        amend_kinds={
            "keep": [],
            "valid_exact": ["Amended"],
            "rejected_plus1": ["Rejected"],
        }[mode],
        fills=fills,
        wallets={"0:1": [20000, 0]},
    )


def owned(p):
    s = p.get("side", 1)
    basis = 100 - 4 * s
    refill = p.get("refill", "leg" in p and "partial" not in p)
    late = 100 - 30 * s
    stop = late if p.get("guard") == "cross_owner_amend" else basis * (1 - s / 16)
    fills = [
        ["a", 2 * s, 100],
        ["b", 2 * s, 100],
        ["a", 2 * s, 100 - 8 * s],
        ["a", -s, basis * (1 + s / 4)],
    ]
    if refill:
        fills.append(["a", 2 * s, basis])
    fills.extend([["a", -(3 + 2 * refill) * s, stop], ["b", -2 * s, late]])
    if "guard" in p:
        # Historical packet omitted the lifecycle page. Empty is not a rejection witness.
        return dict(fills=fills, reject_rows=[])
    if "leg" in p and "partial" not in p:
        return dict(
            fills_add_then_amend=fills,
            fills_amend_then_add=fills,
            mutation_diff=f"root[5][1]: {-4.0 * s} != {-5.0 * s}",
        )
    fee = sum(abs(q) * px for _, q, px in fills) / 256
    out = dict(fills=fills, fees=fee)
    if "refill" in p:
        out.update(
            positions=[
                s * q for q in [0, 4, 6, 5, 5 + 2 * refill, 5 + 2 * refill, 2, 0]
            ],
            equity=1000 - sum(q * px for _, q, px in fills) - fee,
        )
    return out


def reversal(p):
    if "guard" in p:
        return dict(
            error_type="ValueError",
            error_msg="maintenance_ratio must be >= 0"
            if p["guard"] == "negative_maintenance_ratio"
            else "native intrabar entry_side must be -1/0/1 and entry_size must be finite non-negative",
        )
    s = p["side"]
    entry = 100 + s * (10 if "anchor" in p else 14)
    fills = [[4 * s, 100], [-4 * s, entry], [-2 * s, entry]]
    if "anchor" in p:
        return dict(fills=fills + [[2 * s, entry]])
    hit = p["probe"] >= 108
    offset = (p["probe"] - 100 if p.get("gap_bar4") else 8) if hit else 12
    px = 100 + offset * s
    fills.append([2 * s, px])
    out = dict(
        fills=fills, positions=[0, 4 * s, 4 * s, -2 * s, 0 if hit else -2 * s, 0]
    )
    if "gap_bar4" in p:
        out.update(mutation_diff=f"root[3][1]: {float(px + s)} != {float(px)}")
    else:
        fee = sum(abs(q) * price for q, price in fills) / 256
        out.update(fees=fee, equity=1000 - sum(q * price for q, price in fills) - fee)
    return out


def liquidation(p):
    if "guard" in p:
        return dict(
            error_type="ValueError",
            error_msg="maintenance_ratio must be >= 0"
            if p["guard"] == "negative_maintenance_ratio"
            else "finite additional liquidation fee rate in [0,1) required",
        )
    sign = p.get("side", 1)
    price = 100 - 20 * sign
    rate = 1 / 256 + p.get("fee_delta", 0)
    initial = 200 + price + 1000 / 256 + p.get("gap", 0)
    forced = initial - 200 - 1000 * rate <= price
    owners = ["z", "a"]
    if p.get("swap"):
        owners.reverse()
    remaining = {"a": 6, "z": 4}
    fills = [[sign * remaining[k], 100] for k in owners]
    priority = owners.copy() if forced else owners[::-1]
    for px, capacity in ((price, p["depth"]), (100 + 5 * sign, 10)):
        for name in priority:
            q = min(remaining[name], capacity)
            if q:
                owners.append(name)
                fills.append([-sign * q, px])
                remaining[name] -= q
                capacity -= q
    assert not any(remaining.values())
    if "future_bar4" in p:
        return dict(
            fills=fills,
            owners=owners,
            mutation_diff=f"root[{len(owners) - 1}]: 'other' != '{owners[-1]}'",
        )
    out = dict(fills=fills, owners=owners, liquidated=forced)
    if "fee_delta" in p:
        fees = sum(
            abs(q) * px * (rate + (forced and i >= 2) / 128)
            for i, (q, px) in enumerate(fills)
        )
        out.update(fees=fees, equity=initial - sum(q * px for q, px in fills) - fees)
    return out


def pool(p):
    if "kind" in p:
        if p["kind"] == "payment_at_arrival":
            return dict(
                error_type="ValueError",
                error_msg="BAR1M_POOL_FUNDING_CLOCK: the first fixing and payment must follow detection and precede arrival",
            )
        reason = (
            "funding entitlement must precede the payment"
            if p["kind"] == "fixing_after_payment"
            else "bind at most one pair per declared position inside each execution minute"
        )
        return dict(
            error_type="ContractError",
            error_msg=f"BAR1M_FUNDING_CLOCK: funding: {reason}; Correct the declared inputs or request a supported contract",
        )
    reference = 100 if "cutoff" in p or "fixing_offset" in p else 90
    amount = int(-10 * reference * Decimal(p["rate"]))
    if "cutoff" in p:
        return dict(
            payments=[dict(payment_id=921, entitlement=920, amount=amount, revision=0)],
            warm_cold_equal=True,
            mutation_diff=f"root[0].amount: {amount + 1} != {amount}",
        )
    sell = 4 if 6 + amount < 20 else 0
    out = dict(amount=amount, lots=10 - sell)
    if "fixing_offset" in p:
        cash = 196 + amount - 22 * int(sell > 0)
        out.update(
            ent_lots=10,
            requested_lots=97,
            cash=cash,
            last_view=[300000000025, 10 - sell, -10, cash, 10],
            booking_clock="SEALED_CLOSE",
        )
    return out


def funding(p):
    if "guard" in p:
        return dict(
            error_type="OutcomeInvalid",
            error_msg="V6 requires scheduled reduce-only placements, owned lot amendments or cancellations, and recorded linear exit facts",
        )
    if "replay_kind" in p:
        msg = (
            "order bundle: existing carry times must be ordered and available at/after started_at"
            if p["replay_kind"] == "payment_bill"
            else 'financial stream: InvalidInput("funding input is already owned by the predecessor")'
        )
        return dict(error_type="ValueError", error_msg=msg)

    def wallet(cash):
        return {"0:0": [cash, 0, 0, 0], "1:0": [92, 0, 0, 0]}

    if "cut" in p:
        return dict(bal=wallet(106))
    if "future_revised" in p:
        return dict(bal_cut2=wallet(108), mutation_diff="root.0:0[0]: 107 != 108")
    amount = int(-100 * Decimal(p["revised"]))
    return dict(
        bal_cut1=wallet(109),
        bal_cut2=wallet(108),
        bal_final=wallet(109 + amount),
        ent_lots=1,
        payment=dict(payment_id=1002, amount=amount, rev=1),
        metrics=dict(
            closed_count=2,
            net_pnl=1 + amount,
            allocated_fee=7,
            allocated_funding_cost=-amount,
        ),
    )


def claims(p):
    if "invalid" in p:
        msg = (
            "execution after the imported native product trading boundary"
            if p["invalid"] == "missing-authority"
            else "imported product settlement overpayment"
        )
        return dict(
            error_type="ValueError",
            error_msg=f'financial stream: InvalidInput("{msg}")',
        )
    if "mixed" in p:
        return dict(claims={"2002": [0, 0, 1], "2003": [-10, 0, 1]})
    prior = {}
    mid = {}
    final = {}
    revisions = []
    for claim, amount in ((2002, 0), (2003, 10)):
        paid = (
            5
            if p.get("paid_mode", "2002_paid").startswith(f"{claim}_paid")
            or (claim == 2003 and p.get("paid_mode", "").endswith("2003_paid"))
            else 0
        )
        prior[str(claim)] = [5, 5 - paid, 0]
        remaining = amount - paid
        revisions.append([claim, 5, amount, 5 - paid, remaining])
        if p.get("restore_stage") == "between_payments_25" and claim == 2002:
            remaining = 0
        mid[str(claim)] = [amount, remaining, 1]
        final[str(claim)] = [amount, 0, 1]
    if "future_2053_recv" in p:
        return dict(prior_claims=prior, mutation_diff="root.2003[1]: 4 != 5")
    balances = {
        k: [n, 0, 0, 0]
        for k, n in (("0:0", 1371), ("0:1", 0), ("1:0", 1107), ("1:1", 0))
    }
    return dict(
        prior_claims=prior,
        mid_claims=mid,
        final_claims=final,
        revisions=revisions,
        balances=balances,
    )


def deficit(p):
    if "mode" in p:
        cash = Decimal(str(p["capital"])) - 6
        count = 1 if p["mode"] == "combined" else 2
        return dict(
            signed_cash=float(cash),
            deficit=float(max(0, -cash)),
            liq_bar=3,
            accepted_funding_count=count,
            funding_trace_count=count,
        )
    if p.get("close_kind") == "liquidation":
        bar = min(3, p["bar_2nd"])
        amount = (5.5 if bar == 3 else 0) + (0.5 if p["bar_2nd"] <= 3 else 0)
        trace = [0] * 6
        trace[bar] = amount
        return dict(
            signed_cash=5.1 - amount,
            deficit=max(0, amount - 5.1),
            funding=trace,
            mutation_diff=f"root[{bar}]: {amount + 0.1} != {amount}",
        )
    if "close_kind" in p:
        amount = (
            0.5
            if p["bar_2nd"] < 3
            or (p["bar_2nd"] == 3 and p["phase"] == "before_fills_at_close")
            else 0
        )
        return dict(signed_cash=10 - amount, total_funding=amount)
    if "version" in p:
        open_first = p["version"] == 4
        return dict(
            liquidated=open_first,
            funding_sum=6 * open_first,
            disabled_mm_ending_deficit=0.9,
        )
    guard = p["guard"]
    if guard == "dup_funding_event_id":
        return dict(accepted=1, rejected=1, reason_code=12)
    messages = {
        "out_of_order_funding": "FillReplay V2 funding rows must be strictly sorted by bar_index then sequence",
        "post_only_meta": "post_only cannot be enforced through candle order metadata. Use the typed venue adapter, order book or native account contract.",
        "mark_px_col": "chronology 'A' cannot consume mark_px. Use native account mark events.",
    }
    return dict(
        error_type="ValueError"
        if guard == "out_of_order_funding"
        else "NotImplementedError",
        error_msg=messages[guard],
    )


def review(number, rows):
    check = {
        486: shared_print,
        487: ladder,
        488: queue,
        489: owned,
        490: reversal,
        491: liquidation,
        492: pool,
        493: funding,
        494: claims,
        495: deficit,
    }[number]
    assert (
        len({r["test_id"] for r in rows})
        == len(rows)
        == (28, 24, 32, 32, 50, 56, 22, 17, 22, 44)[number - 486]
    )
    for r in rows:
        assert r["round"] == f"AG{number}"
        expected = check(r["params"])
        try:
            compare(r["got"], expected)
        except AssertionError as err:
            raise AssertionError((r["test_id"], r["got"], expected)) from err
    return len(rows)
