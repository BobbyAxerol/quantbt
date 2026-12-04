"""Exact absolute-NAV display predicate without source Figure allocation."""
import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATHS = (("src/quantbt/viz/domain_renderer.py","absolute_nav"),
         ("tools/q121_runtime/visual166_oracle.py","absolute"))


@pytest.mark.parametrize("key,expected", (("equity",True),("native_history:nav",True),
    ("canonical:unit",True),("canonical:physical",True),("drawdown",False),
    ("native_history:wallet:0:0",False),("native_fees",False),("nav",False)))
@pytest.mark.parametrize("path,variable",PATHS)
def test_native_nav_uses_absolute_axis_without_changing_existing_semantics(path,variable,key,expected):
    tree = ast.parse((ROOT/path).read_text())
    assignments = [n for n in ast.walk(tree) if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Name) and t.id == variable for t in n.targets)]
    assert len(assignments) == 1
    expression = ast.Expression(assignments[0].value)
    assert eval(compile(expression,path,"eval"),{"__builtins__":{}},{"panel":SimpleNamespace(key=key)}) is expected
