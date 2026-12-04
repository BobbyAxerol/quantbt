"""Authored owner/exception custody, never an actual account invocation."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime import controller_route_custody as custody
from tools.q121_runtime.controller_controls import pilot_roster
from tools.q121_runtime.controller_output_golden import result
from tools.q121_runtime.limited165 import packets


def test_authored_adapter_package_is_explicit_without_claiming_production_module():
    function = custody.authored_adapter({"__package__":"foreign_parent"})
    assert function.__globals__["__package__"] == "quantbt.backends"
    assert function.__module__ == "synthetic_exact_adapter"
    assert function.__globals__["__file__"].endswith("/quantbt/backends/financial_order_adapter.py")


def late_failure(*, error=None, native=None):
    request = pilot_roster()["B01"]
    native = result().native if native is None else native
    error = ValueError("nav must be finite when valid and NaN when invalid") if error is None else error
    calls = []
    def replay(value):
        assert value is request
        calls.append("authored_native_return")
        return native
    def adapt(*args, **kwargs):
        calls.append("authored_adapter_failure")
        raise error
    function = custody.authored_adapter(dict(run_financial_replay=replay, adapt_native_financial_result=adapt))
    try:
        function(request, strategy=None, input_mode="orders", report_level="audit")
    except ValueError as original:
        retained = custody.retain_failure(original)
    else:
        raise AssertionError("authored failure required")
    return native, error, retained, calls


def test_post_success_error_preserves_committed_owner_without_mutating_error():
    native, error, retained, calls = late_failure()
    assert retained.error is error and retained.native is native
    assert retained.route == "post_success_adapter" and len(retained.evidence) == 1
    assert calls == ["authored_native_return", "authored_adapter_failure"]
    assert not vars(error) and not retained.certified


def test_post_success_whole_packet_roundtrip_keeps_native_and_failure_once(tmp_path):
    native, error, retained, _ = late_failure()
    wrapper, original = custody.packet_arguments(retained)
    manifest = packets.write_packet(tmp_path/"late", wrapper, binding={"case":"B01"},
        provenance={"kind":"synthetic_test", "fixture":"late_adapter_owner_only"}, exception=original)
    cold = packets.read_packet(tmp_path/"late", manifest_sha256=manifest["manifest_sha256"])
    assert cold.result.native is not None and cold.result.metadata is None
    assert cold.result.observation_history is None and cold.result.exception["message"] == str(error)
    assert np.array_equal(cold.result.native.position_lots, native.position_lots)
    assert not cold.result.capture_errors
    flags = custody.validate_packet_flags(manifest, has_exception=True)
    assert flags["financial_status"] == "FAIL" and not flags["accounting_certified"]
    assert "quantbt_financial_partial" not in cold.result.exception["attributes"]


@pytest.mark.parametrize("route", ["ingress", "batch", "unknown"])
def test_authored_route_packets_keep_original_attributes_and_no_fake_success(tmp_path, route):
    error = ValueError("bounded ingress") if route == "ingress" else RuntimeError("unknown with evidence")
    if route == "batch":
        error.quantbt_financial_partial = result().native
    if route == "unknown":
        error.add_note("original note retained, not a certified message")
        error.extra = {"source":"untouched"}
    before = dict(vars(error))
    retained = custody.retain_failure(error)
    wrapper, original = custody.packet_arguments(retained)
    manifest = packets.write_packet(tmp_path/route, wrapper, binding={"case":"authored"},
        provenance={"kind":"synthetic_test", "fixture":route}, exception=original)
    cold = packets.read_packet(tmp_path/route, manifest_sha256=manifest["manifest_sha256"])
    assert vars(error) == before and cold.result.exception["type"] == type(error).__qualname__
    assert cold.result.native is None and not manifest["complete_output"]
    assert not custody.validate_packet_flags(manifest, has_exception=True)["exception_certified"]


def test_unknown_chain_is_retained_not_normalized_or_certified():
    error = ValueError("original")
    error.__cause__ = AttributeError("missing nav")
    retained = custody.retain_failure(error)
    assert retained.error.__cause__ is error.__cause__ and retained.native is None
    assert retained.route == "ingress_or_unknown" and not retained.certified


def test_conflicting_late_partial_is_rejected_without_changing_either_owner():
    native, other = result().native, result().native
    error = ValueError("adapter failure")
    error.quantbt_financial_partial = other
    with pytest.raises(ValueError, match="conflicting"):
        late_failure(error=error, native=native)
    assert error.quantbt_financial_partial is other


def test_foreign_function_with_same_name_cannot_supply_native_owner():
    def run_native_financial_orders():
        native = result().native
        raise ValueError("not the pinned adapter")
    try:
        run_native_financial_orders()
    except ValueError as error:
        retained = custody.retain_failure(error)
    assert retained.native is None and retained.route == "ingress_or_unknown"


def test_actual_source_admission_remains_held_and_custody_does_not_authorize_account():
    row = custody.source_limitations()
    assert row["unresolved"] and not row["native_execution_authorized"]
    assert row["live_account_invocations"] == 0
    with pytest.raises(ValueError, match="typed failure"):
        custody.packet_arguments(SimpleNamespace(certified=False))
