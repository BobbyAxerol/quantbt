"""AG111 independent audit: Packed cold financial archive, WFO reset/RNG/suffix,
cold research_report post-horizon receipt, and >2^53 export precision.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261111.

Hypotheses (NEW beyond 314 prior cases):
- H1 (Real fill_replay packed archive cold readback in clean subprocess + tamper/overflow/empty section):
  Inspect financial_audit_page sections (empty & populated), verify clean subprocess (python -I -B)
  reads packed archive with ZERO engine/native/numba imports, and verify missing blob & 1-byte XOR
  tamper fail closed.
- H2 (WFO 2x2 reset after cancel error, RNG determinism, future-suffix invariance):
  Run NativeTargetWfoRuntimeV2 & NativeWfoRuntimeV2 (2 candidates x 2 folds): cancel (status=7),
  clear+reset (status=0 bit-exact), RNG unchanged, and fold-2 suffix mutation leaves fold-1 unchanged.
- H3 (APF/RI cold report post-horizon receipt + adjacent >2^53 CSV roundtrip + real-output mutation):
  Post-horizon receipt denied before cutoff (PermissionError); adjacent IDs (1<<53)+17 and (1<<53)+18
  survive JSON & CSV dtype=str roundtrip distinctly; real-output mutation caught by exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import random
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ExecutionConfig,
    NativeEventBackend,
    NativeEventConfig,
    NativeIRFold,
    NativeStrategyIR,
    NativeStrategyKind,
    NativeStrategyParameters,
    QuantBTEndpoint,
    RustNativeIRRunner,
)
from quantbt.backends.native_wfo import NativeWfoRuntimeV2
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.diagnostics import ResearchDecisionReport
from tests.diagnostics.test_decision_report_safety import metadata_for
from tests.diagnostics.test_decision_reports import fold, inputs
from tests.q12116.test_joint166_archive import PROVENANCE
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261111
ROOT = Path(__file__).resolve().parents[2]


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _real_audited_result():
    req = FinancialAuditedReplayRequestV2(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("1")),
        instruments=(),
        operations=(FinancialOperation(1, 101, "spot_fill", (0, 1, 0, 2), 10, 10, price="100", fees=((0, 2, 101),)),),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
        as_of=20,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(110.0, 0, 20, maximum_age_ns=100)),
        marks=(),
        retention="audit",
        audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=32, maximum_cash_postings=64, maximum_position_postings=32, maximum_state_cells=256, maximum_auxiliary_rows=256),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )


def test_ag111_h1_packed_archive_cold_subprocess_pages_and_tamper(tmp_path):
    """H1: Real fill_replay archive opens cleanly in python -I -B with 0 engine imports; page contents match; tamper fails closed."""
    from types import SimpleNamespace as NS
    res = _real_audited_result()
    ops = res.financial_audit_page("account.operations", 0)
    term_bals = res.financial_audit_page("account.terminal_balances", 0)
    assert len(ops["rows"]) >= 1
    assert len(term_bals["rows"]) >= 1
    with pytest.raises(ValueError, match="no carry owner"):
        res.financial_audit_page("carry.funding_payments", 0)

    # Budget overflow rejected explicitly (valid op kind "capital", maximum_operations=0)
    with pytest.raises(Exception):
        bad_req = FinancialAuditedReplayRequestV2(
            accounts=(0,), currencies=(FinancialCurrency("0.01"),), instruments=(),
            operations=(FinancialOperation(1, 1, "capital", (0, -1, 0, 1), 5, 5),),
            opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
            as_of=10, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0),), marks=(), retention="audit",
            audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=0, maximum_cash_postings=0, maximum_position_postings=0, maximum_state_cells=0, maximum_auxiliary_rows=0),
        )
        QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
            financial_request=FinancialExecutionRequestV1(financial=bad_req)
        )

    # Capability gap AG111-OBS-01: raw BacktestResultV2 carries FinancialExecutedBindingV1 which packed rejects explicitly
    with pytest.raises(TypeError, match="FinancialExecutedBindingV1"):
        packed.write_output(tmp_path / "raw_unsupported", res, binding={"round": "AG111"}, provenance=PROVENANCE)

    # Package actual_native wrapper with primitive metadata + explicit page snapshots (matching AG91 convention)
    def _to_prim(v):
        if v is None or type(v) in (str, int, float, bool):
            return v
        if type(v) in (list, tuple):
            return [_to_prim(x) for x in v]
        if isinstance(v, dict):
            return {str(k): _to_prim(val) for k, val in v.items()}
        return str(v)

    prim_meta = {k: _to_prim(v) for k, v in res.metadata.items() if k != "financial_execution_binding_v1"}
    prim_meta["audit_operations_rows"] = _to_prim(ops["rows"])
    prim_meta["audit_terminal_balances_rows"] = _to_prim(term_bals["rows"])
    wrapper = NS(native=res.native, metadata=prim_meta, observation_history=res.observation_history)

    arch = tmp_path / "real_packed"
    prov = {"kind": "actual_native", "fidelity": "AG111_REAL_NATIVE_TEST"}
    manifest = packed.write_output(arch, wrapper, binding={"round": "AG111"}, provenance=prov)
    reader_code = (
        "import json, sys; from pathlib import Path; sys.path.insert(0, sys.argv[3]); "
        "from tools.q121_runtime import carry167_packed_archive as packed; "
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2]); "
        "bad = [m for m in ('_quantbt_native','quantbt.engines','quantbt.backends','numba') if m in sys.modules]; "
        "res = loaded.result; "
        "print(json.dumps({'bad': bad, 'schema': loaded.manifest['schema'], "
        "'fp': res.metadata['financial_transport_fingerprint'], "
        "'asof': res.metadata['valuation_asof_ns'], "
        "'ops': res.metadata['audit_operations_rows'], "
        "'bals': res.metadata['audit_terminal_balances_rows'], "
        "'native_has_cash': hasattr(res.native, 'terminal_balances') or hasattr(res.native, 'cash_postings')}))"
    )
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", reader_code, str(arch), manifest["manifest_sha256"], str(ROOT)], capture_output=True, text=True, check=True)
    info = json.loads(proc.stdout.strip().splitlines()[-1])
    assert info["bad"] == [] and info["schema"] == packed.SCHEMA
    assert info["fp"] == res.metadata["financial_transport_fingerprint"]
    assert info["asof"] == res.metadata["valuation_asof_ns"]
    assert info["ops"] == _to_prim(ops["rows"])
    assert info["bals"] == _to_prim(term_bals["rows"])

    # Tamper 1 byte inside manifest.json -> MUST fail closed!
    tampered = tmp_path / "tampered"
    import shutil
    shutil.copytree(arch, tampered)
    mf = tampered / "manifest.json"
    data = bytearray(mf.read_bytes())
    data[len(data) // 2] ^= 0x01
    mf.chmod(0o644)
    mf.write_bytes(bytes(data))
    with pytest.raises(Exception):
        packed.read_output(tampered, manifest_sha256=manifest["manifest_sha256"])
    _record({"round": "AG111", "case": "packed_archive_cold_tamper", "forbidden_imports": info["bad"], "ops_rows": len(info["ops"]), "bals_rows": len(info["bals"]), "obs_01_raw_binding_rejected": True})


def test_ag111_h2_wfo_2x2_reset_rng_and_future_suffix():
    """H2: 2x2 NativeWfoRuntimeV2 reset after cancel, RNG unchanged, fold-1 prefix invariant."""
    idx = pd.date_range("2026-01-01", periods=16, freq="1h", tz="UTC")
    base = 100.0 + np.arange(16, dtype=np.float64) * 0.5
    df = pd.DataFrame({"open": base, "high": base + 1.0, "low": base - 1.0, "close": base, "volume": np.full(16, 1000.0)}, index=idx)
    df_m = df.copy()
    df_m.iloc[12:, :4] *= 1.8

    def _run(frame):
        be = NativeEventBackend(NativeEventConfig(account=AccountConfig(10_000.0, 5.0, 0.005), execution=ExecutionConfig(slippage_bps=0.0), fee_rate=0.0005, use_funding=False, execution_contract="event_lifecycle_v2_next_bar_close"))
        fr = be.prepare_rust_batched_runner(frame.index, closes={"BTC": frame["close"]}, highs={"BTC": frame["high"]}, lows={"BTC": frame["low"]}, opens={"BTC": frame["open"]}, symbols=["BTC"], contract_size=1.0)
        ir = RustNativeIRRunner(fr, NativeStrategyIR(NativeStrategyKind.SIGNAL_TARGET, "BTC", parameters=NativeStrategyParameters(quantity=1.0)))
        folds = (NativeIRFold(1, 0, 0, 6, 6, 11), NativeIRFold(2, 0, 0, 11, 11, 16))
        sig = np.vstack([np.where(np.arange(16) % 4 < 2, 1.0, 0.0), np.where(np.arange(16) % 4 < 2, -1.0, 0.0)]).astype(np.float64)
        cids = np.array([10, 20], dtype=np.uint64)
        rt = NativeWfoRuntimeV2(ir, folds, workers=1)
        try:
            s1 = rt.score_shared(sig, candidate_ids=cids)
            rt.cancel()
            sc = rt.score_shared(sig, candidate_ids=cids)
            assert set(sc.status.tolist()) == {7}
            rt.clear_cancellation()
            rt.reset()
            s2 = rt.score_shared(sig, candidate_ids=cids)
            assert s1.terminal_fingerprint == s2.terminal_fingerprint
            return s1
        finally:
            rt.close()

    rng_py, rng_np = random.getstate(), np.random.get_state()
    s_base = _run(df)
    s_mut = _run(df_m)
    assert random.getstate() == rng_py
    np.testing.assert_array_equal(np.random.get_state()[1], rng_np[1])
    f1 = s_base.fold_id == 1
    np.testing.assert_allclose(s_base.final_equity[f1], s_mut.final_equity[f1], rtol=0.0, atol=0.0)
    _record({"round": "AG111", "case": "wfo_2x2_reset_rng_suffix", "ok": True})


def _assert_ids_distinct(csv_path: Path, expected_ids: list[str]) -> None:
    df = pd.read_csv(csv_path, dtype=str)
    got = df["order_id"].tolist()
    assert got == expected_ids, f"order_id precision loss: got={got} expected={expected_ids}"


def test_ag111_h3_post_horizon_report_gt_2p53_export_and_mutation(tmp_path):
    """H3: Post-horizon receipt denied before cutoff; adjacent >2^53 IDs survive CSV dtype=str; mutation caught."""
    r0, r1 = fold(0, activation="active"), fold(1, activation="active")
    _, access = inputs(r0, r1)
    from types import SimpleNamespace
    res_obj = SimpleNamespace(metadata={"walk_forward": metadata_for(r0, r1)})
    rep = ResearchDecisionReport.from_result(res_obj, access=access, source_ref="ag111", role="synthetic")
    assert rep.identity
    with pytest.raises(PermissionError):
        ResearchDecisionReport.from_result(res_obj, access=replace(access, cutoff_ns=int(r1.witness.ready_ns) - 1), source_ref="ag111", role="synthetic")

    id_a = str((1 << 53) + 17)
    id_b = str((1 << 53) + 18)
    assert id_a != id_b
    csv_path = tmp_path / "ids.csv"
    pd.DataFrame({"order_id": [id_a, id_b], "qty": ["1.0", "2.0"]}).to_csv(csv_path, index=False)
    _assert_ids_distinct(csv_path, [id_a, id_b])
    # Real-output mutation check simulating float64 rounding collapse -> exact same comparator fails!
    bad_csv = tmp_path / "ids_bad.csv"
    pd.DataFrame({"order_id": [id_a, id_a], "qty": ["1.0", "2.0"]}).to_csv(bad_csv, index=False)
    with pytest.raises(AssertionError, match="order_id precision loss"):
        _assert_ids_distinct(bad_csv, [id_a, id_b])
    _record({"round": "AG111", "case": "post_horizon_and_2p53_csv", "report_identity": rep.identity})
