"""Sealed source gate and four actual-invocation pilot, never an optimizer queue."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from .controller_native.context import Context as Base
from .controller_ingress_native import spent

ROOT = Path(__file__).resolve().parents[2]
FIRST_READ = datetime(2026, 11, 14, 19, 58, 13, tzinfo=timezone.utc).timestamp()
SOURCE_DEADLINE = datetime(2026, 11, 14, 21, 14, 45, tzinfo=timezone.utc).timestamp()
BASE = ROOT/".maturin/q121-16-6/attempt-001"
NATIVE = BASE/"joint-audit-native-06"
PREVIOUS_RUNTIME = BASE/"joint-pilot-runtime-01"
WHEEL = NATIVE/"wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
WHEEL_SHA = "03ea0ad1afd47c4306cf06b4bcec0d69afed259d02f75d833984c097e23935d3"
SOURCE_ORDER = ("pure", "architecture")
RUNTIME_ORDER = ("stage", "surface", "recover", "BLEND_WEEK", "reconcile")
TESTS = tuple("tests/q12116/test_joint166_"+name+".py" for name in (
    "tape", "facts", "inputs", "schedule", "accounting", "history", "cache", "pilot", "price_order")) + (
    "tests/q12116/test_joint_fx_binding.py", "tests/tools/test_controller_native_surface.py",
    "tests/q12116/test_controller_actual_ownership.py", "tests/q12116/test_joint166_pilot_custody.py")


class Context(Base):
    def __init__(self, mode):
        super().__init__()
        if mode not in {"source", "runtime"}:
            raise ValueError("registered pilot mode required")
        object.__setattr__(self, "mode", mode)

    @property
    def lane(self):
        return BASE/f"joint-pilot-{self.mode}-{'05' if self.mode == 'source' else '03'}"

    @property
    def tests(self):
        if self.mode == "source":
            from .joint166_pilot_reuse import reuse
            return (*TESTS, *(arg for node in reuse(self.root)["nodes"] for arg in ("--deselect", node)))
        return TESTS

    @property
    def order(self):
        return SOURCE_ORDER if self.mode == "source" else RUNTIME_ORDER

    @property
    def target(self):
        return self.lane/"scratch/native"

    @property
    def roots(self):
        return tuple(self.lane/"scratch"/name for name in (
            "cargo", "ffi-tests", "native" if self.mode == "runtime" else "import", "pytest"))

    def rss_limit(self, _name):
        return (512 if self.mode == "source" else 2048)*1024**2

    def command(self, name):
        if name not in self.order:
            raise ValueError("unregistered pilot command")
        if name == "architecture":
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.joint166_pilot_worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env["Q121_JOINT_PILOT_MODE"] = self.mode
        env["PYTHONPATH"] = os.pathsep.join(map(str, (self.target, ROOT/"src", ROOT)))
        env["TMPDIR"] = str(self.lane/"scratch")
        env["MPLCONFIGDIR"] = str(self.roots[3]/"mpl")
        return env


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    roots = tuple(BASE.glob("joint-pilot-"+context.mode+"-*"))
    scratch = sum(allocated(root/"scratch") for root in roots)
    retained = sum(q.retained_bytes(root) for root in roots)
    scratch_cap, retained_cap = ((64, 32) if context.mode == "source" else (512, 80))
    forecast = (scratch_cap+retained_cap)*1024**2 if entry else 0
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+forecast or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > scratch_cap*1024**2 or retained > retained_cap*1024**2):
        raise ValueError("JOINT_PILOT_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {name:context.command(name) for name in context.order}:
        raise ValueError("pilot command roster drift")
    for name, sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("pilot source/input drift: "+name)
    if q.digest(WHEEL) != WHEEL_SHA:
        raise ValueError("exact V2 wheel required")
    return value


def source_gate():
    context = Context("source")
    verify(context)
    for name in SOURCE_ORDER:
        value = json.loads((context.lane/"commands"/name/"receipt.json").read_bytes())
        if value["status"] != "PASS":
            raise ValueError("pilot source gate incomplete")
    return context


def seal(context):
    if context.lane.exists():
        raise ValueError("fresh create-only pilot lane required")
    source = source_gate() if context.mode == "runtime" else None
    if context.mode == "source" and time.time()+60 >= SOURCE_DEADLINE:
        raise ValueError("source preparation deadline exhausted")
    native = json.loads((NATIVE/"seal.json").read_bytes())
    if any(q.digest(ROOT/name) != sha for name,sha in native["pins"].items()
           if name.startswith(("src/", "rust/"))):
        raise ValueError("core/native source drift since V2 qualification")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "examples/_q121_carry_inputs.py",
        "examples/_q121_carry_policy.py", "examples/q121_public_ta.py", "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "docs/upgrades/q121-16/JOINT_REPLAY_PILOT_PREPARATION.md",
        "docs/upgrades/q121-16/JOINT_PILOT_SOURCE_SUCCESSOR_01.md",
        "docs/upgrades/q121-16/JOINT_PILOT_SOURCE_SUCCESSOR_02.md",
        "docs/upgrades/q121-16/JOINT_PILOT_COLD_RECOVERY_ADMISSION.md",
        "docs/upgrades/q121-16/JOINT_PILOT_EQUIVALENT_PREFIX_RECOVERY.md",
        "docs/upgrades/q121-16/JOINT_TAPE_CLOCK_AND_DISTANCE_CONTRACT.md"], cwd=ROOT).decode().split("\0")
    pins = {name:q.digest(ROOT/name) for name in names if name and (ROOT/name).is_file()}
    held = (BASE/"packet-b-fx-f1-01/reference-pack.json", BASE/"packet-b-native-schedules-02/schedules.json",
            ROOT/".maturin/q121-16-3/attempt-001/market-facts-review-v3.json", WHEEL,
            NATIVE/"commands/native-build/receipt.json", NATIVE/"commands/native-build/rust-pins.json")
    pins.update({str(path.relative_to(ROOT)):q.digest(path) for path in held})
    for prior_runtime in BASE.glob("joint-pilot-runtime-*"):
        for path in prior_runtime.rglob("*"):
            if path.is_file() and not path.is_relative_to(prior_runtime/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    if context.mode == "source":
        for previous in BASE.glob("joint-pilot-source-*"):
            for path in previous.rglob("*"):
                if path.is_file() and not path.is_relative_to(previous/"scratch"):
                    pins[str(path.relative_to(ROOT))] = q.digest(path)
    if source is not None:
        for path in source.lane.rglob("*"):
            if path.is_file() and not path.is_relative_to(source.lane/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    before, start = resources(context, entry=True), time.time()
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True)
    library = ROOT/".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    previous = tuple(p for p in BASE.glob("joint-pilot-source-*/commands/*/receipt.json")
                     if not p.is_relative_to(context.lane)) if context.mode == "source" else ()
    prior = sum(json.loads(p.read_bytes())["wall_seconds"] for p in previous)
    deadline = SOURCE_DEADLINE
    if context.mode == "runtime":
        original = json.loads((PREVIOUS_RUNTIME/"seal.json").read_bytes())
        prior = original["prior_command_seconds"] + sum(json.loads(p.read_bytes())["wall_seconds"]
            for root in BASE.glob("joint-pilot-runtime-*") if root != context.lane
            for p in (root/"commands").glob("*/receipt.json"))
        deadline = original["deadline"]
    q.save(context.lane/"seal.json", dict(schema="quantbt.joint166.four_pilot.v1", mode=context.mode,
        start=start, deadline=deadline,
        commands={n:context.command(n) for n in context.order}, tests=list(TESTS), pins=pins,
        bootstrap_library=dict(path=str(library), sha256=q.digest(library)), resources=before,
        prior_command_seconds=prior, limits=dict(command_seconds=600 if context.mode == "source" else 1800,
            account_seconds=120, rss_bytes=context.rss_limit(None)),
        financial_invocations_authorized=0 if context.mode == "source" else 1,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in
            (context.roots if context.mode == "source" else (context.target, context.lane/"scratch/pytest"))]))
    return dict(status="SEALED_NOT_EXECUTED", mode=context.mode, pins=len(pins))


def run_source(name):
    from .controller_native import run
    context = Context("source")
    debit = lambda ctx:spent(ctx)+verify(ctx)["prior_command_seconds"]
    run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = SOURCE_ORDER, (), verify, resources, debit
    run.available_seconds = lambda ctx:min(180, 600-debit(ctx)-60, verify(ctx)["deadline"]-time.time()-60)
    return run.run(name, context)


def configure_runtime():
    from . import controller_actual_lane as runner
    context = Context("runtime")
    source_gate()
    runner.LANE, runner.SCRATCH, runner.TARGET, runner.OLD = context.lane, context.lane/"scratch", context.target, NATIVE
    runner.ORDER, runner.PREVIOUS = RUNTIME_ORDER, ()
    runner.WHEEL, runner.WHEEL_SHA = str(WHEEL.relative_to(ROOT)), WHEEL_SHA
    runner.resources = lambda:resources(context)
    runner.verify = lambda:verify(context)
    runner.environment = lambda:context.environment("stage")
    return runner


if __name__ == "__main__":
    context, action = Context(sys.argv[1]), sys.argv[2]
    if action == "seal":
        result = seal(context)
    elif context.mode == "source":
        result = run_source(action)
    else:
        result = configure_runtime().command(action, worker_module="tools.q121_runtime.joint166_pilot_worker")
    print(json.dumps(result, sort_keys=True), flush=True)
    raise SystemExit(result["status"].startswith("FAIL"))
