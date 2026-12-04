"""Bounded source-only pure/preparation/architecture lane for long input census."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .controller_native.context import Context as Base

ROOT = Path(__file__).resolve().parents[2]
DEADLINE = datetime(2026, 11, 14, 21, 36, tzinfo=timezone.utc).timestamp()
ORDER = ("pure", "prepare", "architecture")
TESTS = ("tests/q12116/test_joint166_identity.py", "tests/q12116/test_joint166_full_inputs.py")


class Context(Base):
    @property
    def lane(self):
        return ROOT/".maturin/q121-16-6/attempt-001/joint-long-inputs-04"

    @property
    def order(self):
        return ORDER

    @property
    def tests(self):
        return (*TESTS, *(arg for node in reused_identity(self)["nodes"] for arg in ("--deselect", node)))

    def rss_limit(self, _):
        return 512*1024**2

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered zero-account full-input command required")
        if name == "architecture":
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.joint166_full_lane", "worker", name]


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    roots = tuple(context.lane.parent.glob("joint-long-inputs-*"))
    scratch = sum(allocated(root/"scratch") for root in roots)
    retained = sum(q.retained_bytes(root) for root in roots)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(80*1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > 64*1024**2 or retained > 16*1024**2):
        raise ValueError("FULL_INPUT_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("full-input command roster drift")
    for name, sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("full-input source/evidence drift: "+name)
    return value


def reused_identity(context):
    old = context.lane.parent/"joint-long-inputs-01"
    entry = json.loads((old/"seal.json").read_bytes())
    copies = {"tools/q121_runtime/joint166_full_inputs.py":old/"inputs-before.py",
              "tools/q121_runtime/joint166_full_lane.py":old/"lane-before.py",
              "tools/q121_runtime/joint166_identity.py":old/"identity-before.py",
              "tests/q12116/test_joint166_full_inputs.py":old.parent/"joint-long-inputs-03/full-tests-before.py"}
    for name, sha in entry["pins"].items():
        path = copies.get(name, ROOT/name)
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("predecessor identity source/evidence drift: "+name)
    results = json.loads((old/"commands/pure/test-results.json").read_bytes())
    receipt = json.loads((old/"commands/pure/receipt.json").read_bytes())
    if not receipt["source_unchanged"] or q.digest(old/"commands/pure/command.log") != receipt["log_sha256"]:
        raise ValueError("predecessor identity receipt/log authentication")
    nodes = [r["nodeid"] for r in results["reports"] if r["when"] == "call" and r["outcome"] == "passed"
             and r["nodeid"].startswith("tests/q12116/test_joint166_identity.py::")]
    if len(nodes) != len(set(nodes)) or len(nodes) != 12:
        raise ValueError("exact12unchanged identity nodes required")
    return dict(nodes=[], historical_identity_nodes=nodes, invalidated_current_nodes=21,
                reason="C_ENCODER_PATH_CHANGED_ALL_TARGETED_IDENTITY_AND_CENSUS_TESTS_RECERTIFIED")


def debit(context, *, permit_failure=False):
    return spent(context, permit_failure=permit_failure)+verify(context)["prior_command_seconds"]


def seal(context):
    if context.lane.exists() or time.time()+60 >= DEADLINE:
        raise ValueError("fresh bounded full-input lane required")
    before = resources(context, entry=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "examples/q121_public_ta.py",
        "examples/_q121_carry_inputs.py", "examples/_q121_carry_policy.py",
        "tools/check_module_architecture.py", "contracts/module_ownership.json",
        "docs/upgrades/q121-16/JOINT_LONG_INPUT_CAPACITY_ADMISSION.md",
        "docs/upgrades/q121-16/JOINT_LONG_HORIZON_SOURCE_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_LONG_IDENTITY_COST_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_LONG_SOURCE_GUARD_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    prior = ROOT/".maturin/q121-16-6/attempt-001/joint-pilot-runtime-01"
    for folder in (prior/"inputs", prior/"commands/prepare"):
        for path in folder.rglob("*"):
            if path.is_file():
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    for name in ("packet-b-fx-f1-01/reference-pack.json", "packet-b-native-schedules-02/schedules.json"):
        path = prior.parent/name
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    reused = reused_identity(context)
    previous = tuple(p for p in context.lane.parent.glob("joint-long-inputs-*") if p != context.lane)
    for folder in previous:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True)
    q.save(context.lane/"seal.json", dict(schema="quantbt.joint166.long_input_lane.v1",
        start=time.time(), deadline=DEADLINE, pins=pins, commands={n:context.command(n) for n in ORDER},
        prior_command_seconds=sum(json.loads(p.read_bytes())["wall_seconds"]
            for folder in previous for p in (folder/"commands").glob("*/receipt.json")), reused=reused,
        tests=list(TESTS), resources=before, limits=dict(command_seconds=600, command_max_seconds=180,
            rss_bytes=512*1024**2, scratch_bytes=64*1024**2, retained_bytes=16*1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots], financial_invocations=0))
    return dict(status="SEALED_SOURCE_ONLY", pins=len(pins))


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    isolated_packages(ROOT)
    if name == "pure":
        from .packet_native.worker import pure
        return pure(context)
    if name != "prepare":
        raise ValueError("registered pure preparation required")
    from .joint166_source_boundary import SourceExecutionBoundary
    boundary, execution = NoNative(), SourceExecutionBoundary()
    execution.verify_loaded()
    sys.meta_path.insert(0, boundary)
    sys.meta_path.insert(0, execution)
    sys.addaudithook(no_runtime_io)
    from .joint166_full_inputs import prepare
    result = prepare(context)
    execution.verify_loaded()
    if boundary.denied or execution.denied or IO_DENIALS:
        raise ValueError("zero-account source preparation boundary denied an operation")
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        verify(context)
        raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal":
        value = seal(context)
    else:
        from .controller_native import run
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, debit
        run.available_seconds = lambda ctx:min(180, 600-debit(ctx)-60, DEADLINE-time.time()-60)
        value = run.run(sys.argv[1], context)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
