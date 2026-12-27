"""Scope cold Carry imports without replacing the consumer being tested."""
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path
import sys

import pytest

from tools.q121_runtime.joint166_full_inputs import isolated_packages

ROOT = Path(__file__).resolve().parents[2]
_cold_modules = {}


@contextmanager
def carry_imports():
    """Keep the source-only facade local to cold preparation and its lazy imports."""
    if "quantbt" in sys.modules or find_spec("quantbt") is not None:
        # Bind tools and tests to the public types even when collected first.
        # Only a source-only interpreter without an importable package needs stubs.
        yield
        return

    def owned(name):
        return name in ("quantbt", "examples") or name.startswith(("quantbt.", "examples."))

    previous = {name: module for name, module in sys.modules.items() if owned(name)}
    try:
        for name in previous:
            del sys.modules[name]
        if _cold_modules:
            sys.modules.update(_cold_modules)
        else:
            isolated_packages(ROOT)
        yield
        # Retain the class identities used by shared cold helpers across modules.
        _cold_modules.update({name: mod for name, mod in sys.modules.items() if owned(name)})
    finally:
        for name in tuple(sys.modules):
            if owned(name) and name not in previous:
                del sys.modules[name]
        sys.modules.update(previous)


@pytest.fixture(scope="module", autouse=True)
def carry_import_scope():
    """Supply the same class definitions to lazy imports during cold runs."""
    with carry_imports():
        yield
