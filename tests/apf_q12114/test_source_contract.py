"""Current APF isolation, not a rewritten historical MET source certificate."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def test_financial_and_wfo_authorities_match_reviewed_q121_successor():
    from tools.q121_runtime.current_source import CURRENT_SOURCE_COMMIT, convergence_profile
    result = convergence_profile().verify()
    assert result["source_commit"] == CURRENT_SOURCE_COMMIT
    assert result["status"] == "PASS_EXACT_CURRENT_SOURCE_ONLY"
    assert not result["native_artifacts_qualified"]


def test_no_replay_occurs_when_only_return_analysis_is_requested():
    import sys
    code = '''
import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'_quantbt_native','optuna','sklearn','fastapi','matplotlib'}:
            raise AssertionError('unexpected dependency: '+fullname)
sys.meta_path.insert(0,Block())
from quantbt.diagnostics.apf import APFRecipe,APFMandate,QuantBTDiagnostics
from tests.apf_q12114.fixtures import study,execute
from dataclasses import replace
options,_=study()
options['analysis_recipe']=replace(options['analysis_recipe'],draws=2)
result=execute(options)
assert result.to_dict()['analysis']['contribution']['surface']
assert options['service'].work['financial_replays']==0
'''
    value = subprocess.run([sys.executable,"-c",code],cwd=ROOT,capture_output=True,text=True)
    assert value.returncode==0,value.stdout+value.stderr
