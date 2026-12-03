"""PURE owner/deny witnesses: no real children, sockets, native import or build."""
from types import SimpleNamespace
import json
import math
import sys

import pytest

from tools.q121_runtime import spot164_guard as guard
from tools.q121_runtime import spot164_pure as pure


def grant():
    return dict(status="OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY", maximum_total_seconds=600,
        maximum_rss_bytes=2 * 1024**3, maximum_scratch_bytes=64 * 1024**2,
        maximum_entire_phase_retained_bytes=128 * 1024**2, maximum_workers=1, numeric_threads=1,
        maximum_native_sessions=0, maximum_network_requests=0, maximum_native_restorations=0, maximum_builds=0,
        minimum_disk_reserve_bytes=5 * 1024**3, minimum_free_inodes=10_000,
        incremental_peak_forecast_bytes=512 * 1024**2, minimum_available_ram_bytes=512 * 1024**2,
        allowed_roles=["tests", "preflight"], evidence_root=str(guard.LANE.relative_to(guard.ROOT)),
        scratch_roots=[str(guard.SCRATCH.relative_to(guard.ROOT))])


def test_grant_is_pure_only_serial_and_bounded():
    assert guard.validate_grant(grant())["maximum_native_sessions"] == 0
    for key, value in (("status", "OWNER_APPROVED_FINANCE"), ("maximum_workers", 2),
                       ("numeric_threads", 2), ("maximum_native_sessions", 1), ("maximum_network_requests", 1),
                       ("maximum_native_restorations", 1), ("maximum_builds", 1),
                       ("maximum_total_seconds", 601), ("maximum_rss_bytes", 2 * 1024**3 + 1),
                       ("maximum_scratch_bytes", 64 * 1024**2 + 1), ("maximum_entire_phase_retained_bytes", 128 * 1024**2 + 1),
                       ("minimum_disk_reserve_bytes", 0), ("incremental_peak_forecast_bytes", 0),
                       ("minimum_available_ram_bytes", 0), ("maximum_workers", True),
                       ("allowed_roles", ["finance"]), ("scratch_roots", ["/tmp/unregistered"])):
        with pytest.raises(ValueError):
            guard.validate_grant(grant() | {key: value})


def test_only_two_commands_both_use_deny_child(tmp_path):
    for role in ("tests", "preflight"):
        command = guard.commands(role, tmp_path)
        assert command[:6] == [guard.PYTHON, "-B", "-s", "-m", "tools.q121_runtime.spot164_pure", "--role"]
        assert command[6] == role and "--entry" in command and "--boundary" in command
    for role in ("restore", "finance", "build", "http", "readback", "retry"):
        with pytest.raises(ValueError, match="unregistered"):
            guard.commands(role, tmp_path)


def test_failed_wall_time_is_not_refunded_and_unknown_owner_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "LANE", tmp_path)
    for name, seconds, status in (("one", 11.5, "FAIL_RETAINED"), ("two", 7.25, "PASS")):
        output = tmp_path / "commands" / name
        output.mkdir(parents=True)
        (output / "entry.json").write_text("{}")
        (output / "receipt.json").write_text(json.dumps(dict(wall_seconds=seconds, status=status)))
    assert guard.used_seconds() == 18.75
    unknown = tmp_path / "commands/unknown"
    unknown.mkdir()
    (unknown / "entry.json").write_text("{}")
    with pytest.raises(ValueError, match="nonterminal"):
        guard.used_seconds()


@pytest.mark.parametrize("cost", [-1, math.nan, math.inf, True, "10"])
def test_bad_prior_cost_blocks(tmp_path, monkeypatch, cost):
    monkeypatch.setattr(guard, "LANE", tmp_path)
    output = tmp_path / "commands/one"
    output.mkdir(parents=True)
    (output / "entry.json").write_text("{}")
    (output / "receipt.json").write_text(json.dumps(dict(wall_seconds=cost)))
    with pytest.raises(ValueError, match="unknown"):
        guard.used_seconds()


def test_environment_cannot_inherit_pytest_addopts_or_native_path(monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p unsafe_plugin")
    monkeypatch.setenv("PYTEST_PLUGINS", "unsafe_plugin")
    monkeypatch.setenv("PYTHONPATH", "/unsafe/native-staging")
    monkeypatch.setenv("QUANTBT_REPAIR_NATIVE_SHA256", "forged")
    env = guard.environment()
    assert "PYTEST_ADDOPTS" not in env and "PYTEST_PLUGINS" not in env
    assert "QUANTBT_REPAIR_NATIVE_SHA256" not in env
    assert env["PYTHONPATH"] == str(guard.ROOT / "src")
    assert env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert env["TMPDIR"] == str(guard.SCRATCH)


@pytest.mark.parametrize("broken", [None, "disk", "inodes", "ram", "scratch", "retained"])
def test_resource_guards_are_literal_and_whole_phase(monkeypatch, broken):
    g = grant()
    free = g["minimum_disk_reserve_bytes"] + g["incremental_peak_forecast_bytes"]
    fs = SimpleNamespace(f_bavail=free - (broken == "disk"), f_frsize=1,
                         f_favail=9_999 if broken == "inodes" else 10_000)
    ram = g["minimum_available_ram_bytes"] - (1024 if broken == "ram" else 0)
    monkeypatch.setattr(guard.os, "statvfs", lambda _root: fs)
    monkeypatch.setattr(guard, "Path", lambda _path: SimpleNamespace(read_text=lambda: f"MemAvailable: {ram // 1024} kB"))
    monkeypatch.setattr(guard.q, "scratch_bytes", lambda path: g["maximum_scratch_bytes"] + (broken == "scratch"))
    seen = []
    def retained(path):
        seen.append(path)
        return g["maximum_entire_phase_retained_bytes"] + (broken == "retained")
    monkeypatch.setattr(guard.q, "retained_bytes", retained)
    if broken:
        with pytest.raises(ValueError, match="resource guard"):
            guard.resources(g)
    else:
        assert guard.resources(g)["free_bytes"] == free
    assert seen == [guard.PARENT]


def test_roster_is_sorted_frozen_and_rejects_symlinks(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    folder = tmp_path / "tests/tools"
    folder.mkdir(parents=True)
    with pytest.raises(ValueError, match="roster"):
        guard.roster()
    for name in ("test_spot164_b.py", "test_spot164_a.py", "test_other.py"):
        (folder / name).write_text("")
    assert guard.roster() == ["tests/tools/test_spot164_a.py", "tests/tools/test_spot164_b.py"]
    (folder / "test_spot164_alias.py").symlink_to(folder / "test_spot164_a.py")
    with pytest.raises(ValueError, match="roster"):
        guard.roster()


def test_source_pins_use_git_only_outside_pure_child(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    admission = tmp_path / "grant.json"
    admission.write_text("{}")
    monkeypatch.setattr(guard, "ADMISSION", admission)
    (tmp_path / "source.py").write_text("immutable")
    seen = []
    def fake_git(command, **kwargs):
        seen.append((command, kwargs))
        return b"source.py\0"
    monkeypatch.setattr(guard.subprocess, "check_output", fake_git)
    pins = guard.source_pins()
    assert set(pins) == {"grant.json", "source.py"}
    assert seen[0][0][:2] == ["git", "ls-files"]
    assert {"src", "rust", "tools", "tests", "grant.json"} <= set(seen[0][0])
    (tmp_path / "source.py").unlink()
    with pytest.raises(ValueError, match="source pin"):
        guard.source_pins()


def test_financial_custody_keeps_all_three_counts_and_no_staging(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "PARENT", tmp_path / "attempt")
    for name, count in (("native-session-intents", 16), ("traded-financing/native-session-intents", 4),
                        ("long-campaign/native-session-intents", 9)):
        folder = guard.PARENT / name
        folder.mkdir(parents=True)
        for i in range(count):
            (folder / f"{i:02}.json").write_text(json.dumps(dict(index=i)))
    before = guard.financial_custody()
    changed = guard.PARENT / "native-session-intents/00.json"
    changed.write_text("{}")
    assert guard.financial_custody() != before
    extra = guard.PARENT / "native-session-intents/extra.json"
    extra.write_text("{}")
    with pytest.raises(ValueError, match="count changed"):
        guard.financial_custody()
    extra.unlink()
    (guard.PARENT / "scratch/observation-v2-import").mkdir(parents=True)
    with pytest.raises(ValueError, match="absent native staging"):
        guard.financial_custody()


@pytest.mark.parametrize("name", ["_quantbt_native", "_quantbt_native.sub", "quantbt_native", "quantbt_native.core",
                                  "quantbt.endpoint", "quantbt.backends.native_portfolio", "quantbt.engines"])
def test_native_or_runtime_finder_denial_is_sticky(name):
    boundary = pure.PureBoundary()
    with pytest.raises(pure.PureViolation):
        boundary.find_spec(name)
    assert boundary.count == 1 and boundary.report()["status"] == "FAIL_RETAINED"


@pytest.mark.parametrize("event", ["socket.__new__", "socket.connect", "socket.getaddrinfo", "socket.sendto",
    "subprocess.Popen", "os.exec", "os.posix_spawn", "os.system", "os.fork", "ctypes.dlopen"])
def test_audit_deny_without_real_operation(event):
    boundary = pure.PureBoundary()
    with pytest.raises(pure.PureViolation):
        boundary.audit(event, ("synthetic-no-real-operation",))
    assert boundary.report()["violation_count"] == 1


def test_contract_namespace_loads_real_modules_without_eager_runtime():
    boundary = pure.PureBoundary()
    for name in ("quantbt", "quantbt.core"):
        spec = boundary.find_spec(name)
        assert spec.loader is None
        assert spec.submodule_search_locations == [str(pure.ROOT / "src" / name.replace(".", "/"))]
    assert boundary.find_spec("quantbt.core.financial_replay") is None
    assert boundary.find_spec("quantbt.contracts.identity") is None
    boundary.audit("import", ("decimal",))
    boundary.audit("ctypes.dlopen", (None,))
    assert boundary.count == 0


def test_violation_sample_is_bounded_but_count_is_lossless():
    boundary = pure.PureBoundary()
    for _ in range(70):
        with pytest.raises(pure.PureViolation):
            boundary.audit("import", ("_quantbt_native",))
    assert boundary.count == 70 and len(boundary.violations) == 64
    with pytest.raises(pure.PureViolation):
        boundary.inspect_loaded(["quantbt_native", "decimal"])
    assert boundary.count == 71


def test_entry_rejects_role_mismatch_extra_arguments_and_nonfrozen_rosters():
    entry = dict(role="tests", pure_boundary_required=True, test_roster=["tests/tools/test_spot164_guard.py"])
    assert pure.validate_entry(entry, "tests") == entry["test_roster"]
    for change in (dict(role="preflight"), dict(pure_boundary_required=False), dict(test_roster=[]),
                   dict(test_roster=["tests/tools/test_spot164_guard.py", "--override-ini=x"]),
                   dict(test_roster=["tests/tools/../unsafe.py"])):
        with pytest.raises(ValueError):
            pure.validate_entry(entry | change, "tests")


def test_swallowing_denied_attempt_still_fails_child_receipt(tmp_path, monkeypatch):
    boundary = pure.PureBoundary()
    monkeypatch.setattr(boundary, "install", lambda: None)
    monkeypatch.setattr(pure, "PureBoundary", lambda: boundary)
    def caught(*_args):
        try:
            boundary.audit("subprocess.Popen", ())
        except pure.PureViolation:
            pass
        return 0
    monkeypatch.setattr(pure, "execute", caught)
    entry, output = tmp_path / "entry.json", tmp_path / "boundary.json"
    entry.write_text("{}")
    monkeypatch.setenv("Q121_STAGE1_PURE_OWNER", "APPROVED_SERIAL_GUARD")
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    # Model the cold child's module roster without changing the running test process.
    monkeypatch.setattr(pure, "sys", SimpleNamespace(dont_write_bytecode=True, modules={"json": json}))
    monkeypatch.setattr(sys, "argv", ["pure", "--role", "tests", "--entry", str(entry), "--boundary", str(output)])
    assert pure.main() == 1
    report = json.loads(output.read_bytes())
    assert report["command_exit_code"] == 0 and report["status"] == "FAIL_RETAINED"
    assert report["violation_count"] == 1 and report["financial_execution"] == "NOT_AUTHORIZED"
    assert report["violations"] == [{"event": "subprocess.Popen", "detail": "network/process operation"}]
