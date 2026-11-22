"""Foundation wiring/default guards, not Rust execution or financial proof."""

import ast
import hashlib
import json
from pathlib import Path
import re
import tarfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16-7/attempt-001/financial-audit-foundation-01"
ENGINE = ROOT / "rust/crates/quantbt-engine/src/account/native_currency"
FFI = ROOT / "rust/native_event/src/order_output"


def text(path):
    return path.read_text(encoding="utf-8")


def original(name):
    with tarfile.open(LANE / "pre-edit.tar.gz") as archive:
        return archive.extractfile(name).read().decode("utf-8")


def test_original_source_document_images_are_exact_and_not_native_results():
    expected = json.loads((LANE / "pre-edit.json").read_bytes())
    with tarfile.open(LANE / "pre-edit.tar.gz") as archive:
        members = archive.getmembers()
        assert len(members) == 7 and all(member.isfile() for member in members)
        assert {member.name for member in members} == set(expected)
        for member in members:
            assert hashlib.sha256(archive.extractfile(member).read()).hexdigest() == expected[member.name]


def test_explicit_snapshot_module_is_owned_by_existing_native_currency_account():
    body = text(ENGINE / "mod.rs")
    assert "mod audit_snapshot;" in body and "pub use audit_snapshot::*;" in body
    source = text(ENGINE / "audit_snapshot.rs")
    assert '#[path = "audit_snapshot_tests.rs"]' in source and "mod tests;" in source
    for name in ("FinancialAuditBudgetV1", "FinancialAuditCaptureV1", "FinancialAuditSnapshotV1"):
        assert re.search(r"pub (?:struct|enum) " + name + r"\b", source)
    assert "impl FinancialAccountV1" in source
    assert "capture_audit_snapshot" in source


def test_snapshot_capture_has_no_default_production_call_site():
    forbidden = []
    for path in (ROOT / "rust").rglob("*.rs"):
        if path.name in {"audit_snapshot.rs", "audit_snapshot_tests.rs"}:
            continue
        if re.search(r"(?:\.|::)\s*capture_audit_snapshot\s*\(", text(path)):
            forbidden.append(str(path.relative_to(ROOT)))
    assert not forbidden, "explicit foundation must not silently add capture work: " + str(forbidden)


def test_default_package_adapt_initializes_no_membership_and_preserves_array_layout():
    name = "rust/native_event/src/order_output/packages.rs"
    before, after = original(name), text(ROOT / name)
    marker = "pub(super) fn adapt(rows: &[PackageExecutionOutputV1]) -> Self {"
    assert before.count(marker) == after.count(marker) == 1
    old = before.split(marker, 1)[1].split("\n}\n#[pymethods]", 1)[0]
    new = after.split(marker, 1)[1].split("pub(super) fn adapt_with_audit_membership", 1)[0]
    # Compare the existing function source, not an invented execution oracle.
    new = new.replace("            audit_membership: None,\n", "", 1).rstrip()
    assert new == old.rstrip()
    layout = "fn array_schema(&self) -> Vec<ArraySchema> {"
    assert before.split(layout, 1)[1].split("\n    #[getter]", 1)[0] == after.split(layout, 1)[1].split("\n    #[getter]", 1)[0]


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
    tree = ast.parse((LANE / "entry.py").read_bytes())
    progress = next(node for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and node.name == "Progress")
    assert not any(isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
        and node.value.id == "D" and node.attr == "L" for node in ast.walk(progress))
