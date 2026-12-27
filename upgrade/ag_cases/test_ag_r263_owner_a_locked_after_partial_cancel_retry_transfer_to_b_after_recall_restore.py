"""AG263 independent audit: Owner A is LOCKED after a partial fill; cancel the
remainder, retry the stale partial receipt (idempotent!), recall B, then recall
A's unencumbered balance and grant to B! Verify committed, working, treasury,
order_hold('A', 10), root_residual_count (0 vs +5), and allows_increase('A', 1)
is False across cold checkpoint/restore on CapitalController! Also run
test_inflight_shared_capital.competitor across side in (1, -1), owner in ('a','d'),
depth in (1, 4) with cold NativeFinancialStreamSessionV2 restore!

Tags: H1 [CONTROLLER], H2 [ENGINE], H3 [GUARD].
Seed: 20261263.
Route: CapitalController (controller-only) + test_inflight_shared_capital (SharedNettingV1).
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    CapitalResources,
    OrderCapitalReceipt,
)
from quantbt.contracts._shared import ContractError
from tests.q12116 import test_inflight_shared_capital as isc

SEED = 20261263


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def test_ag263_h1_h3_controller_lock_after_partial_cancel_retry_recall_transfer_restore():
    ctrl = CapitalController(("A", "B"), 100)
    r0 = CapitalResources(1, 100, 100, (("A", 0), ("B", 0)))
    ctrl.apply(
        (
            CapitalIntent("gA", "grant", "A", 60),
            CapitalIntent("gB", "grant", "B", 39),
            CapitalIntent("resA10", "reserve", "A", 50, order_id=10),
        ),
        expected_version=0,
        resources=r0,
    )
    ctrl.observe_order_receipt(OrderCapitalReceipt(1, "A", 10, "accepted", 50, 0))
    partial_rcpt = OrderCapitalReceipt(2, "A", 10, "partial", 30, 20)
    ctrl.observe_order_receipt(partial_rcpt)
    ctrl.apply((CapitalIntent("lockA", "lock", "A"),), expected_version=ctrl.view().version, resources=r0)

    # Cancel remainder of A's order 10 (working=0, committed=20)
    ctrl.observe_order_receipt(OrderCapitalReceipt(3, "A", 10, "canceled", 0, 20))
    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())

    # Retry stale partial receipt -> byte-identical checkpoint (idempotent!)
    snap = cold.checkpoint()
    cold.observe_order_receipt(partial_rcpt)
    assert cold.checkpoint() == snap

    hold_a = cold.order_hold("A", 10)
    assert hold_a.working == 0 and hold_a.committed == 20, hold_a

    # B recalls 19 on frontier_id=1 (budget remaining: 100 - 50 reserve - 19 recall = 31)
    (d_b,) = cold.apply((CapitalIntent("recB", "recall", "B", 19),), expected_version=cold.view().version, resources=r0)
    assert d_b.status == "ACCEPTED"
    # Attempting to recall 40 from A on the SAME exhausted frontier_id=1 returns WAIT (40 > 31 remaining!)
    (d_wait,) = cold.apply((CapitalIntent("recA_wait", "recall", "A", 40),), expected_version=cold.view().version, resources=r0)
    assert (d_wait.status, d_wait.reason) == ("WAIT", "RESOURCE_LIMIT")
    # Advance to fresh authoritative frontier_id=2: recall A's unencumbered 40 and grant to B!
    r1 = CapitalResources(2, 100, 100, (("A", 0), ("B", 0)))
    (d_a,) = cold.apply((CapitalIntent("recA", "recall", "A", 40),), expected_version=cold.view().version, resources=r1)
    assert d_a.status == "ACCEPTED"
    (d_g,) = cold.apply((CapitalIntent("gB2", "grant", "B", 40),), expected_version=cold.view().version, resources=r1)
    assert d_g.status == "ACCEPTED"

    v_eq = cold.view(authoritative_root_count=100)
    assert dict(v_eq.claims) == {"A": 20, "B": 60}
    assert v_eq.treasury == 20
    assert v_eq.root_residual_count == 0
    v_off = cold.view(authoritative_root_count=105)
    assert v_off.root_residual_count == 5

    # Stale frontier r0 (frontier_id=1) MUST fail with STALE_RESOURCE_FRONTIER leaving checkpoint byte-identical!
    snap_pre_stale = cold.checkpoint()
    with pytest.raises(ContractError, match="STALE_RESOURCE_FRONTIER"):
        cold.apply(
            (CapitalIntent("resA11_stale", "reserve", "A", 1, order_id=11),),
            expected_version=cold.view().version,
            resources=r0,
        )
    assert cold.checkpoint() == snap_pre_stale

    # Even with treasury == 20 > 0 on fresh frontier r1, locked A CANNOT increase!
    assert cold.allows_increase("A", 1) is False
    (d_blk,) = cold.apply(
        (CapitalIntent("resA11", "reserve", "A", 1, order_id=11),),
        expected_version=cold.view().version,
        resources=r1,
    )
    assert (d_blk.status, d_blk.reason) == ("REJECTED", "OWNER_LOCKED")
    # Negative comparator check
    assert dict(v_eq.claims) != {"A": 20, "B": 59}
    _record({
        "round": "AG263",
        "tag": "CONTROLLER+GUARD",
        "claims": dict(v_eq.claims),
        "treasury": v_eq.treasury,
        "residual_100": v_eq.root_residual_count,
        "residual_105": v_off.root_residual_count,
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("owner", ["a", "d"])
@pytest.mark.parametrize("depth", [1, 4])
def test_ag263_h2_engine_inflight_shared_capital_cold_restore(side: int, owner: str, depth: int):
    c = isc.c
    ref = c.scenario(side, 214, depth=depth).simulate()
    plan = isc.competitor(side, 20, owner, depth)
    actual = plan.simulate()
    got_f = [(r.order_id, r.signed_lots) for r in c.fills(actual)]
    assert got_f == [(10, 3 * side), (10, side), (20, 4 * side), (40, 2 * side), (50, -depth * side)]
    rejected, = [r for r in actual.receipts if r.order_id == 80]
    assert rejected.report.kind == "Rejected"
    assert c.reserved_after(actual, 22) == 0
    exp_wallet = {(0, 1): (194 - 20 * depth - round(c.Fraction((100 - side * 20) * depth, 100)), 0)}
    assert c.wallets(actual) == exp_wallet
    assert c.fills(actual)[-1].portions == c.fills(ref)[-1].portions

    with c.Stream(plan.financial_request) as session:
        while (view := session.advance_orders()) is not None:
            session.submit_orders(())
            if view.received_at == 25:
                pkt = session.checkpoint(caller_schema="owners.v1", caller_state=b"ag263")
                break
        else:
            pytest.fail("missing funding/IOC receipt frontier")
    cold, state = c.Stream.restore(plan.financial_request, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema="owners.v1")
    with cold:
        assert state == b"ag263"
        c._advance(cold)
        restored = plan.reconcile(cold.result(finalize=True), expected_plan_identity=plan.identity)
    assert restored.receipts == actual.receipts
    assert restored.funding == actual.funding
    _record({"round": "AG263", "tag": "ENGINE", "side": side, "owner": owner, "depth": depth, "fills": len(got_f)})
