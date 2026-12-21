"""AG471. Reconnect with old and current book events at one receipt across two symbols."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as depth_request, run
from tests.q12116.test_reconnect_receipt_depth import (
    Watch,
    buy,
    on_symbol,
    pair,
    recovery,
    two_books,
)
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261471


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _pair_same_recv6(kind: str, live: int, perm: str):
    peer = (
        book_event(1, 1, levels=((-1, 101, 2),)),
        book_event(2, 3, kind="gap", previous=1, received=6),
    )
    live_rows = recovery(kind, receipt=6, reset_at=6)
    sym0 = tuple(on_symbol(r, 0) for r in (live_rows if live == 0 else peer))
    sym1 = tuple(on_symbol(r, 1) for r in (live_rows if live == 1 else peer))
    if perm == "sym0_first":
        return sym0 + sym1
    if perm == "sym1_first":
        return sym1 + sym0
    # Interleave preserving per-symbol source sequence ordering while reversing symbol tie order.
    out = []
    max_len = max(len(sym0), len(sym1))
    for i in range(max_len):
        if i < len(sym1):
            out.append(sym1[i])
        if i < len(sym0):
            out.append(sym0[i])
    return tuple(out)


def _two_books_perm(events, commands, **kwargs):
    # Ensure symbol=0 event anchors base request creation before swapping in permuted event order.
    ordered = tuple(sorted(events, key=lambda e: e.symbol))
    raw = two_books(ordered, commands, **kwargs)
    b = raw.order_bundle
    return replace(raw, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=events)))


@pytest.mark.parametrize("kind", ["gap", "reset", "trade", "delta"])
@pytest.mark.parametrize("live", [0, 1])
@pytest.mark.parametrize("perm", ["sym0_first", "sym1_first", "interleaved_rev"])
def test_ag471_h1a_two_books_same_local_ids_tied_receipt_permutations(
    request, kind: str, live: int, perm: str
):
    events = _pair_same_recv6(kind, live, perm)
    watch = Watch()
    run(_two_books_perm(events, [], decisions=(4, 5, 6, 7, 10)), watch)
    for at in (4, 5, 6, 7, 10):
        rows = watch.snapshots[at]
        assert rows[live] == (((3, 3), (100, 3, 5), True) if at >= 6 else ((1, 1), (101, 2, 1), True))
        assert rows[1 - live][1:] == ((101, 2, 1), at < 6)

    # First command hits dead symbol, second hits live symbol at t=10 -> live wins last fee-inclusive lot.
    cmds = [buy(10, 10, live), buy(11, 10, 1 - live)]
    raw = _two_books_perm(events, cmds, balances=101, feedback_latency=2)
    out = replay(raw, 6)
    assert fills(out) == [(10, 100, 1)]
    assert balances(out)[0, 0][:2] == (0, 0)
    assert balances(out).get((0, live + 1), (0, 0))[:2] == (1, 0)
    assert balances(out).get((0, 2 - live), (0, 0))[:2] == (0, 0)
    assert list(out.native.order_execution.report_fee_counts) == [1]
    assert out.nav == 100
    _record({
        "round": "AG471", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"kind": kind, "live": live, "perm": perm},
        "got": {"fills": [list(x) for x in fills(out)], "nav": int(out.nav)},
    })


@pytest.mark.parametrize("live", [0, 1])
@pytest.mark.parametrize("future_px", [95, 105])
def test_ag471_h1b_future_book_event_cannot_leak_into_t10_ioc(request, live: int, future_px: int):
    base_events = _pair_same_recv6("gap", live, "sym0_first")
    future_ev = replace(
        book_event(4, 15, epoch=4, reset=True, levels=((-1, future_px, 5),), received=15),
        symbol=live,
        source_id=71 + live,
        event_id=999,
    )
    raw = two_books((*base_events, future_ev), [buy(10, 10, live)], balances=101, feedback_latency=2)
    out = replay(raw, 10)
    assert fills(out) == [(10, 100, 1)]
    assert balances(out)[0, 0][:2] == (0, 0)
    assert list(out.native.order_execution.report_fee_counts) == [1]
    _record({
        "round": "AG471", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"live": live, "future_px": future_px},
    })


@pytest.mark.parametrize("live", [0, 1])
def test_ag471_h2_reg_gap_cannot_release_resting_bid(request, live: int):
    hold = buy(10, 2, 1 - live, tif="gtc", price=99)
    cancel = place(12, 11, action="cancel", order_id=10)
    cmds = [hold, buy(11, 10, live), cancel, buy(13, 12, live)]
    raw = two_books(pair("gap", live), cmds, balances=200, feedback_latency=2)
    out = replay(raw, 10)
    assert fills(out) == [(13, 100, 1)]
    assert balances(out)[0, 0][:2] == (99, 0)
    assert out.nav == 199
    _record({
        "round": "AG471", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"live": live},
    })


@pytest.mark.parametrize("bad", ["predecessor", "same_epoch"])
def test_ag471_h3a_failed_reset_cannot_heal_book(request, bad: str):
    events = list(recovery("gap"))
    if bad == "predecessor":
        events[2] = replace(events[2], previous_sequence=2)
    else:
        events[2] = replace(events[2], epoch=1)
    events.append(book_event(5, 11, reset=True, epoch=4, levels=((-1, 99, 2),)))
    raw = depth_request(events, [buy(10, 10, 0), buy(11, 12, 0)])
    out = replay(raw, 10)
    assert fills(out) == [(11, 99, 1)]
    assert out.nav == 20001
    _record({
        "round": "AG471", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"bad": bad},
    })


def test_ag471_h3b_negative_oracle_double_cash_debit(request):
    exp = {"cash_free": 0, "fees": [1], "nav": 100}
    bad = deepcopy(exp)
    bad["cash_free"] = -101
    bad["fees"] = [1, 1]
    assert _first_diff(bad, exp) == "cash_free"
    _record({
        "round": "AG471", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "expected": "mutation_detected",
    })
