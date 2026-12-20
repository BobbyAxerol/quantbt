"""AG146 independent audit: Shared native multi-currency account with delayed FX collateral
(haircut 0.8), two competing symbols, working-order reserve reduction + withdraw/transfer request
strictly BEFORE vs AFTER receipt release, stale FX / negative-cash guards, AND separate public
QuantBTEndpoint.alpha_portfolio / CapitalController recall check (explicitly marking that FX/haircut
is enforced at the native multi-currency layer, while CapitalController is single-currency scalar).

Goal: quantbt-ag-a535935-r142-r147 (GOAL_AG142_147_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261146.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.risk import (
    CollateralSchedule,
    CollateralTier,
    MarginParameters,
    RiskFrame,
    RiskProfile,
    RiskRequest,
)

SEED = 20261146


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _audit_plan() -> FinancialAuditPlanV1:
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=256,
        maximum_position_postings=128, maximum_state_cells=256, maximum_auxiliary_rows=1024,
    )


def _assert_wallet_and_claims(actual_avail: int, actual_resv: int, actual_claim: int, expected: tuple[int, int, int]) -> None:
    """Shared comparator for (available, reserved, claim) minor units."""
    assert (actual_avail, actual_resv, actual_claim) == expected, (
        f"wallet mismatch: {(actual_avail, actual_resv, actual_claim)} != {expected}"
    )


def _multi_ccy_reserve_req(*, fx_curr1_at_0: float = 1.0, fx_delayed: tuple[int, int, str] | None = None,
                           release_at: int = 20, withdraw_at: int = 25, withdraw_amt: int = 80,
                           fx_max_age: int = 1000):
    """Account 0 holds 100 ccy0 (USDT, haircut 1.0) + 100 ccy1 (collateral, haircut 0.8).
    Two competing reserves lock 50 + 40 = 90 ccy0 at t=2, t=4; full release of 1001 frees 50 at release_at;
    withdraw requests withdraw_amt at withdraw_at. Optional CarryEvent('fx') uses payload (currency, max_age_ns)."""
    ops = [
        FinancialOperation(1, 1, "reserve", (0, 1001, 1001, 0), 2, 2, resources=((0, 50),)),
        FinancialOperation(2, 2, "reserve", (0, 1002, 1002, 0), 4, 4, resources=((0, 40),)),
        FinancialOperation(3, 3, "release", (1001,), release_at, release_at),
    ]
    events = []
    if fx_delayed is not None:
        econ, avail, ref_str = fx_delayed
        events.append(CarryEvent(601, "fx", (1, 1000), econ, avail, 7, 1, reference=ref_str, received_at=avail))
    events.append(CarryEvent(701, "transfer_request", (0, 1, 0, withdraw_amt), withdraw_at, withdraw_at, 701, 0))
    fx = (
        FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),
        FinancialPrice(fx_curr1_at_0, 0, 0, maximum_age_ns=fx_max_age),
    )
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=1000,
                method="gross",
                collateral=(
                    CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)),
                    CollateralSchedule(currency=1, tiers=(CollateralTier(upper_bound=None, factor=0.8),)),
                ),
                margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
            ),
        ),
        frame=RiskFrame(as_of=30, risk_currency=0, fx=fx, marks=()),
    )
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0, 1),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            operations=tuple(ops),
            as_of=30,
            reporting_currency=0,
            fx=fx,
            marks=(),
            opening_balances=(
                (0, 0, (100, 0, 0, 0, 0, 0, 0)),
                (0, 1, (100, 0, 0, 0, 0, 0, 0)),
                (1, 0, (0, 0, 0, 0, 0, 0, 0)),
                (1, 1, (0, 0, 0, 0, 0, 0, 0)),
            ),
            haircuts=(1.0, 0.8),
            carry_bundle=CarryBundle(tuple(events)),
            risk_request=risk,
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(10, 14, 15, 30), capture_events=False),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=_audit_plan(),
    )


def _grid_nav_map(res) -> dict[int, float]:
    clocks = res.observation_history.buffers["clocks"][:, 0].tolist()
    navs = res.observation_history.buffers["nav"].tolist()
    return {int(t): float(n) for t, n in zip(clocks, navs, strict=True)}


def _run(req):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


def test_ag146_h1_delayed_fx_haircut_and_withdraw_before_vs_after_release():
    """H1: Delayed CarryEvent('fx') (econ=10, avail=15, ref='2.0') does NOT affect obs NAV at t=10/14
    (200.0) and takes effect at t=15 (300.0, cav=260.0 w/ haircut 0.8), separate from terminal RiskFrame
    (180.0 using t=0 FX). Withdraw of 50 ccy0 before release (t=19) is rejected; after release (t=21) succeeds."""
    r_before = _run(_multi_ccy_reserve_req(fx_delayed=(10, 15, "2.0"), release_at=20, withdraw_at=19, withdraw_amt=50))
    r_after = _run(_multi_ccy_reserve_req(fx_delayed=(10, 15, "2.0"), release_at=20, withdraw_at=21, withdraw_amt=50))

    # Observation NAV verifies delayed FX availability (NOT economic_at=10!)
    nav_b = _grid_nav_map(r_before)
    assert nav_b[10] == pytest.approx(200.0, abs=1e-9)
    assert nav_b[14] == pytest.approx(200.0, abs=1e-9)
    assert nav_b[15] == pytest.approx(300.0, abs=1e-9)
    assert float(r_before.native.collateral_adjusted_value) == pytest.approx(260.0, abs=1e-9)  # 100*1.0 + 100*2.0*0.8

    b0_before = r_before.native.balance_counts.reshape(2, 2, 7)[0, 0].tolist()
    b0_after = r_after.native.balance_counts.reshape(2, 2, 7)[0, 0].tolist()
    # Before release at t=19: only 10 available -> withdraw 50 rejected; then full release of 1001 (50) at t=20 -> terminal (60, 40, claim=0)
    _assert_wallet_and_claims(b0_before[0], b0_before[1], b0_before[5], (60, 40, 0))
    assert r_before.native.carry_rejected == 1
    assert r_before.native.transfer_claims.tolist() == []
    # After release at t=21: 60 available -> withdraw 50 succeeds -> terminal (10, 40, claim=50)
    _assert_wallet_and_claims(b0_after[0], b0_after[1], b0_after[5], (10, 40, 50))
    assert r_after.native.carry_rejected == 0
    assert r_after.native.transfer_claims.tolist() == [701, 0, 1, 0, 50]

    # Terminal RiskFrame (uses static fx_t0=1.0, separate from CarryBundle observation FX) -> 180 / 130
    elig_before = float(r_before.native.risk_summary()["actual"]["units"][0]["eligible_collateral"])
    elig_after = float(r_after.native.risk_summary()["actual"]["units"][0]["eligible_collateral"])
    assert elig_before == pytest.approx(180.0, abs=1e-9)
    assert elig_after == pytest.approx(130.0, abs=1e-9)

    # Real-output mutation through SAME comparator helper
    with pytest.raises(AssertionError, match="wallet mismatch"):
        _assert_wallet_and_claims(b0_after[0] + 1, b0_after[1], b0_after[5], (10, 40, 50))

    _record({
        "round": "AG146", "case": "h1_delayed_fx_and_withdraw_before_vs_after_release",
        "obs_nav_t10_t14_t15": [nav_b[10], nav_b[14], nav_b[15]],
        "cav_before_delayed_fx": float(r_before.native.collateral_adjusted_value),
        "before_terminal": [b0_before[0], b0_before[1], b0_before[5]], "before_rejected": int(r_before.native.carry_rejected),
        "after_terminal": [b0_after[0], b0_after[1], b0_after[5]], "after_claim": r_after.native.transfer_claims.tolist(),
        "risk_frame_elig_before": elig_before, "risk_frame_elig_after": elig_after,
    })


def test_ag146_h2_negative_cash_not_discounted_and_stale_fx_guard():
    """H2: Negative cash debit is NOT discounted by collateral factor 0.8 (100*0.8 - 20 = 60.0);
    stale FX boundary (max_age=29 vs 30 at as_of=30) surfaces Valuation(StaleFx(CurrencyId(1))) & Unavailable."""
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    ops = (
        FinancialOperation(1, 1, "reserve", (0, 1001, 1001, 0), 1, 1, resources=((0, 100),)),
        FinancialOperation(2, 2, "funding_cashflow", (0, 0, -20), 2, 2),
    )
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=100,
                method="gross",
                collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=0.8),)),),
                margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
            ),
        ),
        frame=RiskFrame(as_of=5, risk_currency=0, fx=fx, marks=()),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),), operations=ops, as_of=5,
            reporting_currency=0, fx=fx, marks=(), opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
            haircuts=(0.8,), risk_request=risk, retention="audit", admission="recorded_fact",
        ),
        audit_plan=_audit_plan(),
    )
    res = _run(req)
    assert res.native.risk_summary()["actual"]["units"][0]["eligible_collateral"] == pytest.approx(60.0, abs=1e-9)
    assert res.native.collateral_adjusted_value == pytest.approx(60.0, abs=1e-9)

    # Exact 1-ns stale FX boundary at as_of=30: max_age=29 -> Unavailable + StaleFx; max_age=30 -> valid 200 / 180!
    r_stale = _run(_multi_ccy_reserve_req(fx_max_age=29))
    u_stale = r_stale.native.risk_summary()["actual"]["units"][0]
    assert r_stale.nav is None and r_stale.native.collateral_adjusted_value is None
    assert u_stale["status"] == "Unavailable" and u_stale["flags"]["unavailable"] is True
    assert "Valuation(StaleFx(CurrencyId(1)))" in u_stale["issues"]

    r_fresh = _run(_multi_ccy_reserve_req(fx_max_age=30))
    u_fresh = r_fresh.native.risk_summary()["actual"]["units"][0]
    assert r_fresh.nav == pytest.approx(200.0, abs=1e-9)
    assert u_fresh["status"] != "Unavailable"
    assert float(u_fresh["eligible_collateral"]) == pytest.approx(180.0, abs=1e-9)
    _record({"round": "AG146", "case": "h2_neg_cash_and_stale_fx_boundary", "elig_neg": 60.0, "age29_issues": u_stale["issues"], "age30_elig": float(u_fresh["eligible_collateral"])})


def test_ag146_h3_controller_only_two_alphas_recall_before_after_release():
    """H3 (EXPLICIT CONTROLLER-ONLY LAYER): CapitalController manages single-currency scalar
    treasury/grants/recall across two alphas; FX collateral/haircut is enforced strictly at H1 native layer."""
    owners = ("alpha_a", "alpha_b")
    ctrl = CapitalController(owners, 1000)
    res1 = CapitalResources(1, 1000, 1000, ())
    out1 = ctrl.apply((
        CapitalIntent(1, "grant", "alpha_a", 400),
        CapitalIntent(2, "grant", "alpha_b", 400),
    ), expected_version=0, resources=res1)
    assert all(o.status == "ACCEPTED" for o in out1)
    assert ctrl.view().treasury == 200 and sum(ctrl.view().claims.values()) == 800

    # Alpha A has owner_margin=300 (only 100 free to recall before release!)
    res_pre = CapitalResources(2, 700, 700, (("alpha_a", 300),))
    out_over = ctrl.apply((CapitalIntent(3, "recall", "alpha_a", 101, allow_partial=False),), expected_version=2, resources=res_pre)
    assert out_over[0].status in ("WAIT", "REJECTED")
    assert ctrl.view().treasury == 200 and ctrl.view().claims["alpha_a"] == 400

    # After hold release lowers owner_margin 300 -> 100, recall 250 succeeds cleanly
    res_post = CapitalResources(3, 900, 900, (("alpha_a", 100),))
    out_ok = ctrl.apply((CapitalIntent(4, "recall", "alpha_a", 250, allow_partial=False),), expected_version=2, resources=res_post)
    assert out_ok[0].status == "ACCEPTED"
    assert ctrl.view().treasury == 450 and ctrl.view().claims["alpha_a"] == 150
    assert ctrl.view().treasury + sum(ctrl.view().claims.values()) == 1000
    _record({
        "round": "AG146", "case": "h3_controller_only_layer",
        "fx_haircut_supported_in_controller": False,
        "recall_before_status": out_over[0].status,
        "recall_after_status": out_ok[0].status,
        "treasury_final": ctrl.view().treasury,
    })
