"""AG339 independent audit: Reconnect receipt depth — two spot books share
cash with staggered resets, late old quote colliding after reset, and a pending
GTC cancel on `1 - live_sym` racing against IOC `11` (`t=10`) and retry IOC `13`
(`t=12`) on `live_sym`. Varies ONLY `sym0_reset_epoch` (`3` vs `4`) to prove
peer freshness isolation, exact live/working orders, shared cash, `nav`, cold
restore `replay(raw, cut)`, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): sym0_reset_epoch in (3, 4), live_sym in (0, 1),
    cancel_at in (8, 11), cut in (6, 9, 12).
  - H2 [regression, ENGINE] (4 cases): `test_gap_and_peer_recovery_cannot_release_a_resting_bid`
    subset (live in (0, 1), cut in (7, 11)).
  - H3 [new, GUARD] (2 cases): `test_failed_reset_does_not_become_a_recovery_cursor_on_restore`
    (bad in ("predecessor", "same_epoch"), cut=10).

Seed: 20261339.
Route: native Q121 two-book spot depth + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as depth_request, run
from tests.q12116.test_reconnect_receipt_depth import Watch, buy, on_symbol, pair, recovery, two_books
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261339


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "cash_avail", "nav", "peer_valid_at_6", "sym0_epoch_at_6", "insuff_order_ids"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("sym0_reset_epoch", [3, 4])
@pytest.mark.parametrize("live_sym", [0, 1])
@pytest.mark.parametrize("cancel_at", [8, 11])
@pytest.mark.parametrize("cut", [6, 9, 12])
def test_ag339_h1_asymmetric_reset_epoch_pending_cancel_shared_cash(
    request, sym0_reset_epoch: int, live_sym: int, cancel_at: int, cut: int
):
    base_events = list(pair("gap", live_sym))
    # Change ONLY symbol 0's reset epoch (if live_sym==0, event_id=3 is the reset).
    if live_sym == 0:
        base_events = [
            replace(e, epoch=sym0_reset_epoch) if (e.symbol == 0 and e.event_id == 3) else e
            for e in base_events
        ]
    events = tuple(base_events)
    hold = buy(10, 2, 1 - live_sym, tif="gtc", price=99)
    cancel = place(12, cancel_at, action="cancel", order_id=10)
    cmds = [hold, buy(11, 10, live_sym), cancel, buy(13, 12, live_sym)]
    raw = two_books(events, cmds, balances=200, feedback_latency=2)

    watch = Watch()
    run(two_books(events, [], decisions=(6, 8)), watch)
    peer_valid = bool(watch.snapshots[6][1 - live_sym][-1])
    sym0_epoch = int(watch.snapshots[6][0][0][0])

    out = replay(raw, cut)
    exp_oid = 11 if cancel_at == 8 else 13
    # When cancel_at=8, #11 fills leaving cash=99 so retry #13 fails with INSUFFICIENT_NATIVE_CURRENCY.
    # When cancel_at=11, #11 fails while #10 holds cash=100, then retry #13 fills after #10 cancels.
    exp_insuff_ids = [13] if cancel_at == 8 else [11]
    got = {
        "fills": [list(x) for x in fills(out)],
        "cash_avail": int(balances(out)[0, 0][0]),
        "nav": int(out.nav),
        "peer_valid_at_6": peer_valid,
        "sym0_epoch_at_6": sym0_epoch,
        "insuff_order_ids": [int(r["order_id"]) for r in reports(out) if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"],
    }
    exp = {
        "fills": [[exp_oid, 100, 1]],
        "cash_avail": 99,
        "nav": 199,
        "peer_valid_at_6": True,
        "sym0_epoch_at_6": sym0_reset_epoch if live_sym == 0 else 1,
        "insuff_order_ids": exp_insuff_ids,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG339",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "sym0_reset_epoch": sym0_reset_epoch,
                "live_sym": live_sym,
                "cancel_at": cancel_at,
                "cut": cut,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("live", [0, 1])
@pytest.mark.parametrize("cut", [7, 11])
def test_ag339_h2_reg_gap_cannot_release_resting_bid(request, live: int, cut: int):
    hold = buy(10, 2, 1 - live, tif="gtc", price=99)
    cancel = place(12, 11, action="cancel", order_id=10)
    cmds = [hold, buy(11, 10, live), cancel, buy(13, 12, live)]
    raw = two_books(pair("gap", live), cmds, balances=200, feedback_latency=2)
    out = replay(raw, cut)
    assert fills(out) == [(13, 100, 1)]
    assert out.nav == 199
    _record(
        {
            "round": "AG339",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"live": live, "cut": cut},
        }
    )


@pytest.mark.parametrize("bad_kind", ["predecessor", "same_epoch"])
def test_ag339_h3_failed_reset_rejected_on_restore(request, bad_kind: str):
    events = list(recovery("gap"))
    if bad_kind == "predecessor":
        events[2] = replace(events[2], previous_sequence=2)
    else:
        events[2] = replace(events[2], epoch=1)
    events.append(book_event(5, 11, reset=True, epoch=4, levels=((-1, 99, 2),)))
    raw = depth_request(events, [buy(10, 10, 0), buy(11, 12, 0)])
    out = replay(raw, 10)
    assert fills(out) == [(11, 99, 1)]
    watch = Watch()
    run(depth_request(events, [], decisions=(10, 12)), watch)
    assert not watch.snapshots[10][0][-1]
    assert watch.snapshots[12][0] == ((4, 5), (99, 2, 11), True)
    _record(
        {
            "round": "AG339",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"bad_kind": bad_kind},
        }
    )
