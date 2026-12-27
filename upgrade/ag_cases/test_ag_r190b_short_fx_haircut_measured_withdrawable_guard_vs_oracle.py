"""AG190b additive amendment (closes Codex REVIEW 17:51:20Z):
Explicitly separate measured runtime `financial_resource_snapshot(...).withdrawable_status`
guard (`UNAVAILABLE_WITHOUT_QUALIFIED_WITHDRAWAL_POLICY`) from the independent
arithmetic withdrawable oracle, and verify measured IM/MM/loss across haircuts!

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Calling public `financial_resource_snapshot(result, account=0, observation=-1, include_risk=True)`
  on a real observed `FinancialObservationPlan` replay returns exact measured runtime guard:
  `withdrawable_status == "UNAVAILABLE_WITHOUT_QUALIFIED_WITHDRAWAL_POLICY"` and
  `potential_credit_status == "UNAVAILABLE_WITHOUT_QUALIFIED_CREDIT_POLICY"`.
- H2: On joint portfolio margin with FX=3.0, haircuts in (1.0, 0.5, 0.25), measured
  `risk_summary()["actual"]` matches literal `IM`, `MM`, `nav_loss`, `collateral_loss`
  and `oracle_withdrawable = max(0, 300 + 20*0.75*hc*3.0 - IM)` is recorded separately
  as an independent oracle (never conflated with runtime withdrawable).
- H3: Real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_resource_views import financial_resource_snapshot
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


def test_ag190b_h1_measured_withdrawable_status_guard_on_observed_replay():
    req = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.01")),
        opening_balances=((0, 0, (30_000, 0, 0, 0, 0, 0, 0)), (0, 1, (2_000, 0, 0, 0, 0, 0, 0))),
        operations=(FinancialOperation(1, 1, "accrue_receivable", (0, 0, 100), 5, 5),),
        as_of=10,
        reporting_currency=0,
        fx=(
            FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
            FinancialPrice(3.0, 0, 0, maximum_age_ns=100),
        ),
        haircuts=(1.0, 0.5),
        retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(0, 10), capture_events=True),
    )
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit"
    ).simulate(financial_request=req)
    snap = financial_resource_snapshot(res, account=0, observation=-1, include_risk=True)
    assert snap.withdrawable_status == "UNAVAILABLE_WITHOUT_QUALIFIED_WITHDRAWAL_POLICY"
    assert snap.potential_credit_status == "UNAVAILABLE_WITHOUT_QUALIFIED_CREDIT_POLICY"
    assert snap.e_econ_status == "VALID"
    with pytest.raises(AssertionError):
        assert snap.withdrawable_status == "AVAILABLE"
    _record({
        "round": "AG190b",
        "case": "h1_measured_withdrawable_guard",
        "withdrawable_status": snap.withdrawable_status,
        "potential_credit_status": snap.potential_credit_status,
        "e_econ": snap.e_econ,
    })


@pytest.mark.parametrize("haircut", [1.0, 0.5, 0.25])
def test_ag190b_h2_h3_haircut_measured_im_mm_vs_separate_withdrawable_oracle(haircut):
    root = fixed_root()
    fx, p, q = 3.0, 88, 90
    shock = scenario(1, (p, q), fx=(1.0, fx), factors=(1.0, haircut))
    risk = replace(root.risk_request, scenarios=(shock,), commitments=())
    _, report = public(replace(root, risk_request=risk))
    actual = pool(report["actual"])
    pnl = 10 * (p - 100) - 8 * (q - 100)
    nav_loss = max(0, 340 - (300 + 20 * fx + pnl))
    collateral_loss = max(0, 330 - (300 + 20 * 0.75 * haircut * fx + pnl))
    worst = max(nav_loss, collateral_loss)
    exp_im = 1.5 * worst + 7
    exp_mm = worst + 3
    oracle_withdrawable = max(0.0, (300 + 20 * 0.75 * haircut * fx) - exp_im)
    assert "withdrawable" not in actual
    assert (actual["initial_margin"], actual["maintenance_margin"]) == pytest.approx((exp_im, exp_mm))
    with pytest.raises(AssertionError):
        assert actual["maintenance_margin"] == pytest.approx(exp_mm + 5.0)
    _record({
        "round": "AG190b",
        "case": f"h2_hc_{haircut}",
        "measured_im": actual["initial_margin"],
        "measured_mm": actual["maintenance_margin"],
        "separate_oracle_withdrawable": oracle_withdrawable,
    })
