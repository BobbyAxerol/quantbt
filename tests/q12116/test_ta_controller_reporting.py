"""Cold report ownership and explicit missing output, never an account run."""
from types import MappingProxyType, SimpleNamespace

import pytest

from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult, adapt_native_financial_result


def native(snapshot=None):
    return SimpleNamespace(nav=20000., collateral_adjusted_value=20000., status="COMPLETE",
        lifecycle_status="OUTSTANDING_OR_CENSORED", carry_visited=3, carry_shortfalls=0,
        carry_rejected=0, carry_outstanding=("TA position remains open",), bar_controller=snapshot)


def test_new_controller_snapshot_is_retained_without_metric_or_ledger_invention():
    snapshot = dict(schema_version=1, actual_position_lots=5, audit=[dict(actual_fill_lots=5)],
                    audit_dropped=0, timing="MODELED_RANGE_END_PLUS_1MS_OPEN_PLUS_2MS_NO_BACKDATE")
    result = NativeFinancialReplayResult(native(snapshot), MappingProxyType(dict(bar_controller_schema=1)))
    report = result.summary()
    assert report["bar_controller"] == snapshot
    report["bar_controller"]["audit"][0]["actual_fill_lots"] = 99
    assert snapshot["audit"][0]["actual_fill_lots"] == 5
    assert result.summary()["bar_controller"]["actual_position_lots"] == 5
    assert result.summary()["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"


def test_missing_partial_controller_does_not_erase_other_account_facts():
    result = NativeFinancialReplayResult(native(), MappingProxyType(dict(bar_controller_schema=1)))
    report = result.summary()
    assert report["bar_controller"]["status"] == "UNAVAILABLE"
    assert report["nav"] == 20000.
    assert report["outstanding"] == ["TA position remains open"]


def test_legacy_result_without_controller_does_not_gain_new_report_fields():
    result = NativeFinancialReplayResult(native(), MappingProxyType({}))
    assert "bar_controller" not in result.summary()


@pytest.mark.parametrize("snapshot", [{"schema_version": 3}, {"schema_version": True}, []])
def test_unknown_controller_report_schema_rejects(snapshot):
    result = NativeFinancialReplayResult(native(snapshot), MappingProxyType(dict(bar_controller_schema=1)))
    with pytest.raises(RuntimeError, match="report schema"):
        result.summary()


def test_controller_audit_v2_requires_audit_rows_and_budget():
    result = NativeFinancialReplayResult(native({"schema_version": 2}), MappingProxyType(dict(bar_controller_schema=2)))
    with pytest.raises(ValueError, match="controller audit v2 snapshot required"):
        result.summary()


def test_adapter_records_modeled_units_and_timing_without_default_promotion():
    from tests.q12116.test_ta_controller_contract import request
    result = adapt_native_financial_result(request(), native())
    assert result.metadata["bar_controller_schema"] == 1
    assert result.metadata["bar_controller_default_promotion"] is False
    assert "NOT_OBSERVED_ETH_USD" in result.metadata["bar_controller_product"]
    assert "NO_BACKDATE" in result.metadata["bar_controller_timing"]


def test_financial_wfo_cannot_silently_use_the_apf_controller_profile():
    from tests.q12116.test_ta_controller_contract import request
    from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
    with pytest.raises(NotImplementedError, match="separately admitted APF"):
        financial_wfo_economics_identity(request())
