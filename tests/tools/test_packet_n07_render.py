import json

import pytest

from tools.q121_runtime.packet_public.codec import json_report_bytes
from tools.q121_runtime.packet_public.n07_facts import purposes
from tools.q121_runtime.packet_public.n07_render import summary


@pytest.mark.parametrize("case,variant,retention", tuple(
    (x["case"], x["variant"], x["retention"]) for x in purposes()))
def test_real_renderer_preserves_authored_frontiers_and_rejects_overflow(tmp_path, case, variant, retention):
    report, raw, facts = summary(case, variant=variant, retention=retention)
    assert json.loads(raw)["nav"] == report["nav"]
    assert facts["native_measured"] is False
    if variant == "default":
        assert "business_responses" not in report["orders"]
    else:
        business = report["orders"]["business_responses"]
        assert len(business["frontiers"]) == business["frontier_count"] > 0
        assert all(set(x) >= {"orders", "order_requests", "balances", "known_balances"}
                   for x in business["frontiers"])
    if case == "G02" and variant != "default":
        assert len(raw) > 279774
    if len(raw) > 256*1024:
        with pytest.raises(ValueError, match="full JSON output cap"):
            json_report_bytes(report)
    else:
        assert json_report_bytes(report) == raw
    # Full overflow is retained as a labeled cold counterexample, never admitted
    # as a successful native financial report.
    (tmp_path/"synthetic-financial-summary.json").write_bytes(raw)
    (tmp_path/"facts.json").write_text(json.dumps(facts, sort_keys=True))
