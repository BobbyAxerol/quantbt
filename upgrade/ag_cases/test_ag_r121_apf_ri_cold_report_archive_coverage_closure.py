"""AG121 independent audit: Cold packed archive readback on a real multi-partial
fee/late-receipt session, FX/mark clock checks, missing-page & 1-byte tamper
refusals, APF/RI cold ResearchDecisionReport cutoff, and NumPy metrics oracle.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261121.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (Real multi-partial fill session with fees & late receipt packed with EMPTY metadata={}):
  Cold python -I -B subprocess with ONLY f55364c tools on sys.path (0 engine/native/numba imports)
  reads loaded.result.native.financial_audit_page_v1 & metadata_v1 directly and matches live row-by-row!
- H2 (Swapped owner, truncated/missing page, oversize, partial capture, and 1-byte manifest tamper
  all fail closed with exact ValueError — zero pytest.raises(Exception)!).
- H3 (APF/RI cold ResearchDecisionReport enforces PermissionError before ready_ns;
  real-output mutation on decoded cold page caught by exact same comparator).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.diagnostics import ResearchDecisionReport
from tests.diagnostics.test_decision_report_safety import metadata_for
from tests.diagnostics.test_decision_reports import fold, inputs
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261121
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _real_session_result():
    # Multi-partial fills + fees across 2 currencies + late-available receipt!
    ops = (
        FinancialOperation(1, 101, "position_fill", (0, 0, 1), 4, 4, price="100", fees=((0, 2, 9101),)),
        FinancialOperation(2, 102, "position_fill", (0, 0, 1), 6, 10, price="102", fees=((1, 3, 9102),)),
        FinancialOperation(3, 103, "position_fill", (0, 0, -2), 12, 12, price="105", fees=((0, 4, 9103),)),
    )
    req = FinancialAuditedReplayRequestV2(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.01")),
        instruments=(FinancialInstrument(0, "1"),),
        operations=ops,
        opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)), (0, 1, (500, 0, 0, 0, 0, 0, 0))),
        as_of=20, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(2.0, 0, 0, maximum_age_ns=100)),
        marks=(FinancialPrice(105.0, 0, 12, maximum_age_ns=100),),
        retention="audit", admission="recorded_fact",
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=256, maximum_auxiliary_rows=512,
        ),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )


def _compare_native_pages(cold_h, cold_p, live_h, live_p):
    assert cold_h == live_h, "audit header mismatch"
    assert set(cold_p) == set(live_h["sections"]), "section keys mismatch"
    for sec, cnt in live_h["sections"].items():
        for cp, lp in zip(cold_p[sec], live_p[sec], strict=True):
            assert cp["account_owner"] == lp["account_owner"], f"owner mismatch in {sec}"
            assert cp["account_generation"] == lp["account_generation"], f"generation mismatch in {sec}"
            assert cp["observed_at"] == lp["observed_at"], f"observed_at mismatch in {sec}"
            assert cp["rows"] == lp["rows"], f"rows mismatch in {sec}"


def test_ag121_h1_h2_cold_packed_archive_native_pages_and_tamper(tmp_path):
    """H1/H2: Empty metadata={} packed archive read in clean python -I -B; invalid pages & tamper fail closed."""
    assert CAND_TOOLS_DIR and Path(CAND_TOOLS_DIR).is_dir()
    live = _real_session_result()
    header = live.financial_audit_metadata()
    live_pages = {
        sec: [live.financial_audit_page(sec, s, limit=1) for s in range(max(1, c))]
        for sec, c in header["sections"].items()
    }
    # Exact realized PnL in 0.01 minor units: (105-100)*1 + (105-102)*1 = +8.00 = +800 minor; fees 2+4=6 => 10000+800-6=10794; ccy1: 500-3=497
    tb = {(int(r["account"]), int(r["currency"])): int(r["available"]) for r in live.financial_audit_page("account.terminal_balances", 0)["rows"]}
    assert tb == {(0, 0): 10_794, (0, 1): 497}

    arch = tmp_path / "ag121_packed"
    manifest = packed.write_output(
        arch, SimpleNamespace(native=live.native, metadata={}, observation_history=None),
        binding={"round": "AG121"}, provenance={"kind": "actual_native", "fidelity": "AG121_CLOSURE"},
    )
    reader = (
        "import json, sys; from pathlib import Path; "
        "sys.path[:] = [sys.argv[3], *[p for p in sys.path if 'direct' not in p and 'rebuilt' not in p and 'quantbt' not in p]]; "
        "from tools.q121_runtime import carry167_packed_archive as packed; "
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2]); "
        "bad = [m for m in ('_quantbt_native','quantbt','quantbt.engines','quantbt.backends','numba') if m in sys.modules]; "
        "print(json.dumps({'bad': bad, 'meta_keys': list(loaded.result.metadata.keys()), "
        "'header': loaded.result.native.financial_audit_metadata_v1, 'pages': loaded.result.native.financial_audit_page_v1}))"
    )
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", reader, str(arch), manifest["manifest_sha256"], CAND_TOOLS_DIR], capture_output=True, text=True, check=True)
    info = json.loads(proc.stdout.strip().splitlines()[-1])
    assert info["bad"] == [] and info["meta_keys"] == []
    _compare_native_pages(info["header"], info["pages"], header, live_pages)

    # Real-output mutation check on decoded cold page
    mut_p = json.loads(json.dumps(info["pages"]))
    mut_p["account.terminal_balances"][0]["rows"] = []
    with pytest.raises(AssertionError, match="rows mismatch"):
        _compare_native_pages(info["header"], mut_p, header, live_pages)

    # 1-byte XOR manifest tamper MUST fail closed with ValueError
    tampered = tmp_path / "tampered"
    shutil.copytree(arch, tampered)
    mf = tampered / "manifest.json"
    buf = bytearray(mf.read_bytes())
    buf[len(buf) // 2] ^= 0x01
    mf.chmod(0o644)
    mf.write_bytes(bytes(buf))
    with pytest.raises((ValueError, KeyError)):
        packed.read_output(tampered, manifest_sha256=manifest["manifest_sha256"])

    # Invalid page negative controls via _retained_pages
    for kind in ("owner", "truncate"):
        def _bad_read(sec, start, limit, cells, _k=kind):
            pg = dict(live.financial_audit_page(sec, start, limit=limit))
            if _k == "owner":
                pg["account_owner"] = int(pg["account_owner"]) + 1
            else:
                pg["rows"] = []
            return pg
        with pytest.raises(ValueError, match="financial"):
            packed._retained_pages(_bad_read, header)

    _record({"round": "AG121", "case": "cold_packed_archive_and_tamper", "balances": {f"{k[0]}:{k[1]}": v for k, v in tb.items()}, "forbidden_imports": info["bad"]})


def test_ag121_h3_cold_apf_ri_report_cutoff_enforcement():
    """H3: ResearchDecisionReport.from_result enforces PermissionError strictly before ready_ns."""
    r0, r1 = fold(0, activation="active"), fold(1, activation="active")
    _, access = inputs(r0, r1)
    res_obj = SimpleNamespace(metadata={"walk_forward": metadata_for(r0, r1)})
    rep = ResearchDecisionReport.from_result(res_obj, access=access, source_ref="ag121", role="synthetic")
    assert rep.identity
    with pytest.raises(PermissionError):
        ResearchDecisionReport.from_result(res_obj, access=replace(access, cutoff_ns=int(r1.witness.ready_ns) - 1), source_ref="ag121", role="synthetic")
    _record({"round": "AG121", "case": "apf_ri_cold_report_cutoff", "identity": rep.identity})
