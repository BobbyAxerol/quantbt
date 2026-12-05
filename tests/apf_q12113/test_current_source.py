"""Current Q121-13 financial isolation, not a rewritten historical source lock."""
import hashlib
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "b618ca6"


def test_financial_and_scientific_source_matches_reviewed_q121_successor():
    from tools.q121_runtime.current_source import CURRENT_SOURCE_COMMIT, convergence_profile
    result = convergence_profile().verify()
    assert result["source_commit"] == CURRENT_SOURCE_COMMIT
    assert result["status"] == "PASS_EXACT_CURRENT_SOURCE_ONLY"
    assert not result["historical_financial_invariance_claim_reissued"]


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
