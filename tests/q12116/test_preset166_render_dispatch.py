"""Public function versus cold method forwarding, no renderer import/execution."""
from types import SimpleNamespace

import pytest

from tools.q121_runtime.preset166_render import dispatch_plot


def test_field_adapter_uses_shared_canonical_function_not_a_fabricated_method(monkeypatch):
    from quantbt.viz import domain_api
    result = SimpleNamespace(metadata={"engine_id":"close_target_v2"}); calls = []; expected = object()
    def plot(value,**kwargs): calls.append((value,kwargs)); return expected
    monkeypatch.setattr(domain_api,"plot_domain_result",plot)
    options = dict(view="canonical",preset="event",theme="light",figsize=(14.4,10),export="fixture.png")
    assert dispatch_plot(dict(result=result,entrypoint_kind="PUBLIC_CANONICAL_FUNCTION"),**options) is expected
    assert calls == [(result,options)] and not hasattr(result,"quick_plot")


def test_native_cold_wrapper_uses_its_actual_public_method():
    calls = []; expected = object()
    def plot(**kwargs): calls.append(kwargs); return expected
    source = dict(result=SimpleNamespace(quick_plot=plot),entrypoint_kind="NATIVE_COLD_PUBLIC_METHOD")
    options = dict(view="canonical",preset="replay",theme="dark",figsize=(7.2,11))
    assert dispatch_plot(source,**options) is expected and calls == [options]


@pytest.mark.parametrize("kind",("LIVE_PUBLIC_ACCOUNT","auto","",None))
def test_unknown_entrypoint_never_falls_back_to_a_method(kind):
    def forbidden(**kwargs): raise AssertionError("unexpected fallback")
    with pytest.raises(ValueError,match="registered"):
        dispatch_plot(dict(result=SimpleNamespace(quick_plot=forbidden),entrypoint_kind=kind),preset="event")
