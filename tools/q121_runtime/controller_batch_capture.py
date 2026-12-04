"""Dormant exact-stack financial-failure catcher; never executes in cold proofs."""
import ast
from dataclasses import replace
import hashlib
import sys
import traceback

from . import controller_bound_errors as old

OWN = "tools/q121_runtime/controller_batch_capture.py"
EXTRA = "InjectedPrecommit"


def parse_message(message, domain):
    """Conservative finite enum union, preserving the old parser unchanged."""
    if type(message) is not str or not message.startswith(EXTRA + old.SUFFIX):
        return old.parse_message(message, domain)
    pins = dict(domain.source_pins)
    raw = old._read_pinned(old.ROOT / old.TYPES, pins[old.TYPES])
    from .controller_error_routes import _enum_variants
    old._need(EXTRA in _enum_variants(old.provenance._tokens(raw.decode())), "enum source changed")
    parsed = old.parse_message("Capacity" + message[len(EXTRA):], domain)
    return dict(parsed, reason=EXTRA, message_utf8_bytes=len(message.encode()),
        message_json_bytes=len(old._json(message)))


def exception_shape(error, domain):
    old._need(type(error) is ValueError and len(error.args) == 1 and type(error.args[0]) is str,
              "unsupported exception type or arguments")
    parsed = parse_message(error.args[0], domain)
    if parsed["reason"] != EXTRA:
        return old.exception_shape(error, domain)
    old._need(error.__cause__ is None and error.__context__ is None
              and not error.__suppress_context__, "exception chain is not closed")
    # Validate markers/ownership with the unchanged parser; the original
    # exception, text, attributes and partial are neither mutated nor replaced.
    surrogate = ValueError("Capacity" + error.args[0][len(EXTRA):])
    vars(surrogate).update(vars(error))
    record, partial = old.exception_shape(surrogate, domain)
    record["exception_fields"] = old._exception_fields(error.args[0], dict(vars(error)))
    return record, partial


def planned_stack(domain):
    base = old.planned_traceback_plan(domain)
    raw = (old.ROOT / OWN).read_bytes()
    filename = str(old.ROOT / OWN)
    codes = {c.co_qualname:c for c in old.trace_source._codes(compile(
        raw,filename,"exec",dont_inherit=True,optimize=sys.flags.optimize))}
    node = dict(old.trace_source._ast_functions(ast.parse(raw)))["capture_static_orders"]
    calls = [c for c in old.trace_source._call_nodes(node) if old.trace_source._call_name(c) == "backtest"]
    positions = {(c.lineno,c.end_lineno,c.col_offset,c.end_col_offset) for c in calls}
    code = codes["capture_static_orders"]
    old._need(positions and positions <= set(code.co_positions()), "exact catcher call cursor")
    lines = tuple(raw.decode().splitlines(keepends=True))
    rendered = [traceback.StackSummary().format_frame_summary(old.trace_source._frame_summary(
        code,lines,p)) for p in positions]
    old._need(all(s.isascii() for s in rendered), "ASCII planned catcher")
    first = old.trace_source.BoundFrame(code,lines,max(map(len,rendered)),tuple(sorted(positions)))
    pins = dict(base.source_pins)
    pins[OWN] = hashlib.sha256(raw).hexdigest()
    return replace(base,frames=(first,*base.frames[1:]),source_pins=tuple(sorted(pins.items())))


def verified_exception(error, domain, plan):
    record, partial = exception_shape(error, domain)
    old._need(type(plan) is old.PlannedTraceback and plan == planned_stack(domain),
              "planned batch catcher evidence changed")
    old._need(plan.python_version == sys.version and old._check_formatter() == plan.formatter_sha256,
              "planned formatter/runtime changed")
    for path,digest in plan.source_pins:
        old._read_pinned(old.ROOT/path,digest)
    rendered,cursor = [],error.__traceback__
    for frame in plan.frames:
        old._need(cursor is not None and old.trace_source._same_code(cursor.tb_frame.f_code,frame.code),
                  "foreign or missing batch traceback frame")
        old._need(cursor.tb_frame.f_globals.get("__file__") == frame.code.co_filename,
                  "traceback module identity changed")
        offset = cursor.tb_lasti
        positions = tuple(frame.code.co_positions())
        old._need(type(offset) is int and offset >= 0 and offset % 2 == 0
                  and offset//2 < len(positions), "exact traceback cursor")
        position = positions[offset//2]
        old._need(position in frame.positions and cursor.tb_lineno == position[0],
                  "traceback outside pinned native call")
        rendered.append(traceback.StackSummary().format_frame_summary(
            old.trace_source._frame_summary(frame.code,frame.source_lines,position)))
        cursor = cursor.tb_next
    old._need(cursor is None, "extra batch traceback frames")
    actual = "".join(traceback.format_exception(error))
    expected = "Traceback (most recent call last):\n"+"".join(rendered)+"ValueError: "+error.args[0]+"\n"
    old._need(actual == expected and len(actual.encode()) <= plan.bound(domain)["traceback_utf8_bytes"],
              "batch traceback differs from complete source bound")
    result = dict(record["exception_fields"],traceback=actual)
    old._need(partial is None or result["attributes"]["quantbt_financial_partial"] is partial,
              "partial ownership changed")
    return result


def capture_static_orders(endpoint, request, domain, plan):
    """DORMANT: future native invocation requires separate execution admission."""
    from .controller_controls import request_sha256
    old._need(type(domain) is old.ErrorDomain and request_sha256(request) == domain.request_sha256,
              "exact planned request identity")
    old._need(type(endpoint).__module__ == "quantbt.endpoint"
              and type(endpoint).__name__ == "QuantBTEndpoint", "exact endpoint identity")
    metadata = endpoint.config.metadata
    old._need(metadata.get("event_accounting_backend") == "native_currency_v1"
              and metadata.get("financial_order_input_mode") == "orders"
              and metadata.get("financial_family_spec") is None
              and endpoint.config.report_level == request.financial.retention,
              "exact static order route")
    old._need(plan == planned_stack(domain), "source-bound catcher required")
    try:
        return endpoint.backtest(financial_request=request,strategy=None)
    except ValueError as error:
        return verified_exception(error,domain,plan)
