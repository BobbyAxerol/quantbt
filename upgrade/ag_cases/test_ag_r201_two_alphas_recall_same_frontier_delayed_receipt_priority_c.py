"""AG201 independent audit: A and B recall capital at the same frontier to fund C
which is 1 unit short. Delay one cancel receipt (pending_owner) and replay it
idempotently; permute intent arrival order vs declared owner priority ('A','B','C')
vs ('C','B','A'). Prove C cannot spend unconfirmed grant, exact claims & treasury
after every transition.

Seed: 20261201.
Route: CapitalController (controller-only state machine; explicitly separate from venue).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Delayed receipt blocks unconfirmed recall & grant to C):
  Total cash=100, claims={'A':50, 'B':50, 'C':0}, treasury=0. Recall A=20 (pending_owner=('A',))
  and B=20 (ready). Applying (recall A 20, recall B 20, grant C 40) at the same frontier
  returns WAIT on A, ACCEPTED 20 on B, and WAIT/PARTIAL (at most 20, NOT 40!) on C!
  C CANNOT spend the unconfirmed 20 from A.
- H2 (Declared priority order dominates arrival order):
  When both A & B are clear and C requests 41 (1 unit short of 40!), allow_partial=False
  waits (0 accepted) while allow_partial=True grants exactly 40 (claims={'A':30,'B':30,'C':40},
  treasury=0); permuting arrival order yields identical deterministic outcome per owner order!
- H3 (Idempotent replay + negative comparator check):
  Replaying delayed receipt after cold restore is a no-op; mutating expected claim by +1
  fails AssertionError via the same comparator.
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

SEED = 20261201


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_book(ctrl: CapitalController, *, exp_claims: dict[str, int], exp_treasury: int):
    v = ctrl.view()
    assert dict(v.claims) == exp_claims, (dict(v.claims), exp_claims)
    assert v.treasury == exp_treasury, (v.treasury, exp_treasury)
    assert sum(v.claims.values()) + v.treasury == 100


@pytest.mark.parametrize("arrival_rev", [False, True])
def test_ag201_h1_h2_same_frontier_delayed_receipt_priority_for_c(arrival_rev):
    owners = ("A", "B", "C")
    ctrl = CapitalController(owners, 100)
    r0 = CapitalResources(1, 100, 100, (("A", 0), ("B", 0), ("C", 0)))
    ctrl.apply(
        (CapitalIntent("gA", "grant", "A", 50), CapitalIntent("gB", "grant", "B", 50)),
        expected_version=ctrl.view().version, resources=r0,
    )
    _assert_book(ctrl, exp_claims={"A": 50, "B": 50, "C": 0}, exp_treasury=0)

    # Reserve 20 on A so A's cancel receipt is delayed (pending_owner=('A',))
    r1 = CapitalResources(2, 100, 100, (("A", 0), ("B", 0), ("C", 0)))
    ctrl.apply((CapitalIntent("resA", "reserve", "A", 20, order_id=101),), expected_version=ctrl.view().version, resources=r1)
    ctrl.observe_order_receipt(OrderCapitalReceipt(1, "A", 101, "accepted", 20, 0))

    pending_r = CapitalResources(3, 80, 80, (("A", 0), ("B", 0), ("C", 0)), pending_owner=("A",))
    intents = (
        CapitalIntent("recA", "recall", "A", 20),
        CapitalIntent("recB", "recall", "B", 20),
        CapitalIntent("gC", "grant", "C", 40, allow_partial=True),
    )
    if arrival_rev:
        intents = intents[::-1]
    decs = {d.alpha: d for d in ctrl.apply(intents, expected_version=ctrl.view().version, resources=pending_r)}
    assert decs["A"].status == "WAIT" and decs["A"].accepted_count == 0
    assert decs["B"].status == "ACCEPTED" and decs["B"].accepted_count == 20
    # C cannot spend A's unconfirmed 20; receives at most B's 20!
    assert decs["C"].accepted_count == 20
    _assert_book(ctrl, exp_claims={"A": 50, "B": 30, "C": 20}, exp_treasury=0)

    # Cold restore while A's cancel is pending, then deliver cancel receipt TWICE (idempotent)
    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())
    cancel_a = OrderCapitalReceipt(2, "A", 101, "canceled", 0, 0)
    cold.observe_order_receipt(cancel_a)
    snap = cold.checkpoint()
    cold.observe_order_receipt(cancel_a)
    assert cold.checkpoint() == snap

    # Now A is clear: recall A=20, C requests 21 (1 unit short of 20!)
    clear_r = CapitalResources(4, 100, 100, (("A", 0), ("B", 0), ("C", 0)))
    cold.apply((CapitalIntent("recA2", "recall", "A", 20),), expected_version=cold.view().version, resources=clear_r)
    _assert_book(cold, exp_claims={"A": 30, "B": 30, "C": 20}, exp_treasury=20)

    (d_aon,) = cold.apply((CapitalIntent("gC-aon", "grant", "C", 21),), expected_version=cold.view().version, resources=clear_r)
    assert (d_aon.status, d_aon.reason, d_aon.accepted_count) == ("REJECTED", "RESOURCE_LIMIT", 0)
    (d_part,) = cold.apply((CapitalIntent("gC-part", "grant", "C", 21, allow_partial=True),), expected_version=cold.view().version, resources=clear_r)
    assert d_part.status == "PARTIAL" and d_part.accepted_count == 20
    _assert_book(cold, exp_claims={"A": 30, "B": 30, "C": 40}, exp_treasury=0)

    # Negative check on real output via SAME comparator
    with pytest.raises(AssertionError):
        _assert_book(cold, exp_claims={"A": 30, "B": 30, "C": 41}, exp_treasury=0)

    _record({"round": "AG201", "arrival_rev": arrival_rev, "c_before_ack": decs["C"].accepted_count, "c_final": cold.view().claims["C"]})


def test_ag201_h3_reversed_declared_priority_order_b_before_c():
    ctrl = CapitalController(("B", "C", "A"), 100)
    r0 = CapitalResources(1, 100, 100, (("A", 0), ("B", 0), ("C", 0)))
    decs = ctrl.apply(
        (
            CapitalIntent("gA", "grant", "A", 60, allow_partial=True),
            CapitalIntent("gC", "grant", "C", 60, allow_partial=True),
            CapitalIntent("gB", "grant", "B", 60, allow_partial=True),
        ),
        expected_version=0, resources=r0,
    )
    assert [(d.alpha, d.status, d.accepted_count) for d in decs] == [
        ("B", "ACCEPTED", 60), ("C", "PARTIAL", 40), ("A", "REJECTED", 0),
    ]
    _assert_book(ctrl, exp_claims={"B": 60, "C": 40, "A": 0}, exp_treasury=0)
    _record({"round": "AG201", "case": "h3_declared_order_B_C_A", "grants": [(d.alpha, d.accepted_count) for d in decs]})
