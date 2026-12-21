"""Reconstruct the six receipt, capital and execution packets on a fixed price grid."""

import json

from reconcile_431_440 import match, predict


def receipt(n, row):
    p = row["params"]
    if n == 435 and "first" not in p:
        out = predict(n, dict(p, first=2))
        del out["correction_count"]
        out.update(
            paid=10400 - out["nav"],
            older=p["received"] + p["delta"],
            received=p["received"],
        )
        return out
    out = predict(n, p)
    if n == 431:
        out["callback_locked_causal"] = True
        events = row["callbacks"]
        seen = False
        for event in events:
            reported = bool(event["fill_report_ids"])
            assert not seen or reported
            seen = reported
            assert (
                event["quote_reserved"] == 0 and event["cash"] == 20000 + 101 * reported
            )
            assert event["base_avail"] == int(not event["report_ids"])
            assert event["locked"] == int(bool(event["report_ids"]) and not reported)
            if reported:
                assert event["at"] >= out["fill"][-1]
                assert event["fill_report_ids"] == [2 if p["old_hit"] else 3]
        assert seen and any(c["at"] == out["fill"][-1] - 1 for c in events)
    if n == 433:
        rev, status, _ = out["amend_report"]
        at = out["fills"][-1][2]
        window = sorted(
            [
                [103, rev, status, 16, p["ack_recv"], 0],
                [103, rev, "Filled", at, at + 3, 1],
            ]
        )
        out["window_19_22_tuples"] = window
        reports = row["window_19_22_reports"]
        assert reports == sorted(
            reports, key=lambda r: (r["received_at"], r["report_id"])
        )
        assert (
            sorted(
                [
                    [
                        r[k]
                        for k in (
                            "order_id",
                            "revision_id",
                            "kind",
                            "economic_at",
                            "received_at",
                            "fill_delta_lots",
                        )
                    ]
                    for r in reports
                ]
            )
            == window
        )
    return out


def compete(p):
    s = p["side"]
    remaining = p["depth"]
    fills = [["entry", 5, 100]]
    order = ["fok", "ioc"] if p["order"] == "fok_first" else ["ioc", "fok"]
    required = dict(fok=3, ioc=2, gtc=5)
    inventory = 5
    for name in order:
        lots = min(remaining, required[name])
        if lots and (name == "ioc" or lots == required[name]):
            fills.append([name, lots, 100 - 5 * s])
            inventory -= lots
            remaining -= lots
    if inventory:
        fills.append(["gtc", inventory, 100 + 4 * s])
    fees = sum(q * px for _, q, px in fills) / 128
    return dict(
        fills=fills,
        positions=[0, 5 * s, inventory * s, 0, 0],
        working_before=required,
        working_after=dict.fromkeys(required, 0),
        fees=fees,
        equity=1000 - 5 * (5 - inventory) + 4 * inventory - fees,
    )


def owner_risk(p):
    s, noise, depth = p["side"], p["noise"], p["depth"]
    gap = 100 - 19 * s
    liquid = noise <= 0
    multiplier = 3 if liquid else 1
    owners = ["z", "a"]
    fills = [[3 * s, 100], [7 * s, 100]]
    remaining = dict(z=3, a=7)
    for px, room in ((gap, depth), (100 + 5 * s, 10 - depth)):
        for owner in ("z", "a") if liquid else ("a", "z"):
            q = min(room, remaining[owner])
            if q:
                owners.append(owner)
                fills.append([-q * s, px])
                remaining[owner] -= q
                room -= q
        assert not room
    entry_cost = 1000 / 256
    fees = entry_cost + (depth * gap + (10 - depth) * (100 + 5 * s)) * multiplier / 256
    capital = 190 + gap + entry_cost + noise
    return dict(
        liquidated=liquid,
        fills=fills,
        owners=owners,
        positions=[0, 10 * s, (10 - depth) * s, 0, 0],
        open_nav=gap + noise,
        deficit_at_open=noise,
        bar2_nav=gap + noise - depth * gap * multiplier / 256,
        fees=fees,
        equity=capital - 19 * depth + 5 * (10 - depth) - fees,
    )


def reversal(p):
    s = p["side"]
    fills = [[4 * s, 100], [-4 * s, 100 + 10 * s], [-2 * s, 100 + 10 * s]]
    if p["regime"] != "no_touch_105":
        fills.append([2 * s, 100 + s * (7 if p["regime"] == "gap_open_107" else 6)])
    net = sum(q for q, _ in fills)
    fees = sum(abs(q) * px for q, px in fills) / 256
    return dict(
        fills=fills,
        positions=[0, 4 * s, 4 * s, -2 * s, net],
        fees=fees,
        equity=1000 - sum(q * px for q, px in fills) + net * (100 + 5 * s) - fees,
    )


def review(n, rows):
    seen = set()
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        out = (
            receipt(n, row)
            if n < 440
            else {441: compete, 442: owner_risk, 443: reversal}[n](p)
        )
        for name in ("got", "exp"):
            if name in row and not match(n, row[name], out):
                raise ValueError((n, p, name, row[name], out))
        altered = row["got"].copy()
        if n >= 441:
            altered["fees"] += 1 / 256
        else:
            del altered[next(iter(out))]
        if match(n, altered, out):
            raise ValueError("undetected mutation")
        key = json.dumps(p, sort_keys=True)
        assert key not in seen
        seen.add(key)
    assert len(seen) == {431: 12, 433: 16, 435: 48, 441: 48, 442: 60, 443: 48}[n]
    return len(seen)
