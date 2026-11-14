"""Admission command/ownership witnesses, not compiled or financial evidence."""
from pathlib import Path

import pytest

from tools.q121_runtime import joint166_qualify as qualify


@pytest.mark.parametrize("mode,revision", [("other", 1), ("source", True), ("native", 0), ("source", 10)])
def test_unknown_mode_or_nonexact_revision_is_not_admitted(mode, revision):
    with pytest.raises(ValueError, match="mode/revision"):
        qualify.Context(mode, revision)


@pytest.mark.parametrize("mode", ("source", "native"))
def test_new_lanes_keep_finite_serial_commands_and_versioned_surface(mode):
    context = qualify.Context(mode)
    assert context.lane.is_absolute() and context.lane.name == f"joint-audit-{mode}-01"
    assert context.audit_budget_v2 is True
    assert len(set(context.roots)) == 4
    assert all(path.is_relative_to(context.lane / "scratch") for path in context.roots)
    assert context.rss_limit(None) == (512 if mode == "source" else 2048)*1024**2
    for name in context.order:
        command = context.command(name)
        assert type(command) is list and all(type(item) is str for item in command)
        assert not any(item in {"account", "pilot", "B01", "finance"} for item in command)
        env = context.environment(name, inherited={"PATH":"/usr/bin:/bin", "PYTHONHOME":"bad"})
        assert "PYTHONHOME" not in env and env["CARGO_NET_OFFLINE"] == "true"
        assert env["CARGO_BUILD_JOBS"] == env["OPENBLAS_NUM_THREADS"] == "1"
        if name == "native-build":
            assert "--release" in command and "--offline" in command
            assert env["RUSTFLAGS"] == env["CARGO_ENCODED_RUSTFLAGS"] == ""
        if name == "rust-ffi":
            assert "link-arg=" in env["RUSTFLAGS"]
    with pytest.raises(ValueError, match="unregistered"):
        context.command("B01")


def test_source_roster_exists_and_architecture_precedes_any_compilation():
    assert qualify.SOURCE_ORDER == ("pure", "architecture")
    assert all((qualify.Context().root / name).is_file() for name in qualify.TESTS)
    assert qualify.NATIVE_ORDER[:3] == ("rust-engine", "rust-dependents", "rust-ffi")
    assert Path(qualify.Context().python).name == "python"
