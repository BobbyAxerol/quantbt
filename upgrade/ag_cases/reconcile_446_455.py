"""Reconstruct observed AG446–455 rows. AG451 dropped dates are historical evidence only."""

from decimal import Decimal
import json


def shared(p, fee):
    lots, t, c = p["volume"], p["when"], p["charge"]
    joint = t == 3
    first = 200 + fee if joint else (20 + c) * lots + fee
    opening = first + 200 + fee + p["gap"]
    held = 200 + fee if joint else 20 * lots
    available = opening - held - (0 if joint else fee + c * lots)
    accept = available >= 200 + fee
    fills = [[200000, 5, lots, "100"]]
    if accept:
        fills.append([200002, t + 2, 10, "100"])
    spread = {"A": 4 + lots, "B": -4}
    charges = [[k, -c * v] for k, v in spread.items()]
    paid = sum(x[1] for x in charges)
    out = dict(
        fills=fills,
        acct0=spread,
        acct1={"A": 6 * accept, "B": 4 * accept},
        fees=fee * len(fills),
        funding_0=[9, 10, 22, [list(pair) for pair in spread.items()], charges]
        if c
        else [],
        funding_1_empty=True,
        nav=opening + paid - fee * len(fills),
        im=20 * (lots + 10 * accept),
    )
    if fee == 1:
        out.update(outstanding={"0": [], "1": []}, transfer_lots=4)
    return out


def funding(p):
    s = p["side"]
    tape = [[t, q * s] for t, q in ((6, 2), (14, 3), (14, 3), (15, -1), (22, -2))]
    total = sum(q for t, q in tape if t < 19)
    fee = sum(abs(q) for _, q in tape) * p.get("fee_sign", 1)
    entitled = [["a", total - 3 * s], ["b", 3 * s]]
    charge = int(100 * Decimal(p.get("corr_rate", "-0.01")))
    out = dict(
        entitled=entitled,
        amount_counts=[[k, -q * charge] for k, q in entitled],
        wallet_0_1=[20000 - fee - total * charge, 0],
    )
    if "corr_recv" in p:
        out.update(
            bill_rev_and_recv=[1, p["corr_recv"]],
            fills=tape,
            received_lots_24_a=total - 3 * s,
            received_lots_25_a=total - 5 * s,
            total_fees=fee,
        )
    else:
        out.update(bill_rev_recv=[1, 30])
    return out


def spot(p):
    step = 500
    q = step + p["delta"]
    fee = p["tier"]
    extra = int(q >= step + fee)
    left = q - extra * (step + fee)
    quote = 20000 + 101 * step * (q + extra)
    debt = p["liability"]
    principal = 2 if debt else 0
    interest = int(debt == "accrue_interest")
    payable = int(debt == "accrue_payable")
    return dict(
        quote_cash=[quote, 0],
        base_row=[
            left + principal + interest + payable,
            0,
            0,
            principal,
            interest,
            0,
            payable,
        ],
        fill_times=[5] + ([9 if p["route"] == "depth" else 7] if extra else []),
        report_fees=[-q] + [fee] * extra,
        nav=quote + 100 * left,
    )


def ownership(p):
    q = p["depth5"]
    fills = [
        ["a", 2, 100],
        ["b", 2, 100],
        ["a", 2, 92],
        ["a", -1, 120],
        ["a", -q, 90],
        ["a", q - 3, 70],
        ["b", -2, 70],
    ]
    inventory = {"a": 0, "b": 0}
    account = 1000
    fees = 0
    for owner, qty, px in fills:
        inventory[owner] += qty
        assert inventory[owner] >= 0
        account -= qty * px
        fees += abs(qty) * px / 256
    assert not any(inventory.values())
    return dict(
        fills=fills,
        positions=[0, 4, 6, 5, 5, 5 - q, 0, 0],
        fees=fees,
        equity=account - fees,
    )


def predict(n, p):
    if n in (446, 455):
        return shared(p, 1 if n == 446 else 2)
    if n == 447:
        first = p["p1"] - 1
        assert first + p["p2"] == 4 and p["threshold"] == 100 * first + p["delta"]
        fees = [3, 1 if first * 100 >= p["threshold"] else 3]
        return dict(
            fills=[[10, 100, first], [10, 100, 4 - first]],
            fill_times=[7, 10],
            report_fees=fees,
            fee_volume=[400],
            cash=[600 - sum(fees), 0],
            base=[4, 0],
            nav=1000 - sum(fees),
        )
    if n in (448, 454):
        return funding(p)
    if n == 449:
        return spot(p)
    if n == 450:
        return ownership(p)
    if n == 451:
        if p.get("mode") == "inferred_drop":
            # Reproduce a known failure on the old artifact. The repaired
            # runtime must keep five dates and NAV 1000 in the source test.
            return dict(len=3, final_eq=1000 + 2 * (p["bc_last"] - 100))
        return dict(
            pos_a=[0, 1, 1, 1, 0],
            pos_b=[0, 1, 0, 0, 0],
            pos_c=[0, 1, 1, 0, 0],
            equity=[1000] * 5,
            turnover=[0, 300, 100, 100, 100],
        )
    if n == 452:
        first, second = (33, 32) if p["swap_ids"] else (32, 33)
        hit = 2 if p["delta"] >= 0 else 0
        covers = ([[first, hit, 1]] if hit else []) + [[second, min(2, 3 - hit), 1]]
        return dict(
            expected_covers=covers, canceled_filled=hit, canceled_unfilled=2 - hit
        )
    if n == 453:
        s = p["sign"]
        q = p["fok_qty"] if p["fok_qty"] <= min(3, p["budget"]) else 0
        exits = [["pre_ioc", 1, 100]]
        exits += (
            [["new", q, 100]] if q else [["other", 1, 100], ["tp", 2, 100 + 12 * s]]
        )
        assert sum(row[1] for row in exits) == 4
        value = sum(qty * px for _, qty, px in exits)
        costs = (400 + value) / 128
        return dict(
            fills=[["entry", 4, 100], *exits],
            final_pos=0,
            working_any=False,
            new_fill_qty=q,
            fees=costs,
            equity=1000 + s * (value - 400) - costs,
        )
    raise ValueError(n)


def review(n, rows):
    seen = set()
    for row in rows:
        if "got" not in row:
            continue
        params = row["params"]
        expected = predict(n, params)
        for field in ("got", "exp"):
            if field not in row:
                continue
            actual = row[field]
            if n in (446, 455):
                # Native price scalars serialize as strings in the observed packet.
                fills = []
                for item in actual["fills"]:
                    px = item[-1]
                    assert type(px) in (str, int) and str(px).isdigit()
                    fills.append([*item[:-1], str(px)])
                actual = dict(actual, fills=fills)
            if actual != expected:
                raise ValueError((n, params, field, row[field], expected))
        mutated = row["got"].copy()
        key = next(
            k
            for k in (
                "nav",
                "fees",
                "wallet_0_1",
                "equity",
                "final_eq",
                "canceled_filled",
            )
            if k in mutated
        )
        value = mutated[key]
        mutated[key] = (
            [value[0] + 1, *value[1:]] if isinstance(value, list) else value + 1
        )
        if mutated == expected:
            raise ValueError("missed mutation")
        key = json.dumps(params, sort_keys=True)
        assert key not in seen
        seen.add(key)
    assert (
        len(seen)
        == {
            446: 54,
            447: 24,
            448: 16,
            449: 36,
            450: 32,
            451: 20,
            452: 12,
            453: 48,
            454: 12,
            455: 36,
        }[n]
    )
    return len(seen)
