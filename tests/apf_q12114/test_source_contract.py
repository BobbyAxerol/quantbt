"""Current APF isolation, not a rewritten historical MET source certificate."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def test_financial_and_wfo_authorities_are_unchanged_from_q12113_exit():
    changed = subprocess.check_output(["git","diff","--name-only","9800fea","--",
        "rust","src/quantbt/core","src/quantbt/backends","src/quantbt/endpoint.py","src/quantbt/walkforward.py",
        "src/quantbt/optimization","src/quantbt/metrics"],cwd=ROOT,text=True)
    assert not changed,changed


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
