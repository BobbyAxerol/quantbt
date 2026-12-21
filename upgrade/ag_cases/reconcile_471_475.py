"""Check AG471–475 receipts and the one-nanosecond BAR1M retest."""

from fractions import Fraction
import json


def predict(n, p):
    if n == 471:
        # Only the healthy book is executable. 101 cash less 100 plus one fee.
        return dict(fills=[[10, 100, 1]], nav=101 - 100 - 1 + 100)
    if n == 472:
        cash = p["cash"]
        if "cut" in p:
            funded = cash >= 103 + 104 + 3 * 101
            return dict(
                funded=funded,
                fills=[
                    [10, 100, 1],
                    [12, 101, 1],
                    [11, 100, 1],
                    [10 if funded else 14, 100, 1],
                ],
            )
        lots = 2 if p["action"] == 305 else 1
        threshold = 103 + 104 + lots * 101
        assert p["threshold"] == threshold and cash == threshold + p["cash_delta"]
        # At t8 the command precedes the cross-symbol fill and tier switch.
        if p["effect"] == 8:
            reason = "QUANTITY_MINIMUM" if p["action"] - 103 < 103 else None
        else:
            reason = "INSUFFICIENT_NATIVE_CURRENCY" if cash < threshold else None
        fees = [3, 3] + ([1] if cash - 207 >= 101 else [])
        return dict(
            edit_reason=reason,
            revision_id=1 + int(reason is None),
            working=int(lots == 2 and reason is None),
            fees=fees,
            nav=cash + 1000 - 1 - sum(fees),
        )
    if n == 473:
        if "deadline" in p:
            d = p["deadline"]
            status = (
                ["Rejected"]
                if d < 25
                else ["Accepted", "Filled" if d >= 30 else "Canceled"]
            )
            return dict(
                receipts_30=status,
                nav=(227 if p["kind"] == "fx" else 254) - 2 * int(d >= 30),
            )
        assert p["mark"] * p["fx"] == p["product"] == 200
        mark = p["mark"] if p["ma"] < 25 else 100
        fx = p["fx"] if p["fa"] < 25 else 2

        def nav(m, f):
            return p["credit"] + 1 + f * (67 + 2 * (m - 100))

        need = Fraction(2 * mark * fx + 500, 5) + 2
        equity = nav(mark, fx)
        return dict(
            seen=mark,
            index=fx,
            nav25=equity,
            req25=need,
            accept=equity >= need,
            final_nav=nav(p["mark"], p["fx"]),
        )
    if n == 474:
        if "offset" in p:
            margin = -Fraction(448 * p["offset"], 2**56)
            return dict(
                survives=margin > 0, net_minus_mm=float(margin), gap_eq_wick=True
            )
        depth = p["depth"]
        close_1h = depth * 3 // 4
        return dict(
            pref_fills=int(p["cut"] >= 14),
            nav=1650 - 8 - 2 - depth * 18 - (80 - depth) * 20,
            residual_1h=p["side"] * (120 - close_1h),
            residual_6h=p["side"] * (40 - depth + close_1h),
        )
    assert n == 475
    if "orig_amt" in p:
        bill = p["orig_amt"] + p["corr_delta"]
        return dict(final_amt=bill, funding_count=bill)
    owners = [["a", -6 * p["side"]], ["b", -4 * p["side"]]]
    cost = sum(q * (-1 if k == p["maker"] else 2) for k, q in enumerate((3, 4)))
    return dict(amount_counts=owners, nav=20000 + sum(v for _, v in owners) - cost)


def touch(r):
    p = r["params"]
    at = r["origin_ns"] + 196_000_000_000
    assert at == r["touch_abs_ns"]
    rows = r["mutated_rows"]
    assert len(rows) == 4
    inputs = {(x["kind"], x["idx"]): x for x in rows}
    for kind in ("mark", "fx"):
        old, new = inputs[kind, 0], inputs[kind, 1]
        assert old["effective_to_ns"] == new["effective_from_ns"]
        for x in old, new:
            assert x["effective_to_ns"] - x["effective_from_ns"] == 60_000_000_000
            assert (
                x["event_ns"] <= x["known_ns"] <= x["available_ns"] <= x["received_ns"]
            )
    if "next_mark" in p:
        later = inputs["mark", 1]
        assert later["value"] == p["next_mark"] and later["available_ns"] > at
        assert inputs["mark", 0]["effective_to_ns"] == at + 1
        return "matched_1028"
    kind = p["kind"]
    old, new = inputs[kind, 0], inputs[kind, 1]
    if p["edge"] == "effective_to":
        assert old["effective_to_ns"] == at + p["delta_ns"] and new["available_ns"] > at
    else:
        assert new["available_ns"] == new["received_ns"] == at + p["delta_ns"]
    # On this suffix a touch is evaluated before a same-cursor risk update.
    eligible = [
        x
        for x in (old, new)
        if x["available_ns"] < at
        and x["effective_from_ns"] <= at < x["effective_to_ns"]
    ]
    if not eligible:
        return "canceled_stale_" + kind
    return "matched_1028_owned" + str(101 + eligible[0]["idx"])


def review(number, rows):
    seen = set()
    for r in rows:
        if number == 463 and "mutated_rows" in r:
            actual = r["outcome"]
            expected = touch(r)
            altered = "matched" if "canceled" in actual else "canceled"
            assert not expected.startswith(altered)
        elif "got" in r:
            actual = r["got"]
            expected = predict(number, r["params"])
            bad = dict(actual)
            bad.pop(next(iter(bad)))
            assert bad != expected
        else:
            continue
        assert actual == expected, (number, r["params"], actual, expected)
        seen.add(json.dumps(r["params"], sort_keys=True))
    assert len(seen) == {471: 24, 472: 24, 473: 32, 474: 32, 475: 18, 463: 28}[number]
    return len(seen)
