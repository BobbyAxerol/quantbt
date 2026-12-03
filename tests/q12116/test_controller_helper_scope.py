"""Exact local-binding witness; unknown helper references remain held."""
import pytest

from tests.metrics.source_guard import committed_blob
from tools.q121_runtime import controller_error_routes as routes


def tokens(raw=None):
    path = routes.errors.QUANTITY
    if raw is None:
        raw = (routes.errors.ROOT / path).read_text()
    return {path: routes.lex._tokens(raw)}


def test_local_boolean_witness_keeps_numeric_error_pair():
    raw = committed_blob(
        "6ba85c634b60780f665fd66320468c5d9b471707", routes.errors.QUANTITY,
        routes.lex.QUANTITY_CONTRACT_SHA256,
    ).decode("utf-8")
    token_map = tokens(raw)
    allowed, proof = routes._price_policy_boolean(token_map)
    assert len(allowed) == 2
    assert {token_map[path][index].line for path, index in allowed} == {649, 657}
    assert proof["declaration_line"] == 649 and proof["condition_use_line"] == 657
    assert proof["numeric_error_pair_preserved"] == ["PRICE_DOMAIN", "price"]
    assert proof["source_pin_required"] == routes.lex.QUANTITY_CONTRACT_SHA256
    assert routes._helper_scope_audit(token_map) == proof


@pytest.mark.parametrize("body", [
    'fn invalid() {}',
    'fn run() { invalid("unproved"); }',
    'fn run() { other::invalid("unproved"); }',
    'fn run() { let alias = invalid; alias("unproved"); }',
])
def test_unregistered_helper_references_remain_held_with_context(body):
    token_map = tokens()
    path = routes.errors.QUANTITY
    token_map[path] = routes.lex._tokens((routes.errors.ROOT / path).read_text() + "\n" + body)
    with pytest.raises(routes.errors.Uncertified, match="HELPER_REFERENCE_OUTSIDE_AUDITED_PRIVACY_SCOPE") as caught:
        routes._helper_scope_audit(token_map)
    reason = str(caught.value)
    assert "path=" + path in reason and "line=" in reason and "symbol=invalid" in reason
    assert "context=" in reason


@pytest.mark.parametrize("old,new", [
    ("impl PricePolicyV1 {", "impl DifferentPolicy {"),
    ("pub fn validate(self, value: ExactDecimalV1)", "pub fn validate(self, value: DifferentValue)"),
    ("let invalid = match self.domain", "let invalid = other::invalid; let flag = match self.domain"),
    ("if invalid {", "let alias = invalid; if invalid {"),
    ("if invalid {", "let invalid = false; if invalid {"),
])
def test_body_signature_shadow_or_extra_use_invalidates_witness(old, new):
    path = routes.errors.QUANTITY
    raw = (routes.errors.ROOT / path).read_text()
    assert old in raw
    with pytest.raises(routes.errors.Uncertified, match="LOCAL_BOOLEAN_"):
        routes._price_policy_boolean(tokens(raw.replace(old, new, 1)))


def test_comments_and_strings_are_not_identifier_exemptions():
    path = routes.errors.QUANTITY
    raw = (routes.errors.ROOT / path).read_text()
    raw += '\n// invalid("not a use");\nconst LABEL: &str = "bad invalid";\n'
    _, proof = routes._price_policy_boolean(tokens(raw))
    assert routes._helper_scope_audit(tokens(raw)) == proof


def test_witness_cannot_be_borrowed_by_another_path():
    token_map = tokens()
    forged = {routes.ENGINE + "other.rs": token_map[routes.errors.QUANTITY]}
    with pytest.raises(routes.errors.Uncertified, match="LOCAL_BOOLEAN_SOURCE_PATH"):
        routes._price_policy_boolean(forged)
