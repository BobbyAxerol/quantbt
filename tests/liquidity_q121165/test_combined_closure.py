"""Pure cardinality/encoding proofs, never native execution evidence."""
from dataclasses import asdict, replace
import hashlib
import json
import subprocess
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime.limited165 import combined_closure as closure, combined_counts as counts
from tools.q121_runtime.limited165 import combined_literals as literals, combined_output as output
from tools.q121_runtime.limited165.combined_requests import CASES, build
from tools.q121_runtime.limited165.combined_goldens import d04_result
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture, object_layout
from tools.q121_runtime.limited165.wire_schema import Layout, fingerprint, measure


def reviewed_combined_pins():
    return {
        output.DESIGN: output.DESIGN_SHA256,
        **output.source_pins(),
        **counts.SOURCE_PINS,
        **literals.SOURCE_PINS,
        **closure.COMPONENT_PINS,
    }


def materialize_reviewed_source(root, commit, paths):
    digests = {}
    for name in sorted(paths):
        content = subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=output.ROOT)
        digests[name] = hashlib.sha256(content).hexdigest()
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return digests


@pytest.fixture(scope="session")
def reviewed_source_root(tmp_path_factory):
    """Materialize the registered source proof inputs from their immutable Git tree."""
    # Baseline recorded in COMBINED_BOUND_QUALIFICATION_REPORT.md.
    commit = "5ae5fdb6d8f6c8e87b385a07499fcf946fad9a41"
    root = tmp_path_factory.mktemp("q121165-reviewed-combined-source")
    pins = reviewed_combined_pins()
    assert materialize_reviewed_source(root, commit, pins) == pins
    return root


def test_legacy_default_layout_fingerprint_and_utf8_bound_are_unchanged():
    layout = object_layout(label=Layout("str", maximum=8))
    def legacy(value):
        if isinstance(value, dict):
            return {k: legacy(v) for k, v in value.items() if k != "text_domain"}
        if isinstance(value, (tuple, list)):
            return [legacy(v) for v in value]
        return value
    old = hashlib.sha256(json.dumps(legacy(asdict(layout)), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert fingerprint(layout) == old and measure(Layout("str", maximum=8))[0] == 50


@pytest.mark.parametrize("value", ["", "abc", '\\"', "{}[]: 0123456789", "~!@#$%^&*()"])
def test_printable_ascii_bound_includes_quote_and_backslash_escapes(value):
    node = Layout("str", maximum=len(value), text_domain="printable_ascii")
    assert len(json.dumps(value).encode()) <= measure(node)[0]
    plan = CapturePlan(object_layout(v=node), object_layout())
    root, _, complete = ClosedCapture(plan, proof_kind="synthetic_test").capture(
        NS(native=dict(v=value), metadata={}, observation_history=None))
    assert complete and root["native"]["v"] == value
    assert fingerprint(node) != fingerprint(replace(node, text_domain="utf8"))


@pytest.mark.parametrize("value", ["\n", "\t", "\x00", "\x7f", "\u00e9", "\u65e5"])
def test_ascii_domain_rejects_rather_than_casting_or_trimming(value):
    node = Layout("str", maximum=16, text_domain="printable_ascii")
    plan = CapturePlan(object_layout(v=node), object_layout())
    with pytest.raises(ValueError, match="ASCII"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(
            NS(native=dict(v=value), metadata={}, observation_history=None))
    with pytest.raises(ValueError, match="text domain"):
        Layout("int", maximum=64, text_domain="printable_ascii")


@pytest.mark.parametrize("case", CASES)
def test_reachable_counts_are_not_expected_fills_or_profile_caps(case, reviewed_source_root):
    request = build(case)
    proof = counts.derive(request, case_id=case, root=reviewed_source_root)
    c, components = proof["counts"], proof["components"]
    assert proof["kind"] == "SOURCE_DERIVED_UPPER_NOT_MEASUREMENT"
    assert all(proof[k] for k in ("observations_complete_by_count", "order_capacity_proved",
        "per_order_report_capacity_proved", "total_report_capacity_proved"))
    assert c["snapshots"] == components["dispatched"] + len(request.financial.observation_plan.grid_times) + 2
    assert c["fills"] >= (1 if case in ("D01N", "D05", "D06") else 2)
    assert c["commands"] < 256 and c["snapshots"] < 1024
    assert c["operations"] == 2*c["commands"] + 3*c["fills"]
    assert c["postings"] == 4*c["commands"] + 6*c["fills"]


@pytest.mark.parametrize("case", CASES)
def test_success_output_and_failure_callsite_are_separate_obligations(case, reviewed_source_root):
    proof = closure.plan_for(build(case), case_id=case, root=reviewed_source_root)
    certificate = proof.certificate()
    assert not certificate["source_failures"]
    assert certificate["wire"]["array_count"] == 200
    assert certificate["status"] in {"HOLD_OUTPUT_ADMISSION", "DECLARED_DOMAIN_FITS_REASON_CLOSURE_REQUIRED"}
    assert certificate["failure_domain"]["fits"]
    assert len(certificate["invocation_source_sites"]) == 5
    assert not certificate["native_execution_authorized"]
    assert certificate["declared_output_bound"] == certificate["successful_output_bound"]
    assert not certificate["complete_output_bound"] and not certificate["actual_source_certified"]
    assert "TRANSITIVE_REPORT_AND_ATOMIC_REASON_128_SOURCE_CLOSURE" in certificate["unresolved"]
    assert not certificate["truncation"] and not certificate["cap_increase"]


def test_full_d04_native_tree_fits_the_tightened_plan_without_dropping_fields(reviewed_source_root):
    request, result = build("D04"), d04_result()
    proof = closure.plan_for(request, case_id="D04", root=reviewed_source_root)
    result.metadata = output.metadata_values(request)
    result.native.risk_summary = lambda: None
    root, arrays, complete = ClosedCapture(proof.capture_plan, proof_kind="synthetic_test").capture(result)
    assert complete and root["native"]["$object"]["order_execution"]
    assert len(arrays) <= proof.capture_plan.preflight()["array_count"]
    assert not result.native.posting_counts.flags.writeable
    assert proof.successful_output_bound


def test_source_changes_after_plan_invalidate_success_bounds(monkeypatch, reviewed_source_root):
    proof = closure.plan_for(build("D04"), case_id="D04", root=reviewed_source_root)
    monkeypatch.setattr(counts, "verify_sources", lambda root: ("changed-source.rs",))
    certificate = proof.certificate()
    assert certificate["source_failures"] == ["changed-source.rs"]
    assert not certificate["successful_output_bound"] and certificate["wire"] is None
