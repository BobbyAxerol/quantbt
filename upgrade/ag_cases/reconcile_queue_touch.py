"""Validate queue grants and touch classifications recorded by AG461 and AG463."""

import json


def _predict(number, p):
    if number == 463:
        delay = p["delay_kind"]
        if delay:
            return "canceled_stale_" + delay
        return "matched_1028"
    assert number == 461
    first = p["first"]
    other = 401 + 481 - first
    # Discard the pre-reset print. Walk post-reset size once in FIFO order.
    remaining = [(other, 3)] if p.get("edit") else [(first, 1), (other, 3)]
    prints = (
        [(28, 4 - 2), (30, 1)]
        if p.get("mode") == "dup_trade_id"
        else [(28, 4 - 2), (29, 3)]
    )
    grants = []
    for at, qty in prints:
        while remaining and qty:
            owner, lots = remaining.pop(0)
            used = min(lots, qty)
            grants.append([owner, at, used])
            qty -= used
            if used < lots:
                remaining.insert(0, (owner, lots - used))
    return grants


def review(number, rows):
    seen = set()
    key = "grants" if number == 461 else "outcome"
    for r in rows:
        if key not in r:
            continue
        p = r["params"]
        actual = r[key]
        assert actual == _predict(number, p), (number, p, actual)
        bad = (
            actual[:-1]
            if number == 461
            else ("matched_1028" if p["delay_kind"] else "canceled_stale_mark")
        )
        assert bad != _predict(number, p)
        seen.add(json.dumps(p, sort_keys=True))
    assert len(seen) == {461: 20, 463: 14}[number]
    return len(seen)
