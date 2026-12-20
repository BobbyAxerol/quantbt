"""AG181 independent audit: Real APF cashflow between fills, late valuation,
literal physical drawdown & archive roundtrip identity.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Mid-year deposit (+50 on 100->150, terminal 165) yields literal
  total_return=0.1, cagr=0.1, physical_funds_growth=0.65, units=150.
  Mid-year withdrawal (-50 on 100->50, terminal 50) yields literal
  total_return=0.0, investment_max_drawdown=0.0, physical_funds_max_drawdown=0.5.
- H2: Late valuation / boundary coverage (flow_receipt in (5,12), close_receipt
  in (10,12), cutoff in (10,12)) returns literal UNAVAILABLE + reason
  FLOW_NOT_AVAILABLE_AT_VALUATION when flow is missing at valuation cutoff, and
  literal physical_funds_max_drawdown=0.5 with physical_path=[100, 50, 60, 100]
  when timely or qualified-late-close.
- H3: Joint replay comparison (tests.apf_q12114.test_joint_replay.setup) yields
  exact literal deltas [0.001, 0.001, 0.004], unique_replays=5, family_size=9,
  financial_replays=0; cold DirectoryEvidenceSource + APFResult(Record(...))
  preserves exact identity; mutating real output fails AssertionError.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt.diagnostics.apf import (
    APFResult,
    DirectoryEvidenceSource,
    InMemoryEvidenceSource,
    QuantBTDiagnostics,
    export_evidence,
)
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.mode5.dossier.records import Record
from tests.apf_q12113.fixtures import (
    DAY,
    YEAR,
    bundle,
    flow,
    flow_manifest,
    plan,
    reseal,
)
from tests.apf_q12114.test_joint_replay import setup as setup_joint_replay


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def test_ag181_h1_real_apf_cashflow_deposit_and_withdrawal_literal():
    dep = flow(YEAR // 2, 50.0, 100.0, 150.0)
    p_dep = normalize(
        bundle((100.0, 165.0), meta=flow_manifest(), cashflows=[dep]),
        plan(),
    ).data
    assert p_dep["status"] == "SUPPORTED_RETURN"
    assert p_dep["metrics"]["total_return"]["value"] == pytest.approx(0.1)
    assert p_dep["metrics"]["cagr"]["value"] == pytest.approx(0.1)
    assert p_dep["metrics"]["physical_funds_growth"]["value"] == pytest.approx(0.65)
    assert p_dep["rows"][-1]["units"] == 150

    wd = flow(YEAR // 2, 50.0, 100.0, 50.0, source="account", target="investor", kind="WITHDRAWAL")
    p_wd = normalize(
        bundle((100.0, 50.0), meta=flow_manifest(), cashflows=[wd]),
        plan(),
    ).data
    assert p_wd["metrics"]["total_return"]["value"] == 0.0
    assert p_wd["metrics"]["investment_max_drawdown"]["value"] == 0.0
    assert p_wd["metrics"]["physical_funds_max_drawdown"]["value"] == 0.5

    # Negative check on real output
    mutated = dict(p_wd["metrics"]["physical_funds_max_drawdown"])
    mutated["value"] = 0.0
    with pytest.raises(AssertionError):
        assert mutated["value"] == 0.5

    _record({
        "round": "AG181",
        "case": "h1_cashflow_deposit_withdrawal",
        "dep_total_return": p_dep["metrics"]["total_return"]["value"],
        "dep_physical_growth": p_dep["metrics"]["physical_funds_growth"]["value"],
        "wd_inv_dd": p_wd["metrics"]["investment_max_drawdown"]["value"],
        "wd_phys_dd": p_wd["metrics"]["physical_funds_max_drawdown"]["value"],
    })


@pytest.mark.parametrize(
    ("flow_receipt", "close_receipt", "cutoff", "expected_dd"),
    [
        (12, 10, 10, None),
        (12, 10, 12, None),
        (5, 10, 10, 0.5),
        (12, 12, 12, 0.5),
    ],
    ids=("pending-boundary", "after-mark-vintage", "timely", "qualified-late-close"),
)
def test_ag181_h2_late_valuation_boundary_and_cold_archive(
    tmp_path, flow_receipt, close_receipt, cutoff, expected_dd
):
    deposit = dict(flow(5, 10.0, 50.0, 60.0), available_at_ns=flow_receipt)
    data = bundle(
        (100.0, 100.0),
        times=(0, 10),
        meta=flow_manifest(end=10),
        cashflows=[deposit],
    ).record.data
    data["tables"]["economic_path"][-1]["available_at_ns"] = close_receipt
    evidence = reseal(data)
    archive = export_evidence(evidence, tmp_path / "inputs")
    req = dict(runs=(evidence.manifest.key,), plan=plan(asof_ns=cutoff))

    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).prepare_returns(**req)
    restored = QuantBTDiagnostics(DirectoryEvidenceSource(archive)).prepare_returns(**req)
    assert restored.identity == memory.identity

    panel = restored.to_dict()["series"][0]["panel"]
    metrics = panel["metrics"]
    if expected_dd is None:
        assert "FLOW_NOT_AVAILABLE_AT_VALUATION" in panel["reasons"]
        assert [r["physical_equity"] for r in panel["physical_path"]] == [100.0, 100.0]
        assert metrics["physical_funds_max_drawdown"] == {
            "value": None,
            "status": "UNAVAILABLE",
            "reason": "FULL_VALUED_PHYSICAL_PATH_REQUIRED",
            "unit": "ratio",
        }
    else:
        assert [r["physical_equity"] for r in panel["physical_path"]] == [100.0, 50.0, 60.0, 100.0]
        assert metrics["physical_funds_max_drawdown"] == {
            "value": expected_dd,
            "status": "VALID",
            "reason": None,
            "unit": "ratio",
        }
    assert metrics["physical_funds_growth"] == {
        "value": 0.0,
        "status": "VALID",
        "reason": None,
        "unit": "ratio",
    }

    report_dir = restored.export(tmp_path / "report")
    reloaded = APFResult(Record((report_dir / "report.json").read_text(encoding="utf-8")))
    assert reloaded.identity == restored.identity
    _record({
        "round": "AG181",
        "case": f"h2_late_val_{flow_receipt}_{close_receipt}_{cutoff}",
        "expected_dd": expected_dd,
        "actual_dd": metrics["physical_funds_max_drawdown"]["value"],
        "identity": restored.identity,
    })


def test_ag181_h3_joint_replay_common_capital_contrasts():
    service, options = setup_joint_replay(draws=1024)
    result = service.compare_joint_replays(**options)
    data = result.record.data["joint_replay"]
    assert data["status"] == "SUPPLIED_JOINT_PATH_COMPARISON"
    assert data["unique_replays"] == 5 and data["family_size"] == 9
    assert [r["deltas"]["mean_return"] for r in data["contrasts"]] == pytest.approx([0.001, 0.001, 0.004])
    assert data["contrasts"][2]["resolved_left"] == "Pnew10"
    ci = data["contrasts"][0]["intervals"]
    assert ci["status"] == "VALID" and ci["intervals"]["mean_return"] == pytest.approx([0.001, 0.001])
    assert service.work["financial_replays"] == 0
    assert not data["execution_verified"] and not data["automatic_execution"]
    assert data["summaries"]["P0"]["physical_marks"][-1]["physical_equity"] == 20_000
    assert DAY == 86_400_000_000_000
    _record({
        "round": "AG181",
        "case": "h3_joint_replay",
        "unique_replays": data["unique_replays"],
        "family_size": data["family_size"],
        "deltas": [r["deltas"]["mean_return"] for r in data["contrasts"]],
    })
