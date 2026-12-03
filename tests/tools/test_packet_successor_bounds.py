"""Pure successor arithmetic/source guards; execution belongs to the main agent."""
import ast
import hashlib
import subprocess
from dataclasses import replace

import pytest

from tools.q121_runtime.packet_public import successor_bounds as s
from tools.q121_runtime.packet_public.n07_facts import purposes
from tools.q121_runtime.packet_public.requests import build


@pytest.fixture(scope="module")
def historical_packet_source(tmp_path_factory):
    # Source commit bound by the final Packet A V2 report.
    commit = "9f7655f31ffd4aae3f5c0a1a101b0081f0768625"
    root = tmp_path_factory.mktemp("packet-a-v2-normal-source")
    for name in s.SOURCE_FILES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=s.ROOT))
    return root


def test_independent_cardinality_equations_and_reachable_occurrences():
    proof = s.cardinality_proof()
    assert (proof["dispatches"], proof["snapshots"], proof["reports"]) == (348, 360, 114)
    assert proof["occurrences"] == dict(orders=413, order_requests=413,
        order_terminals=350, children=290, policies=38, frontiers=55)
    assert proof["completion_not_inferred_from_retention_cap"] is True


def test_structured_financial_domain_is_not_a_measured_fixture():
    proof = s.financial_proof()
    assert proof["bytes"] == 1006340 < 1024**2
    assert all(proof["row_grammar_bytes"][key] <= value for key, value in s.ROW_BUDGETS.items())
    assert proof["frontier_base_bytes"] <= 4096
    assert proof["measured_result_bytes_used"] is False
    assert proof["public_bytes"] == proof["bytes"] < proof["public_cap_bytes"]
    assert proof["outside_frontier_grammar"]["bytes"] <= proof["outside_frontier_budget_bytes"]
    assert proof["unresolved"]  # No unsupported complete-certificate promotion.


def test_v2_columns_bound_all_nineteen_fields_and_dictionary():
    layout, proof = s._codec_layout()
    assert proof["arrays"] == 20
    assert set(proof["column_bytes"]) == set(s.FIELDS)
    assert proof["total_bytes"] == sum(proof["column_bytes"].values())+4096 < 768*1024
    assert proof["expanded_nodes"] <= 250000
    assert layout.kind == "object"


@pytest.mark.parametrize("purpose", purposes())
def test_full_declared_normal_header_and_wire(purpose):
    request = build(purpose["case"], variant=purpose["variant"], retention=purpose["retention"])
    proof = s.wire_proof(request)
    # These are computed from the complete source Layout, not a saved result.
    assert proof["status"] == "FINITE_DECLARED_NORMAL_DOMAIN", proof
    assert proof["bounds"]["array_count"] <= 256
    assert proof["bounds"]["header_bytes"] <= 256*1024
    assert proof["bounds"]["header_bytes"]+proof["bounds"]["archive_bytes"] <= 2*1024**2
    assert proof["bounds"]["encoded_bytes"] <= 2*1024**2


def test_missing_authentication_and_semantic_gaps_remain_holds():
    proof = s.certificate("G02", variant="future")
    assert proof["native_execution_authorized"] is False
    assert proof["normal_source_certified"] is False
    assert proof["status"] == "HOLD_SOURCE_CERTIFICATE"
    assert any("source seal" in gap for gap in proof["unresolved"])
    assert any("semantic closure" in gap for gap in proof["unresolved"])
    assert proof["complete_error_custody_certified"] is False


def test_reviewed_source_induction_qualifies_only_normal_bounds(historical_packet_source):
    pins = {name: hashlib.sha256((historical_packet_source/name).read_bytes()).hexdigest()
            for name in s.SOURCE_FILES}
    proof = s.certificate("G02", variant="future", trusted_pins=pins, root=historical_packet_source)
    assert proof["normal_source_certified"] is True, proof
    assert proof["status"] == "PROVED_NORMAL_SOURCE_BOUNDS_ONLY"
    assert proof["native_execution_authorized"] is False
    assert proof["complete_error_custody_certified"] is False
    pins[s.SEMANTIC_PROOF] = "0"*64
    changed = s.certificate("G02", variant="future", trusted_pins=pins, root=historical_packet_source)
    assert changed["normal_source_certified"] is False
    assert f"authenticated source pin: {s.SEMANTIC_PROOF}" in changed["unresolved"]


def test_unknown_purpose_and_changed_request_are_not_admitted():
    assert s.certificate("G02", variant="future", retention="score")["status"] == "HOLD_SOURCE_CERTIFICATE"
    request = build("G01")
    different = build("G03")
    proof = s.certificate("G01", request=different)
    assert any("request identity" in gap for gap in proof["unresolved"])
    assert s.identity(request) != s.identity(different)


def test_source_guard_checks_projection_in_addition_to_hashes(historical_packet_source):
    s._renderer_guard(historical_packet_source)
    current_pins = {name: hashlib.sha256((s.ROOT/name).read_bytes()).hexdigest() for name in s.SOURCE_FILES}
    current = s.certificate("G02", variant="future", trusted_pins=current_pins)
    assert current["status"] == "HOLD_SOURCE_CERTIFICATE"
    assert "closed summary top-level branches" in current["unresolved"]
    assert not current["normal_source_certified"]
    assert not current["native_execution_authorized"] and not current["complete_error_custody_certified"]
    tree = ast.parse('def f(values, names):\n    return dict(zip(names, values))\n')
    with pytest.raises(s.Unknown, match="closed renderer"):
        s._whole_function(tree, 'def f(values, names):\n    return dict(zip(names, values, strict=True))\n')


def test_grammar_and_codec_unknowns_fail_closed():
    with pytest.raises(s.Unknown, match="UNKNOWN JSON domain"):
        s._pretty(s.JsonDomain("unknown"))
    with pytest.raises(s.Unknown, match="node count"):
        s._codec_layout(frontiers=1000)
    with pytest.raises(s.Unknown, match="ASCII"):
        s._literal("non-ascii-\u00e9")


def test_numeric_scalar_width_does_not_measure_a_result():
    assert s._pretty(s._num(1392)) == 4
    assert s._pretty(s._num(100, nullable=True)) == 4
    assert s._pretty(replace(s._num(1), nullable=True)) == 4


def test_successor_error_header_needs_source_proofs_and_encoded_terms():
    from tools.q121_runtime.packet_public.successor_bounds import error_header_headroom

    result = error_header_headroom(100_000)
    assert result["status"] == "UNKNOWN"
    assert result["remaining_error_headroom"] == 162_144
    assert result["partial_error_header_upper"] is None
    assert len(result["proof_obligations"]) == 6
    assert not result["native_execution_authorized"]


def test_successor_error_header_arithmetic_includes_separate_trace():
    from tools.q121_runtime.packet_public.successor_bounds import error_header_headroom

    result = error_header_headroom(
        100_000,
        partial_native_subset_proved=True,
        error_object_json_upper=1000,
        capture_errors_json_upper=500,
        encoded_trace_json_upper=12_000,
        wrapper_json_upper=200,
        error_catalogue_source_proved=True,
    )
    assert result["status"] == "FINITE_CONDITIONAL_HEADER_UPPER"
    assert result["additional_error_header_upper"] == 13_700
    assert result["partial_error_header_upper"] == 113_700
    assert result["remaining_after_error"] == 148_444
    assert not result["native_execution_authorized"]


def test_successor_normal_header_at_cap_has_no_error_headroom():
    from tools.q121_runtime.packet_public.successor_bounds import error_header_headroom

    result = error_header_headroom(
        256 * 1024,
        partial_native_subset_proved=True,
        error_object_json_upper=0,
        capture_errors_json_upper=0,
        encoded_trace_json_upper=8192,
        wrapper_json_upper=0,
        error_catalogue_source_proved=True,
    )
    assert result["status"] == "UNKNOWN"
    assert result["remaining_error_headroom"] == 0
    assert result["remaining_after_error"] == -8192


def test_successor_nominal_eight_kib_trace_is_not_a_catalogue_proof():
    from tools.q121_runtime.packet_public.successor_bounds import error_header_headroom

    result = error_header_headroom(
        100_000,
        partial_native_subset_proved=True,
        error_object_json_upper=0,
        capture_errors_json_upper=0,
        encoded_trace_json_upper=8192,
        wrapper_json_upper=0,
    )
    assert result["status"] == "UNKNOWN"
    assert result["proof_obligations"] == [
        "bounded error catalogue/four-frame source proof missing"
    ]


def test_successor_header_helper_unpacks_layout_without_certifying_source(monkeypatch):
    from tools.q121_runtime.packet_public import successor_bounds as successor

    layout = object()
    monkeypatch.setattr(successor, "normal_layout", lambda request: (layout, {}))

    def bound(value, *, header_mode):
        assert value is layout
        assert header_mode == "indent2_v1"
        return {
            "status": "DECLARED_WIRE_DOMAIN_FITS",
            "header_bytes": 90_000,
            "array_count": 193,
            "encoded_bytes": 1_600_000,
        }

    monkeypatch.setattr(successor, "wire_bounds", bound)
    result = successor.normal_header_headroom({})
    assert result["remaining_error_headroom"] == 172_144
    assert result["normal_header_fits"]
    assert result["normal_array_count_fits"]
    assert result["normal_depth_checked"]
    assert result["status"] == "UNKNOWN"
    assert not result["source_certified"]
