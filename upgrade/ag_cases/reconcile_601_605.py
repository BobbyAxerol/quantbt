"""Independent expiry balances, actual receipt population and GTD reopening."""

from copy import deepcopy
import json

from reconcile_536_542 import _leaves
from reconcile_543_545 import validate


def expected(i, p):
    if i == 601:
        pending = p["cut"] < 17
        payouts = ((2, 3), (4, 1))
        return dict(
            orig_status="UNPRICEABLE" if pending else "COMPLETE",
            balances={f"{j}_0": [base + sum(payouts[j]), 0, 0, 0]
                      for j, base in enumerate((106, 90))},
            claims={str(2002 + j): [sum(q), 0, 0] for j, q in enumerate(payouts)},
            terms=[31, 32], bookings=2 * int(pending),
        )
    if i == 602:
        terms = [29, 33]
        # Initial foreign cash marked at 2. Convert the residual at actual FX.
        net = [(100 + 4 * 5 - 8) * 3 - 1 - 200, (100 - 5) * 1 - 1 - 200]
        n = sum(t <= p["final_at"] for t in terms)
        return dict(terms=terms[:n] + [None] * (2-n), pnls=net[:n] + [None] * (2-n),
                    closed_count=n, net_pnl=sum(net[:n]))
    if i == 603:
        return dict(revisions=[[2002, 0, -5], [2003, 0, -5 if p["hedged"] else 5]],
                    pos_settlement_cnt=0)
    if i == 604:
        qty = 92 if p["hedged"] else 108
        marks = [1000 + 124*3 - 1, 1000 + qty - 1]
        balances = {f"{j}_{k}": [marks[j] if k == 0 else 0, 0, 0, 0]
                    for j in range(2) for k in range(2)}
        return dict(bal=balances, net_pnl=sum(marks) - 2*(1000 + 100*2),
                    claims={"2002": [0, 0, 1], "2003": [-10 if p["hedged"] else 10, 0, 1]})
    assert i == 605
    side = p["side"]
    rejected = p["expiry"] <= {4: 2, 5: 3}[p["version"]]
    legs = [["entry", 5*side, 100.]]
    for at, capacity, move in ((3, 3, 20.), (4, 2, 4.)):
        if rejected or at < p["expiry"]:
            legs.append(["stop" if rejected else "new", -capacity*side, 100. + move*side])
    fee = sum(abs(q)*px for _, q, px in legs) / 256
    nav = 1000. + sum(q * (100. + 4*side - px) for _, q, px in legs) - fee
    return dict(fills=legs, stop_status="FILLED" if rejected else "CANCELED",
                new_outcome="REJECTED" if rejected else "ACCEPTED", fees=fee, equity=nav)


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    i = int(i)
    seen = set()
    changes = 0
    for row in rows:
        if "_h1a_" not in row["test_id"]:
            continue
        key = json.dumps(row["params"], sort_keys=True)
        assert key not in seen
        seen.add(key)
        target = expected(i, row["params"])
        actual = row["got"]
        validate(target, actual)
        fills = target.get("fills", [])
        assert row["fills"] == fills and row["raw_row_count"] == len(fills)
        assert row["raw_total_lots"] == sum(abs(q) for _, q, _ in fills)
        for path, _ in _leaves(actual):
            altered = deepcopy(actual)
            part = altered
            for k in path[:-1]:
                part = part[k]
            part[path[-1]] = "corrupt" if part[path[-1]] is None else None
            try:
                validate(target, altered)
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert len(seen) == {601: 8, 602: 4, 603: 8, 604: 4, 605: 24}[i]
    return dict(rows=len(seen), changes_detected=changes)
