"""Foundation wiring/default guards, not Rust execution or financial proof."""

import ast
from pathlib import Path
import re

import pytest

from .financial_audit_source_inputs import (
    FOUNDATION_SOURCE, committed_source, fixture_bytes, preimage, verified_preimages,
)


ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "rust/crates/quantbt-engine/src/account/native_currency"
FFI = ROOT / "rust/native_event/src/order_output"


def text(path):
    return path.read_text(encoding="utf-8")


def test_original_source_document_images_are_exact_and_not_native_results():
    assert len(verified_preimages("foundation")) == 7


def test_explicit_snapshot_module_is_owned_by_existing_native_currency_account():
    body = text(ENGINE / "mod.rs")
    assert "mod audit_snapshot;" in body and "pub use audit_snapshot::*;" in body
    source = text(ENGINE / "audit_snapshot.rs")
    assert '#[path = "audit_snapshot_tests.rs"]' in source and "mod tests;" in source
    for name in ("FinancialAuditBudgetV1", "FinancialAuditCaptureV1", "FinancialAuditSnapshotV1"):
        assert re.search(r"pub (?:struct|enum) " + name + r"\b", source)
    assert "impl FinancialAccountV1" in source
    assert "capture_audit_snapshot" in source


def test_snapshot_capture_is_confined_to_explicit_owner_and_test_only_fixtures():
    owner = "rust/native_event/src/financial_audit.rs"
    test_modules = {
        "rust/crates/quantbt-engine/src/account/native_currency/audit_snapshot_tests.rs":
            ("rust/crates/quantbt-engine/src/account/native_currency/audit_snapshot.rs", "tests"),
        "rust/crates/quantbt-engine/src/account/carry/final_observer_tests.rs":
            ("rust/crates/quantbt-engine/src/account/carry/runtime.rs", "final_observer_tests"),
        "rust/native_event/src/financial_audit_account_tests.rs":
            ("rust/native_event/src/financial_audit_account.rs", "tests"),
        "rust/native_event/src/financial_audit_tests.rs": (owner, "tests"),
    }
    for name, (parent, module) in test_modules.items():
        assert (f'#[cfg(test)]\n#[path = "{Path(name).name}"]\nmod {module};'
                in text(ROOT / parent))
    fixture = "rust/native_event/src/financial_audit_account_test_fixture.rs"
    assert '#[cfg(test)]\nmod financial_audit_account_test_fixture;' in text(ROOT / "rust/native_event/src/lib.rs")
    assert 'use crate::financial_audit_account_test_fixture::*;' in text(ROOT / "rust/native_event/src/financial_audit_account_tests.rs")
    assert 'financial_audit_account_test_fixture as fixture' in text(ROOT / "rust/native_event/src/financial_audit_tests.rs")
    revised = "rust/crates/quantbt-engine/src/account/native_currency/revised_audit.rs"
    checkpoint = "rust/crates/quantbt-engine/src/account/native_currency/transaction/checkpoint.rs"
    production = {owner: 1, revised: 1, checkpoint: 1}
    preview = "rust/crates/quantbt-engine/src/account/native_currency/observed_preview_tests.rs"
    module_root = "rust/crates/quantbt-engine/src/account/native_currency/mod.rs"
    assert '#[cfg(test)]\nmod observed_preview_tests;' in text(ROOT / module_root)
    allowed = {fixture, preview, *test_modules, *production,
               "rust/crates/quantbt-engine/tests/modeled_settlement_reprice/mod.rs",
               "rust/crates/quantbt-engine/tests/pending_claim_revision/mod.rs"}
    calls = {}
    for path in (ROOT / "rust").rglob("*.rs"):
        count = len(re.findall(r"(?:\.|::)\s*capture_audit_snapshot\s*\(", text(path)))
        if count:
            calls[str(path.relative_to(ROOT))] = count
    assert set(calls) <= allowed, "unexpected account capture owner: " + str(set(calls) - allowed)
    assert {name: calls.get(name) for name in production} == production
    source = text(ROOT / owner)
    assert "impl FinancialAuditPlanV1" in source
    assert re.search(r"\baccount\.capture_audit_snapshot\(self\.as_of,self\.budget,?\)",
                     re.sub(r"\s+", "", source))
    assert "pub fn capture_revised_audit_snapshot_v1(" in text(ROOT / revised)
    assert "pub(crate) fn validate_durable_checkpoint(&self)" in text(ROOT / checkpoint)


def test_default_financial_adapt_omits_audit_and_public_accessors_are_methods():
    body = text(ROOT / "rust/native_event/src/financial_output.rs")
    methods = re.findall(r"^    pub\(crate\) fn adapt\(.*?^    }\n", body, re.M | re.S)
    assert len(methods) == 1
    assert methods[0].count("audit_facts: None,") == 1
    for forbidden in ("capture_audit_", "attach_audit", "observe_account", "observe_session"):
        assert forbidden not in methods[0]
    for name in ("financial_audit_metadata_v1", "financial_audit_page_v1"):
        matches = list(re.finditer(r"^    fn " + name + r"\b", body, re.M))
        assert len(matches) == 1
        prefix = body[:matches[0].start()].rstrip()
        assert not re.search(r"#\[(?:getter(?:\([^]]*\))?|pyo3\([^]]*\bget\b[^]]*\))\]\s*$", prefix)
    assert ("self.audit_facts.as_ref().map(|facts|facts.metadata(py)).transpose()"
            in re.sub(r"\s+", "", body))
    assert '"financial audit was not requested"' in body


def test_public_capture_requires_opt_in_and_feedback_requires_a_terminal_owner():
    request = text(ROOT / "rust/native_event/src/financial_audit_request.rs")
    assert "if!request_v2(request)?{returnOk(None);}" in re.sub(r"\s+", "", request)
    replay = re.sub(r"\s+", "", text(ROOT / "rust/native_event/src/financial_replay.rs"))
    assert "letmutaudit=crate::financial_audit_request::lower(request)?;" in replay
    assert "letlive_risk_report=recorded_order_risk||joint_order_risk;" in replay
    assert ("ifaudit.is_some()||live_risk_report{run_financial_carry_with_final_observer_v1("
            "request,bundle,observations,|session|{"
            "letcaptured=audit.map(|plan|plan.observe_session(session,false));" in replay)
    assert "(run_budgeted_financial_carry_v1(request,bundle,observations),None,)" in replay
    assert "letcaptured=audit.and_then(|plan|match&executed{" in replay
    feedback = re.sub(r"\s+", "", text(ROOT / "rust/native_event/src/feedback_financial.rs"))
    observation = feedback.split("fnaudit_observation(", 1)[1].split("fnstop_failed_callback(", 1)[0]
    assert "if!self.done&&!self.failed{returnNone;}letrecorded_stream=" in observation
    assert ("self.audit.map(|plan|{(plan,self.audit_observation"
            ".get_or_init(||plan.observe_session(&self.session,recorded_stream)).clone(),)})" in observation)


def test_default_package_adapt_initializes_no_membership_and_preserves_array_layout():
    name = "rust/native_event/src/order_output/packages.rs"
    before = preimage("foundation", name).decode("utf-8")
    after = committed_source(FOUNDATION_SOURCE, name).decode("utf-8")
    marker = "pub(super) fn adapt(rows: &[PackageExecutionOutputV1]) -> Self {"
    assert before.count(marker) == after.count(marker) == 1
    old = before.split(marker, 1)[1].split("\n}\n#[pymethods]", 1)[0]
    new = after.split(marker, 1)[1].split("pub(super) fn adapt_with_audit_membership", 1)[0]
    # Compare the existing function source, not an invented execution oracle.
    new = new.replace("            audit_membership: None,\n", "", 1).rstrip()
    assert new == old.rstrip()
    layout = "fn array_schema(&self) -> Vec<ArraySchema> {"
    live = text(ROOT / name)
    assert live.count(marker) == 1
    default_adapt, _ = live.split(marker, 1)[1].split("#[cfg(test)]\n    pub(super) fn adapt_with_audit_membership", 1)
    assert default_adapt.count("audit_membership: None,") == 1
    assert "PackageAuditMembershipV1::capture" not in default_adapt
    old_layout = before.split(layout, 1)[1].split("\n    #[getter]", 1)[0]
    for body in (after, live):
        assert body.split(layout, 1)[1].split("\n    #[getter]", 1)[0] == old_layout


def test_existing_execution_adapter_does_not_enable_membership_capture():
    body = text(FFI / "execution.rs")
    assert "PackageExecutionCore::adapt(&output.packages)" in body
    assert "adapt_with_audit_membership" not in body
    assert "mod package_membership;" in text(ROOT / "rust/native_event/src/order_output.rs")


def test_package_membership_is_a_method_not_an_automatic_codec_property():
    body = text(FFI / "packages.rs")
    signature = "fn audit_membership_v1"
    assert body.count(signature) == 1
    prefix = body.split(signature, 1)[0].rstrip()
    assert not prefix.endswith("#[getter]")
    assert "audit_membership: Option<PackageAuditMembershipV1>" in body
    assert "quantbt.package-audit-membership.v1" in text(FFI / "package_membership.rs")


@pytest.mark.parametrize("module", ["engine", "ffi"])
def test_authored_rust_witnesses_exist_but_this_source_test_does_not_execute_them(module):
    paths = [ENGINE / "audit_snapshot_tests.rs"] if module == "engine" else [FFI / "package_membership.rs", FFI / "packages.rs"]
    authored = [name for path in paths for name in re.findall(r"#\[test\]\s*fn\s+([A-Za-z0-9_]+)", text(path))]
    assert len(authored) == len(set(authored)) and len(authored) >= 4


def test_source_progress_destination_is_not_mutable_driver_state_during_fixtures():
    source = fixture_bytes("foundation_entry.py.txt", "7bb1155773e35dc9ddc3f7a2772c65b1261b34804ec96ee69e7c042ff1f10258")
    tree = ast.parse(source)
    progress = next(node for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and node.name == "Progress")
    assert not any(isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
        and node.value.id == "D" and node.attr == "L" for node in ast.walk(progress))
