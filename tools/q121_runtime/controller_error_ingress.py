"""Source-only non-batch error enclosure for the eleven fixed controllers.

This catalogue supports shapes, not outcomes or a claim that every native error
is bounded. In particular it never calls the public adapter on a failed call.
Rust Display forwarding, implicit PyO3 failures and allocations remain HELD.
"""
import ast
from dataclasses import asdict, dataclass, is_dataclass
import hashlib
import json
from pathlib import Path
from string import Formatter

from . import controller_output_inventory as inventory
from .packet_public import error_provenance_v2 as rust

NATIVE = "rust/native_event/src/"
ACCOUNT = "rust/crates/quantbt-engine/src/account/carry/orders/"
REPLAY = NATIVE + "financial_replay.rs"
OUTPUT = NATIVE + "financial_output.rs"
TRANSPORT = NATIVE + "financial_transport.rs"
RISK = NATIVE + "risk_request.rs"
ORDER = NATIVE + "order_request/"
ADAPTER = "src/quantbt/backends/financial_replay_adapter.py"
ORDER_ADAPTER = "src/quantbt/backends/financial_order_adapter.py"
OBS_ADAPTER = "src/quantbt/backends/financial_observations.py"
CORE = "src/quantbt/core/financial_replay.py"
LEXER = "tools/q121_runtime/packet_public/error_provenance_v2.py"
LEXER_SHA256 = "883f71dff533ab8a1a5f4fca1426e09dac43b41772cf7032d7d857de8191ba5d"
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
U64_MAX = (1 << 64) - 1
HOLDS = (
    "LOWERING_DISPLAY_MAP_ERR_CONVERSION_AND_VALIDATION_ARGUMENT_FLOW_HELD",
    "PYO3_GETATTR_EXTRACT_ITER_CAST_AND_PYTHON_BOUNDARY_CALLS_HELD",
    "PARAMETER_NAME_CALLER_CENSUS_IS_SUPPORTED_ENCLOSURE_NOT_REACHABILITY_CLOSURE",
    "OBSERVATION_ADAPTER_DYNAMIC_SHAPE_DTYPE_AND_OFFSET_ARGUMENT_FLOW_HELD",
    "ARRAY_DICT_LIST_COPY_OOM_PANIC_INTERRUPTION_AND_ATTACHMENT_FAILURE_UNCERTIFIED",
    "TRACEBACK_CHAIN_NOTES_AND_FULL_CAPTURE_COMPOSITION_OWNED_BY_PARENT",
)


class Uncertified(ValueError):
    """Source drift or unsupported shape, never financial PASS."""


def _need(value, reason):
    if not value:
        raise Uncertified(reason)


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _canon(tokens):
    return tuple(token.text for token in tokens)


def _contains(tokens, fragment):
    wanted = _canon(rust._tokens(fragment))
    actual = _canon(tokens)
    return any(actual[i:i + len(wanted)] == wanted
               for i in range(len(actual) - len(wanted) + 1))


def _functions(tokens):
    """Balanced token bodies, including lifetimes/generics, without regex bodies."""
    found = []
    for index, token in enumerate(tokens[:-1]):
        if token.text != "fn" or tokens[index + 1].kind != "ident":
            continue
        for opening in range(index + 2, len(tokens)):
            if tokens[opening].text == ";":
                break
            if tokens[opening].text == "{":
                _, end = rust._arguments(tokens, opening)
                found.append((tokens[index + 1].text, opening, end))
                break
    return found


def _body(tokens, name):
    bodies = [tokens[start + 1:end] for fn, start, end in _functions(tokens) if fn == name]
    _need(len(bodies) == 1, "expected one source function: " + name)
    return bodies[0]


def _calls(tokens, name):
    for index, token in enumerate(tokens):
        if token.text != name or (index and tokens[index - 1].text == "fn"):
            continue
        opening = rust._call_open(tokens, index)
        if opening is not None:
            args, end = rust._arguments(tokens, opening)
            yield index, args, end


def _read(root, path, expected):
    target = Path(root) / path
    _need(target.is_file() and not target.is_symlink(), "regular source required: " + path)
    raw = target.read_bytes()
    _need(hashlib.sha256(raw).hexdigest() == expected, "ingress source invalidation: " + path)
    return raw.decode("utf-8-sig")


def _enum(values, evidence):
    values = tuple(sorted(set(values)))
    _need(values and all(type(v) is str and v.isascii() for v in values), "finite ASCII enum")
    return dict(kind="enum", values=values, evidence=evidence,
                max_characters=max(map(len, values)))


def _integer(low, high, evidence):
    return dict(kind="integer", minimum=low, maximum=high, evidence=evidence,
                max_characters=max(len(str(low)), len(str(high))))


@dataclass(frozen=True)
class MessageSchema:
    route: str
    exception_type: str
    template: str
    fields: tuple
    source: str
    line: int
    function: str
    eligible: bool = True

    def bound(self):
        fields = dict(self.fields)
        size = 0
        for literal, name, spec, conversion in Formatter().parse(self.template):
            _need(not spec and not conversion, "unsupported formatting")
            size += len(literal)
            if name is not None:
                _need(name in fields, "unproved formatting field")
                size += fields[name]["max_characters"]
        # Every supported literal/enum/integer is printable ASCII. Quotes and
        # backslashes can double under ensure_ascii JSON; no Unicode shortcut.
        return dict(message_utf8_bytes=size, message_characters=size,
                    message_json_bytes=2 + 2 * size, args_json_bytes=4 + 2 * size,
                    module_json_bytes=len(_json("builtins")),
                    type_json_bytes=len(_json(self.exception_type)),
                    attributes={}, traceback_json_bytes=None,
                    complete_exception_json_bytes=None)

    def accepts(self, message):
        """Full literal/field grammar match; never trim/truncate arbitrary text."""
        fields = dict(self.fields)
        pieces = list(Formatter().parse(self.template))

        def walk(index, offset, seen):
            if index == len(pieces):
                return offset == len(message)
            literal, name, _, _ = pieces[index]
            if not message.startswith(literal, offset):
                return False
            offset += len(literal)
            if name is None:
                return walk(index + 1, offset, seen)
            field = fields[name]
            if name in seen:
                candidates = (seen[name],)
            elif field["kind"] == "enum":
                candidates = field["values"]
            else:
                candidates = (message[offset:offset + n]
                              for n in range(1, field["max_characters"] + 1))
            for value in candidates:
                if field["kind"] == "integer":
                    try:
                        number = int(value)
                    except ValueError:
                        continue
                    if str(number) != value or not field["minimum"] <= number <= field["maximum"]:
                        continue
                if message.startswith(value, offset) and walk(
                        index + 1, offset + len(value), {**seen, name: value}):
                    return True
            return False

        return type(message) is str and message.isascii() and walk(0, 0, {})


def _format(tokens, domains):
    literal = rust._literal(tokens)
    if literal is not None:
        # Escape literal braces for the common schema grammar.
        return literal.replace("{", "{{").replace("}", "}}"), ()
    if len(tokens) < 4 or _canon(tokens[:3]) != ("format", "!", "("):
        return None
    args, end = rust._arguments(tokens, 2)
    if end != len(tokens) - 1 or len(args) != 1:
        return None
    template = rust._literal(args[0])
    if template is None:
        return None
    try:
        parts = list(Formatter().parse(template))
    except ValueError:
        return None
    names = {name for _, name, _, _ in parts if name is not None}
    if any(spec or conversion or name not in domains
           for _, name, spec, conversion in parts if name is not None):
        return None
    return template, tuple((name, domains[name]) for name in sorted(names))


def _parameter_domains(sources, request):
    # Name terms are finite source-call literals, not arbitrary user strings.
    names = set()
    helpers = {"actual_int", "integer", "signed", "count", "unsigned", "bounded",
               "small", "text", "flag", "rows", "optional_count", "setting"}
    for path, tokens in sources.items():
        if not path.startswith(ORDER):
            continue
        for helper in helpers:
            for _, args, _ in _calls(tokens, helper):
                if len(args) > 1:
                    value = rust._literal(args[1])
                    if value is not None:
                        names.add(value)
    order = dict(name=_enum(names, "literal name arguments in order_request reader calls"),
                 minimum=_integer(I64_MIN, U64_MAX, "i64 count / u64 bounded reader parameters"),
                 maximum=_integer(0, U64_MAX, "u64 bound / x86_64 usize row capacity"),
                 low=_integer(I64_MIN, I64_MAX, "limits::setting low: i64"),
                 high=_integer(I64_MIN, I64_MAX, "limits::setting high: i64"))
    risk_names = []
    for _, args, _ in _calls(sources[RISK], "rows"):
        if len(args) > 1 and rust._literal(args[1]) is not None:
            risk_names.append(rust._literal(args[1]))
    # The seven handshake field names are actual tuple keys in VERSIONS.
    transport = sources[TRANSPORT]
    versions = []
    for index, token in enumerate(transport):
        if token.text != "VERSIONS" or not index or transport[index - 1].text != "const":
            continue
        equal = next(i for i in range(index + 1, len(transport)) if transport[i].text == "=")
        rows, _ = rust._arguments(transport, equal + 1)
        for row in rows:
            items, _ = rust._arguments(row, 0)
            value = rust._literal(items[0])
            if value is not None:
                versions.append(value)
    return order, dict(name=_enum(risk_names, "literal risk rows caller names")), dict(
        field=_enum(versions, "financial_transport::VERSIONS tuple keys"),
        cap=_enum(request["handshake"]["required_capabilities"], "authenticated exact request handshake"))


def rust_census(sources, request):
    """Finite explicit producers only; all unknown expressions carry HELD sites."""
    order, risk, transport = _parameter_domains(sources, request)
    schemas, held = [], []
    for path, tokens in sorted(sources.items()):
        if path.startswith(ORDER):
            helper, prefix, domains = "error", "order bundle: ", order
        elif path == TRANSPORT:
            helper, prefix, domains = "error", "financial envelope: ", transport
        elif path == RISK:
            helper, prefix, domains = "error", "", risk
        else:
            helper, prefix, domains = ("err" if path.endswith("product_request.rs") else "error"), "", {}
        functions = _functions(tokens)
        for index, token in enumerate(tokens):
            direct = token.text == "new_err" and index >= 2 and tokens[index - 2].text == "PyValueError"
            if not direct and token.text != helper:
                continue
            if index and tokens[index - 1].text == "fn":
                continue
            opening = rust._call_open(tokens, index)
            function = next((name for name, start, end in functions if start < index < end), "<module>")
            if opening is None:
                if index and tokens[index - 1].text == "(":
                    held.append((path, token.line, function, "DISPLAY_FORWARDING_REFERENCE"))
                continue
            # Generic wrapper internals are represented by their call sites.
            if direct and function == helper:
                continue
            args, _ = rust._arguments(tokens, opening)
            result = _format(args[0], domains) if len(args) == 1 else None
            if result is None:
                held.append((path, token.line, function, "UNPROVED_PRODUCER_ARGUMENT"))
                continue
            template, fields = result
            route = "native_getter" if path == OUTPUT else "lower_request"
            schemas.append(MessageSchema(route, "ValueError", ("" if direct else prefix) + template,
                fields, path, token.line, function, eligible=path != OUTPUT))
    return tuple(schemas), tuple(held)


def python_census(sources):
    """Read Python AST raises without importing production modules or NumPy."""
    schemas, held = [], []
    for path, text in sorted(sources.items()):
        tree = ast.parse(text, filename=path)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call):
                continue
            call = node.exc
            if not isinstance(call.func, ast.Name) or call.func.id not in {"ValueError", "RuntimeError", "TypeError"}:
                held.append((path, node.lineno, "PYTHON_RAISE_FORWARDING_HELD"))
                continue
            if len(call.args) != 1 or not isinstance(call.args[0], ast.Constant) or type(call.args[0].value) is not str:
                held.append((path, node.lineno, "DYNAMIC_PYTHON_RAISE_HELD"))
                continue
            message = call.args[0].value
            if not message.isascii():
                held.append((path, node.lineno, "NON_ASCII_LITERAL_HELD"))
                continue
            route = "public_early" if path in {CORE, ORDER_ADAPTER} else "normal_adapter"
            # Callback/plot/lookup functions are not called by static batch input.
            owner = next((fn.name for fn in ast.walk(tree)
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
                and fn.lineno <= node.lineno <= fn.end_lineno), "<module>")
            eligible = path != ORDER_ADAPTER or owner == "run_native_financial_orders"
            schemas.append(MessageSchema(route, call.func.id,
                message.replace("{", "{{").replace("}", "}}"), (), path, node.lineno, owner, eligible))
    return tuple(schemas), tuple(held)


def fixed_exclusions(request, sources):
    """Source guards and fixed facts establish the signed alias/final-risk exclusions."""
    r = request["financial"]
    bundle = r["order_bundle"]
    events = r["carry_bundle"]["events"]
    _need(r["risk_request"] is None and r["product_bundle"] is None, "fixed optional request roster")
    _need(not r["opening_reservations"] and not r["operations"], "no external financial reservations")
    _need(all(not bundle[name] for name in ("scheduled_commands", "opportunities", "decision_times",
              "recorded_reports", "definition_events", "fee_profiles")), "no external order authority")
    _need(all(bundle[name] is None for name in ("liquidity_bundle", "algorithm_bundle",
              "package_bundle", "business_response_plan")), "no optional order authority")
    kinds = {"redeem_request", "redeem_accept", "redeem_payment", "ta_bar_configure_v1",
             "ta_bar_open_v1", "ta_bar_range_v1"}
    _need(all(row["kind"] in kinds for row in events), "fixed carry action roster")
    configs = [row["payload"] for row in events if row["kind"] == "ta_bar_configure_v1"]
    _need(len(configs) == 1 and len(configs[0]) == 6, "one fixed controller config")
    policy, account, _, _, _, base = configs[0]
    _need(type(policy) is int and 0 <= policy < 1 << 63 and type(account) is int
          and 0 <= account < 1 << 32 and type(base) is int
          and 0 < base + bundle["profile"]["maximum_orders"] <= I64_MAX, "signed controller namespace")
    required = {
        OUTPUT: ('reservation_metadata_u64.extend([reservation.id, u64::from(reservation.account.0), reservation.parent_id, reservation.package_id])',
                 'self.reservation_metadata_u64.iter().any(|id| *id > i64::MAX as u64)'),
        ACCOUNT + "resources.rs": ('parent_id: new.place.task_id, package_id: 0',
                                   'FinancialOperationKindV1::Reserve(reservation)'),
        ACCOUNT + "fills.rs": ('parent_id: next.place.task_id, package_id: 0',),
        ACCOUNT + "metadata.rs": ('.filter(|id| *id < (1 << 62))',),
        ACCOUNT + "ta_bar_controller/execution.rs": ('task_id: state.config.policy_id',
                                                    'tif: OrderTimeInForceV1::Ioc'),
        RISK: ('if v.is_none() { return Ok(None); }',),
        REPLAY: ('let risk = risk_request.as_ref().map(|request|',),
    }
    for path, fragments in required.items():
        for fragment in fragments:
            _need(_contains(sources[path], fragment), "exclusion source shape changed: " + path)
    _need(_contains(_body(sources[ACCOUNT + "metadata.rs"], "order_operation"),
                    '.filter(|id| *id < (1 << 62))'), "reservation journal ID guard changed")
    _need(_contains(sources["rust/crates/quantbt-engine/src/orders/execution_v1/state.rs"],
                    'next_operation: 1 << 61'), "reservation ID origin changed")
    return dict(
        reservation_metadata=dict(status="EXCLUDED_FOR_FIXED_NORMAL_AND_COMMITTED_PREFIX",
            reservation_id=dict(minimum=1 << 61, maximum=(1 << 62) - 1,
                evidence="order_operation rejects IDs >=2^62 before journal commit"),
            account_id=dict(minimum=0, maximum=(1 << 32) - 1),
            parent_id=dict(values=sorted({0, policy}),
                evidence="controller task_id is policy_id; zero safely encloses empty fallback metadata"),
            package_id=dict(values=[0], evidence="standard order reservation constructors"),
            all_columns_below_2_pow_63=True, getter_allocation_certified=False),
        final_risk_wrapper=dict(status="EXCLUDED", risk_request=None,
            initial_order_risk_is_separate=True),
        bar_controller=dict(status="PYDICT_ONLY", explicit_value_error_producer=False,
            allocation_failures="UNCERTIFIED"))


@dataclass(frozen=True)
class IngressDomain:
    case_id: str
    request_sha256: str
    schemas: tuple
    held_sites: tuple
    exclusions: dict
    source_reference: dict

    @property
    def support_closed(self):
        return False

    def export(self):
        return dict(schema="quantbt.controller_error_ingress.v1", case_id=self.case_id,
            request_sha256=self.request_sha256, wheel_sha256=inventory.WHEEL_SHA256,
            status="SUPPORTED_FINITE_SHAPES_COMPLETE_INGRESS_HELD", support_closed=False,
            source_reference=self.source_reference,
            message_schemas=[dict(**asdict(item), bounds=item.bound()) for item in self.schemas],
            held_sites=list(self.held_sites), holds=list(HOLDS), exclusions=self.exclusions,
            routes=dict(public_early="before native call; no native result/partial",
                lower_request="native call before financial execution; no financial partial",
                batch_failure="DELEGATED_TO_PARENT_FINANCIAL_REPLAY_FAILURE_SINGLE_PARTIAL_ATTRIBUTE",
                native_getter="normal result capture or parent-owned partial capture only",
                normal_adapter="only after successful native return",
                failed_native_call=dict(adapt_native_financial_result=False,
                    full_report=False, public_financial_summary=False, emission="UNAVAILABLE_NO_EMISSION"),
                feedback_session="EXCLUDED_STATIC_INPUT_MODE_ORDERS",
                final_risk_wrapper="EXCLUDED_RISK_REQUEST_NONE"),
            complete_exception_bound=False, native_execution_authorized=False,
            native_provenance_proved=False, financial_status="NOT_EXECUTED")


def source_ingress_domain(case_id, envelope=None, *, root=inventory.ROOT):
    """Read/hash/parse only; optional exact mapping/dataclass never runs validation."""
    pins = inventory.verify_build_sources(root)
    manifest = json.loads((Path(root) / inventory.MANIFEST).read_bytes())
    _need(case_id in manifest["requests"] and len(manifest["requests"]) == 11, "exact eleven fixed controls")
    row = manifest["requests"][case_id]
    request = row["request"]
    _need(hashlib.sha256(_json(request)).hexdigest() == row["request_sha256"], "manifest request digest")
    if envelope is not None:
        candidate = asdict(envelope) if is_dataclass(envelope) and not isinstance(envelope, type) else envelope
        _need(type(candidate) is dict and _json(candidate) == _json(request), "exact registered request required")
    _read(root, LEXER, LEXER_SHA256)
    lower = {NATIVE + name for name in ("financial_transport.rs", "financial_request.rs",
             "carry_request.rs", "product_request.rs", "risk_request.rs", "financial_observations.rs")}
    lower.update(path for path in pins if path.startswith(ORDER) and path.endswith(".rs"))
    evidence = {OUTPUT, REPLAY, NATIVE + "bar_controller_output.rs", ACCOUNT + "resources.rs",
                ACCOUNT + "fills.rs", ACCOUNT + "metadata.rs", ACCOUNT + "ta_bar_controller/execution.rs"}
    evidence.add("rust/crates/quantbt-engine/src/orders/execution_v1/state.rs")
    python_paths = {ADAPTER, ORDER_ADAPTER, OBS_ADAPTER, CORE}
    _need(lower | evidence | python_paths <= pins.keys(), "required ingress source absent")
    raw = {path: _read(root, path, pins[path]) for path in lower | evidence | python_paths}
    tokenized = {path: rust._tokens(text) for path, text in raw.items() if path.endswith(".rs")}
    # Verify wrapper prefixes instead of treating any error() function as typed.
    for path, name, fragment in (
        (TRANSPORT, "error", 'PyValueError::new_err(format!("financial envelope: {message}"))'),
        (ORDER + "parse.rs", "error", 'PyValueError::new_err(format!("order bundle: {message}"))'),
        (NATIVE + "financial_request.rs", "error", 'PyValueError::new_err(message.to_string())'),
        (NATIVE + "carry_request.rs", "error", 'PyValueError::new_err(value.to_string())'),
        (RISK, "error", 'PyValueError::new_err(value.to_string())'),
        (NATIVE + "product_request.rs", "err", 'PyValueError::new_err(v.to_string())'),
    ):
        _need(_contains(_body(tokenized[path], name), fragment), "error wrapper changed: " + path)
    schemas, held = rust_census({path: tokenized[path] for path in lower | {OUTPUT}}, request)
    py_schemas, py_held = python_census({path: raw[path] for path in python_paths})
    _need(not any(token.text == "PyValueError" for token in tokenized[NATIVE + "bar_controller_output.rs"]),
          "controller dictionary acquired a ValueError producer")
    exclusions = fixed_exclusions(request, tokenized)
    # One digest binds the full verified inventory; exports do not duplicate it.
    reference = dict(verifier="controller_output_inventory.verify_build_sources",
        pin_count=len(pins), pins_sha256=hashlib.sha256(_json(pins)).hexdigest(),
        manifest=inventory.MANIFEST, manifest_sha256=inventory.MANIFEST_SHA256,
        lexer_sha256=LEXER_SHA256)
    return IngressDomain(case_id, row["request_sha256"], schemas + py_schemas,
                         held + py_held, exclusions, reference)


def exception_shape(error, domain, *, route):
    """Authored finite shape only. No formatting, getter access or batch partial."""
    _need(type(domain) is IngressDomain, "typed ingress domain required")
    _need(type(error) in (ValueError, TypeError, RuntimeError), "unsupported exact exception identity")
    _need(error.__cause__ is None and error.__context__ is None
          and not error.__suppress_context__, "exception chain held")
    _need(not vars(error), "ingress attributes/notes/partial attachment held")
    _need(type(error.args) is tuple and len(error.args) == 1 and type(error.args[0]) is str,
          "one string argument required")
    message = error.args[0]
    _need("; failed_operation=" not in message, "batch failure belongs to parent")
    matches = [item for item in domain.schemas if item.eligible and item.route == route
               and item.exception_type == type(error).__name__ and item.accepts(message)]
    _need(matches, "unsupported ingress shape or wrong route")
    return dict(exception_fields=dict(module="builtins", type=type(error).__name__,
        message=message, args=[message], attributes={}),
        route=route, financial_status="FAIL", native_provenance_proved=False,
        complete_capture_bound=False, support_closed=False,
        message_utf8_bytes=len(message.encode("utf-8")), message_json_bytes=len(_json(message)))


def ingress_certificate(domain):
    """Small parent interface accepting the existing batch ErrorDomain.

    The request fingerprint is only a lookup key. Sources/wheel/manifest are
    independently reauthenticated here, not trusted from a constructed domain.
    No batch parser is widened and no financial report is fabricated.
    """
    identity = getattr(domain, "request_sha256", None)
    wheel = getattr(domain, "wheel_sha256", inventory.WHEEL_SHA256)
    _need(wheel == inventory.WHEEL_SHA256, "ingress wheel identity changed")
    manifest = json.loads((inventory.ROOT / inventory.MANIFEST).read_bytes())
    cases = [case for case, row in manifest["requests"].items()
             if row["request_sha256"] == identity]
    _need(cases, "ingress requires an exact registered request identity")
    current = source_ingress_domain(cases[0])
    exact, parameterized = {}, {}
    for item in current.schemas:
        if not item.eligible:
            continue
        key = item.route + ":" + item.exception_type
        if item.fields:
            encoded = _json(dict(route=item.route, exception_type=item.exception_type,
                template=item.template, fields=dict(item.fields), bounds=item.bound())).decode("ascii")
            parameterized[encoded] = json.loads(encoded)
        else:
            exact.setdefault(key, set()).add(item.template.format())
    supported = [item for item in current.schemas if item.eligible
                 and item.exception_type == "ValueError"]
    upper = max((item.bound()["message_characters"] for item in supported), default=0)
    route_uppers = {}
    for item in current.schemas:
        if item.eligible:
            key = item.route + ":" + item.exception_type
            route_uppers[key] = max(route_uppers.get(key, 0), item.bound()["message_characters"])
    return dict(schema="quantbt.controller_error_ingress.certificate.v1",
        request_sha256=identity, wheel_sha256=inventory.WHEEL_SHA256,
        status="FINITE_SUPPORTED_INGRESS_COMPLETE_CLOSURE_HELD", support_closed=False,
        supported_domain_closed=True, all_reachable_ingress_closed=False,
        message_character_upper=upper, maxmessage=upper,
        message_character_upper_scope="SUPPORTED_VALUEERROR_SCHEMAS_ONLY_NOT_ALL_REACHABLE_ERRORS",
        route_message_character_uppers=route_uppers,
        all_ingress_message_character_upper=None,
        exact_valueerror_messages=sorted(exact.get("lower_request:ValueError", ())),
        exact_messages_by_route={key: sorted(values) for key, values in sorted(exact.items())},
        parameterized_messages=[parameterized[key] for key in sorted(parameterized)],
        exception_fields=dict(module="builtins", type="ValueError", args="ONE_EXACT_MESSAGE_STRING",
            attributes={}, partial_attachment="ABSENT", notes="ABSENT", chain="ABSENT",
            traceback="PARENT_PLANNED_STACK_ONLY"),
        source_reference=current.source_reference, exclusions=current.exclusions,
        held_sites=list(current.held_sites), holds=list(HOLDS),
        failed_native_call=dict(adapt_native_financial_result=False, full_report=False,
            public_financial_summary=False, emission="UNAVAILABLE_NO_EMISSION"),
        batch_failure="PARENT_SUFFIX_PARSER_SINGLE_PARTIAL_ATTRIBUTE_ONLY",
        native_execution_authorized=False, complete_error_envelope_closed=False)
