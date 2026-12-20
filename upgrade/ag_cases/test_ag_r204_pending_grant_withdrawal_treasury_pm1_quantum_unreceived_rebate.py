"""AG204 independent audit: While C waits for capital, a confirmed external
withdrawal hits free treasury at (free - 1, free, free + 1) while a rebate is
still unreceived. Verify deficit (-1), grant block, funded claims untouched,
rebate arrival restoring grant capacity, and strict separation of external
cashflow from PnL.

Seed: 20261204.
Route: CapitalController (controller-only state machine).

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Opening=1000, funded claim A=900 -> free treasury=100):
  wd=99  -> treasury=+1,  grant C 1 -> ACCEPTED 1 (treasury=0, claims={'A':900,'C':1});
  wd=100 -> treasury=0,   grant C 1 -> WAIT/REJECTED 0 (treasury=0);
  wd=101 -> treasury=-1,  grant C 1 (allow_partial=True) -> REJECTED 0 (deficit!).
- H2 (Funded claims untouched & rebate restores capacity):
  In all cases A's funded claim stays exact 900. When rebate +20 arrives on the
  wd=101 deficit case, treasury moves -1 -> +19, allowing grant C 19 (NOT 20!).
- H3 (External cashflow separated from PnL + negative mutation check):
  root_residual_count = authoritative_root_count - (treasury + sum(claims)) == 0
  when authoritative_root_count tracks external cashflow; mutating expected
  treasury by +1 fails AssertionError via SAME comparator.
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
    ExternalCapitalReceipt,
)

SEED = 20261204


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _check(ctrl: CapitalController, *, exp_treasury: int, exp_claims: dict, auth_root: int):
    v = ctrl.view(authoritative_root_count=auth_root)
    assert v.treasury == exp_treasury, (v.treasury, exp_treasury)
    assert dict(v.claims) == exp_claims, (dict(v.claims), exp_claims)
    assert v.root_residual_count == 0, v.root_residual_count


@pytest.mark.parametrize("wd,exp_t,exp_c_status,exp_c_amt", [
    (99, 1, "ACCEPTED", 1),
    (100, 0, "REJECTED", 0),
    (101, -1, "REJECTED", 0),
])
def test_ag204_h1_h2_h3_withdrawal_pm1_quantum_deficit_and_rebate(wd, exp_t, exp_c_status, exp_c_amt):
    ctrl = CapitalController(("A", "C"), 1000)
    r1 = CapitalResources(1, 1000, 1000, (("A", 0), ("C", 0)))
    ctrl.apply((CapitalIntent("gA", "grant", "A", 900),), expected_version=0, resources=r1)

    ctrl.observe_external_receipt(ExternalCapitalReceipt(f"wd-{wd}", 2, -wd))
    _check(ctrl, exp_treasury=exp_t, exp_claims={"A": 900, "C": 0}, auth_root=1000 - wd)

    r2 = CapitalResources(2, 1000 - wd, 1000 - wd, (("A", 0), ("C", 0)))
    (d_c,) = ctrl.apply((CapitalIntent("gC", "grant", "C", 1, allow_partial=True),), expected_version=ctrl.view().version, resources=r2)
    assert (d_c.status, d_c.accepted_count) == (exp_c_status, exp_c_amt)
    assert ctrl.view().claims["A"] == 900

    if wd == 101:
        # Cold restore in deficit, then rebate +20 arrives -> treasury=-1+20=19
        pkt = ctrl.checkpoint()
        cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())
        cold.observe_external_receipt(ExternalCapitalReceipt("rebate-20", 3, 20))
        _check(cold, exp_treasury=19, exp_claims={"A": 900, "C": 0}, auth_root=1000 - 101 + 20)
        r3 = CapitalResources(3, 1000 - 101 + 20, 1000 - 101 + 20, (("A", 0), ("C", 0)))
        (d_ok,) = cold.apply((CapitalIntent("gC2", "grant", "C", 20, allow_partial=True),), expected_version=cold.view().version, resources=r3)
        assert (d_ok.status, d_ok.accepted_count) == ("PARTIAL", 19)
        _check(cold, exp_treasury=0, exp_claims={"A": 900, "C": 19}, auth_root=919)

    with pytest.raises(AssertionError):
        _check(ctrl, exp_treasury=exp_t + 1, exp_claims=dict(ctrl.view().claims), auth_root=1000 - wd)

    _record({"round": "AG204", "wd": wd, "treasury": exp_t, "c_status": d_c.status, "c_amt": d_c.accepted_count})
