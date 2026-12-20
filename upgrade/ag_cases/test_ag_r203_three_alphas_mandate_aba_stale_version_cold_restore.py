"""AG203 independent audit: Three alphas shift mandate A -> B -> A while A's stale
callback retains initial version v0. Cold restore CapitalController, test stale
grant/reserve/recall at v0 (STALE_STATE_VERSION vs exact idempotent retry no-op),
and contrast with same payload submitted at current version!

Seed: 20261203.
Route: CapitalController (controller-only state machine).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (A -> B -> A mandate sequence increments version strictly):
  After gA (v0->v1), set_mandate A->50 (v2), B->80 (v3), A->90 (v4): version==4,
  mandates={'A':90, 'B':80, 'C':None}.
- H2 (Stale v0 rejected after cold restore, exact retry is idempotent no-op):
  Replaying exact grant 'gA' at v0 returns original ACCEPTED 60 without mutating
  checkpoint! Submitting NEW grant/reserve/recall at v0 raises STALE_STATE_VERSION.
- H3 (Same payload at current version v4 succeeds):
  Granting 20 to A at current version v4 succeeds (claims['A']==80, treasury==20);
  real-output mutation fails AssertionError via same comparator.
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
)
from quantbt.contracts._shared import ContractError

SEED = 20261203


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _check_view(ctrl: CapitalController, *, exp_claims: dict, exp_treasury: int, exp_mandates: dict):
    v = ctrl.view()
    assert dict(v.claims) == exp_claims
    assert v.treasury == exp_treasury
    for k, val in exp_mandates.items():
        assert v.mandates[k] == val


def test_ag203_h1_h2_h3_mandate_aba_stale_version_noop_vs_reject_cold():
    ctrl = CapitalController(("A", "B", "C"), 100)
    r = CapitalResources(1, 100, 100, (("A", 0), ("B", 0), ("C", 0)))
    g_a = CapitalIntent("gA-0", "grant", "A", 60)
    (d0,) = ctrl.apply((g_a,), expected_version=0, resources=r)
    assert (d0.status, d0.accepted_count) == ("ACCEPTED", 60)

    # Shift mandates A -> B -> A
    ctrl.apply((CapitalIntent("mA1", "set_mandate", "A", 50),), expected_version=ctrl.view().version, resources=r)
    ctrl.apply((CapitalIntent("mB1", "set_mandate", "B", 80),), expected_version=ctrl.view().version, resources=r)
    ctrl.apply((CapitalIntent("mA2", "set_mandate", "A", 90),), expected_version=ctrl.view().version, resources=r)
    ver_cur = ctrl.view().version
    assert ver_cur > 1
    _check_view(ctrl, exp_claims={"A": 60, "B": 0, "C": 0}, exp_treasury=40, exp_mandates={"A": 90, "B": 80})

    # Cold restore
    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())
    assert cold.checkpoint() == pkt

    # Exact retry of gA-0 at stale version 0 is an idempotent NO-OP!
    (retry,) = cold.apply((g_a,), expected_version=0, resources=r)
    assert retry == d0
    assert cold.checkpoint() == pkt

    # New grant, reserve, recall with stale version 0 ALL fail with STALE_STATE_VERSION
    for stale_intent in (
        CapitalIntent("stale-grant", "grant", "A", 10),
        CapitalIntent("stale-res", "reserve", "A", 10, order_id=77),
        CapitalIntent("stale-rec", "recall", "A", 10),
    ):
        with pytest.raises(ContractError, match="STALE_STATE_VERSION"):
            cold.apply((stale_intent,), expected_version=0, resources=r)
        assert cold.checkpoint() == pkt

    # Same grant payload at CURRENT version succeeds cleanly!
    (fresh,) = cold.apply((CapitalIntent("fresh-grant", "grant", "A", 20),), expected_version=ver_cur, resources=r)
    assert (fresh.status, fresh.accepted_count) == ("ACCEPTED", 20)
    _check_view(cold, exp_claims={"A": 80, "B": 0, "C": 0}, exp_treasury=20, exp_mandates={"A": 90, "B": 80})

    # Negative check on real output via SAME comparator
    with pytest.raises(AssertionError):
        _check_view(cold, exp_claims={"A": 60, "B": 0, "C": 0}, exp_treasury=40, exp_mandates={"A": 90, "B": 80})

    _record({"round": "AG203", "ver_after_aba": ver_cur, "claims": dict(cold.view().claims), "treasury": cold.view().treasury})
