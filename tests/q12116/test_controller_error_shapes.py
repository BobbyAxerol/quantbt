"""Authored whole failure packets and source-derived prefix bounds, no account."""
import numpy as np
import pytest

from tests.q12116.controller_source_fixtures import reviewed_controller_sources
from tools.q121_runtime import controller_bound_errors as errors
from tools.q121_runtime.controller_controls import pilot_roster
from tools.q121_runtime.controller_error_shapes import (
    error_layouts, partial_layout, supported_certificate, reconcile_error_packet,
)
from tools.q121_runtime.controller_error_goldens import partial as authored_partial, failure
from tools.q121_runtime import controller_batch_capture as batch
from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture
from tools.q121_runtime.limited165.wire_schema import Layout


@pytest.fixture(scope="module")
def source():
    return errors.source_error_domain("B01", pilot_roster()["B01"])


@pytest.fixture
def batch_parser_domain(tmp_path_factory, monkeypatch):
    enum_pin = dict(errors.trace_source.REFERENCE_PINS)[errors.TYPES]
    root = reviewed_controller_sources(
        errors.ROOT, {errors.TYPES: enum_pin}, tmp_path_factory,
        commit="9e530800eca9cd0714638853dc47d04f18bc1179",
    )
    monkeypatch.setattr(errors, "ROOT", root)
    # The parser exercises the reviewed enum and authored exceptions without
    # request, wheel, or full source-census authentication.
    return errors.ErrorDomain(
        request_sha256="", wheel_sha256="", source_pins=((errors.TYPES, enum_pin),),
        invalid_input_literals=(), literal_sites=(), nonliteral_sites=(), numeric_pairs=(),
    )


def validator():
    return ClosedCapture(CapturePlan(Layout("null"), Layout("null"), header_mode="indent2_v1"),
        proof_kind="synthetic_test")


@pytest.mark.parametrize("case_id", [f"B{i:02d}" for i in range(1,12)])
def test_whole_supported_early_and_partial_bounds_fit_without_execution(source, case_id):
    cert = supported_certificate(case_id, pilot_roster()[case_id], source)
    assert cert["status"] == "SUPPORTED_ERROR_SHAPES_FIT"
    assert all(b["wire"]["header_bytes"] <= 256*1024 for b in cert["branches"].values())
    assert cert["proof"]["wrapper_history_occurrences"] == 0
    assert cert["proof"]["native_history_occurrences"] == 1
    assert cert["financial_public_json"]["numeric_report_emitted"] is False
    assert not cert["complete_output_bound"] and not cert["native_execution_authorized"]


@pytest.mark.parametrize("partial", [False, True])
def test_actual_generic_codec_keeps_one_authored_partial_and_matches_upper(source, partial):
    request = pilot_roster()["B01"]
    roots, _ = error_layouts("B01", request, source)
    cert = supported_certificate("B01", request, source)
    error = ValueError("Capacity; failed_operation=None")
    if partial:
        error.quantbt_financial_partial = authored_partial()
        error.failed_operation = error.uncertain_operation = None
    import json
    payloads, specs, native_class, complete = packets._encode(None, error)
    root = json.loads(payloads["header"])
    kind = "partial" if partial else "early"
    bound = cert["branches"][kind]["wire"]
    assert len(payloads["header"]) <= bound["header_bytes"]
    assert len(payloads.get("arrays", b"")) <= bound["archive_bytes"]
    assert len(specs) <= bound["array_count"] and native_class is None and not complete
    # Validate runtime values, not decoded ndarray references, against the same
    # full layout. Authored errors have only an unraised single-line traceback.
    value = dict(native=None, metadata=None, observation_history=None,
        exception=packets._exception(error), capture_errors=[])
    validator().value(roots[kind], value)
    audited = reconcile_error_packet(root, cert, source)
    assert audited["branch"] == kind and audited["financial_status"] == "FAIL"
    assert not audited["accounting_certified"]


def test_preconfiguration_and_postcompletion_histories_remain_possible(source):
    layout, proof = partial_layout("B01", pilot_roster()["B01"])
    native = authored_partial()
    native.bar_controller = native.order_execution = native.observation_history = None
    validator().value(layout, native)
    assert dict(layout.fields)["observation_history"].nullable
    assert proof["history"]["partial_history"]["complete_domain"] == (False, True)


@pytest.mark.parametrize("mutation", ["hoist", "capture", "field", "nav", "marker", "reason", "traceback"])
def test_cold_shape_cannot_promote_missing_or_duplicated_failure(source, mutation):
    import json
    request = pilot_roster()["B01"]
    cert = supported_certificate("B01", request, source)
    error = ValueError("Capacity; failed_operation=None")
    error.quantbt_financial_partial = authored_partial()
    error.failed_operation = error.uncertain_operation = None
    root = json.loads(packets._encode(None, error)[0]["header"])
    if mutation == "hoist":
        root["native"] = root["exception"]["attributes"]["quantbt_financial_partial"]
    elif mutation == "capture":
        root["capture_errors"] = [{"path":"native.nav", "exception":{}}]
    elif mutation == "field":
        del root["exception"]["traceback"]
    elif mutation == "nav":
        root["exception"]["attributes"]["quantbt_financial_partial"]["$object"]["nav"] = 20000.0
    elif mutation == "marker":
        root["exception"]["attributes"]["uncertain_operation"] = -1
    elif mutation == "reason":
        root["exception"]["args"] = ["invented; failed_operation=None"]
        root["exception"]["message"] = root["exception"]["args"][0]
    else:
        root["exception"]["traceback"] = "x" * 2000
    with pytest.raises(ValueError):
        reconcile_error_packet(root, cert, source)


def test_added_partial_fields_or_arrays_are_not_omitted_to_fit(source):
    layout, _ = partial_layout("B01", pilot_roster()["B01"])
    native = authored_partial()
    native.new_field = "must retain"
    with pytest.raises(ValueError, match="roster changed"):
        validator().value(layout, native)
    del native.new_field
    native.position_lots = np.zeros(3, dtype="<i8")
    with pytest.raises(ValueError, match="upper shape"):
        validator().value(layout, native)


@pytest.mark.parametrize("partial", [False, True])
def test_whole_shared_writer_cold_read_preserves_failure_without_financial_pass(tmp_path, source, partial):
    request = pilot_roster()["B01"]
    cert = supported_certificate("B01", request, source)
    root = tmp_path/"error-packet"
    manifest = packets.write_packet(root, None, binding=dict(request=source.request_sha256),
        provenance=dict(kind="synthetic_test", fixture="authored_error_only"),
        exception=failure(with_partial=partial))
    cold = packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])
    assert cold.result.native is cold.result.metadata is cold.result.observation_history is None
    assert not manifest["complete_output"] and not cold.result.capture_errors
    import json
    header = packets.store.get_blob(root/"blobs", manifest["payloads"]["header"], "header")
    audit = reconcile_error_packet(json.loads(header), cert, source)
    assert audit["financial_status"] == "FAIL" and not audit["native_execution_proved"]


def test_additional_batch_enum_is_supported_without_mutating_original_error_or_old_domain(
    batch_parser_domain,
):
    original = ValueError("InjectedPrecommit; failed_operation=Some(1)")
    original.quantbt_financial_partial = authored_partial()
    original.failed_operation, original.uncertain_operation = 1, None
    before = dict(vars(original))
    record, partial = batch.exception_shape(original, batch_parser_domain)
    assert vars(original) == before and partial is original.quantbt_financial_partial
    assert record["exception_fields"]["message"] == original.args[0]
    assert record["exception_fields"]["attributes"] == before
    assert "InjectedPrecommit" not in batch_parser_domain.reasons
    assert batch.parse_message(original.args[0], batch_parser_domain)["failed_operation"] == 1


def test_new_catcher_binds_complete_stack_but_rejects_authored_unraised_exception(source):
    plan = batch.planned_stack(source)
    assert len(plan.frames) == 4 and plan.frames[0].code.co_name == "capture_static_orders"
    assert plan.bound(source)["traceback_utf8_bytes"] > 0
    with pytest.raises(ValueError, match="foreign or missing batch traceback"):
        batch.verified_exception(failure(with_partial=True), source, plan)


@pytest.mark.parametrize("value", ["InjectedPrecommit; failed_operation=Some(-1)",
    "InjectedPrecommit; failed_operation=Some(01)", "NewAlternative; failed_operation=None"])
def test_conservative_enum_union_cannot_accept_unknown_reason_or_bad_marker(batch_parser_domain, value):
    assert batch.parse_message(
        "InjectedPrecommit; failed_operation=Some(1)", batch_parser_domain,
    )["failed_operation"] == 1
    with pytest.raises(
        errors.Uncertified, match="canonical u64 operation marker|unsupported source error reason",
    ):
        batch.parse_message(value, batch_parser_domain)
