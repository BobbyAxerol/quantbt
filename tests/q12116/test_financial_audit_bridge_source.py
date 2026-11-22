"""Source/default guards only; Rust witnesses must be executed separately."""
from pathlib import Path
import hashlib
import json
import re
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16-7/attempt-001/financial-audit-bridge-source-01"
PUBLIC_LANE = ROOT / ".maturin/q121-16-7/attempt-001/financial-audit-public-source-01"


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def public_preimage(name):
    manifest = json.loads((PUBLIC_LANE / "pre-edit.json").read_bytes())
    with tarfile.open(PUBLIC_LANE / "pre-edit.tar.gz") as archive:
        image = archive.extractfile(name).read()
    assert hashlib.sha256(image).hexdigest() == manifest[name]
    return image.decode("utf-8")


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


def test_codec_stays_private_and_public_audit_capability_is_explicit_and_additive():
    assert "mod financial_audit_operations;" in text("rust/native_event/src/lib.rs")
    assert "FinancialOperationPagesV1" not in text("rust/native_event/src/financial_output.rs")
    assert "FinancialOperationPagesV1" not in text("rust/native_event/src/financial_replay.rs")
    assert ('pub(crate)constCAPABILITY:&str="financial_outcome_audit_v1";'
            in re.sub(r"\s+", "", text("rust/native_event/src/financial_audit_request.rs")))
    name = "rust/native_event/src/financial_transport.rs"
    before = re.findall(r"const CAPABILITIES: \[&str; 26\] = \[\n(.*?)\n\];", public_preimage(name), re.S)
    after = re.findall(r"const CAPABILITIES: \[&str; 28\] = \[\n(.*?)\n\];", text(name), re.S)
    assert len(before) == len(after) == 1
    capability = "    crate::financial_audit_request::CAPABILITY,\n"
    assert (after[0] + "\n").count(capability) == 1
    trace_capability = '    "financial_carry_trace_rows_v1",\n'
    assert (after[0] + "\n").count(trace_capability) == 1
    assert (after[0] + "\n").replace(capability, "", 1).replace(trace_capability, "", 1) == before[0] + "\n"
    entries = [line.strip().removesuffix(",") for line in after[0].splitlines()]
    assert len(entries) == len(set(entries)) == 28


def test_carry_capture_is_confined_to_explicit_owner_and_test_only_fixtures():
    owner = "rust/native_event/src/financial_audit.rs"
    test_modules = {
        "rust/crates/quantbt-engine/src/account/carry/audit_snapshot_tests.rs":
            "rust/crates/quantbt-engine/src/account/carry/audit_snapshot.rs",
        "rust/native_event/src/financial_audit_carry_tests.rs":
            "rust/native_event/src/financial_audit_carry.rs",
    }
    for name, parent in test_modules.items():
        assert f'#[cfg(test)]\n#[path = "{Path(name).name}"]\nmod tests;' in text(parent)
    allowed = {owner, *test_modules}
    calls = {}
    for path in (ROOT / "rust").rglob("*.rs"):
        count = len(re.findall(r"(?:\.|::)\s*capture_audit_dependencies\s*\(", path.read_text(encoding="utf-8")))
        if count:
            calls[str(path.relative_to(ROOT))] = count
    assert set(calls) <= allowed, "unexpected carry capture owner: " + str(set(calls) - allowed)
    assert calls.get(owner) == 1
    assert re.search(r"\bsession\.capture_audit_dependencies\(self\.as_of,self\.maximum_auxiliary_rows,?\)",
                     re.sub(r"\s+", "", text(owner)))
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


def test_legacy_terminal_output_projection_and_execution_report_schema_are_exact():
    # Exact source projection, not a claimed output/account parity run.
    original = ROOT / ".maturin/q121-16-7/attempt-001/financial-audit-foundation-01/registration.json"
    pins = json.loads(original.read_bytes())["source_pins"]
    name = "rust/native_event/src/financial_output.rs"
    before = public_preimage(name)
    key = str(ROOT / name) if str(ROOT / name) in pins else name
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == pins[key]
    after = text(name)
    # Explicit additive trace-population output; legacy projection stays exact.
    for addition in (
        "    #[pyo3(get)]\n    pub carry_trace_rows_v1: usize,\n",
        "carry_trace_rows_v1:0,",
        "        self.carry_trace_rows_v1=report.trace.len();\n",
    ):
        assert addition not in before and after.count(addition) == 1
        after = after.replace(addition, "", 1)
    for addition in (
        "    pub(crate) audit_facts: Option<std::sync::Arc<crate::financial_audit::FinancialAuditOutputV1>>,\n",
        "            audit_facts: None,\n",
    ):
        assert addition not in before and after.count(addition) == 1
        after = after.replace(addition, "", 1)
    # Only these newly added, four-space-indented methods are excluded. All
    # legacy fields, initialization, adaptation, getters and arrays stay exact.
    for method in ("attach_audit", "financial_audit_metadata_v1", "financial_audit_page_v1"):
        pattern = r"^    (?:pub\(crate\) )?fn " + method + r"\b.*?^    }\n"
        assert not re.search(pattern, before, re.M | re.S)
        after, count = re.subn(pattern, "", after, flags=re.M | re.S)
        assert count == 1
    assert after == before

    # The execution output itself still has the original whole-file hash guard.
    for name in ("rust/crates/quantbt-engine/src/orders/execution_v1/output.rs",):
        key = str(ROOT / name)
        if key not in pins:
            key = name
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == pins[key]
