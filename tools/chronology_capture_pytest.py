"""Run one admitted chronology capture suite without loading native code."""

import importlib.abc
import sys


_NATIVE_MODULES = {"_quantbt_native", "quantbt_native", "_native"}


class _NoNativeImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.rsplit(".", 1)[-1] in _NATIVE_MODULES:
            raise AssertionError(f"chronology capture attempted to import {fullname}")
        return None


if __name__ == "__main__":
    if any(name.rsplit(".", 1)[-1] in _NATIVE_MODULES for name in sys.modules):
        raise RuntimeError("chronology capture requires a fresh interpreter without native code")
    sys.meta_path.insert(0, _NoNativeImports())
    import pytest

    raise SystemExit(pytest.main(sys.argv[1:]))
