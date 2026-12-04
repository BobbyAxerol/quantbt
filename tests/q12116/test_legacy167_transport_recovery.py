"""No-account Cargo stream, retained executable and budget recovery proofs."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from tools.q121_runtime import legacy167_transport_recovery as lane


def stream(*rows):
    return "\n".join(json.dumps(row) if type(row) is dict else row for row in rows)


def test_verbose_build_script_lines_are_recognized_without_discarding_json_events():
    events = [{"reason": "compiler-message", "message": {"message": "fixture diagnostic"}},
        {"reason": "compiler-artifact", "target": {"name": "fixture"}},
        {"reason": "build-finished", "success": True}]
    text = stream("[fixture 1.0] cargo:rerun-if-env-changed=EXAMPLE", events[0],
        "[fixture 1.0] arbitrary diagnostic, never an artifact", events[1], events[2])
    assert lane.cargo_events(text, {("fixture", "1.0")}) == events


@pytest.mark.parametrize("rows", [
    ["unprefixed build output", {"reason": "build-finished", "success": True}],
    ["[foreign 1.0] cargo:warning=unknown", {"reason": "build-finished", "success": True}],
    ["[fixture 2.0] cargo:warning=wrong version", {"reason": "build-finished", "success": True}],
    ["{malformed JSON"],
    [{"reason": "unrecognized"}, {"reason": "build-finished", "success": True}],
    [{"reason": "compiler-artifact"}],
    [{"reason": "build-finished", "success": False}],
    [{"reason": "build-finished", "success": 1}],
    [{"reason": "build-finished", "success": True}, {"reason": "compiler-artifact"}],
    [{"reason": "build-finished", "success": True}, "[fixture 1.0] late output"],
])
def test_unknown_or_incomplete_cargo_output_fails_closed(rows):
    with pytest.raises(ValueError): lane.cargo_events(stream(*rows), {("fixture", "1.0")})


def test_actual_cargo_stream_and_retained_copy_reconcile_without_running_binary():
    identity = lane.retained_binary()
    assert identity["sha256"] == lane.BINARY_SHA256
    assert identity["source_pins"] == 3366
    assert lane.BINARY.stat().st_size == 9_123_768
    assert identity["original_cargo_artifact"]["profile"]["test"] is True
    assert identity["original_cargo_artifact"]["target"]["name"] == "_quantbt_native"
    assert lane.BINARY.is_relative_to(lane.ORIGINAL.lane / "artifacts")
    assert all(not lane.BINARY.is_relative_to(root) for root in lane.Context().roots)


def test_recovery_never_registers_compiler_wheel_or_financial_commands():
    context = lane.Context()
    assert context.order == ("pure", "architecture", "rust-ffi", "verify-rust")
    assert datetime.fromtimestamp(lane.base.DEADLINE, timezone.utc).isoformat() == "2026-11-15T18:42:21+00:00"
    for name in context.order:
        command = context.command(name)
        assert "cargo" not in command and "maturin" not in command
        assert "build" not in command and "study" not in command
    for name in ("compile", "native-build", "stage", "control", "remaining"):
        with pytest.raises(ValueError): context.command(name)


def test_original_failure_and_cleanup_are_retained_and_all_costs_are_additive(tmp_path):
    old = lane.ORIGINAL.lane
    failure = json.loads((old / "commands/rust-ffi/receipt.json").read_bytes())
    cleanup = json.loads((old / "cleanup/receipt.json").read_bytes())
    assert failure["status"] == "FAIL_RETAINED"
    assert failure["wall_seconds"] > 0 and failure["source_unchanged"]
    assert cleanup["status"] == "PASS_HOST_VERIFIED_CLEANUP"
    assert not (old / "commands/rust-ffi/test-binary.json").exists()
    current = SimpleNamespace(lane=tmp_path)
    assert lane.spent(current) == lane.base.spent(lane.ORIGINAL, permit_failure=True) + lane.base.spent(current)
    folder = tmp_path / "commands/pure"
    folder.mkdir(parents=True)
    lane.q.save(folder / "entry.json", {"fixture": True})
    with pytest.raises(ValueError, match="nonterminal"):
        lane.spent(current)
