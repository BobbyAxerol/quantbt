"""Independent stop-state and per-receipt ledger checks for AG444 and AG445."""

import json


def reopen(p):
    s = p["side"]
    remaining = 5 - p["cap4"]
    fills = [["entry", 5, 100]]
    rejects = [["late", "first", 16]]
    pre = p["clock"] == "ChronologicalOHLCV1"
    if remaining < 5:
        fills.append(["stop", 5 - remaining, 100 - 6 * s])
    canceled = pre and p["cancel_after"]
    if not canceled:
        fills.append(["stop", remaining, 100 + 4 * s])
        if p["cancel_after"]:
            rejects.append(["cx", p["cancel_alias"], 3])
    return dict(
        fills=fills,
        positions=[
            0,
            5 * s,
            5 * s,
            5 * s,
            remaining * s,
            remaining * s if canceled else 0,
        ],
        rejects=rejects,
        cancel_events=int(canceled),
    )


def retry(p, callbacks):
    split = p["split"] == "split_1_1"
    fills = [[100, 100, 10], [300, 66, 4], [301, 67, 1 if split else 2]]
    if split:
        fills.append([302, 67, 1])
    seal = 180_000_000_000
    first = seal + 20
    assert [t for t, *_ in callbacks if t < first] == [
        119999999999,
        120000000000,
        145000000000 + p["delta"],
        first - 1,
    ]
    cash, qty, pnl = 300, 0, 0
    reports = set()
    for at, known, reported_cash, fresh in callbacks:
        if fresh and p["feedback"] == "SEALED_BATCH_FEEDBACK":
            assert len(fresh) == (3 if at == first else 1)
        else:
            assert len(fresh) <= 1
        for rid in fresh:
            assert rid not in reports
            assert at == first + (60_000_000_000 if len(reports) == 3 else 0)
            order, px, q = fills[len(reports)]
            change = q if order == 100 else -q
            realized = (100 - px) * change
            qty += change
            cash += realized - 2
            pnl += realized
            reports.add(rid)
        assert (known, reported_cash) == (qty, cash)
    assert len(reports) == len(fills)
    return dict(
        fills=fills,
        fees=[2] * len(fills),
        pos=[qty, pnl],
        cash=[cash, 0],
        reply_status=[2, 0],
        reply_clock=[seal, seal, first],
        first_before_reply=True,
    )


def review(n, rows):
    seen = set()
    for r in rows:
        if "got" not in r:
            continue
        p = r["params"]
        expected = reopen(p) if n == 444 else retry(p, r["callbacks"])
        assert expected == r["got"] == r["exp"], (p, r["got"], expected)
        if n == 444:
            altered = dict(r["got"], fills=r["got"]["fills"] + [["stop", 1, 104]])
        else:
            altered = dict(r["got"], cash=[expected["cash"][0] + 2, 0])
        assert altered != expected
        key = json.dumps(p, sort_keys=True)
        assert key not in seen
        seen.add(key)
    assert len(seen) == 24
    return len(seen)
