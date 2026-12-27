"""Independent checks for selected adapter and account fields in AG517–518 and AG521–525."""

from copy import deepcopy
from decimal import Decimal
from math import ceil
from fractions import Fraction


def amendment(p):
    terminal = "FILLED" if p["venue"] == "okx_swap" else "CANCELED"
    if "basis" not in p:
        return {"summary": [terminal, p["filled"], 0]}
    size = p["qty_lots"] + (2 if p["basis"] == "leaves" else 0)
    cumulative = p["cum_at_effect"]
    working = max(0, size - cumulative)
    status = "WORKING" if working else terminal
    return dict(
        payload_qty=str(size),
        modeled=[status, cumulative, working],
        pre_cutoff=None,
        post_cutoff_state=status,
        post_cutoff_filled=cumulative,
        post_cutoff_working=working,
    )


def bar_revisions(p):
    c3, c4 = 180_000_000_000, 240_000_000_000
    first = [1, 108, 2, c3, c3, c3 + 20]
    second = [2, 109, 1, c4, c4, c4 + 20]
    if "cutoff" in p:
        return dict(
            hit_fills=[first, second], miss_fills=[first], post_cut_inputs_differ=True
        )
    if "accepted" in p:
        return dict(fills=[first, second] if p["accepted"] else [first])
    if "cancel_effective" in p:
        return dict(
            fills=[first],
            cash=[20000 + 216, 0],
            base=[1, 0],
            cancel_filled=2,
            cancel_working=0,
            cancel_unfilled=1,
            cancel_ack_received_at=c4 + 20,
        )
    price = p["next_open"]
    result = dict(
        fills=[first, [2, price, 1, c4, c4, c4 + 20]],
        cash=[20000 + 216 + price, 0],
        base=[0, 0],
        amend_ack_received_at=c3 + 20,
    )
    if p["mode"] == "amend_then_cancel_before_c4":
        result.update(
            cancel_reject_reason="ORDER_ACTION_ALREADY_PENDING",
            cancel_reject_received_at=c3 + 20,
        )
    return result


def shared(p):
    if "depth" in p:
        return dict(closed_lots=min(p["depth"], 5), post_cut_inputs_differ=True)
    if "cancel_at" in p:
        release = p["cancel_at"] + 2
        return dict(cancel_clocks=[release], closed=4 if release < 20 else 0)
    # Settled fees, IM for all requested lots and a fee witness per working order.
    side = p["side"]
    rest, third = p["total"] - 3, p["third"]
    limit_fee = Fraction(1) if side > 0 else Fraction(120, 100)
    # Admission rounds per order, whereas the wallet rounds up per minimum lot.
    required = (
        3
        + 20 * (p["total"] + 4 + third)
        + round(rest * limit_fee)
        + round(4 * limit_fee)
        + round(third * limit_fee)
    )
    assert p["cash"] - required == p["gap"]
    accepted = third if p["cash"] >= required else 0
    lots = p["total"] + 4 + accepted
    equity = p["cash"] - (1 + 1 + 20) * lots
    mm = Fraction((100 - 20 * side) * lots, 20)
    return dict(
        reserved_trace=[
            ceil(limit_fee) * q for q in (9, 6, 4 + rest, 4 + rest + accepted, 0)
        ],
        c_filled=accepted,
        closed=4 if equity < mm else 0,
        amend_receipt=[["Amended", rest]],
    )


def transfers(p):
    prior = [[12, 101, 2]]
    if "credit_first" in p:
        return dict(fills=prior + [[12, 101, 8]])
    credit = p["kind"] == "credit"
    if "print_econ" in p:
        qty = 6 + 4 * credit
        return dict(
            fills=prior + ([[12, 101, qty]] if p["print_econ"] > 7 else []),
            post_cut_inputs_differ=True,
        )
    peer = 2 if credit else 6
    sold = 8 - peer + p["amount"]
    return dict(
        fills=prior + [[12, 101, sold]], owner0_base=[0, 0], owner1_base=[peer, 0]
    )


def outcomes(i, p):
    if i == 523:
        if "horizon" in p:
            h = p["horizon"]
            result = (
                [0, 0, 0, None]
                if h < 17
                else [1, 14, 3, 1]
                if h == 17
                else [2, 14 - 8, 6, 0.5]
            )
            return dict(
                metrics=result,
                terminal_at_ns=17 if h >= 17 else None,
                balances=[[100 + 14, 0], [100 - 8, 0]],
                reasons=["PRICE_BAND"],
            )
        return dict(metrics=[2, 14 - 8, 6, 0.5])
    if i == 524:
        if "new_order_id" in p:
            return dict(metrics=[2, 14, 8, 0.5])
        bill = int(p.get("with_funding", True))
        result = dict(metrics=[2, 14 - 8 - bill, 6, 0.5])
        if "funding_recv" in p:
            result.update(funding_receipt_at=p["funding_recv"])
        return result
    if "rate" not in p:
        return dict(with_key_status="available", missing_key_status="unavailable")
    fee = p.get("payment_fee", 0)
    debit = round(Decimal(p["rate"]) * 100)
    pair = [2, -debit - fee, 5 + fee, 0.5]
    if "cross" not in p:
        return dict(scoped=pair)
    terminal = [30 if debit or fee else 24, 49]
    if "payment_fee" in p:
        return dict(terminal_at_ns=terminal, scoped_at=pair, scoped_after=[1, -8, 3, 0])
    return dict(terminal_at_ns=terminal, scoped=pair)


def differences(actual, expected):
    """Treat numerically equal int and float counts as equivalent."""
    return {key for key, value in expected.items() if actual[key] != value}


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Assertions required")
    inspected = mutations = 0
    for row in rows:
        p, g = row["params"], row["got"]
        if "guard" in p or "error" in g:
            continue
        if i == 517 and "state" in g:
            want = dict(state=amendment(p)["summary"][0], filled=p["filled"], working=0)
        elif i in (517, 518, 521, 522):
            want = {517: amendment, 518: bar_revisions, 521: shared, 522: transfers}[i](
                p
            )
        else:
            want = outcomes(i, p)
        assert not differences(g, want), (i, p, g, want)
        inspected += 1
        for key in want:
            # Change only the PnL for metric vectors, so float(2) vs int(2)
            # cannot trigger a false positive before the PnL field is read.
            changed = deepcopy(g)
            if key in ("metrics", "scoped", "scoped_at", "scoped_after"):
                changed[key][1] += 1
            elif isinstance(changed[key], list):
                changed[key].pop()
            elif isinstance(changed[key], str):
                changed[key] += "!"
            elif changed[key] is None:
                changed[key] = 1
            else:
                changed[key] += 1
            assert differences(changed, want) == {key}
            mutations += 1
    assert inspected
    return dict(rows=inspected, changes_detected=mutations)
