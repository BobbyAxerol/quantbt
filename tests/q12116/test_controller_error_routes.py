"""Nine cold/source nodes. Authored evidence is not a native execution witness."""
from dataclasses import replace
import hashlib
import json

import pytest

from tests.metrics.source_guard import committed_blob
from tools.q121_runtime import controller_bound_errors as errors
from tools.q121_runtime import controller_error_routes as routes


@pytest.fixture(scope="module")
def domain():
    from tools.q121_runtime.controller_controls import pilot_roster
    return errors.source_error_domain("B01", pilot_roster()["B01"])


def helper_tokens(body):
    return {"sample.rs": routes.lex._tokens(
        "fn invalid<T>(reason: &'static str) { Err(Error::InvalidInput(reason)) } " + body)}


def test_current_seventeen_sites_close_fields_not_all_error_routes(domain):
    proof = routes.routes_certificate(domain)
    print("ROUTE_CERTIFICATE " + json.dumps(proof, sort_keys=True))
    assert proof["source_authenticated"] and proof["finite_field_arguments_closed"], proof
    assert proof["non_helper_bindings"][0]["role"] == "IMMUTABLE_LOCAL_BOOLEAN_NOT_ERROR_HELPER"
    assert proof["field_arguments_status"] == "CLOSED"
    assert proof["status"] == "HELD" and proof["site_count"] == 17
    assert tuple((row["path"], row["line"], row["symbol"]) for row in proof["sites"]) == routes.SAVED_SITES
    assert all(row["status"] == "CLOSED" for row in proof["sites"])
    helpers = [row for row in proof["sites"] if row["role"].startswith("FORWARD_")]
    assert len(helpers) == 8
    for row in helpers:
        evidence = row["argument_domain"]
        assert evidence["callers"] and not evidence["reachable_whitelist"]
        assert evidence["arguments"] == sorted({call[3] for call in evidence["callers"]})
        assert set(evidence["arguments"]) <= set(domain.invalid_input_literals)
    assert {row["name"] for row in proof["enum_alternatives"]} == (
        set(errors.LEAF_CODES) | {"InvalidInput", "NumericContract", "InjectedPrecommit"})
    assert proof["injected_precommit"]["status"] == "FINITE_ARGUMENT_FREE_CONSERVATIVE_INCLUDE"
    assert proof["injected_precommit"]["source_sites"]
    assert proof["message_domain_closed"] and not proof["all_native_errors_closed"]
    assert proof["additional_batch_candidate_reasons"] == ["InjectedPrecommit"]
    assert proof["batch_candidate_message_characters"] <= domain.bounds()["message_characters"]
    assert "InjectedPrecommit" not in domain.reasons and proof["existing_error_domain_unchanged"]
    assert not proof["complete_output_bound"] and not proof["native_execution_authorized"]
    assert proof["source_pins_sha256"] == hashlib.sha256(errors._json(domain.source_pins)).hexdigest()
    assert "source_pins" not in proof
    assert proof["invalid_input_literal_count"] == 672 and proof["numeric_pair_count"] == 29
    assert "HELD_GETTER_AND_ADAPTER_ERRORS_SEPARATE_ROUTE" in proof["holds"]


def test_helper_call_arguments_ignore_comments_and_unrelated_literals():
    tokens = helper_tokens('''
        // invalid("comment");
        const TEXT: &str = "unrelated";
        fn run() { invalid("actual caller"); }
    ''')
    proof = routes._literal_callers(tokens, "invalid")
    assert proof["arguments"] == ["actual caller"] and len(proof["callers"]) == 1
    for argument in ('r"raw"', '"escaped\\n"', 'concat!("a", "b")'):
        with pytest.raises(errors.Uncertified, match="NONLITERAL_HELPER_ARGUMENT"):
            routes._literal_callers(helper_tokens("fn run() { invalid(" + argument + "); }"), "invalid")


def test_same_literal_elsewhere_does_not_close_computed_forwarding():
    tokens = helper_tokens('''
        fn run(reason: &'static str) {
            Error::InvalidInput("already in the catalogue");
            invalid(reason);
        }
    ''')
    with pytest.raises(errors.Uncertified, match="NONLITERAL_HELPER_ARGUMENT"):
        routes._literal_callers(tokens, "invalid")


def test_helper_escape_and_alias_remain_held():
    for body in ('fn run() { let f = invalid; f("outside"); invalid("known"); }',
                 'use super::invalid as other; fn run() { invalid("known"); }'):
        with pytest.raises(errors.Uncertified, match="HELPER_REFERENCE|ALIASED_HELPER_IMPORT"):
            routes._literal_callers(helper_tokens(body), "invalid")


def test_source_pin_mutation_and_forged_domain_fail_closed(domain, tmp_path, monkeypatch):
    path = tmp_path / "source.rs"
    path.write_bytes(b"original")
    pinned = hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_bytes(b"mutation")
    with pytest.raises(errors.Uncertified, match="invalidation"):
        errors._read_pinned(path, pinned)
    monkeypatch.setattr(routes, "_authenticate", lambda value: (_ for _ in ()).throw(
        errors.Uncertified("HELD_SOURCE_PIN_MUTATION")))
    proof = routes.routes_certificate(domain)
    assert not proof["finite_field_arguments_closed"] and not proof["source_authenticated"]
    assert len(proof["sites"]) == 17 and all(row["status"] == "HELD" for row in proof["sites"])


def test_domain_census_or_request_mutation_cannot_borrow_source_closure(domain):
    for changed in (replace(domain, invalid_input_literals=()),
                    replace(domain, nonliteral_sites=domain.nonliteral_sites[:-1]),
                    replace(domain, numeric_pairs=()),
                    replace(domain, request_sha256="0" * 64),
                    replace(domain, wheel_sha256="0" * 64)):
        proof = routes.routes_certificate(changed)
        assert not proof["source_authenticated"] and not proof["finite_field_arguments_closed"]
        assert any("HELD_SOURCE_AUTHENTICATION_OR_STRUCTURE" in reason for reason in proof["holds"])


def test_enum_added_alternative_or_payload_is_not_silently_accepted():
    raw = (errors.ROOT / errors.TYPES).read_text()
    variants = routes._enum_variants(routes.lex._tokens(raw))
    assert "InjectedPrecommit" in variants
    for changed in (raw.replace("    Overflow,", "    NewAlternative,\n    Overflow,"),
                    raw.replace("    Overflow,", "    Overflow(u64),")):
        with pytest.raises(errors.Uncertified, match="ENUM_ALTERNATIVES_CHANGED|ENUM_PAYLOAD_CHANGED"):
            routes._enum_variants(routes.lex._tokens(changed))


def test_forwarding_body_mutation_is_held_even_with_known_literal(domain):
    sources, _ = routes._authenticate(domain)
    spec = next(spec for spec in routes.SITE_SPECS if spec[0] == routes.ORDERS + "observed/binding.rs")
    path = routes.ENGINE + spec[0]
    changed = dict(sources)
    changed[path] = changed[path].replace(
        b"Err(FinancialErrorV1::InvalidInput(message))",
        b"Err(FinancialErrorV1::InvalidInput(message)); unreachable!()")
    token_map = {name: routes.lex._tokens(raw.decode("utf-8-sig")) for name, raw in changed.items()}
    with pytest.raises(errors.Uncertified, match="FORWARDING_HELPER_BODY"):
        routes._site_record(spec, token_map)


def test_pattern_to_producer_mutation_cannot_claim_match_consumer():
    spec = routes.SITE_SPECS[0]
    path = routes.ENGINE + spec[0]
    raw = committed_blob(
        "954168845ba5fa5b0cbc922fc695e7376c223fcc", path,
        dict(routes.lex.SOURCE_PINS)[path],
    ).decode("utf-8")
    baseline = routes._site_record(spec, {path: routes.lex._tokens(raw)})
    assert baseline["role"] == "MATCH_BINDING" and baseline["status"] == "CLOSED"
    original = "FinancialErrorV1::InvalidInput(message) => Some(message)"
    assert raw.count(original) == 1
    changed = raw.replace(original, "FinancialErrorV1::InvalidInput(message) => panic!()")
    with pytest.raises(errors.Uncertified, match="MATCH_CONSUMER_STRUCTURE"):
        routes._site_record(spec, {path: routes.lex._tokens(changed)})
