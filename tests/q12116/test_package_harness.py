"""Build hook isolation must not inherit bdist_wheel command arguments."""
import importlib.util
from pathlib import Path
import sys


def test_pep517_hooks_use_independent_processes(monkeypatch, tmp_path):
    runtime = Path(__file__).resolve().parents[2] / "tools/q121_runtime"
    monkeypatch.syspath_prepend(str(runtime))
    spec = importlib.util.spec_from_file_location("package16_harness", runtime / "package16.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls = []
    monkeypatch.setattr(module, "invoke", lambda cmd, cwd, env: calls.append((cmd, cwd, env)))
    module.build_hooks(tmp_path, tmp_path / "dist", {"PIP_NO_INDEX": "1"})
    assert len(calls) == 2
    assert calls[0][0][:2] == calls[1][0][:2] == [sys.executable, "-c"]
    assert "b.build_wheel(" in calls[0][0][2]
    assert "b.build_sdist(" not in calls[0][0][2]
    assert "b.build_sdist(" in calls[1][0][2]
    assert "b.build_wheel(" not in calls[1][0][2]
