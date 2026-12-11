from tools.qms_e02_inventory import verify
from quantbt.optimization.meta_selection.common import MetaRecordError
import pytest


def test_e02_t05_actual_dispatch_and_discovery_have_registered_or_pending_adapters():
    report = verify()
    assert report["pending_routes_not_activated"]
    assert "single_signal" not in report["typed_dispatch_targets"]
    assert "signal_notional" in report["typed_dispatch_targets"]


def test_e02_t05_future_dispatch_omitted_from_matrix_cannot_escape_conformance():
    with pytest.raises(MetaRecordError, match="unregistered"):
        verify("def dispatch(target_mode):\n    if target_mode == 'new_financial_domain': pass\n")
    with pytest.raises(ValueError, match="discovery"):
        verify("def dispatch(target_mode):\n    if target_mode == 'options': pass\n")
