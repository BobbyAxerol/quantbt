"""A source-only fixture must not replace a public consumer during collection."""
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("order", ["source", "cold", "warm"])
@pytest.mark.parametrize("reverse", [False, True])
def test_carry_collection_keeps_the_public_package(order, reverse):
    root = Path(__file__).resolve().parents[2]
    if order == "source" and not (root / "src/quantbt").is_dir():
        pytest.skip("no source tree")
    # A separate interpreter makes both collection orders independent of pytest.
    source = r"""
import sys
from pathlib import Path

from importlib import import_module

sys.path[:] = sys.argv[3:]
preload = sys.argv[1] == "warm"
source_only = sys.argv[1] == "source"
if source_only:
    if not Path("src/quantbt").is_dir():
        raise SystemExit("source-only probe needs the source tree")
    from tests.q12116 import carry_imports
    carry_imports.find_spec = lambda name: None
if preload:
    import quantbt as original
    from quantbt import QuantBTEndpoint as endpoint

modules = (
    "test_carry167_actual_public_types",
    "test_carry167_field_metadata_declaration",
    "test_carry167_full_preparation",
    "test_carry167_metadata_field_chunks",
    "test_carry167_native_reference",
    "test_carry167_roles",
    "test_carry167_score_supplement",
    "test_carry167_study_capture",
    "test_carry167_study_provenance",
    "test_carry167_whole_metadata",
    "test_legacy167_target_public_controls",
)
for name in reversed(modules) if sys.argv[2] == "True" else modules:
    import_module("tests.q12116." + name)
    if preload:
        assert sys.modules["quantbt"] is original, name
        assert original.QuantBTEndpoint is endpoint, name

if source_only:
    assert not any(name == "quantbt" or name.startswith("quantbt.") for name in sys.modules)
    raise SystemExit(0)
import quantbt
from quantbt import QuantBTEndpoint

if preload:
    assert original is quantbt
    assert endpoint is QuantBTEndpoint

# A clean sys.modules alone can hide stale classes bound by a helper.
from types import FunctionType, ModuleType
for name, module in tuple(sys.modules.items()):
    if not name.startswith(("tools.", "tests.")):
        continue
    for key, value in tuple(vars(module).items()):
        if not isinstance(value, (type, FunctionType, ModuleType)):
            continue
        owner = value.__name__ if isinstance(value, ModuleType) else value.__module__
        if not isinstance(owner, str) or not owner.startswith("quantbt."):
            continue
        live = import_module(owner)
        if isinstance(value, ModuleType):
            assert live is value, (name, key)
        elif "." not in value.__qualname__:
            assert getattr(live, value.__qualname__) is value, (name, key)
package = Path(quantbt.__file__).resolve().parent
for name, module in tuple(sys.modules.items()):
    if name.startswith("quantbt.") and getattr(module, "__file__", None):
        assert Path(module.__file__).resolve().is_relative_to(package), name
"""
    subprocess.run(
        [sys.executable, "-IB", "-c", source, order, str(reverse), str(root),
         *(str(Path(path).resolve()) for path in sys.path)],
        cwd=root, check=True, timeout=90,
    )
