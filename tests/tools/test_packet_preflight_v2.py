import pytest

from tools.q121_runtime.packet_public import preflight_v2 as p


def test_original_unused_intent_has_a_source_guard_before_native_owner(tmp_path, monkeypatch):
    saved = []
    monkeypatch.setattr(p, "save", lambda path, row: saved.append((path, row)))
    assert p.certify(tmp_path) == 0
    assert len(saved) == 2 and saved[0][1] == saved[1][1]
    row = saved[0][1]
    assert row["status"] == "PASS_ZERO_ACCOUNT_PREFLIGHT" and row["actual_financial_invocations"] == 0
    assert row["original_error_record"] == "UNAVAILABLE_MASKED_BY_OLD_PUBLISHER_NOT_RECONSTRUCTED"


def test_changed_core_source_cannot_certify_zero_invocations(tmp_path, monkeypatch):
    monkeypatch.setattr(p.q, "digest", lambda path: "0"*64)
    with pytest.raises(ValueError, match="unchanged public core sources"):
        p.certify(tmp_path)
