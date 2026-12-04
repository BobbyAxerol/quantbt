"""Cold pilot admission tests; every process and native import is synthetic.

Load only the named source definitions so the isolated qualification namespace
does not import the eager facade or the unfinished joint worker. These witnesses
cover admission/wiring, not actual-wheel execution or financial accounting.
"""

import ast
import builtins
from copy import deepcopy
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
from types import ModuleType, SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
WORKER = "tools.q121_runtime.joint166_pilot_worker"
CASES = ("BUDGET_V1", "BUDGET_V2", "BASE_WEEK", "BLEND_WEEK")
MIB = 1024**2


def forbidden(*args, **kwargs):
    raise AssertionError("unexpected process, native import or financial call")


def definitions(relative, names, **namespace):
    """Compile unchanged definitions only, without executing module imports."""
    path = ROOT / relative
    tree = ast.parse(path.read_text(), filename=str(path))
    selected = []
    found = set()
    for node in tree.body:
        targets = {node.name} if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else set()
        if isinstance(node, ast.Assign):
            targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
        if targets & set(names):
            selected.append(node)
            found.update(targets)
    assert set(names) <= found, (relative, set(names) - found)
    module = ModuleType(__name__)
    module.__file__ = str(path)
    module.__package__ = "tools.q121_runtime"
    module.__dict__["__builtins__"] = dict(vars(builtins))
    module.__dict__.update(namespace)
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), "exec"), module.__dict__)
    return module


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def lane_fixture(tmp_path):
    base = definitions("tools/q121_runtime/controller_native/context.py", ("Context",),
        dataclass=dataclass, Path=Path, ROOT=tmp_path, os=os,
        TOOLCHAIN=tmp_path / "toolchain", LIBPYTHON=tmp_path / "libpython.so",
        ORDER=("architecture",), TESTS=())
    root = tmp_path / ".maturin/q121-16-6/attempt-001"
    native = root / "joint-audit-native-06"
    lane = definitions("tools/q121_runtime/joint166_pilot_lane.py",
        ("FIRST_READ", "SOURCE_DEADLINE", "PREVIOUS_RUNTIME", "WHEEL_SHA", "SOURCE_ORDER", "RUNTIME_ORDER", "TESTS", "Context",
         "resources", "verify", "source_gate", "seal", "run_source", "configure_runtime"),
        Base=base.Context, ROOT=tmp_path, BASE=root, NATIVE=native,
        WHEEL=native / "wheels/quantbt_native-0.4.4.whl", Path=Path, datetime=datetime,
        timezone=timezone, os=os, json=json,
        q=SimpleNamespace(digest=digest, save=write_json, retained_bytes=lambda _: 0),
        allocated=lambda _: 0, time=SimpleNamespace(time=lambda: 0),
        subprocess=SimpleNamespace(check_output=forbidden, run=forbidden), spent=forbidden)
    return lane


def sealed_source(lane):
    context = lane.Context("source")
    source = lane.ROOT / "source.py"
    source.write_text("sealed source\n")
    lane.WHEEL.parent.mkdir(parents=True)
    lane.WHEEL.write_bytes(b"synthetic exact wheel witness")
    lane.WHEEL_SHA = digest(lane.WHEEL)
    entry = dict(commands={name: context.command(name) for name in context.order},
                 pins={"source.py": digest(source)})
    write_json(context.lane / "seal.json", entry)
    for name in context.order:
        write_json(context.lane / "commands" / name / "receipt.json", dict(status="PASS"))
    return context, source, entry


@pytest.mark.parametrize("mode", ("source", "runtime"))
def test_context_commands_environment_and_resources_are_mode_specific(tmp_path, mode):
    lane = lane_fixture(tmp_path)
    context = lane.Context(mode)
    expected = lane.SOURCE_ORDER if mode == "source" else lane.RUNTIME_ORDER
    assert context.order == expected
    assert context.rss_limit(None) == (512 if mode == "source" else 2048) * MIB
    assert len(context.roots) == len(set(context.roots)) == 4
    assert all(path.is_relative_to(context.lane / "scratch") for path in context.roots)
    for name in context.order:
        command = context.command(name)
        assert command[0] == str(tmp_path / ".venv/bin/python")
        assert command == ([context.python, "-B", "tools/check_module_architecture.py"]
                           if name == "architecture" else [context.python, "-B", "-m", WORKER, name])
        inherited = dict(PATH="/usr/bin", PYTHONPATH="untrusted", PYTHONHOME="untrusted",
            LD_PRELOAD="untrusted", LD_LIBRARY_PATH="untrusted", Q121_FOREIGN="1",
            QUANTBT_FOREIGN="1", PYTEST_ADDOPTS="--bad", OMP_NUM_THREADS="99")
        env = context.environment(name, inherited)
        assert inherited["PYTHONPATH"] == "untrusted"
        assert env["Q121_JOINT_PILOT_MODE"] == mode
        assert env["PYTHONPATH"].split(os.pathsep) == [str(context.target), str(tmp_path / "src"), str(tmp_path)]
        assert env["TMPDIR"] == str(context.lane / "scratch")
        assert env["MPLCONFIGDIR"] == str(context.roots[3] / "mpl")
        for key in ("PYTHONHOME", "LD_PRELOAD", "LD_LIBRARY_PATH", "Q121_FOREIGN", "QUANTBT_FOREIGN", "PYTEST_ADDOPTS"):
            assert key not in env
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            assert env[key] == "1"
        assert env["PYTHONNOUSERSITE"] == env["PYTHONDONTWRITEBYTECODE"] == env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"


def test_four_case_roster_has_no_optimizer_or_long_launch(tmp_path):
    lane = lane_fixture(tmp_path)
    assert lane.RUNTIME_ORDER == ("stage", "surface", "recover", "BLEND_WEEK", "reconcile")
    assert lane.SOURCE_ORDER == ("pure", "architecture")
    assert len(set(lane.RUNTIME_ORDER)) == len(lane.RUNTIME_ORDER)
    assert "tests/q12116/test_joint166_pilot.py" in lane.TESTS
    with pytest.raises(ValueError, match="registered pilot mode"):
        lane.Context("long")
    for mode, rejected in (("source", "stage"), ("runtime", "pure"), ("runtime", "optimizer")):
        with pytest.raises(ValueError, match="unregistered pilot command"):
            lane.Context(mode).command(rejected)


@pytest.mark.parametrize("failure", ("missing_seal", "pure", "architecture", "source", "wheel"))
def test_no_runtime_configuration_or_seal_before_source_gate(tmp_path, failure):
    lane = lane_fixture(tmp_path)
    context, source, _ = sealed_source(lane)
    runner = SimpleNamespace(LANE="untouched")
    lane.__dict__["__builtins__"]["__import__"] = lambda *a, **k: SimpleNamespace(controller_actual_lane=runner)
    if failure == "missing_seal":
        (context.lane / "seal.json").unlink()
    elif failure in context.order:
        write_json(context.lane / "commands" / failure / "receipt.json", dict(status="FAIL_RETAINED"))
    elif failure == "source":
        source.write_text("mutation")
    else:
        lane.WHEEL.write_bytes(b"different wheel")
    for operation in (lane.configure_runtime, lambda: lane.seal(lane.Context("runtime"))):
        with pytest.raises((ValueError, FileNotFoundError)):
            operation()
    assert runner.LANE == "untouched"
    assert not lane.Context("runtime").lane.exists()


def test_runtime_configuration_preserves_exact_wheel_and_context(tmp_path):
    lane = lane_fixture(tmp_path)
    source, _, _ = sealed_source(lane)
    runner = SimpleNamespace()
    lane.__dict__["__builtins__"]["__import__"] = lambda *a, **k: SimpleNamespace(controller_actual_lane=runner)
    lane.resources = lambda context: {"mode": context.mode}
    assert lane.configure_runtime() is runner
    context = lane.Context("runtime")
    assert runner.ORDER == lane.RUNTIME_ORDER and runner.PREVIOUS == ()
    assert (runner.LANE, runner.SCRATCH, runner.TARGET, runner.OLD) == (
        context.lane, context.lane / "scratch", context.target, lane.NATIVE)
    assert runner.WHEEL == str(lane.WHEEL.relative_to(tmp_path))
    assert runner.WHEEL_SHA == lane.WHEEL_SHA
    assert runner.resources() == {"mode": "runtime"}
    assert runner.environment()["Q121_JOINT_PILOT_MODE"] == "runtime"
    assert lane.source_gate().lane == source.lane


@pytest.mark.parametrize("mutation", ("contents", "deleted", "command", "wheel"))
def test_sealed_identity_rejects_drift(tmp_path, mutation):
    lane = lane_fixture(tmp_path)
    context, source, entry = sealed_source(lane)
    assert lane.verify(context) == entry
    if mutation == "contents":
        source.write_text("different source")
    elif mutation == "deleted":
        source.unlink()
    elif mutation == "command":
        entry["commands"]["pure"].append("--relax")
        write_json(context.lane / "seal.json", entry)
    else:
        lane.WHEEL.write_bytes(b"wrong binary")
    with pytest.raises(ValueError, match="drift|exact V2 wheel"):
        lane.verify(context)


@pytest.mark.parametrize("mode,seconds,rss,invocations", (("source", 600, 512, 0), ("runtime", 1800, 2048, 1)))
def test_seal_preserves_fixed_clocks_budgets_and_source_receipts(tmp_path, mode, seconds, rss, invocations):
    lane = lane_fixture(tmp_path)
    now = lane.FIRST_READ + 120
    lane.time = SimpleNamespace(time=lambda: now)
    source = SimpleNamespace(lane=lane.BASE / "synthetic-source")
    write_json(source.lane / "commands/pure/receipt.json", dict(status="PASS"))
    write_json(source.lane / "scratch/transient.json", dict(not_a_source_pin=True))
    lane.source_gate = lambda: source
    held = (lane.BASE / "packet-b-fx-f1-01/reference-pack.json",
            lane.BASE / "packet-b-native-schedules-02/schedules.json",
            tmp_path / ".maturin/q121-16-3/attempt-001/market-facts-review-v3.json", lane.WHEEL,
            lane.NATIVE / "commands/native-build/receipt.json", lane.NATIVE / "commands/native-build/rust-pins.json",
            tmp_path / ".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so")
    for path in held:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic retained witness")
    write_json(lane.NATIVE / "seal.json", dict(pins={}))
    calls = []
    lane.subprocess = SimpleNamespace(check_output=lambda *a, **k: b"", run=lambda *a, **k: calls.append((a, k)))
    lane.resources = lambda context, *, entry=False: dict(entry=entry)
    write_json(lane.PREVIOUS_RUNTIME/"seal.json", dict(prior_command_seconds=0., deadline=now+1234))
    context = lane.Context(mode)
    assert lane.seal(context)["status"] == "SEALED_NOT_EXECUTED"
    entry = json.loads((context.lane / "seal.json").read_bytes())
    assert entry["start"] == now
    assert entry["deadline"] == (lane.SOURCE_DEADLINE if mode == "source" else now + 1234)
    assert entry["limits"] == dict(command_seconds=seconds, account_seconds=120, rss_bytes=rss * MIB)
    assert entry["prior_command_seconds"] == 0.0
    assert entry["financial_invocations_authorized"] == invocations
    assert entry["resources"] == dict(entry=True)
    assert entry["commands"] == {name: context.command(name) for name in context.order}
    assert calls[0][1]["check"] is True
    if mode == "runtime":
        assert str((source.lane / "commands/pure/receipt.json").relative_to(tmp_path)) in entry["pins"]
        assert str((source.lane / "scratch/transient.json").relative_to(tmp_path)) not in entry["pins"]
    with pytest.raises(ValueError, match="create-only"):
        lane.seal(context)


def test_source_deadline_is_not_rebased_by_late_seal(tmp_path):
    lane = lane_fixture(tmp_path)
    lane.time = SimpleNamespace(time=lambda: lane.SOURCE_DEADLINE - 60)
    with pytest.raises(ValueError, match="deadline exhausted"):
        lane.seal(lane.Context("source"))
    assert not lane.Context("source").lane.exists()


def command_fixture(tmp_path, *, kind="BUDGET_V1", prior=11, deadline=1000):
    calls = []
    records = {}
    entry = dict(prior_command_seconds=prior, deadline=deadline,
                 commands={kind:["/candidate/python", "-B", "-m", WORKER, kind]})

    @contextmanager
    def owner(*args, **kwargs):
        calls.append(("owner", args, kwargs))
        yield {"lock_fd": 123}

    def popen(argv, **kwargs):
        calls.append(("popen", argv, kwargs))
        return SimpleNamespace(poll=lambda: 0, wait=lambda: 0)

    runner = definitions("tools/q121_runtime/controller_actual_lane.py", ("command",),
        ROOT=tmp_path, LANE=tmp_path / "lane", SCRATCH=tmp_path / "lane/scratch", ORDER=(kind,),
        verify=lambda: entry, resources=lambda: calls.append(("resources",)),
        environment=lambda: {"SYNTHETIC": "1"}, runtime_owner=owner,
        save=lambda path, value: records.__setitem__(path.name, value),
        json=json, os=os, signal=signal, sys=SimpleNamespace(executable="/candidate/python"),
        subprocess=SimpleNamespace(Popen=popen, STDOUT=-2),
        time=SimpleNamespace(time=lambda: 100, monotonic=lambda: 0, sleep=forbidden),
        q=SimpleNamespace(digest=digest, owned_rss=forbidden))
    return runner, entry, calls, records


@pytest.mark.parametrize("name", (None, 1, "", "other.worker", "tools.q121_runtime.bad-name",
    "tools.q121_runtime.worker;bad", "tools.q121_runtime.worker/child",
    "tools.q121_runtime.", "tools.q121_runtime..worker", "tools.q121_runtime.123worker"))
def test_malformed_worker_rejected_before_verification_or_launch(tmp_path, name):
    runner, _, calls, records = command_fixture(tmp_path)
    runner.verify = forbidden
    with pytest.raises(ValueError, match="worker module"):
        runner.command("BUDGET_V1", worker_module=name)
    assert calls == [] and records == {}


@pytest.mark.parametrize("kind", CASES)
def test_each_pilot_intent_is_one_bounded_case_using_selected_worker(tmp_path, kind):
    runner, entry, calls, records = command_fixture(tmp_path, kind=kind)
    assert runner.command(kind, worker_module=WORKER)["status"] == "PASS"
    intent = records["intent.json"]
    assert intent == dict(command=["/candidate/python", "-B", "-m", WORKER, kind],
                          timeout_seconds=120, prior_seconds=11, financial_case=kind)
    invocation = next(row for row in calls if row[0] == "popen")
    assert invocation[1] == intent["command"]
    assert invocation[2]["cwd"] == tmp_path
    assert invocation[2]["env"] == {"SYNTHETIC": "1"}
    assert invocation[2]["pass_fds"] == (123,) and invocation[2]["start_new_session"] is True
    assert records["receipt.json"]["prior_command_seconds"] == entry["prior_command_seconds"]
    assert entry == dict(prior_command_seconds=11, deadline=1000,
                        commands={kind:intent["command"]})


@pytest.mark.parametrize("prior,deadline", ((1681, 1000), (11, 220)))
def test_runtime_budget_and_deadline_refuse_before_new_intent(tmp_path, prior, deadline):
    runner, entry, calls, records = command_fixture(tmp_path, prior=prior, deadline=deadline)
    before = deepcopy(entry)
    with pytest.raises(RuntimeError, match="time admission exhausted"):
        runner.command("BUDGET_V1", worker_module=WORKER)
    assert entry == before
    assert calls == [] and records == {} and not runner.LANE.exists()


@pytest.mark.parametrize("part", ("interpreter", "worker", "legacy"))
def test_runtime_launch_must_equal_its_exact_sealed_command(tmp_path, part):
    runner, entry, calls, records = command_fixture(tmp_path)
    if part == "legacy":
        entry["commands"] = ["BUDGET_V1"]
    else:
        entry["commands"]["BUDGET_V1"][0 if part == "interpreter" else 3] = "unsealed"
    with pytest.raises(ValueError, match="sealed command"):
        runner.command("BUDGET_V1", worker_module=WORKER)
    assert calls == [] and records == {} and not runner.LANE.exists()


def test_predecessor_costs_accumulate_and_failed_predecessor_blocks(tmp_path):
    runner, _, calls, records = command_fixture(tmp_path)
    runner.ORDER = ("prepare", "BUDGET_V1")
    path = runner.LANE / "commands/prepare/receipt.json"
    write_json(path, dict(status="FAIL_RETAINED", wall_seconds=7.5))
    with pytest.raises(ValueError, match="no blind retry"):
        runner.command("BUDGET_V1", worker_module=WORKER)
    assert calls == [] and records == {}
    write_json(path, dict(status="PASS", wall_seconds=7.5))
    assert runner.command("BUDGET_V1", worker_module=WORKER)["prior_command_seconds"] == 18.5
    assert records["intent.json"]["prior_seconds"] == 18.5
    with pytest.raises(FileExistsError):
        runner.command("BUDGET_V1", worker_module=WORKER)


@pytest.mark.parametrize("audit_v2", (False, True))
def test_exact_loader_keeps_output_seal_and_forwards_audit_budget_flag(tmp_path, audit_v2):
    target = tmp_path / "native"
    target.mkdir()
    extension = target / "_quantbt_native.so"
    extension.write_bytes(b"not a real native module")
    events = []
    core, native = ModuleType("synthetic_core"), ModuleType("synthetic_native")
    native.__file__ = str(extension)
    native.execute = native.FinancialExecutionSessionCore = forbidden
    core.QuantBTEndpoint = forbidden
    candidate = dict(files={extension.name: digest(extension)}, wheel_sha256="f" * 64)

    def candidate_check(**kwargs):
        events.append(("candidate", kwargs))
        return candidate

    class BootstrapGuard:
        denied = False
        loads = 0

        def __init__(self, path, sha):
            events.append(("bootstrap", path, sha))

        audit = staticmethod(forbidden)

        def close(self):
            events.append(("closed",))

    class FinanceGuard:
        denied = False
        profile = staticmethod(forbidden)

    def surface(actual_native, actual_core, **kwargs):
        assert actual_native is native and actual_core is core
        events.append(("surface", kwargs))
        return dict(financial_calls=0)

    imports = {
        (1, "dust164_candidate"): SimpleNamespace(verify_candidate=candidate_check),
        (1, "controller_native.bootstrap"): SimpleNamespace(BootstrapGuard=BootstrapGuard, FinanceGuard=FinanceGuard),
        (1, "controller_native.surface"): SimpleNamespace(check_surface=surface),
        (0, "_quantbt_native"): native, (0, "quantbt"): core,
    }

    def cold_import(name, globals=None, locals=None, fromlist=(), level=0):
        key = (level, name)
        assert key in imports, ("unregistered import", key)
        return imports[key]

    owner = SimpleNamespace(LANE=tmp_path / "lane", TARGET=target, OLD=tmp_path / "qualified", ROOT=tmp_path,
        verify=lambda: dict(bootstrap_library=dict(path="declared-library", sha256="a" * 64)))
    worker = definitions("tools/q121_runtime/controller_actual_worker.py", ("load",),
        lane=owner, Path=Path, q=SimpleNamespace(digest=digest),
        sys=SimpleNamespace(modules={"_quantbt_native": native},
            addaudithook=lambda hook: events.append(("audit-hook", hook)),
            setprofile=lambda hook: events.append(("profile", hook))),
        __builtins__=dict(vars(builtins), __import__=cold_import))
    actual_core, proof = worker.load(audit_budget_v2=audit_v2)
    assert actual_core is core and proof["financial_calls"] == 0
    assert proof["extension_sha256"] == digest(extension)
    assert proof["wheel_sha256"] == candidate["wheel_sha256"]
    assert next(event[1] for event in events if event[0] == "candidate") == dict(
        receipt_path=owner.LANE / "candidate.json", target=target,
        wheel_directory=owner.OLD / "wheels", require_output_seal=True,
        python=str(tmp_path / ".venv/bin/python"))
    assert next(event[1] for event in events if event[0] == "surface") == dict(
        core_origin=tmp_path / "src/quantbt/__init__.py", audit_budget_v2=audit_v2)
    assert events[-1] == ("profile", None)
