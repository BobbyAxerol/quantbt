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


def test_apf_level_r_needs_no_optimizer_plot_native_or_portal_dependency():
    import sys
    code = '''
import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'optuna','sklearn','matplotlib','fastapi','redis','_quantbt_native','quantbt_native','nautilus_trader'}:
            raise AssertionError('APF tried optional runtime: '+fullname)
sys.meta_path.insert(0,Block())
from quantbt import QuantBTDiagnostics, EvidenceBundle, APFPlan
assert not any(n in sys.modules for n in ('optuna','matplotlib','_quantbt_native','fastapi'))
'''
    completed = subprocess.run([sys.executable,"-c",code],cwd=ROOT,capture_output=True,text=True)
    assert completed.returncode == 0, completed.stdout+completed.stderr
