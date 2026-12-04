"""Collect the frozen synthetic roster with native and payload access denied."""
import importlib.abc
import os
from pathlib import Path
import sys

from ..qualify import save
from .context import CONTEXT as C, ROOT

TARGETS = ("tests/liquidity_q121165/test_fxnative165_public.py",
           "tests/liquidity_q121165/test_fxnative165_packages.py")


def main():
    denied, errors, roster = [], [], []
    def forbidden(name):
        return name.split(".", 1)[0] in {"_quantbt_native", "quantbt_native"}
    if any(forbidden(name) for name in sys.modules):
        raise ValueError("native already imported before collection")
    class DenyNative(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if forbidden(fullname):
                denied.append(fullname)
                raise RuntimeError("native import is not admitted during collect-only")
    sys.meta_path.insert(0, DenyNative())
    def guard(event, args):
        if event.startswith(("socket.", "http.client.")) or event == "subprocess.Popen":
            raise RuntimeError("network/process launch is not admitted during collection")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(ROOT / ".maturin") and not any(path.is_relative_to(p) for p in (C.lane, C.pytest_root)):
                raise RuntimeError("retained payload access is not admitted")
    sys.addaudithook(guard)
    import pytest
    class Capture:
        def pytest_collection_modifyitems(self, items):
            roster.extend(item.nodeid for item in items)
        def pytest_collectreport(self, report):
            if report.failed:
                errors.append(dict(nodeid=report.nodeid, message=str(report.longrepr)))
    code = int(pytest.main(["--collect-only", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
        "--basetemp", str(C.pytest_root / "collect"), *TARGETS], plugins=[Capture()]))
    public = [n for n in roster if n.startswith(TARGETS[0] + "::")]
    package = [n for n in roster if n.startswith(TARGETS[1] + "::")]
    passed = code == 0 and not denied and not errors and len(public) == 24 and len(package) == 19 and len(set(roster)) == 43
    save(C.lane / "commands/collect/result.json", dict(status="PASS" if passed else "FAIL_RETAINED",
        exit_code=code, roster=roster, collection_errors=errors, denied_native_imports=denied,
        native_loaded=any(forbidden(n) for n in sys.modules), new_account_calls=0))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
