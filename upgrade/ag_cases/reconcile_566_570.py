"""Rebuild selected trailing, bracket and amendment outcomes from fixture inputs."""

import json

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def amendment(case):
    closes = [(11, 1, 50), (14, 2 if case == "filled_before_effect" else 1, 49)]
    if case == "accepted":
        closes.append((18, 1, 53))
    elif case in {"rejected", "below_filled", "early_refusal"}:
        closes.append((17, 1, 51))
    else:
        assert case in {"shrink_to_filled", "filled_before_effect"}
    fills = [[101, 0, 5, 4, "100"], [102, 1, 7, -1, "100"]]
    fills.extend([103, 0, t, -q, str(px)] for t, q, px in closes)
    realized = sum((px - 100) * q for _, q, px in closes)
    accepted = case in {"accepted", "shrink_to_filled"}
    return fills, dict(
        kind="Amended" if accepted else "Rejected",
        rev=1 + int(accepted),
        cash_0_1=218 - 40 + realized - (len(fills) - 1),
        res_0_1=0,
        final_lots_0=4 - sum(q for _, q, _ in closes),
        realized_0=realized,
    )


def calculate(i, p):
    s = p.get("side")
    if i == "566":
        turn = 100 + 10 * s
        fills = [[4 * s, 100], [-4 * s, turn], [-2 * s, turn], [2 * s, turn - 3 * s]]
        fee = sum(abs(q) * px for q, px in fills) / 256
        gross = -sum(q * px for q, px in fills)
        got = dict(
            fills=fills,
            positions=[0, 4 * s, 4 * s, -2 * s, 0],
            fees=fee,
            equity=1000 + gross - fee,
        )
    elif i == "566b":
        fills = [[4, 100.0]]
        distance = p["trailing_val"]
        active = distance > 0
        px = None
        if active:
            px = (100 if p["context"] == "fresh_entry" else 106) - distance
            fills.append([-4, px])
        got = dict(
            observed_mode="active_trail" if active else "no_op_no_guard",
            n_fills=len(fills),
            end_pos=sum(q for q, _ in fills),
            exit_px=px,
        )
    elif i == "567":
        fills = [[4, 5, 100]]
        if p["trigger"]:
            fills.extend([[9, 1, 100 + 15 * s], [p["q2_at"], 4, 100 + 14 * s]])
        got = dict(
            fills=fills, nav=20000 + sum(s * q * (px - 100) for _, q, px in fills)
        )
    elif i == "568":
        fills = [[4, 7, 5, 100]]
        if p["move"] <= 17:
            t = p["q1_at"]
            fills.extend([[t, t + 3, 1, 100 + s * 12], [20, 23, 4, 100 - s * 7]])
        got = dict(funding_amt=-s * 5, fills=fills)
    elif i == "569":
        fills, got = amendment(p["case"])
    elif i == "570":
        at = p["at"]
        manual = 9 <= at <= 12
        winner = 30 if manual else 1002
        release = (at if manual else 12) + 3
        fills = [[100, 1, 100 - p["s"]], [100, 1, 100], [41, 3, 100]]
        got = dict(cancels=[[winner, 3, release, 3]], nav=1004 + 1 - len(fills))
    else:
        raise ValueError(i)
    qty = {"566": 0, "566b": 0, "567": 1, "568": 2, "569": 3, "570": 1}[i]
    return dict(
        got=got,
        fills=fills,
        raw_row_count=len(fills),
        raw_total_lots=sum(abs(row[qty]) for row in fills),
    )


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    cases = set()
    changes = 0
    for row in rows:
        if i != "566b" and "_h1a_" not in row["test_id"]:
            continue
        key = json.dumps(row["params"], sort_keys=True)
        assert key not in cases, (i, key)
        cases.add(key)
        expected = calculate(i, row["params"])
        actual = {k: row[k] for k in expected}
        validate(expected, actual)
        for path, value in _leaves(actual):
            if value is None:
                assert path == ("got", "exit_px")
                bad = dict(actual, got=dict(actual["got"], exit_px=-1.0))
            else:
                bad = _mutate(actual, path)
            try:
                validate(expected, bad)
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert (
        len(cases)
        == {"566": 36, "566b": 36, "567": 24, "568": 18, "569": 12, "570": 16}[i]
    ), (i, len(cases))
    return dict(rows=len(cases), changes_detected=changes)
