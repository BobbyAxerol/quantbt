"""AG158 independent audit: Two real QuantBT strategies with IDENTICAL closing prices
([100, 100, 80, 100, 100]) and IDENTICAL terminal NAV (10_000.0), diverging strictly on
intermediate equity path & max_drawdown_pct in full_report(), plus APF & InMemory/Directory
evidence store verification of peak, drawdown, and available_at_ns when a mid-period trough
valuation mark is MISSING vs RESTORED:
  - H1: Exact literal equity paths:
        * flat:   [10000, 10000, 10000, 10000, 10000] -> full_report()['max_drawdown_pct'] == 0.0
        * active: [10000, 10000,  9600, 10000, 10000] -> full_report()['max_drawdown_pct'] == 4.0
        Both end at exact terminal NAV 10_000.0 with identical closes.
  - H2: Separate APF normalize profile (InMemory == Directory store): omitting the mid-period
        trough (t=2*HOUR, equity=60) produces PARTIAL / OBSERVED_PREFIX_ONLY with VALUATION_MISSING,
        first_blocked_time_ns=2*HOUR, and truncated DD=0.0; RESTORING it yields SUPPORTED_RETURN
        / VALID with full DD=0.5 (120 -> 60) and exact available_at_ns clocks on readback!
  - H3: Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r154-r159 (GOAL_AG154_159_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261158.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    APFPlan,
    DirectoryEvidenceSource,
    InMemoryEvidenceSource,
    QuantBTDiagnostics,
    QuantBTEndpoint,
)
from quantbt.diagnostics.apf import export_evidence
from tests.apf_q12114.test_open_mtm_reporting_final import HOUR, _case as apf_case, _panel as apf_panel

SEED = 20261158


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_dd_state(actual_status: str, actual_dd: float, actual_blocked, exp_status: str, exp_dd: float, exp_blocked) -> None:
    """Shared comparator for real APF drawdown results and mutated real outputs."""
    assert actual_status == exp_status, f"status mismatch: {actual_status} != {exp_status}"
    assert actual_dd == pytest.approx(exp_dd, abs=1e-9), f"drawdown mismatch: {actual_dd} != {exp_dd}"
    assert actual_blocked == exp_blocked, f"first_blocked mismatch: {actual_blocked} != {exp_blocked}"


def test_ag158_h1_same_closes_same_terminal_nav_different_drawdown_paths():
    """H1: Two real QuantBT runs on IDENTICAL closes [100, 100, 80, 100, 100] with equal terminal
    NAV (10_000.0) match exact literal equity curves & full_report()['max_drawdown_pct']."""
    idx = pd.date_range("2025-10-01", periods=5, freq="1h", tz="UTC")
    closes = np.array([100.0, 100.0, 80.0, 100.0, 100.0], dtype=float)
    df = pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes, "volume": 1000.0}, index=idx)

    ep_flat = QuantBTEndpoint.signal_notional(initial_capital=10_000.0, leverage=1.0, alloc_per_trade=2_000.0, fee_rate=0.0, use_funding=False, slippage=0.0)
    r_flat = ep_flat.backtest(data=df, signal=pd.Series([0, 0, 0, 0, 0], index=idx, dtype=float), symbols=["BTC"])

    ep_act = QuantBTEndpoint.signal_notional(initial_capital=10_000.0, leverage=1.0, alloc_per_trade=2_000.0, fee_rate=0.0, use_funding=False, slippage=0.0)
    r_act = ep_act.backtest(data=df, signal=pd.Series([1, 1, 1, 0, 0], index=idx, dtype=float), symbols=["BTC"])

    eq_flat = [round(float(x), 6) for x in r_flat.equity]
    eq_act = [round(float(x), 6) for x in r_act.equity]
    # Signal enters 20 units @ 100 on bar 1, marks @ 80 (-400 -> 9600) on bar 2, exits @ 100 on bar 3 -> 10000!
    assert eq_flat == [10_000.0, 10_000.0, 10_000.0, 10_000.0, 10_000.0]
    assert eq_act == [10_000.0, 10_000.0, 9_600.0, 10_000.0, 10_000.0]

    fr_flat = ep_flat.full_report(trading_days=365)
    fr_act = ep_act.full_report(trading_days=365)
    assert float(fr_flat["max_drawdown_pct"]) == pytest.approx(0.0, abs=1e-9)
    assert float(fr_act["max_drawdown_pct"]) == pytest.approx(4.0, abs=1e-9)
    assert float(fr_flat["final_equity"]) == pytest.approx(float(fr_act["final_equity"]), abs=1e-9) == 10_000.0
    _record({"round": "AG158", "case": "h1_same_closes_terminal_nav_diff_dd", "dd_flat_pct": float(fr_flat["max_drawdown_pct"]), "dd_act_pct": float(fr_act["max_drawdown_pct"])})


def test_ag158_h2_h3_missing_mid_trough_vs_restored_in_apf_and_archives(tmp_path):
    """H2/H3: Missing mid-period trough (t=2*HOUR) censors APF drawdown to OBSERVED_PREFIX_ONLY (0.0);
    restoring equity=60 produces SUPPORTED_RETURN / VALID with full drawdown 0.5 (120 -> 60).
    InMemory == Directory archive parity AND available_at_ns clocks verified on readback."""
    times = (0, HOUR, 2 * HOUR, 3 * HOUR, 4 * HOUR)
    _, res_miss, bundle_miss, _ = apf_case((100., 120., None, 110., 110.), times, statuses=("VALID", "VALID", "MISSING", "VALID", "VALID"))
    _, res_full, bundle_full, _ = apf_case((100., 120., 60., 110., 110.), times, statuses=("VALID",) * 5)

    pm = apf_panel(res_miss)
    pf = apf_panel(res_full)
    assert pm["status"] == "PARTIAL"
    assert "VALUATION_MISSING" in pm["reasons"]
    _assert_dd_state(
        pm["drawdown_reporting"]["status"],
        float(pm["metrics"]["investment_max_drawdown"]["value"]),
        pm["drawdown_reporting"]["segments"][0]["first_blocked_time_ns"],
        "OBSERVED_PREFIX_ONLY", 0.0, 2 * HOUR,
    )
    assert pf["status"] == "SUPPORTED_RETURN" and pf["reasons"] == []
    _assert_dd_state(
        pf["drawdown_reporting"]["status"],
        float(pf["metrics"]["investment_max_drawdown"]["value"]),
        pf["drawdown_reporting"]["segments"][0]["first_blocked_time_ns"],
        "VALID", 0.5, None,
    )

    # Archive round-trip parity: InMemoryEvidenceSource == DirectoryEvidenceSource + available_at_ns check
    m = bundle_miss.record.data["manifest"]
    plan = APFPlan(
        asof_ns=m["clock"]["available_at_ns"],
        reporting_currency=m["economics"]["native_currency"],
        risk_numeraire=m["economics"]["risk_numeraire"],
        calendar=m["clock"]["calendar"],
        frequency_ns=m["clock"]["frequency_ns"],
        allowed_roles=(m["evidence_role"],),
    )
    for lbl, bundle, exp_avails, exp_dd, exp_status in (
        ("miss", bundle_miss, [0, HOUR], 0.0, "PARTIAL"),
        ("full", bundle_full, list(times), 0.5, "SUPPORTED_RETURN"),
    ):
        folder = export_evidence(bundle, tmp_path / f"apf_dir_{lbl}")
        apf_mem = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,))).apf(runs=(bundle.manifest.key,), plan=plan)
        apf_dir = QuantBTDiagnostics(DirectoryEvidenceSource(folder)).apf(runs=(bundle.manifest.key,), plan=plan)
        assert apf_mem.identity == apf_dir.identity
        p_dir = apf_dir.to_dict()["series"][0]["panel"]
        p_mem = apf_mem.to_dict()["series"][0]["panel"]
        assert p_dir == p_mem
        assert p_dir["status"] == exp_status
        assert float(p_dir["metrics"]["investment_max_drawdown"]["value"]) == pytest.approx(exp_dd, abs=1e-9)
        assert [r["available_at_ns"] for r in p_dir["unit_path"]] == exp_avails

    # Real-output mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="drawdown mismatch"):
        _assert_dd_state(
            pf["drawdown_reporting"]["status"],
            0.0,
            pf["drawdown_reporting"]["segments"][0]["first_blocked_time_ns"],
            "VALID", 0.5, None,
        )

    _record({
        "round": "AG158", "case": "h2_h3_missing_vs_restored_apf",
        "missing_dd": float(pm["metrics"]["investment_max_drawdown"]["value"]),
        "restored_dd": float(pf["metrics"]["investment_max_drawdown"]["value"]),
        "inmem_eq_dir": True,
        "available_at_ns_verified": list(times),
    })
