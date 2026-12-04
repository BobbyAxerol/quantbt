"""Synthetic guard witnesses only: no real child, native import, restore or finance."""
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime import spot164_native_guard as guard


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def grant():
    return dict(schema="quantbt.q121164.stage1_native_admission.v1",
                status="OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS", **guard.LIMITS,
                maximum_workers=1, numeric_threads=1, maximum_network_requests=0, maximum_builds=0,
                minimum_disk_reserve_bytes=5 * 1024**3, incremental_peak_forecast_bytes=512 * 1024**2,
                minimum_available_ram_bytes=512 * 1024**2, minimum_free_inodes=10_000,
                allowed_roles=list(guard.ROLES), families=list(guard.FAMILIES), scenarios=list(guard.SCENARIOS),
                facades=list(guard.FACADES), evidence_root=str(guard.LANE.relative_to(guard.ROOT)),
                scratch_roots=[str(p.relative_to(guard.ROOT)) for p in (guard.SCRATCH, guard.TARGET)],
                native_candidate=str((guard.PARENT / "native-candidate-observation-v2.json").relative_to(guard.ROOT)),
                pure_gate=str((guard.PARENT / "stage1-pure/commands/preflight-01/gate.json").relative_to(guard.ROOT)),
                pure_gate_sha256="a" * 64, native_wheel_sha256="b" * 64, native_extension_sha256="c" * 64)


@pytest.fixture(autouse=True)
def no_real_children(monkeypatch):
    def denied(*_args, **_kwargs):
        raise AssertionError("guard unit tests must never launch real commands")
    monkeypatch.setattr(guard.subprocess, "Popen", denied)
    monkeypatch.setattr(guard.subprocess, "check_output", denied)


@pytest.mark.parametrize("key,value", [
    ("status", "PROPOSED"), ("schema", "other"), ("maximum_workers", 2), ("numeric_threads", 2),
    ("maximum_workers", True), ("maximum_network_requests", 1), ("maximum_builds", 1),
    ("maximum_native_sessions", 9), ("maximum_run_seconds", 121), ("maximum_total_seconds", 1201),
    ("maximum_total_seconds", math.inf), ("maximum_total_seconds", 0),
    ("maximum_rss_bytes", 2 * 1024**3 + 1), ("maximum_scratch_bytes", 64 * 1024**2 + 1),
    ("maximum_entire_phase_retained_bytes", 128 * 1024**2 + 1),
    ("incremental_retained_forecast_bytes", 64 * 1024**2 + 1), ("minimum_disk_reserve_bytes", 0),
    ("incremental_peak_forecast_bytes", 0), ("minimum_available_ram_bytes", 0), ("minimum_free_inodes", 9999),
    ("allowed_roles", ["finance"]), ("families", ["other"]), ("scenarios", ["base"]),
    ("facades", ["generic"]), ("evidence_root", "/tmp/unregistered"), ("scratch_roots", []),
    ("native_candidate", "../candidate"), ("pure_gate", "../gate"), ("native_wheel_sha256", "x" * 64),
])
def test_grant_cannot_expand_or_redirect_scope(key, value):
    assert guard.validate_grant(grant())["maximum_native_sessions"] == 8
    with pytest.raises(ValueError):
        guard.validate_grant(grant() | {key: value})


@pytest.mark.parametrize("role", guard.ROLES)
def test_registered_commands_and_role_specific_environment(tmp_path, monkeypatch, role):
    monkeypatch.setenv("PYTHONPATH", "/unsafe/native")
    monkeypatch.setenv("PYTHONHOME", "/unsafe/home")
    monkeypatch.setenv("PYTEST_ADDOPTS", "-n 20")
    monkeypatch.setenv("PYTEST_PLUGINS", "unsafe")
    monkeypatch.setenv("Q121_OTHER_OWNER", "forged")
    monkeypatch.setenv("QUANTBT_REPAIR_NATIVE_SHA256", "forged")
    out = tmp_path / "fresh"
    command = guard.command_for(role, "triangular", "adverse", "generic", out)
    assert command[:4] == [guard.PYTHON, "-B", "-s", "-m"]
    if role in ("tests", "preflight"):
        assert command[4] == "tools.q121_runtime.spot164_native_prepare"
        assert command[5:] == ["--role", role, "--output", str(out / "gate.json"), "--basetemp",
                               str(guard.SCRATCH / "fresh-fixtures"), "--junit", str(out / "junit.xml")]
    elif role == "restore":
        assert command[4:] == ["tools.q121_runtime.observation164_candidate", "--restore"]
    elif role == "finance":
        assert command[4:] == ["tools.q121_runtime.spot164_native_execute", "--family", "triangular",
                               "--scenario", "adverse", "--facade", "generic"]
    else:
        assert command[4:] == ["tools.q121_runtime.spot164_native_readback", "--output", str(out / "cold.json")]
    env = guard.environment(role, out)
    expected = str(guard.ROOT / "src")
    if role in ("finance", "readback"):
        expected = str(guard.TARGET) + guard.os.pathsep + expected
    assert env["PYTHONPATH"] == expected
    assert not {"PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS", "Q121_OTHER_OWNER",
                "QUANTBT_REPAIR_NATIVE_SHA256"} & env.keys()
    assert env["Q121_SPOT_NATIVE_OWNER"] == "APPROVED_SERIAL_GUARD"
    assert env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert env["TMPDIR"] == str(guard.SCRATCH)
    assert env["Q121_SPOT_NATIVE_ENTRY"] == str(out / "entry.json")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "ARROW_NUM_THREADS", "ARROW_IO_THREADS", "RAYON_NUM_THREADS"):
        assert env[name] == "1"


def test_unknown_roles_and_incomplete_financial_case_are_denied(tmp_path):
    for role in ("build", "network", "retry", "optimizer"):
        with pytest.raises(ValueError):
            guard.command_for(role, None, None, None, tmp_path)
        with pytest.raises(ValueError):
            guard.environment(role)
    for values in ((None, "base", "family"), ("triangular", "other", "family"),
                   ("index_basket", "base", None)):
        with pytest.raises(ValueError):
            guard.command_for("finance", *values, tmp_path)


def test_child_receipt_status_contracts_are_literal():
    assert guard.PREFLIGHT_PASS == "PASS_SEALED_INPUTS_PACKET_AND_LITERAL_ORACLE_GATE"
    assert guard.FINANCE_PASS == "PASS_BOUNDED_SPOT_PILOT"
    assert guard.READBACK_PASS == "PASS_EIGHT_SPOT_NATIVE_READBACK"


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "PARENT", tmp_path / "attempt")
    monkeypatch.setattr(guard, "LANE", guard.PARENT / "stage1-native")
    monkeypatch.setattr(guard, "SCRATCH", guard.PARENT / "scratch/stage1-native-pytest")
    monkeypatch.setattr(guard, "TARGET", guard.PARENT / "scratch/observation-v2-import")
    monkeypatch.setattr(guard, "ADMISSION", tmp_path / "docs/grant.json")
    for scope in ("src", "rust", "tools", "tests/tools"):
        (tmp_path / scope).mkdir(parents=True, exist_ok=True)
    (tmp_path / "tests/tools/test_spot164_native_guard.py").write_text("# frozen roster\n")
    for name, count in (("native-session-intents", 16), ("traded-financing/native-session-intents", 4),
                        ("long-campaign/native-session-intents", 9)):
        for i in range(count):
            save(guard.PARENT / name / f"{i:02}.json", {"original": i})
    spec = grant()
    pure = tmp_path / spec["pure_gate"]
    save(pure, {"original": "four sealed requests"})
    spec["pure_gate_sha256"] = guard.q.digest(pure)
    save(guard.ADMISSION, spec)
    return spec


def test_direct_source_freeze_covers_all_trees_and_grant_without_git(sandbox):
    for scope in ("src", "rust", "tools", "tests"):
        (guard.ROOT / scope / "source.txt").write_text(scope)
    (guard.ROOT / "rust/target").mkdir()
    (guard.ROOT / "rust/target/generated").write_text("not source")
    (guard.ROOT / "rust/native_event/target").mkdir(parents=True)
    (guard.ROOT / "rust/native_event/target/generated").write_text("not source either")
    (guard.ROOT / "src/__pycache__").mkdir()
    (guard.ROOT / "src/__pycache__/ignored.pyc").write_bytes(b"cache")
    before = guard.source_pins()
    assert {"src/source.txt", "rust/source.txt", "tools/source.txt", "tests/source.txt", "docs/grant.json"} <= before.keys()
    assert not any("target/" in p or "__pycache__" in p for p in before)
    (guard.ROOT / "tools/new.py").write_text("new source")
    assert guard.source_pins() != before
    (guard.ROOT / "src/link.py").symlink_to(guard.ROOT / "tools/new.py")
    with pytest.raises(ValueError, match="symlink"):
        guard.source_pins()


def test_roster_and_historical_custody_are_exact_and_separate_from_staging(sandbox):
    assert guard.roster() == ["tests/tools/test_spot164_native_guard.py"]
    custody = guard.financial_custody()
    assert [len(v) for v in custody.values()] == [16, 4, 9]
    guard.TARGET.mkdir(parents=True)
    assert guard.financial_custody() == custody
    save(guard.PARENT / "long-campaign/native-session-intents/extra.json", {})
    with pytest.raises(ValueError, match="count changed"):
        guard.financial_custody()
    (guard.ROOT / "tests/tools/test_spot164_alias.py").symlink_to(
        guard.ROOT / "tests/tools/test_spot164_native_guard.py")
    with pytest.raises(ValueError, match="symlink"):
        guard.roster()


def prior_command(name, role="tests", *, status="PASS", cost=2.5, ordinal=1, pins=None):
    out = guard.LANE / "commands" / name
    save(out / "entry.json", dict(role=role, ordinal=ordinal, admission_sha256=guard.q.digest(guard.ADMISSION)))
    if pins is None:
        pins = guard.source_pins()
    save(out / "source-pins.json", pins)
    outputs = {}
    if role in ("tests", "preflight"):
        save(out / "pure-boundary.json", dict(status="PASS_PURE_BOUNDARY", violation_count=0))
        if role == "tests":
            (out / "junit.xml").write_text('<testsuites><testsuite tests="2" failures="0" errors="0" skipped="0"/></testsuites>')
        else:
            save(out / "gate.json", dict(status=guard.PREFLIGHT_PASS))
        outputs = guard.preparation_output(role, out)
    save(out / "receipt.json", dict(status=status, wall_seconds=cost, timing_scope=guard.TIMING_SCOPE,
        entry_sha256=guard.q.digest(out / "entry.json"), source_unchanged=True, financial_intents_unchanged=True,
        roster_unchanged=True,
        source_pins_sha256=guard.q.digest(out / "source-pins.json"), output_sha256=outputs))
    return out


def test_failed_cost_is_charged_and_nonterminal_owner_blocks(sandbox):
    prior_command("failed", status="FAIL_RETAINED", cost=11.5)
    prior_command("passed", ordinal=2, cost=7.25)
    assert guard.used_seconds() == 18.75
    save(guard.LANE / "commands/unknown/entry.json", dict(role="tests", ordinal=3))
    with pytest.raises(ValueError, match="missing regular evidence"):
        guard.used_seconds()


@pytest.mark.parametrize("cost", [-1, True, "10", math.nan, math.inf])
def test_unknown_prior_cost_is_never_refunded(sandbox, cost):
    prior_command("bad", cost=cost)
    with pytest.raises(ValueError, match="unknown prior aggregate cost"):
        guard.used_seconds()


def test_latest_gate_never_falls_back_to_older_pass_and_checks_outputs(sandbox):
    pins = guard.source_pins()
    first = prior_command("one", pins=pins)
    assert guard.latest_pass(guard.history(), "tests", pins) == first
    prior_command("two", ordinal=2, status="FAIL_RETAINED", pins=pins)
    with pytest.raises(ValueError, match="latest same-source"):
        guard.latest_pass(guard.history(), "tests", pins)
    with pytest.raises(ValueError, match="latest same-source"):
        guard.latest_pass(guard.history()[:1], "tests", pins | {"new": "source"})
    (first / "junit.xml").write_text("tampered")
    with pytest.raises(ValueError, match="custody changed"):
        guard.latest_pass(guard.history()[:1], "tests", pins)


@pytest.mark.parametrize("broken", [None, "disk", "inodes", "ram", "scratch", "retained", "rss", "forecast"])
def test_resources_include_both_scratch_roots_whole_phase_and_owner_tree(sandbox, monkeypatch, broken):
    g = sandbox
    free = g["minimum_disk_reserve_bytes"] + g["incremental_peak_forecast_bytes"]
    monkeypatch.setattr(guard.os, "statvfs", lambda _p: SimpleNamespace(
        f_bavail=free - (broken == "disk"), f_frsize=1, f_favail=9999 if broken == "inodes" else 10_000))
    ram = g["minimum_available_ram_bytes"] - (1024 if broken == "ram" else 0)
    monkeypatch.setattr(guard, "Path", lambda _p: SimpleNamespace(read_text=lambda: f"MemAvailable: {ram // 1024} kB"))
    seen = []
    def scratch(path):
        seen.append(path)
        return g["maximum_scratch_bytes"] // 2 + (broken == "scratch")
    monkeypatch.setattr(guard.q, "scratch_bytes", scratch)
    parents = []
    def retained(path):
        parents.append(path)
        return g["maximum_entire_phase_retained_bytes"] + (broken == "retained")
    monkeypatch.setattr(guard.q, "retained_bytes", retained)
    owners = []
    def rss(pid):
        owners.append(pid)
        return g["maximum_rss_bytes"] + (broken == "rss")
    monkeypatch.setattr(guard.q, "owned_rss", rss)
    if broken:
        with pytest.raises(guard.ResourceLimitError) as caught:
            guard.resources(g, forecast=broken == "forecast")
        assert caught.value.snapshot["scratch_bytes"] >= g["maximum_scratch_bytes"]
    else:
        assert guard.resources(g)["free_bytes"] == free
    assert seen == [guard.SCRATCH, guard.TARGET]
    assert parents == [guard.PARENT] and owners == [guard.os.getpid()]


def intent(key, ordinal, *, status=guard.FINANCE_PASS):
    output = guard.LANE / key
    save(output / "receipt.json", dict(status=status))
    path = guard.LANE / "native-session-intents" / f"{ordinal:02}.json"
    save(path, dict(key=key, output=str(output.relative_to(guard.ROOT))))
    return path


def test_child_admission_requires_token_fixed_case_and_terminal_previous_ledger(sandbox, monkeypatch):
    monkeypatch.delenv("Q121_SPOT_NATIVE_OWNER", raising=False)
    ledger = guard.LANE / "native-session-intents"
    key = guard.case_key("index_basket", "base", "family")
    with pytest.raises(ValueError, match="serial owner"):
        guard.admit_session(ledger, key)
    monkeypatch.setenv("Q121_SPOT_NATIVE_OWNER", "APPROVED_SERIAL_GUARD")
    assert guard.admit_session(ledger, key) == 1
    intent(key, 1, status="FAIL_RETAINED")
    with pytest.raises(ValueError, match="duplicate"):
        guard.admit_session(ledger, key)
    other = guard.case_key("index_basket", "base", "generic")
    with pytest.raises(ValueError, match="incomplete/failed"):
        guard.admit_session(ledger, other)
    (guard.LANE / key / "receipt.json").unlink()
    with pytest.raises(ValueError, match="missing regular evidence"):
        guard.admit_session(ledger, other)
    for path, maximum in ((guard.LANE / "other", 8), (ledger, 9), (ledger, True)):
        with pytest.raises(ValueError, match="unregistered"):
            guard.admit_session(path, other, maximum)


def test_eight_distinct_sessions_are_the_entire_grant(sandbox, monkeypatch):
    monkeypatch.setenv("Q121_SPOT_NATIVE_OWNER", "APPROVED_SERIAL_GUARD")
    ledger = guard.LANE / "native-session-intents"
    keys = [guard.case_key(f, s, a) for f in guard.FAMILIES for s in guard.SCENARIOS for a in guard.FACADES]
    for ordinal, key in enumerate(keys, 1):
        assert guard.admit_session(ledger, key) == ordinal
        intent(key, ordinal)
    assert len(guard.intents()) == 8
    with pytest.raises(ValueError, match="exhausted/duplicate"):
        guard.admit_session(ledger, keys[0])
    save(ledger / "09.json", {"key": keys[0]})
    with pytest.raises(ValueError, match="ceiling"):
        guard.intents()


@pytest.mark.parametrize("bad", ["caught-denial", "failed-tests", "skipped-tests", "zero-tests", "failed-gate"])
def test_pure_preparation_cannot_pass_on_exit_code_alone(tmp_path, bad):
    save(tmp_path / "pure-boundary.json", dict(status="PASS_PURE_BOUNDARY", violation_count=int(bad == "caught-denial")))
    (tmp_path / "junit.xml").write_text('<testsuites><testsuite tests="{}" failures="{}" errors="0" skipped="{}"/></testsuites>'.format(
        0 if bad == "zero-tests" else 1, int(bad == "failed-tests"), int(bad == "skipped-tests")))
    save(tmp_path / "gate.json", dict(status="FAIL_RETAINED"))
    with pytest.raises(ValueError):
        guard.preparation_output("preflight" if bad == "failed-gate" else "tests", tmp_path)


@pytest.fixture
def serial_run(sandbox, monkeypatch):
    clock = [0.]
    monkeypatch.setattr(guard.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(guard.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    snapshot = dict(free_bytes=10 * 1024**3, free_inodes=20_000, available_ram_bytes=1024**3,
                    scratch_bytes=0, retained_bytes=1024, tree_rss_bytes=1000)
    samples, children = [], []
    def resources(_grant, **kwargs):
        samples.append(kwargs)
        return dict(snapshot)
    monkeypatch.setattr(guard, "resources", resources)
    monkeypatch.setattr(guard, "candidate", lambda *_args, **_kwargs: {"candidate_sha256": "exact"})
    def run(name, role="tests", **kwargs):
        args = SimpleNamespace(name=name, role=role, family=None, scenario=None, facade=None)
        args.__dict__.update(kwargs)
        return guard.run(args, 123)
    def child(command, **kwargs):
        children.append((command, kwargs))
        out = Path(kwargs["env"]["Q121_SPOT_NATIVE_PARENT_COMMAND"])
        role = json.loads((out / "entry.json").read_bytes())["role"]
        if role in ("tests", "preflight"):
            save(out / "pure-boundary.json", dict(status="PASS_PURE_BOUNDARY", violation_count=0))
            if role == "tests":
                (out / "junit.xml").write_text('<testsuite tests="1" failures="0" errors="0" skipped="0"/>')
            else:
                save(out / "gate.json", dict(status=guard.PREFLIGHT_PASS))
        elif role == "restore":
            guard.TARGET.mkdir(parents=True)
        elif role == "finance":
            key = guard.case_key(command[command.index("--family") + 1], command[command.index("--scenario") + 1],
                                 command[command.index("--facade") + 1])
            intent(key, len(guard.intents()) + 1)
        elif role == "readback":
            save(out / "cold.json", dict(status=guard.READBACK_PASS))
        polls = [0]
        def poll():
            polls[0] += 1
            return None if polls[0] == 1 else 0
        return SimpleNamespace(pid=999999, poll=poll, wait=lambda **_kwargs: 0)
    monkeypatch.setattr(guard.subprocess, "Popen", child)
    return SimpleNamespace(run=run, clock=clock, samples=samples, children=children, snapshot=snapshot)


def test_serial_roles_have_create_only_evidence_and_inherited_lock(serial_run):
    s = serial_run
    assert s.run("tests-01") == 0
    assert s.run("preflight-01", "preflight") == 0
    assert s.run("restore-01", "restore") == 0
    assert s.run("finance-01", "finance", family="index_basket", scenario="base", facade="family") == 0
    assert s.run("readback-01", "readback") == 0
    assert len(s.children) == 5 and len(s.samples) >= 15
    assert all(kwargs["pass_fds"] == (123,) and kwargs["start_new_session"] for _, kwargs in s.children)
    assert all(r["status"] == "PASS" and r["source_unchanged"] for _, _, r in guard.history())
    assert guard.used_seconds() > 0
    with pytest.raises(FileExistsError):
        s.run("tests-01")


def test_missing_preparation_records_failure_without_a_child(serial_run):
    assert serial_run.run("premature", "finance", family="triangular", scenario="base", facade="generic") == 1
    assert not serial_run.children
    receipt = guard.read_json(guard.LANE / "commands/premature/receipt.json")
    assert receipt["status"] == "FAIL_RETAINED" and "latest same-source" in receipt["stop_reason"]


def test_child_launch_failure_is_retained_and_charged(serial_run, monkeypatch):
    def fail(*_args, **_kwargs):
        serial_run.clock[0] += 12.5
        raise OSError("synthetic launch failure")
    monkeypatch.setattr(guard.subprocess, "Popen", fail)
    assert serial_run.run("launch-failed") == 1
    receipt = guard.read_json(guard.LANE / "commands/launch-failed/receipt.json")
    assert receipt["wall_seconds"] == 12.5 and receipt["exit_code"] is None
    assert guard.used_seconds() == 12.5
    assert "synthetic launch failure" in receipt["stop_reason"]


def test_failed_finance_parent_blocks_every_subsequent_finance(serial_run, monkeypatch):
    s = serial_run
    assert s.run("tests") == 0
    assert s.run("preflight", "preflight") == 0
    assert s.run("restore", "restore") == 0
    def fail(*_args, **_kwargs):
        s.clock[0] += 3.
        raise OSError("synthetic finance failure before mutation")
    monkeypatch.setattr(guard.subprocess, "Popen", fail)
    assert s.run("failed", "finance", family="index_basket", scenario="base", facade="family") == 1
    before = len(s.children)
    assert s.run("must-not-retry", "finance", family="triangular", scenario="adverse", facade="generic") == 1
    receipt = guard.read_json(guard.LANE / "commands/must-not-retry/receipt.json")
    assert "prior finance failed" in receipt["stop_reason"] and len(s.children) == before
    assert guard.used_seconds() >= 3.


def test_source_and_original_custody_mutations_stop_launch(serial_run):
    assert serial_run.run("tests") == 0
    (guard.ROOT / "src/new.py").write_text("changed")
    assert serial_run.run("stale", "preflight") == 1
    before = len(serial_run.children)
    save(guard.PARENT / "native-session-intents/00.json", {"changed": True})
    assert serial_run.run("custody-changed") == 1
    receipt = guard.read_json(guard.LANE / "commands/custody-changed/receipt.json")
    assert "custody changed between" in receipt["stop_reason"] and len(serial_run.children) == before


def test_aggregate_ceiling_includes_preparation_and_terminal_work(serial_run, monkeypatch):
    s = serial_run
    resources = guard.resources
    def expensive(grant, **kwargs):
        s.clock[0] += 1201.
        return resources(grant, **kwargs)
    monkeypatch.setattr(guard, "resources", expensive)
    assert s.run("exhausted") == 1
    assert not s.children and guard.used_seconds() >= 1201.
    assert "aggregate" in guard.read_json(guard.LANE / "commands/exhausted/receipt.json")["stop_reason"]


def test_finance_preparation_is_inside_the_120_second_ceiling(serial_run, monkeypatch):
    s = serial_run
    assert s.run("tests") == 0
    assert s.run("preflight", "preflight") == 0
    assert s.run("restore", "restore") == 0
    def expensive_candidate(*_args, **_kwargs):
        s.clock[0] += 121.
        return {"candidate_sha256": "exact"}
    monkeypatch.setattr(guard, "candidate", expensive_candidate)
    before = len(s.children)
    assert s.run("overrun", "finance", family="triangular", scenario="base", facade="family") == 1
    receipt = guard.read_json(guard.LANE / "commands/overrun/receipt.json")
    assert receipt["wall_seconds"] >= 121. and "per-finance" in receipt["stop_reason"]
    assert len(s.children) == before


def qualified_candidate(sandbox):
    (guard.ROOT / "src/core.py").write_text("# qualified core\n")
    (guard.ROOT / "rust/lib.rs").write_text("// qualified Rust\n")
    wheel = guard.PARENT / "native-wheel-observation-v2/exact.whl"
    wheel.parent.mkdir(parents=True)
    wheel.write_bytes(b"synthetic artifact, never imported or extracted")
    member = guard.TARGET / "_quantbt_native/extension.so"
    member.parent.mkdir(parents=True)
    member.write_bytes(b"synthetic extension, never imported")
    init = member.with_name("__init__.py")
    init.write_text("# synthetic staging\n")
    g = sandbox | {"native_wheel_sha256": guard.q.digest(wheel), "native_extension_sha256": guard.q.digest(member)}
    save(guard.ADMISSION, g)
    pins = guard.source_pins()
    for name, prefixes in (("observation-v2-native-build-01", ("rust/",)),
                           ("observation-v2-native-regression-01", ("src/", "rust/"))):
        folder = guard.PARENT / name
        save(folder / "source-pins.json", {k: v for k, v in pins.items() if k.startswith(prefixes)})
        save(folder / "receipt.json", dict(status="PASS", source_unchanged=True,
             source_pins_sha256=guard.q.digest(folder / "source-pins.json")))
    save(guard.ROOT / g["native_candidate"], dict(wheel=str(wheel.relative_to(guard.ROOT)),
         wheel_sha256=g["native_wheel_sha256"], build_receipt=str((guard.PARENT /
         "observation-v2-native-build-01/receipt.json").relative_to(guard.ROOT)),
         build_role="NON_PROFILING_LOCAL_CANDIDATE", site_packages_modified=False,
         files={str(p.relative_to(guard.TARGET)): guard.q.digest(p) for p in (init, member)}))
    return g, pins


def test_candidate_verifies_qualified_subset_without_requiring_ignored_file_equality(sandbox):
    g, pins = qualified_candidate(sandbox)
    pins["rust/local-evidence.json"] = "ignored evidence, not a qualified build input"
    assert guard.candidate(g, pins, staged=False) == guard.candidate(g, pins, staged=True)
    for name in ("src/core.py", "rust/lib.rs"):
        with pytest.raises(ValueError, match="core/Rust source custody"):
            guard.candidate(g, pins | {name: "changed"}, staged=False)


@pytest.mark.parametrize("name", ["src/new.py", "src/new.so", "rust/new.rs", "rust/new/Cargo.toml"])
def test_candidate_rejects_new_unqualified_production_code(sandbox, name):
    g, pins = qualified_candidate(sandbox)
    with pytest.raises(ValueError, match="core/Rust source custody"):
        guard.candidate(g, pins | {name: "unqualified code"}, staged=False)


@pytest.mark.parametrize("broken", ["wheel", "extension", "extra", "symlink", "qualified-receipt"])
def test_candidate_does_not_import_or_accept_changed_artifacts(sandbox, broken):
    g, pins = qualified_candidate(sandbox)
    if broken == "wheel":
        (guard.PARENT / "native-wheel-observation-v2/exact.whl").write_bytes(b"changed")
    elif broken == "extension":
        (guard.TARGET / "_quantbt_native/extension.so").write_bytes(b"changed")
    elif broken == "extra":
        (guard.TARGET / "unexpected.py").write_text("# not a sealed member\n")
    elif broken == "symlink":
        (guard.TARGET / "alias").symlink_to(guard.ROOT / "src", target_is_directory=True)
    else:
        save(guard.PARENT / "observation-v2-native-regression-01/receipt.json", dict(status="FAIL_RETAINED"))
    with pytest.raises(ValueError):
        guard.candidate(g, pins, staged=True)
