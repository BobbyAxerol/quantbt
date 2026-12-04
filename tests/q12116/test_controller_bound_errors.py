"""Authored exceptions only. These tests do not execute a financial account."""
from dataclasses import replace
import hashlib
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime import controller_bound_errors as errors
from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.limited165.wire_schema import Layout, measure


@pytest.fixture
def domain():
    # This deliberately constructed domain is synthetic, not source admission.
    return errors.ErrorDomain("a" * 64, errors.inventory.WHEEL_SHA256, (),
        ("bar range without open", "financial observation plan"), (), (),
        (("OFF_GRID", "value"), ("INVALID_NUMERIC_POLICY", "RoundingMode")))


def authored(message, *, partial=None, failed=None, uncertain=None):
    error = ValueError(message)
    if partial is not None:
        error.quantbt_financial_partial = partial
        error.failed_operation = failed
        error.uncertain_operation = uncertain
    return error


@pytest.mark.parametrize("code", sorted(errors.LEAF_CODES))
@pytest.mark.parametrize("marker", ("None", "Some(0)", "Some(18446744073709551615)"))
def test_supported_leaf_messages_are_finite_but_not_financial_pass(domain, code, marker):
    value = errors.parse_message(code + errors.SUFFIX + marker, domain)
    assert value["reason"] == code
    assert value["message_utf8_bytes"] <= domain.bounds()["message_utf8_bytes"]
    assert value["message_json_bytes"] <= domain.bounds()["message_json_bytes"]


@pytest.mark.parametrize("reason", (
    'InvalidInput("bar range without open")',
    'NumericContract("OFF_GRID", "value")',
    'NumericContract("INVALID_NUMERIC_POLICY", "RoundingMode")',
))
def test_source_literal_and_exact_numeric_pairs_supported(domain, reason):
    message = reason + errors.SUFFIX + "None"
    report, partial = errors.exception_shape(authored(message), domain)
    assert partial is None
    assert report["financial_status"] == "FAIL"
    assert report["exception_fields"]["attributes"] == {}
    assert report["exception_fields"]["args"] == [message]
    assert not report["complete_capture_bound"] and not report["native_provenance_proved"]


@pytest.mark.parametrize("message", (
    "Overflow", "financial order session: Overflow; failed_operation=None",
    "risk assessment failed after financial replay: Overflow; failed_operation=None",
    "InjectedPrecommit; failed_operation=None", "Overflow; failed_operation=Some(-1)",
    "Overflow; failed_operation=Some(01)", "Overflow; failed_operation=Some(+1)",
    "Overflow; failed_operation=Some(18446744073709551616)",
    "Overflow; failed_operation=Some(1)\n", "Overflow; failed_operation=Some(True)",
    'InvalidInput("invented unknown payload"); failed_operation=None',
    'NumericContract("OFF_GRID", "RoundingMode"); failed_operation=None',
    'NumericContract("NUMERIC_OVERFLOW", "count"); failed_operation=None',
    'InvalidInput("bar range without open\\n"); failed_operation=None',
))
def test_unknown_or_wrong_route_message_rejects_without_trimming(domain, message):
    with pytest.raises(errors.Uncertified):
        errors.parse_message(message, domain)


@pytest.mark.parametrize("error", (TypeError("Overflow"), ValueError(), ValueError("a", "b"),
                                   ValueError(1), MemoryError("x"), KeyboardInterrupt()))
def test_wrong_exception_type_or_args_rejects(domain, error):
    with pytest.raises(errors.Uncertified):
        errors.exception_shape(error, domain)


def test_valueerror_subclass_is_not_native_builtins_identity(domain):
    class Other(ValueError):
        pass
    with pytest.raises(errors.Uncertified):
        errors.exception_shape(Other("Overflow; failed_operation=None"), domain)


@pytest.mark.parametrize("attribute", ("__cause__", "__context__", "__suppress_context__"))
def test_chains_and_suppressed_context_remain_uncertified(domain, attribute):
    error = authored("Overflow; failed_operation=None")
    setattr(error, attribute, True if attribute == "__suppress_context__" else RuntimeError("outside"))
    with pytest.raises(errors.Uncertified, match="chain"):
        errors.exception_shape(error, domain)


@pytest.mark.parametrize("attribute", ("__notes__", "partial_output", "output", "extra"))
def test_arbitrary_attributes_and_notes_not_projected_away(domain, attribute):
    error = authored("Overflow; failed_operation=None")
    setattr(error, attribute, ["retained"])
    with pytest.raises(errors.Uncertified, match="attributes"):
        errors.exception_shape(error, domain)
    assert getattr(error, attribute) == ["retained"]


@pytest.mark.parametrize("failed,uncertain", ((0, None), (errors.U64_MAX, errors.U64_MAX), (None, None)))
def test_full_real_ffi_attributes_preserve_original_partial(domain, failed, uncertain):
    partial = SimpleNamespace(status="INCOMPLETE")
    marker = "None" if failed is None else "Some(" + str(failed) + ")"
    error = authored("Capacity" + errors.SUFFIX + marker,
                     partial=partial, failed=failed, uncertain=uncertain)
    report, owner = errors.exception_shape(error, domain)
    assert owner is partial
    assert report["exception_fields"]["attributes"] == vars(error)
    assert report["exception_fields"]["attributes"]["quantbt_financial_partial"] is partial
    assert report["partial_path"] == "exception.attributes.quantbt_financial_partial"
    assert report["partial_occurrences"] == 1
    assert report["root_native"] is report["root_metadata"] is report["root_observation_history"] is None
    assert report["traceback_bound"] is None


@pytest.mark.parametrize("change", ("missing", "mismatch", "bool", "overflow", "none"))
def test_incomplete_or_inconsistent_native_attachments_held(domain, change):
    error = authored("Capacity; failed_operation=Some(1)",
                     partial=SimpleNamespace(status="INCOMPLETE"), failed=1)
    if change == "missing":
        del error.uncertain_operation
    elif change == "mismatch":
        error.failed_operation = 2
    elif change == "bool":
        error.uncertain_operation = True
    elif change == "overflow":
        error.uncertain_operation = 2**64
    else:
        error.quantbt_financial_partial = None
    with pytest.raises(errors.Uncertified):
        errors.exception_shape(error, domain)


def test_result_plus_partial_is_not_the_supported_generic_invocation(domain):
    error = authored("Capacity; failed_operation=None", partial=SimpleNamespace(status="INCOMPLETE"))
    with pytest.raises(errors.Uncertified, match="result plus exception"):
        errors.exception_shape(error, domain, result=SimpleNamespace(native=error.quantbt_financial_partial))


def test_authored_error_packet_matches_actual_generic_codec_partial_path(domain):
    partial = SimpleNamespace(status="INCOMPLETE", lifecycle_status="CARRY_INCOMPLETE",
        observation_history=SimpleNamespace(values=np.array([1, 2], dtype="<i8")))
    error = authored("Capacity; failed_operation=Some(7)", partial=partial, failed=7)
    report, owner = errors.exception_shape(error, domain)
    payloads, specs, native_class, complete = packets._encode(None, error)
    root = json.loads(payloads["header"])
    assert owner is partial and not complete and native_class is None
    assert root["native"] is root["metadata"] is root["observation_history"] is None
    assert root["capture_errors"] == [] and len(specs) == 1
    attributes = root["exception"]["attributes"]
    assert attributes["failed_operation"] == 7 and attributes["uncertain_operation"] is None
    saved = attributes["quantbt_financial_partial"]["$object"]
    assert saved["status"] == "INCOMPLETE" and saved["lifecycle_status"] == "CARRY_INCOMPLETE"
    assert set(saved["observation_history"]["$object"]["values"]) == {"$array"}
    assert root["exception"]["traceback"] == "ValueError: " + error.args[0] + "\n"
    assert set(root["exception"]) == set(report["exception_fields"]) | {"traceback"}
    assert "partial_location" not in root["exception"] and "classification" not in root["exception"]


def test_authored_no_partial_packet_has_empty_attrs_and_no_native(domain):
    error = authored("Overflow; failed_operation=None")
    payloads, specs, _, complete = packets._encode(None, error)
    root = json.loads(payloads["header"])
    assert root["exception"]["attributes"] == {} and not specs and not complete
    assert root["exception"]["args"] == list(error.args)


def test_error_layout_binds_generic_codec_but_never_fabricates_traceback(domain):
    root = errors.generic_error_layout(domain)
    fields = dict(root.fields)
    assert fields["native"].kind == fields["metadata"].kind == fields["observation_history"].kind == "null"
    assert dict(dict(fields["exception"].fields)["attributes"].fields) == {}
    assert measure(root) is None
    partial = Layout("object", class_name="FinancialReplayOutputCore", fields=(("status", Layout("str", maximum=10)),))
    held = errors.generic_error_layout(domain, partial=True, partial_layout=partial)
    attrs = dict(dict(dict(held.fields)["exception"].fields)["attributes"].fields)
    assert attrs["quantbt_financial_partial"] is partial
    assert measure(held) is None
    assert dict(dict(held.fields)["exception"].fields)["traceback"].kind == "unknown"


def test_message_and_field_bounds_cover_supported_registry(domain):
    bounds = domain.bounds()
    for reason in domain.reasons:
        message = reason + errors.SUFFIX + "Some(" + str(errors.U64_MAX) + ")"
        assert len(message) <= bounds["message_characters"]
        assert len(errors._json(message)) <= bounds["message_json_bytes"]
        attrs = dict(failed_operation=errors.U64_MAX, uncertain_operation=errors.U64_MAX,
                     quantbt_financial_partial=None)
        size = len(errors._json(errors._exception_fields(message, attrs))) - 4
        assert size <= bounds["partial_fields_json_overhead"]
    proof = errors.supported_native_payload_bound(domain)
    assert proof["finite"] and not proof["all_native_errors_closed"]
    assert proof["traceback_obligation"].startswith("HELD")
    assert bounds["complete_exception_json_bytes"] is None


def test_unicode_json_bound_includes_non_bmp_surrogate_pairs():
    assert errors.json_string_bound(1) == len(errors._json(chr(0x10000))) == 14
    assert errors.json_string_bound(2, printable_ascii=True) == len(errors._json('"\\')) == 6
    for bad in (-1, True, 1.0, None):
        with pytest.raises(errors.Uncertified):
            errors.json_string_bound(bad)


def test_rust_census_uses_lexer_not_comments_or_arbitrary_string_occurrences():
    raw = b'''// InvalidInput("comment")
    const TEXT: &str = "not a producer";
    fn invalid<T>(reason: &'static str) { Err(Error::InvalidInput(reason)) }
    fn run() { invalid("real helper"); Err(Error::InvalidInput("real direct")); }
    '''
    values, sites, unproved = errors._literal_census({"sample.rs": raw})
    assert values == ("real direct", "real helper")
    assert len(sites) == 2 and unproved == (("sample.rs", 3, "InvalidInput"),)


def test_source_byte_invalidation_rejects(tmp_path):
    path = tmp_path / "source.rs"
    path.write_bytes(b"changed")
    with pytest.raises(errors.Uncertified, match="invalidation"):
        errors._read_pinned(path, hashlib.sha256(b"original").hexdigest())


def test_exact_source_request_wheel_and_codec_binding():
    from tools.q121_runtime.controller_controls import pilot_roster
    request = pilot_roster()["B01"]
    domain = errors.source_error_domain("B01", request)
    assert domain.request_sha256 == errors.inventory.authenticate_request("B01", request)
    assert domain.wheel_sha256 == errors.inventory.WHEEL_SHA256
    assert errors.FFI in dict(domain.source_pins)
    assert len(domain.numeric_pairs) == 29 and domain.invalid_input_literals
    assert "bar range without open" in domain.invalid_input_literals
    assert domain.nonliteral_sites
    if sys.version_info[:2] == (3, 12):
        plan = errors.planned_traceback_plan(domain)
        proof = plan.bound(domain)
        assert proof["status"] == "FINITE_PLANNED_STACK_ONLY"
        assert len(plan.frames) == 4 and proof["traceback_utf8_bytes"] > 0
        assert proof["frame_functions"] == [name for _, name in errors.PLANNED_FRAMES]
        assert not proof["native_execution_authorized"]
        root = errors.generic_error_layout(domain, traceback_plan=plan)
        assert measure(root) is not None
        with pytest.raises(errors.Uncertified, match="foreign or missing"):
            errors.verified_generic_exception(authored("Overflow; failed_operation=None"), domain, plan)
        with pytest.raises(errors.Uncertified, match="evidence changed"):
            errors.verified_generic_exception(authored("Overflow; failed_operation=None"), domain,
                                             replace(plan, frames=()))
    with pytest.raises(ValueError, match="exact registered"):
        errors.source_error_domain("B01", replace(request, financial=replace(request.financial, retention="score")))


def test_scalar_absent_domains_do_not_remove_preflight_order_risk():
    advice = errors.scalar_string_advice()
    assert advice["product_status"] == () and advice["financial_risk"] is None
    assert advice["risk_summary"] == "CALLABLE_RETURNS_NONE_NOT_A_GETTER"
    assert advice["summary_product_and_risk_sections"] == "ABSENT_KEYS_NOT_NULL_PLACEHOLDERS"
    assert advice["withdrawable_status"] == advice["available_margin_status"]


def test_finite_scalar_strings_do_not_invent_counts_or_omit_secondary_errors(domain):
    value = errors.financial_scalar_domains(domain)
    assert value["numeric_decimal_characters"]["i128_decimal"] == 40
    assert value["normal_checked_output_error"] == "IMPOSSIBLE_ON_SUCCESS_BECOMES_BATCH_FAILURE"
    assert "supported_liquidity_output_error" in value["outstanding_row_characters"]
    assert value["absent"]["product_status"] == ()
