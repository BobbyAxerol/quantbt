import importlib
import json

import pytest

from tools.q121_runtime import stage2164_guard as runner
from tools.q121_runtime import stage2164_pure as old_child
from tools.q121_runtime import stage2164_closeout as old_closeout
from tools.q121_runtime import stage3164_guard as guard
from tools.q121_runtime import stage3164_pure as child
from tools.q121_runtime import stage3164_closeout as closeout


def grant():
    return dict(guard.LIMITS, schema="quantbt.q121164.stage3_pure_admission.v1",
        status="OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY", families=list(guard.FAMILIES),
        allowed_roles=list(guard.ROLES), evidence_root=str(guard.LANE.relative_to(guard.ROOT)),
        scratch_roots=[str(guard.SCRATCH.relative_to(guard.ROOT))],
        maximum_native_sessions=0, maximum_native_restorations=0,
        maximum_network_requests=0, maximum_builds=0,
        minimum_disk_reserve_bytes=5 * 1024**3, incremental_peak_forecast_bytes=512 * 1024**2,
        minimum_available_ram_bytes=512 * 1024**2, minimum_free_inodes=10000)


def preserve_configuration(monkeypatch):
    for name in guard.bindings():
        monkeypatch.setattr(runner, name, getattr(runner, name))
    monkeypatch.setattr(old_child, "validate_entry", old_child.validate_entry)
    monkeypatch.setattr(old_child.base, "COLD_BACKENDS", old_child.base.COLD_BACKENDS)
    monkeypatch.setattr(old_closeout, "gate", old_closeout.gate)
    monkeypatch.setattr(old_closeout, "READBACK_PASS", old_closeout.READBACK_PASS)


def test_exact_public_families_and_pure_budget():
    approved = grant()
    assert guard.validate_grant(approved) is approved
    assert approved["families"] == ["calendar_spread", "portfolio"]
    assert guard.LANE.name == "stage3-pure"
    assert guard.SCRATCH.name == "stage3-pure-pytest"


@pytest.mark.parametrize("key,value", [
    ("families", ["calendar_spread", "shared_account_portfolio"]),
    ("allowed_roles", ["tests", "preflight", "finance"]),
    ("maximum_total_seconds", 601), ("maximum_workers", 2), ("numeric_threads", 2),
    ("maximum_rss_bytes", 2 * 1024**3 + 1), ("maximum_scratch_bytes", 64 * 1024**2 + 1),
    ("maximum_entire_phase_retained_bytes", 128 * 1024**2 + 1),
    ("incremental_retained_forecast_bytes", 16 * 1024**2 + 1),
    ("maximum_native_sessions", 1), ("maximum_native_restorations", 1),
    ("maximum_network_requests", True), ("maximum_builds", 1),
    ("maximum_workers", True), ("minimum_available_ram_bytes", 1),
    ("minimum_disk_reserve_bytes", 5 * 1024**3 - 1),
    ("incremental_peak_forecast_bytes", 512 * 1024**2 - 1),
    ("minimum_free_inodes", 9999), ("scratch_roots", ["/tmp/unregistered"]),
])
def test_rejects_unapproved_scope_or_resource_change(key, value):
    with pytest.raises(ValueError):
        guard.validate_grant(grant() | {key: value})


def test_imports_leave_shared_stage2_defaults_untouched():
    before = {name: getattr(runner, name) for name in guard.bindings()}
    assert old_closeout.READBACK_PASS == "PASS_STAGE2_PURE_LOCAL_NOT_FINANCIAL"
    old = (old_child.validate_entry, old_closeout.gate, old_closeout.q, old_closeout.READBACK_PASS)
    for module in (guard, child, closeout):
        importlib.reload(module)
    assert {name: getattr(runner, name) for name in guard.bindings()} == before
    assert (old_child.validate_entry, old_closeout.gate, old_closeout.q, old_closeout.READBACK_PASS) == old


def test_explicit_configuration_reuses_runner_and_one_thread_environment(monkeypatch):
    preserve_configuration(monkeypatch)
    assert guard.configure() is runner
    assert runner.run.__module__ == "tools.q121_runtime.stage2164_guard"
    assert runner.CHILD_MODULE == "tools.q121_runtime.stage3164_pure"
    assert runner.PREFLIGHT_PASS == guard.PREFLIGHT_PASS
    env = runner.environment()
    assert env[guard.OWNER_ENV] == "APPROVED_SERIAL_GUARD"
    assert "Q121_STAGE2_PURE_OWNER" not in env
    assert env["PYTHONPATH"] == str(guard.ROOT / "src")
    assert all(env[key] == "1" for key in (
        "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS", "RAYON_NUM_THREADS"))


def test_roster_adds_only_explicit_affected_stage2_test(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    folder = tmp_path / "tests/tools"
    folder.mkdir(parents=True)
    for name in ("test_stage3164_guard.py", "test_stage3164_facts.py",
                 "test_stage2164_guard.py", "test_stage2164_native.py"):
        (folder / name).touch()
    assert guard.roster() == ["tests/tools/test_stage2164_guard.py",
        "tests/tools/test_stage3164_facts.py", "tests/tools/test_stage3164_guard.py"]
    (folder / "test_stage3164_facts.py").unlink()
    (folder / "test_stage3164_guard.py").unlink()
    with pytest.raises(ValueError, match="nonempty"):
        guard.roster()


def test_roster_rejects_symlink_instead_of_following_it(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    folder = tmp_path / "tests/tools"
    folder.mkdir(parents=True)
    target = tmp_path / "elsewhere.py"
    target.touch()
    (folder / "test_stage3164_escape.py").symlink_to(target)
    with pytest.raises(ValueError, match="unsafe"):
        guard.roster()


def test_source_pins_extend_shared_sources_and_both_pure_document_sets(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(guard, "ADMISSION", guard.DOCS / "stage3_pure_admission.json")
    monkeypatch.setattr(guard, "PROPOSAL", guard.DOCS / "STAGE3_PURE_PROPOSAL.md")
    monkeypatch.setattr(guard, "INVENTORY", guard.DOCS / "STAGE3_PURE_INVENTORY.md")
    guard.DOCS.mkdir()
    for name in ("stage3_pure_admission.json", "STAGE3_PURE_PROPOSAL.md", "STAGE3_PURE_INVENTORY.md",
                 "stage2_pure_admission.json", "STAGE2_PURE_PROPOSAL.md", "STAGE2_PURE_INVENTORY.md"):
        (guard.DOCS / name).write_text("retained " + name)
    monkeypatch.setattr(guard.shared, "source_pins", lambda: {"shared-source.py": "a" * 64})
    pins = guard.source_pins()
    assert len(pins) == 7 and pins["shared-source.py"] == "a" * 64
    assert pins["docs/stage3_pure_admission.json"] == guard.q.digest(guard.ADMISSION)
    assert pins["docs/STAGE2_PURE_PROPOSAL.md"] == guard.q.digest(guard.DOCS / "STAGE2_PURE_PROPOSAL.md")


def predecessor_fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "PARENT", tmp_path / "retained")
    monkeypatch.setattr(guard, "DOCS", tmp_path / "docs")
    lane = guard.PARENT / "stage2-native"
    folder = lane / "native-session-intents"
    folder.mkdir(parents=True)
    guard.DOCS.mkdir()
    for i in range(1, 9):
        (folder / f"{i:02}.json").write_text(json.dumps({"ordinal": i}))
    failed = lane / "commands/pair-base-family/receipt.json"
    failed.parent.mkdir(parents=True)
    failed.write_text(json.dumps({"status": "FAIL_RETAINED"}))
    pin = {str(failed.relative_to(tmp_path)): guard.q.digest(failed)}
    documents = {}
    for name in ("stage2_native_recovery.json", "stage2_native_recovery_v2.json"):
        path = guard.DOCS / name
        path.write_text(json.dumps(dict(protected_pins=pin)))
        documents[str(path.relative_to(tmp_path))] = guard.q.digest(path)
    cold_path = lane / "commands/readback-final-01/cold.json"
    cold_path.parent.mkdir(parents=True)
    cold_path.write_text(json.dumps(dict(status=guard.predecessor.READBACK_PASS, pins=pin)))
    receipt = dict(status="PASS", output_sha256={"cold.json": guard.q.digest(cold_path)},
                   native_intents={p.name: guard.q.digest(p) for p in sorted(folder.iterdir())})
    cold_path.with_name("receipt.json").write_text(json.dumps(receipt))
    metadata = lane / "metadata-02/receipt.json"
    metadata.parent.mkdir()
    metadata.write_text(json.dumps(dict(status="PASS_BOUNDED_STAGE2_LOCAL_CLOSEOUT",
        cold_witness_sha256=guard.q.digest(cold_path), native_sessions_spent=8,
        full_cold_cases=8, cold_output_pins=1, documents=documents)))
    monkeypatch.setattr(guard.predecessor, "financial_custody", lambda: {"older": {"pin": "b" * 64}})
    return lane, failed, metadata


def test_custody_extends_predecessors_and_preserves_failed_receipts(tmp_path, monkeypatch):
    lane, failed, metadata = predecessor_fixture(tmp_path, monkeypatch)
    pins = guard.custody()
    assert pins["older"] == {"pin": "b" * 64}
    assert len(pins["stage2-native-intents"]) == 8
    assert pins["stage2-native"][str(failed.relative_to(tmp_path))] == guard.q.digest(failed)
    assert pins["stage2-native-metadata02"] == {str(metadata.relative_to(tmp_path)): guard.q.digest(metadata)}
    assert json.loads(failed.read_bytes())["status"] == "FAIL_RETAINED"
    failed.write_text(json.dumps({"status": "PASS"}))
    with pytest.raises(ValueError, match="cold output changed"):
        guard.custody()


def test_custody_rejects_intent_loss_and_native_staging(tmp_path, monkeypatch):
    lane, failed, metadata = predecessor_fixture(tmp_path, monkeypatch)
    staging = guard.PARENT / "scratch/observation-v2-import"
    staging.mkdir(parents=True)
    with pytest.raises(ValueError, match="staging must remain absent"):
        guard.custody()
    staging.rmdir()
    (lane / "native-session-intents/08.json").unlink()
    with pytest.raises(ValueError, match="eight previous Stage2 intents"):
        guard.custody()


@pytest.mark.parametrize("role", ["tests", "preflight"])
def test_child_accepts_stage3_and_the_one_affected_test(role):
    roster = ["tests/tools/test_stage2164_guard.py", "tests/tools/test_stage3164_guard.py"]
    entry = dict(role=role, financial_execution="NOT_AUTHORIZED", test_roster=roster)
    assert child.validate_entry(entry) is roster


@pytest.mark.parametrize("roster", [
    [], ["tests/tools/test_stage2164_guard.py"], ["tests/tools/test_stage2164_other.py"],
    ["tests/tools/../tools/test_stage3164_guard.py"], ["./tests/tools/test_stage3164_guard.py"],
    ["tests/tools/test_stage3164_guard.py", "tests/tools/test_stage3164_guard.py"],
    ["tests/tools/test_stage3164_guard.py", "tests/tools/test_stage2164_guard.py"],
    ["tests/tools/test_stage3164_guard.py", 1], "tests/tools/test_stage3164_guard.py",
])
def test_child_rejects_noncanonical_or_unregistered_rosters(roster):
    with pytest.raises(ValueError):
        child.validate_entry(dict(role="tests", financial_execution="NOT_AUTHORIZED", test_roster=roster))


@pytest.mark.parametrize("change", [{"role": "finance"}, {"financial_execution": "AUTHORIZED"}])
def test_child_rejects_financial_roles_or_authority(change):
    entry = dict(role="tests", financial_execution="NOT_AUTHORIZED",
                 test_roster=["tests/tools/test_stage3164_guard.py"])
    with pytest.raises(ValueError):
        child.validate_entry(entry | change)


def test_child_configuration_permits_only_two_cold_backend_modules(monkeypatch):
    preserve_configuration(monkeypatch)
    validator = old_child.validate_entry
    child.configure()
    assert old_child.validate_entry is validator
    old_entry = dict(role="tests", financial_execution="NOT_AUTHORIZED",
                     test_roster=["tests/tools/test_stage2164_guard.py"])
    assert old_child.validate_entry(old_entry) == old_entry["test_roster"]
    assert old_child.base.COLD_BACKENDS == {"quantbt.backends",
        "quantbt.backends.financial_family_adapter", "quantbt.backends.financial_observations"}
    for name in ("quantbt_native", "_quantbt_native", "quantbt.endpoint",
                 "quantbt.backends.native_financial", "quantbt.engines.financial"):
        boundary = old_child.base.PureBoundary()
        with pytest.raises(old_child.base.PureViolation):
            boundary.find_spec(name)
        assert boundary.report()["status"] == "FAIL_RETAINED"


def test_tests_execute_keeps_pytest_pure_and_uses_exact_roster_without_launch(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setenv("TMPDIR", str(tmp_path / "scratch"))
    monkeypatch.setattr(pytest, "main", lambda args: seen.append(args) or 0)
    entry = dict(role="tests", financial_execution="NOT_AUTHORIZED",
                 test_roster=["tests/tools/test_stage3164_guard.py"])
    assert child.execute(entry, tmp_path) == 0
    assert seen == [["-q", "--noconftest", "-p", "no:cacheprovider",
        "--basetemp=" + str(tmp_path / "scratch" / tmp_path.name),
        "--junitxml=" + str(tmp_path / "junit.xml"), *entry["test_roster"]]]


def test_closeout_configures_existing_cleanup_and_readback(monkeypatch):
    preserve_configuration(monkeypatch)
    writer = old_closeout.q
    save = old_closeout.q.save
    closeout.configure()
    assert old_closeout.gate is runner
    assert old_closeout.gate.LANE == guard.LANE
    assert old_closeout.q is writer and old_closeout.q.save is save
    assert old_closeout.READBACK_PASS == closeout.READBACK_PASS == "PASS_STAGE3_PURE_LOCAL_NOT_FINANCIAL"
    cleanup_result = {"status": "PASS_EXACT_HOST_CLEANUP"}
    monkeypatch.setattr(old_closeout, "cleanup", lambda: cleanup_result)
    assert closeout.cleanup() is cleanup_result
    readback_result = {"status": old_closeout.READBACK_PASS, "requests": 4}
    monkeypatch.setattr(old_closeout, "readback", lambda: readback_result)
    assert closeout.readback() is readback_result
    assert readback_result["status"] == "PASS_STAGE3_PURE_LOCAL_NOT_FINANCIAL"


def test_closeout_never_upgrades_a_failure_or_cleanup_status(monkeypatch):
    preserve_configuration(monkeypatch)
    closeout.configure()
    for action, status in (("readback", "FAIL_RETAINED"), ("cleanup", "PASS_EXACT_HOST_CLEANUP")):
        result = dict(status=status, seconds=2.0)
        monkeypatch.setattr(old_closeout, action, lambda: result)
        assert getattr(closeout, action)() is result
        assert result["status"] == status


@pytest.mark.parametrize("action", ["cleanup", "readback"])
def test_closeout_requires_exact_configured_label(monkeypatch, action):
    preserve_configuration(monkeypatch)
    closeout.configure()
    monkeypatch.setattr(old_closeout, "READBACK_PASS", "PASS_STAGE2_PURE_LOCAL_NOT_FINANCIAL")
    monkeypatch.setattr(old_closeout, action, lambda: pytest.fail("must not execute with wrong label"))
    with pytest.raises(ValueError, match="explicit fresh Stage3"):
        getattr(closeout, action)()


@pytest.mark.parametrize("action", ["cleanup", "readback"])
def test_closeout_rejects_unconfigured_shared_lane_without_touching_evidence(monkeypatch, action):
    preserve_configuration(monkeypatch)
    monkeypatch.setattr(runner, "LANE", guard.PARENT / "stage2-pure")
    monkeypatch.setattr(old_closeout, action, lambda: pytest.fail("must not execute shared closeout"))
    with pytest.raises(ValueError, match="explicit fresh Stage3"):
        getattr(closeout, action)()
