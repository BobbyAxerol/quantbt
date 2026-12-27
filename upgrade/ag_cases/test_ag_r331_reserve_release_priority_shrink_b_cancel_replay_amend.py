"""AG331 independent audit: Reserve release priority — two orders hold the same
base currency. Order A (`#10`) shrinks `4->2` effective `t=7` (ACK delayed until
`t=12`). Peer B (`#14` / `#15`) tries to spend the freed base at `t=8`, then B
cancels (`t=9` if `gtc`), and A re-sends old `revision_id=2` (must reject with
`ORDER_REVISION_ALREADY_USED`) vs fresh `revision_id=3` (`t=10`), proving
exactly-once release across cold restore and single-field mutation on real `got`.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): other in (False, True), b_tif in (gtc, ioc),
    retry_rev in (2, 3), cut in (7, 10).
    Verifies exact single release, old revision rejection vs fresh revision,
    fills, balances, NAV, cold restore parity, and real-`got` mutation.
  - H2 [regression, ENGINE] (4 cases): unfilled part of other symbol returns to
    wallet (`action in (cancel, shrink)`, `fee in (0, 1)`, `cut=7`).
  - H3 [new, GUARD] (2 cases): `action="reject"` (`fee in (0, 1)`) keeps full
    4-lot hold intact with `INSUFFICIENT_NATIVE_CURRENCY`.

Seed: 20261331.
Route: native Q121 spot depth + reserve release + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as depth_request
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import charged, trade
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_reserve_release_priority import LEVELS, scenario, settled, wallet

SEED = 20261331


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "retry_reason", "a_final_rev", "wallet_base", "wallet_quote", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("b_tif", ["gtc", "ioc"])
@pytest.mark.parametrize("retry_rev", [2, 3])
@pytest.mark.parametrize("cut", [7, 10])
def test_ag331_h1_shrink_release_b_cancel_and_replay_amend_restore(
    request, other: bool, b_tif: str, retry_rev: int, cut: int
):
    # A (#10, 4 lots @ 102) shrinks to 2 at t=5 (effective t=7, ACK delayed to t=12).
    # B (#15, 2 lots @ 102 if gtc else @ 100 ioc) arrives at t=8 using freed base.
    # If gtc, B cancels at t=9 (effective t=11).
    # A re-sends amend (to 2 lots) at t=10 (effective t=12) with retry_rev (2 or 3).
    holder = place(10, 2, lots=4, side=-1, price=102, post_only=True)
    shrink = place(
        13, 5, action="amend", order_id=10, revision_id=2,
        demand_unit="lots", demand_count=2, price_ticks=102,
    )
    b_cmd = place(
        15, 8, lots=2, side=-1,
        price=102 if b_tif == "gtc" else 100,
        tif=b_tif,
    )
    replay_amend = place(
        16, 10, action="amend", order_id=10, revision_id=retry_rev,
        demand_unit="lots", demand_count=1 if retry_rev == 3 else 2, price_ticks=102,
    )
    cmds = [holder, shrink, b_cmd]
    if b_tif == "gtc":
        cmds.append(place(17, 9, action="cancel", order_id=15))
    cmds.append(replay_amend)
    events = [book_event(1, 1, levels=LEVELS), trade(2, 13, 1, 20)]
    raw = charged(depth_request(events, cmds, feedback_latency=5), 1, 0, opening=4)
    b = raw.order_bundle
    b = replace(b, profile=replace(b.profile, cancel_latency_ns=2, amend_latency_ns=2))
    if other:
        alt = replace(
            book_event(51, 1, levels=LEVELS),
            source_id=72, source_sequence=1, sequence=1, symbol=1,
        )
        cmds[0] = replace(holder, command=replace(holder.command, symbol=1))
        b = replace(
            b,
            instruments=(*b.instruments, replace(b.instruments[0], symbol=1)),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=(events[0], alt, *events[1:])),
        )
    raw = replace(raw, order_bundle=b)

    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    assert reports(cold) == reports(warm)
    assert balances(cold) == balances(warm)

    r16, = [r for r in reports(cold) if r["command_id"] == 16 and not r["fill_delta_lots"]]
    r13, = [r for r in reports(cold) if r["command_id"] == 13 and not r["fill_delta_lots"]]
    assert (r13["economic_at"], r13["received_at"]) == (7, 12)
    exp_retry_reason = "ORDER_REVISION_ALREADY_USED" if retry_rev == 2 else None
    assert r16["reason"] == exp_retry_reason

    base_free, base_held = wallet(cold, 0, 1)
    quote_free, quote_held = wallet(cold, 0, 0)

    got = {
        "fills": [list(x) for x in fills(cold)],
        "retry_reason": r16["reason"],
        "a_final_rev": int(max(r["revision_id"] for r in reports(cold) if r["order_id"] == 10)),
        "wallet_base": [int(base_free), int(base_held)],
        "wallet_quote": int(quote_free + quote_held),
        "nav": int(cold.nav),
    }
    exp = {
        "fills": [],
        "retry_reason": exp_retry_reason,
        "a_final_rev": 2 if retry_rev == 2 else 3,
        "wallet_base": [2, 2] if retry_rev == 2 else [3, 1],
        "wallet_quote": 20000,
        "nav": 20400,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["wallet_base"] = [got["wallet_base"][0] + 1, got["wallet_base"][1] - 1]
    assert _first_diff(bad, exp) == "wallet_base"

    _record(
        {
            "round": "AG331",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"other": other, "b_tif": b_tif, "retry_rev": retry_rev, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("action", ["cancel", "shrink"])
@pytest.mark.parametrize("fee", [0, 1])
def test_ag331_h2_reg_unfilled_other_symbol_returns(request, action: str, fee: int):
    raw = scenario(action, other=True, fee=fee)
    b = raw.order_bundle
    depth = b.liquidity_bundle
    e1, e2, last = depth.events
    first = replace(trade(2, 4, 1, 2), event_id=52, source_id=72, trade_id=52, symbol=1, price_ticks=102)
    raw = replace(raw, order_bundle=replace(b, liquidity_bundle=replace(depth, events=(e1, e2, first, last))))
    full = _audited(raw, 20)
    unit = 1 + fee
    reserved = {"cancel": 0, "shrink": 1}[action] * unit
    net = 4 + 3 * unit - reserved - fee
    out = restart(_audited(raw, 7), full)
    assert fills(out) == [(10, 102, 1), (12, 101, net)]
    assert wallet(out, 0, 1) == (0, reserved)
    _record(
        {
            "round": "AG331",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"action": action, "fee": fee},
        }
    )


@pytest.mark.parametrize("fee", [0, 1])
def test_ag331_h3_rejected_amend_keeps_full_hold(request, fee: int):
    raw = scenario("reject", fee=fee)
    full = _audited(raw, 20)
    out = _simulate(full)
    settled(out, "reject", fee, False)
    _record(
        {
            "round": "AG331",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"fee": fee},
        }
    )
