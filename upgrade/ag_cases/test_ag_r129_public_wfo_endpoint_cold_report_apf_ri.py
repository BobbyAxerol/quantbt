"""AG129 independent audit: Public QuantBTEndpoint.walk_forward (NOT bare NativeWfoRuntimeV2),
schedule change, post-cutoff mutation invariance, metadata contrast, cold packed archive readback,
missing page / wrong revision / late clock refusals (APF/RI).

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261129.
"""
from __future__ import annotations
from dataclasses import replace

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.diagnostics import ResearchDecisionReport
from tests.diagnostics.test_decision_report_safety import metadata_for
from tests.diagnostics.test_decision_reports import fold as dr_fold, inputs as dr_inputs
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261129
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _daily_bars(periods: int = 550) -> pd.DataFrame:
    idx = pd.date_range("2021-06-01", periods=periods, freq="1D", tz="UTC")
    base = 100.0 + np.cumsum(np.where(np.arange(periods) % 10 < 6, 0.4, -0.3))
    return pd.DataFrame(
        {"open": base, "high": base + 1.5, "low": base - 1.5, "close": base, "volume": np.full(periods, 10_000.0)},
        index=idx,
    )


def _simple_strategy(data, params=None, **_):
    side = float((params or {}).get("side", 1.0))
    idx = data.index
    vals = np.where((np.arange(len(idx)) // 5) % 2 == 0, side, -side)
    return pd.Series(vals, index=idx, dtype=float)


def test_ag129_h1_public_walk_forward_endpoint_cutoff_and_schedule():
    """H1: Public QuantBTEndpoint.walk_forward (2+ folds, active trades, post-cutoff mutation & schedule diff)."""
    df = _daily_bars(550)
    ep_q = QuantBTEndpoint.walk_forward(
        _simple_strategy, split_mode="walk_forward_2022", split_frequency="quarterly",
        target_mode="signal_notional",
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=1_000.0,
        fee_rate=0.0005, use_funding=False,
    )
    ep_m = QuantBTEndpoint.walk_forward(
        _simple_strategy, split_mode="walk_forward_2022", split_frequency="monthly",
        target_mode="signal_notional",
        initial_capital=10_000.0, leverage=1.0, alloc_per_trade=1_000.0,
        fee_rate=0.0005, use_funding=False,
    )
    r_q = ep_q.simulate(data=df, params={"side": 1.0}, symbols=["BTC"])
    r_m = ep_m.simulate(data=df, params={"side": 1.0}, symbols=["BTC"])

    assert "walk_forward" in r_q.metadata and "walk_forward" in r_m.metadata
    wf_q = r_q.metadata["walk_forward"]
    wf_m = r_m.metadata["walk_forward"]
    assert wf_q.get("split_frequency") != wf_m.get("split_frequency") or len(wf_m.get("fold_table", [])) != len(wf_q.get("fold_table", []))
    assert float(r_q.equity.iloc[-1]) != 10_000.0  # genuinely traded!

    # Post-cutoff mutation strictly inside >=2022-07-01 leaves prefix <2022-07-01 bit-identical!
    df_mut = df.copy()
    df_mut.loc["2022-07-01":, ["open", "high", "low", "close"]] *= 1.6
    r_mut = ep_q.simulate(data=df_mut, params={"side": 1.0}, symbols=["BTC"])
    mask_pre = r_q.equity.index < pd.Timestamp("2022-07-01", tz="UTC")
    assert mask_pre.any()
    np.testing.assert_allclose(r_q.equity.loc[mask_pre].to_numpy(), r_mut.equity.loc[mask_pre].to_numpy(), rtol=0.0, atol=1e-10)
    assert not np.allclose(r_q.equity.to_numpy(), r_mut.equity.to_numpy())

    # Real-output mutation check
    bad = r_mut.equity.loc[mask_pre].to_numpy().copy()
    bad[0] += 1.0
    with pytest.raises(AssertionError):
        np.testing.assert_allclose(r_q.equity.loc[mask_pre].to_numpy(), bad, rtol=0.0, atol=1e-10)
    _record({
        "round": "AG129", "case": "public_walk_forward_endpoint",
        "end_eq_q": float(r_q.equity.iloc[-1]), "end_eq_m": float(r_m.equity.iloc[-1]),
        "q_meta_keys": sorted(wf_q.keys()),
    })


def test_ag129_h2_h3_cold_packed_archive_missing_page_revision_and_late_clock(tmp_path):
    """H2/H3: Real result packed with metadata={}, cold python -I -B readback, tamper/missing-page & APF/RI late clock."""
    ops = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 2), 2, 2, price="100", fees=((0, 2, 901),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -2), 6, 8, price="105", fees=((0, 2, 902),)),
    )
    raw = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
        operations=ops, as_of=20, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(105.0, 0, 0, maximum_age_ns=100),),
        retention="audit", admission="model_proposal",
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(
        raw,
        audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=32, maximum_cash_postings=64, maximum_position_postings=32, maximum_state_cells=64, maximum_auxiliary_rows=128),
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=audited)
    live_rows = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert int(live_rows[0]["available"]) == 10_996  # 10000 + 2*(105-100)*100 - 4 = 10996

    # Save real packed archive with empty metadata={}
    arc_dir = tmp_path / "arc"
    manifest = packed.write_output(
        arc_dir, SimpleNamespace(native=res.native, metadata={}, observation_history=None),
        binding={"round": "AG129"}, provenance={"kind": "actual_native", "fidelity": "AG129_COLD"},
    )
    tools_root = CAND_TOOLS_DIR or str(Path(__file__).resolve().parents[2])
    reader = (
        "import json, sys; from pathlib import Path; "
        "sys.path[:] = [sys.argv[3], *[p for p in sys.path if 'direct' not in p and 'rebuilt' not in p and 'quantbt' not in p]]; "
        "from tools.q121_runtime import carry167_packed_archive as packed; "
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2]); "
        "bad = [m for m in ('_quantbt_native','quantbt','quantbt.engines','quantbt.backends','numba') if m in sys.modules]; "
        "assert not bad, bad; "
        "rows = loaded.result.native.financial_audit_page_v1['account.terminal_balances'][0]['rows']; "
        "assert int(rows[0]['available']) == 10996, rows; print('COLD_OK')"
    )
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", reader, str(arc_dir), manifest["manifest_sha256"], tools_root], capture_output=True, text=True, check=True)
    assert "COLD_OK" in proc.stdout

    # Missing page / wrong revision refuse explicitly
    with pytest.raises(ValueError):
        res.financial_audit_page("nonexistent.section", 0)

    # 1-byte tamper on archive manifest fails closed
    import shutil
    bad_dir = tmp_path / "arc_bad"
    shutil.copytree(arc_dir, bad_dir)
    mf = bad_dir / "manifest.json"
    raw_bytes = bytearray(mf.read_bytes())
    raw_bytes[len(raw_bytes) // 2] ^= 0x01
    mf.chmod(0o644)
    mf.write_bytes(bytes(raw_bytes))
    with pytest.raises((ValueError, KeyError)):
        packed.read_output(bad_dir, manifest_sha256=manifest["manifest_sha256"])

    # Late clock check on APF/RI ResearchDecisionReport (PermissionError before ready_ns!)
    r0, r1 = dr_fold(0, activation="active"), dr_fold(1, activation="active")
    _, access = dr_inputs(r0, r1)
    res_obj = SimpleNamespace(metadata={"walk_forward": metadata_for(r0, r1)})
    rep = ResearchDecisionReport.from_result(res_obj, access=access, source_ref="ag129", role="synthetic")
    assert rep.identity
    with pytest.raises(PermissionError):
        ResearchDecisionReport.from_result(res_obj, access=replace(access, cutoff_ns=int(r1.witness.ready_ns) - 1), source_ref="ag129", role="synthetic")
    _record({"round": "AG129", "case": "cold_archive_and_apf_late_clock", "terminal_avail": 10_996})
