"""Source/default guards only; Rust witnesses must be executed separately."""
from pathlib import Path
import hashlib
import json
import re
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16-7/attempt-001/financial-audit-bridge-source-01"


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_preimages_preserve_sources_and_document_reconstructed_plan_provenance():
    manifest = json.loads((LANE / "pre-edit.json").read_bytes())
    with tarfile.open(LANE / "pre-edit.tar.gz") as archive:
        assert len(archive.getmembers()) == len(manifest) == 6
        for item in archive:
            assert item.isfile() and item.name in manifest
            assert hashlib.sha256(archive.extractfile(item).read()).hexdigest() == manifest[item.name]
    exception = json.loads((LANE / "preimage-exception.json").read_bytes())
    assert exception["first_command_exit"] == 127 and exception["financial_accounts"] == 0
    assert "reconstructed" in exception["plan"] and "no original stat claim" in exception["plan"]


def test_codec_is_private_explicit_and_not_advertised_as_available_native_capability():
    assert "mod financial_audit_operations;" in text("rust/native_event/src/lib.rs")
    assert "financial_outcome_audit_v1" not in text("rust/native_event/src/financial_transport.rs")
    assert "FinancialOperationPagesV1" not in text("rust/native_event/src/financial_output.rs")
    assert "FinancialOperationPagesV1" not in text("rust/native_event/src/financial_replay.rs")


def test_new_carry_capture_has_no_implicit_default_call_site():
    excluded = {"audit_snapshot.rs", "audit_snapshot_tests.rs", "audit_links.rs"}
    calls = []
    for path in (ROOT / "rust").rglob("*.rs"):
        if path.name not in excluded and re.search(r"(?:\.|::)\s*capture_audit_dependencies\s*\(", path.read_text()):
            calls.append(str(path.relative_to(ROOT)))
    assert not calls
    assert "mod audit_snapshot;" in text("rust/crates/quantbt-engine/src/account/carry/mod.rs")
    assert "mod audit_links;" in text("rust/crates/quantbt-engine/src/orders/execution_v1/mod.rs")


def test_operation_payload_match_is_exhaustive_and_not_a_debug_string_export():
    source = text("rust/native_event/src/financial_audit_operations.rs")
    # This checks encoding ownership/wiring, not numeric execution semantics.
    assert "price.to_string()" in source
    assert "format!(\"{value:?}\")" not in source and "serde" not in source
    assert "counts(source, maximum_rows)?" in source
    assert source.index("counts(source, maximum_rows)?") < source.index("Vec::with_capacity(sizes[0])")
    for name in ("Operation", "Fill", "Replay", "Account"):
        assert not re.search(r"(?:run|execute)_.*" + name.lower() + r"\s*\(", source)


@pytest.mark.parametrize("name,minimum", [
    ("rust/native_event/src/financial_audit_operations_tests.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/audit_snapshot_tests.rs", 12),
])
def test_named_authored_rust_witnesses_are_not_counted_as_executed(name, minimum):
    names = re.findall(r"#\[test\]\s*fn\s+([A-Za-z0-9_]+)", text(name))
    assert len(names) == len(set(names)) and len(names) >= minimum


def test_legacy_terminal_output_and_execution_report_schema_remain_byte_identical():
    # Baseline hashes are source guards, not a claimed output/account parity run.
    original = ROOT / ".maturin/q121-16-7/attempt-001/financial-audit-foundation-01/registration.json"
    pins = json.loads(original.read_bytes())["source_pins"]
    for name in ("rust/native_event/src/financial_output.rs",
                 "rust/crates/quantbt-engine/src/orders/execution_v1/output.rs"):
        key = str(ROOT / name)
        if key not in pins:
            key = name
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == pins[key]
