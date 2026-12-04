"""Nine source/cold nodes; no quantbt/native import or account execution."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from tools.q121_runtime import controller_error_ingress as ingress


@pytest.fixture(scope="module")
def domain():
    return ingress.source_ingress_domain("B01")


def _request():
    manifest = json.loads((ingress.inventory.ROOT / ingress.inventory.MANIFEST).read_bytes())
    return manifest["requests"]["B01"]["request"]


def test_exact_manifest_domain_and_compact_parent_interface(domain):
    certificate = ingress.ingress_certificate(SimpleNamespace(
        request_sha256=domain.request_sha256, wheel_sha256=ingress.inventory.WHEEL_SHA256))
    assert certificate["message_character_upper"] > 0
    assert certificate["message_character_upper"] == certificate["maxmessage"]
    assert certificate["exact_valueerror_messages"]
    assert not certificate["support_closed"]
    assert certificate["supported_domain_closed"]
    assert certificate["all_ingress_message_character_upper"] is None
    assert "source_pins" not in certificate and "source_pins" not in certificate["source_reference"]
    assert certificate["exception_fields"]["attributes"] == {}
    assert certificate["held_sites"] and certificate["holds"]


def test_every_fixed_request_signed_alias_and_final_risk_exclusions():
    manifest = json.loads((ingress.inventory.ROOT / ingress.inventory.MANIFEST).read_bytes())
    paths = {ingress.OUTPUT, ingress.RISK, ingress.REPLAY,
        ingress.ACCOUNT + "resources.rs", ingress.ACCOUNT + "fills.rs",
        ingress.ACCOUNT + "metadata.rs", ingress.ACCOUNT + "ta_bar_controller/execution.rs",
        "rust/crates/quantbt-engine/src/orders/execution_v1/state.rs"}
    sources = {path: ingress.rust._tokens((ingress.inventory.ROOT / path).read_text()) for path in paths}
    assert len(manifest["requests"]) == 11
    for row in manifest["requests"].values():
        result = ingress.fixed_exclusions(row["request"], sources)
        assert result["reservation_metadata"]["all_columns_below_2_pow_63"]
        assert result["reservation_metadata"]["reservation_id"]["maximum"] < 1 << 63
        assert result["reservation_metadata"]["parent_id"]["values"] == [0, 1]
        assert result["reservation_metadata"]["package_id"]["values"] == [0]
        assert result["final_risk_wrapper"]["status"] == "EXCLUDED"
        assert result["bar_controller"]["allocation_failures"] == "UNCERTIFIED"
    mutated = dict(sources)
    path = ingress.ACCOUNT + "metadata.rs"
    mutated[path] = ingress.rust._tokens((ingress.inventory.ROOT / path).read_text().replace(
        ".filter(|id| *id < (1 << 62))", ".filter(|id| *id < (1 << 64))"))
    with pytest.raises(ingress.Uncertified, match="source shape changed|ID guard changed"):
        ingress.fixed_exclusions(_request(), mutated)


def test_failed_call_emits_no_adaptation_or_financial_report(domain):
    routes = domain.export()["routes"]
    assert routes["failed_native_call"] == dict(adapt_native_financial_result=False,
        full_report=False, public_financial_summary=False, emission="UNAVAILABLE_NO_EMISSION")
    assert routes["normal_adapter"] == "only after successful native return"
    assert "DELEGATED_TO_PARENT" in routes["batch_failure"]


def test_structured_rust_census_ignores_comments_and_holds_unknown_terms():
    sources = {
        ingress.TRANSPORT: ingress.rust._tokens('const VERSIONS: [(&str,&str);1] = [("request_schema","v1")]; fn error(message: &str) { PyValueError::new_err(format!("financial envelope: {message}")); }'),
        ingress.RISK: ingress.rust._tokens('fn lower() { rows(value,"profiles",8); error("risk literal"); }'),
        ingress.ORDER + "parse.rs": ingress.rust._tokens('fn lower() { count(row,"lots",1); error(format!("{name} must be >= {minimum}")); error(format!("unproved {arbitrary}")); /* error("COMMENT_ONLY"); */ }'),
    }
    schemas, held = ingress.rust_census(sources, _request())
    assert any(item.template == "risk literal" for item in schemas)
    assert not any("COMMENT_ONLY" in item.template for item in schemas)
    assert any("{name}" in item.template for item in schemas)
    assert held and any(site[-1] == "UNPROVED_PRODUCER_ARGUMENT" for site in held)


def test_parameter_schema_has_typed_domain_and_canonical_complete_match():
    field = ingress._integer(ingress.I64_MIN, ingress.I64_MAX, "i64 source parameter")
    schema = ingress.MessageSchema("lower_request", "ValueError", "count {n}",
        (("n", field),), "synthetic.rs", 1, "lower")
    for number in (ingress.I64_MIN, 0, ingress.I64_MAX):
        message = "count " + str(number)
        assert schema.accepts(message)
        assert len(message) <= schema.bound()["message_characters"]
    for message in ("count 01", "count +1", "count 1\n", "count " + str(1 << 63)):
        assert not schema.accepts(message)


def test_ingress_shape_rejects_batch_wrong_route_attributes_and_chains(domain):
    literal = next(item for item in domain.schemas if item.eligible
        and item.route == "lower_request" and not item.fields)
    message = literal.template.format()
    report = ingress.exception_shape(ValueError(message), domain, route="lower_request")
    assert report["financial_status"] == "FAIL" and not report["native_provenance_proved"]
    error = ValueError(message)
    error.quantbt_financial_partial = object()
    chained = ValueError(message)
    chained.__cause__ = RuntimeError("outside")
    for candidate, route in ((error, "lower_request"), (chained, "lower_request"),
        (ValueError("Overflow; failed_operation=None"), "lower_request"),
        (ValueError(message), "batch_failure"), (ValueError(message + "suffix"), "lower_request")):
        with pytest.raises(ingress.Uncertified):
            ingress.exception_shape(candidate, domain, route=route)


def test_source_mutation_invalidates_before_any_census(monkeypatch):
    real = ingress.inventory.digest
    monkeypatch.setattr(ingress.inventory, "digest", lambda path:
        "0" * 64 if str(path).endswith("financial_request.rs") else real(path))
    with pytest.raises(ValueError, match="invalidation"):
        ingress.source_ingress_domain("B01")


def test_fixed_request_mutation_rejects_without_project_validation():
    request = deepcopy(_request())
    request["financial"]["risk_request"] = {}
    with pytest.raises(ingress.Uncertified, match="exact registered"):
        ingress.source_ingress_domain("B01", request)


def test_python_source_ast_keeps_dynamic_errors_held():
    schemas, held = ingress.python_census({ingress.ADAPTER:
        'def adapt():\n    # raise ValueError("comment")\n    raise RuntimeError("literal adapter")\n'
        'def dynamic(name):\n    raise ValueError(f"missing {name}")\n'})
    assert len(schemas) == 1 and schemas[0].template == "literal adapter"
    assert schemas[0].route == "normal_adapter"
    assert held == ((ingress.ADAPTER, 5, "DYNAMIC_PYTHON_RAISE_HELD"),)
