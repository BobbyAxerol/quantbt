"""Only exact recorded source locks may be reconciled by a successor manifest."""
from pathlib import Path
import importlib.util
import xml.etree.ElementTree as ET
import pytest


def test_functional_failure_never_enters_historical_source_lock_inventory(monkeypatch):
    runtime = Path(__file__).resolve().parents[2] / "tools/q121_runtime"
    monkeypatch.syspath_prepend(str(runtime))
    spec = importlib.util.spec_from_file_location("_regression16_scope", runtime / "regression16.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    path = Path("retained/reporting-regression-current/junit.xml")
    functional = ET.fromstring('<testcase classname="tests.views" name="test_unavailable_panel_renders_reason_without_fake_artists"><failure /></testcase>')
    assert module.source_lock_node(functional, path) is None
    unknown = ET.fromstring('<testcase classname="tests.math" name="test_real_financial_divergence"><failure /></testcase>')
    with pytest.raises(ValueError, match="unknown failed"):
        module.source_lock_node(unknown, path)
    source = ET.fromstring('<testcase classname="tests.lock" name="test_current_source_is_exact_final_reviewed_blob"><failure /></testcase>')
    assert module.source_lock_node(source, path) == "tests/lock.py::test_current_source_is_exact_final_reviewed_blob"
