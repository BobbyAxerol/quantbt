"""Cold error-domain evidence for Packet A's static, no-risk controls.

Nothing here imports an endpoint or authorizes a financial call. A finite table
of source literals is an enclosure, not a reachable-error whitelist. Its
argument-flow/roster obligations stay open; unknown errors are UNCERTIFIED.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
import hashlib
import re
import sys
import traceback
from types import CodeType, FunctionType


SCHEMA = "quantbt.packet_public.error_catalog.v2.six_frame_catcher.v1"
TRACEBACK_SCHEMA = "quantbt.packet_public.native_error_traceback.six_frame_catcher.v1"
TRACEBACK_FUNCTIONS = (
    "_run", "invoke", "simulate", "backtest",
    "run_native_financial_orders", "run_financial_replay",
)
U64_MAX = (1 << 64) - 1
SUFFIX = "; failed_operation="
NO_ARGUMENT_CODES = frozenset((
    "Overflow", "UnknownAccount", "UnknownCurrency", "UnknownInstrument",
    "InsufficientSpendable", "BorrowCapacity", "InsufficientLiability",
    "InvalidReservation", "StalePreview", "DuplicateConflict",
    "UnsupportedCorrection", "Capacity", "Poisoned", "InjectedPrecommit",
    "CommittedOutputIncomplete",
))
STATIC_EXCLUDED_CODES = frozenset(("InjectedPrecommit",))
ZERO_ARGUMENT_MESSAGE_BYTES = 70
FORMATTER_SHA256 = "2c44af2848836d9af0c7b3547469695cd22586c64274d362eafcf466af284bd6"
REFERENCE_PINS = (
    ("rust/crates/quantbt-engine/src/account/native_currency/types.rs",
     "dcc0eed0c9d5b49e2ad83e03cd49c5f2df0216ce3ea58396bc4155b5e68856c9"),
    ("rust/native_event/src/financial_replay.rs",
     "6c6572a34f3cff688185f61dd9f15db647d5769d099f946a8b62bef4657d4051"),
)
# These are inspected source examples, not a complete default argument table.
KNOWN_SOURCE_EXAMPLES = (
    "financial replay version",
    "observation operation frontier",
    "replay beyond requested frontier",
)
SIGNED_ALIAS_ERROR = (
    "legacy signed reservation metadata cannot represent these IDs; "
    "use reservation_metadata_u64"
)
FIXED_REQUEST_GETTER_ERRORS = ()
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]{0,19})", re.ASCII)
_DEBUG_TOKEN = r'"(?:[^"\\\x00-\x1f\x7f]|\\(?:["\\nrt0]|u\{[0-9a-f]{1,6}\}))*"'
_PARAMETERIZED = re.compile(
    r"(?:(InvalidInput)\((" + _DEBUG_TOKEN + r")\)|(NumericContract)\(("
    + _DEBUG_TOKEN + r"), (" + _DEBUG_TOKEN + r")\))", re.ASCII,
)


class Uncertified(ValueError):
    """A catalogue/closure rejection, never an accepted financial exception."""


def _need(condition, reason):
    if not condition:
        raise Uncertified(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _debug_ascii(value):
    _need(type(value) is str and value.isascii(), "RUST_NON_ASCII_DEBUG_UNPROVED")
    escapes = {"\0": "\\0", "\t": "\\t", "\r": "\\r", "\n": "\\n",
               '"': '\\"', "\\": "\\\\"}
    return '"' + "".join(
        escapes.get(c, "\\u{" + format(ord(c), "x") + "}")
        if ord(c) < 32 or ord(c) == 127 else escapes.get(c, c)
        for c in value
    ) + '"'


def _normal_string(text, start):
    out, index = [], start + 1
    escapes = {"0": "\0", "n": "\n", "r": "\r", "t": "\t",
               "\\": "\\", '"': '"', "'": "'"}
    while index < len(text):
        char = text[index]
        if char == '"':
            return "".join(out), index + 1
        if char != "\\":
            if char == "\r":
                _need(text[index:index+2] == "\r\n", "RUST_BARE_CR_UNPROVED")
                index += 1
                char = "\n"
            out.append(char)
            index += 1
            continue
        index += 1
        _need(index < len(text), "RUST_UNTERMINATED_ESCAPE")
        char = text[index]
        if char in escapes:
            out.append(escapes[char])
            index += 1
        elif char == "x":
            digits = text[index+1:index+3]
            _need(re.fullmatch(r"[0-9a-fA-F]{2}", digits) is not None,
                  "RUST_HEX_ESCAPE_UNPROVED")
            out.append(chr(int(digits, 16)))
            index += 3
        elif char == "u" and text[index+1:index+2] == "{":
            end = text.find("}", index + 2)
            digits = text[index+2:end].replace("_", "") if end >= 0 else ""
            _need(re.fullmatch(r"[0-9a-fA-F]{1,6}", digits) is not None,
                  "RUST_UNICODE_ESCAPE_UNPROVED")
            code = int(digits, 16)
            _need(code <= 0x10ffff and not 0xd800 <= code <= 0xdfff,
                  "RUST_UNICODE_SCALAR_UNPROVED")
            out.append(chr(code))
            index = end + 1
        elif char in "\r\n":
            if char == "\r":
                _need(text[index:index+2] == "\r\n", "RUST_BARE_CR_UNPROVED")
                index += 1
            index += 1
            while index < len(text) and text[index] in " \t\r\n":
                index += 1
        else:
            raise Uncertified("RUST_ESCAPE_UNPROVED")
    raise Uncertified("RUST_UNTERMINATED_STRING")


def _rust_strings(text):
    """Lex source strings, excluding nested comments and character literals.

    This does not prove static argument flow, macro expansion, or crate closure.
    Byte strings are included conservatively and separately leave a flow HOLD.
    """
    values, holds, index = set(), set(), 0
    while index < len(text):
        if text.startswith("//", index):
            end = text.find("\n", index + 2)
            index = len(text) if end < 0 else end + 1
            continue
        if text.startswith("/*", index):
            depth, index = 1, index + 2
            while index < len(text) and depth:
                if text.startswith("/*", index):
                    depth, index = depth + 1, index + 2
                elif text.startswith("*/", index):
                    depth, index = depth - 1, index + 2
                else:
                    index += 1
            _need(depth == 0, "RUST_UNTERMINATED_COMMENT")
            continue
        boundary = index == 0 or not (text[index-1].isalnum() or text[index-1] == "_")
        raw = re.match(r"(br|r)(#{0,255})\"", text[index:]) if boundary else None
        if raw:
            close = '"' + raw[2]
            start = index + raw.end()
            end = text.find(close, start)
            _need(end >= 0, "RUST_UNTERMINATED_RAW_STRING")
            value = text[start:end].replace("\r\n", "\n")
            values.add(value)
            if raw[1] == "br":
                holds.add("BYTE_STRING_STATIC_FLOW_UNPROVED")
            index = end + len(close)
            continue
        if text[index] == "'":
            # A lifetime has no closing quote; a character literal does.
            char = re.match(r"'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|.)|[^'\\])'",
                            text[index:], re.DOTALL)
            if char:
                index += char.end()
                continue
        if text[index] == '"':
            value, end = _normal_string(text, index)
            values.add(value)
            if index and text[index-1] == "b" and (index < 2 or not text[index-2].isalnum()):
                holds.add("BYTE_STRING_STATIC_FLOW_UNPROVED")
            index = end
            continue
        if boundary and re.match(r"(?:concat|concat_bytes|include_str|include_bytes|stringify|env|option_env)\s*!",
                                 text[index:]):
            holds.add("MACRO_STATIC_STRING_FLOW_UNPROVED")
        index += 1
    return values, holds


@dataclass(frozen=True)
class LiteralTable:
    values: frozenset[str]
    source_pins: tuple[tuple[str, str], ...]
    unproved: tuple[str, ...]

    def maxima(self):
        supported = [len(_debug_ascii(value).encode("utf-8")) - 2
                     for value in self.values if value.isascii()]
        interior = max(supported, default=0)
        return dict(
            literal_count=len(self.values), ascii_literal_count=len(supported),
            ascii_debug_interior_bytes=interior,
            zero_argument_message_bytes=ZERO_ARGUMENT_MESSAGE_BYTES,
            invalid_input_message_bytes=61 + interior if supported else None,
            numeric_contract_message_bytes=68 + 2 * interior if supported else None,
            ascii_enclosure_message_bytes=max(70, 61 + interior, 68 + 2 * interior)
                if supported else 70,
            parameterized_source_domain_closed=False, unproved=list(self.unproved),
        )


def source_literal_table(sources, *, pins):
    """Build a finite table from caller-supplied, independently pinned Rust bytes.

    No filesystem discovery or imports occur. Even a large lexical enclosure
    cannot by itself prove all &'static str arguments originate in that roster.
    """
    _need(type(sources) is dict and type(pins) is dict and sources and set(sources) == set(pins),
          "SOURCE_ROSTER_OR_PINS_UNAVAILABLE")
    values, holds = set(), {"SOURCE_ROSTER_CLOSURE_UNPROVED", "STATIC_ARGUMENT_FLOW_UNPROVED"}
    for path, raw in sorted(sources.items()):
        _need(type(path) is str and path.endswith(".rs") and type(raw) is bytes,
              "RUST_SOURCE_BYTES_REQUIRED")
        _need(type(pins[path]) is str and _sha(raw) == pins[path], "SOURCE_PIN_MISMATCH")
        literals, extra = _rust_strings(raw.decode("utf-8-sig"))
        values.update(literals)
        holds.update(extra)
    if any(not value.isascii() for value in values):
        holds.add("RUST_NON_ASCII_DEBUG_UNPROVED")
    return LiteralTable(frozenset(values), tuple(sorted(pins.items())), tuple(sorted(holds)))


def parse_message(message, *, literals=None):
    """Parse only the static batch wrapper; reject prefixes and noncanonical IDs."""
    _need(type(message) is str and message.isascii(), "UNKNOWN_FINANCIAL_MESSAGE")
    reason, separator, marker = message.rpartition(SUFFIX)
    _need(separator == SUFFIX, "MISSING_BATCH_SUFFIX")
    if marker == "None":
        failed = None
    else:
        _need(marker.startswith("Some(") and marker.endswith(")"), "INVALID_BATCH_SUFFIX")
        digits = marker[5:-1]
        _need(_DECIMAL.fullmatch(digits) is not None, "NONCANONICAL_OPERATION_ID")
        failed = int(digits)
        _need(failed <= U64_MAX, "OPERATION_ID_OUTSIDE_U64")
    if reason in NO_ARGUMENT_CODES:
        _need(reason not in STATIC_EXCLUDED_CODES, "FAULT_INJECTION_OUTSIDE_FIXED_CONTROLS")
        variant, arguments = reason, ()
    else:
        match = _PARAMETERIZED.fullmatch(reason)
        _need(match is not None, "UNKNOWN_FINANCIAL_REASON_OR_ARITY")
        _need(type(literals) is LiteralTable, "SOURCE_LITERAL_TABLE_UNAVAILABLE")
        tokens = {_debug_ascii(value): value for value in literals.values if value.isascii()}
        variant = "InvalidInput" if match[1] is not None else "NumericContract"
        selected = (match[2],) if match[1] is not None else (match[4], match[5])
        _need(all(token in tokens for token in selected), "UNKNOWN_SOURCE_LITERAL")
        arguments = tuple(tokens[token] for token in selected)
    return dict(variant=variant, arguments=arguments, failed_operation=failed,
                message_bytes=len(message.encode("utf-8")), reachable_whitelist=False)


def exception_fields(error, *, literals=None, native=None):
    """Validate source-shaped markers and return the unique partial owner.

    Attachment failures, chains/notes, getters, adapters, IO and OOM are not
    financial domain members. Never infer precommit from missing attachments.
    """
    _need(type(error) is ValueError and len(error.args) == 1 and type(error.args[0]) is str,
          "UNKNOWN_EXCEPTION_TYPE_OR_ARGS")
    _need(error.__cause__ is None and error.__context__ is None
          and not error.__suppress_context__, "EXCEPTION_CHAIN_OUTSIDE_DOMAIN")
    attrs = vars(error)
    allowed = {"quantbt_financial_partial", "failed_operation", "uncertain_operation"}
    _need(set(attrs) <= allowed, "EXCEPTION_ATTRIBUTES_OUTSIDE_DOMAIN")
    parsed = parse_message(error.args[0], literals=literals)
    _need(not attrs or set(attrs) == allowed, "PARTIAL_ATTACHMENT_INCOMPLETE")
    partial = attrs.get("quantbt_financial_partial")
    if attrs:
        _need(partial is not None, "PARTIAL_OWNER_UNAVAILABLE")
        _need(native is None or native is partial, "CONFLICTING_PARTIAL_OWNER")
    else:
        _need(parsed["failed_operation"] is None, "FAILED_MARKER_ATTACHMENT_UNAVAILABLE")
        _need(native is None, "UNRELATED_NATIVE_OWNER")
    markers = {}
    for name in ("failed_operation", "uncertain_operation"):
        value = attrs.get(name)
        _need(value is None or type(value) is int and 0 <= value <= U64_MAX,
              "MARKER_OUTSIDE_U64")
        markers[name] = dict(present=name in attrs, value=value)
    _need(markers["failed_operation"]["value"] == parsed["failed_operation"],
          "MESSAGE_ATTRIBUTE_MARKER_MISMATCH")
    record = dict(module="builtins", type="ValueError", message=error.args[0],
                  args=list(error.args), attributes=markers,
                  partial_location="native" if partial is not None else "none",
                  classification="NATIVE_PARTIAL" if partial is not None else "NO_PARTIAL_EXPOSED")
    return record, partial


@dataclass(frozen=True)
class FrameBinding:
    path: str
    function: FunctionType


@dataclass(frozen=True)
class BoundFrame:
    code: CodeType
    source_lines: tuple[str, ...]
    rendered_bytes: int
    positions: tuple[tuple[int, int, int, int], ...]


@dataclass(frozen=True)
class TracebackPlan:
    frames: tuple[BoundFrame, ...] = ()
    source_pins: tuple[tuple[str, str], ...] = ()
    formatter_sha256: str | None = None
    python_version: str | None = None
    unproved: tuple[str, ...] = ()

    def bound(self, message_bytes):
        _need(type(message_bytes) is int and message_bytes >= 0, "MESSAGE_BOUND_UNAVAILABLE")
        if self.unproved or not self.frames:
            return dict(schema=TRACEBACK_SCHEMA, expected_functions=list(TRACEBACK_FUNCTIONS),
                        status="HOLD_TRACEBACK_BOUND", traceback_bytes=None,
                        unproved=list(self.unproved or ("WORKER_NOT_BOUND",)))
        fixed = len("Traceback (most recent call last):\n".encode("utf-8"))
        fixed += len("ValueError: \n".encode("utf-8"))
        return dict(schema=TRACEBACK_SCHEMA, expected_functions=list(TRACEBACK_FUNCTIONS),
                    status="FINITE_BOUND_FOR_BOUND_FRAME_DOMAIN",
                    traceback_bytes=fixed + sum(frame.rendered_bytes for frame in self.frames) + message_bytes,
                    frame_count=len(self.frames), unproved=[])


def _codes(code):
    yield code
    for value in code.co_consts:
        if isinstance(value, CodeType):
            yield from _codes(value)


def _ast_functions(tree, prefix=""):
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = prefix + node.name
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield name, node
            yield from _ast_functions(node, name + ".")


def _call_nodes(node):
    class Calls(ast.NodeVisitor):
        def __init__(self):
            self.calls = []

        def visit_Call(self, value):
            self.calls.append(value)
            self.generic_visit(value)

        def visit_FunctionDef(self, value):
            pass

        visit_AsyncFunctionDef = visit_FunctionDef
        visit_ClassDef = visit_FunctionDef

    visitor = Calls()
    for statement in node.body:
        visitor.visit(statement)
    return visitor.calls


def _call_name(call):
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def _same_code(actual, expected):
    """Compare semantic code and provenance, not marshal's intern-reference tags."""
    if type(actual) is not CodeType or type(expected) is not CodeType or actual != expected:
        return False
    fields = ("co_filename", "co_name", "co_qualname", "co_firstlineno", "co_linetable", "co_exceptiontable")
    if any(getattr(actual, name) != getattr(expected, name) for name in fields):
        return False
    return all(not isinstance(a, CodeType) or _same_code(a, b)
               for a, b in zip(actual.co_consts, expected.co_consts, strict=True))


def _formatter_binding(source):
    _need(sys.version_info[:2] == (3, 12), "CPYTHON_312_UNBOUND")
    _need(type(source) is bytes and _sha(source) == FORMATTER_SHA256,
          "CPYTHON_FORMATTER_PIN_UNBOUND")
    filename = traceback.StackSummary.format_frame_summary.__code__.co_filename
    compiled = {code.co_qualname: code for code in _codes(
        compile(source, filename, "exec", dont_inherit=True, optimize=sys.flags.optimize))}
    functions = [traceback.StackSummary.format_frame_summary, traceback.FrameSummary.__init__,
                 traceback.FrameSummary.line.fget]
    functions.extend(getattr(traceback, name) for name in (
        "_display_width", "_byte_offset_to_character_offset", "_extract_caret_anchors_from_line_segment"))
    for function in functions:
        expected = compiled.get(function.__qualname__)
        _need(expected is not None and _same_code(function.__code__, expected),
              "CPYTHON_FORMATTER_CODE_UNBOUND")


def _frame_summary(code, lines, position):
    lineno, end_lineno, colno, end_colno = position
    _need(type(lineno) is int and 1 <= lineno <= len(lines), "TRACEBACK_LINE_POSITION_UNPROVED")
    return traceback.FrameSummary(code.co_filename, lineno, code.co_name, lookup_line=False,
        locals=None, line=lines[lineno-1], end_lineno=end_lineno, colno=colno, end_colno=end_colno)


def bind_traceback(frames, *, sources, pins, formatter_source):
    """Bind live code before a call; enumerate its finite CPython cursor domain.

    Sources/pins are supplied by the existing source authority. No source module
    is executed: compile is used only to compare code objects. Only positions of
    the pinned AST calls along the six-frame catcher/native chain are in this
    domain: _run, invoke, simulate, backtest, run_native_financial_orders,
    run_financial_replay. The caught exception retains the outer _run frame.
    An adapter/preflight/other-position error is UNCERTIFIED, not a financial
    exception. Omitted backtest/catcher frames never silently disappear.
    """
    try:
        _formatter_binding(formatter_source)
        _need(type(frames) is tuple and frames and all(type(frame) is FrameBinding for frame in frames),
              "WORKER_NOT_BOUND")
        _need(type(sources) is dict and type(pins) is dict and set(sources) == set(pins),
              "TRACEBACK_SOURCE_ROSTER_UNBOUND")
        candidates, nodes = [], []
        for frame in frames:
            function = frame.function
            _need(type(function) is FunctionType and frame.path in sources, "LIVE_FUNCTION_UNBOUND")
            raw = sources[frame.path]
            _need(type(raw) is bytes and _sha(raw) == pins[frame.path], "TRACEBACK_SOURCE_PIN_MISMATCH")
            code = function.__code__
            compiled = {item.co_qualname: item for item in _codes(
                compile(raw, code.co_filename, "exec", dont_inherit=True, optimize=sys.flags.optimize))}
            expected = compiled.get(code.co_qualname)
            _need(expected is not None and _same_code(code, expected),
                  "LIVE_FUNCTION_SOURCE_UNBOUND")
            node = dict(_ast_functions(ast.parse(raw)))[code.co_qualname]
            _need(not isinstance(node, ast.AsyncFunctionDef), "ASYNC_FRAME_OUTSIDE_DOMAIN")
            lines = tuple(raw.decode("utf-8-sig").splitlines(keepends=True))
            candidates.append((code, lines))
            nodes.append(node)
        names = tuple(code.co_name for code, _ in candidates)
        _need(names == TRACEBACK_FUNCTIONS,
            "STATIC_FRAME_CHAIN_UNBOUND")
        bound = []
        for (code, lines), node, target in zip(candidates, nodes, (*names[1:], "run_financial_account_v1")):
            calls = [call for call in _call_nodes(node) if _call_name(call) == target]
            _need(calls, "TRACEBACK_CALL_EDGE_UNPROVED")
            call_positions = {(call.lineno, call.end_lineno, call.col_offset, call.end_col_offset)
                              for call in calls}
            positions = tuple(sorted(set(code.co_positions()) & call_positions))
            _need(positions and set(positions) == call_positions, "TRACEBACK_CALL_CURSOR_UNPROVED")
            rendered = [traceback.StackSummary().format_frame_summary(_frame_summary(code, lines, position))
                        for position in positions]
            cap = max(len(value.encode("utf-8")) for value in rendered)
            bound.append(BoundFrame(code, lines, cap, positions))
        invoke = nodes[names.index("invoke")]
        _need(len(invoke.body) == 1 and isinstance(invoke.body[0], ast.Return),
              "INVOKE_NOT_SINGLE_PUBLIC_CALL")
        call = invoke.body[0].value
        _need(isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
              and isinstance(call.func.value, ast.Name) and call.func.value.id == "endpoint"
              and call.func.attr == "simulate" and not call.args and len(call.keywords) == 1
              and call.keywords[0].arg == "financial_request"
              and isinstance(call.keywords[0].value, ast.Name) and call.keywords[0].value.id == "request",
              "INVOKE_NOT_SINGLE_PUBLIC_CALL")
        return TracebackPlan(tuple(bound), tuple(sorted(pins.items())), FORMATTER_SHA256, sys.version)
    except (Uncertified, AttributeError, KeyError, SyntaxError, UnicodeError, TypeError, ValueError) as error:
        reason = str(error) if type(error) is Uncertified else "TRACEBACK_BINDING_UNPROVED:" + type(error).__name__
        return TracebackPlan(unproved=(reason,))


def capture_exception(error, *, plan, literals=None, native=None):
    """Capture every retained frame; never strip caller frames or truncate text."""
    record, partial = exception_fields(error, literals=literals, native=native)
    _need(type(plan) is TracebackPlan and not plan.unproved and plan.frames,
          "TRACEBACK_BOUND_UNPROVED")
    _need(plan.python_version == sys.version, "PYTHON_RUNTIME_CHANGED")
    frames, cursor = [], error.__traceback__
    for frame in plan.frames:
        _need(cursor is not None and cursor.tb_frame.f_code is frame.code,
              "TRACEBACK_FRAME_CHAIN_MISMATCH")
        offset = cursor.tb_lasti
        _need(type(offset) is int and offset >= 0 and offset % 2 == 0,
              "TRACEBACK_CURSOR_UNPROVED")
        positions = tuple(frame.code.co_positions())
        _need(offset // 2 < len(positions), "TRACEBACK_CURSOR_UNPROVED")
        position = positions[offset // 2]
        _need(position in frame.positions, "TRACEBACK_OUTSIDE_NATIVE_CALL_POSITION")
        _need(cursor.tb_lineno == position[0], "TRACEBACK_LINE_POSITION_MISMATCH")
        summary = _frame_summary(frame.code, frame.source_lines, position)
        rendered = traceback.StackSummary().format_frame_summary(summary)
        _need(len(rendered.encode("utf-8")) <= frame.rendered_bytes, "TRACEBACK_FRAME_BOUND_EXCEEDED")
        frames.append(rendered)
        cursor = cursor.tb_next
    _need(cursor is None, "EXTRA_TRACEBACK_FRAME")
    record["traceback"] = ("Traceback (most recent call last):\n" + "".join(frames)
                           + "ValueError: " + record["message"] + "\n")
    limit = plan.bound(len(record["message"].encode("utf-8")))["traceback_bytes"]
    _need(len(record["traceback"].encode("utf-8")) <= limit, "TRACEBACK_BOUND_EXCEEDED")
    return record, partial


def certificate(*, literals=None, plan=None):
    """Report conditional finite maxima without inventing closed source terms."""
    literal_bounds = None if literals is None else literals.maxima()
    message_bytes = 70 if literal_bounds is None else literal_bounds["ascii_enclosure_message_bytes"]
    holds = ["SOURCE_ROSTER_CLOSURE_UNPROVED", "STATIC_ARGUMENT_FLOW_UNPROVED",
             "TOTAL_HEADER_ARCHIVE_AND_FINANCIAL_JSON_BOUNDS_EXTERNAL"]
    if literals is None:
        holds.append("SOURCE_LITERAL_TABLE_UNAVAILABLE")
    else:
        holds.extend(literals.unproved)
    trace = TracebackPlan().bound(message_bytes) if plan is None else plan.bound(message_bytes)
    holds.extend(trace["unproved"])
    return dict(schema=SCHEMA, status="HOLD_ERROR_DOMAIN", actual_source_certified=False,
                reachable_whitelist=False, literal_bounds=literal_bounds,
                message_bytes=message_bytes, traceback=trace, unproved=sorted(set(holds)),
                unexpected_error="UNCERTIFIED", fixed_request_getter_errors=[],
                native_execution="NOT_AUTHORIZED")
