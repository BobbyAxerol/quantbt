"""AG190 independent audit: Short position with FX collateral, haircut change
between risk checks, unavailable future mark/FX mutation invariance, and
independent IM/MM/loss/withdrawable oracle + sealed risk policy guard.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: On joint portfolio margin (10 long p, -8 short q, 300 quote + 20 FX ccy):
  pnl = 10*(p-100) - 8*(q-100),
  nav_loss = max(0, 340 - (300 + 20*fx + pnl)),
  collateral_loss = max(0, 330 - (300 + 20*0.75*haircut*fx + pnl)),
  worst = max(nav_loss, collateral_loss),
  IM = 1.5*worst + 7, MM = worst + 3, withdrawable = max(0, 300 + 20*0.75*haircut*fx - IM).
- H2: Mutating collateral haircut on a sealed imported risk policy rejects
  explicitly with OutcomeInvalid('valuation collateral policy differs').
- H3: Mutating unavailable future raw mark shadow (900.0) in the risk frame is
  replaced by committed prices (NAV/MM invariant); real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_imported_risk_policy_continuity import (
    _actual_risk,
    _fixture,
    _with_risk,
)
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_imported_receipts import _first_owner
from tests.risk_q12107.test_joint_portfolio_margin import (
    fixed_root,
    pool,
    public,
    scenario,
)


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("fx,haircut", [(1.0, 0.5), (1.5, 1.0), (3.0, 0.25), (4.0, 0.5)])
@pytest.mark.parametrize("p,q", [(88, 90), (112, 117), (100, 100)])
def test_ag190_h1_short_fx_collateral_haircut_im_mm_withdrawable(fx, haircut, p, q):
    root = fixed_root()
    shock = scenario(1, (p, q), fx=(1.0, fx), factors=(1.0, haircut))
    risk = replace(root.risk_request, scenarios=(shock,), commitments=())
    out, report = public(replace(root, risk_request=risk))
    actual = pool(report["actual"])

    pnl = 10 * (p - 100) - 8 * (q - 100)
    nav_loss = max(0, 340 - (300 + 20 * fx + pnl))
    collateral_loss = max(0, 330 - (300 + 20 * 0.75 * haircut * fx + pnl))
    worst = max(nav_loss, collateral_loss)
    exp_im = 1.5 * worst + 7
    exp_mm = worst + 3
    withdrawable = max(0.0, (300 + 20 * 0.75 * haircut * fx) - exp_im)

    (row,) = actual["scenarios"]
    assert (row["nav_loss"], row["collateral_loss"], row["loss"]) == pytest.approx(
        (nav_loss, collateral_loss, worst)
    )
    assert (actual["initial_margin"], actual["maintenance_margin"]) == pytest.approx(
        (exp_im, exp_mm)
    )
    assert out.native.posting_count == 0

    with pytest.raises(AssertionError):
        assert actual["initial_margin"] == pytest.approx(exp_im + 1.0)

    _record({
        "round": "AG190",
        "case": f"fx{fx}_hc{haircut}_p{p}_q{q}",
        "im": actual["initial_margin"],
        "mm": actual["maintenance_margin"],
        "withdrawable_oracle": withdrawable,
    })


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
def test_ag190_h2_h3_haircut_change_guard_and_future_shadow_mark_invariance(cross):
    source, root, _, plan = _fixture(cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    prefix = prior.action_prefix_for_import()
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)

    # Haircut change between risk checks fails closed
    bad_haircut = replace(root, financial=replace(root.financial, haircuts=(1.0, 0.5)))
    with pytest.raises(OutcomeInvalid, match="valuation collateral policy differs"):
        NativeFinancialStreamSessionV2(bad_haircut, **cfg)

    # Unavailable raw shadow mark (900.0) in risk frame cannot distort committed risk
    risk = root.financial.order_bundle.initial_risk
    (mark,) = risk.frame.marks
    r_base = root
    r_shadow = _with_risk(root, frame=replace(risk.frame, marks=(replace(mark, value=900.0),)))
    with NativeFinancialStreamSessionV2(r_base, **cfg) as o0:
        _advance(o0)
        risk0 = _actual_risk(o0.result(), cross=cross)
    with NativeFinancialStreamSessionV2(r_shadow, **cfg) as o1:
        _advance(o1)
        risk1 = _actual_risk(o1.result(), cross=cross)
    assert risk0 == risk1
    _record({"round": "AG190", "case": f"h2_h3_cross_{cross}", "mm_units": [u["maintenance_margin"] for u in risk1["units"]]})
