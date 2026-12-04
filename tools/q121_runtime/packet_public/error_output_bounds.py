"""Compose declared native partial/error domains with the existing wire service."""
from dataclasses import replace

from ..limited165.actual_domains import fixed
from ..limited165.wire_capture import object_layout
from ..limited165.wire_schema import Layout, measure, wire_bounds
from .successor_bounds import normal_layout


def declaration(request, *, message_bytes, traceback_bytes):
    if any(type(value) is not int or value < 0 for value in (message_bytes, traceback_bytes)):
        raise ValueError("finite source-proved message and traceback upper required")
    root, _ = normal_layout(request)
    fields = dict(root.fields)
    native = fields["native"]
    values = dict(native.fields)
    # finish_report: <=one output-error string plus <=16 live reservations.
    # No debt/product/position claims exist in the fixed spot-only requests.
    values["carry_outstanding"] = fixed((Layout("str", maximum=512),)+
        (Layout("str", maximum=64),)*16)
    fields["native"] = replace(native, fields=tuple(sorted(values.items())), nullable=True)
    fields["metadata"] = fields["observation_history"] = Layout("null")
    marker = object_layout(present=Layout("bool"), value=Layout("int", maximum=64, nullable=True))
    fields["exception"] = object_layout(module=Layout("str", maximum=8), type=Layout("str", maximum=10),
        message=Layout("str", maximum=message_bytes),
        args=Layout("list", item=Layout("str", maximum=message_bytes), maximum=1),
        traceback=Layout("str", maximum=traceback_bytes),
        attributes=object_layout(failed_operation=marker, uncertain_operation=marker),
        partial_location=Layout("str", maximum=6), classification=Layout("str", maximum=18))
    fields["capture_errors"] = fixed(())
    return replace(root, fields=tuple(sorted(fields.items())))


def bound(request, *, message_bytes, traceback_bytes):
    root = declaration(request, message_bytes=message_bytes, traceback_bytes=traceback_bytes)
    upper = wire_bounds(root, header_mode="indent2_v1")
    fits = upper.get("status") == "DECLARED_WIRE_DOMAIN_FITS" and measure(root)[5] <= 24
    return dict(schema="quantbt.packet_a.partial_error_wire.v2", status=(
        "DECLARED_PARTIAL_ERROR_DOMAIN_FITS" if fits else "HOLD_PARTIAL_ERROR_BOUND"),
        bounds=upper, message_bytes=message_bytes, traceback_bytes=traceback_bytes,
        source_closure_external=True, native_execution_authorized=False,
        getter_errors_allowed=[], unknown_or_missing_partial="UNCERTIFIED_NO_MUTATION_INFERENCE",
        physical_io_oom_interruption="UNCERTIFIED_NEVER_FINANCIAL_PASS",
        partial_domain_proof=("committed prefix of bounded native run; metadata/public history absent; "
            "finish_report adds at most one bounded output diagnostic and sixteen reservation obligations"))
