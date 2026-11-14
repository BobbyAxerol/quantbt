"""Source-only continuation of the saved controller error argument census.

This closes finite InvalidInput forwarding arguments, not Python ingress,
getters, tracebacks, partial layouts, or native execution. Same-named literals
elsewhere are never evidence for a forwarding helper's callers.
"""
import hashlib
import json
from pathlib import Path

from . import controller_bound_errors as errors

lex = errors.provenance
ENGINE = errors.ENGINE
ORDERS = "account/carry/orders/"
SAVED_CERTIFICATE = (
    ".maturin/q121-16-6/attempt-001/controller-output-bound-05/"
    "full-exact-certificates.json.gz"
)
SAVED_CERTIFICATE_SHA256 = "97aba81431826b2ede6c75c0adcd16f410512b08f24988bd102432a09e92a437"

# Exact saved sites. Roles below are checked against lexer structure, not lines
# alone. A changed source or additional census site invalidates this witness.
SITE_SPECS = (
    (ORDERS + "admission.rs", 110, "MATCH_BINDING", "message"),
    (ORDERS + "depth_fills.rs", 318, "MATCH_BINDING", "reason"),
    (ORDERS + "fills.rs", 149, "MATCH_BINDING", "reason"),
    (ORDERS + "liquidity.rs", 220, "MATCH_DISCARD", "_"),
    (ORDERS + "observed/binding.rs", 206, "FORWARD_HELPER", "message"),
    (ORDERS + "packages/atomic_helpers.rs", 15, "MATCH_BINDING", "reason"),
    (ORDERS + "packages/hedge.rs", 56, "MATCH_OR_LITERALS", None),
    (ORDERS + "packages/mod.rs", 45, "FORWARD_HELPER", "reason"),
    (ORDERS + "risk.rs", 296, "FORWARD_HELPER", "message"),
    (ORDERS + "risk/price.rs", 10, "MATCH_OR_LITERALS", None),
    (ORDERS + "ta_bar_controller/mod.rs", 17, "FORWARD_HELPER", "reason"),
    ("account/native_currency/types.rs", 15, "ENUM_DECLARATION", None),
    ("account/risk/validation.rs", 360, "FORWARD_HELPER", "message"),
    ("orders/algorithms_v1/validation.rs", 43, "FORWARD_CLOSURE", "text"),
    ("orders/execution_v1/effective_rules.rs", 319, "MATCH_BINDING", "reason"),
    ("orders/execution_v1/effective_rules.rs", 361, "FORWARD_HELPER", "reason"),
    ("orders/liquidity_v1/mod.rs", 32, "FORWARD_HELPER", "reason"),
)
SAVED_SITES = tuple((ENGINE + path, line, "InvalidInput")
                    for path, line, _, _ in SITE_SPECS)
MATCH_TAILS = {
    (ORDERS + "admission.rs", 110): "=> Some ( message )",
    (ORDERS + "depth_fills.rs", 318): "=> { self . terminate_order",
    (ORDERS + "fills.rs", 149): "=> { self . terminate_order",
    (ORDERS + "liquidity.rs", 220): ") => Vec :: new ( )",
    (ORDERS + "packages/atomic_helpers.rs", 15): "=> reason ,",
    ("orders/execution_v1/effective_rules.rs", 319):
        ") => Ok ( WorkingDefinitionActionV1 :: Cancel { reason } )",
}
HELPER_SCOPES = {
    ORDERS + "observed/binding.rs": (ORDERS + "observed/binding.rs",),
    ORDERS + "packages/mod.rs": (ORDERS + "packages/",),
    ORDERS + "risk.rs": (ORDERS + "risk.rs", ORDERS + "risk/"),
    ORDERS + "ta_bar_controller/mod.rs": (ORDERS + "ta_bar_controller/",),
    "account/risk/validation.rs": ("account/risk/",),
    "orders/execution_v1/effective_rules.rs": ("orders/execution_v1/effective_rules.rs",),
    "orders/liquidity_v1/mod.rs": ("orders/liquidity_v1/",),
}
LIMITATIONS = (
    "HELD_LOWERING_PYO3_AND_TRANSPORT_ERRORS_SEPARATE_ROUTE",
    "HELD_GETTER_AND_ADAPTER_ERRORS_SEPARATE_ROUTE",
    "HELD_ATTACHMENT_ALLOCATION_IO_OOM_PANIC_AND_UNKNOWN_EXCEPTIONS",
)


def _need(condition, reason):
    errors._need(condition, "HELD_" + reason)


def _texts(tokens):
    return tuple(token.text for token in tokens)


def _starts(tokens, source):
    expected = _texts(lex._tokens(source))
    return _texts(tokens[:len(expected)]) == expected


def _functions(tokens):
    """Find braced function intervals with the existing balanced-group parser."""
    result = []
    for index, token in enumerate(tokens):
        if token.text != "fn" or index + 1 >= len(tokens):
            continue
        opening = index + 2
        while opening < len(tokens) and tokens[opening].text not in ("(", "{", ";"):
            opening += 1
        if opening == len(tokens) or tokens[opening].text != "(":
            continue
        arguments, end = lex._arguments(tokens, opening)
        body = end + 1
        while body < len(tokens) and tokens[body].text not in ("{", ";"):
            body += 1
        if body < len(tokens) and tokens[body].text == "{":
            _, close = lex._arguments(tokens, body)
            result.append((tokens[index + 1].text, index, arguments, body, close))
    return tuple(result)


def _literal_callers(token_map, name, *, closure=False):
    """Every helper use must be a literal call, declaration, or unaliased use.

    A bare function value, alias, macro invocation, computed argument, raw or
    escaped string is HELD. Imports are recorded; they are not producer calls.
    Scope selection is a pinned lexical-privacy witness, not name resolution
    inferred merely from equal literal text.
    """
    calls, imports, declarations = [], [], []
    for path, tokens in sorted(token_map.items()):
        use_ranges = []
        for index, token in enumerate(tokens):
            if token.text == "use":
                end = index + 1
                while end < len(tokens) and tokens[end].text != ";":
                    end += 1
                _need(end < len(tokens), "UNTERMINATED_HELPER_IMPORT")
                use_ranges.append((index, end))
        for index, token in enumerate(tokens):
            if token.kind != "ident" or token.text != name:
                continue
            if index and tokens[index - 1].text == "fn":
                declarations.append((path, token.line))
                continue
            if closure and _starts(tokens[max(0, index - 1):],
                    "let bad = |text| Error::InvalidInput(text);"):
                declarations.append((path, token.line))
                continue
            opening = lex._call_open(tokens, index)
            if opening is not None:
                args, _ = lex._arguments(tokens, opening)
                value = lex._literal(args[0]) if len(args) == 1 else None
                _need(value is not None and all(32 <= ord(c) <= 126 for c in value),
                      "NONLITERAL_HELPER_ARGUMENT")
                calls.append((path, token.line, name, value))
                continue
            uses = [(start, end) for start, end in use_ranges if start < index < end]
            _need(len(uses) == 1, "ESCAPED_OR_UNKNOWN_HELPER_REFERENCE")
            start, end = uses[0]
            statement = tokens[start:end + 1]
            _need(not any(item.text == "as" for item in statement), "ALIASED_HELPER_IMPORT")
            imports.append((path, token.line, lex._canon(statement)))
    _need(len(declarations) == 1 and calls, "HELPER_DECLARATION_OR_CALLER_SCOPE")
    return dict(callers=calls, imports=imports, declaration=declarations[0],
                arguments=sorted({call[3] for call in calls}),
                caller_scope_basis="PINNED_LEXICAL_PRIVACY_AND_RECORDED_USE_SITES",
                reachable_whitelist=False)


def _helper_domain(path, index, parameter, token_map, *, closure=False):
    tokens = token_map[path]
    functions = [row for row in _functions(tokens) if row[3] < index < row[4]]
    _need(len(functions) == 1, "FORWARDING_FUNCTION_SCOPE")
    name, _, args, body, end = functions[0]
    if closure:
        _need(name == "validate" and _starts(tokens[body + 1:],
              "let bad = |text| Error::InvalidInput(text);"), "FORWARDING_CLOSURE_BODY")
        scoped = {path: tokens[body + 1:end]}
        return _literal_callers(scoped, "bad", closure=True)
    _need(name == "invalid" and len(args) == 1
          and _texts(args[0]) == _texts(lex._tokens(parameter + ": &'static str"))
          and _texts(tokens[body + 1:end]) == _texts(lex._tokens(
              "Err(FinancialErrorV1::InvalidInput(" + parameter + "))")),
          "FORWARDING_HELPER_BODY")
    relative = path[len(ENGINE):]
    _need(relative in HELPER_SCOPES, "UNKNOWN_HELPER_SCOPE")
    prefixes = tuple(ENGINE + item for item in HELPER_SCOPES[relative])
    scoped = {name: values for name, values in token_map.items()
              if name == path or any(name == prefix or prefix.endswith("/")
                                     and name.startswith(prefix) for prefix in prefixes)}
    return _literal_callers(scoped, "invalid")


def _site_record(spec, token_map):
    relative, line, role, parameter = spec
    path = ENGINE + relative
    tokens = token_map[path]
    indices = [index for index, token in enumerate(tokens)
               if token.kind == "ident" and token.text == "InvalidInput" and token.line == line]
    _need(len(indices) == 1, "SAVED_SITE_IDENTITY")
    index = indices[0]
    opening = lex._call_open(tokens, index)
    _need(opening is not None, "SAVED_SITE_ARGUMENTS")
    args, close = lex._arguments(tokens, opening)
    _need(len(args) == 1, "SAVED_SITE_ARITY")
    result = dict(path=path, line=line, symbol="InvalidInput", role=role,
                  argument_expression=lex._canon(args[0]), status="CLOSED")
    if role in ("FORWARD_HELPER", "FORWARD_CLOSURE"):
        _need(_texts(args[0]) == (parameter,), "FORWARDED_PARAMETER_CHANGED")
        result["argument_domain"] = _helper_domain(path, index, parameter, token_map,
                                                  closure=role == "FORWARD_CLOSURE")
        result["reason"] = "UNCHANGED_PARAMETER_ALL_CALLERS_HAVE_LITERAL_ARGUMENTS"
    elif role in ("MATCH_BINDING", "MATCH_DISCARD"):
        _need(_texts(args[0]) == (parameter,) and _starts(tokens[close + 1:],
              MATCH_TAILS[(relative, line)]), "MATCH_CONSUMER_STRUCTURE")
        _need(any(token.text == "match" for token in tokens[:index]), "MATCH_CONTEXT")
        result["reason"] = "PATTERN_CONSUMES_EXISTING_ERROR_NOT_A_CONSTRUCTOR"
        result["argument_domain"] = None
    elif role == "MATCH_OR_LITERALS":
        parts = args[0]
        values = [lex._literal((item,)) for item in parts[::2]]
        _need(len(parts) % 2 == 1 and all(value is not None for value in values)
              and all(item.text == "|" for item in parts[1::2]), "OR_PATTERN_ARGUMENTS")
        if relative.endswith("hedge.rs"):
            _need(_texts(tokens[index - 4:index]) == ("Err", "(", "FinancialErrorV1", "::")
                  and _starts(tokens[close + 1:],
                    ") | Err(FinancialErrorV1::Overflow) => return Ok(None)"), "HEDGE_PATTERN_CONTEXT")
        else:
            _need(_texts(tokens[index - 4:index]) == ("error", ",", "FinancialErrorV1", "::")
                  and _starts(tokens[close + 1:], ") }"), "MATCHES_PATTERN_CONTEXT")
        result.update(reason="OR_PATTERN_CONSUMES_EXISTING_ERROR_NOT_A_CONSTRUCTOR",
                      matched_literals=values, argument_domain=None)
    else:
        _need(role == "ENUM_DECLARATION" and _texts(args[0]) ==
              _texts(lex._tokens("&'static str")) and _starts(tokens[index - 3:],
              "enum FinancialErrorV1 { InvalidInput"), "ENUM_DECLARATION_STRUCTURE")
        result.update(reason="TYPE_DECLARATION_NOT_A_PRODUCER", argument_domain=None)
    return result


def _enum_variants(tokens):
    sites = [index for index in range(len(tokens) - 2)
             if _texts(tokens[index:index + 3]) == ("enum", "FinancialErrorV1", "{")]
    _need(len(sites) == 1, "FINANCIAL_ERROR_ENUM_IDENTITY")
    variants, _ = lex._arguments(tokens, sites[0] + 2)
    result = {}
    for variant in variants:
        _need(variant and variant[0].kind == "ident", "FINANCIAL_ERROR_ENUM_VARIANT")
        name = variant[0].text
        _need(name not in result, "DUPLICATE_ENUM_VARIANT")
        result[name] = lex._canon(variant[1:])
    expected = set(errors.LEAF_CODES) | {"InvalidInput", "NumericContract", "InjectedPrecommit"}
    _need(set(result) == expected, "FINANCIAL_ERROR_ENUM_ALTERNATIVES_CHANGED")
    _need(result["InvalidInput"] == lex._canon(lex._tokens("(&'static str)"))
          and result["NumericContract"] == lex._canon(lex._tokens("(&'static str, &'static str)"))
          and all(not payload for name, payload in result.items()
                  if name not in ("InvalidInput", "NumericContract")), "ENUM_PAYLOAD_CHANGED")
    return result


def _audit_sources(sources):
    """Pure structural witness, also usable for authored source mutations."""
    token_map = {path: lex._tokens(raw.decode("utf-8-sig")) for path, raw in sources.items()}
    lex._generation_gate(token_map)
    non_helper = _helper_scope_audit(token_map)
    _, _, unproved = errors._literal_census(sources)
    _need(unproved == SAVED_SITES, "SEVENTEEN_SITE_ROSTER_CHANGED")
    rows = []
    for spec in SITE_SPECS:
        try:
            rows.append(_site_record(spec, token_map))
        except (errors.Uncertified, lex.Unknown, KeyError, ValueError) as error:
            path, line, role, _ = spec
            rows.append(dict(path=ENGINE + path, line=line, symbol="InvalidInput",
                             role=role, status="HELD", reason=str(error), argument_domain=None))
    variants = _enum_variants(token_map[errors.TYPES])
    fault_sites = []
    for path, tokens in sorted(token_map.items()):
        intervals = lex._test_modules(tokens)
        for index, token in enumerate(tokens):
            if token.kind == "ident" and token.text == "InjectedPrecommit" and not lex._in_test(index, intervals):
                following = tokens[index + 1].text if index + 1 < len(tokens) else None
                role = ("ENUM_DECLARATION" if path == errors.TYPES else
                        "MATCH_CONSUMER" if following == "=>" else "ARGUMENT_FREE_PRODUCER")
                fault_sites.append(dict(path=path, line=token.line, role=role))
    return rows, variants, fault_sites, non_helper


def _authenticate(domain):
    _need(type(domain) is errors.ErrorDomain, "TYPED_ERROR_DOMAIN_REQUIRED")
    build = errors.inventory.verify_build_sources(errors.ROOT)
    pins = dict(domain.source_pins)
    _need(len(pins) == len(domain.source_pins), "DUPLICATE_SOURCE_PINS")
    _need(domain.wheel_sha256 == errors.inventory.WHEEL_SHA256
          and all(pins.get(path) == digest for path, digest in build.items())
          and all(pins.get(path) == digest for path, digest in errors.SUPPORT_PINS.items()),
          "SOURCE_OR_WHEEL_BINDING_CHANGED")
    manifest = json.loads((errors.ROOT / errors.inventory.MANIFEST).read_bytes())
    matches = [(case, row) for case, row in manifest["requests"].items()
               if row["request_sha256"] == domain.request_sha256]
    _need(len(matches) == 1, "EXACT_REQUEST_IDENTITY")
    raw = {path: errors._read_pinned(errors.ROOT / path, digest)
           for path, digest in pins.items()}
    sources = {path: value for path, value in raw.items()
               if path.endswith(".rs") and path.startswith((errors.ENGINE, errors.DOMAIN))
               and not any("test" in part for part in Path(path).parts)}
    census = errors._literal_census(sources)
    _need(census == (domain.invalid_input_literals, domain.literal_sites, domain.nonliteral_sites),
          "DOMAIN_CENSUS_CHANGED")
    _need(domain.numeric_pairs == lex.NUMERIC_CONTRACT_PAIRS
          and pins.get(errors.QUANTITY) == lex.QUANTITY_CONTRACT_SHA256,
          "NUMERIC_ARGUMENT_WITNESS_CHANGED")
    lex._numeric_census(lex._tokens(sources[errors.QUANTITY].decode("utf-8-sig")))
    return sources, matches[0][0]


def routes_certificate(domain):
    """Return compact source evidence; never authorize or execute an account.

    finite_field_arguments_closed concerns the InvalidInput/NumericContract
    payload fields ONLY. The finite batch candidate enclosure additionally
    includes the fixed InjectedPrecommit string, without asserting that it is
    reachable. Neither flag closes lowering/getters or the whole error wire.
    """
    certificate = dict(schema="quantbt.controller_output.error_routes.v1", status="HELD",
        finite_field_arguments_closed=False, message_domain_closed=False,
        field_arguments_status="HELD_SOURCE_AUTHENTICATION_OR_STRUCTURE", site_count=17,
        all_native_errors_closed=False, complete_output_bound=False,
        native_execution_authorized=False, source_authenticated=False,
        predecessor_certificate_ref=SAVED_CERTIFICATE,
        predecessor_certificate_sha256=SAVED_CERTIFICATE_SHA256,
        sites=[], holds=list(LIMITATIONS),
        field_argument_scope="ENGINE_DOMAIN_INVALID_INPUT_AND_NUMERIC_CONTRACT_ONLY",
        unknown_error_policy="UNCERTIFIED_RETAIN_NO_TRUNCATION_NO_RETRY_NO_PASS")
    try:
        sources, case = _authenticate(domain)
        rows, variants, fault_sites, non_helper = _audit_sources(sources)
        closed = all(row["status"] == "CLOSED" for row in rows)
        candidate_reasons = tuple(sorted((*domain.reasons, "InjectedPrecommit")))
        candidate_maximum = max(len(reason + errors.SUFFIX + "Some(" + str(errors.U64_MAX) + ")")
                                for reason in candidate_reasons)
        _need(candidate_maximum <= domain.bounds()["message_characters"],
              "ADDITIONAL_ENUM_CANDIDATE_EXCEEDS_EXISTING_MESSAGE_BOUND")
        reference = hashlib.sha256(errors._json(domain.source_pins)).hexdigest()
        certificate.update(source_authenticated=True, case_id=case,
            request_sha256=domain.request_sha256, wheel_sha256=domain.wheel_sha256,
            source_pins_ref="ErrorDomain.source_pins", source_pins_sha256=reference,
            source_pin_count=len(domain.source_pins), sites=rows,
            non_helper_bindings=[non_helper],
            site_count=len(rows), finite_field_arguments_closed=closed,
            message_domain_closed=closed,
            message_domain_scope="FINITE_BATCH_FINANCIAL_ERROR_ENUM_CANDIDATES_NOT_INGRESS_GETTERS",
            batch_candidate_reasons_ref="ErrorDomain.reasons UNION additional_batch_candidate_reasons",
            additional_batch_candidate_reasons=["InjectedPrecommit"],
            batch_candidate_reason_count=len(candidate_reasons),
            batch_candidate_reasons_sha256=hashlib.sha256(errors._json(candidate_reasons)).hexdigest(),
            batch_candidate_message_characters=candidate_maximum,
            existing_message_parser_accepts_additional_candidates=False,
            candidate_consumer_obligation="USE_NEW_BATCH_CANDIDATE_UNION_NOT_OLD_PARSE_MESSAGE_FOR_INJECTED_PRECOMMIT",
            existing_error_domain_reasons_complete=False,
            existing_error_domain_unchanged=True,
            field_arguments_status="CLOSED" if closed else "HELD_FORWARDING_CALLER_PROOF",
            invalid_input_literals_ref="ErrorDomain.invalid_input_literals",
            invalid_input_literal_count=len(domain.invalid_input_literals),
            invalid_input_literals_sha256=hashlib.sha256(errors._json(domain.invalid_input_literals)).hexdigest(),
            numeric_pairs_ref="ErrorDomain.numeric_pairs", numeric_pair_count=len(domain.numeric_pairs),
            enum_alternatives=[dict(name=name, payload=payload,
                status="FINITE_ARGUMENT_FREE_CONSERVATIVE_INCLUDE" if name == "InjectedPrecommit"
                       else ("FINITE_ARGUMENT_DOMAIN" if closed else "HELD_FIELD_ARGUMENTS")
                            if name in ("InvalidInput", "NumericContract")
                       else "ARGUMENT_FREE_SUPPORTED",
                supported_by_existing_domain=name != "InjectedPrecommit")
                for name, payload in variants.items()],
            enum_alternative_count=len(variants), finite_enum_candidate_profile_closed=closed,
            injected_precommit=dict(status="FINITE_ARGUMENT_FREE_CONSERVATIVE_INCLUDE",
                source_sites=fault_sites,
                reason="FIXED_ARGUMENT_FREE_ENUM_STRING_INCLUDED_WITHOUT_REACHABILITY_ASSUMPTION",
                reachability="NOT_REQUIRED_FOR_CONSERVATIVE_FINITE_ENCLOSURE",
                financial_status="FAIL", include_in_existing_message_domain=False,
                additional_batch_candidate_reason="InjectedPrecommit"),
            route_limits=dict(
                admitted_message_route="financial_replay.run_financial_account_v1 batch failure.to_string()",
                lowering="lower_request uses PyResult and ? before batch failure formatter; separate proof required",
                getters="PyResult getters and generic codec attribute access are not FinancialError batch formatting",
                post_replay_risk="distinct risk assessment prefix, not the batch suffix domain",
                sessions="financial order session prefix is a distinct route",
                attachments="Py::new and ignored setattr failures are not proved by this certificate",
                partial_layout="PARENT_COMPOSITION_REQUIRED_NOT_DERIVED_HERE"))
        certificate["holds"].extend(row["reason"] for row in rows if row["status"] == "HELD")
    except (errors.Uncertified, lex.Unknown, OSError, ValueError, KeyError, TypeError) as error:
        certificate["holds"].append("HELD_SOURCE_AUTHENTICATION_OR_STRUCTURE: " + str(error))
        certificate["sites"] = [dict(path=path, line=line, symbol=symbol, status="HELD",
            reason="HELD_SOURCE_AUTHENTICATION_OR_STRUCTURE", argument_domain=None)
            for path, line, symbol in SAVED_SITES]
    return certificate


def _price_policy_boolean(token_map):
    """Prove only the two local uses in the pinned numeric price validator."""
    path = errors.QUANTITY
    _need(path in token_map, "LOCAL_BOOLEAN_SOURCE_PATH")
    tokens = token_map[path]
    starts = [i for i in range(len(tokens) - 2)
              if _texts(tokens[i:i + 3]) == ("impl", "PricePolicyV1", "{")]
    _need(len(starts) == 1, "LOCAL_BOOLEAN_IMPL_IDENTITY")
    opening = starts[0] + 2
    _, closing = lex._arguments(tokens, opening)
    functions = [row for row in _functions(tokens)
                 if row[0] == "validate" and opening < row[1] < row[4] < closing]
    _need(len(functions) == 1, "LOCAL_BOOLEAN_FUNCTION_IDENTITY")
    _, start, _, body, end = functions[0]
    expected_signature = lex._tokens(
        "fn validate(self, value: ExactDecimalV1) -> NumericResult<ExactDecimalV1>")
    _need(start > 0 and tokens[start - 1].text == "pub"
          and _texts(tokens[start:body]) == _texts(expected_signature),
          "LOCAL_BOOLEAN_SIGNATURE")
    expected_body = lex._tokens('''
        let invalid = match self.domain {
            PriceDomain::Positive => value.coefficient <= 0,
            PriceDomain::Nonnegative => value.coefficient < 0,
            PriceDomain::Signed => false,
            PriceDomain::Bounded => self.bounds.is_none_or(|(lower, upper)| {
                value.compare(lower).is_lt() || value.compare(upper).is_gt()
            }),
        };
        if invalid { return Err(error("PRICE_DOMAIN", "price")); }
        Ok(value)
    ''')
    _need(_texts(tokens[body + 1:end]) == _texts(expected_body), "LOCAL_BOOLEAN_BODY")
    uses = [i for i in range(body + 1, end)
            if tokens[i].kind == "ident" and tokens[i].text == "invalid"]
    _need(len(uses) == 2 and tokens[uses[0] - 1].text == "let"
          and tokens[uses[1] - 1].text == "if", "LOCAL_BOOLEAN_EXACT_USES")
    return {(path, i) for i in uses}, dict(path=path, symbol="invalid",
        enclosing_function="PricePolicyV1::validate", declaration_line=tokens[uses[0]].line,
        condition_use_line=tokens[uses[1]].line, role="IMMUTABLE_LOCAL_BOOLEAN_NOT_ERROR_HELPER",
        source_pin_required=lex.QUANTITY_CONTRACT_SHA256,
        scope_basis="EXACT_IMPL_SIGNATURE_BODY_AND_TWO_TOKEN_USES",
        numeric_error_pair_preserved=["PRICE_DOMAIN", "price"])


def _helper_scope_audit(token_map):
    allowed, evidence = _price_policy_boolean(token_map)
    scopes = tuple(ENGINE + scope for values in HELPER_SCOPES.values() for scope in values)
    for path, tokens in token_map.items():
        intervals = lex._test_modules(tokens)
        for index, token in enumerate(tokens):
            if (token.kind != "ident" or token.text not in ("invalid", "bad")
                    or lex._in_test(index, intervals) or (path, index) in allowed):
                continue
            covered = (path == ENGINE + "orders/algorithms_v1/validation.rs" if token.text == "bad"
                       else any(path == scope or scope.endswith("/") and path.startswith(scope)
                                for scope in scopes))
            context = lex._canon(tokens[max(0, index - 2):index + 3])
            _need(covered, "HELPER_REFERENCE_OUTSIDE_AUDITED_PRIVACY_SCOPE: "
                  f"path={path} line={token.line} symbol={token.text} context={context}")
    return evidence
