"""Prospective source-boundary and production call-site change witnesses."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import legacy167_native_bridge_lane as lane

ROOT = Path(__file__).resolve().parents[2]


def test_registered_commands_have_no_financial_or_native_execution():
    context = lane.Context()
    assert context.order == ("pure", "architecture")
    assert context.rss_limit("pure") == 512 * 1024**2
    assert len(context.tests) == len(set(context.tests))
    assert all("native-build" not in context.command(name) for name in context.order)
    with pytest.raises(ValueError): context.command("native-build")
    assert len(context.roots) == 4 and all(p.is_relative_to(context.lane / "scratch") for p in context.roots)


def test_exact_production_target_changes_are_only_capture_and_custody_boundaries():
    original = ast.parse((lane.PREIMAGES / "native_vectorized.py").read_bytes())
    actual = ast.parse((ROOT / "src/quantbt/backends/native_vectorized.py").read_bytes())
    changed = []
    class Replace(ast.NodeTransformer):
        def visit_FunctionDef(self, node):
            if node.name == "_rust_target_payload":
                scope, terminal = node.body[-2:]
                assert isinstance(scope, ast.With) and isinstance(terminal, ast.Return)
                assert ast.dump(terminal.value.elts[-1]) == ast.dump(ast.parse("dict(cache.diagnostics)").body[0].value)
                scope.body.append(ast.parse("cache_metadata = dict(cache.diagnostics)").body[0])
                terminal.value.elts[-1] = ast.Name(id="cache_metadata", ctx=ast.Load())
                changed.append("custody")
            return self.generic_visit(node)
        def visit_Call(self, node):
            if ast.dump(node, include_attributes=False) == ast.dump(ast.parse("work.call(request.core.execute_typed)").body[0].value):
                changed.append("capture")
                return ast.parse("work.call_native(request.core)").body[0].value
            return self.generic_visit(node)
    expected = Replace().visit(original)
    assert changed == ["custody", "capture"]
    assert ast.dump(expected, include_attributes=False) == ast.dump(actual, include_attributes=False)


def test_preimages_exact_and_cold_only_contract_is_registered():
    assert all(lane.q.digest(lane.PREIMAGES / name) == digest for name, digest in lane.SOURCE.items())
    text = (ROOT / lane.ADMISSION).read_text()
    assert "Zero native account" in text and "19:35 UTC" in text
    assert "not exact-wheel" in text


def test_native_bridge_never_imports_extension_or_owns_execution_engine():
    tree = ast.parse((ROOT / "src/quantbt/optimization/legacy_native_bridge.py").read_bytes())
    imported = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    imported += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
    assert "_quantbt_native" not in imported
    assert not any(name and name.startswith(("quantbt.backends", "quantbt.core")) for name in imported)


def test_dependency_seal_roots_cover_numpy_pytest_numba_pandas_and_transitive_files(monkeypatch, tmp_path):
    roots = {"numpy", "pytest", "numba", "pandas", "llvmlite"}
    for name in roots:
        (tmp_path / name).mkdir()
        (tmp_path / name / "module.py").write_text("# sealed synthetic dependency\n")
    def distribution(name):
        assert name in roots
        return NS(version="1.0", files=[Path("module.py")], requires=["llvmlite>=1"] if name == "numba" else [],
            locate_file=lambda entry: tmp_path / name / entry)
    monkeypatch.setattr(lane, "distribution", distribution)
    value = lane.python_dependencies()
    assert set(value["versions"]) == roots
    assert set(value["pins"]) == {str(tmp_path / name / "module.py") for name in roots}
