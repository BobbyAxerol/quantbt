"""Inventory/source authentication is distinct from complete output admission."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from tools.q121_runtime import controller_output_inventory as inv
from tools.q121_runtime.controller_controls import pilot_roster
from tools.q121_runtime.controller_controls_output import AUDIT_FIELDS, CONTROLLER_FIELDS
from tools.q121_runtime.controller_output_bounds import certificate, controller_layout, declared_layout, field_breakdown
from tools.q121_runtime.limited165.wire_schema import Layout, measure


def test_current_source_and_exact_retained_artifact_rosters():
    value = inv.inventory()
    assert value["wheel_sha256"] == inv.WHEEL_SHA256
    assert set(value["classes"]) == set(inv.FILES)
    assert "bar_controller" in value["classes"]["FinancialReplayOutputCore"]["getters"]
    assert {"business_responses", "report_frontiers"} <= set(value["classes"]["OrderExecutionOutputCore"]["getters"])
    assert all(p.startswith(("src/", "rust/")) for p in value["source_pins"])


def test_source_getter_parser_handles_macros_comments_and_inline_getters():
    source = '''#[pyo3(get)] pub count: u32,
    #[getter]
    /// A source comment.
    fn values(&self) {}
    #[getter] fn masks(&self) {}
    getters!(clocks:i64,valid:bool);'''
    assert inv._names(source) == {"count", "values", "masks", "clocks", "valid"}


def test_wheel_or_source_mutation_fails_closed(monkeypatch):
    real = inv.digest
    def changed(path):
        if str(path).endswith("financial_output.rs"):
            return "0" * 64
        return real(path)
    monkeypatch.setattr(inv, "digest", changed)
    with pytest.raises(ValueError, match="invalidation"):
        inv.inventory()


def test_manifest_identity_mutation_fails_closed(monkeypatch):
    real = inv.digest
    monkeypatch.setattr(inv, "digest", lambda p: "0" * 64 if str(p).endswith("fixed-controls.json") else real(p))
    with pytest.raises(ValueError, match="manifest identity"):
        inv.verify_build_sources()


def test_caller_cannot_substitute_request_or_case():
    request = pilot_roster()["B01"]
    with pytest.raises(ValueError, match="exact registered"):
        inv.authenticate_request("B02", request)
    with pytest.raises(ValueError, match="exact registered"):
        inv.authenticate_request("automatic", request)
    changed = replace(request, financial=replace(request.financial, retention="score"))
    with pytest.raises(ValueError, match="exact registered"):
        inv.authenticate_request("B01", changed)


@pytest.mark.parametrize("case_id", [f"B{i:02d}" for i in range(1, 12)])
def test_every_request_has_all_fields_but_no_false_certificate(case_id):
    request = pilot_roster()[case_id]
    root, proof = declared_layout(case_id, request)
    fields = {r["path"]: r for r in field_breakdown(root)}
    assert "result.native.bar_controller.audit[]" in fields
    assert "result.native.observation_history.price_values" in fields
    assert "result.observation_history.buffers.price_values" in fields
    assert "result.native.order_execution.report_fee_counts" in fields
    assert not proof["successful_completion_bound"]
    assert proof["controller_rows"] <= 12
    assert fields["result.native.risk_summary"]["kind"] == "null"
    report = certificate(case_id, request)
    assert report["status"] == "HELD" and not report["actual_source_certified"]
    assert not report["complete_output_bound"] and not report["native_execution_authorized"]
    assert "traceback" in " ".join(report["unresolved"])


def test_controller_dictionary_domains_include_full_i128_audit():
    node = controller_layout(12)
    assert set(dict(node.fields)) == set(CONTROLLER_FIELDS)
    row = dict(node.fields)["audit"].item
    assert set(dict(row.fields)) == set(AUDIT_FIELDS)
    assert dict(row.fields)["raw_stop_numerator"].maximum == 128
    assert dict(row.fields)["level_denominator"].maximum == 128
    assert measure(node) is not None


def test_unknown_metadata_is_an_obligation_not_an_empty_mapping():
    root, _ = declared_layout("B01", pilot_roster()["B01"])
    assert dict(root.fields)["metadata"].kind == "unknown"
    assert measure(root) is None
    assert certificate("B01", pilot_roster()["B01"])["declared_wire"]["reason"] == "UNKNOWN_FIELD_DOMAIN"
