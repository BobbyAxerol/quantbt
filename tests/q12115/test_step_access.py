from collections import UserDict
from types import SimpleNamespace

import pytest

from quantbt.backends._native_event_rust import _step_has, _step_value
from quantbt.backends.native_step_access import step_access


@pytest.mark.parametrize("factory",[dict,UserDict,lambda **v:SimpleNamespace(**v)])
def test_resolved_step_access_preserves_mapping_and_typed_default_semantics(factory):
    payload = factory(equity=99.,positions=[2.,-1.],fills=None,fill_count=0,
        total_fee=.25,liquidated=False,fill_end=3)
    read,has = step_access(payload)
    for key in ("equity","positions","fills","fill_count","total_fee","liquidated","fill_end","missing"):
        assert has(key)==_step_has(payload,key)
        for default in (None,-999):
            assert read(key,default)==_step_value(payload,key,default)


def test_resolved_step_access_does_not_swallow_a_real_getter_failure():
    class Failed:
        @property
        def equity(self):
            raise RuntimeError("invariant failure")
    read,_ = step_access(Failed())
    with pytest.raises(RuntimeError,match="invariant failure"):
        read("equity",0)
