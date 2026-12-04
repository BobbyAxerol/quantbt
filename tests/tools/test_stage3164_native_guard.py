"""Synthetic wrapper witnesses only; no real child, restore or native session."""
import json
import math
from types import SimpleNamespace

import pytest

from tools.q121_runtime import stage3164_native_guard as guard
from tools.q121_runtime import stage3164_native_prepare as prepare


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def grant():
    return dict(guard.LIMITS, schema="quantbt.q121164.stage3_native_admission.v1",
        status="OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS", maximum_workers=1,
        numeric_threads=1, maximum_network_requests=0, maximum_builds=0,
        read_only_diagnosis_charge_seconds=5, minimum_disk_reserve_bytes=5 * 1024**3,
        incremental_peak_forecast_bytes=512 * 1024**2, minimum_available_ram_bytes=512 * 1024**2,
        minimum_free_inodes=10000, families=list(guard.FAMILIES), scenarios=list(guard.SCENARIOS),
        facades=list(guard.FACADES), allowed_roles=list(guard.ROLES),
        evidence_root=str(guard.LANE.relative_to(guard.ROOT)),
        scratch_roots=[str(path.relative_to(guard.ROOT)) for path in (guard.SCRATCH, guard.TARGET)],
        native_candidate=str((guard.PARENT / "native-candidate-observation-v2.json").relative_to(guard.ROOT)),
        pure_gate=str(guard.PURE_GATE.relative_to(guard.ROOT)), pure_gate_sha256=guard.PURE_GATE_SHA256,
        pure_closeout=str(guard.PURE_CLOSEOUT.relative_to(guard.ROOT)),
        pure_closeout_sha256=guard.PURE_CLOSEOUT_SHA256,
        native_wheel_sha256="a" * 64, native_extension_sha256="b" * 64)


@pytest.fixture(autouse=True)
def no_real_commands(monkeypatch):
    def denied(*_args, **_kwargs):
        raise AssertionError("wrapper tests must never launch children or financial sessions")
    monkeypatch.setattr(guard.shared.subprocess, "Popen", denied)
    monkeypatch.setattr(guard.shared.subprocess, "check_output", denied)


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    parent = tmp_path / "attempt"
    docs = tmp_path / "docs"
    for name, value in dict(ROOT=tmp_path, PARENT=parent, LANE=parent / "stage3-native",
            SCRATCH=parent / "scratch/stage3-native-pytest", TARGET=parent / "scratch/observation-v2-import",
            DOCS=docs, ADMISSION=docs / "stage3_native_admission.json",
            PROPOSAL=docs / "STAGE3_NATIVE_ADMISSION.md", INVENTORY=docs / "STAGE3_NATIVE_INVENTORY.md",
            PURE_GATE=parent / "stage3-pure/commands/preflight-02/gate.json",
            PURE_CLOSEOUT=parent / "stage3-pure/docs-final-01/receipt.json").items():
        monkeypatch.setattr(guard, name, value)
    save(guard.ADMISSION, grant())
    return tmp_path


def preserve_configuration(monkeypatch):
    for name in guard.bindings():
        monkeypatch.setattr(guard.shared, name, getattr(guard.shared, name))


def test_exact_predecessor_seals_and_bounded_native_scope():
    approved = grant()
    assert guard.validate_grant(approved) is approved
    assert guard.FAMILIES == ("calendar_spread", "portfolio")
    assert guard.LANE.name == "stage3-native"
    assert guard.SCRATCH.name == "stage3-native-pytest"
    assert guard.PURE_GATE_SHA256 == "d4da3f2648c63ea04e138a3c7f517e428823b419f6f25cc4d2dbb9cd1b112646"
    assert guard.PURE_CLOSEOUT_SHA256 == "1064cb8c1a79da194cca34ca02592c9efc1c11281c28ea6e7b303461dfc776f5"


@pytest.mark.parametrize("key,value", [
    ("schema", "other"), ("status", "PROPOSED"), ("maximum_native_sessions", 9),
    ("maximum_run_seconds", 121), ("maximum_total_seconds", 1201), ("maximum_total_seconds", math.inf),
    ("maximum_workers", 2), ("numeric_threads", True), ("maximum_builds", 1),
    ("maximum_network_requests", True), ("read_only_diagnosis_charge_seconds", 0),
    ("maximum_rss_bytes", 2 * 1024**3 + 1), ("maximum_scratch_bytes", 64 * 1024**2 + 1),
    ("maximum_entire_phase_retained_bytes", 128 * 1024**2 + 1),
    ("incremental_retained_forecast_bytes", 32 * 1024**2 + 1),
    ("minimum_disk_reserve_bytes", 5 * 1024**3 - 1),
    ("incremental_peak_forecast_bytes", 512 * 1024**2 - 1),
    ("minimum_available_ram_bytes", 512 * 1024**2 - 1), ("minimum_free_inodes", 9999),
    ("families", ["calendar_spread"]), ("allowed_roles", ["finance"]), ("scratch_roots", []),
    ("pure_gate", "other/gate.json"), ("pure_gate_sha256", "c" * 64),
    ("pure_closeout_sha256", "d" * 64), ("native_extension_sha256", "x" * 64),
])
def test_grant_cannot_expand_redirect_or_replace_approved_seals(key, value):
    with pytest.raises(ValueError):
        guard.validate_grant(grant() | {key: value})


def test_import_does_not_reconfigure_shared_owner_or_restore_native():
    assert guard.shared.LANE.name == "stage1-native"
    assert guard.shared.FAMILIES == ("index_basket", "triangular")
    assert guard.shared.ACTIVE_ROUND == "original"


def test_explicit_configuration_uses_existing_runner_and_strict_hooks(monkeypatch):
    preserve_configuration(monkeypatch)
    run = guard.shared.run
    assert guard.configure() is guard.shared
    assert guard.shared.run is run
    assert guard.shared.ACTIVE_ROUND == "stage3"
    assert guard.shared.LANE == guard.LANE
    assert guard.shared.financial_custody is guard.financial_custody
    assert guard.shared.finance_command_accepted is guard.finance_command_accepted
    assert guard.shared.finance_case_accepted is guard.finance_case_accepted
    assert guard.shared.readback_accepted is guard.readback_accepted


@pytest.mark.parametrize("role", guard.ROLES)
def test_fixed_commands_and_scrubbed_single_thread_environment(role, tmp_path, monkeypatch):
    preserve_configuration(monkeypatch)
    guard.configure()
    monkeypatch.setenv("PYTHONPATH", "/unsafe/native")
    monkeypatch.setenv("PYTEST_PLUGINS", "unsafe")
    monkeypatch.setenv("Q121_STAGE2_NATIVE_OWNER", "forged")
    monkeypatch.setenv("QUANTBT_REPAIR_NATIVE_SHA256", "forged")
    out = tmp_path / "fresh"
    command = guard.command_for(role, "calendar_spread", "adverse", "generic", out)
    assert command[:4] == [guard.shared.PYTHON, "-B", "-s", "-m"]
    module = {"tests": "stage3164_native_prepare", "preflight": "stage3164_native_prepare",
        "restore": "observation164_candidate", "finance": "stage3164_native_execute",
        "readback": "stage3164_native_readback"}[role]
    assert command[4] == "tools.q121_runtime." + module
    assert not {"pip", "build", "maturin", "cargo", "retry", "recovery"} & set(command)
    env = guard.environment(role, out)
    assert env[guard.OWNER_ENV] == "APPROVED_SERIAL_GUARD"
    assert env["TMPDIR"] == str(guard.SCRATCH)
    assert env["Q121_SPOT_NATIVE_ENTRY"] == str(out / "entry.json")
    expected = str(guard.ROOT / "src")
    if role in ("finance", "readback"):
        expected = str(guard.TARGET) + guard.os.pathsep + expected
    assert env["PYTHONPATH"] == expected
    assert not {"PYTEST_PLUGINS", "Q121_STAGE2_NATIVE_OWNER", "QUANTBT_REPAIR_NATIVE_SHA256"} & env.keys()
    assert env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == env["PYTHONDONTWRITEBYTECODE"] == "1"
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMBA_NUM_THREADS", "RAYON_NUM_THREADS", "ARROW_NUM_THREADS"):
        assert env[name] == "1"


@pytest.mark.parametrize("role", ["build", "network", "retry", "recovery", "optimizer"])
def test_unregistered_roles_never_get_commands(role, tmp_path):
    with pytest.raises(ValueError):
        guard.command_for(role, None, None, None, tmp_path)
    with pytest.raises(ValueError):
        guard.environment(role)


def test_native_roster_requires_all_actual_shaped_tests_and_keeps_affected_coverage(sandbox):
    folder = sandbox / "tests/tools"
    folder.mkdir(parents=True)
    names = [name + ".py" for name in guard.REQUIRED_TESTS]
    names += ["test_stage3164_native_guard.py", *guard.AFFECTED_TESTS, "test_stage2164_native_guard.py"]
    for name in names:
        (folder / name).write_text("# fixture, never executed\n")
    assert guard.roster() == sorted("tests/tools/" + name for name in names)
    (folder / (guard.REQUIRED_TESTS[0] + ".py")).unlink()
    with pytest.raises(ValueError, match="complete Stage3"):
        guard.roster()


def test_roster_rejects_symlink_before_following_it(sandbox):
    folder = sandbox / "tests/tools"
    folder.mkdir(parents=True)
    for name in (*guard.REQUIRED_TESTS, "test_spot164_native_guard", "test_stage2164_guard"):
        (folder / (name + ".py")).write_text("# fixture\n")
    (folder / "test_stage3164_alias.py").symlink_to(folder / (guard.REQUIRED_TESTS[0] + ".py"))
    with pytest.raises(ValueError, match="symlink"):
        guard.roster()


def test_source_pins_preserve_default_and_pure_admissions_without_old_tool_equality(sandbox, monkeypatch):
    monkeypatch.setattr(guard, "_SOURCE", lambda: {"tools/current.py": "a" * 64})
    for name in ("_OLD_ADMISSION",):
        path = sandbox / (name + ".json")
        save(path, {"old": name})
        monkeypatch.setattr(guard, name, path)
    for name in ("ADMISSION", "PROPOSAL", "INVENTORY"):
        path = sandbox / ("pure-" + name)
        save(path, {"old_pure": name})
        monkeypatch.setattr(guard.predecessor, name, path)
    for path in (guard.PROPOSAL, guard.INVENTORY):
        save(path, {"new": path.name})
    pins = guard.source_pins()
    assert len(pins) == 8 and pins["tools/current.py"] == "a" * 64
    assert str(guard.ADMISSION.relative_to(sandbox)) in pins


def pure_receipts(monkeypatch):
    rows = [dict(family=f, scenario=s) for f in guard.FAMILIES for s in guard.SCENARIOS]
    zero = dict(new_native_sessions=0, native_imports=0, native_restorations=0, builds=0, network_requests=0)
    save(guard.PURE_GATE, dict(schema="quantbt.q121164.stage3_pure_gate.v1",
        status=guard.predecessor.PREFLIGHT_PASS, requests=rows, **zero))
    save(guard.PURE_CLOSEOUT, dict(status=guard.PURE_CLOSEOUT_PASS,
        source_pins_sha256="old_tool_pins_not_current_qualification", **zero))
    monkeypatch.setattr(guard, "PURE_GATE_SHA256", guard.q.digest(guard.PURE_GATE))
    monkeypatch.setattr(guard, "PURE_CLOSEOUT_SHA256", guard.q.digest(guard.PURE_CLOSEOUT))
    save(guard.ADMISSION, grant())


def test_original_gate_uses_exact_historical_seals_not_current_tools(sandbox, monkeypatch):
    pure_receipts(monkeypatch)
    path, gate = guard.original_pure_gate()
    assert path == guard.PURE_GATE and len(gate["requests"]) == 4
    save(guard.PURE_CLOSEOUT, {"status": guard.PURE_CLOSEOUT_PASS, "changed": True})
    with pytest.raises(ValueError, match="pure seal changed"):
        guard.original_pure_gate()


def test_custody_keeps_entire_original_pure_tree_including_failed_receipts(sandbox, monkeypatch):
    pure_receipts(monkeypatch)
    seen = []
    def previous(**kwargs):
        seen.append(kwargs)
        return {"all-predecessors": {"old-failure.json": "a" * 64}}
    monkeypatch.setattr(guard.predecessor, "custody", previous)
    failed = guard.PARENT / "stage3-pure/commands/tests-01/receipt.json"
    save(failed, {"status": "FAIL_RETAINED"})
    pins = guard.financial_custody()
    assert seen == [{}]
    assert pins["all-predecessors"] == {"old-failure.json": "a" * 64}
    assert pins["stage3-pure"][str(failed.relative_to(sandbox))] == guard.q.digest(failed)


def test_staging_permission_requires_exact_artifact_before_predecessor_opt_in(sandbox, monkeypatch):
    pure_receipts(monkeypatch)
    guard.TARGET.mkdir(parents=True)
    seen = []
    monkeypatch.setattr(guard, "source_pins", lambda: {"current": "pins"})
    def candidate(_grant, pins, *, staged):
        assert pins == {"current": "pins"} and staged is True
        seen.append("artifact")
    def previous(**kwargs):
        assert kwargs == {"require_absent_native_staging": False}
        seen.append("custody")
        return {}
    monkeypatch.setattr(guard.shared, "candidate", candidate)
    monkeypatch.setattr(guard.predecessor, "custody", previous)
    guard.financial_custody()
    assert seen == ["artifact", "custody"]
    def bad_candidate(*_args, **_kwargs):
        raise ValueError("wrong wheel")
    monkeypatch.setattr(guard.shared, "candidate", bad_candidate)
    with pytest.raises(ValueError, match="wrong wheel"):
        guard.financial_custody()
    assert seen == ["artifact", "custody"]


def staging_custody_fixture(sandbox, monkeypatch):
    pure = guard.predecessor
    for key in ("ROOT", "PARENT", "DOCS"):
        monkeypatch.setattr(pure, key, getattr(guard, key))
    monkeypatch.setattr(pure.predecessor, "financial_custody", lambda: {"earlier": {"pin": "a" * 64}})
    lane = guard.PARENT / "stage2-native"
    ledger = lane / "native-session-intents"
    for i in range(1, 9):
        save(ledger / f"{i:02}.json", {"ordinal": i})
    documents = {}
    for name in ("stage2_native_recovery.json", "stage2_native_recovery_v2.json"):
        path = guard.DOCS / name
        save(path, {"protected_pins": {}})
        documents[str(path.relative_to(sandbox))] = guard.q.digest(path)
    cold = lane / "commands/readback-final-01/cold.json"
    save(cold, dict(status=pure.predecessor.READBACK_PASS, pins={}))
    save(cold.with_name("receipt.json"), dict(status="PASS",
        output_sha256={"cold.json": guard.q.digest(cold)},
        native_intents={p.name: guard.q.digest(p) for p in sorted(ledger.iterdir())}))
    save(lane / "metadata-02/receipt.json", dict(status="PASS_BOUNDED_STAGE2_LOCAL_CLOSEOUT",
        cold_witness_sha256=guard.q.digest(cold), native_sessions_spent=8,
        full_cold_cases=8, cold_output_pins=0, documents=documents))
    return pure


def test_predecessor_custody_default_stays_pure_but_explicit_opt_in_permits_only_target(sandbox, monkeypatch):
    pure = staging_custody_fixture(sandbox, monkeypatch)
    before = pure.custody()
    guard.TARGET.mkdir(parents=True)
    with pytest.raises(ValueError, match="staging must remain absent"):
        pure.custody()
    assert pure.custody(require_absent_native_staging=False) == before
    other = guard.PARENT / "scratch/stage2-native-pytest"
    other.mkdir()
    with pytest.raises(ValueError, match="staging must remain absent"):
        pure.custody(require_absent_native_staging=False)
    other.rmdir()
    old_import = sandbox / ".maturin/q121-16-3/attempt-001/scratch/native-import-v5"
    old_import.mkdir(parents=True)
    with pytest.raises(ValueError, match="staging must remain absent"):
        pure.custody(require_absent_native_staging=False)


def test_predecessor_opt_in_never_permits_symlinked_target(sandbox, monkeypatch):
    pure = staging_custody_fixture(sandbox, monkeypatch)
    other = sandbox / "unregistered"
    other.mkdir()
    guard.TARGET.parent.mkdir(parents=True)
    guard.TARGET.symlink_to(other, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        pure.custody(require_absent_native_staging=False)


@pytest.mark.parametrize("value", [0, 1, None, "false"])
def test_predecessor_staging_policy_requires_explicit_boolean(value):
    with pytest.raises(ValueError, match="explicit boolean"):
        guard.predecessor.custody(require_absent_native_staging=value)


def intent(key, ordinal, *, status=None):
    output = guard.LANE / key
    save(output / "receipt.json", dict(status=guard.FINANCE_PASS if status is None else status))
    save(guard.LANE / "native-session-intents" / f"{ordinal:02}.json",
         dict(key=key, output=str(output.relative_to(guard.ROOT))))


def test_session_debit_requires_owner_and_rejects_failure_without_recovery(sandbox, monkeypatch):
    ledger = guard.LANE / "native-session-intents"
    key = guard.case_key("calendar_spread", "base", "family")
    monkeypatch.delenv(guard.OWNER_ENV, raising=False)
    with pytest.raises(ValueError, match="serial owner"):
        guard.admit_session(ledger, key)
    monkeypatch.setenv(guard.OWNER_ENV, "APPROVED_SERIAL_GUARD")
    assert guard.admit_session(ledger, key) == 1
    intent(key, 1, status="FAIL_RETAINED")
    other = guard.case_key("portfolio", "base", "generic")
    with pytest.raises(ValueError, match="incomplete/failed"):
        guard.admit_session(ledger, other)
    save(guard.LANE / key / "receipt.json", {"status": "PASS_RECONCILED_RECOVERY"})
    with pytest.raises(ValueError, match="incomplete/failed"):
        guard.admit_session(ledger, other)
    with pytest.raises(ValueError, match="duplicate"):
        guard.admit_session(ledger, key)


def test_eight_unique_cases_spend_each_slot_once(sandbox, monkeypatch):
    monkeypatch.setenv(guard.OWNER_ENV, "APPROVED_SERIAL_GUARD")
    ledger = guard.LANE / "native-session-intents"
    keys = [guard.case_key(f, s, a) for f in guard.FAMILIES for s in guard.SCENARIOS for a in guard.FACADES]
    for ordinal, key in enumerate(keys, 1):
        assert guard.admit_session(ledger, key) == ordinal
        intent(key, ordinal)
    with pytest.raises(ValueError, match="ceiling"):
        guard.admit_session(ledger, keys[0])


@pytest.mark.parametrize("maximum", [0, 9, True])
def test_child_cannot_expand_ledger_cap(sandbox, monkeypatch, maximum):
    monkeypatch.setenv(guard.OWNER_ENV, "APPROVED_SERIAL_GUARD")
    with pytest.raises(ValueError, match="ceiling"):
        guard.admit_session(guard.LANE / "native-session-intents",
                            guard.case_key("portfolio", "base", "family"), maximum)


def test_child_honors_a_lower_granted_cap(sandbox, monkeypatch):
    monkeypatch.setenv(guard.OWNER_ENV, "APPROVED_SERIAL_GUARD")
    save(guard.ADMISSION, grant() | {"maximum_native_sessions": 1})
    key = guard.case_key("portfolio", "base", "family")
    intent(key, 1)
    with pytest.raises(ValueError, match="ceiling"):
        guard.admit_session(guard.LANE / "native-session-intents", guard.case_key("portfolio", "base", "generic"))


def test_shared_acceptance_defaults_remain_strictly_success_only(sandbox, monkeypatch):
    out = guard.LANE / "commands/finance-01"
    pins = {"current": "source"}
    save(out / "source-pins.json", pins)
    entry = dict(role="finance", admission_sha256=guard.q.digest(guard.ADMISSION))
    receipt = dict(status="PASS", source_unchanged=True, financial_intents_unchanged=True,
        roster_unchanged=True, source_pins_sha256=guard.q.digest(out / "source-pins.json"))
    assert guard.finance_command_accepted(out, entry, receipt, pins)
    for status in ("FAIL_RETAINED", "PASS_RECONCILED_RECOVERY"):
        assert not guard.finance_command_accepted(out, entry, receipt | {"status": status}, pins)
    assert not guard.finance_command_accepted(out, entry, receipt, {"different": "source"})
    save(out / "cold.json", {"status": "STOPPED_SCOPE_RECONCILED_NOT_ACCEPTED"})
    assert guard.readback_accepted(out) is False
    save(out / "cold.json", {"status": guard.READBACK_PASS})
    assert guard.readback_accepted(out) is True


def test_diagnosis_and_all_external_costs_remain_additive_including_failures(sandbox):
    save(guard.LANE / "cleanup-01/receipt.json", dict(status="FAIL_RETAINED", seconds=2.5))
    save(guard.LANE / "metadata-01/receipt.json", dict(status="PASS", seconds=1.25))
    assert guard.inherited_seconds(grant()) == guard.inherited_seconds(None) == 8.75


@pytest.mark.parametrize("value", [True, -1, "1", math.nan, math.inf, None])
def test_unknown_external_cost_never_resets_budget(sandbox, value):
    save(guard.LANE / "cleanup-01/receipt.json", dict(seconds=value))
    with pytest.raises(ValueError, match="external Stage3 cost"):
        guard.inherited_seconds(grant())


def bound_rows():
    return [dict(family=f, scenario=s, conditional_history_numeric_bytes_bound=value)
            for f, value in (("calendar_spread", 1_414_877), ("portfolio", 4_552_307))
            for s in ("base", "adverse")]


def test_forecast_derives_all_eight_histories_and_keeps_all_groups_within_32mib():
    total = prepare.history_bound(dict(requests=bound_rows()))
    assert total == 23_868_736
    forecast = prepare.output_forecast(total, grant())
    assert forecast == dict(history_numeric_conditional=23_868_736,
        native_order_package_product_arrays=2 * 1024**2, headers_callback_reason_metadata=512 * 1024,
        requests_and_hand_packets=1024**2, source_test_command_oracle_cleanup_receipts=5 * 1024**2)
    assert sum(forecast.values()) == 32_781_632 < 32 * 1024**2
    with pytest.raises(ValueError, match="complete output forecast"):
        prepare.output_forecast(total + 1024**2, grant())


@pytest.mark.parametrize("value", [0, -1, True, "1414877", math.inf])
def test_history_bound_refuses_noninteger_or_unknown_bounds(value):
    rows = bound_rows()
    rows[0]["conditional_history_numeric_bytes_bound"] = value
    with pytest.raises(ValueError, match="integer conditional"):
        prepare.history_bound(dict(requests=rows))


def test_history_bound_cannot_omit_or_duplicate_any_registered_case():
    rows = bound_rows()
    for changed in (rows[:3], rows[:3] + [rows[0]]):
        with pytest.raises(ValueError, match="exact four-case"):
            prepare.history_bound(dict(requests=changed))


def junit_witness(ordinal, *, status="PASS", names=None, skipped=0):
    out = guard.LANE / "commands" / f"tests-{ordinal:02}"
    save(out / "entry.json", dict(role="tests", ordinal=ordinal))
    names = guard.REQUIRED_TESTS if names is None else names
    cases = "".join('<testcase classname="tests.tools.' + name + '" name="fixture"/>' for name in names)
    (out / "junit.xml").write_text('<testsuites><testsuite tests="{}" failures="0" errors="0" skipped="{}">{}</testsuite></testsuites>'.format(len(names), skipped, cases))
    save(out / "receipt.json", dict(status=status, output_sha256={"junit.xml": guard.q.digest(out / "junit.xml")}))
    return out


def test_actual_shaped_junit_requires_every_named_witness_without_native(sandbox):
    junit_witness(1)
    assert prepare.actual_test_counts() == dict.fromkeys(guard.REQUIRED_TESTS, 1)


def test_actual_shaped_junit_never_falls_back_to_an_older_pass(sandbox):
    junit_witness(1)
    junit_witness(2, status="FAIL_RETAINED")
    with pytest.raises(ValueError, match="latest preparation"):
        prepare.actual_test_counts()


@pytest.mark.parametrize("bad", ["absent", "skipped", "changed", "misnamed"])
def test_incomplete_or_changed_actual_shaped_witnesses_block_preflight(sandbox, bad):
    names = guard.REQUIRED_TESTS
    if bad == "absent":
        names = names[:2]
    if bad == "misnamed":
        names = tuple(name + "_not_the_required_file" for name in names)
    out = junit_witness(1, names=names, skipped=int(bad == "skipped"))
    if bad == "changed":
        (out / "junit.xml").write_text("changed")
    with pytest.raises(ValueError):
        prepare.actual_test_counts()


def test_preparation_boundary_allowlist_does_not_enable_native_or_endpoint(monkeypatch):
    monkeypatch.setattr(prepare.pure, "COLD_BACKENDS", set(prepare.pure.COLD_BACKENDS))
    prepare.configure_boundary()
    assert prepare.pure.COLD_BACKENDS == {"quantbt.backends", "quantbt.backends.financial_family_adapter",
                                         "quantbt.backends.financial_observations"}
    for name in ("_quantbt_native", "quantbt_native", "quantbt.endpoint", "quantbt.backends.native_portfolio"):
        assert prepare.pure.forbidden(name)


def test_preparation_uses_exact_roster_with_mock_pytest_not_a_real_launch(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(guard, "roster", lambda: ["tests/tools/test_stage3164_native_guard.py"])
    monkeypatch.setattr(pytest, "main", lambda args: seen.append(args) or 0)
    args = SimpleNamespace(role="tests", basetemp=tmp_path / "fixtures", junit=tmp_path / "junit.xml")
    assert prepare.execute(args) == 0
    assert seen == [["-q", "--noconftest", "-p", "no:cacheprovider", "--basetemp=" + str(args.basetemp),
                     "--junitxml=" + str(args.junit), "tests/tools/test_stage3164_native_guard.py"]]
    with pytest.raises(ValueError, match="pure-only"):
        prepare.execute(SimpleNamespace(role="finance"))
