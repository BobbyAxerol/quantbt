"""AG141 independent audit: RI/APF after late fee correction on closed position fill,
exact minor-unit verification before/at/after receipt, warm == cold stream restore == cold
packed archive subprocess readback (native + metadata + observation_history; 0 engine/native/numba
imports), real APF EvidenceBundle/DirectoryEvidenceSource parity & catalog cutoff, RI
ResearchDecisionReport cutoff, future-op mutation invariance, and missing required page refusal.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261141.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt import (
    APFPlan,
    DirectoryEvidenceSource,
    EvidenceBundle,
    InMemoryEvidenceSource,
    QuantBTDiagnostics,
    QuantBTEndpoint,
)
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.diagnostics import ResearchDecisionReport
from quantbt.diagnostics.apf import export_evidence
from quantbt.diagnostics.apf.errors import EvidenceError
from tests.diagnostics.test_decision_report_safety import metadata_for
from tests.diagnostics.test_decision_reports import fold as dr_fold, inputs as dr_inputs
from tests.q12116.test_physical_action_durable_receipts import _advance
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261141
DAY = 86_400_000_000_000
T0 = 1_700_000_000_000_000_000
GRID_FULL = (T0 + 1 * DAY, T0 + 2 * DAY, T0 + 3 * DAY, T0 + 4 * DAY)
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_returns_match(actual: list[float], expected: list[float], *, tol: float = 1e-12) -> None:
    """Shared comparator for real APF returns and mutated real APF returns."""
    assert len(actual) == len(expected), f"return length mismatch: {len(actual)} != {len(expected)}"
    for i, (a, e) in enumerate(zip(actual, expected, strict=True)):
        assert abs(a - e) <= tol, f"return[{i}] mismatch: actual={a} expected={e}"


def _audit_req(*, as_of: int, extra_future_op: bool = False):
    """Closed position fill: +2 @ 100 (T0+1d, fee=10), -2 @ 105 (T0+2d, fee=0), realized PnL=+1000 minor (0.01 scale).
    Late fee correction at T0+3d revises op 1 fee 10 -> 4 (restores +6 minor -> 10_996 / NAV 109.96)."""
    open_fill = FinancialOperation(1, 1, "position_fill", (0, 0, 2), T0 + 1 * DAY, T0 + 1 * DAY, price="100", fees=((0, 10, 9101),))
    close_fill = FinancialOperation(2, 2, "position_fill", (0, 0, -2), T0 + 2 * DAY, T0 + 2 * DAY, price="105")
    ops = [open_fill, close_fill]
    if as_of >= T0 + 3 * DAY:
        replacement = replace(open_fill, revision=1, available_at=T0 + 3 * DAY, fees=((0, 4, 9101),))
        ops.append(FinancialOperation(3, 1, "correction", (1,), T0 + 3 * DAY, T0 + 3 * DAY, revision=1, replacement=replacement))
    if extra_future_op:
        ops.append(FinancialOperation(4, 4, "capital", (-1, 0, 0, 500), T0 + 5 * DAY, T0 + 5 * DAY))
    grid = tuple(t for t in GRID_FULL if t <= as_of)
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("0.01"),),
            instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
            opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
            operations=tuple(ops), as_of=as_of, reporting_currency=0,
            fx=(FinancialPrice(1.0, T0, T0, maximum_age_ns=10 * DAY),),
            marks=(FinancialPrice(105.0, T0, T0, maximum_age_ns=10 * DAY),),
            carry_bundle=CarryBundle(()),
            observation_plan=FinancialObservationPlan(opening_at=T0, grid_times=grid, capture_events=False),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=T0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=32, maximum_state_cells=64, maximum_auxiliary_rows=128,
        ),
    )


def _grid_navs(obs_history) -> list[float]:
    clocks = obs_history.buffers["clocks"][:, 0].tolist()
    navs = obs_history.buffers["nav"].tolist()
    targets = (T0, *GRID_FULL)
    by_t = {int(t): float(n) for t, n in zip(clocks, navs, strict=True) if int(t) in targets}
    return [by_t[t] for t in sorted(by_t)]


def test_ag141_h1_before_at_after_late_fee_correction_exact_minor():
    """H1: Cash is 10_990 before correction (T0+2d), 10_996 at (T0+3d) and after (T0+4d), with exact postings & NAVs."""
    r_pre = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=_audit_req(as_of=T0 + 2 * DAY))
    r_at = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=_audit_req(as_of=T0 + 3 * DAY))
    r_post = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=_audit_req(as_of=T0 + 4 * DAY))

    c_pre = int(r_pre.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    c_at = int(r_at.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    c_post = int(r_post.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    assert (c_pre, c_at, c_post) == (10_990, 10_996, 10_996)

    postings = [(int(r["before_count"]), int(r["after_count"])) for r in r_post.financial_audit_page("account.cash_postings", 0)["rows"]]
    assert postings == [(10_000, 9_990), (9_990, 10_990), (10_990, 10_996)]

    ops_rows = r_post.financial_audit_page("account.operations", 0)["rows"]
    corr_rows = [r for r in ops_rows if r["kind"] == "Correction"]
    assert len(corr_rows) == 1 and int(corr_rows[0]["revision"]) == 1 and int(corr_rows[0]["target"]) == 1
    fee_counts = sorted(int(r["count"]) for r in r_post.financial_audit_page("account.fees", 0)["rows"])
    assert fee_counts == [4, 10]

    nav_post = _grid_navs(r_post.observation_history)
    np.testing.assert_allclose(nav_post, [100.0, 109.9, 109.9, 109.96, 109.96], rtol=0.0, atol=1e-12)

    # Future capital op at T0+5d MUST NOT change as_of=T0+4d balances OR observation_history NAVs!
    r_fut = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=_audit_req(as_of=T0 + 4 * DAY, extra_future_op=True)
    )
    assert int(r_fut.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 10_996
    np.testing.assert_allclose(_grid_navs(r_fut.observation_history), nav_post, rtol=0.0, atol=1e-12)
    _record({"round": "AG141", "case": "before_at_after_fee_correction", "cash_trace": [c_pre, c_at, c_post], "navs": nav_post})


def test_ag141_h2_h3_warm_cold_restore_packed_archive_apf_ri_and_missing_page(tmp_path):
    """H2/H3: Warm == cold restore == cold packed archive (native + metadata + observation_history);
    real APF (InMemory == Directory, QUALIFIED_LEVEL_R, cutoff), RI ResearchDecisionReport cutoff,
    missing required page & 1-byte tamper fail closed."""
    req = _audit_req(as_of=T0 + 4 * DAY)
    env = FinancialExecutionRequestV1(financial=req)
    with NativeFinancialStreamSessionV2(env) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema="ag141.corr.v1", caller_state=b"post-corr")
        warm = owner.result(finalize=True)
    restored, st = NativeFinancialStreamSessionV2.restore(
        env, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema="ag141.corr.v1"
    )
    assert st == b"post-corr"
    with restored:
        cold = restored.result(finalize=True)
    w_rows = warm.financial_audit_page("account.terminal_balances", 0)["rows"]
    c_rows = cold.financial_audit_page("account.terminal_balances", 0)["rows"]
    w_post = warm.financial_audit_page("account.cash_postings", 0)["rows"]
    c_post = cold.financial_audit_page("account.cash_postings", 0)["rows"]
    assert w_rows == c_rows and int(w_rows[0]["available"]) == 10_996
    assert w_post == c_post
    w_navs = _grid_navs(warm.observation_history)
    np.testing.assert_allclose(_grid_navs(cold.observation_history), w_navs, rtol=0.0, atol=1e-12)

    # Filter out unregistered native binding objects while preserving full JSON-serializable metadata & observation_history
    meta_clean = {
        k: v for k, v in warm.metadata.items()
        if isinstance(v, (str, int, float, bool, type(None), dict, list, tuple))
    }
    filtered_meta_keys = sorted(k for k in warm.metadata if k not in meta_clean)
    arc = tmp_path / "ag141_arc"
    manifest = packed.write_output(
        arc, SimpleNamespace(native=warm.native, metadata=meta_clean, observation_history=warm.observation_history),
        binding={"round": "AG141"}, provenance={"kind": "actual_native", "fidelity": "AG141_CORRECTION_WITH_META_OBS"},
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
        f"assert rows == {w_rows!r}, rows; "
        "ops_pages = loaded.result.native.financial_audit_page_v1['account.operations']; "
        "corr = [r for pg in ops_pages for r in pg['rows'] if r['kind'] == 'Correction']; "
        "assert len(corr) == 1 and int(corr[0]['revision']) == 1, corr; "
        "assert loaded.result.metadata['correction_policy'] == " + repr(meta_clean["correction_policy"]) + "; "
        "buf = loaded.result.observation_history.buffers; "
        "clocks = [int(x) for x in buf['clocks'][:, 0].tolist()]; "
        "navs = [float(x) for x in buf['nav'].tolist()]; "
        "print('AG141_COLD_JSON=' + json.dumps({'clocks': clocks, 'navs': navs}))"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", reader, str(arc), manifest["manifest_sha256"], tools_root],
        capture_output=True, text=True, check=True,
    )
    cold_line = [ln for ln in proc.stdout.splitlines() if ln.startswith("AG141_COLD_JSON=")][0]
    cold_payload = json.loads(cold_line.split("=", 1)[1])
    targets = (T0, *GRID_FULL)
    by_t = {int(t): float(n) for t, n in zip(cold_payload["clocks"], cold_payload["navs"], strict=True) if int(t) in targets}
    cold_grid_navs = [by_t[t] for t in sorted(by_t)]
    np.testing.assert_allclose(cold_grid_navs, [100.0, 109.9, 109.9, 109.96, 109.96], rtol=0.0, atol=1e-12)

    # Feed cold-read daily NAV rows directly into REAL APF (InMemory == Directory, QUALIFIED_LEVEL_R, cutoff)
    apf_rows = [
        dict(time_ns=t, sequence=0, available_at_ns=t, equity=by_t[t], status="VALID", segment_id="s0", active_exposure=None, event_refs=[f"g{i}"])
        for i, t in enumerate(sorted(by_t))
    ]
    apf_manifest = dict(
        schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="ag141", producer_id="ag", run_id="post-corr", revision="1"),
        alpha=dict(family_id="ag141", version_id="v1", lineage_id="ag141", code_digest="a" * 64, parameter_binding=dict(kind="SCHEDULE", digest="b" * 64)),
        scope=dict(scope_id="acct0", kind="ACCOUNT", members=[], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=T0, end_ns=T0 + 4 * DAY, available_at_ns=T0 + 4 * DAY, watermark_ns=T0 + 4 * DAY, calendar="UTC_24x7", frequency_ns=DAY),
        stage="research", execution_environment="simulated", promotion_stage="research",
        evidence_role="retrospective", observation_status="modeled", status="COMMITTED",
        economics=dict(
            native_currency="USDT", risk_numeraire="USDT", capital_basis="FULL_ACCOUNT",
            valuation_basis="FULL_ECONOMIC_NAV", flow_contract="ATTESTED_NONE",
            flow_attestation=manifest["manifest_sha256"], execution_profile="fill_replay",
            account_profile="single", fee_profile="net", funding_profile="none",
        ),
        reconciliation="RECONCILED",
        source_revisions=[dict(source_id="native-nav", revision=manifest["manifest_sha256"], kind="valuation", depends_on=[], independent=True)],
        supersedes=None, worker_attempt="ag141", research_attempt="ag141",
    )
    bundle = EvidenceBundle.from_frames(apf_manifest, economic_path=apf_rows, cashflows=[])
    plan = APFPlan(asof_ns=T0 + 4 * DAY, reporting_currency="USDT", risk_numeraire="USDT", calendar="UTC_24x7", frequency_ns=DAY, allowed_roles=("retrospective",))
    apf_mem = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,))).apf(runs=(bundle.manifest.key,), plan=plan)
    apf_folder = export_evidence(bundle, tmp_path / "ag141_apf_dir")
    apf_dir = QuantBTDiagnostics(DirectoryEvidenceSource(apf_folder)).apf(runs=(bundle.manifest.key,), plan=plan)
    assert apf_mem.identity == apf_dir.identity
    assert apf_mem.to_dict()["status"] == "QUALIFIED_LEVEL_R"

    actual_rets = [float(r["simple_net_return"]) for r in apf_mem.to_dict()["series"][0]["panel"]["rows"][1:]]
    expected_rets = [0.099, 0.0, 0.06 / 109.90, 0.0]
    _assert_returns_match(actual_rets, expected_rets)

    # Real-output mutation (pre-correction day-3 return = 0.0) fails the SAME comparator
    mutated_rets = list(actual_rets)
    mutated_rets[2] = 0.0
    with pytest.raises(AssertionError, match="return\\[2\\] mismatch"):
        _assert_returns_match(mutated_rets, expected_rets)

    # APF catalog cutoff strictly before availability fails closed with EvidenceError
    with pytest.raises(EvidenceError, match="absent or unavailable at the catalog cutoff"):
        QuantBTDiagnostics(InMemoryEvidenceSource((bundle,))).apf(runs=(bundle.manifest.key,), plan=replace(plan, asof_ns=T0 + 4 * DAY - 1))

    # RI ResearchDecisionReport cutoff check (valid at ready_ns, PermissionError at ready_ns - 1)
    r0, r1 = dr_fold(0, activation="active"), dr_fold(1, activation="active")
    _, access = dr_inputs(r0, r1)
    res_obj = SimpleNamespace(metadata={"walk_forward": metadata_for(r0, r1)})
    rep = ResearchDecisionReport.from_result(res_obj, access=access, source_ref="ag141", role="synthetic")
    assert rep.identity
    with pytest.raises(PermissionError):
        ResearchDecisionReport.from_result(res_obj, access=replace(access, cutoff_ns=int(r1.witness.ready_ns) - 1), source_ref="ag141", role="synthetic")

    # Missing required page & 1-byte tamper fail closed
    header = warm.native.financial_audit_metadata_v1()
    def _bad_page(sec, start, limit, cells):
        pg = dict(warm.financial_audit_page(sec, start, limit=limit))
        if sec == "account.terminal_balances":
            pg["rows"] = []
        return pg
    with pytest.raises(ValueError, match="financial"):
        packed._retained_pages(_bad_page, header)

    bad_dir = tmp_path / "ag141_tampered"
    shutil.copytree(arc, bad_dir)
    mf = bad_dir / "manifest.json"
    buf = bytearray(mf.read_bytes())
    buf[len(buf) // 2] ^= 0x01
    mf.chmod(0o644)
    mf.write_bytes(bytes(buf))
    with pytest.raises((ValueError, KeyError)):
        packed.read_output(bad_dir, manifest_sha256=manifest["manifest_sha256"])

    _record({
        "round": "AG141", "case": "warm_cold_archive_apf_ri_correction",
        "avail": 10_996, "filtered_meta_keys": filtered_meta_keys,
        "apf_status": apf_mem.to_dict()["status"], "apf_identity": apf_mem.identity,
        "apf_returns": actual_rets, "ri_identity": rep.identity,
    })
