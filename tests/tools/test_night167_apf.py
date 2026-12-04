"""Cold source boundaries for isolated descriptive APF measurement."""
import ast
from pathlib import Path


ROOT=Path(__file__).resolve().parents[2]


def test_all_current_n04_harness_sources_compile_without_import_or_execution():
    for path in (ROOT/'tools/q121_runtime').glob('night167*.py'):
        compile(path.read_bytes(),str(path),'exec')


def test_apf_library_imports_follow_explicit_selected_arm_isolation():
    path=ROOT/'tools/q121_runtime/night167_apf.py'
    tree=ast.parse(path.read_bytes())
    assert not any(isinstance(node,ast.ImportFrom) and node.module.startswith('quantbt')
        for node in tree.body)
    run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run')
    text=ast.unparse(run)
    assert text.index('protocol.isolate(session)')<text.index('from quantbt.diagnostics.apf import')
    assert 'financial_replays' in text and 'service.clear()' in text


def test_apf_repeats_are_fixed_and_no_account_or_optimizer_api_is_called():
    tree=ast.parse((ROOT/'tools/q121_runtime/night167_apf.py').read_bytes())
    calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
    assert 'range' in calls
    assert any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='range'
        and len(n.args)==1 and isinstance(n.args[0],ast.Constant) and n.args[0].value==5 for n in ast.walk(tree))
    assert not any(name.endswith(('.backtest','.simulate','.optimize','.execute_window')) for name in calls)
