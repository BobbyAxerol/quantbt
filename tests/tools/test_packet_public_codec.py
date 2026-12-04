from copy import copy, deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime.packet_public import requests, codec, roster, output, oracle
from tools.q121_runtime.packet_public.ownership import check_parent_copies
from tools.q121_runtime.limited165.packets import MANIFEST
from tools.q121_runtime.packet_public.synthetic import codec_result, frontier


@pytest.mark.parametrize("case", requests.CASES)
def test_complete_new_getters_and_wide_integers_roundtrip_without_cast(tmp_path, case):
    value = codec_result(case)
    row = value.native.order_execution.report_frontiers[0]
    row.known_balances[0][2][0] = 2**100
    row.known_positions = [(0, 0, -(2**100))]
    packet = codec.write(tmp_path/"packet", value, case=case, request=requests.build(case), proof_kind="synthetic_test")
    restored = packet.result.native.order_execution.report_frontiers[0]
    assert restored.known_balances[0][2][0] == 2**100
    assert restored.known_positions[0][2] == -(2**100)
    assert packet.manifest["provenance"]["kind"] == "synthetic_test"
    assert roster.check_tree(packet.result)["classes"] == 7


@pytest.mark.parametrize("field", ("orders", "policies", "children", "order_requests", "order_terminals", "known_balances"))
def test_unknown_missing_frontier_getters_are_retained_before_schema_failure(tmp_path, field):
    value = codec_result()
    delattr(value.native.order_execution.report_frontiers[0], field)
    with pytest.raises(ValueError, match="complete getter roster"):
        codec.write(tmp_path/"packet", value, case="G01", request=requests.build("G01"), proof_kind="synthetic_test")
    assert (tmp_path/"packet"/MANIFEST).is_file()


def test_request_binding_change_fails_after_save(tmp_path):
    request = requests.build("G01")
    packet = codec.write(tmp_path/"packet", codec_result(), case="G01", request=request, proof_kind="synthetic_test")
    with pytest.raises(ValueError, match="binding"):
        codec.read(tmp_path/"packet", manifest_sha256=packet.manifest_sha256,
            case="G01", request=requests.build("G01", variant="future"))


@pytest.mark.parametrize("public,cap", ((False, 256*1024), (True, 2*1024**2)))
def test_full_json_overflow_is_not_truncated(public, cap):
    with pytest.raises(ValueError, match="no truncation"):
        codec.json_report_bytes({"full": "x"*cap}, public=public)
    assert codec.json_report_bytes({"exact": 2**100}, public=public)


@pytest.mark.parametrize("case", requests.CASES)
def test_new_output_schema_is_complete_but_does_not_invent_successful_bounds(case):
    plan = output.declaration(requests.build(case))
    report = plan.report()
    assert report["status"] == "HOLD_COMPLETION_AND_OUTPUT_BOUND"
    assert report["actual_native_execution_authorized"] is False
    assert report["unresolved"] and report["complete_output_caps"]["header"] == 262144
    assert dict(plan.native.fields)["order_execution"].class_name == "OrderExecutionOutputCore"


def test_existing_independent_journal_equations_reject_bad_postings():
    value = codec_result()
    result = oracle.audit_journal(value.native, requests.build("G01"))
    assert result["original_fills"] == 1 and result["financial_postings"] == 10
    changed = copy(value.native)
    data = changed.posting_counts.copy()
    data[0] += 1
    data.flags.writeable = False
    changed.posting_counts = data
    with pytest.raises(ValueError, match="continuity"):
        oracle.audit_journal(changed, requests.build("G01"))


def test_container_ownership_helper_catches_alias_and_accepts_independent_reads():
    class Owner:
        def __init__(self, alias):
            self.rows = [frontier("G01")]
            self.responses = [[1]]
            self.alias = alias
        @property
        def report_frontiers(self):
            return self.rows if self.alias else deepcopy(self.rows)
        @property
        def business_responses(self):
            return self.responses if self.alias else deepcopy(self.responses)
    assert check_parent_copies(Owner(False))["frontier_count"] == 1
    with pytest.raises(ValueError, match="independent"):
        check_parent_copies(Owner(True))
