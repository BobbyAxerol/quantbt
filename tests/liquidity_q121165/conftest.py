"""Isolated capture of the synthetic FX public contract cases in regular pytest."""

import os

import pytest


@pytest.fixture(scope="session")
def _synthetic_fx_root(tmp_path_factory):
    return tmp_path_factory.mktemp("fx-native-calls").resolve()


@pytest.fixture(autouse=True)
def _synthetic_fx_capture(request):
    if request.path.name not in {"test_fxnative165_public.py", "test_fxnative165_packages.py"}:
        return
    if "Q121_FX_CAPTURE_ROOT" in os.environ:
        return

    # The sealed qualification runner provides its own capture and call budget.
    from tools.q121_runtime.fxnative165 import capture

    root = request.getfixturevalue("_synthetic_fx_root")
    monkeypatch = request.getfixturevalue("monkeypatch")
    monkeypatch.setattr(capture, "CAPTURE_ROOT", root)
    monkeypatch.setenv("Q121_FX_CAPTURE_ROOT", str(root))
