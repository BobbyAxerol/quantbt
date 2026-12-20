"""AG91 independent audit: RI/Q121 tools/q121_runtime cold archive integrity.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261291.

Hypotheses (frozen before running):
- H1 (Synthetic & real-result cold archive roundtrip from clean subprocess):
  Write an archive via carry167_packed_archive.write_output() from:
  (a) a synthetic SimpleNamespace mirroring real native fields + risk_summary()
      + missing-data/unpriceable status, AND
  (b) a real native result produced by QuantBTEndpoint.fill_replay().
  Re-open BOTH archives from a CLEAN subprocess (python -I -B) asserting ZERO
  engine/native/numba imports ('_quantbt_native', 'quantbt.engines',
  'quantbt.backends', 'numba' NOT in sys.modules!).
- H2 (Audit callable preservation gap in limited165/packets.py:61-63):
  _capture() skips EVERY callable except risk_summary(), dropping
  financial_audit_metadata_v1, financial_audit_page_v1,
  financial_stream_metadata_v2, modeled_bar_path_fills_v1, etc.
  Record exactly which public attributes/callables survive cold readback and
  which are silently dropped, carefully distinguishing documented DTO scope
  (carry167_packed_archive docstring: 'no execution') vs cold-readable APIs.
- H3 (Fail-closed tamper/corruption resistance on archive copies):
  On isolated copies in tmp_path:
  * Missing payload blob file -> MUST raise error.
  * Missing segment manifest file -> MUST raise error.
  * Wrong schema/revision string in manifest -> MUST raise error.
  * 1-byte XOR tamper in a blob file -> MUST raise hash/integrity error.
  * 1-byte XOR tamper in manifest.json -> MUST raise hash/integrity error.

Contract & Version: quantbt.q121167.packed.full_output.v1 (carry167_packed_archive),
                    quantbt.q121165.limited.full_output.v1 (limited165/packets.py).
Clock & Cutoff: synthetic archive clocks & real fill_replay clocks.
Oracle: Live in-memory snapshot vs clean-process cold readback.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tools.q121_runtime import carry167_packed_archive as packed
from tests.q12116.test_joint166_archive import PROVENANCE, result as synthetic_result

SEED = 20261291
ROOT = Path(__file__).resolve().parents[2]


def _make_clean_reader_script():
    return """
import json, sys
archive_root = sys.argv[1]
manifest_sha = sys.argv[2]
repo_root = sys.argv[3]
sys.path.insert(0, repo_root)
from pathlib import Path
from tools.q121_runtime import carry167_packed_archive as packed
loaded = packed.read_output(Path(archive_root), manifest_sha256=manifest_sha)
forbidden = [m for m in ("_quantbt_native", "quantbt.engines", "quantbt.backends", "numba") if m in sys.modules]
res = loaded.result
native = res.native
attrs = sorted(a for a in dir(native) if not a.startswith("_"))
info = {
    "forbidden_imports": forbidden,
    "schema": loaded.manifest.get("schema"),
    "complete_output": loaded.manifest.get("complete_output"),
    "capture_complete": loaded.manifest.get("capture_complete"),
    "capture_errors": res.capture_errors,
    "native_type": type(native).__module__ + "." + type(native).__qualname__,
    "native_attrs": attrs,
    "metadata_status": res.metadata.get("status") if isinstance(res.metadata, dict) else None,
    "metadata_missing": res.metadata.get("missing_data") if isinstance(res.metadata, dict) else None,
    "risk_summary_present": hasattr(native, "risk_summary"),
}
print(json.dumps(info))
"""


def _real_native_result():
    req = FinancialAuditedReplayRequestV2(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("1")),
        instruments=(),
        operations=(
            FinancialOperation(1, 101, "spot_fill", (0, 1, 0, 2), 10, 10, price="100", fees=((0, 2, 101),)),
        ),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
        as_of=20,
        reporting_currency=0,
        fx=(
            FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
            FinancialPrice(110.0, 0, 20, maximum_age_ns=100),
        ),
        marks=(),
        retention="audit",
        audit_plan=FinancialAuditPlanV1(
            opening_at=0,
            maximum_operations=32,
            maximum_cash_postings=64,
            maximum_position_postings=32,
            maximum_state_cells=256,
            maximum_auxiliary_rows=256,
        ),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )


def _tamper_one_byte(path: Path):
    data = bytearray(path.read_bytes())
    assert len(data) > 0
    idx = len(data) // 2
    data[idx] ^= 0x01
    path.chmod(0o644)
    path.write_bytes(bytes(data))


def test_ag91_synthetic_archive_clean_subprocess_no_engine_imports(tmp_path):
    """H1: Write synthetic archive & open in clean subprocess with ZERO engine/native/numba imports."""
    value = synthetic_result()
    value.metadata["missing_data"] = {"fx_usd_jpy": "MISSING_STALE"}
    value.native.risk_summary = lambda: {"actual": {"units": [{"nav": None, "status": "unpriceable"}]}}
    archive_dir = tmp_path / "synth_arch"
    manifest = packed.write_output(
        archive_dir, value, binding={"case": "AG91_SYNTH"}, provenance=PROVENANCE
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _make_clean_reader_script(),
         str(archive_dir), manifest["manifest_sha256"], str(ROOT)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(proc.stdout.strip().splitlines()[-1])
    assert info["forbidden_imports"] == [], f"Clean cold reader imported forbidden modules: {info['forbidden_imports']}"
    assert info["schema"] == packed.SCHEMA
    assert info["complete_output"] is True and info["capture_complete"] is True
    assert info["capture_errors"] == []
    assert info["metadata_missing"] == {"fx_usd_jpy": "MISSING_STALE"}
    assert info["risk_summary_present"] is True
    assert info["native_type"] == "types.SimpleNamespace"


def test_ag91_real_native_result_archive_and_callable_audit(tmp_path):
    """H1/H2: Archive a real native result; read cold; explicitly verify dropped callable audit APIs."""
    live = _real_native_result()
    assert callable(getattr(live.native, "financial_audit_metadata_v1", None))
    assert callable(getattr(live.native, "financial_audit_page_v1", None))
    assert callable(getattr(live.native, "risk_summary", None))
    live_meta = live.native.financial_audit_metadata_v1()
    assert live_meta is not None

    # Package the real native object with explicit actual_native provenance
    wrapper = NS(
        native=live.native,
        metadata={"status": "OK", "clock_as_of": 20, "capability": "native_currency_v1"},
        observation_history=NS(buffers={}, header={"complete": True}),
    )
    archive_dir = tmp_path / "real_arch"
    prov = {"kind": "actual_native", "fidelity": "AG91_REAL_NATIVE_TEST"}
    manifest = packed.write_output(
        archive_dir, wrapper, binding={"case": "AG91_REAL"}, provenance=prov
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _make_clean_reader_script(),
         str(archive_dir), manifest["manifest_sha256"], str(ROOT)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(proc.stdout.strip().splitlines()[-1])
    assert info["forbidden_imports"] == []
    assert info["risk_summary_present"] is True
    assert info["capture_errors"] == []
    # H2 check: packets.py:61-63 skips all callables except risk_summary!
    # Verify whether financial_audit_metadata_v1 / financial_audit_page_v1 were silently dropped.
    dropped = [
        name for name in ("financial_audit_metadata_v1", "financial_audit_page_v1")
        if name not in info["native_attrs"]
    ]
    assert dropped == [], (
        f"Archive reports complete_output=True & capture_complete=True but silently dropped "
        f"callable audit APIs {dropped} (limited165/packets.py:61-63 only invokes risk_summary)!"
    )


def test_ag91_fail_closed_missing_blob_missing_segment_wrong_rev_and_1byte_tamper(tmp_path):
    """H3: Copies with missing blob, missing segment, wrong schema revision, or 1-byte tamper MUST fail."""
    base = tmp_path / "base_arch"
    manifest = packed.write_output(
        base, synthetic_result(), binding={"case": "AG91_TAMPER"}, provenance=PROVENANCE
    )
    pin = manifest["manifest_sha256"]

    # 1. Missing blob file
    c_blob = tmp_path / "missing_blob"
    shutil.copytree(base, c_blob)
    blobs = sorted(p for p in (c_blob / "blobs").glob("*.blob"))
    assert len(blobs) >= 1
    blobs[0].unlink()
    with pytest.raises(Exception):
        packed.read_output(c_blob, manifest_sha256=pin)

    # 2. Missing segment manifest
    c_seg = tmp_path / "missing_seg"
    shutil.copytree(base, c_seg)
    segs = sorted(c_seg.glob("segment-*.json"))
    assert len(segs) >= 1
    segs[0].unlink()
    with pytest.raises(Exception):
        packed.read_output(c_seg, manifest_sha256=pin)

    # 3. Wrong schema revision in manifest
    c_rev = tmp_path / "wrong_rev"
    shutil.copytree(base, c_rev)
    mpath = c_rev / "manifest.json"
    mdata = json.loads(mpath.read_text())
    mdata["schema"] = "quantbt.q121167.packed.full_output.v999"
    mpath.chmod(0o644)
    mpath.write_text(json.dumps(mdata))
    with pytest.raises(Exception):
        packed.read_output(c_rev, manifest_sha256=pin)

    # 4. 1-byte tamper in blob file
    c_tblob = tmp_path / "tamper_blob"
    shutil.copytree(base, c_tblob)
    blob_t = sorted((c_tblob / "blobs").glob("*.blob"))[0]
    _tamper_one_byte(blob_t)
    with pytest.raises(Exception):
        packed.read_output(c_tblob, manifest_sha256=pin)

    # 5. 1-byte tamper in manifest.json
    c_tman = tmp_path / "tamper_manifest"
    shutil.copytree(base, c_tman)
    _tamper_one_byte(c_tman / "manifest.json")
    with pytest.raises(Exception):
        packed.read_output(c_tman, manifest_sha256=pin)
