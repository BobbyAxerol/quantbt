"""Independent arithmetic for the four supplemental AG execution and fee probes."""

from fractions import Fraction
import json

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def expected(i, p):
    if i == "589b":
        remaining = 3 - int(p["ioc_first"])
        new = p["marketable"] and remaining >= 3
        fills = [["entry", 3., 100.]]
        if new:
            fills.append(["new", 3., 100.])
        else:
            fills.extend([["other", 1., 100.], ["tp", 2., 100. + p["sign"] * 12]])
        fees = sum(q * px for _, q, px in fills) / 128
        pnl = p["sign"] * sum(q * (px - 100) for _, q, px in fills[1:])
        return dict(fills=fills, pos_end=0., fees=fees, equity=1000. + pnl - fees,
                    new_fill_qty=3. if new else 0.)
    if i == "592b":
        lead = p["first"]
        peer = 481 if lead == 401 else 401
        (t1, q1), (t2, q2) = p["prints"]
        fills = [[lead, 22, 26, 1], [lead, t1, max(t1+4, p["recv1"]), q1-1],
                 [peer, t2, t2+4, q2]]
        balances = {}
        for code, owner in ((401, "0"), (481, "7")):
            lots = sum(q for order, _, _, q in fills if order == code)
            balances[owner] = [12300 - 25 - 3900 * lots - 100 * (code == lead), 0]
        return dict(fills=fills, balances=balances, nav=6. + q1 + q2 - 1.5)
    if i == "596b":
        rate = Fraction(p["rate"])
        bills = sorted(int(-q * px * 100 * rate) for q, px in [(10, 100), (-2, 50)])
        nav = 10 + sum(bills) / 100
        denied = nav > 13.2
        return dict(fills=[] if denied else [[304, 27, 1, 61]], all_unreserved=True,
                    funding=bills, nav=nav, denied_reason=denied)
    assert i == "599b"
    # Snapshot contains a single delta from the revision received by t15.
    costs = [100 + 1, 3*97 + p["f1"], 2*96 + p["f2"]]
    quantities = [1, 3, 2]
    revision, = [j for j, at in enumerate(p["times"]) if at <= 15]
    delta = costs[revision] - costs[revision - 1]
    lots = quantities[revision] - quantities[revision - 1]
    held = 101 * (3 if p["cancel"] else 6 - lots)
    final = 101 * (2 if p["cancel"] else 4)
    return dict(book15=[700 - delta - held, held, 1 + lots],
                final_bal=[700 - costs[2] - final, final, 3], nav=700 - costs[2] + 300)


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    seen = set()
    changes = 0
    for row in rows:
        if "_h1a_" not in row["test_id"]:
            continue
        key = json.dumps(row["params"], sort_keys=True)
        assert key not in seen
        seen.add(key)
        target = expected(i, row["params"])
        validate(target, row["got"])
        for path, _ in _leaves(target):
            try:
                validate(target, _mutate(row["got"], path))
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert len(seen) == {"589b": 32, "592b": 12, "596b": 16, "599b": 16}[i]
    return dict(rows=len(seen), changes_detected=changes)
