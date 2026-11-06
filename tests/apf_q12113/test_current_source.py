"""Current Q121-13 financial isolation, not a rewritten historical source lock."""
import hashlib
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "b618ca6"


def test_raw_financial_sources_and_legacy_scientific_contracts_are_unchanged():
    changes = subprocess.check_output(["git","diff","--name-only",BASELINE,"--",
        "rust","src/quantbt/core","src/quantbt/backends","src/quantbt/endpoint.py",
        "src/quantbt/walkforward.py","src/quantbt/optimization","src/quantbt/metrics/performance.py",
        "src/quantbt/metrics/report_contracts.py"],cwd=ROOT,text=True)
    assert changes == "", changes


def test_prior_exact_native_and_public_artifacts_are_retained():
    path = ROOT/".maturin/q121-12/attempt-001/native-wheel-v2/quantbt_native-0.4.3-cp312-cp312-manylinux_2_34_x86_64.whl"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "a52a0a9d55edcb0d6f87c32f4f71a0716134fcc6a20569f19fb99930bccbd024"
