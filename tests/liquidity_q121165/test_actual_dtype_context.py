"""Synthetic harness custody/terminal guards, without old payload or native IO."""
import hashlib
import json

import pytest

from tools.q121_runtime import actual165_control as control
from tools.q121_runtime import actual165_dtype_context as context


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("mutation", [None, "log", "extra", "facts", "exit"])
def test_predecessor_authenticates_sealed_hashes_not_current_files(tmp_path, monkeypatch, mutation):
    old = tmp_path / "old"; old.mkdir()
    log, exit_file, facts = old / "command.log", old / "exit.json", tmp_path / "facts.json"
    log.write_text("FAIL_RETAINED\n"); exit_file.write_text("34.467906382866204\n")
    facts.write_text(json.dumps({"evidence_pins": {"old/command.log": digest(log)}}))
    monkeypatch.setattr(context, "FACTS", "facts.json")
    monkeypatch.setattr(context, "FACTS_SHA256", digest(facts))
    monkeypatch.setattr(context, "EXIT_PINS", {"exit.json": digest(exit_file)})
    expected = {"old/command.log": digest(log), "old/exit.json": digest(exit_file)}
    if mutation == "log": log.write_text("PASS\n")
    elif mutation == "extra": (old / "extra.json").write_text("{}")
    elif mutation == "facts": facts.write_text("{}")
    elif mutation == "exit": exit_file.write_text("0\n")
    if mutation:
        with pytest.raises(ValueError, match="PREDECESSOR_.*CHANGED"):
            context.authenticate_evidence(tmp_path, old, digest)
    else:
        assert context.authenticate_evidence(tmp_path, old, digest) == expected


def test_resource_guard_stays_enforced_but_terminal_snapshot_is_available(monkeypatch):
    monkeypatch.setattr(control, "scratch_bytes", lambda path: 65 * 1024**2 if path == control.SCRATCH else 0)
    with pytest.raises(RuntimeError, match="RESOURCE_GUARD"):
        control.resources()
    terminal = control.resources(enforce=False)
    assert not terminal["limits_passed"] and terminal["scratch_bytes"] == 65 * 1024**2


def test_failure_terminal_verify_keeps_custody_checks(monkeypatch):
    entry = dict(pins={"test": "original"}, historical_stat_identities={"old": [1, 2, 3, 4]})
    monkeypatch.setattr(control, "load", lambda path: entry)
    monkeypatch.setattr(control, "source_pins", lambda: entry["pins"])
    monkeypatch.setattr(control, "historical", lambda: {"old": [1, 2, 3, 4]})
    calls = []
    monkeypatch.setattr(control, "resources", lambda **kw: calls.append(kw["enforce"]))
    assert control.verify(enforce_resources=False) is entry and calls == [False]
    monkeypatch.setattr(control, "historical", lambda: {})
    with pytest.raises(ValueError, match="CUSTODY_CHANGED"):
        control.verify(enforce_resources=False)


def test_spent_carries_upper_debit_and_does_not_reset_on_successor(tmp_path, monkeypatch):
    monkeypatch.setattr(control, "LANE", tmp_path)
    (tmp_path / "entry.json").write_text(json.dumps(
        dict(preparation_seconds=1.5, carried_upper_seconds=context.CARRIED_SECONDS)))
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/receipt.json").write_text(json.dumps(dict(seconds=2.5)))
    assert control.spent() == context.CARRIED_SECONDS + 4
