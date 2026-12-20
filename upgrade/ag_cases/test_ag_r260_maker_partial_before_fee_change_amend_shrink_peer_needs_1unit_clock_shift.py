"""AG260 independent audit: Partial maker fill BEFORE fee schedule change
(rev 1 fee=3 -> rev 2 fee=1) with separate effective_at vs available_at clocks,
explicit size-shrinking AMEND at schedule available_at releasing reserve so a
peer order needing exact 1 unit can proceed (vs cash-1 insufficient control &
omit-peer control), and ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED guard!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261260.
Route: NativeFinancialStreamSessionV2 via tests.q12116.test_fee_schedule_maker_clock.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_fee_schedule_maker_clock import tape
from tests.q12116.test_spot_liability_frontier import replay
from tests.q12116.test_working_spot_transfers import transfer

SEED = 20261260


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _check_money(out, exp_seq: list[tuple[int, int, int, int]], *, cash: int, held: int = 0, sent: int = 0):
    assert fills(out) == [(oid, 100, n) for oid, _, n, _ in exp_seq]
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(int(r["economic_at"]), int(r["received_at"])) for r in rows] == [(t, t + 4) for _, t, _, _ in exp_seq]
    count = sum(n for _, _, n, _ in exp_seq)
    exp_fees = [(0, f) for _, _, _, f in exp_seq]
    got_fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
    assert got_fees == exp_fees, (got_fees, exp_fees)
    native = out.native.order_execution
    assert native.report_fee_counts.tolist() == [f for _, _, _, f in exp_seq]
    assert int(native.fee_volume_counts.sum()) == 100 * count
    w = balances(out)
    assert w[(0, 0)][:2] == (cash - count * 100 - sum(f for _, f in exp_fees) - held - sent, held)
    assert w[(0, 1)][:2] == (count, 0)


@pytest.mark.parametrize("effective,available", [(7, 8), (8, 7), (8, 8), (8, 10)])
@pytest.mark.parametrize("cash", [204, 205, 206])
@pytest.mark.parametrize("with_transfer", [True, False], ids=["peer_needs_1unit", "control_no_peer"])
def test_ag260_h1_partial_maker_clock_shift_and_peer_1unit_demand(
    effective: int, available: int, cash: int, with_transfer: bool
):
    raw = tape(changes=((effective, available, 1),), cash=cash, prints=((9, 9, 2),))
    if with_transfer:
        raw = replace(
            raw,
            accounts=(0, 1),
            opening_balances=(*raw.opening_balances, (1, 0, (1000, 0, 0, 0, 0, 0, 0))),
            carry_bundle=CarryBundle((transfer(71, 8, "request", (0, 1, 0, 1)),)),
        )
    out = replay(raw, 7)
    ready = 9 >= max(effective, available)
    sent = 1 if with_transfer else 0
    enough = (cash - 103 - sent) >= (101 if ready else 103)
    exp = [(10, 5, 1, 3)] + ([(10, 9, 1, 1 if ready else 3)] if (ready and enough) else [])
    _check_money(out, exp, cash=cash, held=0, sent=sent)
    if ready and not enough:
        assert any(r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out))
    with pytest.raises(AssertionError):
        _check_money(out, [(10, 5, 1, 99)], cash=cash, held=0, sent=sent)
    _record({
        "round": "AG260",
        "tag": "ENGINE",
        "effective": effective,
        "available": available,
        "cash": cash,
        "with_transfer": with_transfer,
        "fills": len(exp),
    })


@pytest.mark.parametrize("cash", [204, 205])
@pytest.mark.parametrize("peer_cid,peer_at,exp_peer_admitted", [
    (11, 8, False),  # Same t=8, cid 11 < shrink cid 20 -> rejected before shrink releases 101
    (21, 9, True),   # After shrink at t=8 -> peer reserves released 101 cleanly!
])
def test_ag260_h2_amend_shrink_at_schedule_available_releases_reserve_for_peer(
    cash: int, peer_cid: int, peer_at: int, exp_peer_admitted: bool
):
    # Maker budget=204 (quote_fee_inclusive) at t=2; shrink at t=8 (when rev-2 fee=1 is available)
    # to demand_count=103 releases 101 reserve so a subsequent peer order (1@100, fee=1 -> 101)
    # can reserve the exact released cash!
    raw = tape(changes=((7, 8, 1),), budget=204, partial=False, cash=cash, prints=((9, 9, 2),))
    b = raw.order_bundle
    shrink = place(20, 8, action="amend", order_id=10, revision_id=2, demand_unit="quote_fee_inclusive", demand_count=103, price_ticks=100)
    peer = place(peer_cid, peer_at, price=100, lots=1, post_only=True)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, shrink, peer)))
    out = replay(raw, 7)
    got_f = fills(out)
    got_fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
    assert got_f == [(10, 100, 1)], got_f
    assert got_fees == [(0, 1)], got_fees
    w0 = balances(out)[(0, 0)][:2]
    if exp_peer_admitted:
        assert w0 == (cash - 101 - 101, 101), (cash, w0)
    else:
        assert w0 == (cash - 101, 0), (cash, w0)
        assert any(r["order_id"] == peer_cid and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out))
    assert int(orders(out)[0]["working"]) == 2
    _record({
        "round": "AG260",
        "tag": "ENGINE",
        "case": "amend_shrink_peer_reserve",
        "cash": cash,
        "peer_cid": peer_cid,
        "peer_at": peer_at,
        "admitted": exp_peer_admitted,
        "bal0": list(w0),
    })


def test_ag260_h3_guard_demand_unit_change_refused():
    raw = tape(changes=((7, 8, 1),), budget=204, partial=False, prints=((9, 9, 2),))
    bu = raw.order_bundle
    bad_u = place(20, 6, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=1, price_ticks=100)
    out = replay(replace(raw, order_bundle=replace(bu, scheduled_commands=(*bu.scheduled_commands, bad_u))), 7)
    assert any(r["reason"] == "ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED" for r in reports(out))
    _check_money(out, [(10, 9, 1, 1)], cash=600, held=101, sent=0)
    _record({"round": "AG260", "tag": "GUARD", "reason": "ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED"})
