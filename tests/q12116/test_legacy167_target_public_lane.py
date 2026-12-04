"""Cold harness custody, census and resource tests; never activate a native route."""
import ast
from contextlib import contextmanager
import json
import os
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import legacy167_target_public_lane as lane
from tools.q121_runtime import legacy167_target_public_run as runner


def context_at(tmp_path):
    context = lane.Context(root=tmp_path)
    context.lane.mkdir(parents=True)
    return context


def terminal(context, name, *, seconds=1, status="PASS"):
    out = context.lane / "commands" / name
    out.mkdir(parents=True)
    crossing = int(name.startswith("control-"))
    debit = dict(financial_attempt_slots_debited=lane.max_account_slots(name) if crossing else 0,
                 execution_crossings_debited=crossing)
    entry = dict(command=context.command(name), **debit)
    lane.q.save(out / "entry.json", entry)
    (out / "command.log").write_text("synthetic terminal command\n")
    if name == "stage": lane.q.save(context.candidate, dict(synthetic=True))
    row = dict(command=context.command(name), status=status, wall_seconds=seconds,
        source_unchanged=True, **debit, evidence_pins=runner.evidence_pins(context, name))
    lane.q.save(out / "receipt.json", row)
    return out


def prefix(context, name):
    for prior in lane.ORDER[:lane.ORDER.index(name)]: terminal(context, prior)


def test_fixed_roster_build_once_and_twelve_slots_not_twelve_crossings():
    context = lane.Context()
    assert context.lane == lane.ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-public-01"
    assert lane.CASES == ("direct-score", "direct-compact", "direct-audit", "direct-default",
        "prepared-cold", "prepared-columns", "public-unit", "public-adaptation-error")
    assert lane.ORDER == ("pure", "architecture", "native-build", "stage", "surface",
        *("control-" + case for case in lane.CASES), "reconcile")
    assert sum(lane.MAX_ACCOUNT_SLOTS.values()) == 12 and len(lane.CASES) == 8
    assert context.tests == lane.TESTS and len(lane.TESTS) == len(set(lane.TESTS)) == 4
    assert set(lane.TESTS) == {"tests/q12116/test_legacy167_target_public_controls.py",
        "tests/q12116/test_legacy167_target_public_lane.py", "tests/q12116/test_legacy_native_work.py",
        "tests/q12116/test_legacy_native_bridge.py"}
    assert lane.DEADLINE == 1794773146
    command = context.command("native-build")
    assert command == [context.python, "-m", "maturin", "build", "--offline", "--locked", "--release",
        "--manifest-path", "rust/native_event/Cargo.toml", "--interpreter", context.python,
        "--out", str(context.wheels.relative_to(context.root))]
    assert not any(flag in command for flag in ("--features", "--all-features", "--no-default-features"))
    for name in ("rust-ffi", "rust-owners", "remaining", "control-unknown", "pip"):
        with pytest.raises(ValueError): context.command(name)
    with pytest.raises(ValueError): lane.max_account_slots("other")


def test_retained_poll_tolerates_disappearing_temp_not_missing_protected_pin(tmp_path, monkeypatch):
    root = tmp_path / "retained"
    root.mkdir()
    stable, temporary = root / "stable.json", root / ".pending-test"
    stable.write_text("protected synthetic content")
    temporary.write_text("transient publisher state")
    original = Path.stat
    def raced(path, *args, **kwargs):
        if path == temporary:
            path.unlink(missing_ok=True)
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", raced)
    observed = lane.retained_allocation((root,))
    assert observed == original(root).st_blocks * 512 + original(stable).st_blocks * 512
    with pytest.raises(FileNotFoundError): lane.file_pin(temporary)


def test_environments_stage_uses_base_runtime_uses_exact_import_root_and_single_threads():
    context = lane.Context()
    inherited = dict(PYTHONPATH="/untrusted", LD_PRELOAD="bad", RUSTFLAGS="--cfg bad", CARGO_BUILD_JOBS="8",
                     Q121_UNREGISTERED="1", PYTEST_PLUGINS="bad", PYO3_PYTHON="bad")
    for name in lane.ORDER:
        env = context.environment(name, inherited)
        assert env["CARGO_BUILD_JOBS"] == env["RUST_TEST_THREADS"] == env["OMP_NUM_THREADS"] == "1"
        assert env["NUMBA_NUM_THREADS"] == env["OPENBLAS_NUM_THREADS"] == env["MKL_NUM_THREADS"] == "1"
        assert env["CARGO_INCREMENTAL"] == "0" and env["CARGO_NET_OFFLINE"] == "true"
        assert env["RUSTFLAGS"] == env["CARGO_ENCODED_RUSTFLAGS"] == ""
        assert env["PYO3_PYTHON"] == context.python
        assert "LD_PRELOAD" not in env and "PYTEST_PLUGINS" not in env and "Q121_UNREGISTERED" not in env
        expected = str(context.root) if name in {"pure", "architecture", "native-build", "stage"} else os.pathsep.join(
            map(str, (context.roots[2], context.root / "src", context.root)))
        assert env["PYTHONPATH"] == expected
        assert context.rss_limit(name) == (512 * 1024**2 if name in {"pure", "architecture"} else 2 * 1024**3)
    assert all(path.is_relative_to(context.lane / "scratch") for path in context.roots)


def test_source_roster_and_lazy_dispatch_do_not_activate_quantbt():
    assert {"src", "rust", "tools", "tests", lane.ADMISSION, lane.RESOURCE_RECONCILIATION} <= set(lane.SOURCE_SCOPE)
    for module in (lane, runner):
        tree = ast.parse(Path(module.__file__).read_bytes())
        imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
        names = [node.module for node in imports if isinstance(node, ast.ImportFrom)]
        names += [alias.name for node in imports if isinstance(node, ast.Import) for alias in node.names]
        assert not any(name and name.startswith(("quantbt", "_quantbt_native")) for name in names)
        assert not any(name and "legacy167_target_public_worker" in name for name in names)
    tree = ast.parse(Path(lane.__file__).read_bytes())
    worker = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "worker")
    assert isinstance(worker.body[0], ast.Expr)
    assert worker.body[0].value.func.id == "authorize_worker"


def test_unfinished_writers_and_expired_lane_cannot_seal(tmp_path, monkeypatch):
    context = lane.Context(root=tmp_path)
    monkeypatch.setattr(lane, "source_inventory", lambda _: pytest.fail("source seal before writers finish"))
    with pytest.raises(ValueError, match="finished writers"): lane.seal(context)
    monkeypatch.setattr(lane.time, "time", lambda: lane.DEADLINE)
    with pytest.raises(ValueError, match="unexpired"): lane.seal(context, writers_done=True)
    assert not context.lane.exists()


def test_only_relevant_owner_crates_can_be_reused_after_pyo3_changes():
    old = {"rust/Cargo.lock": "lock", "rust/Cargo.toml": "workspace",
        "rust/crates/quantbt-domain/src/lib.rs": "owner", "rust/native_event/src/lib.rs": "old-ffi"}
    new = dict(old, **{"rust/native_event/src/lib.rs": "new-ffi"})
    subset = lane.check_source_subset(old, new, owners=True)
    assert set(subset) == {"rust/Cargo.lock", "rust/Cargo.toml", "rust/crates/quantbt-domain/src/lib.rs"}
    with pytest.raises(ValueError): lane.check_source_subset(old, new)
    for changed in (dict(new, **{"rust/Cargo.lock": "changed"}),
                    dict(new, **{"rust/crates/quantbt-domain/src/lib.rs": "changed"}),
                    dict(new, **{"rust/crates/quantbt-domain/src/new.rs": "new"})):
        with pytest.raises(ValueError): lane.check_source_subset(old, changed, owners=True)


@pytest.mark.parametrize("mutation", (None, "log", "status", "source", "command", "count", "pins"))
def test_reused_unit_receipts_authenticate_logs_source_and_population(tmp_path, mutation):
    out = tmp_path / "commands/rust-owners"
    out.mkdir(parents=True)
    (out / "command.log").write_text("test result: ok. 82 passed; 0 failed; 0 ignored;\n")
    lane.q.save(out / "rust-pins.json", {"rust/Cargo.lock": "a" * 64})
    row = dict(status="PASS", exit_code=0, source_unchanged=True, command=["synthetic-rust-unit"],
        log_sha256=lane.q.digest(out / "command.log"), rust_pins_sha256=lane.q.digest(out / "rust-pins.json"),
        result=dict(passed=82, failed=0, ignored=0, named_witnesses=[]))
    if mutation == "log": (out / "command.log").write_text("test result: ok. 83 passed; 0 failed; 0 ignored;\n")
    elif mutation == "status": row["status"] = "FAIL_RETAINED"
    elif mutation == "source": row["source_unchanged"] = False
    elif mutation == "command": row["command"] = ["different-command"]
    elif mutation == "count": row["result"]["passed"] = 81
    elif mutation == "pins": row["rust_pins_sha256"] = "f" * 64
    lane.q.save(out / "receipt.json", row)
    if mutation is None:
        pins, text = lane.authenticated_rust(tmp_path, "rust-owners", ["synthetic-rust-unit"], 82)
        assert pins == {"rust/Cargo.lock": "a" * 64} and "82 passed" in text
    else:
        with pytest.raises(ValueError): lane.authenticated_rust(tmp_path, "rust-owners", ["synthetic-rust-unit"], 82)


def test_active_dependencies_extend_previous_roots_with_maturin_frontend(tmp_path, monkeypatch):
    from tools.q121_runtime import legacy167_native_bridge_lane as previous
    module, metadata = tmp_path / "frontend.py", tmp_path / "METADATA"
    module.write_text("# synthetic frontend\n")
    metadata.write_text("Version: 1.0\nRequires-Dist: packaging>=1\n")
    monkeypatch.setattr(previous, "python_dependencies", lambda: dict(pins={"/existing/dep": "old"},
        versions={name: "1" for name in ("numpy", "pytest", "numba", "pandas")}))
    monkeypatch.setattr(lane, "distribution", lambda name: NS(version="1.0", files=[Path(module.name), Path(metadata.name)],
        requires=["packaging>=1"], locate_file=lambda name: tmp_path / name))
    value = lane.python_dependencies()
    assert {"numpy", "pytest", "numba", "pandas", "maturin"} == set(value["versions"])
    assert value["pins"][str(module)] == lane.q.digest(module)
    assert value["pins"][str(metadata)] == lane.q.digest(metadata)
    assert value["maturin_requirements"] == ["packaging>=1"]


def test_sequential_prefix_complete_slot_census_and_receipt_custody(tmp_path):
    context = context_at(tmp_path)
    prefix(context, "reconcile")
    rows = runner.prerequisites(context, "reconcile")
    assert sum(entry["financial_attempt_slots_debited"] for _, entry, _ in rows) == 12
    assert sum(entry["execution_crossings_debited"] for _, entry, _ in rows) == 8
    with pytest.raises(ValueError, match="prefix"): runner.prerequisites(context, "control-direct-score")
    (context.lane / "commands/stage/command.log").write_text("drift\n")
    with pytest.raises(ValueError, match="evidence drift"): runner.spent(context)


@pytest.mark.parametrize("failure", ("pending", "failed", "out-of-order"))
def test_failed_or_nonterminal_commands_stop_without_retry(tmp_path, failure):
    context = context_at(tmp_path)
    if failure == "pending":
        out = context.lane / "commands/pure"
        out.mkdir(parents=True)
        assert runner.ledger(context, ignore_empty="pure") == []
        lane.q.save(out / "entry.json", {})
    elif failure == "failed": terminal(context, "pure", status="FAIL_RETAINED")
    else: terminal(context, "architecture")
    with pytest.raises(ValueError): runner.prerequisites(context, "native-build")
    assert not (context.lane / "commands/native-build").exists()
    if failure == "failed": assert runner.spent(context, permit_failure=True) == 1


def test_source_subtotal_total_debit_control_reserve_and_build_limits(tmp_path, monkeypatch):
    context = context_at(tmp_path)
    terminal(context, "pure", seconds=580)
    monkeypatch.setattr(runner.time, "time", lambda: 1000)
    sealed = dict(deadline=10000)
    assert runner.source_allowance(context) == runner.available(context, "architecture", sealed) == 20
    assert runner.available(context, "native-build", sealed) == 900
    assert runner.available(context, "control-direct-score", sealed) == 120
    terminal(context, "architecture", seconds=600)
    terminal(context, "native-build", seconds=590)
    assert runner.available(context, "control-direct-score", sealed) == 0
    assert runner.available(context, "stage", dict(deadline=1029)) < 0


def mock_resources(context, monkeypatch, *, scratch=0, retained=0, free=None, aggregate=0):
    floor = 5 * 1024**3 + max(0, 3 * 1024**3 - scratch) + max(0, 64 * 1024**2 - retained)
    monkeypatch.setattr(lane.os, "statvfs", lambda _: NS(f_bavail=floor if free is None else free, f_frsize=1, f_favail=10000))
    original = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda path, *a, **kw: "MemAvailable: 524288 kB\n"
        if str(path) == "/proc/meminfo" else original(path, *a, **kw))
    monkeypatch.setattr(lane, "allocated", lambda _: scratch)
    monkeypatch.setattr(lane, "retained_allocation", lambda *a, **kw: retained)
    monkeypatch.setattr(lane, "global_retained", lambda *a, **kw: aggregate)
    return floor


def test_full_disk_forecast_and_local_caps(tmp_path, monkeypatch):
    context = context_at(tmp_path)
    floor = mock_resources(context, monkeypatch)
    assert lane.resources(context, entry=True)["remaining_forecast_bytes"] == 3 * 1024**3 + 64 * 1024**2
    mock_resources(context, monkeypatch, free=floor - 1)
    with pytest.raises(ValueError, match="RESOURCE_GUARD"): lane.resources(context, entry=True)


@pytest.mark.parametrize("scratch,retained", ((3 * 1024**3 + 1, 0), (0, 64 * 1024**2 + 1)))
def test_local_scratch_and_retained_overflow_stop(tmp_path, monkeypatch, scratch, retained):
    context = context_at(tmp_path)
    mock_resources(context, monkeypatch, scratch=scratch, retained=retained)
    with pytest.raises(ValueError, match="RESOURCE_GUARD"): lane.resources(context, entry=True)


def test_global_entry_guard_counts_fresh_total_but_poll_never_rescans_history(tmp_path, monkeypatch):
    context = context_at(tmp_path)
    cap = 5 * 1024**3 // 4
    assert lane.LIMITS["global_retained_bytes"] == cap
    mock_resources(context, monkeypatch, retained=4096, aggregate=cap)
    state = lane.resources(context, entry=True)
    assert state["global_retained_bytes"] == cap and state["global_retained_fresh_scan"] is True
    lane.q.save(context.lane / "seal.json", dict(global_other_retained_bytes=cap - 4096))
    monkeypatch.setattr(lane, "global_retained", lambda *a, **kw: pytest.fail("historical entry scan during polling"))
    poll = lane.resources(context)
    assert poll["global_retained_bytes"] == cap and poll["global_retained_fresh_scan"] is False
    monkeypatch.setattr(lane, "retained_allocation", lambda *a, **kw: 4097)
    with pytest.raises(ValueError, match="GLOBAL_RETAINED_GUARD"): lane.resources(context)
    monkeypatch.setattr(lane, "global_retained", lambda *a, **kw: cap + 1)
    with pytest.raises(ValueError, match="GLOBAL_RETAINED_GUARD"): lane.resources(context, entry=True)


def test_global_inventory_counts_directories_deduplicates_links_and_never_follows(tmp_path):
    context = lane.Context(root=tmp_path)
    roots = [tmp_path / ".maturin" / phase for phase in ("q121-16-6", "q121-16-7", "q121-16-8")]
    for root in roots: root.mkdir(parents=True)
    original = roots[0] / "old.bin"
    original.write_bytes(b"a" * 8192)
    os.link(original, roots[1] / "same.bin")
    external = tmp_path / "external"
    external.mkdir()
    (external / "large.bin").write_bytes(b"b" * 65536)
    (roots[2] / "external-link").symlink_to(external, target_is_directory=True)
    scratch = roots[0] / "old/scratch"
    scratch.mkdir(parents=True)
    (scratch / "ignored.bin").write_bytes(b"c" * 65536)
    context.lane.mkdir(parents=True)
    (context.lane / "new.bin").write_bytes(b"d" * 4096)
    paths = [*roots, original, roots[2] / "external-link", roots[0] / "old",
        roots[1] / "attempt-001", context.lane, context.lane / "new.bin"]
    expected = sum(path.stat(follow_symlinks=False).st_blocks * 512 for path in paths)
    assert lane.global_retained(context) == expected
    current = sum(path.stat().st_blocks * 512 for path in (context.lane, context.lane / "new.bin"))
    assert lane.global_retained(context, exclude_current=True) == expected - current
    with pytest.raises(ValueError, match="non-symlink"): lane.retained_allocation((roots[2] / "external-link",))


def setup_run(context, name, monkeypatch, *, nonzero=False, resource_failure=False):
    prefix(context, name)
    sealed = dict(deadline=lane.DEADLINE, source_pins={"rust/Cargo.lock": "a" * 64})
    lane.q.save(context.lane / "seal.json", sealed)
    monkeypatch.setattr(lane, "verify", lambda _: sealed)
    monkeypatch.setattr(runner.time, "time", lambda: lane.DEADLINE - 3600)
    probes, launches = [], []
    def resource_state(_, *, entry=False):
        probes.append(entry)
        if resource_failure: raise ValueError("synthetic resource failure before dispatch")
        return dict(scratch_bytes=0, global_retained_bytes=4096)
    monkeypatch.setattr(lane, "resources", resource_state)
    monkeypatch.setattr(runner.q, "owned_rss", lambda _: 0)
    @contextmanager
    def owner(*args, **kwargs):
        assert kwargs["phase"] == "Q121-controller-native"
        yield dict(lock_fd=77)
    monkeypatch.setattr(runner, "runtime_owner", owner)
    class Process:
        returncode = 1 if nonzero else 0
        pid = 12345
        def __init__(self, argv, **kwargs):
            intent = json.loads((context.lane / "commands" / name / "entry.json").read_bytes())
            assert intent["financial_attempt_slots_debited"] == lane.max_account_slots(name)
            assert intent["execution_crossings_debited"] == intent["python_financial_calls_authorized"] == 1
            assert kwargs["pass_fds"] == (77,)
            launches.append(argv)
            case = name.removeprefix("control-")
            out = context.lane / "cases" / case
            out.mkdir(parents=True)
            starts = [1, 1, None] if case.startswith("prepared-") else [1]
            work = None if case == "direct-default" else dict(execution_crossings=1,
                records=[dict(execution_crossings=1, native_work=dict(rows=[dict(account_starts=n) for n in starts]))])
            lane.q.save(out / "work.json", work)
            lane.q.save(out / "result.json", dict(status="PASS_EXACT_NATIVE_TARGET_CONTROL", case=case,
                financial_attempt_slots=lane.max_account_slots(case)))
        def poll(self): return self.returncode
        def wait(self, **kwargs): return self.returncode
    monkeypatch.setattr(runner.subprocess, "Popen", Process)
    return probes, launches


@pytest.mark.parametrize("case", ("direct-score", "direct-default", "prepared-cold", "prepared-columns", "public-adaptation-error"))
def test_control_debits_precede_dispatch_and_unknown_starts_are_not_zero(tmp_path, monkeypatch, case):
    context = context_at(tmp_path)
    name = "control-" + case
    probes, launches = setup_run(context, name, monkeypatch)
    row = runner.run(context, name)
    assert row["status"] == "PASS" and len(launches) == 1
    assert row["financial_attempt_slots_debited"] == lane.max_account_slots(case)
    assert row["execution_crossings_debited"] == 1
    assert row["python_financial_calls"] == (None if case == "direct-default" else 1)
    if case.startswith("prepared-"):
        assert row["observed_qualified_native_account_starts"] == 2 and row["observed_native_account_starts"] is None
    elif case == "direct-default": assert row["observed_native_account_starts"] is None
    else: assert row["observed_native_account_starts"] == 1
    assert probes[0] is True and probes[-1] is True and False in probes
    with pytest.raises(ValueError, match="prefix"): runner.run(context, name)
    assert len(launches) == 1


@pytest.mark.parametrize("kind", ("nonzero", "resource", "aggregate-exit"))
def test_failure_retains_debit_available_work_and_stops_successors(tmp_path, monkeypatch, kind):
    context = context_at(tmp_path)
    name = "control-direct-score"
    probes, launches = setup_run(context, name, monkeypatch, nonzero=kind == "nonzero", resource_failure=kind == "resource")
    if kind == "aggregate-exit":
        original = lane.resources
        def state(c, *, entry=False):
            if entry and probes.count(True): raise ValueError("GLOBAL_RETAINED_GUARD")
            return original(c, entry=entry)
        monkeypatch.setattr(lane, "resources", state)
    row = runner.run(context, name)
    assert row["status"] == "FAIL_RETAINED" and row["financial_attempt_slots_debited"] == 1
    assert row["python_financial_calls"] == (None if kind == "resource" else 1)
    assert len(launches) == (0 if kind == "resource" else 1)
    with pytest.raises(ValueError, match="failure retained"): runner.run(context, "control-direct-compact")
    assert runner.spent(context, permit_failure=True) >= len(lane.ORDER[:lane.ORDER.index(name)])


def test_worker_custody_requires_registered_parent_entry_and_source_seal(tmp_path, monkeypatch):
    context = context_at(tmp_path)
    monkeypatch.setattr(lane, "verify", lambda _: dict(deadline=lane.DEADLINE))
    monkeypatch.setattr(lane.time, "time", lambda: lane.DEADLINE - 1000)
    lane.q.save(context.lane / "seal.json", {})
    name = "stage"
    out = context.lane / "commands" / name
    out.mkdir(parents=True)
    lane.q.save(out / "entry.json", dict(command=context.command(name),
        source_seal_sha256=lane.q.digest(context.lane / "seal.json"), financial_attempt_slots_debited=0,
        execution_crossings_debited=0, python_financial_calls_authorized=0))
    owner = context.root / ".maturin/q121-runtime-owner.lock"
    lane.q.save(owner, dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name)))
    assert lane.authorize_worker(context, name)["deadline"] == lane.DEADLINE
    lane.q.save(out / "receipt.json", dict(status="PASS"))
    with pytest.raises(ValueError, match="live registered"): lane.authorize_worker(context, name)


def test_pure_uses_controller_and_retains_original_receipt_plus_cold_custody(tmp_path, monkeypatch):
    from tools.q121_runtime.controller_native import run as controller
    context = context_at(tmp_path)
    saved_order = controller.ORDER
    def execute(name, actual_context):
        assert name == "pure" and actual_context is context and controller.ORDER == lane.ORDER
        assert controller.available_seconds(context) == 180
        out = context.lane / "commands/pure"
        out.mkdir(parents=True)
        lane.q.save(out / "entry.json", dict(command=context.command(name), python_financial_calls_authorized=0))
        row = dict(status="PASS", command=context.command(name), wall_seconds=1, source_unchanged=True,
                   stop_reason=None, python_financial_calls=0)
        lane.q.save(out / "receipt.json", row)
        return row
    monkeypatch.setattr(controller, "run", execute)
    monkeypatch.setattr(runner, "command_result", lambda *args: ({}, {}))
    monkeypatch.setattr(lane, "resources", lambda *args, **kwargs: dict(global_retained_bytes=0))
    row = runner.run_pure(context, 180)
    assert row["status"] == "PASS" and controller.ORDER == saved_order
    raw = json.loads((context.lane / "commands/pure/receipt.json").read_bytes())
    assert "controller_receipt_sha256" not in raw
    assert runner.spent(context) == 1
