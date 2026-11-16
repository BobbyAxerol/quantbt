"""Controller witnesses are authored; none is a financial study or native run."""
import ast
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import carry167_full_lane as lane
from tools.q121_runtime import carry167_full_run as runner


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    lane.q.save(path, value)


def grant_tree(tmp_path, monkeypatch):
    context = lane.Context("runtime", root=tmp_path)
    prepare = context.preparation_lane
    save(prepare / "seal.json", {})
    save(prepare / "preparation/result.json", dict(status="PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS",
        financial_invocations=0, optimizer_proposals=0, IS_preparations=56, forward_preparations=56, continuous_preparations=2,
        reused_preparations=110, fresh_preparations=4))
    save(prepare / "cleanup/receipt.json", dict(status="PASS_HOST_VERIFIED_CLEANUP"))
    for name in lane.PREPARE_ORDER:
        save(prepare / "commands" / name / "receipt.json", dict(status="PASS", source_unchanged=True))
    document = tmp_path / lane.RUNTIME_ADMISSION
    document.parent.mkdir(parents=True, exist_ok=True)
    document.write_text("authored prospective full-queue admission, not permission to execute\n")
    forecast = prepare / "forecast.json"
    save(forecast, dict(scope="authored incomplete metadata fixture"))
    from .test_carry167_requalification_receipt import receipt_tree
    proof = receipt_tree(tmp_path, historical_seal_sha256=lane.q.digest(prepare / "seal.json"),
        historical_result_sha256=lane.q.digest(prepare / "preparation/result.json"))
    grant = dict(schema="quantbt.q121167.full_runtime_admission.v2", status="ADMITTED_CURRENT_CARRY_AFTER_ALL_GATES",
        deadline=10000, limits=dict(command_seconds=7200, study_seconds=6800, retained_bytes=6 * 1024**3,
            scratch_bytes=512 * 1024**2, global_retained_bytes=8 * 1024**3),
        study_archive_limits=dict(max_bytes=5 * 1024**3, max_object_bytes=192 * 1024**2, max_records=100000, max_accounts=4121),
        run_binding=dict(run_id="authored", python_producer_revision="a" * 64),
        preparation_seal_sha256=lane.q.digest(prepare / "seal.json"),
        preparation_result_sha256=lane.q.digest(prepare / "preparation/result.json"),
        admission_sha256=lane.q.digest(document), evidence_pins={str(forecast.relative_to(tmp_path)): lane.q.digest(forecast)},
        preparation_requalification=proof.reference)
    monkeypatch.setattr(lane, "source_inventory", lambda _: dict(proof.source))
    monkeypatch.setattr(lane, "verify", lambda c: {})
    return context, grant


def put_grant(context, grant): save(context.preparation_lane / "runtime-admission.json", grant)


def test_existing_contract_is_read_without_execution_imports():
    value = lane.study_contract()
    assert value == dict(recipe="q121-public-carry-committed-risk-v3", mode="mode_4_is_only_robust",
        schedule="per_fold_causal", folds=28, attempts_per_fold=128, proposals=3584,
        maximum_windows=4121, seed=731, train_window="730D", selected_replays=4)


@pytest.mark.parametrize("body", ["CONTRACT = make()", "CONTRACT = dict(**x)",
    "CONTRACT = dict(x=1,x=2)", "CONTRACT = dict(x=object())", "CONTRACT = {}\nCONTRACT = {}"])
def test_nonliteral_changed_contract_is_not_executed(tmp_path, body):
    path = tmp_path / "tools/q121_runtime/carry167_coordinator.py"
    path.parent.mkdir(parents=True)
    path.write_text(body)
    with pytest.raises((ValueError, SyntaxError)): lane.study_contract(tmp_path)


@pytest.mark.parametrize("mode", ["prepare", "runtime"])
def test_exact_finite_command_routes_and_threads(mode, tmp_path):
    context = lane.Context(mode, root=tmp_path)
    assert context.mode == mode
    assert "build" not in " ".join(" ".join(context.command(n)) for n in context.order)
    assert all("--release" not in context.command(n) for n in context.order)
    with pytest.raises(ValueError): context.command("control-new-account")
    if mode == "prepare":
        assert "study-carry-mode4" not in context.order
        with pytest.raises(ValueError): context.command("study-carry-mode4")
    env = context.environment("surface", {"PATH": "/usr/bin", "PYTHONPATH": "/bad", "Q121_BAD": "yes"})
    assert env["PYTHONPATH"].split(":") == list(map(str, (context.roots[2], tmp_path / "src", tmp_path)))
    assert "Q121_BAD" not in env
    assert all(env[n] == "1" for n in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
        "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS", "RAYON_NUM_THREADS", "OMP_THREAD_LIMIT"))


@pytest.mark.parametrize("raw", ['{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'])
def test_duplicate_or_nonfinite_registration_rejected(tmp_path, raw):
    path = tmp_path / "test.json"
    path.write_text(raw)
    with pytest.raises(ValueError): lane.read(path)


def test_missing_runtime_grant_cannot_create_lane(tmp_path):
    context = lane.Context("runtime", root=tmp_path)
    with pytest.raises(ValueError): lane.runtime_grant(context, now=1)
    with pytest.raises(ValueError): lane.seal(context, writers_done=True)
    assert not context.lane.exists()


def test_authored_finite_runtime_admission_metadata(tmp_path, monkeypatch):
    context, grant = grant_tree(tmp_path, monkeypatch)
    put_grant(context, grant)
    assert lane.runtime_grant(context, now=1) == grant
    assert not context.lane.exists()


@pytest.mark.parametrize("key,value", [("schema", "wrong"), ("status", "PASS"), ("deadline", 30),
    ("deadline", True), ("preparation_seal_sha256", "0" * 64), ("preparation_result_sha256", "0" * 64),
    ("admission_sha256", "0" * 64), ("run_binding", {}), ("evidence_pins", {})])
def test_drift_or_missing_scope_rejected_before_runtime(tmp_path, monkeypatch, key, value):
    context, grant = grant_tree(tmp_path, monkeypatch)
    grant[key] = value
    put_grant(context, grant)
    with pytest.raises(ValueError): lane.runtime_grant(context, now=1)
    assert not context.lane.exists()


@pytest.mark.parametrize("key,value", [("max_accounts", 4120), ("max_records", 32768),
    ("max_object_bytes", 0), ("max_bytes", 33 * 1024**3), ("max_accounts", True)])
def test_default_or_truncated_archive_capacities_refused(tmp_path, monkeypatch, key, value):
    context, grant = grant_tree(tmp_path, monkeypatch)
    grant["study_archive_limits"][key] = value
    put_grant(context, grant)
    with pytest.raises(ValueError): lane.runtime_grant(context, now=1)


@pytest.mark.parametrize("key,value", [("scratch_bytes", 1024**3), ("command_seconds", 7 * 86400 + 1),
    ("study_seconds", 7200), ("retained_bytes", -1), ("study_seconds", False)])
def test_unbounded_or_exhausted_full_resource_envelope_refused(tmp_path, monkeypatch, key, value):
    context, grant = grant_tree(tmp_path, monkeypatch)
    grant["limits"][key] = value
    put_grant(context, grant)
    with pytest.raises(ValueError): lane.runtime_grant(context, now=1)


@pytest.mark.parametrize("gate", lane.PREPARE_ORDER)
def test_failed_source_gate_does_not_authorize_accounts(tmp_path, monkeypatch, gate):
    context, grant = grant_tree(tmp_path, monkeypatch)
    path = context.preparation_lane / "commands" / gate / "receipt.json"
    path.unlink()
    save(path, dict(status="FAIL_RETAINED", source_unchanged=True))
    put_grant(context, grant)
    with pytest.raises(ValueError): lane.runtime_grant(context, now=1)


def test_forecast_mutation_invalidates_runtime(tmp_path, monkeypatch):
    context, grant = grant_tree(tmp_path, monkeypatch)
    put_grant(context, grant)
    (context.preparation_lane / "forecast.json").write_text("changed")
    with pytest.raises(ValueError, match="forecast evidence drift"): lane.runtime_grant(context, now=1)


@pytest.mark.parametrize("debit", [-1, True, float("nan"), float("inf")])
def test_allowance_requires_finite_actual_debits(tmp_path, debit):
    context = lane.Context(root=tmp_path)
    with pytest.raises(ValueError): runner.allowance(context, "pure", dict(limits=lane.LIMITS, deadline=1000), debit, now=1)


def test_allowance_does_not_shorten_full_study(tmp_path):
    context = lane.Context("runtime", root=tmp_path)
    sealed = dict(limits=dict(command_seconds=8000, study_seconds=7000), deadline=10000)
    assert runner.allowance(context, "study-carry-mode4", sealed, 200, now=1) == 7000
    with pytest.raises(ValueError): runner.allowance(context, "study-carry-mode4", sealed, 1000, now=1)


def live_entry(tmp_path, mode="prepare", name="prepare"):
    context = lane.Context(mode, root=tmp_path)
    grant = 4121 if name == "study-carry-mode4" else 0
    save(context.lane / "commands" / name / "entry.json", dict(command=context.command(name),
        started_at=10, timeout=120, financial_attempt_slots_debited=grant, python_financial_calls_authorized=grant))
    phase = "Q121-16.7-current-carry" if mode == "runtime" else "Q121-16.7-carry-preparation"
    save(tmp_path / ".maturin/q121-runtime-owner.lock", dict(pid=123, phase=phase, command=context.command(name)))
    return context, dict(deadline=200)


@pytest.mark.parametrize("mode,name", [("prepare", "prepare"), ("runtime", "study-carry-mode4")])
def test_authored_live_entry_requires_exact_owner_and_debit(tmp_path, mode, name):
    context, sealed = live_entry(tmp_path, mode, name)
    row = runner.worker_entry(context, name, sealed, parent_pid=123, now=11)
    assert row["financial_attempt_slots_debited"] == (4121 if mode == "runtime" else 0)
    with pytest.raises(ValueError): runner.worker_entry(context, name, sealed, parent_pid=124, now=11)
    with pytest.raises(ValueError): runner.worker_entry(context, name, sealed, parent_pid=123, now=131)


def test_terminal_command_cannot_be_reexecuted(tmp_path):
    context, sealed = live_entry(tmp_path)
    save(context.lane / "commands/prepare/receipt.json", dict(status="PASS"))
    with pytest.raises(ValueError): runner.worker_entry(context, "prepare", sealed, parent_pid=123, now=11)


def test_worker_delegates_only_existing_coordinator_and_prepare_has_no_factory_call():
    source = Path(lane.__file__).with_name("carry167_full_worker.py").read_text()
    tree = ast.parse(source)
    assert "from .carry167_coordinator import run" in source
    assert "coordinate(" not in source
    assert "_zero_account(lambda: run(context))" in source
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr in {"backtest", "strategy_factory"} for n in ast.walk(tree))


def test_resource_failure_happens_before_command_entry(tmp_path, monkeypatch):
    context = lane.Context(root=tmp_path)
    monkeypatch.setattr(runner.time, "time", lambda: 1.)
    monkeypatch.setattr(lane, "verify", lambda c: dict(limits=lane.LIMITS, deadline=1000., prior_command_seconds=0.))
    monkeypatch.setattr(lane, "spent", lambda c: 0)
    def fail(*args, **kwargs): raise ValueError("insufficient capacity")
    monkeypatch.setattr(lane, "resources", fail)
    with pytest.raises(ValueError, match="insufficient capacity"): runner.run(context, "pure")
    assert not (context.lane / "commands/pure/entry.json").exists()


@pytest.mark.parametrize("field,value", [("f_bavail", 5 * 1024**3), ("f_favail", 9999)])
def test_capacity_requires_whole_remaining_output_plus_reserve(tmp_path, monkeypatch, field, value):
    context = lane.Context(root=tmp_path)
    fs = dict(f_bavail=10 * 1024**3, f_frsize=1, f_favail=20000)
    fs[field] = value
    monkeypatch.setattr(lane.os, "statvfs", lambda path: NS(**fs))
    monkeypatch.setattr(lane, "allocated", lambda path: 0)
    monkeypatch.setattr(lane, "retained_allocation", lambda roots: 0)
    with pytest.raises(ValueError, match="CAPACITY_OR_RESOURCE"): lane.resources(context, entry=True)


def test_prepare_resource_inventory_reports_real_units(tmp_path, monkeypatch):
    context = lane.Context(root=tmp_path)
    fs = NS(f_bavail=10 * 1024**3, f_frsize=1, f_favail=20000)
    monkeypatch.setattr(lane.os, "statvfs", lambda path: fs)
    monkeypatch.setattr(lane, "allocated", lambda path: 4096)
    monkeypatch.setattr(lane, "retained_allocation", lambda roots: len(roots) * 8192)
    state = lane.resources(context, entry=True)
    assert state["scratch_bytes"] == 16384
    assert state["retained_bytes"] == 32768
    assert state["global_retained_bytes"] == 24576
    assert state["free_bytes"] == 10 * 1024**3


@pytest.mark.parametrize("key,value", [("command", ["wrong"]), ("financial_attempt_slots_debited", 1),
    ("python_financial_calls_authorized", 1), ("started_at", 20), ("timeout", 1)])
def test_preparation_entry_cannot_smuggle_an_account_grant(tmp_path, key, value):
    context, sealed = live_entry(tmp_path)
    path = context.lane / "commands/prepare/entry.json"
    record = lane.read(path)
    path.unlink()
    record[key] = value
    save(path, record)
    with pytest.raises(ValueError): runner.worker_entry(context, "prepare", sealed, parent_pid=123, now=11)


@pytest.mark.parametrize("key,value", [("status", "FAIL_RETAINED"), ("financial_invocations", 1),
    ("financial_invocations", False), ("optimizer_proposals", 128), ("IS_preparations", 2),
    ("forward_preparations", 0), ("continuous_preparations", 1)])
def test_partial_or_nonzero_account_preparation_cannot_authorize_full_study(tmp_path, monkeypatch, key, value):
    context, grant = grant_tree(tmp_path, monkeypatch)
    path = context.preparation_lane / "preparation/result.json"
    result = lane.read(path)
    path.unlink()
    result[key] = value
    save(path, result)
    grant["preparation_result_sha256"] = lane.q.digest(path)
    put_grant(context, grant)
    with pytest.raises(ValueError, match="qualified zero-account"): lane.runtime_grant(context, now=1)


def test_preparation_context_cannot_supply_a_financial_binding(tmp_path):
    context = lane.Context(root=tmp_path)
    with pytest.raises(ValueError, match="preparation cannot bind"): context.native_binding()


def test_arbitrary_context_subclasses_cannot_register_commands(tmp_path):
    class WrongContext(lane.Context):
        def command(self, name): return ["arbitrary-command"]
    context = WrongContext(root=tmp_path)
    for action in (lane.verify, lambda c: lane.seal(c, writers_done=True), lane.resources):
        with pytest.raises(ValueError, match="exact registered"): action(context)
    assert not context.lane.exists()


def test_global_retained_ceiling_reserves_remaining_study_output(tmp_path, monkeypatch):
    context = lane.Context(root=tmp_path)
    monkeypatch.setattr(lane.os, "statvfs", lambda path: NS(f_bavail=10 * 1024**3, f_frsize=1, f_favail=20000))
    monkeypatch.setattr(lane, "allocated", lambda path: 0)
    monkeypatch.setattr(lane, "retained_allocation", lambda roots:
        lane.LIMITS["global_retained_bytes"] - 1 if roots[0].name == "q121-16-6" else 0)
    with pytest.raises(ValueError, match="CAPACITY_OR_RESOURCE"): lane.resources(context, entry=True)


def test_optimizer_dependency_closure_seals_files_and_ignores_inactive_extras(tmp_path, monkeypatch):
    import importlib.metadata
    file = tmp_path / "dependency.py"
    file.write_text("exact authored dependency bytes\n")
    requests = []
    def distribution(name):
        requests.append(name)
        dependencies = {"optuna": ["numpy>=1", "not-present; extra == 'optional'"], "numpy": ["optuna>=1"]}
        return NS(metadata={"Name": name}, files=[Path("dependency.py")], version="1.0", requires=dependencies[name],
            locate_file=lambda entry: tmp_path / entry)
    monkeypatch.setattr(importlib.metadata, "distribution", distribution)
    monkeypatch.setattr(lane, "base_dependencies", lambda: dict(pins={}, versions={}))
    value = lane.python_dependencies()
    assert value["optimizer_dependency_closure"] == ["numpy", "optuna"]
    assert value["pins"] == {str(file): lane.q.digest(file)}
    assert "not-present" not in requests


def test_direct_worker_cannot_skip_predecessors_or_capacity(tmp_path, monkeypatch):
    context, sealed = live_entry(tmp_path)
    entry = context.lane / "commands/prepare/entry.json"
    row = lane.read(entry)
    entry.unlink()
    row["prior_command_seconds"] = 0.
    save(entry, row)
    monkeypatch.setattr(runner.os, "getppid", lambda: 123)
    monkeypatch.setattr(runner.time, "time", lambda: 11)
    sealed["limits"], sealed["prior_command_seconds"] = lane.LIMITS, 0.
    with pytest.raises(ValueError): runner.worker_admission(context, "prepare", sealed)
    for name in lane.PREPARE_ORDER[:-1]:
        save(context.lane / "commands" / name / "entry.json", dict(command=context.command(name)))
        save(context.lane / "commands" / name / "receipt.json", dict(status="PASS", source_unchanged=True, wall_seconds=0.))
    def no_capacity(*args, **kwargs): raise ValueError("capacity still missing")
    monkeypatch.setattr(lane, "resources", no_capacity)
    with pytest.raises(ValueError, match="capacity still missing"): runner.worker_admission(context, "prepare", sealed)


def test_cli_constructs_canonical_context_before_strict_identity_checks():
    tree = ast.parse(Path(lane.__file__).read_bytes())
    main = next(n for n in tree.body if isinstance(n, ast.If) and "__main__" in ast.unparse(n.test))
    assert any(isinstance(n, ast.ImportFrom) and any(a.name == "carry167_full_lane" and a.asname == "canonical"
        for a in n.names) for n in main.body)
    constructors = [n for n in ast.walk(main) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "Context"]
    assert len(constructors) == 1 and ast.unparse(constructors[0].func) == "canonical.Context"


@pytest.mark.parametrize("value", [0, -1, True, float("inf")])
def test_preparation_allowance_requires_explicit_valid_prior_cost(tmp_path, value):
    context = lane.Context(root=tmp_path)
    seal = dict(limits=lane.LIMITS, deadline=1000, prior_command_seconds=value)
    if type(value) is int and value == 0:
        assert runner.allowance(context, "pure", seal, 0., now=1) == 480
    else:
        with pytest.raises(ValueError): runner.allowance(context, "pure", seal, 0., now=1)
    del seal["prior_command_seconds"]
    with pytest.raises(KeyError): runner.allowance(context, "pure", seal, 0., now=1)


def test_live_worker_rejects_timeout_larger_than_registered_allowance(tmp_path, monkeypatch):
    context, sealed = live_entry(tmp_path, name="pure")
    path = context.lane / "commands/pure/entry.json"
    row = lane.read(path)
    path.unlink()
    row.update(timeout=999, prior_command_seconds=0.)
    save(path, row)
    sealed.update(limits=lane.LIMITS, prior_command_seconds=0.)
    monkeypatch.setattr(runner.os, "getppid", lambda: 123)
    monkeypatch.setattr(runner.time, "time", lambda: 11)
    with pytest.raises(ValueError, match="timeout exceeds"): runner.worker_admission(context, "pure", sealed)
