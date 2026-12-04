"""Source/cold error domains for the exact eleven static controller requests.

This is not a capture adapter or an execution admission. A supported exception
SHAPE is still a financial failure; authored exceptions prove no native outcome.
The current Rust literal census is a finite supported enclosure, not a complete
argument-flow proof. Tracebacks, partial buffers and arbitrary Python failures
remain separate obligations. Nothing here renders, truncates or executes them.
"""
import ast
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys
import traceback
from types import FunctionType

from . import controller_output_inventory as inventory
from .packet_public import error_provenance_v2 as provenance
from .packet_public import error_catalog_v2 as trace_source

ROOT = inventory.ROOT
ENGINE = "rust/crates/quantbt-engine/src/"
DOMAIN = "rust/crates/quantbt-domain/src/"
TYPES = ENGINE + "account/native_currency/types.rs"
REPLAY = ENGINE + "account/native_currency/replay.rs"
CARRY = ENGINE + "account/carry/runtime.rs"
QUANTITY = DOMAIN + "quantity_contract.rs"
FFI = "rust/native_event/src/financial_replay.rs"
U64_MAX = (1 << 64) - 1
SUFFIX = "; failed_operation="
LEAF_CODES = frozenset((
    "Overflow", "UnknownAccount", "UnknownCurrency", "UnknownInstrument",
    "InsufficientSpendable", "BorrowCapacity", "InsufficientLiability",
    "InvalidReservation", "StalePreview", "DuplicateConflict",
    "UnsupportedCorrection", "Capacity", "Poisoned", "CommittedOutputIncomplete",
))
SUPPORT_PINS = {
    "tools/q121_runtime/controller_output_inventory.py":
        "93323d0de2e3321d04d55fa9de386c7ac76db1a8d11b9c1f5febd2dc1e9d81a9",
    "tools/q121_runtime/controller_controls.py":
        "855804f21957ca31d4b72b3467695ea5816760856ee7e1a020ce66129401e4b3",
    "tools/q121_runtime/limited165/wire_capture.py":
        "9b2cb0582a97e5ba9b2aba0a9a4b09032fcd7c9363b682b3a17cc86d04a0d2f0",
    "tools/q121_runtime/limited165/wire_schema.py":
        "8c78c790fd48757fb24940d43477ceeebc8aa3a3eb69bf71fc03f4d2d89da19c",
    "tools/q121_runtime/packet_public/error_provenance_v2.py":
        "883f71dff533ab8a1a5f4fca1426e09dac43b41772cf7032d7d857de8191ba5d",
    "tools/q121_runtime/controller_controls_output.py":
        "6c4c3570fb3ffce07764662f2740951e3267134fa56a4089dfd7bd17c9bf55db",
    "tools/q121_runtime/limited165/packets.py":
        "46a022ee3a0964de4787242b6b3560f937c3e0ae61811ef677b34d31be1c4865",
    "tools/q121_runtime/pilot164/packet.py":
        "c9d19760f0c7b055b42d95d506b0b5b51903a14a6ec798a88be88de2a431e4c1",
    "tools/q121_runtime/campaign164_store.py":
        "9bfca2817a93f56a85198bbc7d64e926a9f3aefcc92a0baf9d2b6b3726de6536",
    "tools/q121_runtime/limited165/output_tree.py":
        "261dfca98c72450b9573123786a61f6f27d05a30f2fac620bcc375e4a7a5c7b5",
    "tools/q121_runtime/packet_public/error_catalog_v2.py":
        "00593ec350764718741626fbb0c7d94406e36b6f264ff192d66605b39aaa9e35",
}
SOURCE_REFS = (
    FFI, TYPES, REPLAY, CARRY, QUANTITY,
    "rust/native_event/src/financial_output.rs",
    "rust/native_event/src/product_output.rs",
    "rust/native_event/src/product_request.rs",
    "rust/native_event/src/risk_request.rs",
    "src/quantbt/backends/financial_order_adapter.py",
    "src/quantbt/backends/financial_replay_adapter.py",
    "src/quantbt/core/financial_replay.py",
    "src/quantbt/endpoint.py",
    ENGINE + "account/products/lifecycle.rs",
)
HOLDS = (
    "CURRENT_PARAMETERIZED_ARGUMENT_FLOW_NOT_CLOSED_BY_LITERAL_CENSUS",
    "LOWERING_PYO3_GETTER_ADAPTER_ERRORS_NOT_ENUMERATED",
    "EXACT_CATCHER_CODE_OBJECTS_CALL_POSITIONS_AND_PYTHON_FORMATTER_UNBOUND",
    "PARTIAL_NATIVE_BUFFERS_AND_DUPLICATED_HISTORY_REQUIRE_FULL_LAYOUT_PROOF",
    "ARBITRARY_PYTHON_CHAINS_ATTRIBUTES_NOTES_RETAIN_NO_PASS",
    "IO_OOM_INTERRUPTION_PANIC_ATTACHMENT_FAILURE_RETAIN_NO_PASS",
)
_ID = re.compile(r"(?:0|[1-9][0-9]{0,19})", re.ASCII)


class Uncertified(ValueError):
    """Rejected/held evidence, never an accepted native financial result."""


def _need(condition, reason):
    if not condition:
        raise Uncertified(reason)


def json_string_bound(characters, *, printable_ascii=False):
    """Quoted ensure_ascii JSON bytes, valid for compact and indent=2 codecs.

    Six bytes per UTF-16 BMP unit is not enough for arbitrary Python Unicode:
    one non-BMP code point requires TWO escaped surrogate units (twelve bytes).
    The catalogue itself only supports printable ASCII without control escapes.
    """
    _need(type(characters) is int and characters >= 0, "finite string length required")
    _need(type(printable_ascii) is bool, "typed ASCII policy required")
    return 2 + characters * (2 if printable_ascii else 12)


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":")).encode("ascii")


def _exception_fields(message, attributes):
    return dict(module="builtins", type="ValueError", message=message, args=[message],
                attributes=attributes)


def _read_pinned(path, expected):
    path = Path(path)
    _need(not path.is_symlink() and path.is_file(), "source must be a regular nonsymlink file")
    raw = path.read_bytes()
    _need(hashlib.sha256(raw).hexdigest() == expected, "error-domain source invalidation")
    return raw


def _literal_census(sources):
    """Use the existing Rust lexer; never accept comment text as a producer.

    Direct InvalidInput literals and literal invalid()/bad() helper calls form a
    conservative support table. Nonliteral forwarding sites remain recorded, not
    silently certified by seeing the same text somewhere else in the repository.
    """
    values, sites, unproved = set(), [], []
    for path, raw in sorted(sources.items()):
        tokens = provenance._tokens(raw.decode("utf-8-sig"))
        for index, token in enumerate(tokens):
            if token.kind != "ident" or token.text not in {"InvalidInput", "invalid", "bad"}:
                continue
            # Function declarations are not calls or error producers.
            if index and tokens[index - 1].text == "fn":
                continue
            opening = provenance._call_open(tokens, index)
            if opening is None:
                continue
            args, _ = provenance._arguments(tokens, opening)
            literal = provenance._literal(args[0]) if len(args) == 1 else None
            if literal is None or not all(32 <= ord(c) <= 126 for c in literal):
                unproved.append((path, token.line, token.text))
                continue
            values.add(literal)
            sites.append((path, token.line, token.text, literal))
    return tuple(sorted(values)), tuple(sites), tuple(unproved)


@dataclass(frozen=True)
class ErrorDomain:
    """Immutable source evidence. Construction alone is not authentication."""
    request_sha256: str
    wheel_sha256: str
    source_pins: tuple
    invalid_input_literals: tuple
    literal_sites: tuple
    nonliteral_sites: tuple
    numeric_pairs: tuple

    @property
    def reasons(self):
        # Supported source literals are printable ASCII with no Rust escapes.
        invalid = ('InvalidInput("' + value + '")' for value in self.invalid_input_literals)
        numeric = ('NumericContract("' + code + '", "' + field + '")'
                   for code, field in self.numeric_pairs)
        return tuple(sorted((*LEAF_CODES, *invalid, *numeric)))

    def bounds(self):
        reason = max(map(len, self.reasons))
        message = reason + len(SUFFIX) + len("Some(") + 20 + len(")")
        exact_json = max(len(_json(value + SUFFIX + "Some(" + str(U64_MAX) + ")"))
                         for value in self.reasons)
        attached = dict(failed_operation=U64_MAX, uncertain_operation=U64_MAX,
                        quantbt_financial_partial=None)
        no_partial = max(len(_json(_exception_fields(value + SUFFIX + "None", {})))
                         for value in self.reasons)
        partial = max(len(_json(_exception_fields(
            value + SUFFIX + "Some(" + str(U64_MAX) + ")", attached)))
            for value in self.reasons)
        return dict(reason_characters=reason, message_characters=message,
            message_utf8_bytes=message, message_json_bytes=exact_json,
            args_json_bytes=exact_json + 2, module_json_bytes=len(_json("builtins")),
            type_json_bytes=len(_json("ValueError")),
            no_partial_fields_json_bytes=no_partial,
            partial_fields_json_overhead=partial - len(b"null"),
            partial_fields_json_bytes=None,
            fields_exclude_traceback=True,
            traceback_characters=None, traceback_json_bytes=None,
            complete_exception_json_bytes=None,
            printable_ascii_layout_json_bytes=json_string_bound(message, printable_ascii=True),
            generic_unicode_layout_json_bytes=json_string_bound(message),
            message_scope="SUPPORTED_SOURCE_SHAPES_NOT_ALL_NATIVE_ERRORS")


def source_error_domain(case_id, envelope):
    """Authenticate exact request, retained wheel, current sources and codec.

    Reads/hashes only. No native/account/restore/import execution is requested.
    The historical Packet A provenance certificate is NOT reused as a current
    controller closure proof; only its pinned lexer and numeric-pair witness are
    used, with the quantity-contract bytes checked independently below.
    """
    pins = inventory.verify_build_sources(ROOT)
    identity = inventory.authenticate_request(case_id, envelope)
    for name, expected in SUPPORT_PINS.items():
        _read_pinned(ROOT / name, expected)
    _need(all(name in pins for name in SOURCE_REFS), "required wheel-source references absent")
    _need(pins[QUANTITY] == provenance.QUANTITY_CONTRACT_SHA256,
          "numeric pair witness source changed")
    sources = {name: _read_pinned(ROOT / name, expected)
               for name, expected in pins.items()
               if name.endswith(".rs") and name.startswith((ENGINE, DOMAIN))
               and not any("test" in part for part in Path(name).parts)}
    values, sites, unproved = _literal_census(sources)
    provenance._numeric_census(provenance._tokens(sources[QUANTITY].decode("utf-8-sig")))
    _need(values and all('"' not in value and "\\" not in value for value in values),
          "unescaped printable ASCII literal witness required")
    _need(all((code != "NUMERIC_OVERFLOW" and code.isascii() and field.isascii()
               and '"' not in code + field and "\\" not in code + field)
              for code, field in provenance.NUMERIC_CONTRACT_PAIRS), "numeric literal witness")
    own = "tools/q121_runtime/controller_bound_errors.py"
    own_path = ROOT / own
    _need(own_path.is_file() and not own_path.is_symlink(), "helper source identity unavailable")
    own_pin = {own: hashlib.sha256(own_path.read_bytes()).hexdigest()}
    return ErrorDomain(identity, inventory.WHEEL_SHA256,
        tuple(sorted({**pins, **SUPPORT_PINS, **own_pin}.items())), values, sites, unproved,
        provenance.NUMERIC_CONTRACT_PAIRS)


def parse_message(message, domain):
    """Only the batch replay suffix; session/final-risk prefixes are not this route."""
    _need(type(domain) is ErrorDomain, "typed source domain required")
    _need(type(message) is str and message.isascii(), "unregistered native message")
    reason, separator, marker = message.rpartition(SUFFIX)
    _need(separator == SUFFIX and reason in domain.reasons, "unsupported source error reason")
    if marker == "None":
        failed = None
    else:
        _need(marker.startswith("Some(") and marker.endswith(")"), "batch operation suffix")
        digits = marker[5:-1]
        _need(_ID.fullmatch(digits) is not None, "canonical u64 operation marker")
        failed = int(digits)
        _need(failed <= U64_MAX, "operation marker outside u64")
    return dict(reason=reason, failed_operation=failed,
                message_utf8_bytes=len(message), message_json_bytes=len(_json(message)))


def exception_shape(error, domain, *, result=None):
    """Validate authored/native-shaped evidence without formatting a traceback.

    Bind packets._exception/_encode without capture_plan/tree_codec. The partial
    stays in attributes, NOT root.native. Never inspect its getters here.
    Full all-or-none attachments are the supported subdomain. Rust ignores
    setattr failures; incomplete attachments remain UNCERTIFIED, not precommit.
    """
    _need(result is None, "result plus exception is outside supported generic invocation")
    _need(type(error) is ValueError and len(error.args) == 1 and type(error.args[0]) is str,
          "unsupported exception type or arguments")
    _need(error.__cause__ is None and error.__context__ is None
          and not error.__suppress_context__, "exception chain is not closed")
    attrs = vars(error)
    allowed = {"quantbt_financial_partial", "failed_operation", "uncertain_operation"}
    _need(not attrs or set(attrs) == allowed, "unknown or incomplete exception attributes")
    parsed = parse_message(error.args[0], domain)
    partial = attrs.get("quantbt_financial_partial")
    _need(not attrs or partial is not None, "partial attachment has no owner")
    markers = {}
    for name in ("failed_operation", "uncertain_operation"):
        value = attrs.get(name)
        _need(value is None or type(value) is int and 0 <= value <= U64_MAX,
              "operation attribute outside u64")
        markers[name] = dict(present=name in attrs, value=value)
    _need(markers["failed_operation"]["value"] == parsed["failed_operation"],
          "message and failed-operation attribute differ")
    _need(attrs or parsed["failed_operation"] is None, "failed operation attachment absent")
    record = _exception_fields(error.args[0], dict(attrs))
    return dict(status="SUPPORTED_SOURCE_ERROR_SHAPE", exception_fields=record,
        exception_fields_json_bytes=len(_json(record)) if partial is None else None,
        partial_path="exception.attributes.quantbt_financial_partial" if partial is not None else None,
        root_native=None, root_metadata=None, root_observation_history=None,
        partial_occurrences=int(partial is not None), codec="limited165.packets.generic",
        traceback_present=error.__traceback__ is not None, traceback_bound=None,
        financial_status="FAIL", complete_capture_bound=False,
        native_provenance_proved=False, custody="RETAIN_ORIGINAL_EXCEPTION_AND_PARTIAL"), partial


def supported_native_payload_bound(domain):
    """Finite supported error fields, explicitly excluding traceback/partial bytes."""
    _need(type(domain) is ErrorDomain, "typed source domain required")
    return dict(status="FINITE_SUPPORTED_NATIVE_PAYLOAD_TERMS", finite=True,
        bounds=domain.bounds(), exception_module="builtins", exception_type="ValueError",
        args_arity=1, operation_marker_bits=64,
        supported_attributes=((), ("failed_operation", "quantbt_financial_partial", "uncertain_operation")),
        partial_path="exception.attributes.quantbt_financial_partial",
        native_partial_layout_required=True, traceback_obligation="HELD_UNBOUND_EXACT_CALLER_STACK",
        complete_error_packet_bound=False, all_native_errors_closed=False)


def generic_error_layout(domain, *, partial=False, partial_layout=None, traceback_plan=None):
    """Actual generic packet root. Unknown traceback deliberately prevents PASS.

    Caller may supply the SAME complete native layout at the attribute path.
    This does not construct an old-wheel CapturePlan or hoist/duplicate buffers.
    """
    from .limited165.wire_schema import Layout
    _need(type(domain) is ErrorDomain and type(partial) is bool, "typed generic error domain")
    _need(partial or partial_layout is None, "partial layout on no-partial branch")
    _need(partial_layout is None or type(partial_layout) is Layout
          and partial_layout.kind == "object"
          and partial_layout.class_name == "FinancialReplayOutputCore"
          and not partial_layout.nullable, "complete nonnullable native partial layout required")
    def obj(**fields):
        return Layout("object", fields=tuple(sorted(fields.items())))
    def text(size):
        return Layout("str", maximum=size, text_domain="printable_ascii")
    attributes = obj()
    if partial:
        marker = Layout("int", maximum=64, nullable=True)
        attributes = obj(failed_operation=marker, uncertain_operation=marker,
            quantbt_financial_partial=Layout("unknown") if partial_layout is None else partial_layout)
    message = text(domain.bounds()["message_characters"])
    trace = Layout("unknown")
    if traceback_plan is not None:
        _need(type(traceback_plan) is PlannedTraceback
              and traceback_plan == planned_traceback_plan(domain), "source-canonical traceback plan required")
        # The plan only accepts ASCII rendered frame text, including newlines.
        trace = Layout("str", maximum=traceback_plan.bound(domain)["traceback_utf8_bytes"])
    error = obj(module=text(len("builtins")), type=text(len("ValueError")),
        message=message, args=Layout("list", maximum=1, item=message),
        traceback=trace, attributes=attributes)
    return obj(native=Layout("null"), metadata=Layout("null"),
        observation_history=Layout("null"), exception=error,
        capture_errors=Layout("tuple"))


PLANNED_FRAMES = (
    ("tools/q121_runtime/controller_bound_errors.py", "planned_static_orders_capture"),
    ("src/quantbt/endpoint.py", "QuantBTEndpoint.backtest"),
    ("src/quantbt/backends/financial_order_adapter.py", "run_native_financial_orders"),
    ("src/quantbt/core/financial_replay.py", "run_financial_replay"),
)


@dataclass(frozen=True)
class PlannedTraceback:
    frames: tuple
    source_pins: tuple
    python_version: str
    formatter_sha256: str

    def bound(self, domain):
        fixed = len("Traceback (most recent call last):\nValueError: \n")
        size = fixed + sum(frame.rendered_bytes for frame in self.frames)
        size += domain.bounds()["message_utf8_bytes"]
        return dict(status="FINITE_PLANNED_STACK_ONLY", traceback_utf8_bytes=size,
            # Conservative for ASCII escapes and all possible frame text.
            traceback_json_bytes=json_string_bound(size),
            frame_functions=[frame.code.co_qualname for frame in self.frames],
            binding="SOURCE_CANONICAL_REQUIRES_EXACT_LIVE_CODE_AND_CALL_CURSORS",
            native_execution_authorized=False)


def _check_formatter():
    raw = Path(traceback.__file__).read_bytes()
    trace_source._formatter_binding(raw)
    compiled = {code.co_qualname: code for code in trace_source._codes(compile(raw,
        traceback.__file__, "exec", dont_inherit=True, optimize=sys.flags.optimize))}
    # Bind extraction/exception-only rendering as well as individual frame text.
    owners = [traceback, traceback.TracebackException, traceback.StackSummary, traceback.FrameSummary]
    for owner in owners:
        for member in vars(owner).values():
            if isinstance(member, (classmethod, staticmethod)):
                member = member.__func__
            if type(member) is FunctionType and member.__module__ == "traceback":
                _need(member.__qualname__ in compiled
                    and trace_source._same_code(member.__code__, compiled[member.__qualname__]),
                    "live traceback formatter changed")
    return hashlib.sha256(raw).hexdigest()


def planned_traceback_plan(domain):
    """Compile/inspect pinned source, never execute an endpoint or source module.

    The root catcher is deliberately fixed here. Direct backend calls and outer
    caller frames are different profiles and are NOT admitted by this plan.
    """
    _need(type(domain) is ErrorDomain, "typed source domain required")
    formatter = _check_formatter()
    pins, frames = dict(domain.source_pins), []
    for (path, qualified), target in zip(PLANNED_FRAMES,
            ("backtest", "run_native_financial_orders", "run_financial_replay", "run_financial_account_v1"), strict=True):
        _need(path in pins, "planned frame source not authenticated")
        raw = _read_pinned(ROOT / path, pins[path])
        codes = {code.co_qualname: code for code in trace_source._codes(compile(raw,
            str(ROOT / path), "exec", dont_inherit=True, optimize=sys.flags.optimize))}
        code = codes[qualified]
        node = dict(trace_source._ast_functions(ast.parse(raw)))[qualified]
        calls = [call for call in trace_source._call_nodes(node)
                 if trace_source._call_name(call) == target]
        positions = {(call.lineno, call.end_lineno, call.col_offset, call.end_col_offset) for call in calls}
        _need(positions and positions <= set(code.co_positions()), "planned native call cursor unproved")
        lines = tuple(raw.decode("utf-8-sig").splitlines(keepends=True))
        rendered = [traceback.StackSummary().format_frame_summary(
            trace_source._frame_summary(code, lines, position)) for position in positions]
        _need(all(text.isascii() for text in rendered), "non-ASCII traceback frame outside planned profile")
        cap = max(len(text) for text in rendered)
        frames.append(trace_source.BoundFrame(code, lines, cap, tuple(sorted(positions))))
    selected = {path: pins[path] for path, _ in PLANNED_FRAMES}
    return PlannedTraceback(tuple(frames), tuple(sorted(selected.items())), sys.version, formatter)


def verified_generic_exception(error, domain, plan):
    """Preserve actual formatted traceback only for the complete fixed stack.

    Return a Mapping accepted unchanged by packets._exception. The original
    exception/partial must also remain in caller custody; no frames are stripped.
    """
    evidence, partial = exception_shape(error, domain)
    _need(type(plan) is PlannedTraceback and plan.python_version == sys.version,
          "planned traceback runtime unbound")
    derived = planned_traceback_plan(domain)
    _need(plan == derived, "planned traceback evidence changed")
    plan = derived
    _need(_check_formatter() == plan.formatter_sha256, "formatter identity changed")
    for path, expected in plan.source_pins:
        _read_pinned(ROOT / path, expected)
    rendered, cursor = [], error.__traceback__
    for frame in plan.frames:
        _need(cursor is not None and trace_source._same_code(cursor.tb_frame.f_code, frame.code),
              "foreign or missing traceback frame")
        _need(cursor.tb_frame.f_globals.get("__file__") == frame.code.co_filename,
              "traceback module file identity changed")
        offset = cursor.tb_lasti
        _need(type(offset) is int and offset >= 0 and offset % 2 == 0, "traceback cursor")
        positions = tuple(frame.code.co_positions())
        _need(offset // 2 < len(positions), "traceback cursor outside code")
        position = positions[offset // 2]
        _need(position in frame.positions and cursor.tb_lineno == position[0],
              "traceback outside pinned native call")
        rendered.append(traceback.StackSummary().format_frame_summary(
            trace_source._frame_summary(frame.code, frame.source_lines, position)))
        cursor = cursor.tb_next
    _need(cursor is None, "extra traceback frames are not bounded")
    expected = "Traceback (most recent call last):\n" + "".join(rendered) + "ValueError: " + error.args[0] + "\n"
    actual = "".join(traceback.format_exception(error))
    _need(actual == expected and len(actual.encode("utf-8")) <= plan.bound(domain)["traceback_utf8_bytes"],
          "actual traceback differs from source-derived bound")
    record = dict(evidence["exception_fields"], traceback=actual)
    _need(partial is None or record["attributes"]["quantbt_financial_partial"] is partial,
          "partial ownership changed")
    return record


def planned_static_orders_capture(endpoint, request, domain, plan):
    """DORMANT planned producer/catcher; invocation needs separate native grant.

    Endpoint configuration must select static native-currency orders, no family,
    and matching retention. Source/cold functions never invoke this function.
    """
    from .controller_controls import request_sha256
    _need(type(domain) is ErrorDomain and request_sha256(request) == domain.request_sha256,
          "planned request identity changed")
    _need(type(endpoint).__module__ == "quantbt.endpoint"
          and type(endpoint).__name__ == "QuantBTEndpoint", "planned public endpoint identity")
    metadata = endpoint.config.metadata
    _need(metadata.get("event_accounting_backend") == "native_currency_v1"
          and metadata.get("financial_order_input_mode") == "orders"
          and metadata.get("financial_family_spec") is None
          and endpoint.config.report_level == request.financial.retention,
          "planned static order route changed")
    _need(type(plan) is PlannedTraceback and plan == planned_traceback_plan(domain),
          "planned catcher source is not bound")
    try:
        return endpoint.backtest(financial_request=request, strategy=None)
    except ValueError as error:
        return verified_generic_exception(error, domain, plan)


def error_certificate(case_id, envelope):
    """Source-authenticated finite terms and explicit unresolved envelope branches."""
    domain = source_error_domain(case_id, envelope)
    try:
        plan = planned_traceback_plan(domain)
        planned = dict(plan.bound(domain), source_pins=dict(plan.source_pins),
                       formatter_sha256=plan.formatter_sha256,
                       python_version=plan.python_version)
    except (Uncertified, trace_source.Uncertified, KeyError, OSError, ValueError) as error:
        planned = dict(status="HELD_PLANNED_TRACEBACK", reason=str(error))
    return dict(schema="quantbt.controller_output.error_domain.v1", status="HELD",
        scope="EXACT_ELEVEN_STATIC_ORDERS_REQUESTS_SUPPORTED_ERROR_SHAPES",
        request_sha256=domain.request_sha256, wheel_sha256=domain.wheel_sha256,
        manifest_sha256=inventory.MANIFEST_SHA256, source_pins=dict(domain.source_pins),
        finite_message_bounds=domain.bounds(),
        supported_native_payload_bound=supported_native_payload_bound(domain),
        codec="controller_controls_output.write_packet -> limited165.packets.generic",
        codec_options=dict(capture_plan=None, tree_codec=None),
        planned_traceback=planned,
        caller_obligations=["LATER_NATIVE_ADMISSION", "EXACT_DORMANT_CATCHER_AND_LIVE_FRAME_VERIFICATION",
            "RESULT_NONE_ON_EXCEPTION", "RETAIN_ORIGINAL_ERROR_AND_UNIQUE_ATTRIBUTE_PARTIAL",
            "DO_NOT_SUBSTITUTE_OLD_WHEEL_CAPTUREPLAN_OR_TREE_CODEC"],
        supported_leaf_codes=sorted(LEAF_CODES),
        invalid_input_literal_count=len(domain.invalid_input_literals),
        numeric_pair_count=len(domain.numeric_pairs),
        nonliteral_sites=[list(site) for site in domain.nonliteral_sites],
        reason_registry_sha256=hashlib.sha256(_json(domain.reasons)).hexdigest(),
        branches=dict(normal=dict(exception=None, capture_errors=[],
            native="FULL_SUCCESS_LAYOUT_REQUIRED", metadata="FULL_WRAPPER_LAYOUT_REQUIRED",
            observation_history="FULL_WRAPPER_HISTORY_REQUIRED"),
            early_batch_error=dict(native=None, metadata=None, observation_history=None,
                failed_operation=None, uncertain_operation=None,
                attachment_presence=False, precommit_inferred=False),
            partial_batch_error=dict(native=None,
                metadata=None, observation_history=None,
                partial_path="exception.attributes.quantbt_financial_partial",
                partial_occurrences=1,
                native_observation_history="PRESERVE_INSIDE_ATTRIBUTE_PARTIAL",
                attachment_presence=True, operation_marker_bits=64,
                possible_financial_status="INCOMPLETE",
                possible_lifecycle_status="CARRY_INCOMPLETE")),
        source_refs=list(SOURCE_REFS), holds=list(HOLDS),
        source_authenticated=True, message_domain_closed=False,
        complete_output_bound=False, native_execution_authorized=False,
        unknown_error_policy="UNCERTIFIED_RETAIN_NO_TRUNCATION_NO_RETRY_NO_PASS")


def scalar_string_advice():
    """Source conclusions to combine with exact-request authentication, not counts."""
    return dict(
        status=("COMPLETE", "UNPRICEABLE", "INCOMPLETE"),
        lifecycle_status=("NOT_REQUESTED", "NO_OUTSTANDING_OBLIGATIONS",
                          "OUTSTANDING_OR_CENSORED", "CARRY_INCOMPLETE"),
        withdrawable_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
        available_margin_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
        product_status=(), product_risk_as_of=None, product_risk_event_id=None,
        product_risk_base_nav=None, financial_risk=None,
        risk_unit_arrays="EMPTY_NOT_ORDER_PREFLIGHT_RISK", product_arrays="EMPTY",
        risk_summary="CALLABLE_RETURNS_NONE_NOT_A_GETTER",
        summary_product_and_risk_sections="ABSENT_KEYS_NOT_NULL_PLACEHOLDERS",
        native_partial_status="INCOMPLETE_WITH_NO_VALUATION_ISSUES",
        risk_discrepancies="MODEL_PROPOSAL_DOES_NOT_RECORD_RECORDED_FACT_DISCREPANCIES",
        outstanding_strings="COUNTS_AND_SECONDARY_ERROR_STRINGS_REQUIRE_SEPARATE_PROOF",
        source_refs=list(SOURCE_REFS), exact_request_authentication_required=True)


def financial_scalar_domains(domain):
    """Finite scalar/row string terms; main owns their cardinality induction."""
    _need(type(domain) is ErrorDomain, "typed source domain required")
    advice = scalar_string_advice()
    strings = {name: advice[name] for name in ("status", "lifecycle_status",
        "withdrawable_status", "available_margin_status")}
    maxima = {name: max(map(len, value)) if type(value) is tuple else len(value)
              for name, value in strings.items()}
    # Signed-128 Debug decimal includes a sign and at most 39 magnitude digits.
    numeric = dict(i64_decimal=20, u64_decimal=20, i128_decimal=40, u128_decimal=39)
    reason = domain.bounds()["reason_characters"]
    rows = dict(
        balance=len("account0/currency0: debt=,interest=,claim=,payable=,locked=,cash=") + 6 * 20,
        redemption=len("redemption: locked=,pending=") + 20 + 2 * 20,
        position=len("account0/instrument0: open lots=") + 20,
        reservation=len("reservation: funded remainder") + 20,
        supported_order_output_error=len("order output unavailable: ") + reason,
        supported_liquidity_output_error=len("liquidity table unavailable: ") + reason)
    return dict(source_authenticated_by_caller=True, fixed_string_domains=strings,
        fixed_string_characters=maxima,
        fixed_string_json_bytes={name: 2 + size for name, size in maxima.items()},
        numeric_decimal_characters=numeric, outstanding_row_characters=rows,
        outstanding_row_json_bytes={name: 2 + size + (4 if name.startswith("supported_") else 0)
                                     for name, size in rows.items()},
        outstanding_counts="MAIN_PROOF_REQUIRED_NOT_RETENTION_CAPACITY",
        normal_checked_output_error="IMPOSSIBLE_ON_SUCCESS_BECOMES_BATCH_FAILURE",
        secondary_errors="ONLY_SUPPORTED_ENUM_REASON_TERMS_BOUNDED_OTHER_ERRORS_HELD",
        absent=advice, source_refs=[CARRY, TYPES, "rust/native_event/src/financial_output.rs",
            "rust/native_event/src/product_output.rs", ENGINE + "account/products/lifecycle.rs"])
