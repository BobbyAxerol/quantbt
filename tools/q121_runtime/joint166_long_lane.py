"""Exact gated five-account queue; no optimizer and no implicit financial retry."""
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
from .joint166_long_contract import CASES, CENSUS, CODEC, evidence

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
NATIVE = BASE/"joint-audit-native-06"
WHEEL = NATIVE/"wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
WHEEL_SHA = "03ea0ad1afd47c4306cf06b4bcec0d69afed259d02f75d833984c097e23935d3"
PREVIOUS = BASE/"joint-long-runtime-01"
SOURCE_DEADLINE = datetime(2026, 11, 14, 23, 9, tzinfo=timezone.utc).timestamp()
SOURCE_ORDER = ("pure", "prepare", "architecture")
RUNTIME_ORDER = ("stage", "surface", "recover", "Pnew5", "Pcash10", "Pnew10", "reconcile")
TESTS = ("tests/q12116/test_joint166_documents.py", "tests/q12116/test_joint166_long_contract.py",
         "tests/q12116/test_joint166_long_runtime.py", "tests/q12116/test_joint166_ta_bound.py")


class Context(Base):
    def __init__(self, mode):
        super().__init__()
        if mode not in {"source", "runtime"}:
            raise ValueError("registered long queue mode required")
        object.__setattr__(self, "mode", mode)

    @property
    def lane(self):
        return BASE/f"joint-long-{self.mode}-{'03' if self.mode == 'source' else '02'}"

    @property
    def order(self):
        return SOURCE_ORDER if self.mode == "source" else RUNTIME_ORDER

    @property
    def target(self):
        return self.lane/"scratch/native"

    @property
    def roots(self):
        return tuple(self.lane/"scratch"/n for n in ("cargo", "ffi-tests", "native", "pytest"))

    @property
    def tests(self):
        return TESTS

    def command(self, name):
        if name not in self.order:
            raise ValueError("unregistered long queue command")
        if name == "architecture":
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.joint166_long_worker", name]

    def rss_limit(self, _):
        return (512 if self.mode == "source" else 2048)*1024**2

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(Q121_LONG_MODE=self.mode, TMPDIR=str(self.lane/"scratch"),
                   PYTHONPATH=os.pathsep.join(map(str, (self.target, ROOT/"src", ROOT))))
        return env


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    roots = tuple(BASE.glob("joint-long-"+context.mode+"-*"))
    scratch = sum(allocated(p/"scratch") for p in roots)
    retained = sum(q.retained_bytes(p) for p in roots)
    scratch_cap, retained_cap = ((64, 32) if context.mode == "source" else (512, 1024))
    forecast = (scratch_cap+retained_cap)*1024**2 if entry else 0
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+forecast or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > scratch_cap*1024**2 or retained > retained_cap*1024**2):
        raise ValueError("LONG_JOINT_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["mode"] != context.mode or value["commands"] != {n:context.command(n) for n in context.order}:
        raise ValueError("long queue command/mode drift")
    for name, sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("long queue source/evidence drift: "+name)
    return value


def source_gate():
    context = Context("source")
    verify(context)
    for name in SOURCE_ORDER:
        receipt = json.loads((context.lane/"commands"/name/"receipt.json").read_bytes())
        if receipt["status"] != "PASS" or not receipt["source_unchanged"]:
            raise ValueError("complete current long runtime source gate required")


def seal(context):
    if context.lane.exists():
        raise ValueError("fresh immutable long queue lane required")
    evidence(ROOT)
    if context.mode == "runtime":
        source_gate()
    if q.digest(WHEEL) != WHEEL_SHA:
        raise ValueError("exact retained long native wheel required")
    before, start = resources(context, entry=True), time.time()
    old_runtime = json.loads((PREVIOUS/"seal.json").read_bytes())
    deadline = SOURCE_DEADLINE if context.mode == "source" else old_runtime["deadline"]
    if start+60 >= deadline:
        raise ValueError("long source admission expired")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "examples/_q121_carry_inputs.py",
        "examples/_q121_carry_policy.py", "examples/q121_public_ta.py", "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "docs/upgrades/q121-16/JOINT_LONG_RUNTIME_ADMISSION.md",
        "docs/upgrades/q121-16/JOINT_LONG_TA_PRICE_WITNESS_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_TA_WITNESS_EVENT_BINDING_CONTINUATION.md"],
        cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS/"scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    for folder in (BASE/"joint-pilot-runtime-01/inputs", BASE/"joint-pilot-runtime-01/commands/prepare",
                   BASE/"joint-long-inputs-04/inputs", Context("source").lane if context.mode == "runtime" else NATIVE/"commands/native-build"):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (WHEEL, ROOT/CENSUS, ROOT/CODEC, BASE/"packet-b-fx-f1-01/reference-pack.json",
                 BASE/"packet-b-native-schedules-02/schedules.json", NATIVE/"commands/native-build/receipt.json",
                 NATIVE/"commands/native-build/rust-pins.json"):
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    library = ROOT/".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True)
    q.save(context.lane/"seal.json", dict(schema="quantbt.joint166.long_runtime_lane.v1", mode=context.mode,
        start=start, deadline=deadline, commands={n:context.command(n) for n in context.order},
        pins=pins, resources=before, tests=list(TESTS), financial_invocations=3 if context.mode == "runtime" else 0,
        bootstrap_library=dict(path=str(library), sha256=q.digest(library)),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=300 if context.mode == "source" else 6600,
                    account_seconds=1200, rss_bytes=context.rss_limit(None)),
        prior_command_seconds=sum(json.loads(p.read_bytes())["wall_seconds"]
            for folder in BASE.glob("joint-long-source-*") if folder != context.lane
            for p in (folder/"commands").glob("*/receipt.json")) if context.mode == "source" else
            old_runtime["prior_command_seconds"]+sum(json.loads(p.read_bytes())["wall_seconds"]
                for p in (PREVIOUS/"commands").glob("*/receipt.json"))))
    return dict(status="SEALED_GATED_LONG_QUEUE", mode=context.mode, pins=len(pins))


def configure(context):
    from . import controller_actual_lane as actual
    actual.LANE, actual.SCRATCH, actual.TARGET, actual.OLD = context.lane, context.lane/"scratch", context.target, NATIVE
    actual.WHEEL, actual.WHEEL_SHA = str(WHEEL.relative_to(ROOT)), WHEEL_SHA
    actual.verify = lambda:verify(context)


if __name__ == "__main__":
    context = Context(sys.argv[1])
    if sys.argv[2] == "seal":
        value = seal(context)
    elif context.mode == "source":
        from .controller_native import run
        from .controller_ingress_native import spent
        debit = lambda ctx:spent(ctx)+verify(ctx)["prior_command_seconds"]
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = SOURCE_ORDER, (), verify, resources, debit
        run.available_seconds = lambda ctx:min(180, 300-debit(ctx)-30, verify(ctx)["deadline"]-time.time()-30)
        value = run.run(sys.argv[2], context)
    else:
        from .joint166_long_run import run
        value = run(context, sys.argv[2])
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
