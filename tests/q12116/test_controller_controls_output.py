"""Authored codec/schema witnesses only. No native outputs are observed here."""
from copy import deepcopy
import re
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tests.metrics.source_guard import committed_blob
from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import controller_controls_output as output
from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.limited165.bracket_golden import result as historical_synthetic_result

REQUEST_SHA256 = "a" * 64
PROVENANCE = dict(kind="synthetic_test", fidelity="AUTHORED_CODEC_NOT_OBSERVED_NATIVE")


def controller():
    return dict(schema_version=1, product=output.PRODUCT, policy_id=7, account=0,
                symbol=2, instrument=1, budget_count=10000, bar_id=3600000000000,
                actual_position_lots=2, average_entry=101.25, pending_order_id=None,
                residual_exit_latched=False, audit_dropped=0, audit_detail_status="AVAILABLE",
                timing=output.TIMING, entry_basis=output.ENTRY_BASIS, audit=[dict(
                    bar_id=3600000000000, source_event_id=41, source_economic_at=3600000000000,
                    committed_at=3600002000000, order_id=71, reason="ENTRY", requested_lots=2,
                    actual_fill_lots=2, actual_position_lots=2, average_entry=101.25,
                    stop_ticks=10024, take_ticks=10328, raw_stop_numerator=1002375,
                    raw_take_numerator=1032750, level_denominator=100, ambiguous=False,
                    status="AUTHORED_SYNTHETIC_ROW")])


def full_result():
    # Historical synthetic economics are NOT the new controller's financial oracle.
    value = historical_synthetic_result()
    value.native.bar_controller = controller()
    value.native.order_execution.business_responses = []
    value.native.order_execution.report_frontiers = []
    value.metadata = dict(value.metadata, fixture_kind="FULL_CODEC_TREE_NOT_NATIVE_TRACE")
    return value


def assert_tree(actual, expected):
    if isinstance(expected, np.ndarray):
        assert actual.dtype == expected.dtype
        assert actual.shape == expected.shape
        assert actual.tobytes(order="A") == expected.tobytes(order="A")
        assert not actual.flags.writeable
    elif type(expected) is NS:
        assert type(actual) is NS
        assert set(vars(actual)) == set(vars(expected))
        for name in vars(expected):
            assert_tree(getattr(actual, name), getattr(expected, name))
    elif type(expected) is dict:
        assert type(actual) is dict and set(actual) == set(expected)
        for name in expected:
            assert_tree(actual[name], expected[name])
    elif type(expected) in (list, tuple):
        assert type(actual) is list and len(actual) == len(expected)
        for left, right in zip(actual, expected, strict=True):
            assert_tree(left, right)
    else:
        assert type(actual) is type(expected) and actual == expected


def write(root, result=None, **kwargs):
    return output.write_packet(root, full_result() if result is None else result,
                               request_sha256=REQUEST_SHA256, provenance=PROVENANCE, **kwargs)


def test_whole_public_result_roundtrip_keeps_every_field_buffer_and_history(tmp_path):
    original = full_result()
    root = tmp_path / "whole"
    manifest = write(root, original)
    cold = output.read_packet(root, manifest_sha256=manifest["manifest_sha256"],
                              request_sha256=REQUEST_SHA256)
    for name in ("native", "metadata", "observation_history"):
        assert_tree(getattr(cold.result, name), getattr(original, name))
    assert cold.result.capture_errors == [] and cold.result.exception is None
    assert type(cold.result.native.bar_controller) is dict
    assert cold.manifest["binding"] == output.controller_binding(REQUEST_SHA256)
    assert cold.manifest["provenance"] == PROVENANCE
    assert cold.manifest["native_class"] == "types.SimpleNamespace"
    header = store.json_object(store.get_blob(root / "blobs", manifest["payloads"]["header"], "header"))
    assert set(header) == {"native", "metadata", "observation_history", "exception", "capture_errors"}
    assert set(header["native"]["$object"]) == set(output.FINANCIAL_FIELDS)
    assert type(header["native"]["$object"]["bar_controller"]) is dict


def test_source_rosters_match_all_rust_dictionary_fields():
    reviewed = "f8e8c316debf0d6194d2f1a0cd1efc8bdbe8c2fc"
    source = committed_blob(
        reviewed, "rust/native_event/src/bar_controller_output.rs",
        "b8717ddd22db15a791ec131d4a22add61e5aba8a9555a186dc780024cec47d2b",
    ).decode("utf-8")
    assert set(re.findall(r'\bout\s*\.\s*set_item\s*\(\s*"([^"]+)"', source)) == set(output.CONTROLLER_FIELDS) | {"audit_budget"}
    assert set(re.findall(r'\bvalue\s*\.\s*set_item\s*\(\s*"([^"]+)"', source)) == set(output.AUDIT_FIELDS)
    assert set(controller()) == set(output.CONTROLLER_FIELDS)
    assert set(controller()["audit"][0]) == set(output.AUDIT_FIELDS)
    financial = committed_blob(
        reviewed, "rust/native_event/src/financial_output.rs",
        "20e162a933aebc744abe3bd4355dbf06afb538ea8ecd757285819b82be8d2f2e",
    ).decode("utf-8")
    getters = set(re.findall(r'#\[\s*getter\s*\]\s*fn\s+([a-z_][a-z0-9_]*)', financial))
    fields = set(re.findall(r'#\[\s*pyo3\s*\(\s*get\s*\)\s*\]\s*pub\s+([a-z_][a-z0-9_]*)\s*:', financial))
    assert getters | fields | {"risk_summary"} == set(output.FINANCIAL_FIELDS)
    assert set(vars(full_result().native)) == set(output.FINANCIAL_FIELDS)


@pytest.mark.parametrize("field", output.CONTROLLER_FIELDS)
def test_each_missing_controller_field_rejects(field):
    value = controller()
    del value[field]
    with pytest.raises(ValueError, match="field roster"):
        output.validate_controller_output(value)


@pytest.mark.parametrize("field", output.AUDIT_FIELDS)
def test_each_missing_audit_field_rejects(field):
    value = controller()
    del value["audit"][0][field]
    with pytest.raises(ValueError, match="field roster"):
        output.validate_controller_output(value)


@pytest.mark.parametrize("mutate", [
    lambda v: v.update(extra="not silently dropped"),
    lambda v: v.update(schema_version=True),
    lambda v: v.update(product="ETHUSD"),
    lambda v: v.update(timing="BACKDATED"),
    lambda v: v.update(average_entry=float("nan")),
    lambda v: v.update(policy_id=1 << 64),
    lambda v: v.update(account=-1),
    lambda v: v["audit"][0].update(raw_stop_numerator=1 << 127),
    lambda v: v["audit"][0].update(actual_fill_lots=True),
    lambda v: v["audit"][0].update(reason="INVENTED"),
    lambda v: v["audit"][0].update(ambiguous=1),
    lambda v: v["audit"][0].update(extra="not projected away"),
])
def test_tampered_types_contract_and_overflows_reject(mutate):
    value = controller()
    mutate(value)
    with pytest.raises(ValueError):
        output.validate_controller_output(value)


def test_audit_cap_is_inclusive_without_trimming_or_claiming_wire_fit():
    value = controller()
    value["audit"] = [deepcopy(value["audit"][0]) for _ in range(output.MAX_AUDIT_ROWS)]
    assert output.validate_controller_output(value) is value
    value["audit"].append(deepcopy(value["audit"][0]))
    with pytest.raises(ValueError, match="16384"):
        output.validate_controller_output(value)
    assert len(value["audit"]) == output.MAX_AUDIT_ROWS + 1
    assert output.static_bounds(forecast_audit_rows=output.MAX_AUDIT_ROWS)["status"] == "HELD"


@pytest.mark.parametrize("patch", [dict(audit_dropped=1),
    dict(audit_detail_status="OMITTED_BY_RETENTION", audit=[])])
def test_incomplete_audit_never_passes_full_controls(patch):
    value = controller()
    value.update(patch)
    with pytest.raises(ValueError, match="full audit"):
        output.validate_controller_output(value)


def test_controller_is_a_dictionary_not_a_namespace():
    with pytest.raises(ValueError, match="dict"):
        output.validate_controller_output(NS(**controller()))


@pytest.mark.parametrize("retention", ["score", "compact"])
def test_retention_is_explicit_bound_and_cross_retention_readback_rejects(tmp_path, retention):
    root = tmp_path / retention
    value = full_result()
    value.native.bar_controller.update(audit=[], audit_detail_status="OMITTED_BY_RETENTION", audit_dropped=3)
    manifest = write(root, value, retention=retention)
    cold = output.read_packet(root, manifest_sha256=manifest["manifest_sha256"],
                              request_sha256=REQUEST_SHA256, retention=retention)
    assert cold.manifest["binding"]["retention"] == retention
    assert cold.result.native.bar_controller["audit_dropped"] == 3
    for wrong in {"score", "compact", "audit"} - {retention}:
        with pytest.raises(ValueError, match="binding"):
            output.read_packet(root, manifest_sha256=manifest["manifest_sha256"],
                               request_sha256=REQUEST_SHA256, retention=wrong)
    with pytest.raises(ValueError, match="full audit"):
        output.validate_controller_output(cold.result.native.bar_controller)


def test_non_audit_requires_omission_and_explicit_dropped_count():
    value = controller()
    with pytest.raises(ValueError, match="score/compact"):
        output.validate_controller_output(value, require_full_audit=False)
    value.update(audit=[], audit_detail_status="OMITTED_BY_RETENTION")
    del value["audit_dropped"]
    with pytest.raises(ValueError, match="audit_dropped"):
        output.validate_controller_output(value, require_full_audit=False)


@pytest.mark.parametrize("retention", [None, True, "AUDIT", "all", ""])
def test_unregistered_retention_rejects(retention):
    with pytest.raises(ValueError, match="retention"):
        output.controller_binding(REQUEST_SHA256, retention=retention)


def test_request_manifest_payload_and_old_wheel_tampering_reject(tmp_path):
    root = tmp_path / "tamper"
    manifest = write(root)
    with pytest.raises(ValueError, match="binding"):
        output.read_packet(root, manifest_sha256=manifest["manifest_sha256"], request_sha256="b" * 64)
    with pytest.raises(ValueError, match="manifest hash"):
        output.read_packet(root, manifest_sha256="0" * 64, request_sha256=REQUEST_SHA256)
    with pytest.raises(ValueError, match="wheel mismatch"):
        output.controller_binding(REQUEST_SHA256, wheel_sha256="0" * 64)
    blob = next((root / "blobs").glob("*.blob"))
    raw = blob.read_bytes()
    assert not blob.stat().st_mode & 0o222
    blob.unlink()  # Replace only this disposable fixture entry, not immutable content.
    blob.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises(ValueError):
        output.read_packet(root, manifest_sha256=manifest["manifest_sha256"], request_sha256=REQUEST_SHA256)


@pytest.mark.parametrize("request_hash", [None, True, "short", "A" * 64])
def test_binding_requires_exact_caller_request_hash(request_hash):
    with pytest.raises(ValueError, match="SHA256"):
        output.controller_binding(request_hash)


def test_missingfield_failure_retains_whole_packet_and_explicit_receipt(tmp_path):
    root = tmp_path / "missing"
    value = full_result()
    del value.native.bar_controller["entry_basis"]
    with pytest.raises(ValueError, match="entry_basis"):
        write(root, value)
    receipt = store.json_object(store.read_file(root, output.FAILURE, output.MAX_HEADER))
    assert not receipt["complete_output"] and "entry_basis" in receipt["message"]
    cold = packets.read_packet(root, manifest_sha256=receipt["full_output_manifest_sha256"])
    assert_tree(cold.result.native, value.native)
    with pytest.raises(ValueError, match="failure receipt"):
        output.read_packet(root, manifest_sha256=cold.manifest_sha256, request_sha256=REQUEST_SHA256)


def test_exception_and_partial_result_are_retained_not_hidden(tmp_path):
    root = tmp_path / "exception"
    error = RuntimeError("authored financial failure")
    error.details = {"committed_prefix": [1, 2]}
    with pytest.raises(ValueError, match="exception"):
        write(root, exception=error)
    receipt = store.json_object(store.read_file(root, output.FAILURE, output.MAX_HEADER))
    cold = packets.read_packet(root, manifest_sha256=receipt["full_output_manifest_sha256"])
    assert cold.result.exception["message"] == str(error)
    assert cold.result.exception["attributes"] == vars(error)
    assert cold.result.native.bar_controller == controller()


def test_controller_only_sample_is_retained_but_never_qualified_as_full_output(tmp_path):
    root = tmp_path / "controller-only"
    value = NS(native=NS(bar_controller=controller()), metadata={}, observation_history=None)
    with pytest.raises(ValueError, match="FinancialReplayOutputCore field roster"):
        write(root, value)
    receipt = store.json_object(store.read_file(root, output.FAILURE, output.MAX_HEADER))
    cold = packets.read_packet(root, manifest_sha256=receipt["full_output_manifest_sha256"])
    assert set(vars(cold.result.native)) == {"bar_controller"}
    assert not receipt["complete_output"]


def test_getter_failure_remains_in_capture_errors_with_partial_tree(tmp_path):
    root = tmp_path / "getter"
    value = full_result()

    def unavailable():
        raise RuntimeError("authored unavailable getter")

    value.native.risk_summary = unavailable
    with pytest.raises(ValueError, match="getter failure"):
        write(root, value)
    receipt = store.json_object(store.read_file(root, output.FAILURE, output.MAX_HEADER))
    cold = packets.read_packet(root, manifest_sha256=receipt["full_output_manifest_sha256"])
    assert not cold.manifest["complete_output"]
    assert cold.result.native.risk_summary == {"$capture_error": 0}
    assert cold.result.capture_errors[0]["path"] == "native.risk_summary"
    assert cold.result.capture_errors[0]["exception"]["message"] == "authored unavailable getter"
    assert cold.result.native.bar_controller == controller()


def test_validation_exception_object_is_reraised_after_failure_custody(tmp_path, monkeypatch):
    root = tmp_path / "validator"
    error = RuntimeError("authored validator failure")

    def reject(*args, **kwargs):
        raise error

    monkeypatch.setattr(output, "validate_controller_output", reject)
    with pytest.raises(RuntimeError) as caught:
        write(root)
    assert caught.value is error
    receipt = store.json_object(store.read_file(root, output.FAILURE, output.MAX_HEADER))
    assert receipt["error_type"] == "RuntimeError" and receipt["message"] == str(error)
    cold = packets.read_packet(root, manifest_sha256=receipt["full_output_manifest_sha256"])
    assert cold.result.native.bar_controller == controller()


def test_exception_without_returned_result_cannot_become_success(tmp_path):
    root = tmp_path / "no-result"
    with pytest.raises(ValueError, match="incomplete"):
        output.write_packet(root, None, request_sha256=REQUEST_SHA256, provenance=PROVENANCE,
                            exception=RuntimeError("authored no returned result"))
    receipt = store.json_object(store.read_file(root, output.FAILURE, output.MAX_HEADER))
    cold = packets.read_packet(root, manifest_sha256=receipt["full_output_manifest_sha256"])
    assert cold.result.native is None and not cold.manifest["complete_output"]
    assert cold.result.exception["message"] == "authored no returned result"


def test_fitting_synthetic_packet_does_not_authorize_actual_native_qualification(tmp_path):
    root = tmp_path / "actual-held"
    manifest = write(root)
    cold = packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])
    # Authored provenance mutation tests the gate; no native class is fabricated.
    cold.manifest["provenance"]["kind"] = "actual_native"
    with pytest.raises(ValueError, match="actual-native qualification HELD"):
        output.validate_saved(cold, request_sha256=REQUEST_SHA256)
    assert output.static_bounds(forecast_audit_rows=1)["pilot_ready"] is False


@pytest.mark.parametrize("case", ["arrays", "array_bytes", "header"])
def test_capture_overflow_preserves_intent_failure_and_never_truncates(tmp_path, case):
    root = tmp_path / case
    value = full_result()
    if case == "arrays":
        value.native.overflow = [np.array([i], dtype="int64") for i in range(257)]
    elif case == "array_bytes":
        value.native.overflow = np.zeros(output.MAX_NATIVE_BYTES + 1, dtype="uint8")
    else:
        value.metadata["overflow"] = "x" * (output.MAX_HEADER + 1)
    with pytest.raises(ValueError, match="budget"):
        write(root, value)
    assert (root / packets.INTENT).is_file()
    failure = store.json_object(store.read_file(root, packets.FAILURE, output.MAX_HEADER))
    assert failure["status"] == "FAIL_WRITER_CAPTURE" and not failure["complete_output"]
    assert not (root / packets.MANIFEST).exists()


@pytest.mark.parametrize("public,cap", [(False, output.FINANCIAL_JSON_CAP), (True, output.PUBLIC_JSON_CAP)])
def test_exact_json_caps_no_packet_a_waiver_or_trimming(public, cap):
    overhead = len(store.json_bytes({"text": ""}))
    report = {"text": "x" * (cap - overhead)}
    assert len(output.json_report_bytes(report, public=public)) == cap
    report["text"] += "x"
    with pytest.raises(ValueError, match="unchanged cap"):
        output.json_report_bytes(report, public=public)
    assert len(report["text"]) == cap - overhead + 1


def test_nonfinite_report_is_not_hidden_and_long_bounds_stay_held():
    with pytest.raises(ValueError):
        output.json_report_bytes({"nav": float("inf")})
    bounds = output.static_bounds(forecast_audit_rows=16385)
    assert bounds["status"] == "HELD" and bounds["audit_count_fits"] is False
    assert not bounds["actual_native_observed"] and not bounds["actual_source_certified"]
    assert bounds["caps"] == dict(arrays=256, header=256 * 1024, native_wire=4 * 1024**2,
                                 controller_audit_rows=16384, financial_json=256 * 1024,
                                 public_json=2 * 1024**2)
