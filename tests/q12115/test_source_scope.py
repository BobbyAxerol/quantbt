"""Current source authority must be exact; historical locks remain historical."""

import json

import pytest

from tools.q121_runtime import public15_source as source


def test_current_source_has_explicit_exact_disposition():
    value = source.verify()
    assert value["baseline"] == "cd508830ba370de7a36a4558e7e48f77d8cad7ac"
    assert value["historical_q12114_byte_lock"].startswith("NOT_APPLICABLE")


def test_forged_manifest_cannot_authorize_changed_bytes(tmp_path, monkeypatch):
    value = source.verify()
    name = next(iter(value["members"]))
    value["members"][name]["current_sha256"] = "0" * 64
    forged = tmp_path / "forged.json"
    forged.write_text(json.dumps(value))
    monkeypatch.setattr(source, "MANIFEST", forged)
    with pytest.raises(ValueError, match="differs"):
        source.verify()


def test_source_outside_explicit_scope_is_not_accepted(monkeypatch):
    groups = dict(source.GROUPS)
    groups.pop("legacy_bartouch_compatibility_not_new_accounting")
    monkeypatch.setattr(source, "GROUPS", groups)
    with pytest.raises(ValueError, match="unreviewed source scope"):
        source.expected()
