"""Nonexecuting checks of the concrete-type source import/call boundary."""
import pytest

from .carry167_actual_types_runner import TYPE_MODULES, forbidden_call


@pytest.mark.parametrize("module,name", [
    ("quantbt.optimization.meta_selection.model", "fit"),
    ("quantbt.optimization.meta_selection.numerics", "reference_fit"),
    ("quantbt.optimization.meta_selection.descriptors", "fit"),
    ("optuna.study.study", "optimize"), ("optuna.study", "create_study"),
    ("optuna.trial", "suggest_float"),
])
def test_fitting_and_optimizer_boundaries_are_denied_without_calling_them(module, name):
    assert forbidden_call(module, name)


@pytest.mark.parametrize("module,name", [
    ("quantbt.optimization.meta_selection.model", "__post_init__"),
    ("quantbt.optimization.meta_selection.common", "freeze"),
    ("quantbt.optimization.meta_selection.history", "training_rows"),
    ("quantbt.core.research_audit", "from_records"),
])
def test_pure_constructor_and_projection_operations_stay_available(module, name):
    assert not forbidden_call(module, name)


def test_only_explicit_constructor_modules_are_importable():
    assert "quantbt.optimization.meta_selection.model" in TYPE_MODULES
    assert not TYPE_MODULES.intersection({"quantbt.optimization.meta_selection.runtime",
        "quantbt.optimization.meta_selection.observer", "quantbt.endpoint", "quantbt.walkforward",
        "quantbt.backends.financial_wfo_runtime"})
