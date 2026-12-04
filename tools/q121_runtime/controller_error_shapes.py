"""Whole supported-error layouts; failure custody is not financial success."""
from dataclasses import replace

from . import controller_bound_errors as errors
from . import controller_batch_capture as batch
from .controller_exact_output import normal_layout, manifest_upper
from .controller_output_inventory import ROOT, authenticate_request, inventory
from .limited165.actual_domains import domain as literal
from .limited165.wire_capture import object_layout
from .limited165.wire_schema import Layout, fingerprint, need, validate_roster, wire_bounds

RUNTIME = "rust/crates/quantbt-engine/src/account/carry/runtime.rs"
FFI = "rust/native_event/src/financial_replay.rs"
OUTPUT = "rust/native_event/src/financial_output.rs"
CODEC = "tools/q121_runtime/limited165/packets.py"


def bind_domain(case_id, envelope, source_domain):
    """Reuse a source census only with the current exact request and source pins."""
    need(type(source_domain) is errors.ErrorDomain, "source-census domain required")
    current = inventory()
    pins = dict(source_domain.source_pins)
    need(source_domain.wheel_sha256 == current["wheel_sha256"]
         and all(pins.get(name) == digest for name, digest in current["source_pins"].items()),
         "current error-domain source binding")
    for name, digest in pins.items():
        errors._read_pinned(ROOT / name, digest)
    identity = authenticate_request(case_id, envelope)
    return replace(source_domain, request_sha256=identity)


def partial_layout(case_id, envelope):
    """All committed prefixes, including pre-configuration and later failures.

    Cardinalities are the same finite upper induction as the normal run, not
    observed counts. Failure reporting can add two secondary diagnostic rows.
    Partial FFI adapt uses valuation=None and duplicates=None regardless of how
    many operations committed. History complete may be true after a later error.
    """
    normal, proof = normal_layout(case_id, envelope)
    fields = dict(dict(normal.fields)["native"].fields)
    fields.update(nav=Layout("null"), collateral_adjusted_value=Layout("null"),
        duplicate_operations=Layout("null"), status=literal("INCOMPLETE"),
        lifecycle_status=literal("CARRY_INCOMPLETE"),
        valuation_issues=Layout("list", maximum=0, item=Layout("str", maximum=0)),
        risk_discrepancies=Layout("list", maximum=0, item=Layout("str", maximum=0)))
    for name in ("account_ids", "account_nav", "account_nav_valid"):
        fields[name] = replace(fields[name], shape=(0,))
    fields["bar_controller"] = replace(fields["bar_controller"], nullable=True)
    fields["order_execution"] = replace(fields["order_execution"], nullable=True)
    fields["observation_history"] = replace(fields["observation_history"], nullable=True)
    fields["carry_outstanding"] = replace(fields["carry_outstanding"],
        maximum=fields["carry_outstanding"].maximum + 2)
    result = replace(dict(normal.fields)["native"], fields=tuple(sorted(fields.items())), nullable=False)
    validate_roster(result, inventory())
    return result, dict(request_sha256=proof["request_sha256"], work=proof["work"],
        history=proof["history"], normal_layout_sha256=fingerprint(dict(normal.fields)["native"]),
        source_refs=(RUNTIME, FFI, OUTPUT),
        partial_schema="EXACT_CURRENT_GETTERS_WITH_NULL_VALUATION_AND_OPTIONAL_PREFIX_COMPONENTS",
        financial_status="INCOMPLETE_NOT_PASS", wrapper_history_occurrences=0,
        native_history_occurrences=1, extra_secondary_outstanding_rows=2,
        outstanding_row_ascii_upper=fields["carry_outstanding"].item.maximum,
        completion_proved=False, native_execution_authorized=False)


def error_layouts(case_id, envelope, source_domain):
    bound = bind_domain(case_id, envelope, source_domain)
    old_plan = errors.planned_traceback_plan(bound)
    plan = batch.planned_stack(bound)
    native, proof = partial_layout(case_id, envelope)
    roots = dict(early=errors.generic_error_layout(bound, traceback_plan=old_plan),
        partial=errors.generic_error_layout(bound, partial=True, partial_layout=native, traceback_plan=old_plan))
    for name,root in roots.items():
        outer = dict(root.fields)
        fault = dict(outer["exception"].fields)
        fault["traceback"] = Layout("str", maximum=plan.bound(bound)["traceback_utf8_bytes"])
        outer["exception"] = replace(outer["exception"], fields=tuple(sorted(fault.items())))
        roots[name] = replace(root, fields=tuple(sorted(outer.items())))
    return roots, dict(proof, planned_traceback=plan.bound(bound),
        source_census_request_sha256=source_domain.request_sha256,
        caller="controller_batch_capture.capture_static_orders",
        message_parser="controller_batch_capture.parse_message; conservative InjectedPrecommit union",
        error_owner_path="exception.attributes.quantbt_financial_partial",
        root_native=None, root_metadata=None, root_observation_history=None,
        capture_errors_domain=(), codec=CODEC, live_stack_verified=False)


def supported_certificate(case_id, envelope, source_domain):
    """Finite supported shape only; route coverage determines later admission."""
    roots, proof = error_layouts(case_id, envelope, source_domain)
    branches = {}
    for name, root in roots.items():
        wire = wire_bounds(root, header_mode="indent2_v1")
        manifest = manifest_upper(case_id, proof["request_sha256"], wire.get("array_count", 0))
        # Generic failure publication records native_class=None. Four JSON null
        # bytes are dominated by the existing 128-character class-string upper.
        manifest = dict(manifest, native_class_domain=(None,), null_class_dominated=True)
        branches[name] = dict(wire=wire, manifest=manifest, layout_sha256=fingerprint(root),
            fits=wire["status"] == "DECLARED_WIRE_DOMAIN_FITS" and manifest["fits"])
    return dict(schema="quantbt.controller_supported_error_shapes.v1", case_id=case_id,
        status="SUPPORTED_ERROR_SHAPES_FIT" if all(b["fits"] for b in branches.values())
            else "REJECT_SUPPORTED_ERROR_SHAPE_BOUND",
        branches=branches, proof=proof,
        financial_public_json=dict(status="UNAVAILABLE_NO_SUCCESS_RESULT",
            reason="NATIVE_EXCEPTION_PRECEDES_ADAPT_AND_FULL_REPORT",
            numeric_report_emitted=False, no_synthetic_summary=True,
            error_custody="COMPLETE_GENERIC_PACKET_NOT_A_TRUNCATED_FINANCIAL_REPORT"),
        coverage_requires_route_and_ingress_proof=True,
        complete_output_bound=False, native_execution_authorized=False,
        actual_source_certified=False, financial_status="FAIL", authored_or_source_only=True)


def reconcile_error_packet(root, certificate, source_domain):
    """Cold shape assertions supplement, never replace, money/accounting audit."""
    need(type(root) is dict and set(root) == {"native", "metadata", "observation_history",
        "exception", "capture_errors"}, "whole generic packet root")
    need(root["native"] is root["metadata"] is root["observation_history"] is None,
         "failure must not hoist or duplicate partial/result")
    need(root["capture_errors"] == [], "getter or capture failure remains uncertified")
    fault = root["exception"]
    need(type(fault) is dict and set(fault) == {"module", "type", "message", "args",
         "traceback", "attributes"}, "whole exception fields required")
    need(fault["module"] == "builtins" and fault["type"] == "ValueError"
         and fault["args"] == [fault["message"]], "native exception shape")
    parsed = batch.parse_message(fault["message"], source_domain)
    need(type(fault["traceback"]) is str and len(fault["traceback"].encode("utf-8"))
         <= certificate["proof"]["planned_traceback"]["traceback_utf8_bytes"],
         "traceback exceeds planned profile; retain without certification")
    attrs = fault["attributes"]
    need(type(attrs) is dict and (not attrs or set(attrs) == {
        "failed_operation", "uncertain_operation", "quantbt_financial_partial"}),
        "all-or-none native attachments")
    kind = "partial" if attrs else "early"
    need(certificate["branches"][kind]["fits"], "supported branch must fit")
    need(attrs or parsed["failed_operation"] is None, "missing failed-operation attachment")
    if attrs:
        need(all(attrs[name] is None or type(attrs[name]) is int and 0 <= attrs[name] < 2**64
            for name in ("failed_operation", "uncertain_operation")), "exact u64 operation markers")
        need(attrs["failed_operation"] == parsed["failed_operation"], "operation marker mismatch")
        partial = attrs["quantbt_financial_partial"]
        need(type(partial) is dict and set(partial) == {"$object"}, "single tagged partial owner")
        fields = partial["$object"]
        need(fields.get("status") == "INCOMPLETE" and fields.get("nav") is None
             and fields.get("collateral_adjusted_value") is None,
             "partial cannot claim financial completion or terminal NAV")
    return dict(status="COLD_SUPPORTED_SHAPE_ONLY", branch=kind, financial_status="FAIL",
        accounting_certified=False, native_execution_proved=False)
