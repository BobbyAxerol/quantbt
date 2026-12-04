"""Source reuse and deadline/custody negatives; no native/data execution."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.q12116 import carry167_field_metadata_successor as lane


def node_result():
    nodes = [f"authored-source-{i}" for i in range(200)]
    return dict(collected=nodes, reports=[dict(nodeid=n, when=w, outcome="passed") for n in nodes
        for w in ("setup", "call", "teardown")], exit_code=0, nonpass=[], collection_errors=[],
        boundary_denials=[], python_financial_calls=0)


def test_all_200_nodes_require_complete_unique_stage_triples():
    value = node_result()
    before = deepcopy(value)
    nodes = lane.node_reuse(value)
    assert nodes == value["collected"] and nodes is not value["collected"]
    assert value == before


@pytest.mark.parametrize("change", ["missing_node", "duplicate_node", "missing_stage", "duplicate_stage",
    "foreign_node", "foreign_stage", "failed_stage", "skipped_stage", "collection_error", "boundary_error",
    "nonpass", "exit_code", "financial_call", "bool_count"])
def test_incomplete_or_invalid_source_receipts_cannot_be_reused(change):
    value = node_result()
    if change == "missing_node": value["collected"].pop()
    elif change == "duplicate_node": value["collected"][-1] = value["collected"][0]
    elif change == "missing_stage": value["reports"].pop()
    elif change == "duplicate_stage": value["reports"][-1] = value["reports"][0]
    elif change == "foreign_node": value["reports"][0]["nodeid"] = "unknown"
    elif change == "foreign_stage": value["reports"][0]["when"] = "unknown"
    elif change == "failed_stage": value["reports"][0]["outcome"] = "failed"
    elif change == "skipped_stage": value["reports"][0]["outcome"] = "skipped"
    elif change == "collection_error": value["collection_errors"] = ["failure"]
    elif change == "boundary_error": value["boundary_denials"] = ["failure"]
    elif change == "nonpass": value["nonpass"] = ["failure"]
    elif change == "exit_code": value["exit_code"] = 1
    elif change == "financial_call": value["python_financial_calls"] = 1
    else: value["python_financial_calls"] = False
    with pytest.raises(ValueError): lane.node_reuse(value)


def source_pair():
    old = {lane.DOCUMENT:"a" * 64, "src/provider.py":"b" * 64}
    current = {**old, lane.DOCUMENT:lane.DOCUMENT_SHA, **{name:"c" * 64 for name in lane.ADDITIONS}}
    return old, current


def test_only_the_exact_documentation_pair_and_registered_new_files_are_allowed():
    old, current = source_pair()
    pair = lane.source_maps(old, current)
    assert pair["historical_sha256"] == "a" * 64 and pair["current_sha256"] == lane.DOCUMENT_SHA
    assert pair["path"] == lane.DOCUMENT


@pytest.mark.parametrize("change", ["changed_code", "missing_code", "added_code", "missing_registration",
    "wrong_doc", "no_doc_change"])
def test_reuse_is_not_a_general_source_exemption(change):
    old, current = source_pair()
    if change == "changed_code": current["src/provider.py"] = "d" * 64
    elif change == "missing_code": del current["src/provider.py"]
    elif change == "added_code": current["src/unknown.py"] = "e" * 64
    elif change == "missing_registration": del current[lane.ADMISSION]
    elif change == "wrong_doc": current[lane.DOCUMENT] = "f" * 64
    else: current[lane.DOCUMENT] = old[lane.DOCUMENT]
    with pytest.raises(ValueError): lane.source_maps(old, current)


def test_declaration_mapping_uses_only_authenticated_prior_lane(monkeypatch):
    called, answer = [], object()
    def check(context):
        called.append(context)
        return answer
    monkeypatch.setattr(lane, "_checked", check)
    context = SimpleNamespace(root=lane.ROOT, lane="must-not-be-used")
    assert lane.declaration_for(context) is answer
    assert called[0].root == lane.ROOT and called[0].lane == lane.OLD


def test_only_long_cold_publication_changes_timeout_and_deadline_is_not_reset():
    context = lane.Context()
    assert lane.LIMITS["public-export_seconds"] == 900
    assert lane.LIMITS["command_seconds"] == 6000
    assert lane.LIMITS["rss_bytes"] == 512 * 1024**2
    assert lane.DEADLINE == lane.prior.DEADLINE
    assert context.lane != lane.OLD
    assert "public-declare" not in lane.ORDER
    assert context.command("public-export")[-2:] == ["worker", "public-export"]
    with pytest.raises(ValueError): context.command("public-declare")
