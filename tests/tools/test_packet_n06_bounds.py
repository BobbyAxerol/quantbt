from pathlib import Path

import pytest

from tools.q121_runtime.packet_public import n06_bounds as b
from tools.q121_runtime.packet_public.codec import json_report_bytes


def test_g02_shortened_plain_report_exceeds_unchanged_cap():
    result = b.contradiction()
    assert result["lower_bound_bytes"] == 279774
    assert result["occurrences_each"] == 297
    assert result["excess_at_least_bytes"] == 17630
    assert result["native_measured"] is False
    with pytest.raises(ValueError, match="full JSON output cap"):
        json_report_bytes(b.reduced_report())


def test_complete_roster_keeps_each_bound_independent():
    result = b.report()
    assert len(result["requests"]) == len(result["rows"]) == 15
    rejected = [x for x in result["rows"] if x["financial_json"] == "REJECT_LOWER_BOUND"]
    assert len(rejected) == 4 and all(x["case"] == "G02" for x in rejected)
    assert {x["variant"] for x in rejected} == {"literal", "future"}
    assert not result["all_required_gates_pass"] and result["native_execution"] == "HELD"
    for row in result["rows"]:
        envelope = row["count_envelope"]
        assert envelope["history_le"] <= 360
        assert envelope["base_array_occurrences"]+envelope["added_codec_arrays"] <= 256
        assert envelope["successful_completion_proved"] is False
        assert row["native_wire"] == row["public_json"] == "NOT_CERTIFIED"


def test_projection_or_serializer_changes_invalidate_witness(tmp_path):
    path = Path("src/quantbt/backends/_order_business_reporting.py")
    (tmp_path/path.parent).mkdir(parents=True)
    (tmp_path/path).write_text((b.ROOT/path).read_text().replace("strict=True", "strict=False"))
    with pytest.raises(ValueError, match="invalidated"):
        b.source_guard(tmp_path)
