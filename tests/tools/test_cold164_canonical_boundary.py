from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime.cold164.boundary import ColdViolation
from tools.q121_runtime.cold164 import canonical_boundary
from tools.q121_runtime.cold164.canonical_boundary import CanonicalColdBoundary, MODULES, PACKAGES

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("name", ["_quantbt_native", "quantbt_native", "quantbt.core",
                                  "quantbt.core.financial_replay", "quantbt.endpoint", "quantbt.backends",
                                  "quantbt.diagnostics.apf.service", "quantbt.diagnostics.apf.capture",
                                  "quantbt.diagnostics.apf.unlisted", "numba"])
def test_no_engine_or_eager_public_startup_or_jit_authority(name):
    guard = CanonicalColdBoundary(ROOT)
    with pytest.raises(ColdViolation):
        guard.find_spec(name)
    assert guard.violations == [name]


def test_parent_packages_only_get_actual_namespace_paths():
    guard = CanonicalColdBoundary(ROOT)
    for name in PACKAGES:
        spec = guard.find_spec(name)
        assert spec.loader is None
        assert spec.submodule_search_locations == [str(ROOT / "src" / name.replace(".", "/"))]
    for name in MODULES:
        spec = guard.find_spec(name)
        assert spec.origin == str(ROOT / "src" / (name.replace(".", "/") + ".py"))


def test_preloaded_wrong_module_is_not_allowed_even_if_its_name_is_allowed(monkeypatch):
    guard = CanonicalColdBoundary(ROOT)
    name = "quantbt.diagnostics.apf.contracts"
    modules = {name: SimpleNamespace(__file__=str(guard.path(name)))}
    monkeypatch.setattr(canonical_boundary, "sys", SimpleNamespace(modules=modules))
    guard.inspect()
    modules[name] = SimpleNamespace(__file__="/tmp/impostor.py")
    with pytest.raises(ColdViolation, match="origin/hash"):
        guard.inspect()
    assert guard.violations == ["loaded source origin/hash differs: " + name]


@pytest.mark.parametrize("event,args", [("socket.connect", ()), ("subprocess.Popen", ()),
                                        ("os.fork", ()), ("ctypes.dlopen", ("native.so",)),
                                        ("import", ("quantbt.core",))])
def test_same_fail_sticky_process_network_native_boundary(event, args):
    guard = CanonicalColdBoundary(ROOT)
    with pytest.raises(ColdViolation):
        guard.audit(event, args)
    assert guard.violations
