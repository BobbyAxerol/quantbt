"""Source-only qualified callsites; never invoke an endpoint or native account."""
from pathlib import Path

import pytest

from test_combined_closure import reviewed_source_root

from tools.q121_runtime.limited165.combined_invocation import (
    FRAME_COUNT, SOURCE_SPAN_BYTES, SITES, TRACEBACK_BYTES,
    _frame_preflight, _span_bound, source_preflight,
)

ROOT = Path(__file__).resolve().parents[2]


def _frame_fixture():
    return _frame_target()


def test_exact_lexical_owner_ignores_unrelated_method(tmp_path):
    path = tmp_path / "owners.py"
    path.write_text("class Endpoint:\n    def backtest(self):\n        return native()\n"
                    "class Prepared:\n    def backtest(self):\n        return other()\n")
    assert _span_bound(path, "Endpoint.backtest", "native", firstlineno=2) == 78
    with pytest.raises(ValueError, match="unique native route callsite"):
        _span_bound(path, "Prepared.backtest", "native")


@pytest.mark.parametrize("source,qualified,reason", (
    ("class Other:\n    def run(self):\n        native()\n", "Endpoint.run", "unique invocation owner"),
    ("class Endpoint:\n    pass\nclass Endpoint:\n    def run(self):\n        native()\n",
     "Endpoint.run", "unique invocation owner"),
    ("class Endpoint:\n    def run(self):\n        native()\n    def run(self):\n        native()\n",
     "Endpoint.run", "unique invocation function"),
    ("class Endpoint:\n    def other(self):\n        native()\n", "Endpoint.run", "unique invocation function"),
    ("class Endpoint:\n    def run(self):\n        other()\n", "Endpoint.run", "unique native route callsite"),
    ("class Endpoint:\n    def run(self):\n        native()\n        native()\n",
     "Endpoint.run", "unique native route callsite"),
    ("def run():\n    native()\n", "outer.<locals>.run", "supported invocation qualified name"),
    ("class Endpoint:\n    def run(self):\n        native('" + "x"*400 + "')\n",
     "Endpoint.run", "source span exceeds invocation domain"),
))
def test_invalid_source_domains_fail_closed(tmp_path, source, qualified, reason):
    path = tmp_path / "invalid.py"
    path.write_text(source)
    with pytest.raises(ValueError, match=reason):
        _span_bound(path, qualified, "native")


def test_source_location_and_decorator_start_are_bound(tmp_path):
    path = tmp_path / "decorated.py"
    path.write_text("class Endpoint:\n    @identity\n    def run(self):\n        native()\n")
    assert _span_bound(path, "Endpoint.run", "native", firstlineno=2) <= SOURCE_SPAN_BYTES
    with pytest.raises(ValueError, match="invocation source location"):
        _span_bound(path, "Endpoint.run", "native", firstlineno=3)


def test_runtime_code_identity_uses_qualified_name_and_location():
    code = _frame_fixture.__code__
    assert _frame_preflight(code, "_frame_fixture", "_frame_target") <= SOURCE_SPAN_BYTES
    with pytest.raises(ValueError, match="invocation code qualified name"):
        _frame_preflight(code.replace(co_qualname="Other._frame_fixture"), "_frame_fixture", "_frame_target")
    with pytest.raises(ValueError, match="invocation source location"):
        _frame_preflight(code.replace(co_firstlineno=code.co_firstlineno+1), "_frame_fixture", "_frame_target")
    with pytest.raises(ValueError, match="invocation frame bound"):
        _frame_preflight(code.replace(co_filename="x"*193), "_frame_fixture", "_frame_target")


def test_all_five_registered_source_sites_without_engine_import(reviewed_source_root):
    sites = source_preflight(reviewed_source_root)
    assert len(sites) == FRAME_COUNT == 5
    assert [row["function"] for row in sites] == [row[1] for row in SITES]
    assert all(row["source_span_bytes"] <= SOURCE_SPAN_BYTES for row in sites)
    assert TRACEBACK_BYTES == 6592


def test_current_financial_order_callsite_exceeds_the_registered_source_span():
    with pytest.raises(ValueError, match="source span exceeds invocation domain"):
        _span_bound(ROOT / "src/quantbt/endpoint.py",
                    "QuantBTEndpoint.backtest", "run_native_financial_orders")
