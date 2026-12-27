"""AG202 independent audit: Lock alpha A between partial fill (3/5 lots) and an
increase request. Deliver a late fill (+1 lot) for the already-working order,
then cancel the remaining 1 lot. Verify increase blocked, reduce & cancel
allowed, late fill attributed to A, and ONLY actual remaining working hold
(1 lot * 20 = 20) is released!

Seed: 20261202.
Route: CapitalController (controller-only; explicitly separate from venue execution).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Lock blocks increase while permitting reduce/cancel):
  Claim=120, order 50 reserves 5*20=100, partial fills 3 (working=40, committed=60).
  After lock('A'): allows_increase('A', 1, reduce_only=False) == False,
  allows_increase('A', 1, reduce_only=True) == True.
- H2 (Late fill attributed to A, updates working 40->20, committed 60->80):
  Even while locked, late fill receipt (+1 lot) updates hold to exact 20 (NOT 40!),
  committed=80, free claim=20 (still blocked for new risk!).
- H3 (Cancel releases ONLY actual remaining working hold=20):
  After cancel ACK, holds=={}, claims={'A': 120}, unlock('A') restores exact
  free headroom = 120 - 80 = 40 (NOT 100, NOT 20!). Real-output mutation fails AssertionError.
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

SEED = 20261202


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _check_holds(ctrl: CapitalController, *, exp_holds: dict, exp_claims: dict):
    v = ctrl.view()
    assert dict(v.holds) == exp_holds, (dict(v.holds), exp_holds)
    assert dict(v.claims) == exp_claims, (dict(v.claims), exp_claims)


def test_ag202_h1_h2_h3_lock_mid_partial_late_fill_and_exact_cancel_release():
    ctrl = CapitalController(("A",), 120)
    r0 = CapitalResources(1, 120, 120, (("A", 0),))
    ctrl.apply((CapitalIntent("gA", "grant", "A", 120),), expected_version=0, resources=r0)

    # Order 50: 5 lots * 20 = 100 reserved, accepted, partial 3 filled (working=40, committed=60)
    ctrl.apply((CapitalIntent("res50", "reserve", "A", 100, order_id=50),), expected_version=ctrl.view().version, resources=r0)
    ctrl.observe_order_receipt(OrderCapitalReceipt(1, "A", 50, "accepted", 100, 0))
    ctrl.observe_order_receipt(OrderCapitalReceipt(2, "A", 50, "partial", 40, 60))
    _check_holds(ctrl, exp_holds={("A", 50): 40}, exp_claims={"A": 120})

    # Lock A mid-partial
    r_part = CapitalResources(2, 60, 60, (("A", 60),))
    ctrl.apply((CapitalIntent("lk", "lock", "A"),), expected_version=ctrl.view().version, resources=r_part)
    assert not ctrl.allows_increase("A", 1, resources=r_part, reduce_only=False)
    assert ctrl.allows_increase("A", 1, resources=r_part, reduce_only=True)

    # Late fill (+1 lot -> working=20, committed=80) arrives while locked!
    ctrl.observe_order_receipt(OrderCapitalReceipt(3, "A", 50, "partial", 20, 80))
    _check_holds(ctrl, exp_holds={("A", 50): 20}, exp_claims={"A": 120})
    r_late = CapitalResources(3, 40, 40, (("A", 80),))
    assert not ctrl.allows_increase("A", 1, resources=r_late, reduce_only=False)
    assert ctrl.allows_increase("A", 1, resources=r_late, reduce_only=True)

    # Cancel remaining 1 lot -> ONLY working=20 released; committed=80 remains!
    ctrl.observe_order_receipt(OrderCapitalReceipt(4, "A", 50, "canceled", 0, 80))
    _check_holds(ctrl, exp_holds={}, exp_claims={"A": 120})

    # Cold restore then unlock -> exact free headroom = 120 - 80 = 40
    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())
    cold.apply((CapitalIntent("unlk", "unlock", "A"),), expected_version=cold.view().version, resources=r_late)
    assert cold.allows_increase("A", 40, resources=r_late, reduce_only=False)
    assert not cold.allows_increase("A", 41, resources=r_late, reduce_only=False)

    # Negative check on real output through SAME comparator
    with pytest.raises(AssertionError):
        _check_holds(cold, exp_holds={("A", 50): 20}, exp_claims={"A": 120})

    _record({"round": "AG202", "late_hold": 20, "committed_final": 80, "free_after_unlock": 40})
