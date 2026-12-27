"""AG197 independent audit: Symbol A exits then re-enters universe BEFORE cancel ACK
for order 10 arrives. Strategy submits NEW intent (same owner 'trend', different
order_id=12) while cancel ACK for 10 is still in-flight, THEN ACK for 10 arrives.
Also checks idempotent duplicate replay (same ID + payload) and conflicting payload
rejection (DUPLICATE_RECEIPT_CONFLICT) + cold CapitalController.restore.

Seed: 20261197.
Route: CapitalController (controller-only state machine; explicitly separate from
       venue execution) + exact integer hold/claim/treasury ledger.
Timeline:
  v0: grant 100 to 'trend' (treasury 0, claims {'trend': 100}).
  f2: reserve order 10 (4 lots * 22 = 88), accepted.
  f3: partial fill order 10 (3 filled -> margin 66, 1 working hold 22).
  f4: cancel for order 10 requested (pending_owner=('trend',)), ACK NOT yet received.
      A re-enters -> reserve NEW order 12 (1 lot * 22 = 22) -> holds {10: 22, 12: 22}??
      Wait: claim 100 - margin 66 - hold(10)=22 = 12 free! So use grant=120!
      With grant=120: 120 - 66 - 22 = 32 free >= 22! Order 12 fits!
  f5: cancel ACK for order 10 arrives -> ONLY ('trend', 10) released; ('trend', 12): 22 stays!
      allows_increase('trend', 32) == True, allows_increase('trend', 33) == False.

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1: While cancel ACK for 10 is pending, both holds {('trend', 10): 22, ('trend', 12): 22}
  coexist independently; recall is WAIT (PENDING_OWNER_RECEIPT).
- H2: When cancel ACK for 10 arrives, ONLY ('trend', 10) is cleared; ('trend', 12): 22
  remains intact; free headroom is exact 120 - 66 - 22 = 32 (not 54, not 10).
- H3: Replaying exact cancel receipt (same report_id & payload) after cold restore is
  a bit-identical no-op; replaying same report_id with conflicting payload raises
  ContractError('DUPLICATE_RECEIPT_CONFLICT'); real-output mutation fails AssertionError.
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

SEED = 20261197
OWNER = "trend"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _res(frontier: int, *, avail: int, headroom: int, margin: int, pending: tuple[str, ...] = ()):
    return CapitalResources(frontier, avail, headroom, ((OWNER, margin),), pending_owner=pending)


def _apply(ctrl: CapitalController, intent: CapitalIntent, resources: CapitalResources):
    (dec,) = ctrl.apply((intent,), expected_version=ctrl.view().version, resources=resources)
    return dec


def _assert_state(ctrl: CapitalController, *, exp_holds: dict, exp_claims: dict, exp_treasury: int):
    v = ctrl.view()
    assert dict(v.holds) == exp_holds, (dict(v.holds), exp_holds)
    assert dict(v.claims) == exp_claims, (dict(v.claims), exp_claims)
    assert v.treasury == exp_treasury, (v.treasury, exp_treasury)


def test_ag197_h1_h2_h3_reentry_before_cancel_ack_overlap_replay_and_conflict():
    ctrl = CapitalController((OWNER,), 120)
    g = _apply(ctrl, CapitalIntent("grant-1", "grant", OWNER, 120), _res(1, avail=120, headroom=120, margin=0))
    assert (g.status, g.accepted_count) == ("ACCEPTED", 120)

    # Order 10: 4 lots * 22 = 88 reserved, accepted, then 3 filled (66 margin, 22 working hold)
    r10 = _apply(ctrl, CapitalIntent("res-10", "reserve", OWNER, 88, order_id=10), _res(2, avail=120, headroom=120, margin=0))
    assert (r10.status, r10.accepted_count) == ("ACCEPTED", 88)
    ctrl.observe_order_receipt(OrderCapitalReceipt(1001, OWNER, 10, "accepted", 88, 0))
    ctrl.observe_order_receipt(OrderCapitalReceipt(1002, OWNER, 10, "partial", 22, 66))
    _assert_state(ctrl, exp_holds={(OWNER, 10): 22}, exp_claims={OWNER: 120}, exp_treasury=0)

    # A exits (cancel 10 in-flight -> pending_owner), recall waits; A re-enters with new order_id=12
    pending_r = _res(3, avail=54, headroom=54, margin=66, pending=(OWNER,))
    wait_dec = _apply(ctrl, CapitalIntent("rec-wait", "recall", OWNER, 10, allow_partial=True), pending_r)
    assert (wait_dec.status, wait_dec.reason, wait_dec.accepted_count) == ("WAIT", "PENDING_OWNER_RECEIPT", 0)

    r12 = _apply(ctrl, CapitalIntent("res-12", "reserve", OWNER, 22, order_id=12), pending_r)
    assert (r12.status, r12.accepted_count) == ("ACCEPTED", 22)
    ctrl.observe_order_receipt(OrderCapitalReceipt(2001, OWNER, 12, "accepted", 22, 0))
    _assert_state(ctrl, exp_holds={(OWNER, 10): 22, (OWNER, 12): 22}, exp_claims={OWNER: 120}, exp_treasury=0)

    # Free headroom before cancel ACK: 120 - 66 - 22 - 22 = 10
    assert ctrl.allows_increase(OWNER, 10, resources=pending_r)
    assert not ctrl.allows_increase(OWNER, 11, resources=pending_r)

    # Cold checkpoint before cancel ACK arrives
    pkt_pre = ctrl.checkpoint()
    cold = CapitalController.restore(pkt_pre, expected_sha256=sha256(pkt_pre).hexdigest())
    assert cold.checkpoint() == pkt_pre

    # Late cancel ACK for order 10 arrives on BOTH live and cold controllers
    ack_10 = OrderCapitalReceipt(1003, OWNER, 10, "canceled", 0, 66)
    cleared_r = _res(4, avail=54, headroom=54, margin=66)
    for c in (ctrl, cold):
        c.observe_order_receipt(ack_10)
        _assert_state(c, exp_holds={(OWNER, 12): 22}, exp_claims={OWNER: 120}, exp_treasury=0)
        # Exact free headroom after releasing ONLY order 10: 120 - 66 - 22 = 32
        assert c.allows_increase(OWNER, 32, resources=cleared_r)
        assert not c.allows_increase(OWNER, 33, resources=cleared_r)

        # Idempotent exact duplicate replay
        snap = c.checkpoint()
        c.observe_order_receipt(ack_10)
        assert c.checkpoint() == snap

        # Conflicting payload on same report_id rejected!
        with pytest.raises(ContractError, match="DUPLICATE_RECEIPT_CONFLICT"):
            c.observe_order_receipt(OrderCapitalReceipt(1003, OWNER, 10, "canceled", 0, 65))
        assert c.checkpoint() == snap

        # Conflicting order_id for same report_id rejected!
        with pytest.raises(ContractError, match="DUPLICATE_RECEIPT_CONFLICT"):
            c.observe_order_receipt(OrderCapitalReceipt(1003, OWNER, 12, "canceled", 0, 66))
        assert c.checkpoint() == snap

    # Negative check on real output through SAME comparator
    with pytest.raises(AssertionError):
        _assert_state(cold, exp_holds={}, exp_claims={OWNER: 120}, exp_treasury=0)

    _record({
        "round": "AG197",
        "route": "CapitalController_controller_only",
        "holds_pre_ack": {"10": 22, "12": 22},
        "holds_post_ack": {"12": 22},
        "free_pre_ack": 10,
        "free_post_ack": 32,
    })
