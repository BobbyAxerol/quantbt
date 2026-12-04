"""The real decoder's AttributeError remains original through cold custody."""
import ast
from contextlib import contextmanager
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest


@pytest.mark.parametrize("auxiliary", [None, "result", "capture", "close"])
def test_attribute_rejection_is_preserved_and_partial_is_captured(monkeypatch, auxiliary):
    path=Path(__file__).resolve().parents[2]/"tools/q121_runtime/native_work167_public_worker.py"
    tree=ast.parse(path.read_bytes());node=next(n for n in tree.body if getattr(n,"name",None)=="raw_rejection")
    namespace=dict(require=lambda value,why:None)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),"exec"),namespace)
    original=AttributeError("NoneType has no attribute command_id")
    partial=NS(actual_work="registered detached partial")
    events=[]
    class Owner:
        def advance_orders(self):return NS()
        def financial_actual_work_snapshot(self):raise RuntimeError("active read denied")
        def submit_orders(self,commands):
            assert commands==(None,None)
            raise original
        def financial_result(self):
            events.append("partial")
            if auxiliary=="result":raise RuntimeError("result failed")
            return partial
        def close(self):
            events.append("close")
            if auxiliary=="close":raise RuntimeError("close failed")
    class Work:
        def call(self,name,delegate,*args):return delegate(*args)
        def recover(self,owner,error):events.append("recover")
        def result(self,value):
            events.append("snapshot")
            if auxiliary=="capture":raise RuntimeError("capture failed")
        def cleanup_failed(self,error):events.append("cleanup_failed")
    @contextmanager
    def scope(*args):yield Work()
    for name,attrs in (("quantbt.optimization.financial_work_capture",dict(financial_execution_work=scope)),
        ("quantbt.optimization.work_capture",dict(_safe_note=lambda error,note:None))):
        shim=ModuleType(name);shim.__dict__.update(attrs);monkeypatch.setitem(sys.modules,name,shim)
    module=NS(NativeFeedbackSessionCore=NS(from_financial_request=lambda request:Owner()))
    with pytest.raises(AttributeError) as raised:namespace["raw_rejection"](NS(),module)
    assert raised.value is original
    assert events.index("recover")<events.index("partial")<events.index("close")
    if auxiliary!="result":assert original.quantbt_financial_partial is partial
