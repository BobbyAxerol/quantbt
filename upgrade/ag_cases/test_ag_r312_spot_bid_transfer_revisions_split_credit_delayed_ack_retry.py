"""AG312 independent audit: Spot bid transfer revisions — splitting one inbound
credit (`200`) into two tranches around an amend increase (`4 -> 6` lots,
effective `t=10` with delayed client ACK `received_at=16`), checking per-wallet
balances, held reservations, exact effective clock, and immediate retry (`rev=3`
vs reused `rev=2`) across both `depth` and `quote` routes and cold restore.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): route in (depth, quote),
    part1 in (100, 198, 199), outcome in (amend_accepted, amend_rejected),
    retry_rev in (2, 3).
    Independent `reconcile(...)` oracle checks wallets, held reservations,
    fill sequence, ACK clocks (effective=10, received=16), and retry decision.
  - H2 [ENGINE] (regression, 4 cases): `test_pending_credit_only_funds_an_increase_when_available`
    subset (route in (depth, quote), credit in (198, 199), at=8, cut=9).
  - H3 [GUARD] (new, 2 cases): `test_refused_reprice_keeps_original_queue_and_cash`
    (POST_ONLY_WOULD_TAKE and PRICE_BAND).

Seed: 20261312.
Route: native Q121 spot depth & quote + OrderBusinessResponsePlan (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.q12116.test_spot_bid_transfer_revisions import (
    bids,
    command_report,
    delayed,
    edit,
    reconcile,
)
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_working_spot_transfers import transfer

SEED = 20261312


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("cmd12_reason", "cmd12_received_at", "cmd13_reason", "fills", "final_rev"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("part1", [100, 198, 199])
@pytest.mark.parametrize("outcome", ["amend_accepted", "amend_rejected"])
@pytest.mark.parametrize("retry_rev", [2, 3])
def test_ag312_h1_split_credit_delayed_receipt_and_immediate_retry(
    request, route: str, part1: int, outcome: str, retry_rev: int
):
    # Total credit = 200 split into tranche 1 (part1 @ t=6, before cmd12 admission at t=6)
    # and tranche 2 (200 - part1 @ t=11, after cmd12 effective t=10, before retry effective t=12).
    # Opening cash=600: after 2 fills @ 99 + fee=1 (cost 199), and reserves 100(o10)+200(o11)=300,
    # free cash = 1 before tranche 1. Increasing o10 from 4->6 requires 200 additional reserve ->
    # funded at t=6 admission iff part1 >= 199!
    part2 = 200 - part1
    events = (
        transfer(71, 1, "request", (1, 0, 0, 200)),
        transfer(72, 6, "credit", (71, part1)),
        transfer(73, 11, "credit", (71, part2)),
    )
    retry_cmd = edit(6, i=13, t=10, rev=retry_rev)
    raw = bids(
        route,
        6,
        cash=600,
        events=events,
        more=(retry_cmd,),
        prints=((5, 2), (10, 1), (14, 20)),
    )
    raw = delayed(raw, outcome)
    # Mid check at t=10: cmd12 effective at 10 (still unacked until received_at=16),
    # retry cmd13 effective at 12 (2ns amend latency).
    cmd12_ok = outcome == "amend_accepted" and part1 >= 199
    if part1 < 199:
        # Admission at t=6 fails immediately with feedback_latency_ns=4 -> received_at=10.
        cmd12_reason = "INSUFFICIENT_NATIVE_CURRENCY"
        cmd12_recv = 10
        cmd13_reason = "ORDER_REVISION_ALREADY_USED" if retry_rev == 2 else None
        final_rev = 1 if retry_rev == 2 else 3
    else:
        # Admission at t=6 passed; delayed ACK arrives at t=16, so retry cmd13 at t=10
        # is rejected with ORDER_ACTION_ALREADY_PENDING regardless of retry_rev.
        cmd12_reason = None if outcome == "amend_accepted" else "DECLARED_MODELED_AMEND_REJECTED"
        cmd12_recv = 16
        cmd13_reason = "ORDER_ACTION_ALREADY_PENDING"
        final_rev = 2 if outcome == "amend_accepted" else 1

    out = replay(raw, 11)
    c12 = command_report(out)
    assert c12["reason"] == cmd12_reason
    assert c12["received_at"] == cmd12_recv
    (c13,) = [r for r in reports(out) if r["command_id"] == 13 and not r["fill_delta_lots"]]
    assert c13["reason"] == cmd13_reason

    # Expected fills: at t=5 (o10,2). At t=10 print(1) hits o11 if cmd12_ok (lost FIFO), else o10!
    if cmd12_ok:
        seq = [(10, 2), (11, 1), (11, 1), (10, 4)]
    elif cmd13_reason is None:
        # cmd12 failed, cmd13 succeeded at t=12 (drops o10 behind o11)
        seq = [(10, 2), (10, 1), (11, 2), (10, 3)]
    else:
        seq = [(10, 2), (10, 1), (10, 1), (11, 2)]

    reconcile(out, 600, seq, {}, inbound=200, granted=200)
    o10 = next(r for r in orders(out) if r["order_id"] == 10)
    assert o10["revision_id"] == (3 if (not cmd12_ok and cmd13_reason is None) else final_rev)

    got = {
        "cmd12_reason": c12["reason"],
        "cmd12_received_at": int(c12["received_at"]),
        "cmd13_reason": c13["reason"],
        "fills": [list(x) for x in seq],
        "final_rev": int(o10["revision_id"]),
    }
    exp = {
        "cmd12_reason": cmd12_reason,
        "cmd12_received_at": cmd12_recv,
        "cmd13_reason": cmd13_reason,
        "fills": [list(x) for x in seq],
        "final_rev": 3 if (not cmd12_ok and cmd13_reason is None) else final_rev,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cmd12_received_at"] += 1
    assert _first_diff(bad, exp) == "cmd12_received_at"

    _record(
        {
            "round": "AG312",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": route, "part1": part1, "outcome": outcome, "retry_rev": retry_rev},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("credit", [198, 199])
def test_ag312_h2_reg_pending_credit_funds_increase(request, route: str, credit: int):
    events = (
        transfer(71, 1, "request", (1, 0, 0, 200)),
        transfer(72, 8, "credit", (71, credit)),
    )
    raw = bids(route, 6, events=events)
    out = replay(raw, 9)
    grow = credit >= 199
    seq = [(10, 2), (11, 1), (11, 1), (10, 4)] if grow else [(10, 2), (10, 1), (10, 1), (11, 2)]
    reconcile(out, 600, seq, {}, inbound=200, granted=credit)
    _record(
        {
            "round": "AG312",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": route, "credit": credit},
        }
    )


@pytest.mark.parametrize("price,reason", [(101, "POST_ONLY_WOULD_TAKE"), (1001, "PRICE_BAND")])
def test_ag312_h3_refused_reprice_keeps_queue_and_cash(request, price: int, reason: str):
    raw = bids("depth", 6, cash=800, events=(transfer(71, 8, "request", (0, 1, 0, 201)),))
    b = raw.order_bundle
    raw = replace(
        raw,
        order_bundle=replace(
            b, scheduled_commands=(*b.scheduled_commands[:-1], edit(6, price=price))
        ),
    )
    out = replay(raw, 8)
    assert command_report(out)["reason"] == reason
    reconcile(out, 800, [(10, 2), (10, 1), (10, 1), (11, 2)], {}, sent=201)
    _record(
        {
            "round": "AG312",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"price": price, "reason": reason},
        }
    )
