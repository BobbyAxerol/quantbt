"""Only source-only pure gates can opt in; defaults and caller budgets stay firm."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime.controller_native import run


@pytest.mark.parametrize("name", ["pure", "toolchain", "stage", "surface", "architecture"])
def test_default_special_command_cap_is_unchanged(name):
    assert run.command_timeout(NS(), name, 900) == 180
    assert run.command_timeout(NS(), name, 75) == 75


def test_explicit_pure_opt_in_cannot_exceed_remaining_allowance():
    context = NS(source_pure_timeout=lambda: 540)
    assert run.command_timeout(context, "pure", 900) == 540
    assert run.command_timeout(context, "pure", 80) == 80
    assert run.command_timeout(context, "pure", 4) == 4


@pytest.mark.parametrize("name", ["toolchain", "stage", "surface", "architecture", "rust-engine"])
def test_pure_hook_is_never_consulted_for_other_commands(name):
    def forbidden(): raise AssertionError("non-pure command consulted source opt-in")
    assert run.command_timeout(NS(source_pure_timeout=forbidden), name, 900) == (
        900 if name == "rust-engine" else 180)


@pytest.mark.parametrize("value", [True, 0, -1, 601, 540., float("nan"), None])
def test_unbounded_or_noncanonical_source_opt_in_rejected(value):
    with pytest.raises(ValueError, match="exact integer"):
        run.command_timeout(NS(source_pure_timeout=lambda: value), "pure", 900)


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), "900"])
def test_nonfinite_or_untyped_available_budget_rejected(value):
    with pytest.raises(ValueError, match="finite command allowance"):
        run.command_timeout(NS(), "pure", value)


def test_noncallable_opt_in_rejected_and_launch_uses_resolver_before_entry():
    with pytest.raises(ValueError, match="explicit source timeout resolver"):
        run.command_timeout(NS(source_pure_timeout=540), "pure", 900)
    tree = ast.parse(Path(run.__file__).read_bytes())
    method = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
    call = next(i for i, n in enumerate(method.body) if isinstance(n, ast.Assign)
        and ast.unparse(n.value) == "command_timeout(context, name, available_seconds(context))")
    entry = next(i for i, n in enumerate(method.body) if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "out" for t in n.targets))
    assert call < entry
