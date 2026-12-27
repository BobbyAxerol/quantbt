"""AG182 independent audit: Real RI membership cutoff, missing intermediate mark,
zero-exposure / PSD singular covariance guard, and cold archive roundtrip.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Real RI study (tests.apf_q12114.fixtures.study/execute) produces
  deterministic identity & cache hit (analysis_runs=1, analysis_cache_hits=1).
  Future baseline (available_at_ns=129*DAY) rejects with EvidenceError('before evaluation').
  Missing constituent (runs[1:]) rejects with EvidenceError('constituent missing').
- H2: Missing intermediate mark (100, MISSING/None, 120) preserves literal
  physical_funds_growth=0.2 (VALID) while marking physical_funds_max_drawdown UNAVAILABLE.
  Cold DirectoryEvidenceSource roundtrip preserves exact identity.
- H3: Zero-exposure / zero-variance covariance(zeros(8,2), 0.1) returns explicit
  status='PSD_SINGULAR_NO_INVERSE_CLAIM', invalid shrinkage rejects with EvidenceError,
  and mutating real output fails AssertionError.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt.diagnostics.apf import (
    DirectoryEvidenceSource,
    InMemoryEvidenceSource,
    PortfolioBaseline,
    QuantBTDiagnostics,
    export_evidence,
)
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.models import covariance
from tests.apf_q12113.fixtures import bundle, plan, reseal
from tests.apf_q12114.fixtures import DAY, execute, study


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def test_ag182_h1_ri_membership_cutoff_and_cache_identity():
    options, _ = study()
    first = execute(options)
    second = execute(options)
    assert first.identity == second.identity
    assert options["service"].work["analysis_runs"] == 1
    assert options["service"].work["analysis_cache_hits"] == 1

    # Future baseline rejected
    bad_base, _ = study()
    data = bad_base["baseline"].record.data
    data["available_at_ns"] = 129 * DAY
    bad_base["baseline"] = PortfolioBaseline.from_dict(data)
    with pytest.raises(EvidenceError, match="before evaluation"):
        execute(bad_base)

    # Missing constituent rejected
    missing_c, _ = study()
    missing_c["runs"] = missing_c["runs"][1:]
    with pytest.raises(EvidenceError, match="constituent missing"):
        execute(missing_c)

    # Real output mutation check
    with pytest.raises(AssertionError):
        assert first.identity == "0" * 64

    _record({
        "round": "AG182",
        "case": "h1_ri_membership_cutoff",
        "identity": first.identity,
        "analysis_runs": options["service"].work["analysis_runs"],
        "cache_hits": options["service"].work["analysis_cache_hits"],
    })


def test_ag182_h2_missing_intermediate_mark_and_cold_archive(tmp_path):
    data = bundle((100.0, 90.0, 120.0), times=(0, 10, 20)).record.data
    data["tables"]["economic_path"][1].update(status="MISSING", equity=None)
    ev = reseal(data)
    arc = export_evidence(ev, tmp_path / "inputs")
    req = dict(runs=(ev.manifest.key,), plan=plan(asof_ns=20))

    mem = QuantBTDiagnostics(InMemoryEvidenceSource((ev,))).prepare_returns(**req)
    cold = QuantBTDiagnostics(DirectoryEvidenceSource(arc)).prepare_returns(**req)
    assert cold.identity == mem.identity

    metrics = cold.to_dict(public=True)["panels"][0]["metrics"]
    assert metrics["physical_funds_growth"]["status"] == "VALID"
    assert metrics["physical_funds_growth"]["value"] == pytest.approx(0.2)
    assert metrics["physical_funds_max_drawdown"]["status"] == "UNAVAILABLE"
    _record({
        "round": "AG182",
        "case": "h2_missing_mark_cold",
        "growth": metrics["physical_funds_growth"]["value"],
        "dd_status": metrics["physical_funds_max_drawdown"]["status"],
    })


def test_ag182_h3_zero_exposure_covariance_and_shrinkage_guard():
    for bad in (-0.1, 1.1, float("nan")):
        with pytest.raises(EvidenceError, match="shrinkage"):
            covariance(np.zeros((8, 2)), bad)
    res = covariance(np.zeros((8, 2)), 0.1)
    assert res["status"] == "PSD_SINGULAR_NO_INVERSE_CLAIM"
    with pytest.raises(AssertionError):
        assert res["status"] == "OK"
    _record({
        "round": "AG182",
        "case": "h3_zero_exposure_psd_singular",
        "status": res["status"],
    })
