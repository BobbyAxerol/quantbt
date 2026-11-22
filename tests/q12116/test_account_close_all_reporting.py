"""Official report reads a detached native state, never inferred account metrics."""
from copy import deepcopy
from types import MappingProxyType, SimpleNamespace

import pytest

from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult


def fixture(*, enabled=True, reader=None):
    state = {"schema": "quantbt.account-position-close-all-output.v1",
        "quantity_authority": "COMMITTED_NATIVE_POSITION_AT_TRIGGER", "venue_equivalence": False,
        "tasks": [{"policy_id": 2**64-1, "latched_lots": 5, "filled_lots": 2,
            "terminal_unfilled_lots": 3, "status": "Canceled"}]}
    calls = []
    def read():
        calls.append("native_snapshot")
        return deepcopy(state) if reader is None else reader()
    orders = SimpleNamespace(schema_version=1, profile_revision=1, order_count=1,
        command_count=1, report_count=3, original_fill_count=1, correction_count=0,
        rejected_count=0, reports_available=True, liquidity=None, algorithms=None,
        packages=None, close_all_states=read)
    native = SimpleNamespace(nav=19987.98, collateral_adjusted_value=19987.98,
        status="COMPLETE", lifecycle_status="NONE", carry_visited=0,
        carry_shortfalls=0, carry_rejected=0, carry_outstanding=(), order_execution=orders)
    metadata = {"order_schema": 1}
    if enabled: metadata["account_position_close_all_v1"] = {"tasks": [{"latched_lots": 999}]}
    return NativeFinancialReplayResult(native, MappingProxyType(metadata)), state, calls


def test_opt_in_report_uses_native_snapshot_not_mutable_metadata():
    result, state, calls = fixture()
    report = result.summary()
    assert report["account_position_close_all"] == state
    assert calls == ["native_snapshot"]
    assert report["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"
    assert "win_rate" not in report and "sharpe" not in report


def test_legacy_report_never_calls_getter_or_adds_new_keys():
    result, _, calls = fixture(enabled=False, reader=lambda: pytest.fail("legacy cannot request new snapshot"))
    assert "account_position_close_all" not in result.summary()
    assert calls == []


def test_nested_report_mutation_does_not_change_next_native_snapshot():
    result, state, calls = fixture()
    first = result.summary(); first["account_position_close_all"]["tasks"][0]["latched_lots"] = 999
    assert result.summary()["account_position_close_all"] == state
    assert len(calls) == 2


def test_original_getter_error_is_not_suppressed_or_converted_to_zero():
    error = RuntimeError("unavailable native state")
    def fail(): raise error
    result, _, _ = fixture(reader=fail)
    with pytest.raises(RuntimeError) as caught: result.summary()
    assert caught.value is error
